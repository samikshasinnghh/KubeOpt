# Kubernetes notes

My own explanations from the hands-on tasks. Replace each TODO with 2 to 3 sentences in my own words.

## Pod, Deployment, Service
- Pod: TODO
- Deployment (and ReplicaSet): TODO
- Service and port-forward: TODO
- Namespace: TODO

## ConfigMap and Secret
- ConfigMap: TODO
- Secret, and why it is not truly secret: TODO

## Requests and limits
- Request (who uses it, and when): TODO
- Limit (who enforces it): TODO
- QoS classes: BestEffort, Burstable, Guaranteed: TODO

## What I saw in the cluster (measured, kind cluster, 2 nodes)
- Worker allocatable memory was 7909796Ki; a 100Gi request stayed Pending with Insufficient memory.
- One 4Gi request took the worker from 2% to 55% of memory requests, and a second 4Gi Pod stayed Pending.
- A container using about 300 MB against a 128Mi limit ended OOMKilled with exit code 137 and went into CrashLoopBackOff.
- A busy loop with a 200m CPU limit used about 0.2 of a core, was throttled in nearly every 100 ms period, and was never killed.

## Throttling vs OOM kill
- Why memory limits kill and CPU limits slow things down: TODO
- What each looks like in kubectl: TODO

## Why this matters for KubeOpt
- What over-requesting costs: TODO
- What too-low limits cost: TODO
- Why I must not claim savings without a backtest: TODO
