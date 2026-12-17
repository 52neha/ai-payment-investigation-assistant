"""LangGraph orchestration for deterministic payment investigations."""

from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from payment_investigator.hybrid_search import SearchResult, hybrid_search
from payment_investigator.models import Evidence, InvestigationReport, Transaction
from payment_investigator.patterns import detect_patterns


class InvestigationState(TypedDict, total=False):
    """Data passed between the investigation workflow nodes."""

    transactions: dict[str, Transaction]
    transaction_ids: list[str]
    question: str
    top_k: int
    selected_transactions: list[Transaction]
    report: InvestigationReport
    procedure_matches: list[SearchResult]
    answer: str
    transaction_citations: list[str]
    procedure_citations: list[dict[str, object]]


def lookup_transactions(state: InvestigationState) -> dict[str, object]:
    transactions = state["transactions"]
    ids = state["transaction_ids"]
    missing = [transaction_id for transaction_id in ids if transaction_id not in transactions]
    if missing:
        raise LookupError(f"Transactions not found: {', '.join(missing)}")
    return {"selected_transactions": [transactions[item] for item in ids]}


def analyze_patterns(state: InvestigationState) -> dict[str, object]:
    selected = state["selected_transactions"]
    evidence = tuple(
        Evidence(
            description=(
                f"Status is {transaction.status.value}"
                + (f"; error code is {transaction.error_code}" if transaction.error_code else "")
                + f"; processor is {transaction.processor}."
            ),
            source="synthetic transaction record",
            transaction_ids=(transaction.transaction_id,),
        )
        for transaction in selected
    )
    report = InvestigationReport(
        investigation_id=f"inv_{uuid4().hex[:12]}",
        summary=f"Draft investigation based on {len(selected)} synthetic transaction(s). No root cause has been inferred.",
        observed_facts=evidence,
        detected_patterns=tuple(detect_patterns(selected)),
        missing_evidence=("Pattern findings are heuristic; verify them against processor records.",),
        suggested_next_steps=("Review possible duplicates against processor settlement data.",),
    )
    return {"report": report}


def retrieve_procedures(state: InvestigationState) -> dict[str, object]:
    report = state["report"]
    query = "\n".join(
        [state["question"], report.summary, *report.detected_patterns]
        + [fact.description for fact in report.observed_facts]
    )
    return {"procedure_matches": hybrid_search(query, top_k=state["top_k"])}


def compose_answer(state: InvestigationState) -> dict[str, object]:
    report = state["report"]
    selected = state["selected_transactions"]
    lines = [f"Investigation {report.investigation_id}", "", "Observed transaction evidence:"]
    for transaction in selected:
        error = f", error {transaction.error_code}" if transaction.error_code else ""
        lines.append(
            f"- {transaction.transaction_id}: {transaction.status.value}{error}; "
            f"processor {transaction.processor}; {transaction.created_at.isoformat()} "
            f"[T:{transaction.transaction_id}]."
        )

    lines.extend(["", "Detected patterns:"])
    lines.extend(f"- {item}" for item in report.detected_patterns)
    if not report.detected_patterns:
        lines.append("- No configured pattern rule matched the selected records.")

    lines.extend(["", "Retrieved procedure guidance:"])
    citations: list[dict[str, object]] = []
    for match in state["procedure_matches"]:
        citation = f"[P:{match.procedure_id}/{match.chunk_id}; source: {match.source}]"
        lines.append(f"- {match.title}: {match.excerpt} {citation}")
        citations.append(
            {
                "procedure_id": match.procedure_id,
                "title": match.title,
                "source": match.source,
                "chunk_id": match.chunk_id,
                "similarity": match.score,
                "excerpt": match.excerpt,
            }
        )
    if not citations:
        lines.append("- No matching procedures were retrieved for this question.")

    lines.extend(
        [
            "",
            "Assessment: This is a deterministic evidence summary, not an LLM-generated "
            "root-cause conclusion. Pattern flags require analyst review and should be "
            "checked against processor records.",
        ]
    )
    return {
        "answer": "\n".join(lines),
        "transaction_citations": [item.transaction_id for item in selected],
        "procedure_citations": citations,
    }


_builder = StateGraph(InvestigationState)
_builder.add_node("lookup_transactions", lookup_transactions)
_builder.add_node("analyze_patterns", analyze_patterns)
_builder.add_node("retrieve_procedures", retrieve_procedures)
_builder.add_node("compose_answer", compose_answer)
_builder.add_edge(START, "lookup_transactions")
_builder.add_edge("lookup_transactions", "analyze_patterns")
_builder.add_edge("analyze_patterns", "retrieve_procedures")
_builder.add_edge("retrieve_procedures", "compose_answer")
_builder.add_edge("compose_answer", END)

investigation_workflow = _builder.compile()


def run_investigation(
    transaction_ids: list[str],
    transactions: dict[str, Transaction],
    question: str,
    top_k: int = 3,
) -> InvestigationState:
    """Run lookup, analysis, hybrid retrieval, and cited answer composition."""
    if not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10")
    return investigation_workflow.invoke(
        {
            "transaction_ids": transaction_ids,
            "transactions": transactions,
            "question": question,
            "top_k": top_k,
        }
    )
