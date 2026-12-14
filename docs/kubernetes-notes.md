# Kubernetes notes

## Pod, Deployment, Service
- Pod: the smallest thing Kubernetes runs. It wraps one container. A bare Pod is not managed, so when I deleted it, it stayed gone.
- Deployment (and ReplicaSet): a Deployment says "keep N copies running". It creates a ReplicaSet, and the ReplicaSet creates the Pods and replaces any that die. When I deleted one Pod, a new one appeared within a second.
- Service and port-forward: Pod IPs change when Pods are replaced, so a Service gives a group of Pods one stable address. It finds them by label. A ClusterIP Service is only reachable inside the cluster, so kubectl port-forward opens a temporary tunnel from my laptop.
- Namespace: a named folder inside the cluster. The same name can exist in two namespaces without clashing. I used demo for my practice work.

## ConfigMap and Secret
- ConfigMap: holds settings such as LOG_LEVEL outside the image, so I can change settings without rebuilding. The Pod reads them as environment variables.
- Secret, and why it is not truly secret: a Secret is only base64-encoded, which anyone can decode in one line (I decoded my test password). So I never commit Secret files to git, and I create them straight in the cluster.

## Requests and limits
- Request: what a Pod asks for. The scheduler uses it to choose a node. It is a reservation, not a cap, and it is based on what the Pod asks for, not what it uses.
- Limit: the ceiling while running. The node enforces it. Going over it has a different result for memory and for CPU.
- QoS classes: BestEffort means no requests or limits (first to be killed under memory pressure). Burstable means requests are lower than limits. Guaranteed means requests equal limits for both CPU and memory (last to be killed).

## What I saw in the cluster (measured, kind cluster, 2 nodes)
- Worker allocatable memory was 7909796Ki. A 100Gi request stayed Pending with Insufficient memory.
- One 4Gi request took the worker from 2% to 55% of memory requests, and a second 4Gi Pod stayed Pending.
- A container using about 300 MB against a 128Mi limit ended OOMKilled with exit code 137 and went into CrashLoopBackOff.
- A busy loop with a 200m CPU limit used about 0.2 of a core, was throttled in nearly every 100 ms period, and was never killed.

## Throttling vs OOM kill
- Why memory limits kill and CPU limits slow things down: memory that a container holds cannot be taken back without ending the container, so going over the limit means a kill. CPU is time-shared, so Kubernetes can simply pause the container for part of each 100 ms slice. It stays alive but runs slower.
- What each looks like in kubectl: an OOM kill shows Reason OOMKilled, Exit Code 137, a rising Restart Count and later CrashLoopBackOff. Throttling shows nothing in kubectl get pods. The Pod stays Running with 0 restarts, and I only saw it in nr_throttled and throttled_usec in the cgroup cpu.stat file.

## Why this matters for KubeOpt
- What over-requesting costs: the scheduler reserves the requested amount even if it is unused. One idle Pod holding 4Gi blocked a second Pod on a nearly idle node, so cost and capacity are wasted.
- What too-low limits cost: too-low memory limits cause OOM kills and restarts. Too-low CPU limits cause silent slowness through throttling.
- Why I must not claim savings without a backtest: a recommendation is only a prediction until it is replayed against real historical usage. Savings must be labelled as calculated or predicted, and only measured results can be called measured.
