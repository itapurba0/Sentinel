from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any, Dict, Sequence

import csv
import time
import numpy as np
import torch
import yaml

from .ingestion import TcpDumpCapture, packet_to_features
from .model_def import Autoencoder, detect_anomalies
from .live_stream import persist_live_capture
from .metrics import record_sample
from .preprocessing import project_with_components
from .ring_buffer import RingBuffer

logger = logging.getLogger(__name__)


def load_config(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_preprocessing_stats(path: Path) -> Dict[str, np.ndarray]:
    archive = np.load(path)
    return {
        "mean": archive["mean"],
        "std": archive["std"],
        "components": archive["components"],
    }


def load_threshold(path: Path) -> float:
    if not path.exists():
        raise FileNotFoundError(f"Threshold file missing: {path}")
    return float(path.read_text().strip())


def load_model(path: Path, input_dim: int, hidden_dims: Sequence[int]) -> Autoencoder:
    model = Autoencoder(input_dim=input_dim, hidden_dims=tuple(hidden_dims))
    state_dict = torch.load(path, map_location="cpu")
    model.load_state_dict(state_dict)
    model.eval()
    return model


def load_synthetic_features(
    path: Path, feature_keys: Sequence[str], limit: int | None = None
) -> list[Dict[str, float]]:
    if not path.exists():
        logger.warning("Synthetic capture file does not exist: %s", path)
        return []
    results: list[Dict[str, float]] = []
    with path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader):
            if limit is not None and idx >= limit:
                break
            features = {key: float(row.get(key, 0.0)) for key in feature_keys}
            timestamp = float(row.get("timestamp", time.time()))
            features["timestamp"] = timestamp
            results.append(features)
    return results


def _write_log_line(path: Path, fallback: Path, line: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
    except PermissionError:
        fallback.parent.mkdir(parents=True, exist_ok=True)
        with fallback.open("a", encoding="utf-8") as fh:
            fh.write(line)


def run_detection(config: Dict[str, Any]) -> None:
    stats = load_preprocessing_stats(Path(config["paths"]["preprocessing_stats"]))
    threshold = load_threshold(Path(config["paths"]["threshold"]))
    capture_config = config["capture"]
    hidden_dims = config["model"]["hidden_dims"]
    feature_keys = config["features"]
    alert_path = Path(config.get("alerts", {}).get("log", "/var/log/sentinel_alerts.log"))
    fallback_alert_path = Path(config.get("alerts", {}).get("fallback", "logs/sentinel_alerts.log"))
    watchlist_ips = set(config.get("alerts", {}).get("watchlist_ips", []))
    watchlist_log = Path(config.get("alerts", {}).get("watchlist_log", "logs/watchlist_alerts.log"))
    watchlist_fallback = Path(
        config.get("alerts", {}).get("watchlist_fallback", "logs/watchlist_alerts_fallback.log")
    )
    metrics_path = Path(config.get("observability", {}).get("metrics_log", "logs/metrics.csv"))
    ring = RingBuffer(capture_config["window_seconds"])
    mode = capture_config.get("mode", "real")
    logger.info("Detection mode: %s", mode)

    if mode == "synthetic":
        raw_path = Path(config["paths"]["raw_data"])
        synthetic_limit = capture_config.get("synthetic_limit")
        records = load_synthetic_features(raw_path, feature_keys, synthetic_limit)
        for record in records:
            ring.append(record)
    else:
        capture = TcpDumpCapture(
            interface=capture_config["interface"],
            packet_limit=capture_config.get("packet_limit", 200),
            use_sudo=capture_config.get("use_sudo", False),
        )
        packets = capture.capture(timeout=capture_config.get("timeout", 5))
        live_stream_path = config["paths"].get("live_stream")
        if live_stream_path:
            persist_live_capture(Path(live_stream_path), packets)
        for packet in packets:
            features = packet_to_features(packet, feature_keys)
            features["timestamp"] = packet.timestamp
            features["src_ip"] = packet.src_ip
            features["dst_ip"] = packet.dst_ip
            features["protocol"] = packet.protocol
            ring.append(features)
    if len(ring) < config["capture"]["min_events"]:
        logger.info(
            "Waiting for more packets: %d/%d", len(ring), config["capture"]["min_events"]
        )
        return
    matrix = ring.to_feature_matrix(feature_keys)
    matrix_array = np.array(matrix, dtype=float)
    if matrix_array.size == 0:
        logger.info("No feature vectors were generated from captured packets")
        return
    projected = project_with_components(matrix_array, stats["mean"], stats["std"], stats["components"])
    model = load_model(
        Path(config["paths"]["model_checkpoint"]), projected.shape[1], hidden_dims
    )
    anomalies = detect_anomalies(model, projected, threshold)
    buffer_events = list(ring)
    anomaly_count = 0
    for idx, error, flagged in anomalies:
        if not flagged:
            continue
        event = buffer_events[idx] if idx < len(buffer_events) else {}
        metadata = _format_event_metadata(event)
        severity = record_sample(metrics_path, idx, error, threshold)
        anomaly_count += 1
        logger.warning(
            "Sample %d reconstruction error %.4f > threshold %.4f (%s)%s",
            idx,
            error,
            threshold,
            severity,
            metadata,
        )
        if alert_path:
            line = (
                f"[{time.strftime('%Y-%m-%d %H:%M:%S')}][ALERT][{severity.upper()}] sample={idx} "
                f"error={error:.4f} threshold={threshold:.4f}{metadata}\n"
            )
            _write_log_line(alert_path, fallback_alert_path, line)
            dst_ip = str(event.get("dst_ip", ""))
            if severity.lower() in {"warning", "critical"} and dst_ip in watchlist_ips:
                watchlist_line = line.replace("\n", " [watchlist]\n")
                _write_log_line(watchlist_log, watchlist_fallback, watchlist_line)
    logger.info("Checked %d samples, %d anomalies", len(anomalies), anomaly_count) # type: ignore


def _format_event_metadata(event: Dict[str, Any]) -> str:
    if not event:
        return ""
    parts = []
    for key in ("src_ip", "dst_ip", "protocol", "src_port", "dst_port", "length"):
        value = event.get(key)
        if value is None:
            continue
        if isinstance(value, float):
            formatted = f"{value:.1f}" if key == "length" else f"{int(value)}"
        else:
            formatted = str(value)
        parts.append(f"{key}={formatted}")
    return " -> " + ";".join(parts) if parts else ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Sentinel detector loop")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "config" / "config.yaml",
        help="Path to YAML configuration",
    )
    args = parser.parse_args()
    config = load_config(args.config)
    logging.basicConfig(level=logging.INFO)
    run_detection(config)


if __name__ == "__main__":
    main()
