import pandas as pd
import pytest

from kubeopt import collect_job
from kubeopt.prometheus_client import PrometheusError


def test_main_returns_1_when_prometheus_fails(monkeypatch):
    def boom(*args, **kwargs):
        raise PrometheusError("down")

    monkeypatch.setattr(collect_job, "run", boom)

    assert collect_job.main(["--namespace", "demo"]) == 1


def test_main_returns_0_on_success(monkeypatch):
    monkeypatch.setattr(collect_job, "run", lambda *args, **kwargs: 5)

    assert collect_job.main(["--namespace", "demo"]) == 0


def test_namespace_is_required():
    with pytest.raises(SystemExit):
        collect_job.main([])


def test_run_saves_nothing_when_prometheus_has_no_data(monkeypatch):
    monkeypatch.setattr(collect_job, "collect", lambda *args, **kwargs: pd.DataFrame())

    assert collect_job.run("http://prometheus.test", "kind", "demo", 1.0, 60) == 0
