"""FastAPI endpoints for exploring synthetic payment transactions."""

import csv
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict

from payment_investigator.models import PaymentStatus, Transaction


DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic"
    / "transactions.csv"
)


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    transaction_id: str
    created_at: datetime
    amount: Decimal
    currency: str
    status: PaymentStatus
    payment_method: str
    processor: str
    attempt_number: int
    error_code: str | None


class HealthResponse(BaseModel):
    status: str
    transaction_count: int


class ReloadResponse(BaseModel):
    loaded: int
    source: str


def load_transactions(path: Path = DATA_PATH) -> dict[str, Transaction]:
    """Load and validate the synthetic CSV into an in-memory lookup."""
    if not path.exists():
        raise FileNotFoundError(f"Transaction CSV not found: {path}")

    records: dict[str, Transaction] = {}
    with path.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        required_columns = {
            "transaction_id",
            "created_at",
            "amount",
            "currency",
            "status",
            "payment_method",
            "processor",
            "attempt_number",
            "error_code",
        }
        missing_columns = required_columns - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(f"CSV is missing columns: {sorted(missing_columns)}")

        for line_number, row in enumerate(reader, start=2):
            try:
                transaction = Transaction(
                    transaction_id=row["transaction_id"].strip(),
                    created_at=datetime.fromisoformat(row["created_at"]),
                    amount=Decimal(row["amount"]),
                    currency=row["currency"].strip(),
                    status=PaymentStatus(row["status"].strip()),
                    payment_method=row["payment_method"].strip(),
                    processor=row["processor"].strip(),
                    attempt_number=int(row["attempt_number"]),
                    error_code=row["error_code"].strip() or None,
                )
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Invalid transaction on CSV line {line_number}: {exc}") from exc

            if transaction.transaction_id in records:
                raise ValueError(
                    f"Duplicate transaction_id on CSV line {line_number}: "
                    f"{transaction.transaction_id}"
                )
            records[transaction.transaction_id] = transaction

    return records


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.transactions = load_transactions()
    yield


app = FastAPI(
    title="AI Payment Investigation Assistant",
    description="Explore synthetic payment transactions for investigation practice.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        transaction_count=len(request.app.state.transactions),
    )


@app.get("/transactions", response_model=list[TransactionResponse])
def list_transactions(
    request: Request,
    payment_status: Annotated[PaymentStatus | None, Query(alias="status")] = None,
    processor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[TransactionResponse]:
    transactions = request.app.state.transactions.values()
    filtered = [
        transaction
        for transaction in transactions
        if (payment_status is None or transaction.status == payment_status)
        and (processor is None or transaction.processor == processor)
    ]
    filtered.sort(key=lambda transaction: transaction.created_at)
    return [TransactionResponse.model_validate(item) for item in filtered[:limit]]


@app.get("/transactions/{transaction_id}", response_model=TransactionResponse)
def get_transaction(request: Request, transaction_id: str) -> TransactionResponse:
    transaction = request.app.state.transactions.get(transaction_id)
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction '{transaction_id}' was not found",
        )
    return TransactionResponse.model_validate(transaction)


@app.post("/transactions/reload", response_model=ReloadResponse)
def reload_transactions(request: Request, response: Response) -> ReloadResponse:
    try:
        records = load_transactions()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    request.app.state.transactions = records
    response.status_code = status.HTTP_200_OK
    return ReloadResponse(loaded=len(records), source=DATA_PATH.name)
