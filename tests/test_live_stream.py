from pathlib import Path

from src.ingestion import PacketRecord
from src.live_stream import persist_live_capture


def test_persist_live_capture_creates_csv(tmp_path: Path) -> None:
    dest = tmp_path / "capture.csv"
    packets = [
        PacketRecord(
            timestamp=1.0,
            src_ip="1.1.1.1",
            dst_ip="2.2.2.2",
            src_port=123,
            dst_port=80,
            protocol="TCP",
            length=64,
        )
    ]
    persist_live_capture(dest, packets)
    assert dest.exists()
    contents = dest.read_text().splitlines()
    assert contents[0].startswith("timestamp,src_ip")
    assert "2.2.2.2" in contents[1]
