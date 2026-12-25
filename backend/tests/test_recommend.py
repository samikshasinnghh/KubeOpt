import pandas as pd

from kubeopt.recommend import format_report
from kubeopt.recommendations import COLUMNS


def make_result(reasons="only 100 recorded minutes (need at least 360)"):
    row = {column: float("nan") for column in COLUMNS}
    row.update(
        {
            "workload": "alpha",
            "container": "app",
            "status": "insufficient",
            "reasons": reasons,
            "cpu_action": "none",
            "memory_action": "none",
            "basis": "Example basis text.",
            "caveats": "Example caveat text.",
            "cpu_bound": "none",
            "memory_bound": "none",
        }
    )
    return pd.DataFrame([row], columns=COLUMNS)


def make_bounded_result(cpu_bound="peak_floor", memory_bound="none"):
    result = make_result()
    result["status"] = "ok"
    result["cpu_unbounded_cores"] = 0.17
    result["memory_unbounded_mib"] = 128.0
    result["cpu_bound"] = cpu_bound
    result["memory_bound"] = memory_bound
    return result


def test_compact_report_has_table_and_footer():
    report = format_report(make_result())
    assert "alpha" in report
    assert "cpu_rec" in report
    assert "Recommendations only" in report
    assert "Example caveat text." not in report


def test_detail_report_adds_reasons_caveats_and_basis():
    report = format_report(make_result(), detail=True)
    assert "only 100 recorded minutes" in report
    assert "Example caveat text." in report
    assert "Basis: Example basis text." in report


def test_empty_result_gives_message():
    report = format_report(pd.DataFrame(columns=COLUMNS))
    assert report == "No stored data found for this cluster and namespace."


def test_detail_shows_bound_and_unbounded_value():
    report = format_report(make_bounded_result(), detail=True)
    assert "bounds: cpu peak_floor (unbounded 0.17 cores)" in report


def test_detail_says_none_applied_when_numbers_have_no_bound():
    report = format_report(make_bounded_result(cpu_bound="none"), detail=True)
    assert "bounds: none applied" in report


def test_detail_has_no_bounds_line_for_a_row_without_numbers():
    report = format_report(make_result(), detail=True)
    assert "bounds:" not in report