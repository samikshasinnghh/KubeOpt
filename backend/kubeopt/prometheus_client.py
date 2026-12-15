"""Small client for the Prometheus HTTP API."""

from dataclasses import dataclass

import httpx


class PrometheusError(Exception):
    """Raised when Prometheus cannot be reached or returns an error."""


@dataclass(frozen=True)
class Sample:
    """One value of one series at one moment (unix seconds)."""

    labels: dict
    timestamp: float
    value: float


class PrometheusClient:
    def __init__(self, base_url: str, timeout: float = 10.0, transport=None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport

    def _get(self, path: str, params: dict) -> dict:
        try:
            with httpx.Client(
                timeout=self.timeout, transport=self._transport
            ) as client:
                response = client.get(self.base_url + path, params=params)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise PrometheusError(f"Prometheus request failed: {exc}") from exc
        if body.get("status") != "success":
            raise PrometheusError(f"Prometheus returned an error: {body}")
        return body["data"]

    def query_range(
        self, query: str, start: float, end: float, step_seconds: int
    ) -> list[Sample]:
        """Return one Sample per series per step between start and end."""
        data = self._get(
            "/api/v1/query_range",
            {"query": query, "start": start, "end": end, "step": step_seconds},
        )
        samples = []
        for series in data["result"]:
            for timestamp, value in series["values"]:
                samples.append(
                    Sample(
                        labels=series["metric"],
                        timestamp=float(timestamp),
                        value=float(value),
                    )
                )
        return samples
