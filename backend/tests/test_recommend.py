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
        }
    )
    return pd.DataFrame([row], columns=COLUMNS)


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
