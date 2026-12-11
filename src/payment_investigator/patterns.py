"""Deterministic pattern checks for synthetic transaction records."""

from collections import defaultdict
from datetime import timedelta

from payment_investigator.models import PaymentStatus, Transaction


ERROR_BURST_WINDOW = timedelta(minutes=15)
ERROR_BURST_THRESHOLD = 3
DUPLICATE_WINDOW = timedelta(minutes=10)


def detect_patterns(transactions: list[Transaction]) -> list[str]:
    """Return explainable pattern descriptions; findings are review candidates."""
    findings: list[str] = []

    by_payment_reference: dict[str, list[Transaction]] = defaultdict(list)
    by_error: dict[tuple[str, str], list[Transaction]] = defaultdict(list)
    for transaction in transactions:
        if transaction.payment_reference:
            by_payment_reference[transaction.payment_reference].append(transaction)
        if transaction.status == PaymentStatus.FAILED and transaction.error_code:
            by_error[(transaction.processor, transaction.error_code)].append(transaction)

    for reference, attempts in by_payment_reference.items():
        if len(attempts) > 1 and max(item.attempt_number for item in attempts) > 1:
            ordered = sorted(attempts, key=lambda item: item.created_at)
            findings.append(
                f"Retry sequence candidate: {len(ordered)} attempts share payment reference "
                f"{reference} (transactions: {', '.join(item.transaction_id for item in ordered)})."
            )

        successful = [item for item in attempts if item.status == PaymentStatus.SUCCEEDED]
        for index, first in enumerate(successful):
            for second in successful[index + 1 :]:
                if (
                    first.amount == second.amount
                    and abs(second.created_at - first.created_at) <= DUPLICATE_WINDOW
                ):
                    findings.append(
                        "Possible duplicate successful attempts: "
                        f"{first.transaction_id} and {second.transaction_id} share reference "
                        f"{reference}, amount {first.currency} {first.amount}, and occurred "
                        f"within {int(DUPLICATE_WINDOW.total_seconds() // 60)} minutes; "
                        "verify processor settlement records."
                    )

    for (processor, error_code), failures in by_error.items():
        ordered = sorted(failures, key=lambda item: item.created_at)
        best_window: list[Transaction] = []
        for left, first in enumerate(ordered):
            right = left
            while (
                right < len(ordered)
                and ordered[right].created_at - first.created_at <= ERROR_BURST_WINDOW
            ):
                right += 1
            window = ordered[left:right]
            if len(window) > len(best_window):
                best_window = window

        if len(best_window) >= ERROR_BURST_THRESHOLD:
            findings.append(
                f"Processor error burst: {len(best_window)} {error_code} failures on "
                f"{processor} within {int(ERROR_BURST_WINDOW.total_seconds() // 60)} minutes "
                f"(from {best_window[0].created_at.isoformat()} to "
                f"{best_window[-1].created_at.isoformat()})."
            )

    return findings

