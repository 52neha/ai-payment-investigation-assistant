"""Generate reproducible synthetic payment attempts for local development."""

import csv
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from payment_investigator.models import PaymentStatus, Transaction


SEED = 17
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "transactions.csv"


def round_amount(rng: random.Random) -> Decimal:
    """Return a two-decimal synthetic amount without floating point math."""
    return Decimal(rng.randrange(500, 25001)) / Decimal("100")


def build_transactions(seed: int = SEED) -> list[Transaction]:
    """Create baseline traffic plus synthetic retry, duplicate, and timeout scenarios."""
    rng = random.Random(seed)
    start = datetime(2026, 1, 15, 9, 0, tzinfo=timezone.utc)
    transactions: list[Transaction] = []

    # Ordinary baseline traffic, with a small number of isolated declines.
    for index in range(1, 31):
        failed = index in {7, 19, 26}
        transactions.append(
            Transaction(
                transaction_id=f"txn_synth_{index:03d}",
                created_at=start + timedelta(minutes=index * 3),
                amount=round_amount(rng),
                currency="USD",
                status=PaymentStatus.FAILED if failed else PaymentStatus.SUCCEEDED,
                payment_method=rng.choice(["synthetic_card", "synthetic_wallet"]),
                processor=rng.choice(["processor_alpha", "processor_beta"]),
                error_code="do_not_honor" if failed else None,
                payment_reference=f"pay_synth_{index:03d}",
            )
        )

    # A short burst of timeouts on one processor.
    timeout_start = start + timedelta(hours=2)
    for offset in range(8):
        transactions.append(
            Transaction(
                transaction_id=f"txn_synth_timeout_{offset + 1:02d}",
                created_at=timeout_start + timedelta(minutes=offset * 2),
                amount=round_amount(rng),
                currency="USD",
                status=PaymentStatus.FAILED,
                payment_method="synthetic_card",
                processor="processor_alpha",
                error_code="processor_timeout",
                payment_reference=f"pay_synth_timeout_{offset + 1:02d}",
            )
        )

    # Three attempts linked to one synthetic payment reference.
    retry_time = start + timedelta(hours=3)
    for attempt in range(1, 4):
        transactions.append(
            Transaction(
                transaction_id=f"txn_synth_retry_{attempt:02d}",
                created_at=retry_time + timedelta(minutes=attempt * 4),
                amount=Decimal("64.25"),
                currency="USD",
                status=PaymentStatus.FAILED if attempt < 3 else PaymentStatus.SUCCEEDED,
                payment_method="synthetic_card",
                processor="processor_beta",
                attempt_number=attempt,
                error_code="issuer_unavailable" if attempt < 3 else None,
                payment_reference="pay_synth_retry_001",
            )
        )

    # Two successes with one reference and amount, flagged for analyst review.
    duplicate_time = start + timedelta(hours=4)
    for suffix, minute in (("a", 0), ("b", 1)):
        transactions.append(
            Transaction(
                transaction_id=f"txn_synth_duplicate_{suffix}",
                created_at=duplicate_time + timedelta(minutes=minute),
                amount=Decimal("19.99"),
                currency="USD",
                status=PaymentStatus.SUCCEEDED,
                payment_method="synthetic_wallet",
                processor="processor_beta",
                payment_reference="pay_synth_duplicate_001",
            )
        )

    return sorted(transactions, key=lambda transaction: transaction.created_at)


def write_transactions(
    transactions: list[Transaction], output_path: Path = OUTPUT_PATH
) -> Path:
    """Write model objects as UTF-8 CSV with ISO-8601 timestamps."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "transaction_id",
        "created_at",
        "amount",
        "currency",
        "status",
        "payment_method",
        "processor",
        "attempt_number",
        "error_code",
        "payment_reference",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for transaction in transactions:
            writer.writerow(
                {
                    "transaction_id": transaction.transaction_id,
                    "created_at": transaction.created_at.isoformat(),
                    "amount": str(transaction.amount),
                    "currency": transaction.currency,
                    "status": transaction.status.value,
                    "payment_method": transaction.payment_method,
                    "processor": transaction.processor,
                    "attempt_number": transaction.attempt_number,
                    "error_code": transaction.error_code or "",
                    "payment_reference": transaction.payment_reference or "",
                }
            )
    return output_path


def main() -> None:
    transactions = build_transactions()
    output_path = write_transactions(transactions)
    print(f"Generated {len(transactions)} synthetic transactions: {output_path}")


if __name__ == "__main__":
    main()
