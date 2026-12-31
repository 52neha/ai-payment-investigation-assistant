"""API client for the investigation dashboard."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_URL = os.getenv("PAYMENT_API_URL", "http://127.0.0.1:8000")


def request_json(path: str, payload: dict | None = None):
    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    request = Request(
        f"{API_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urlopen(request, timeout=120) as response:
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8")
        raise RuntimeError(f"API error {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError("Cannot connect to FastAPI.") from exc


def get_failed_transactions():
    return request_json("/transactions?status=failed&limit=500")


def run_workflow(transaction_ids, question, top_k=3):
    return request_json(
        "/investigations/workflow",
        {
            "transaction_ids": transaction_ids,
            "question": question,
            "top_k": top_k,
        },
    )

def get_history():
    return request_json("/investigation-history")


def get_history_entry(investigation_id):
    return request_json(f"/investigation-history/{investigation_id}")


def get_review(investigation_id):
    return request_json(f"/investigation-history/{investigation_id}/review")


def update_review(investigation_id, status, note):
    return request_json(
        f"/investigation-history/{investigation_id}/review",
        {"status": status, "note": note},
    )


def get_review_metrics():
    return request_json("/investigation-metrics")


def get_all_transactions():
    return request_json("/transactions?limit=500")
