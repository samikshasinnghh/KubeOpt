# Monitoring notes

These notes cover Phase 4: reading usage and requests from Prometheus on the local kind cluster. Every number below comes from one idle snapshot, so treat them as examples of the method, not as general findings.

## Where each number comes from

- Usage (CPU and memory) comes from cAdvisor, scraped by Prometheus as the job kubernetes-nodes-cadvisor.
- Requests and limits come from kube-state-metrics, for example kube_pod_container_resource_requests.
- Add container!="" to usage queries to drop the pause containers, which have no container name.
- container_cpu_usage_seconds_total is a counter that only goes up, so always wrap it in rate() to get cores used.
- container_memory_working_set_bytes is the memory figure used here. It is a gauge, so no rate() is needed.

## The ratio queries

Both queries use sum by (pod) on each side so the two sides have the same label and can be divided.

Memory used divided by memory requested:

    sum by (pod) (container_memory_working_set_bytes{namespace="default",pod=~"oversized-.*",container!=""}) / sum by (pod) (kube_pod_container_resource_requests{namespace="default",pod=~"oversized-.*",resource="memory"})

CPU used (5 minute rate) divided by CPU requested:

    sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="default",pod=~"oversized-.*",container!=""}[5m])) / sum by (pod) (kube_pod_container_resource_requests{namespace="default",pod=~"oversized-.*",resource="cpu"})

## Results (one idle snapshot, kind cluster)

Workload: Deployment oversized, 2 nginx:1.27 Pods, requests 500m CPU / 512Mi memory.

- Memory ratio, Pod oversized-74f9b5df59-8c8xm: 0.0136871337890625 (calculated), about 1.4 percent of the request.
- Memory ratio, Pod oversized-74f9b5df59-fdfkh: 0.01369476318359375 (calculated), about 1.4 percent of the request.
- CPU ratio, both Pods: 0 (measured as a 5 minute rate), because the Pods were idle.

## What this does and does not tell us

- It shows the Pods ask for far more memory than they used at this moment.
- It does not prove the request can be cut. One idle snapshot says nothing about peaks, spikes or daily patterns.
- A CPU ratio of 0 means idle in that window, not that the app needs no CPU.
- KubeOpt will need history over time (percentiles, peaks) before it recommends anything. That is what the next phases build.

## Gotchas

- Persistence is off for Prometheus, so restarting the server Pod wipes the data.
- Retention is set to 2 days.
- After a Docker Desktop restart, wait a couple of minutes before queries return data.
