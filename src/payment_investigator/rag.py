"""Compose a conservative, citation-backed incident summary from retrieved evidence."""

from payment_investigator.models import InvestigationReport, Transaction
from payment_investigator.vector_store import search_procedures


def compose_grounded_answer(
    report: InvestigationReport,
    transactions: dict[str, Transaction],
    question: str,
    top_k: int = 3,
) -> tuple[str, list[str], list[dict[str, object]]]:
    """Retrieve applicable procedures and format a deterministic cited answer."""
    transaction_ids = list(
        dict.fromkeys(
            transaction_id
            for evidence in report.observed_facts
            for transaction_id in evidence.transaction_ids
        )
    )
    query_parts = [question, report.summary, *report.detected_patterns]
    query_parts.extend(evidence.description for evidence in report.observed_facts)
    matches = search_procedures("\n".join(query_parts), top_k=top_k)

    lines = [f"Investigation {report.investigation_id}", "", "Observed transaction evidence:"]
    for transaction_id in transaction_ids:
        transaction = transactions.get(transaction_id)
        if transaction is None:
            lines.append(f"- Record {transaction_id} was not available in the current data [T:{transaction_id}].")
            continue
        error_detail = f", error {transaction.error_code}" if transaction.error_code else ""
        lines.append(
            f"- {transaction.transaction_id}: {transaction.status.value}{error_detail}; "
            f"processor {transaction.processor}; {transaction.created_at.isoformat()} "
            f"[T:{transaction.transaction_id}]."
        )

    lines.extend(["", "Detected patterns:"])
    if report.detected_patterns:
        lines.extend(f"- {pattern}" for pattern in report.detected_patterns)
    else:
        lines.append("- No configured pattern rule matched the selected records.")

    lines.extend(["", "Retrieved procedure guidance:"])
    procedure_citations: list[dict[str, object]] = []
    if matches:
        for chunk_id, procedure_id, title, content, source, similarity in matches:
            citation = f"[P:{procedure_id}/{chunk_id}; source: {source}]"
            lines.append(f"- {title}: {content} {citation}")
            procedure_citations.append(
                {
                    "procedure_id": procedure_id,
                    "title": title,
                    "source": source,
                    "chunk_id": chunk_id,
                    "similarity": float(similarity),
                    "excerpt": content,
                }
            )
    else:
        lines.append("- No matching procedures were retrieved for this question.")

    lines.extend(
        [
            "",
            "Assessment: This is a deterministic evidence summary, not an LLM-generated "
            "root-cause conclusion. Pattern flags require analyst review and should be "
            "checked against processor records.",
        ]
    )
    return "\n".join(lines), transaction_ids, procedure_citations
