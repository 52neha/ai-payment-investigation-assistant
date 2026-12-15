"""Embed synthetic procedures locally and store/search them with pgvector."""

import argparse
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pgvector import Vector
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from payment_investigator.retrieval import PROCEDURES_PATH, Procedure, load_procedures


EMBEDDING_DIMENSIONS = 384
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_DATABASE_URL = (
    "postgresql://payment_app:local_dev_only@localhost:5433/payment_investigator"
)
CHUNK_WORDS = 180
CHUNK_OVERLAP_WORDS = 30


@dataclass(frozen=True, slots=True)
class ProcedureChunk:
    chunk_id: str
    procedure: Procedure
    chunk_index: int
    text: str


def chunk_procedure(procedure: Procedure) -> list[ProcedureChunk]:
    """Split a runbook into overlapping word chunks while preserving its title."""
    words = (procedure.title + "\n" + procedure.content).split()
    chunks: list[ProcedureChunk] = []
    start = 0
    chunk_index = 0
    while start < len(words):
        end = min(start + CHUNK_WORDS, len(words))
        chunks.append(
            ProcedureChunk(
                chunk_id=f"{procedure.procedure_id}:{chunk_index:04d}",
                procedure=procedure,
                chunk_index=chunk_index,
                text=" ".join(words[start:end]),
            )
        )
        if end == len(words):
            break
        start = end - CHUNK_OVERLAP_WORDS
        chunk_index += 1
    return chunks


@lru_cache(maxsize=1)
def load_embedding_model() -> tuple[SentenceTransformer, str]:
    """Load the local sentence embedding model, downloading it on first use."""
    load_dotenv()
    model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL).strip()
    model = SentenceTransformer(model_name, device="cpu")
    dimensions = model.get_sentence_embedding_dimension()
    if dimensions != EMBEDDING_DIMENSIONS:
        raise ValueError(
            f"Expected a {EMBEDDING_DIMENSIONS}-dimension model for this database, "
            f"but '{model_name}' returns {dimensions} dimensions."
        )
    return model, model_name


def database_url() -> str:
    load_dotenv()
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def ingest_procedures() -> int:
    """Embed runbook chunks and upsert their source text and vectors in Postgres."""
    procedures = load_procedures(PROCEDURES_PATH)
    chunks = [chunk for procedure in procedures for chunk in chunk_procedure(procedure)]
    model, model_name = load_embedding_model()
    vectors = model.encode(
        [chunk.text for chunk in chunks],
        normalize_embeddings=True,
        show_progress_bar=True,
    ).tolist()

    with psycopg.connect(database_url()) as connection:
        register_vector(connection)
        with connection.cursor() as cursor:
            for procedure in procedures:
                cursor.execute(
                    """
                    INSERT INTO procedures (procedure_id, title, content, source_name)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (procedure_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        content = EXCLUDED.content,
                        source_name = EXCLUDED.source_name,
                        updated_at = NOW()
                    """,
                    (
                        procedure.procedure_id,
                        procedure.title,
                        procedure.content,
                        procedure.source,
                    ),
                )
                cursor.execute(
                    "DELETE FROM procedure_embeddings WHERE procedure_id = %s",
                    (procedure.procedure_id,),
                )

            for chunk, vector in zip(chunks, vectors):
                cursor.execute(
                    """
                    INSERT INTO procedure_embeddings
                        (chunk_id, procedure_id, title, content, source_name,
                         chunk_index, embedding_model, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        content = EXCLUDED.content,
                        source_name = EXCLUDED.source_name,
                        chunk_index = EXCLUDED.chunk_index,
                        embedding_model = EXCLUDED.embedding_model,
                        embedding = EXCLUDED.embedding
                    """,
                    (
                        chunk.chunk_id,
                        chunk.procedure.procedure_id,
                        chunk.procedure.title,
                        chunk.text,
                        chunk.procedure.source,
                        chunk.chunk_index,
                        model_name,
                        Vector(vector),
                    ),
                )
    return len(chunks)


def search_procedures(query: str, top_k: int = 3) -> list[tuple]:
    """Embed a question and return nearest procedure chunks by cosine distance."""
    if top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20")
    model, model_name = load_embedding_model()
    query_vector = Vector(
        model.encode(query, normalize_embeddings=True, show_progress_bar=False).tolist()
    )

    with psycopg.connect(database_url()) as connection:
        register_vector(connection)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT chunk_id, procedure_id, title, content, source_name,
                       1 - (embedding <=> %s) AS cosine_similarity
                FROM procedure_embeddings
                WHERE embedding_model = %s
                ORDER BY embedding <=> %s
                LIMIT %s
                """,
                (query_vector, model_name, query_vector, top_k),
            )
            return cursor.fetchall()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Embed and search synthetic payment procedures with local vectors."
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("ingest", help="Create embeddings and save procedure chunks")
    search_parser = subcommands.add_parser("search", help="Search stored procedure vectors")
    search_parser.add_argument("query", nargs="+", help="Investigation question")
    search_parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    if args.command == "ingest":
        count = ingest_procedures()
        print(f"Stored {count} locally embedded procedure chunks in pgvector.")
        return

    matches = search_procedures(" ".join(args.query), top_k=args.top_k)
    if not matches:
        print("No matching procedure chunks found. Run the ingest command first.")
        return
    for chunk_id, procedure_id, title, content, source, similarity in matches:
        print(f"\n{procedure_id} — {title} (similarity={similarity:.3f})")
        print(f"Citation: {source} [{chunk_id}]")
        print(content)


if __name__ == "__main__":
    main()


