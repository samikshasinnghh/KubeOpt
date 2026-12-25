# Safety evaluation in kind (Phase 16)

scripts/safety-check.ps1 is a manual test harness. KubeOpt itself never changes
a cluster in v1. The script applies one recommended request to one workload in
the kind cluster, watches the new pod, then restores the original requests. It
restores even after an error. Without -Apply it only does a server-side dry run.

Checks after the change: the rollout finishes, the container is ready, there are
no restarts, the last termination reason is not OOMKilled, and there are no
warning events for the pod. The result goes to kubeopt-safety.log in the user
profile folder.

## Run on 2026-12-25 (measured)

steady, requests changed from 200m CPU and 64Mi memory to 100m and 48Mi (the
bounded numbers from the report of the same day, whose actions were "wait"
because coverage was 11%). After 120 seconds the pod was ready, with 0
restarts, QoS class Burstable and 0 warning events. The result was PASS, and
the original requests were restored.

## Limits

- Only requests are changed. A container is OOM-killed when it passes its memory
  limit, not its request, so this test cannot show OOM kills from a request
  change. Limits are not recommended or changed.
- steady is a light workload (about 3.6 MiB of memory), and 2 minutes is short.
  A PASS shows the cluster accepts the change, not that the numbers are right.
- metrics-server is not installed, so there is no live usage check, and CPU
  throttling is not measured.
- Real recommendations are still "wait", so the test values were applied
  manually and are not a recommendation to act.

## Undo

If the script is interrupted: kubectl --context kind-kubeopt apply -f
deploy/k8s/workload-steady.yaml