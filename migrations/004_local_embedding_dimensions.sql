-- Re-embed cached procedures with the local 384-dimensional model.
-- These vectors are derived cache data and can be recreated by the ingest command.
TRUNCATE TABLE procedure_embeddings;
DROP INDEX IF EXISTS idx_procedure_embeddings_cosine;
ALTER TABLE procedure_embeddings
    ALTER COLUMN embedding TYPE VECTOR(384)
    USING embedding::VECTOR(384);
CREATE INDEX idx_procedure_embeddings_cosine
    ON procedure_embeddings USING hnsw (embedding vector_cosine_ops);
