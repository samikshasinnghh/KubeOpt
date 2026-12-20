# One collection run: copy the last 48 hours from Prometheus into PostgreSQL.
# Needs Docker Desktop, the kubeopt-db container and the kind cluster to be running.
# Uses its own port (19090) so it never depends on a port-forward opened by hand.
$ErrorActionPreference = "Continue"
$log = Join-Path $env:USERPROFILE "kubeopt-collect.log"
$port = 19090
Set-Location "C:\Users\samik\kubeopt"
$env:PYTHONPATH = "backend"

function Write-Log($message) {
    "$(Get-Date -Format 's') $message" | Out-File -FilePath $log -Append -Encoding utf8
}

Write-Log "start"

if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Write-Log "failed: port $port is already in use"
    exit 1
}

$forward = Start-Process kubectl -ArgumentList "--context", "kind-kubeopt", "port-forward", "-n", "monitoring", "svc/prometheus-server", "${port}:80" -WindowStyle Hidden -PassThru
$null = $forward.Handle
try {
    $ready = $false
    for ($i = 0; $i -lt 20; $i++) {
        if ($forward.HasExited) {
            Write-Log "failed: port-forward exited with code $($forward.ExitCode)"
            exit 1
        }
        try {
            Invoke-RestMethod "http://localhost:$port/-/ready" -TimeoutSec 3 | Out-Null
            $ready = $true
            break
        } catch {
            Start-Sleep -Seconds 3
        }
    }
    if (-not $ready) {
        Write-Log "failed: Prometheus not reachable on port $port"
        exit 1
    }
    $output = & ".\.venv\Scripts\python.exe" -m kubeopt.collect_job --namespace workloads --hours 48 --prometheus-url "http://localhost:$port" 2>&1
    $code = $LASTEXITCODE
    $output | ForEach-Object { Write-Log "$_" }
    Write-Log "finished with exit code $code"
    exit $code
} finally {
    if ($forward -and -not $forward.HasExited) {
        Stop-Process -Id $forward.Id -ErrorAction SilentlyContinue
    }
}
