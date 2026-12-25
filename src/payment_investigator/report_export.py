"""Build JSON and CSV downloads for saved investigation records."""

import csv
import io
import json


def build_json_export(entry, review):
    return json.dumps(
        {
            "report": entry.get("report"),
            "answer": entry.get("answer"),
            "review": review,
        },
        ensure_ascii=False,
        indent=2,
        default=str,
    )


def build_csv_export(entry, review):
    report = entry.get("report") or {}
    answer = entry.get("answer") or {}
    row = {
        "investigation_id": report.get("investigation_id", ""),
        "created_at": report.get("created_at", ""),
        "summary": report.get("summary", ""),
        "answer": answer.get("answer", ""),
        "transaction_citations": json.dumps(
            answer.get("transaction_citations", []), ensure_ascii=False
        ),
        "procedure_citations": json.dumps(
            answer.get("procedure_citations", []), ensure_ascii=False
        ),
        "review_status": review.get("status", ""),
        "review_note": review.get("review_note", ""),
        "reviewed_at": review.get("reviewed_at", ""),
    }
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    return buffer.getvalue()
