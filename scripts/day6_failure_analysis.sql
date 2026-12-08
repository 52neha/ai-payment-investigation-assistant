-- Day 6: practice SQL grouping and conditional aggregation.
-- Run this after importing data/synthetic/transactions.csv.

-- 1. Overall volumes and failure rate by processor.
SELECT
    processor,
    COUNT(*) AS total_attempts,
    COUNT(*) FILTER (WHERE status = 'failed') AS failed_attempts,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status = 'failed') / NULLIF(COUNT(*), 0),
        2
    ) AS failure_rate_percent
FROM transactions
GROUP BY processor
ORDER BY failure_rate_percent DESC, processor;

-- 2. Failure patterns by processor and error code.
SELECT
    processor,
    error_code,
    COUNT(*) AS failure_count,
    MIN(created_at) AS first_seen,
    MAX(created_at) AS last_seen
FROM transactions
WHERE status = 'failed'
GROUP BY processor, error_code
ORDER BY failure_count DESC, processor, error_code;

-- 3. Failure rates by payment method.
SELECT
    payment_method,
    COUNT(*) AS total_attempts,
    COUNT(*) FILTER (WHERE status = 'failed') AS failed_attempts,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status = 'failed') / NULLIF(COUNT(*), 0),
        2
    ) AS failure_rate_percent
FROM transactions
GROUP BY payment_method
ORDER BY failure_rate_percent DESC, payment_method;

-- 4. Inspect retries. Each row is one synthetic payment attempt.
SELECT
    transaction_id,
    attempt_number,
    created_at,
    status,
    processor,
    error_code
FROM transactions
WHERE attempt_number > 1
ORDER BY created_at;
