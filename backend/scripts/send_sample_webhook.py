#!/usr/bin/env python
"""Signs and POSTs a sample GitHub Actions workflow_run failure event, so the
full vertical slice (webhook -> investigation -> approval -> notification) is
demonstrable with one command.

Usage (from backend/):
    uv run python scripts/send_sample_webhook.py
    uv run python scripts/send_sample_webhook.py --run-id 123456 --conclusion success
"""

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import uuid

import httpx


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.environ.get("RELEASEOPS_API_URL", "http://localhost:8000"))
    parser.add_argument("--repo", default="demo-org/demo-service")
    parser.add_argument("--run-id", default=None, help="Defaults to a timestamp-based id")
    parser.add_argument("--conclusion", default="failure", choices=["failure", "success"])
    parser.add_argument(
        "--secret",
        default=os.environ.get("GITHUB_WEBHOOK_SECRET", "dev-webhook-secret"),
        help="Must match GITHUB_WEBHOOK_SECRET on the server",
    )
    args = parser.parse_args()

    run_id = args.run_id or str(int(time.time()))
    payload = {
        "action": "completed",
        "repository": {"full_name": args.repo},
        "workflow_run": {
            "id": int(run_id),
            "name": "CI",
            "conclusion": args.conclusion,
            "head_sha": hashlib.sha256(f"{args.repo}:{run_id}:commit".encode()).hexdigest()[:40],
        },
    }
    body = json.dumps(payload).encode()
    headers = {
        "Content-Type": "application/json",
        "X-Hub-Signature-256": sign(args.secret, body),
        "X-GitHub-Delivery": str(uuid.uuid4()),
        "X-GitHub-Event": "workflow_run",
    }

    response = httpx.post(f"{args.url}/api/v1/webhooks/github", content=body, headers=headers, timeout=10.0)
    print(f"POST {args.url}/api/v1/webhooks/github -> {response.status_code}")
    print(response.text)
    if response.status_code >= 300:
        sys.exit(1)

    print(f"\nSent run_id={run_id} repo={args.repo} conclusion={args.conclusion}")
    print("Give the background investigation a moment, then check:")
    print(f"  GET {args.url}/api/v1/incidents")


if __name__ == "__main__":
    main()
