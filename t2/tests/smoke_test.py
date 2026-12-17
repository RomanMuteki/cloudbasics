#!/usr/bin/env python3
"""Dependency-free smoke test for local backend and frontend processes."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def get_json(url):
    with urllib.request.urlopen(url, timeout=2) as response:
        assert response.status == 200
        return json.load(response)


def wait_until_ready(url):
    for _ in range(50):
        try:
            return get_json(url)
        except (OSError, AssertionError):
            time.sleep(0.1)
    raise RuntimeError(f"Service did not become ready: {url}")


def main():
    backend_port = free_port()
    frontend_port = free_port()
    backend_env = os.environ.copy()
    backend_env.update(
        PORT=str(backend_port),
        POD_NAME="local-backend",
        POD_NAMESPACE="local",
    )
    frontend_env = os.environ.copy()
    frontend_env.update(
        PORT=str(frontend_port),
        BACKEND_URL=f"http://127.0.0.1:{backend_port}",
    )
    processes = []
    try:
        processes.append(
            subprocess.Popen(
                [sys.executable, str(ROOT / "backend" / "app.py")],
                env=backend_env,
            )
        )
        processes.append(
            subprocess.Popen(
                [sys.executable, str(ROOT / "frontend" / "app.py")],
                env=frontend_env,
            )
        )
        backend_url = f"http://127.0.0.1:{backend_port}"
        frontend_url = f"http://127.0.0.1:{frontend_port}"
        wait_until_ready(f"{backend_url}/healthz")
        wait_until_ready(f"{frontend_url}/healthz")

        backend_response = get_json(f"{backend_url}/direct")
        assert backend_response["service"] == "backend"
        assert backend_response["pod"]["name"] == "local-backend"

        frontend_response = get_json(f"{frontend_url}/hello?source=smoke")
        assert frontend_response["service"] == "backend"
        assert frontend_response["path"] == "/hello?source=smoke"

        request = urllib.request.Request(
            f"{frontend_url}/submit",
            data=b"smoke-test",
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=2) as response:
            post_response = json.load(response)
        assert post_response["method"] == "POST"
        print("Local smoke test passed")
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    main()
