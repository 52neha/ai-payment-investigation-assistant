"""Persist investigation reports and answers in PostgreSQL."""

from dataclasses import asdict

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter

from payment_investigator.models import InvestigationReport
from payment_investigator.vector_store import database_url

report_adapter = TypeAdapter(InvestigationReport)


def save_investigation(report, answer_payload=None):
    with psycopg.connect(database_url()) as connection:
        connection.execute(
            """
            INSERT INTO investigations (
                investigation_id, created_at, summary,
                likely_explanation, confidence, observed_facts,
                detected_patterns, suggested_next_steps,
                missing_evidence, citations, answer_payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (investigation_id) DO UPDATE
            SET answer_payload = COALESCE(
                EXCLUDED.answer_payload, investigations.answer_payload
            )
            """,
            (
                report.investigation_id,
                report.created_at,
                report.summary,
                report.likely_explanation,
                report.confidence,
                Jsonb([asdict(item) for item in report.observed_facts]),
                Jsonb(list(report.detected_patterns)),
                Jsonb(list(report.suggested_next_steps)),
                Jsonb(list(report.missing_evidence)),
                Jsonb([asdict(item) for item in report.citations]),
                Jsonb(answer_payload) if answer_payload is not None else None,
            ),
        )


def load_investigation(investigation_id):
    with psycopg.connect(database_url(), row_factory=dict_row) as connection:
        row = connection.execute(
            """
            SELECT investigation_id, created_at, summary,
                   likely_explanation, confidence, observed_facts,
                   detected_patterns, suggested_next_steps,
                   missing_evidence, citations, answer_payload
            FROM investigations
            WHERE investigation_id = %s
            """,
            (investigation_id,),
        ).fetchone()

    if row is None:
        return None

    answer_payload = row.pop("answer_payload")
    return report_adapter.validate_python(row), answer_payload


def list_investigations():
    with psycopg.connect(database_url(), row_factory=dict_row) as connection:
        return connection.execute(
            """
            SELECT investigation_id, created_at, summary, status
            FROM investigations
            ORDER BY created_at DESC
            LIMIT 100
            """
        ).fetchall()

def count_investigations():
    with psycopg.connect(database_url()) as connection:
        return connection.execute("SELECT COUNT(*) FROM investigations").fetchone()[0]

def get_review(investigation_id):
    with psycopg.connect(database_url(), row_factory=dict_row) as connection:
        return connection.execute(
            """
            SELECT investigation_id, status, review_note, reviewed_at
            FROM investigations WHERE investigation_id = %s
            """,
            (investigation_id,),
        ).fetchone()


def update_review(investigation_id, status, note):
    allowed = {
        "draft": {"awaiting_review"},
        "awaiting_review": {"confirmed", "dismissed"},
    }
    with psycopg.connect(database_url(), row_factory=dict_row) as connection:
        row = connection.execute(
            "SELECT status FROM investigations WHERE investigation_id = %s FOR UPDATE",
            (investigation_id,),
        ).fetchone()
        if row is None:
            raise LookupError(investigation_id)
        if status not in allowed.get(row["status"], set()):
            raise ValueError("This status change is not allowed.")
        return connection.execute(
            """
            UPDATE investigations
            SET status = %s, review_note = %s,
                reviewed_at = CASE WHEN %s IN ('confirmed', 'dismissed')
                                   THEN NOW() ELSE NULL END
            WHERE investigation_id = %s
            RETURNING investigation_id, status, review_note, reviewed_at
            """,
            (status, note, status, investigation_id),
        ).fetchone()
