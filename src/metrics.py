from datetime import datetime, timezone
from pathlib import Path
from typing import Literal


Severity = Literal["normal", "warning", "critical"]


def compute_severity(error: float, threshold: float) -> Severity:
    if error > 2 * threshold:
        return "critical"
    if error > threshold:
        return "warning"
    return "normal"


def record_sample(path: Path, sample_idx: int, error: float, threshold: float) -> Severity:
    path.parent.mkdir(parents=True, exist_ok=True)
    severity = compute_severity(error, threshold)
    timestamp = datetime.now(timezone.utc).isoformat()
    row = {
        "timestamp": timestamp,
        "sample": sample_idx,
        "error": f"{error:.6f}",
        "threshold": f"{threshold:.6f}",
        "severity": severity,
    }
    line = ",".join(f"{key}={value}" for key, value in row.items())
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    return severity