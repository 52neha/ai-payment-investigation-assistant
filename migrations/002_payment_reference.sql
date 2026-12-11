-- Day 10: add a shared synthetic payment reference for grouping attempts.
ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS payment_reference TEXT;

CREATE INDEX IF NOT EXISTS idx_transactions_payment_reference
    ON transactions (payment_reference)
    WHERE payment_reference IS NOT NULL;
