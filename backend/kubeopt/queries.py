"""PromQL queries the collector runs for one namespace."""

import re

_NAMESPACE_PATTERN = re.compile(r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$")
_GROUP = "sum by (namespace, pod, container)"


def _check_namespace(namespace: str) -> str:
    if not _NAMESPACE_PATTERN.match(namespace):
        raise ValueError(f"Invalid namespace name: {namespace!r}")
    return namespace


def _usage_selector(namespace: str) -> str:
    return '{namespace="' + _check_namespace(namespace) + '",container!=""}'


def _resource_selector(namespace: str, resource: str) -> str:
    return (
        '{namespace="'
        + _check_namespace(namespace)
        + '",container!="",resource="'
        + resource
        + '"}'
    )


def cpu_usage(namespace: str) -> str:
    selector = _usage_selector(namespace)
    return _GROUP + " (rate(container_cpu_usage_seconds_total" + selector + "[2m]))"


def memory_usage(namespace: str) -> str:
    selector = _usage_selector(namespace)
    return _GROUP + " (container_memory_working_set_bytes" + selector + ")"


def requests(namespace: str, resource: str) -> str:
    selector = _resource_selector(namespace, resource)
    return _GROUP + " (kube_pod_container_resource_requests" + selector + ")"


def limits(namespace: str, resource: str) -> str:
    selector = _resource_selector(namespace, resource)
    return _GROUP + " (kube_pod_container_resource_limits" + selector + ")"


def all_queries(namespace: str) -> dict:
    return {
        "cpu_usage": cpu_usage(namespace),
        "memory_usage": memory_usage(namespace),
        "cpu_request": requests(namespace, "cpu"),
        "cpu_limit": limits(namespace, "cpu"),
        "memory_request": requests(namespace, "memory"),
        "memory_limit": limits(namespace, "memory"),
    }
