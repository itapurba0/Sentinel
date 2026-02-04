from src.model_def import train_autoencoder


def test_train_autoencoder_computes_threshold() -> None:
    samples = [[float(i), float(i), float(i)] for i in range(20)]
    model, threshold = train_autoencoder(
        data=samples,
        input_dim=3,
        hidden_dims=(4, 2),
        epochs=3,
        batch_size=5,
        lr=1e-2,
    )
    assert threshold > 0
    assert hasattr(model, "state_dict")
