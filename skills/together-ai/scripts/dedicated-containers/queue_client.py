#!/usr/bin/env python3
"""
Together AI Dedicated Containers — Queue Client (SDK 3.x)

Submit jobs, poll for results, and manage queue operations.

Usage:
    python queue_client.py

Requires:
    uv pip install "together>=3"
    export TOGETHER_API_KEY=your_key
    export TOGETHER_DEPLOYMENT_NAME=your-deployment-name
"""

import os
import time
from together import Together

client = Together()

DEPLOYMENT = os.environ.get("TOGETHER_DEPLOYMENT_NAME", "hello-world")


def submit_and_poll(payload: dict, priority: int = 1) -> dict:
    """Submit a job and poll until completion."""
    job = client.beta.jig.queue.submit(
        model=DEPLOYMENT,
        payload=payload,
        priority=priority,
    )
    print(f"Submitted job: {job.request_id}")

    while True:
        status = client.beta.jig.queue.retrieve(
            request_id=job.request_id,
            model=DEPLOYMENT,
        )
        print(f"  Status: {status.status}")

        if status.status == "done":
            print(f"  Outputs: {status.outputs}")
            return {"status": "done", "outputs": status.outputs}
        elif status.status == "failed":
            info = getattr(status, "info", None) or {}
            error = info.get("error") if isinstance(info, dict) else getattr(info, "error", None)
            print(f"  Error: {error or 'unknown'}")
            return {"status": "failed", "error": error}
        elif status.status == "canceled":
            print("  Job was canceled")
            return {"status": "canceled"}

        time.sleep(2)


def submit_multiple(payloads: list[dict]) -> list[str]:
    """Submit multiple jobs and return their request IDs."""
    request_ids = []
    for payload in payloads:
        job = client.beta.jig.queue.submit(
            model=DEPLOYMENT,
            payload=payload,
        )
        request_ids.append(job.request_id)
        print(f"Submitted: {job.request_id}")
    return request_ids


def check_status(request_id: str) -> dict:
    """Check the status of a single job."""
    status = client.beta.jig.queue.retrieve(
        request_id=request_id,
        model=DEPLOYMENT,
    )
    print(f"Job {request_id}: {status.status}")
    if status.status == "done":
        print(f"  Outputs: {status.outputs}")
    elif status.status == "failed":
        info = getattr(status, "info", None) or {}
        error = info.get("error") if isinstance(info, dict) else getattr(info, "error", None)
        print(f"  Error: {error or 'unknown'}")
    return {"status": status.status, "outputs": getattr(status, "outputs", None)}


if __name__ == "__main__":
    # --- Example 1: Submit and wait for result ---
    print("=== Submit and poll ===")
    result = submit_and_poll({"name": "Together"})
    print()

    # --- Example 2: Submit with priority ---
    print("=== Priority job ===")
    result = submit_and_poll({"name": "Priority User"}, priority=10)
    print()

    # --- Example 3: Submit batch ---
    print("=== Batch submit ===")
    ids = submit_multiple([
        {"name": "Alice"},
        {"name": "Bob"},
        {"name": "Charlie"},
    ])
    print(f"Submitted {len(ids)} jobs")

    # Poll all
    for rid in ids:
        time.sleep(1)
        check_status(rid)
