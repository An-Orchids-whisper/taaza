"""Run Taaza locally: python3 -m src.app

No AWS account, no Docker, no network. Useful for a demo on a laptop and
for the tests, and it is the same request path the deployed stack uses.
"""
from __future__ import annotations

import argparse
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import api


class Handler(BaseHTTPRequestHandler):
    server_version = "Taaza/1.0"

    def _dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length) if length else b""
        status, headers, payload = api.handle(method, parsed.path, parsed.query, body)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("content-length", str(len(payload)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        if method != "HEAD":
            self.wfile.write(payload)

    def do_GET(self):  # noqa: N802
        self._dispatch("GET")

    def do_POST(self):  # noqa: N802
        self._dispatch("POST")

    def do_DELETE(self):  # noqa: N802
        self._dispatch("DELETE")

    def log_message(self, fmt, *args):  # quieter logs, one line per request
        print("%s %s" % (self.command, self.path))


def main() -> None:
    parser = argparse.ArgumentParser(description="Taaza - a notice that knows when it is old")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 4173)))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--seed", action="store_true", help="load the sample notices on start")
    args = parser.parse_args()
    if args.seed:
        api.handle("POST", "/api/samples")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Taaza running at http://{args.host}:{args.port}")
    print(f"OCR: {os.environ.get('TAAZA_OCR', 'local')} | Bedrock: {'on' if api.llm.available() else 'off'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
