import asyncio
import json
import math
import os
import random
import time
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from uuid import uuid4

import httpx
import yaml
from filelock import FileLock, Timeout

from . import __version__
from .config import fingerprint
from .grading import grade
from .providers import ProviderError, infer, input_bound, messages

ROOT = Path(".skillstacklab/runs")
BASE = "(baseline)"


def label(skills):
    return " + ".join(s.name for s in skills) or BASE


def plan(settings, suite, skills, max_combo):
    if not 1 <= max_combo <= 2:
        raise ValueError("Choose a maximum combination of 1 or 2")
    if len({s.name for s in skills}) != len(skills):
        raise ValueError("Duplicate skill names")
    skills = sorted(skills, key=lambda s: s.name)
    groups = [()] + [(s,) for s in skills]
    count = len(groups) + (math.comb(len(skills), 2) if max_combo == 2 else 0)
    calls = count * len(suite.tasks) * len(settings.models) * settings.repeat
    if calls > settings.max_calls:
        raise ValueError(f"Plan needs {calls} calls, above max_calls={settings.max_calls}")
    if max_combo == 2:
        groups.extend(combinations(skills, 2))
    jobs = []
    rng = random.Random(settings.seed)
    for trial in range(1, settings.repeat + 1):
        tasks = list(suite.tasks)
        rng.shuffle(tasks)
        for task in tasks:
            block = [(model, group, task, trial) for model in settings.models for group in groups]
            rng.shuffle(block)
            jobs.extend(block)
    for _, group, task, _ in jobs:
        if input_bound(messages(group, task.prompt)) > settings.max_input_tokens:
            raise ValueError(
                f"{task.id} ({label(group)}) exceeds the conservative input token limit"
            )
    return jobs


def manifest(settings, suite, suite_hash, skills, jobs):
    spec = {
        "version": __version__,
        "mode": "instruction",
        "suite": suite.name,
        "suite_sha256": suite_hash,
        "skills": {s.name: s.digest for s in skills},
        "settings": settings.model_dump(
            exclude={"max_cost", "max_calls", "concurrency", "retries"}
        ),
        "configurations": sorted({label(group) for _, group, _, _ in jobs}),
        "planned_calls": len(jobs),
    }
    return {**spec, "fingerprint": fingerprint(spec), "created_utc": datetime.now(UTC).isoformat()}


def atomic_write(path, content):
    temp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temp.write_text(content, encoding="utf-8")
    temp.replace(path)


def write_json(path, data):
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def run_dir(run_id):
    if not run_id or any(
        ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
        for ch in run_id
    ):
        raise ValueError("Invalid run ID")
    folder = ROOT / run_id
    if not folder.is_dir():
        raise ValueError(f"Unknown run {run_id}")
    return folder


def new_run():
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8]
    folder = ROOT / run_id
    folder.mkdir(parents=True)
    return folder


class Journal:
    """A durable reservation precedes every request, including retries."""

    def __init__(self, stream, settings):
        self.stream = stream
        self.settings = settings
        self.reserved = {}
        self.results = {}
        self.spent = 0.0
        self.attempts = 0
        self.in_flight = set()
        self.settled = asyncio.Event()
        stream.seek(0)
        for line in iter(stream.readline, b""):
            if not line.endswith(b"\n"):
                stream.truncate(stream.tell() - len(line))
                break
            self.apply(json.loads(line))

    def apply(self, event):
        if event["event"] == "attempt":
            self.attempts += 1
            self.reserved[event["attempt"]] = event["reserved_usd"]
        else:
            del self.reserved[event["attempt"]]
            self.spent += event["estimated_usd"]
            self.results[tuple(event["job"])] = event

    def record(self, event):
        self.stream.write((json.dumps(event, ensure_ascii=False) + "\n").encode())
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.apply(event)

    async def reserve(self, model, job):
        cost = model.cost(self.settings.max_input_tokens, self.settings.max_output_tokens)
        while self.spent + sum(self.reserved.values()) + cost > self.settings.max_cost:
            if not self.in_flight:
                raise ValueError("Cost limit reached. Increase max_cost to resume.")
            self.settled.clear()
            await self.settled.wait()
        if self.attempts >= self.settings.max_calls:
            raise ValueError("Call limit reached. Increase max_calls to resume.")
        attempt = self.attempts + 1
        self.record({"event": "attempt", "attempt": attempt, "job": job, "reserved_usd": cost})
        self.in_flight.add(attempt)
        return attempt


async def evaluate(client, journal, model, group, task, trial):
    job = (model.label, label(group), task.id, trial)
    if job in journal.results:
        return
    settings = journal.settings
    chat = messages(group, task.prompt)
    for retry in range(settings.retries + 1):
        attempt = await journal.reserve(model, job)
        start = time.perf_counter()
        try:
            reply = await infer(client, model, chat, settings.max_output_tokens)
            latency = time.perf_counter() - start
            checks = grade(reply.text, task.assertions)
            event = {
                "event": "result",
                "attempt": attempt,
                "job": job,
                "checks": checks,
                "passed": all(checks),
                "input_tokens": reply.inputs,
                "output_tokens": reply.outputs,
                "estimated_usd": model.cost(reply.inputs, reply.outputs),
                "latency_s": latency,
            }
            if settings.retain_responses:
                event["response"] = reply.text
            journal.record(event)
            if (
                reply.inputs > settings.max_input_tokens
                or reply.outputs > settings.max_output_tokens
            ):
                raise ValueError(
                    "Provider usage exceeded configured token bounds. Check provider settings."
                )
            return
        except ProviderError as exc:
            if not exc.retryable or retry == settings.retries or exc.retry_after > 60:
                raise
            delay = max(2**retry, exc.retry_after)
        finally:
            journal.in_flight.remove(attempt)
            journal.settled.set()
        await asyncio.sleep(delay)


async def run_jobs(folder, settings, jobs, advance, transport):
    pending = iter(jobs)
    problems = []
    with (folder / "results.jsonl").open("a+b") as stream:
        journal = Journal(stream, settings)
        async with httpx.AsyncClient(timeout=90, transport=transport, trust_env=False) as client:

            async def worker():
                for job in pending:
                    if problems:
                        return
                    try:
                        await evaluate(client, journal, *job)
                        advance()
                    except ValueError as exc:
                        problems.append(exc)
                        return

            await asyncio.gather(*(worker() for _ in range(min(settings.concurrency, len(jobs)))))
        if problems:
            raise problems[0]
        return list(journal.results.values()), {
            "attempts": journal.attempts,
            "unconfirmed_attempts": len(journal.reserved),
            "unconfirmed_reserved_usd": sum(journal.reserved.values()),
        }


async def execute(folder, settings, spec, jobs, resume, advance=lambda: None, transport=None):
    try:
        with FileLock(folder / ".lock", timeout=0):
            if resume:
                previous = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                if spec["fingerprint"] != previous["fingerprint"]:
                    raise ValueError(
                        "Run inputs changed. Restore the suite, skills and experiment settings to resume."
                    )
            else:
                write_json(folder / "manifest.json", spec)
            atomic_write(
                folder / "config.yaml", yaml.safe_dump(settings.model_dump(exclude_none=True))
            )
            return await run_jobs(folder, settings, jobs, advance, transport)
    except Timeout as exc:
        raise ValueError("This run is already active") from exc
