# Issuer unavailable and retry review

Procedure ID: PROC-PAY-002

For issuer unavailable responses, group attempts by payment reference and inspect attempt order and timestamps. Confirm that retries use the same idempotency key and follow the configured backoff. Do not treat repeated failures as separate customer intent. Check issuer or processor status for the time window and follow the approved retry policy. Escalate persistent failures with the error code, processor, and attempt history.
