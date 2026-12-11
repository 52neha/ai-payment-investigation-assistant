"""Typed domain models for synthetic payment investigations."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum


class PaymentStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PENDING = "pending"


@dataclass(frozen=True, slots=True)
class Transaction:
    """A synthetic payment attempt; contains no real card or customer data."""

    transaction_id: str
    created_at: datetime
    amount: Decimal
    currency: str
    status: PaymentStatus
    payment_method: str
    processor: str
    attempt_number: int = 1
    error_code: str | None = None
    payment_reference: str | None = None

    def __post_init__(self) -> None:
        if not self.transaction_id.strip():
            raise ValueError("transaction_id cannot be empty")
        if self.amount <= Decimal("0"):
            raise ValueError("amount must be greater than zero")
        if len(self.currency) != 3 or not self.currency.isalpha():
            raise ValueError("currency must be a 3-letter code")
        if self.attempt_number < 1:
            raise ValueError("attempt_number must be at least 1")
        if self.status == PaymentStatus.FAILED and not self.error_code:
            raise ValueError("failed transactions must include an error_code")
        if self.payment_reference is not None and not self.payment_reference.strip():
            raise ValueError("payment_reference cannot be blank when provided")


@dataclass(frozen=True, slots=True)
class Evidence:
    """A fact or source passage supporting an investigation."""

    description: str
    source: str
    transaction_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProcedureCitation:
    """A reference to a synthetic operational procedure."""

    procedure_id: str
    title: str
    excerpt: str


@dataclass(frozen=True, slots=True)
class InvestigationReport:
    """Analyst-facing summary; a hypothesis is not a confirmed root cause."""

    investigation_id: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    summary: str = ""
    observed_facts: tuple[Evidence, ...] = ()
    detected_patterns: tuple[str, ...] = ()
    likely_explanation: str | None = None
    confidence: float | None = None
    citations: tuple[ProcedureCitation, ...] = ()
    suggested_next_steps: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.investigation_id.strip():
            raise ValueError("investigation_id cannot be empty")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
