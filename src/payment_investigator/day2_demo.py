"""Small manual example for learning the Day 2 data models."""

from datetime import datetime, timezone
from decimal import Decimal

from payment_investigator.models import (
    Evidence,
    InvestigationReport,
    PaymentStatus,
    ProcedureCitation,
    Transaction,
)


def main() -> None:
    transaction = Transaction(
        transaction_id="txn_synth_001",
        created_at=datetime.now(timezone.utc),
        amount=Decimal("42.50"),
        currency="USD",
        status=PaymentStatus.FAILED,
        payment_method="synthetic_card",
        processor="processor_demo",
        error_code="processor_timeout",
    )
    report = InvestigationReport(
        investigation_id="inv_synth_001",
        summary="A synthetic payment attempt timed out.",
        observed_facts=(
            Evidence(
                description=f"{transaction.transaction_id} failed with {transaction.error_code}.",
                source="synthetic transaction record",
                transaction_ids=(transaction.transaction_id,),
            ),
        ),
        likely_explanation="The processor did not respond before the timeout threshold.",
        confidence=0.65,
        citations=(
            ProcedureCitation(
                procedure_id="PROC-SYNTH-001",
                title="Processor timeout triage",
                excerpt="Check processor health and compare timeout rates across the same time window.",
            ),
        ),
        suggested_next_steps=("Compare nearby synthetic attempts for the same processor.",),
        missing_evidence=("Processor health metrics for the incident window.",),
    )
    print(transaction)
    print(report)


if __name__ == "__main__":
    main()
