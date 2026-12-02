"""Runs only inside the test image built from the production native runtime."""

import http.client
import json
import os
import runpy
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread


class Recorder(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.received.append(
            json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, *args):
        pass


def probe(payload):
    if payload["prompt"] == "wait":
        time.sleep(30)
    status = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text().splitlines()
        if ":" in line
    )
    assert (
        os.getuid() == 65534 and int(status["CapEff"], 16) == 0 and int(status["NoNewPrivs"]) == 1
    )
    assert [name for _, name in socket.if_nameindex()] == ["lo"]
    mounts = {
        cols[4]: cols[5].split(",")
        for line in Path("/proc/self/mountinfo").read_text().splitlines()
        if (cols := line.split())
    }
    assert "ro" in mounts["/"] and "ro" in mounts["/model.gguf"] and "rw" in mounts["/tmp"]
    cgroup = Path("/sys/fs/cgroup")
    assert int((cgroup / "pids.max").read_text()) == 128
    assert int((cgroup / "memory.max").read_text()) == 4 * 1024**3
    quota, period = map(int, (cgroup / "cpu.max").read_text().split())
    assert quota / period == 4

    gateway_type = runpy.run_path("/opt/skillstack/session.py")["Gateway"]
    with (
        HTTPServer(("127.0.0.1", 8081), Recorder) as model,
        HTTPServer(("127.0.0.1", 0), gateway_type) as gateway,
    ):
        model.received = []
        gateway.settings, gateway.calls = payload["settings"], 0
        for service in (model, gateway):
            Thread(target=service.serve_forever, daemon=True).start()

        def request(path, body):
            conn = http.client.HTTPConnection("127.0.0.1", gateway.server_port, timeout=5)
            try:
                conn.request("POST", path, json.dumps(body))
                result = conn.getresponse()
                result.read()
                return result.status
            finally:
                conn.close()

        assert request("/health", {}) == 404
        assert request("/v1/messages", {"text": "x" * 2048}) == 413
        assert request("/v1/messages", {"max_tokens": 0}) == 400
        assert request("/v1/responses", {"tools": [0]}) == 400
        assert request("/v1/messages", {"max_tokens": 500}) == 200
        assert request("/v1/responses", {"max_output_tokens": 500}) == 200
        assert request("/v1/messages", {}) == 429
        assert [
            body.get("max_tokens", body.get("max_output_tokens")) for body in model.received
        ] == [8, 8]
        for service in (gateway, model):
            service.shutdown()
    return {
        "text": "controls passed",
        "inputs": 0,
        "outputs": 0,
        "trace": {"requests": gateway.calls},
    }


if __name__ == "__main__":
    print(json.dumps(probe(json.load(sys.stdin))))
