-- Initial schema for the synthetic payment investigation assistant.
-- All payment-like records in this project are synthetic.

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    status TEXT NOT NULL CHECK (status IN ('succeeded', 'failed', 'pending')),
    payment_method TEXT NOT NULL,
    processor TEXT NOT NULL,
    attempt_number INTEGER NOT NULL DEFAULT 1 CHECK (attempt_number >= 1),
    error_code TEXT,
    CHECK (status <> 'failed' OR error_code IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_transactions_created_at
    ON transactions (created_at);
CREATE INDEX IF NOT EXISTS idx_transactions_processor_status_created_at
    ON transactions (processor, status, created_at);
CREATE INDEX IF NOT EXISTS idx_transactions_error_code
    ON transactions (error_code) WHERE error_code IS NOT NULL;

CREATE TABLE IF NOT EXISTS investigations (
    investigation_id TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'awaiting_review', 'confirmed', 'dismissed')),
    summary TEXT NOT NULL DEFAULT '',
    likely_explanation TEXT,
    confidence NUMERIC(4, 3)
        CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 1),
    observed_facts JSONB NOT NULL DEFAULT '[]'::jsonb,
    detected_patterns JSONB NOT NULL DEFAULT '[]'::jsonb,
    suggested_next_steps JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_evidence JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS investigation_transactions (
    investigation_id TEXT NOT NULL REFERENCES investigations(investigation_id)
        ON DELETE CASCADE,
    transaction_id TEXT NOT NULL REFERENCES transactions(transaction_id)
        ON DELETE RESTRICT,
    PRIMARY KEY (investigation_id, transaction_id)
);

CREATE TABLE IF NOT EXISTS procedures (
    procedure_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source_name TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
