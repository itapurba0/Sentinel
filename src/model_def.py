from __future__ import annotations

import logging
from typing import Iterable, Sequence, Tuple

import torch
from torch import Tensor, nn
from torch.utils.data import DataLoader, TensorDataset

logger = logging.getLogger(__name__)


class Autoencoder(nn.Module):
    def __init__(self, input_dim: int, hidden_dims: Sequence[int]) -> None:
        super().__init__()
        encoder_layers: list[nn.Module] = []
        prev = input_dim
        for hidden in hidden_dims:
            encoder_layers.append(nn.Linear(prev, hidden))
            encoder_layers.append(nn.ReLU())
            prev = hidden
        decoder_layers: list[nn.Module] = []
        for hidden in reversed(hidden_dims[:-1]):
            decoder_layers.append(nn.Linear(prev, hidden))
            decoder_layers.append(nn.ReLU())
            prev = hidden
        decoder_layers.append(nn.Linear(prev, input_dim))
        self.encoder = nn.Sequential(*encoder_layers)
        self.decoder = nn.Sequential(*decoder_layers)

    def forward(self, x: Tensor) -> Tensor:
        embedding = self.encoder(x)
        reconstructed = self.decoder(embedding)
        return reconstructed


def train_autoencoder(
    data: Iterable[Sequence[float]],
    input_dim: int,
    hidden_dims: Sequence[int] = (64, 32),
    epochs: int = 20,
    batch_size: int = 64,
    lr: float = 1e-3,
) -> Tuple[Autoencoder, float]:
    tensor_data = torch.tensor(list(data), dtype=torch.float32)
    if tensor_data.numel() == 0:
        raise ValueError("Training data cannot be empty")
    dataset = TensorDataset(tensor_data)
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)
    model = Autoencoder(input_dim=input_dim, hidden_dims=hidden_dims)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.MSELoss()
    model.train()
    for epoch in range(epochs):
        epoch_loss = 0.0
        for batch in loader:
            batch_tensor = batch[0]
            optimizer.zero_grad()
            reconstruction = model(batch_tensor)
            loss = criterion(reconstruction, batch_tensor)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item()
        logger.info("Epoch %d loss %.4f", epoch + 1, epoch_loss / len(loader))
    model.eval()
    with torch.no_grad():
        reconstructions = model(tensor_data)
        errors = ((reconstructions - tensor_data) ** 2).mean(dim=1)
    threshold = float(errors.mean() + 3 * errors.std())
    return model, threshold


def detect_anomalies(
    model: Autoencoder, data: Iterable[Sequence[float]], threshold: float
) -> Iterable[Tuple[int, float, bool]]:
    tensor_data = torch.tensor(list(data), dtype=torch.float32)
    if tensor_data.numel() == 0:
        return []
    model.eval()
    with torch.no_grad():
        reconstruction = model(tensor_data)
        errors = ((reconstruction - tensor_data) ** 2).mean(dim=1)
    return [(idx, float(error.item()), float(error.item()) > threshold) for idx, error in enumerate(errors)]
