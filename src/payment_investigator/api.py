"""FastAPI endpoints for synthetic transaction investigations."""

import csv
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from psycopg import Error as PsycopgError
from pydantic import BaseModel, ConfigDict, Field, field_validator
from payment_investigator.rag import compose_grounded_answer

from payment_investigator.investigation_store import (
    save_investigation,
    load_investigation,
    list_investigations,
    count_investigations,
    get_review,
    update_review,
    review_metrics,
)

from payment_investigator.patterns import detect_patterns
from payment_investigator.models import (
    Evidence,
    InvestigationReport,
    PaymentStatus,
    Transaction,
)
from payment_investigator.workflow import run_investigation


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
    payment_reference: str | None


class HealthResponse(BaseModel):
    status: str
    transaction_count: int
    investigation_count: int


class ReloadResponse(BaseModel):
    loaded: int
    source: str


class InvestigationRequest(BaseModel):
    transaction_ids: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        min_length=1, max_length=50
    )

    @field_validator("transaction_ids")
    @classmethod
    def transaction_ids_must_be_unique(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("transaction IDs cannot be blank")
        if len(cleaned) != len(set(cleaned)):
            raise ValueError("transaction IDs must not contain duplicates")
        return cleaned



class InvestigationAnswerRequest(BaseModel):
    question: str = Field(
        default="What operational guidance applies to this incident?",
        min_length=3,
        max_length=500,
    )
    top_k: int = Field(default=3, ge=1, le=10)


class ProcedureCitationResponse(BaseModel):
    procedure_id: str
    title: str
    source: str
    chunk_id: str
    similarity: float
    excerpt: str


class InvestigationAnswerResponse(BaseModel):
    investigation_id: str
    answer: str
    transaction_citations: list[str]
    procedure_citations: list[ProcedureCitationResponse]


class InvestigationWorkflowRequest(InvestigationRequest):
    question: str = Field(
        default="What operational guidance applies to this incident?",
        min_length=3,
        max_length=500,
    )
    top_k: int = Field(default=3, ge=1, le=10)


class WorkflowProcedureCitationResponse(BaseModel):
    procedure_id: str
    title: str
    source: str
    chunk_id: str
    retrieval_score: float
    excerpt: str


class InvestigationWorkflowResponse(BaseModel):
    investigation_id: str
    answer: str
    transaction_citations: list[str]
    procedure_citations: list[WorkflowProcedureCitationResponse]

class EvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    description: str
    source: str
    transaction_ids: tuple[str, ...]


class InvestigationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    investigation_id: str
    created_at: datetime
    summary: str
    observed_facts: list[EvidenceResponse]
    detected_patterns: list[str]
    likely_explanation: str | None
    confidence: float | None
    suggested_next_steps: list[str]
    missing_evidence: list[str]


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
                    payment_reference=(row.get("payment_reference", "" ).strip() or None),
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
    description="Explore synthetic payment transactions and draft evidence-led cases.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        transaction_count=len(request.app.state.transactions),
        investigation_count=count_investigations(),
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


@app.post(
    "/investigations",
    response_model=InvestigationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_investigation(
    request: Request, payload: InvestigationRequest
) -> InvestigationResponse:
    transactions = request.app.state.transactions
    missing_ids = [
        transaction_id
        for transaction_id in payload.transaction_ids
        if transaction_id not in transactions
    ]
    if missing_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": "Some transaction IDs were not found", "ids": missing_ids},
        )

    selected = [transactions[item] for item in payload.transaction_ids]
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
        summary=(
            f"Draft investigation based on {len(selected)} synthetic transaction(s). "
            "No root cause has been inferred."
        ),
        observed_facts=evidence,
        detected_patterns=tuple(detect_patterns(selected)),
        missing_evidence=("Pattern findings are heuristic; verify them against processor records.",),
        suggested_next_steps=("Review possible duplicates against processor settlement data.",),
    )
    save_investigation(report)
    return InvestigationResponse.model_validate(report)


@app.get("/investigations/{investigation_id}", response_model=InvestigationResponse)
def get_investigation(request: Request, investigation_id: str) -> InvestigationResponse:
    entry = load_investigation(investigation_id)
    report = entry[0] if entry else None
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' was not found",
        )
    return InvestigationResponse.model_validate(report)



@app.post(
    "/investigations/{investigation_id}/answer",
    response_model=InvestigationAnswerResponse,
)
def answer_investigation(
    request: Request,
    investigation_id: str,
    payload: InvestigationAnswerRequest,
) -> InvestigationAnswerResponse:
    entry = load_investigation(investigation_id)
    report = entry[0] if entry else None
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' was not found",
        )
    try:
        answer, transaction_citations, procedure_citations = compose_grounded_answer(
            report,
            request.app.state.transactions,
            payload.question,
            top_k=payload.top_k,
        )
    except (PsycopgError, RuntimeError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Procedure retrieval is unavailable. Start PostgreSQL, apply the vector "
                "migrations, and ingest the procedure documents first."
            ),
        ) from exc

    response = InvestigationAnswerResponse(
        investigation_id=investigation_id,
        answer=answer,
        transaction_citations=transaction_citations,
        procedure_citations=procedure_citations,
    )
    save_investigation(report, response.model_dump(mode="json"))
    return response


@app.post(
    "/investigations/workflow",
    response_model=InvestigationWorkflowResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_investigation_workflow(
    request: Request,
    payload: InvestigationWorkflowRequest,
) -> InvestigationWorkflowResponse:
    try:
        state = run_investigation(
            transaction_ids=payload.transaction_ids,
            transactions=request.app.state.transactions,
            question=payload.question,
            top_k=payload.top_k,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (PsycopgError, RuntimeError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Procedure retrieval is unavailable. Start PostgreSQL, apply the vector "
                "migrations, and ingest the procedure documents first."
            ),
        ) from exc

    report = state["report"]
    response = InvestigationWorkflowResponse(
        investigation_id=report.investigation_id,
        answer=state["answer"],
        transaction_citations=state["transaction_citations"],
        procedure_citations=[
            WorkflowProcedureCitationResponse(
                procedure_id=item["procedure_id"],
                title=item["title"],
                source=item["source"],
                chunk_id=item["chunk_id"],
                retrieval_score=item["similarity"],
                excerpt=item["excerpt"],
            )
            for item in state["procedure_citations"]
        ],
    )
    save_investigation(report, response.model_dump(mode="json"))
    return response



@app.get("/investigation-history")
def investigation_history():
    return list_investigations()


@app.get("/investigation-history/{investigation_id}")
def investigation_history_detail(investigation_id: str):
    entry = load_investigation(investigation_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    report, answer_payload = entry
    return {
        "report": InvestigationResponse.model_validate(report).model_dump(mode="json"),
        "answer": answer_payload,
    }

class ReviewUpdate(BaseModel):
    status: Literal["awaiting_review", "confirmed", "dismissed"]
    note: str = Field(default="", max_length=1000)


@app.get("/investigation-history/{investigation_id}/review")
def read_review(investigation_id: str):
    review = get_review(investigation_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return review


@app.post("/investigation-history/{investigation_id}/review")
def save_review(investigation_id: str, payload: ReviewUpdate):
    try:
        return update_review(investigation_id, payload.status, payload.note)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Investigation not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/investigation-metrics")
def investigation_metrics():
    return review_metrics()
