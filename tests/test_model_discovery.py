"""Shared fixture for the model pickers: a service that answers discovery with a safe error."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time

import pytest

import test_connections as conn
import test_workbench as wb

client = wb.client
PRIVATE = "fixture-private-response"


@pytest.fixture
def model_service():
    release = threading.Event()
    paths = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            paths.append(self.path)
            self.server.arrived.append(time.monotonic())
            if self.server.silent:
                release.wait(15)
                return
            data = json.dumps({"type": "error", "error": {
                "type": "authentication_error", "message": PRIVATE}}).encode()
            self.send_response(self.server.status, PRIVATE)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.status = 401
    server.silent = False
    server.arrived = []
    server.base = f"http://127.0.0.1:{server.server_port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        release.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        assert all(path.startswith("/v1/models") for path in paths), paths


def configure(client, service, provider="anthropic"):
    base = service.base if provider == "anthropic" else service.base + "/v1"
    return conn.add(client, "Discovery fixture", config={
        "provider": provider, "api_base": base, "auth": "api_key", "model": "fixture-model",
    }, key="fixture-only", default=True)
