import asyncio
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from . import __version__
from .config import fingerprint
from .providers import ProviderError, Reply


def installed_skills(agent, project=None, home=None):
    project = project or Path.cwd()
    home = home or Path.home()
    roots = (
        [
            Path(os.environ.get("CODEX_HOME", home / ".codex")) / "skills",
            home / ".agents/skills",
            project / ".codex/skills",
            project / ".agents/skills",
        ]
        if agent == "codex"
        else [
            Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude")) / "skills",
            project / ".claude/skills",
        ]
    )
    found = {}
    for root in roots:
        for path in sorted(root.glob("*/SKILL.md")):
            found[path.parent.name] = path.parent
    return list(found.values())


def resources(skill):
    root = skill.directory
    paths = [root / "SKILL.md", *(root / "references").glob("**/*")]
    files = {}
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Linked native skill resource: {path}")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8-sig")
    return files


@dataclass
class Native:
    agent: str
    runtime: str
    image: str
    weights: Path
    files: dict
    identity: dict

    @classmethod
    def prepare(cls, agent, weights, skills):
        weights = weights.resolve(strict=True)
        if not weights.is_file() or "," in str(weights):
            raise ValueError("Choose a GGUF weights file on a path without commas")
        with weights.open("rb") as stream:
            if stream.read(4) != b"GGUF":
                raise ValueError("Native weights require GGUF format")
            stream.seek(0)
            weights_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        runtime = os.getenv("SKILLSTACK_CONTAINER_RUNTIME") or (
            "docker" if shutil.which("docker") else "podman"
        )
        if runtime not in {"docker", "podman"} or not shutil.which(runtime):
            raise ValueError("Install Docker or Podman and build native/Dockerfile")
        image = f"localhost/skillstack-native:{__version__}"
        inspected = subprocess.run(
            [runtime, "image", "inspect", "--format", "{{.Id}}", image],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if inspected.returncode:
            raise ValueError(f"Start {runtime} and build {image} from native/Dockerfile")
        image = inspected.stdout.strip()
        files = {s.name: resources(s) for s in skills}
        identity = {
            "agent": agent,
            "weights_sha256": weights_hash,
            "image_id": image,
            "resource_hashes": {n: fingerprint(v) for n, v in files.items()},
        }
        return cls(agent, runtime, image, weights, files, identity)

    async def infer(self, model, group, task, settings):
        name = "skillstack-" + uuid4().hex
        payload = {
            "settings": {
                **settings.model_dump(
                    include={
                        "max_input_tokens",
                        "max_output_tokens",
                        "timeout_seconds",
                        "system_prompt",
                        "native_max_requests",
                        "native_context_tokens",
                        "native_reasoning",
                    }
                ),
                "agent": self.agent,
            },
            "model": model.model,
            "prompt": task.prompt,
            "skills": {s.name: self.files[s.name] for s in group},
        }
        cmd = [
            self.runtime,
            "run",
            "--rm",
            "-i",
            "--pull=never",
            "--name",
            name,
            "--network=none",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--read-only",
            "--user=65534:65534",
            "--pids-limit=128",
            "--memory=4g",
            "--cpus=4",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=256m,mode=1777",
            "--tmpfs",
            "/home/bench:rw,nosuid,nodev,size=64m,mode=1777",
            "--mount",
            f"type=bind,source={self.weights},target=/model.gguf,readonly",
            self.image,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            out, err = await asyncio.wait_for(
                proc.communicate(json.dumps(payload).encode()), settings.timeout_seconds
            )
        except (TimeoutError, asyncio.CancelledError) as exc:
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
            await proc.wait()
            cleanup = await asyncio.create_subprocess_exec(
                self.runtime,
                "rm",
                "-f",
                name,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await cleanup.wait()
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise ProviderError("Native agent session timed out") from exc
        if proc.returncode:
            raise ProviderError(f"Native session failed: {err.decode(errors='replace')[-900:]}")
        try:
            data = json.loads(out)
            if not isinstance(data["text"], str) or any(
                type(data[k]) is not int or data[k] < 0 for k in ("inputs", "outputs")
            ):
                raise ValueError("Invalid usage")
            return Reply(data["text"], data["inputs"], data["outputs"], data["trace"])
        except (ValueError, KeyError, TypeError) as exc:
            raise ProviderError("Native runtime returned an invalid result") from exc
