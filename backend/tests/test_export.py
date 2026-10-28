import pytest

from kensa.evaluation.export import _csv_safe, build_report


def test_csv_formula_injection_is_neutralised():
    assert _csv_safe("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert _csv_safe("通常の回答") == "通常の回答"
    assert _csv_safe(1.5) == 1.5


def test_report_requires_completed_run():
    with pytest.raises(ValueError):
        build_report({"status": "running", "summary": None}, [], {})
