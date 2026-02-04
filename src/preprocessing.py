import numpy as np
from typing import Dict, Iterable, Sequence, Tuple


def build_feature_matrix(records: Iterable[Dict[str, float]], feature_keys: Sequence[str]) -> np.ndarray:
    """Convert a sequence of dicts to a dense matrix with fixed columns."""
    rows = []
    for record in records:
        rows.append([float(record.get(key, 0.0)) for key in feature_keys])
    if not rows:
        return np.empty((0, len(feature_keys)))
    return np.array(rows, dtype=float)


def normalize_matrix(
    matrix: np.ndarray, mean: np.ndarray | None = None, std: np.ndarray | None = None
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zero-center and scale the columns of the matrix."""
    if matrix.size == 0:
        raise ValueError("Cannot normalize empty matrix")
    mean = mean if mean is not None else np.mean(matrix, axis=0)
    std = std if std is not None else np.std(matrix, axis=0)
    std = np.where(std == 0.0, 1.0, std)  # type: ignore
    normalized = (matrix - mean) / std
    return normalized, mean, std # type: ignore


def covariance_matrix(matrix: np.ndarray) -> np.ndarray:
    """Helper for PCA that computes the covariance between features."""
    matrix = matrix.astype(float)
    centered = matrix - np.mean(matrix, axis=0)
    return centered.T @ centered / (matrix.shape[0] - 1)


def compute_pca(
    matrix: np.ndarray, n_components: int
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pick the top eigenvectors and project the data into that space."""
    if matrix.shape[0] < n_components:
        raise ValueError("Not enough samples for requested principal components")
    cov = covariance_matrix(matrix)
    eigenvalues, eigenvectors = np.linalg.eigh(cov)
    idx = np.argsort(eigenvalues)[::-1]
    eigvals = eigenvalues[idx][:n_components]
    eigvecs = eigenvectors[:, idx][:, :n_components]
    projected = matrix @ eigvecs
    return projected, eigvecs, eigvals


def project_with_components(
    matrix: np.ndarray, mean: np.ndarray, std: np.ndarray, components: np.ndarray
) -> np.ndarray:
    """Re-use stored PCA stats to map new samples into the trained space."""
    normalized = (matrix - mean) / std
    return normalized @ components


