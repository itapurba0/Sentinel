from __future__ import annotations

import argparse
import csv
import logging
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np
import torch
import yaml

from .model_def import train_autoencoder
from .preprocessing import compute_pca, normalize_matrix

logger = logging.getLogger(__name__)


def load_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_raw_matrix(path: Path, feature_keys: Sequence[str]) -> np.ndarray:
    if not path.exists():
        raise FileNotFoundError(f"Raw data file not found: {path}")
    rows: list[list[float]] = []
    with path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append([float(row.get(key, 0.0)) for key in feature_keys])
    if not rows:
        raise ValueError("No raw records were found in the CSV feed")
    return np.array(rows, dtype=float)


def save_processed_matrix(matrix: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, matrix)


def persist_artifacts(
    components: np.ndarray,
    mean: np.ndarray,
    std: np.ndarray,
    preprocessing_stats: Path,
    threshold_path: Path,
    threshold: float,
) -> None:
    preprocessing_stats.parent.mkdir(parents=True, exist_ok=True)
    np.savez(preprocessing_stats, components=components, mean=mean, std=std)
    threshold_path.parent.mkdir(parents=True, exist_ok=True)
    with threshold_path.open("w", encoding="utf-8") as fh:
        fh.write(str(threshold))


def save_model_state(model: Any, model_path: Path) -> None:
    if not hasattr(model, "state_dict"):
        raise RuntimeError("Provided model cannot serialize its state")
    model_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), model_path)


def main(config_path: Path) -> None:
    config = load_config(config_path)
    feature_keys = list(config.get("features", []))
    if not feature_keys:
        raise ValueError("Config must define at least one feature")
    raw_path = Path(config["paths"]["raw_data"])
    matrix = load_raw_matrix(raw_path, feature_keys)
    normalized, mean, std = normalize_matrix(matrix)
    processed_path = Path(config["paths"]["processed_data"])
    save_processed_matrix(normalized, processed_path)
    projected, components, _ = compute_pca(normalized, config["pca"]["n_components"])
    model, threshold = train_autoencoder(
        data=projected,
        input_dim=projected.shape[1],
        hidden_dims=tuple(config["model"]["hidden_dims"]),
        epochs=config["model"].get("epochs", 20),
        batch_size=config["model"].get("batch_size", 64),
        lr=config["model"].get("learning_rate", 1e-3),
    )
    model_path = Path(config["paths"]["model_checkpoint"])
    save_model_state(model, model_path)
    persist_artifacts(
        components=components,
        mean=mean,
        std=std,
        preprocessing_stats=Path(config["paths"]["preprocessing_stats"]),
        threshold_path=Path(config["paths"]["threshold"]),
        threshold=threshold,
    )
    logger.info(
        "Training complete. Processed %d samples, PCA retained %d components, threshold %.4f",
        projected.shape[0],
        components.shape[1],
        threshold,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Sentinel autoencoder")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "config" / "config.yaml",
        help="Path to the YAML configuration",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    main(args.config)
