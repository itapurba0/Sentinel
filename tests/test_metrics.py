from pathlib import Path

from src.metrics import compute_severity, record_sample


def test_compute_severity_classification():
    threshold = 1.0
    assert compute_severity(0.5, threshold) == "normal"
    assert compute_severity(1.5, threshold) == "warning"
    assert compute_severity(2.1, threshold) == "critical"


def test_record_sample_appends_and_returns_severity(tmp_path: Path):
    metrics_path = tmp_path / "metrics.csv"
    severity = record_sample(metrics_path, sample_idx=42, error=3.0, threshold=1.0)
    assert severity == "critical"
    contents = metrics_path.read_text().strip()
    assert "sample=42" in contents
    assert "severity=critical" in contents
    assert "threshold=1.000000" in contents
    assert "error=3.000000" in contents