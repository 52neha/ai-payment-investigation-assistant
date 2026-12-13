# Possible duplicate successful payment review

Procedure ID: PROC-PAY-003

When multiple successful attempts share a payment reference and amount, treat the result as a review candidate. Compare processor transaction identifiers and settlement records to confirm whether more than one capture occurred. Do not automatically reverse, refund, or retry a payment based only on an application log. Record the evidence and route the case to an authorized payments analyst.
