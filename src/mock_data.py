from __future__ import annotations

import csv
import random
import time
from pathlib import Path

RAW_SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "sample_packets.csv"
_BASE_IPS = ["192.168.1.10", "192.168.1.45", "10.0.0.2", "10.0.0.7"]
_DEST_IPS = ["13.37.4.1", "8.8.8.8", "172.217.3.78", "104.16.132.209"]
_PROTOCOLS = ["TCP", "UDP"]


def _random_ip(ip_pool: list[str]) -> str:
    base = random.choice(ip_pool)
    offset = random.randint(1, 250)
    if "." in base:
        return "".join(base.rsplit(".", 1)[:-1]) + f".{offset}"
    return base


def _random_port() -> int:
    return random.randint(1024, 65535)


def _random_length() -> int:
    if random.random() < 0.1:
        return random.randint(2000, 6000)
    return random.randint(40, 1500)


def generate_sample_packets(count: int = 500) -> list[dict]:
    base_ts = time.time()
    packets = []
    for i in range(count):
        packets.append(
            {
                "timestamp": base_ts + i * 0.01,
                "src_ip": _random_ip(_BASE_IPS),
                "dst_ip": _random_ip(_DEST_IPS),
                "src_port": _random_port(),
                "dst_port": _random_port(),
                "protocol": random.choice(_PROTOCOLS),
                "length": _random_length(),
            }
        )
    return packets


def write_samples(path: Path, packets: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["timestamp", "src_ip", "dst_ip", "src_port", "dst_port", "protocol", "length"],
        )
        writer.writeheader()
        writer.writerows(packets)


def ensure_sample_data(path: Path = RAW_SAMPLE_PATH, count: int = 500) -> Path:
    if path.exists():
        return path
    packets = generate_sample_packets(count)
    write_samples(path, packets)
    return path


def main() -> None:
    path = ensure_sample_data()
    print(f"Sample raw data ready at {path}")


if __name__ == "__main__":
    main()
