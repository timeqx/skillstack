"""One offline OCI trial. Only loopback exists inside the container."""

import http.client
import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.request import urlopen


class Gateway(BaseHTTPRequestHandler):
    """Restrict agent inference to the local model and apply bounds to each exchange."""

    def do_POST(self):
        settings = self.server.settings
        path = self.path.split("?")[0]
        if path not in {"/v1/responses", "/v1/messages", "/v1/messages/count_tokens"}:
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_error(400, "Invalid Content-Length")
        if size <= 0 or size + 512 > settings["max_input_tokens"]:
            return self.send_error(413, "Native request exceeds input byte bound")
        if self.server.calls >= settings["native_max_requests"]:
            return self.send_error(429, "Native request limit reached")
        try:
            body = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeError):
            return self.send_error(400, "Expected a JSON object")
        if not isinstance(body, dict):
            return self.send_error(400, "Expected a JSON object")
        if path == "/v1/responses" and "tools" in body:
            # llama.cpp implements function calls, including the Codex read-only shell tool.
            if not isinstance(body["tools"], list) or not all(
                isinstance(t, dict) for t in body["tools"]
            ):
                return self.send_error(400, "Expected a list of tools")
            body["tools"] = [t for t in body["tools"] if t.get("type") == "function"]
        field = "max_output_tokens" if path.endswith("/responses") else "max_tokens"
        if not path.endswith("/count_tokens"):
            requested = body.get(field, settings["max_output_tokens"])
            if type(requested) is not int or requested <= 0:
                return self.send_error(400, "Expected a positive output token limit")
            body[field] = min(requested, settings["max_output_tokens"])
        self.server.calls += 1
        conn = http.client.HTTPConnection("127.0.0.1", 8081, timeout=settings["timeout_seconds"])
        try:
            conn.request(
                "POST", path, body=json.dumps(body), headers={"Content-Type": "application/json"}
            )
            response = conn.getresponse()
            self.send_response(response.status)
            self.send_header("Content-Type", response.getheader("Content-Type", "application/json"))
            self.end_headers()
            while chunk := response.read1(65536):
                self.wfile.write(chunk)
        finally:
            conn.close()

    def log_message(self, *args):
        pass


def run(payload):
    settings = payload["settings"]
    agent = settings["agent"]
    context_tokens = settings.get("native_context_tokens") or (
        settings["max_input_tokens"] + settings["max_output_tokens"]
    )
    work = Path("/tmp/project")
    work.mkdir()
    subprocess.run(["git", "init", "-q", str(work)], check=True)
    home = Path(os.environ["HOME"])
    home.mkdir(exist_ok=True)
    root = work / (".agents" if agent == "codex" else ".claude") / "skills"
    staged = []
    for name, files in payload["skills"].items():
        for rel, content in files.items():
            dest = (root / name / rel).resolve()
            if not dest.is_relative_to(root):
                raise ValueError("Invalid skill resource path")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content)
            # A read on the fresh tmpfs advances the old atime even under relatime.
            os.utime(dest, (0, dest.stat().st_mtime))
            staged.append(dest)
    server = subprocess.Popen(
        [
            "/opt/llama/llama-server",
            "-m",
            "/model.gguf",
            "--alias",
            payload["model"],
            "--host",
            "127.0.0.1",
            "--port",
            "8081",
            "-np",
            "1",
            "-t",
            "4",
            "-c",
            str(context_tokens),
            "--cache-ram",
            "0",
            "--jinja",
            "--reasoning",
            settings.get("native_reasoning", "auto"),
            "--seed",
            "42",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(600):
            if server.poll() is not None:
                raise ValueError("Local model server failed to start")
            try:
                with urlopen("http://127.0.0.1:8081/health", timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise ValueError("Local model server did not become ready")
        gateway = HTTPServer(("127.0.0.1", 8082), Gateway)
        gateway.settings, gateway.calls = settings, 0
        Thread(target=gateway.serve_forever, daemon=True).start()
        if agent == "codex":
            cmd = [
                "codex",
                "exec",
                "--skip-git-repo-check",
                "--ephemeral",
                "--json",
                "--sandbox",
                "read-only",
                "-c",
                'model_provider="bench"',
                "-c",
                'model_providers.bench.name="Local"',
                "-c",
                'model_providers.bench.base_url="http://127.0.0.1:8082/v1"',
                "-c",
                'model_providers.bench.wire_api="responses"',
                "-c",
                "model_providers.bench.stream_max_retries=0",
                "-c",
                "model_providers.bench.request_max_retries=0",
                "-c",
                "model_context_window=" + str(context_tokens),
                "-c",
                "developer_instructions=" + json.dumps(settings["system_prompt"]),
                "-m",
                payload["model"],
                "-",
            ]
        else:
            os.environ.update(
                ANTHROPIC_BASE_URL="http://127.0.0.1:8082",
                ANTHROPIC_API_KEY="offline",
                CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                DISABLE_AUTOUPDATER="1",
            )
            cmd = [
                "claude",
                "-p",
                "--model",
                payload["model"],
                "--output-format",
                "stream-json",
                "--verbose",
                "--no-session-persistence",
                "--setting-sources",
                "project",
                "--strict-mcp-config",
                "--tools",
                "Read,Skill",
                "--allowedTools",
                "Read,Skill",
                "--permission-mode",
                "dontAsk",
                "--append-system-prompt",
                settings["system_prompt"],
            ]
        result = subprocess.run(
            cmd,
            input=payload["prompt"],
            cwd=work,
            text=True,
            capture_output=True,
            check=False,
            timeout=settings["timeout_seconds"],
        )
        if result.returncode:
            errors = [
                e
                for line in result.stdout.splitlines()
                if line.startswith("{")
                and (e := json.loads(line)).get("type") in {"error", "turn.failed", "result"}
            ]
            raise ValueError(
                f"{agent} exited {result.returncode}: {str(errors or result.stderr)[-750:]}"
            )
        events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
        tools = []
        if agent == "codex":
            items = [e["item"] for e in events if e["type"] == "item.completed"]
            answers = [i["text"] for i in items if i["type"] == "agent_message"]
            usage = next(e["usage"] for e in reversed(events) if e["type"] == "turn.completed")
            tools = [
                i["type"]
                for i in items
                if i["type"] in {"command_execution", "mcp_tool_call", "file_change"}
            ]
        else:
            final = next(e for e in reversed(events) if e["type"] == "result")
            if final.get("is_error"):
                raise ValueError(f"Claude Code: {str(final.get('result', 'failed turn'))[:500]}")
            answers, usage = [final["result"]], final["usage"]
            for e in events:
                if e["type"] == "assistant":
                    tools.extend(
                        b["name"] for b in e["message"]["content"] if b["type"] == "tool_use"
                    )
        if not answers or not answers[-1].strip() or not gateway.calls:
            raise ValueError("No locally generated final response")
        return {
            "text": answers[-1],
            "inputs": usage["input_tokens"]
            + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0),
            "outputs": usage["output_tokens"],
            "trace": {
                "requests": gateway.calls,
                "tools": tools,
                "read_files": [
                    p.relative_to(root).as_posix()
                    for p in staged
                    if p.is_file() and p.stat().st_atime_ns > 0
                ],
            },
        }
    finally:
        server.terminate()


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin))))
