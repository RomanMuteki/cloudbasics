#!/usr/bin/env python3
"""Small HTTP backend that returns request and pod information as JSON."""

import json
import os
import socket
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.getenv("PORT", "8080"))
POD_NAME = os.getenv("POD_NAME", socket.gethostname())
POD_NAMESPACE = os.getenv("POD_NAMESPACE", "local")
POD_IP = os.getenv("POD_IP", "")


class BackendHandler(BaseHTTPRequestHandler):
    server_version = "clouds-backend/1.0"

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def handle_request(self):
        if self.path == "/healthz":
            self.send_json(200, {"status": "ok", "service": "backend"})
            return

        self.send_json(
            200,
            {
                "service": "backend",
                "message": "Request received by backend",
                "method": self.command,
                "path": self.path,
                "pod": {
                    "name": POD_NAME,
                    "namespace": POD_NAMESPACE,
                    "ip": POD_IP,
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    do_GET = handle_request
    do_HEAD = handle_request
    do_POST = handle_request
    do_PUT = handle_request
    do_PATCH = handle_request
    do_DELETE = handle_request
    do_OPTIONS = handle_request


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), BackendHandler)
    print(f"Backend listening on 0.0.0.0:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
