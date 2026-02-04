#!/bin/bash
# retrain Sentinel autoencoder with the latest synthetic/raw data.
set -euo pipefail
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="$BASE_DIR/data/raw"
RAW_PATH="$DATA_DIR/sample_packets.csv"

# regenerate sample data if missing
python3 -m src.mock_data >/tmp/sentinel_retrain.log
python3 -m src.train --config "$BASE_DIR/config/config.yaml" >>/tmp/sentinel_retrain.log 2>&1
