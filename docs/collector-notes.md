# Collector notes

Phase 6: a Python collector that reads usage, requests and limits from Prometheus and returns one Pandas table. Every number below is from the local kind cluster and the four sample workloads, so it shows the method, not general findings.

## The pieces

- backend/kubeopt/prometheus_client.py: PrometheusClient.query_range() asks Prometheus for a time range and returns a list of Sample records. Any failure (unreachable, HTTP error, bad JSON, error status) raises PrometheusError.
- backend/kubeopt/queries.py: builds the six PromQL queries for a namespace. Namespace names are checked against the Kubernetes naming pattern before they go into a query.
- backend/kubeopt/collector.py: collect() runs the six queries and merges them into one table.

## The six queries

Each is summed by namespace, pod and container.

- cpu_usage: rate() of container_cpu_usage_seconds_total over a 2 minute window.
- memory_usage: container_memory_working_set_bytes.
- cpu_request, memory_request: kube_pod_container_resource_requests.
- cpu_limit, memory_limit: kube_pod_container_resource_limits.

Usage comes from cAdvisor. Requests and limits come from kube-state-metrics. The 2 minute window is needed because Prometheus scrapes cAdvisor once a minute here.

## The table

Columns: timestamp, namespace, pod, container, workload, cpu_usage_cores, memory_usage_bytes, cpu_request_cores, cpu_limit_cores, memory_request_bytes, memory_limit_bytes.

- Usage tables are joined with an outer join, so a moment with only CPU or only memory is kept.
- Requests and limits are attached with a left join, so a container with no limit keeps its rows and gets an empty limit.
- A 10 minute collection at 60 second steps gave 44 rows (4 Pods x 11 points) and no missing values (measured).

## Checked against the cluster

Requests and limits read through Prometheus matched the values in the workload YAML files exactly (measured). Example: memory-heavy request 268435456 bytes, limit 402653184 bytes.

## Limits and open questions

- The workload name is the Pod name with its last two parts removed. This works for Deployments only. StatefulSets, DaemonSets and bare Pods need a proper owner lookup later.
- The data is one sample per minute, so short bursts are averaged away (see workload-notes.md).
- One earlier run returned 39 CPU samples where 44 were expected, and a later run returned 44. I have not found the reason.
- The collector reads only what Prometheus still holds: 2 days of retention, lost if the server Pod restarts. Phase 7 stores history permanently in PostgreSQL.
- Tests use a fake Prometheus (httpx.MockTransport), so they run without the cluster. They cover the client, the queries and the table merge, including a missing-limits case.
