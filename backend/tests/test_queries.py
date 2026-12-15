import pytest

from kubeopt import queries


def test_all_queries_has_six_named_queries():
    result = queries.all_queries("workloads")
    assert set(result) == {
        "cpu_usage",
        "memory_usage",
        "cpu_request",
        "cpu_limit",
        "memory_request",
        "memory_limit",
    }


def test_queries_use_the_given_namespace():
    for query in queries.all_queries("team-a").values():
        assert 'namespace="team-a"' in query


def test_cpu_usage_uses_rate_and_skips_pause_containers():
    query = queries.cpu_usage("workloads")
    assert "rate(" in query
    assert 'container!=""' in query


@pytest.mark.parametrize("bad", ['bad"ns', "UPPER", "", "a b", "-start"])
def test_invalid_namespace_is_rejected(bad):
    with pytest.raises(ValueError):
        queries.cpu_usage(bad)
