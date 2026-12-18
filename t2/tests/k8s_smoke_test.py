#!/usr/bin/env python3
"""Smoke test for the application deployed to Kubernetes."""

import argparse
from collections import Counter
import json
import urllib.request


def get_json(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        assert response.status == 200, response.status
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost")
    parser.add_argument("--requests", type=int, default=30)
    args = parser.parse_args()
    base_url = args.url.rstrip("/")

    health = get_json(f"{base_url}/healthz")
    assert health == {"status": "ok", "service": "frontend"}, health

    get_response = get_json(f"{base_url}/hello?source=k8s-test")
    assert get_response["service"] == "backend", get_response
    assert get_response["method"] == "GET", get_response
    assert get_response["path"] == "/hello?source=k8s-test", get_response

    request = urllib.request.Request(
        f"{base_url}/submit?source=k8s-test",
        data=b"kubernetes smoke test",
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        assert response.status == 200, response.status
        post_response = json.load(response)
    assert post_response["service"] == "backend", post_response
    assert post_response["method"] == "POST", post_response
    assert post_response["path"] == "/submit?source=k8s-test", post_response

    pods = Counter(
        get_json(f"{base_url}/replica-check?request={index}")["pod"]["name"]
        for index in range(args.requests)
    )
    assert len(pods) >= 2, f"Requests reached only one backend pod: {pods}"

    print("Kubernetes smoke test passed")
    print(f"External URL: {base_url}")
    print(f"GET and POST proxying: OK; frontend health check: OK")
    print(f"Backend pods reached by {args.requests} requests:")
    for pod_name, count in sorted(pods.items()):
        print(f"  {pod_name}: {count}")


if __name__ == "__main__":
    main()
