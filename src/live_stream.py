"""Manage the temporary buffer used when capturing live packets."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from .ingestion import PacketRecord

RECORD_FIELDS = ["timestamp", "src_ip", "dst_ip", "src_port", "dst_port", "protocol", "length"]


def persist_live_capture(path: Path, records: Iterable[PacketRecord]) -> None:
    """Write the latest capture window into the configured live stream file."""
    packet_list = list(records)
    if not packet_list:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=RECORD_FIELDS)
        writer.writeheader()
        for record in packet_list:
            writer.writerow(record.to_dict())
