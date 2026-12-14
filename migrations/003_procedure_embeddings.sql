-- Day 12: pgvector table for local sentence-transformer procedure embeddings.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS procedure_embeddings (
    chunk_id TEXT PRIMARY KEY,
    procedure_id TEXT NOT NULL REFERENCES procedures(procedure_id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source_name TEXT NOT NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    embedding_model TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (procedure_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_procedure_embeddings_cosine
    ON procedure_embeddings USING hnsw (embedding vector_cosine_ops);
