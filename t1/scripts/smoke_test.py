#!/usr/bin/env python3
"""Integration checks for the products API; uses only the Python standard library."""

import argparse
import json
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = PROJECT_ROOT / ".smoke_state.json"


def api_request(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(base_url + path, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        with error:
            body = error.read().decode("utf-8")
            try:
                return error.code, json.loads(body)
            except json.JSONDecodeError:
                return error.code, body


def expect_status(actual: tuple[int, Any], expected: int) -> Any:
    status, body = actual
    if status != expected:
        raise AssertionError(f"Expected HTTP {expected}, got {status}: {body}")
    return body


def wait_until_ready(base_url: str, timeout: int = 60) -> None:
    deadline = time.monotonic() + timeout
    last_error = "no response"
    while time.monotonic() < deadline:
        try:
            status, body = api_request(base_url, "GET", "/health")
            if status == 200 and body.get("database") == "ok":
                return
            last_error = f"HTTP {status}: {body}"
        except (URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as error:
            last_error = str(error)
        time.sleep(1)
    raise RuntimeError(f"API did not become ready in {timeout}s: {last_error}")


def run_initial_checks(base_url: str) -> None:
    wait_until_ready(base_url)

    initial = expect_status(api_request(base_url, "GET", "/api/products"), 200)
    if initial["count"] < 2:
        raise AssertionError("Seed products were not initialized")
    print("PASS: database connection and seed data")

    unique_name = f"Smoke product {uuid.uuid4()}"
    created = expect_status(
        api_request(
            base_url,
            "POST",
            "/api/products",
            {"name": unique_name, "price": "123.45"},
        ),
        201,
    )
    product_id = created["id"]
    fetched = expect_status(
        api_request(base_url, "GET", f"/api/products/{product_id}"), 200
    )
    if fetched["name"] != unique_name or fetched["price"] != 123.45:
        raise AssertionError(f"Created product differs from fetched product: {fetched}")
    print(f"PASS: create and read product, id={product_id}")

    search = expect_status(
        api_request(
            base_url,
            "GET",
            "/api/products?" + urlencode({"search": unique_name, "limit": 10}),
        ),
        200,
    )
    if search["count"] != 1 or search["products"][0]["id"] != product_id:
        raise AssertionError(f"Parameterized search returned wrong data: {search}")
    print("PASS: parameterized product search")

    attack = "' OR 1=1; --"
    attack_result = expect_status(
        api_request(
            base_url, "GET", "/api/products?" + urlencode({"search": attack})
        ),
        200,
    )
    if attack_result["count"] != 0:
        raise AssertionError(f"SQL injection changed query logic: {attack_result}")

    malicious_name = f"Smoke injection {uuid.uuid4()} {attack}"
    malicious_product = expect_status(
        api_request(
            base_url,
            "POST",
            "/api/products",
            {"name": malicious_name, "price": 10},
        ),
        201,
    )
    malicious_fetched = expect_status(
        api_request(
            base_url, "GET", f"/api/products/{malicious_product['id']}"
        ),
        200,
    )
    if malicious_fetched["name"] != malicious_name:
        raise AssertionError("Malicious input was not stored as an ordinary string")
    print("PASS: SQL injection payload cannot alter queries")

    expect_status(
        api_request(
            base_url,
            "POST",
            "/api/products",
            {"name": "Bad price", "price": "10; DROP TABLE products; --"},
        ),
        400,
    )
    expect_status(api_request(base_url, "GET", "/api/products/0"), 404)
    expect_status(api_request(base_url, "GET", "/api/products?limit=101"), 400)
    expect_status(api_request(base_url, "GET", "/api/products"), 200)
    print("PASS: input validation and table integrity")

    STATE_FILE.write_text(
        json.dumps(
            {"id": product_id, "name": unique_name, "price": 123.45},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"PASS: persistence state saved to {STATE_FILE.name}")


def check_persistence(base_url: str) -> None:
    if not STATE_FILE.exists():
        raise RuntimeError("Run the initial smoke test before checking persistence")
    expected = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    wait_until_ready(base_url)
    actual = expect_status(
        api_request(base_url, "GET", f"/api/products/{expected['id']}"), 200
    )
    for key in ("id", "name", "price"):
        if actual[key] != expected[key]:
            raise AssertionError(
                f"Persistence check failed for {key}: {actual[key]!r} != {expected[key]!r}"
            )
    print(f"PASS: product id={expected['id']} survived the database restart")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--check-persistence", action="store_true")
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    if args.check_persistence:
        check_persistence(base_url)
    else:
        run_initial_checks(base_url)
    print("All requested checks passed.")


if __name__ == "__main__":
    main()
