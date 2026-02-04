# Sentinel

Sentinel is a real-time network anomaly detector that listens to live packets (or synthetic streams when you lack a network tap), featurizes the traffic, projects it into a low-dimensional PCA space, and then lets an autoencoder judge whether the current snapshot fits the learned normal behavior.

## Layout
- `config/config.yaml` – tunable hyperparameters and paths (features, PCA/model params, capture mode).
- `data/raw/` – immutable source logs/pcaps (a sample CSV is committed at `sample_packets.csv`).
- `data/processed/` – normalized matrices produced by preprocessing (ignored by Git).
- `models/` – saved checkpoints, thresholds, and stats (ignored by Git to avoid large binaries).
- `src/` – modular pipeline: ingestion, preprocessing, model definition, training, detection, and a helper to seed mock data.
- `tests/` – sanity checks for parsing and model training when no live data exists.

## Getting started
1. **Install dependencies**
	```sh
	pip install -r requirements.txt
	```
2. **Generate sample raw traffic**
	```sh
	python -m src.mock_data
	```
	This writes `data/raw/sample_packets.csv` and is safe to rerun; it never overwrites any real raw data that might already exist.
3. **Train the autoencoder**
	```sh
	python -m src.train --config config/config.yaml
	```
	The trainer reads the raw CSV, normalizes the requested features, saves the processed matrix + PCA stats, and writes the model checkpoint + threshold under `models/`.
4. **Run the detector**
	```sh
	python -m src.detector --config config/config.yaml
	```
	With the default configuration (`capture.mode: synthetic`), the detector scans the sample CSV in a sliding window, projects into PCA space, and logs when the reconstruction error exceeds the threshold (mimicking a background Linux daemon).
5. **Check tests**
	```sh
	pytest tests
	```

6. **Generate a mock attack**
	```sh
	sudo python scripts/mock_attack.py --interface wlp0s20f3 --targets 10.0.0.1 8.8.8.8 --burst 300 --delay 0.01
	```
	This command floods the given interface with rapidly generated TCP packets so you can verify the detector raises warnings/criticals. Run it only on networks you control.

## What Sentinel actually does
1. **Listener** – hooks into tcpdump (or our synthetic CSV) and buffers the most recent `window_seconds` of traffic in a `RingBuffer`.
2. **Translator** – converts packets into numeric features (length, ports, etc.), normalizes them, and applies PCA so the model only sees the most informative components.
3. **Judge** – trains an autoencoder and raises an alert when the reconstruction loss for a new window is `> 3σ` beyond the baseline.
4. **Enforcer** – logs `[ALERT]` lines and writes anomaly detail so you can inspect payloads later with pandas or your own tooling.

## Production readiness checklist
1. **Alert logging** – anomalies append to `config.alerts.log` (default `/var/log/sentinel_alerts.log`) and fall back to `config.alerts.fallback` if the main path is not writable. Adjust both entries if you prefer a different directory or more structured output.
2. **Daemonization** – use `scripts/sentinel.service` as the systemd unit (drop it under `/etc/systemd/system/sentinel.service`). Create a `sentinel` system user, ensure Python dependencies are installed globally or via a virtualenv, then run:
	```sh
	sudo systemctl daemon-reload
	sudo systemctl enable --now sentinel.service
	```
	The service restarts on failure and keeps the detector live. Tail the journal with `journalctl -fu sentinel` and adjust `capture.timeout`/`window_seconds` by editing `config/config.yaml` and restarting the unit.
3. **Retraining automation** – run `scripts/retrain.sh` to regenerate raw data (or consume new captures) and retrain the autoencoder. Trigger this script from cron or a systemd timer. Example timer/unit pair:

	`sentinel-retrain.timer`
	```ini
	[Unit]
	Description=Sentinel retraining
	After=network.target

	[Timer]
	OnCalendar=daily
	Persistent=true

	[Install]
	WantedBy=timers.target
	```

	`sentinel-retrain.service`
	```ini
	[Unit]
	Description=Run Sentinel retraining
	Requires=sentinel.service
	After=sentinel.service

	[Service]
	Type=oneshot
	ExecStart=/home/apurba-roy/Developments/Sentinel/scripts/retrain.sh
	```

	Enable the timer with `sudo systemctl enable --now sentinel-retrain.timer` (adjust the script path/interface if you move the repo). After retraining completes, the detector service can be restarted or signaled so it loads the new artifacts.
4. **Security posture** – run tcpdump via `capture.use_sudo` only when needed, restrict `capture.interface` to known NIC names (`wlp0s20f3`, not `any`), and call `scripts/setup_permissions.sh` (as root or equivalent) so `config`, `models`, and the fallback alert log belong to a dedicated `sentinel` user with restrictive modes. Let the systemd unit run under that unprivileged user and only elevate to `sudo` for the tcpdump subprocess, limiting how much of the stack has root access.
5. **Observability** – monitor reconstruction error trends by tailing `models/threshold.txt`, the alert log, and the new metrics stream (`config.observability.metrics_log`, default `logs/metrics.csv`). The metrics file now only records the warning and critical samples (timestamp, index, error, threshold, severity) so you can plot what the model actually flagged without the noise of normal windows. Also expand pytest coverage or integrate a CI pipeline before deploying to production.
	Alert log entries now include the packet metadata (`src_ip`, `dst_ip`, `protocol`, ports, length), so you can immediately tell which sender/flow caused the anomaly without hunting through the live stream.
	When you care about activity targeting your own machine, the detector will now write all warning/critical hits whose destination IP matches the interfaces listed in `config.alerts.watchlist_ips` to `config.alerts.watchlist_log` (with its own fallback). That file mirrors the main alert format but tags lines with `[watchlist]`, so you can follow suspicious traffic to the specified IPv4/IPv6 addresses independently.
6. **Live stream buffer** – every detector run now dumps the last captured packets to `config.paths.live_stream` (default `data/live_stream/live_stream.csv`). Use this CSV to inspect the raw packets that created a detection window, or hook an external monitor to the file before the data is committed to `data/raw/` so you can audit the live feed without disturbing the immutable archive.

