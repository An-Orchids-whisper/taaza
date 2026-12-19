"""Run Taaza through the Lambda contract, locally.

The deployed function is called by API Gateway with an event dict. This
module puts the same dict together from a local HTTP request and calls the
same handler, so what runs on this machine is the code path that runs in
the cloud, not a lookalike.
"""
from __future__ import annotations

import base64
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import lambda_handler  # noqa: E402


def to_event(method: str, path: str, query: str, body: bytes, headers: dict[str, str]) -> dict:
    """An API Gateway HTTP API v2 event, which is what Lambda really receives."""
    return {
        "version": "2.0",
        "rawPath": path,
        "rawQueryString": query,
        "headers": headers,
        "requestContext": {"http": {"method": method, "path": path}},
        "body": base64.b64encode(body).decode() if body else None,
        "isBase64Encoded": bool(body),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "Taaza-LambdaLocal/1.0"

    def _dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length) if length else b""
        event = to_event(method, parsed.path, parsed.query, body, dict(self.headers))
        result = lambda_handler.handler(event, None)
        payload = result["body"]
        payload = base64.b64decode(payload) if result.get("isBase64Encoded") else payload.encode()
        self.send_response(result["statusCode"])
        for key, value in (result.get("headers") or {}).items():
            self.send_header(key, value)
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        if method != "HEAD":
            self.wfile.write(payload)

    def do_GET(self):  # noqa: N802
        self._dispatch("GET")

    def do_POST(self):  # noqa: N802
        self._dispatch("POST")

    def do_DELETE(self):  # noqa: N802
        self._dispatch("DELETE")

    def log_message(self, fmt, *args):
        print("%s %s" % (self.command, self.path))


def main() -> None:
    port = int(os.environ.get("PORT", 4173))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    backend = "DynamoDB Local" if os.environ.get("TAAZA_DDB_ENDPOINT") else "SQLite"
    print(f"Taaza running at http://127.0.0.1:{port}")
    print(f"Request path: API Gateway event -> src.lambda_handler.handler -> response")
    print(f"Storage: {backend}")
    server.serve_forever()


if __name__ == "__main__":
    main()
