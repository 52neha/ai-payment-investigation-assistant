[CmdletBinding()]
param(
    [string]$ApiUrl = "http://127.0.0.1:8000",
    [string[]]$TransactionIds = @(
        "txn_synth_timeout_01",
        "txn_synth_timeout_02",
        "txn_synth_timeout_03",
        "txn_synth_timeout_04",
        "txn_synth_timeout_05",
        "txn_synth_timeout_06",
        "txn_synth_timeout_07",
        "txn_synth_timeout_08"
    ),
    [string]$Question = "What should we check for this processor timeout burst?",
    [ValidateRange(1, 10)]
    [int]$TopK = 3
)

$payload = @{
    transaction_ids = $TransactionIds
    question = $Question
    top_k = $TopK
} | ConvertTo-Json -Depth 5

$request = @{
    Uri = "$($ApiUrl.TrimEnd('/'))/investigations/workflow"
    Method = "Post"
    ContentType = "application/json"
    Body = $payload
}

$result = Invoke-RestMethod @request

Write-Output "Investigation ID: $($result.investigation_id)"
Write-Output ""
Write-Output $result.answer
