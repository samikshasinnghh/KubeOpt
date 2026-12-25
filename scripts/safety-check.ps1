# Safety check: apply a recommended request to ONE workload in the kind cluster,
# watch it, then restore the original requests. A manual test harness: KubeOpt
# itself never changes a cluster. Without -Apply it only does a server-side dry run.
param(
    [string]$Workload = "steady",
    [string]$CpuRequest = "100m",
    [string]$MemoryRequest = "48Mi",
    [int]$WaitSeconds = 120,
    [switch]$Apply
)
$ErrorActionPreference = "Continue"
$ns = "workloads"
$log = Join-Path $env:USERPROFILE "kubeopt-safety.log"

function K { kubectl --context kind-kubeopt @args }
function Say($m) {
    $line = "$(Get-Date -Format 's') $m"
    Write-Host $line
    $line | Out-File -FilePath $log -Append -Encoding utf8
}

$origCpu = K get deploy $Workload -n $ns -o "jsonpath={.spec.template.spec.containers[0].resources.requests.cpu}"
$origMem = K get deploy $Workload -n $ns -o "jsonpath={.spec.template.spec.containers[0].resources.requests.memory}"
if (-not $origCpu -or -not $origMem) {
    Say "failed: could not read the current requests of $Workload"
    exit 1
}
Say "workload $Workload, current requests cpu=$origCpu memory=$origMem, test requests cpu=$CpuRequest memory=$MemoryRequest"
Set-Content -Path (Join-Path $env:USERPROFILE "kubeopt-safety-original-$Workload.txt") -Value "cpu=$origCpu,memory=$origMem"

K rollout status deploy/$Workload -n $ns --timeout=30s | Out-Null
if ($LASTEXITCODE -ne 0) {
    Say "failed: $Workload is not healthy before the test, nothing changed"
    exit 1
}

$req = "cpu=$CpuRequest,memory=$MemoryRequest"
$dry = K set resources deploy/$Workload -n $ns -c $Workload --requests=$req --dry-run=server -o "jsonpath={.spec.template.spec.containers[0].resources}"
if ($LASTEXITCODE -ne 0) {
    Say "failed: dry run rejected the change: $dry"
    exit 1
}
Say "dry run accepted: $dry"
if (-not $Apply) {
    Say "dry run only, nothing changed. Add -Apply to run the test."
    exit 0
}

$failed = $false
try {
    Say "applying test requests"
    K set resources deploy/$Workload -n $ns -c $Workload --requests=$req | Out-Null
    K rollout status deploy/$Workload -n $ns --timeout=120s
    if ($LASTEXITCODE -ne 0) { $failed = $true; Say "FAIL: rollout did not finish" }
    Say "watching for $WaitSeconds seconds"
    Start-Sleep -Seconds $WaitSeconds
    $all = (K get pods -n $ns -l app=$Workload -o json | Out-String | ConvertFrom-Json).items
    $pod = $all | Where-Object { -not $_.metadata.deletionTimestamp } | Sort-Object { $_.metadata.creationTimestamp } | Select-Object -Last 1
    if (-not $pod) {
        $failed = $true
        Say "FAIL: no live pod found"
    } else {
        $cs = $pod.status.containerStatuses[0]
        $restarts = [int]$cs.restartCount
        $reason = $cs.lastState.terminated.reason
        Say "pod $($pod.metadata.name): phase=$($pod.status.phase) ready=$($cs.ready) restarts=$restarts last_termination=$reason qos=$($pod.status.qosClass)"
        if (-not $cs.ready) { $failed = $true; Say "FAIL: container not ready" }
        if ($restarts -gt 0) { $failed = $true; Say "FAIL: container restarted" }
        if ($reason -eq "OOMKilled") { $failed = $true; Say "FAIL: OOMKilled" }
        $events = (K get events -n $ns --field-selector type=Warning -o json | Out-String | ConvertFrom-Json).items | Where-Object { $_.involvedObject.name -eq $pod.metadata.name }
        Say "warning events for this pod: $(@($events).Count)"
        foreach ($e in $events) { Say "  event: $($e.reason) $($e.message)" }
    }
} finally {
    Say "restoring original requests cpu=$origCpu memory=$origMem"
    $orig = "cpu=$origCpu,memory=$origMem"
    K set resources deploy/$Workload -n $ns -c $Workload --requests=$orig | Out-Null
    K rollout status deploy/$Workload -n $ns --timeout=120s
    if ($LASTEXITCODE -ne 0) {
        $failed = $true
        Say "WARNING: restore not confirmed, run: kubectl --context kind-kubeopt apply -f deploy/k8s/workload-$Workload.yaml"
    } else {
        Say "restored"
    }
}
if ($failed) { Say "RESULT: FAIL"; exit 1 }
Say "RESULT: PASS"
exit 0