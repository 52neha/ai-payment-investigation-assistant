# Processor timeout triage

Procedure ID: PROC-PAY-001

When payment attempts time out, inspect processor health and compare timeout counts across the same time window. Check whether the affected processor has elevated latency or a known incident. Compare a small sample of transaction timestamps and request identifiers with processor telemetry. Avoid retrying an attempt until its outcome is known; a timeout can occur after the processor has accepted the request. Escalate with timestamps, processor name, and synthetic request references.
