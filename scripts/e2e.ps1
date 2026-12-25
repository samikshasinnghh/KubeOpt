# Read-only end-to-end check. Needs a running API with stored "workloads" data.
param([string]$Base = "http://127.0.0.1:8000")
$ErrorActionPreference = "Stop"

function Assert($ok, $name) {
    if (-not $ok) { throw "FAIL: $name" }
    "PASS: $name"
}

$s = Invoke-RestMethod "$Base/api/v1/strategies"
Assert ($s.strategies.Count -eq 2) "strategies"

$r = Invoke-RestMethod "$Base/api/v1/recommendations?namespace=workloads"
Assert ($r.count -eq 4 -and $r.synthetic -eq $false) "recommendations from stored data"

$p = Invoke-RestMethod "$Base/api/v1/replay?synthetic=true"
Assert ($p.count -eq 8 -and $p.synthetic -eq $true) "synthetic replay is labelled"

$d = Invoke-WebRequest "$Base/dashboard" -UseBasicParsing
Assert ($d.Content -match "Recommendation only") "dashboard"
