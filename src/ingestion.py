import re
import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Sequence, Tuple

PACKET_LINE_RE = re.compile(r"^(?P<timestamp>\d{2}:\d{2}:\d{2}\.\d+)\s+(?P<rest>.+)$")


@dataclass(frozen=True)
class PacketRecord:
    timestamp: float
    src_ip: str
    dst_ip: str
    src_port: Optional[int]
    dst_port: Optional[int]
    protocol: str
    length: int

    def to_dict(self) -> Dict[str, float]:
        data = asdict(self)
        data["length"] = float(data.get("length", 0))
        data["src_port"] = float(data.get("src_port") or 0.0)
        data["dst_port"] = float(data.get("dst_port") or 0.0)
        return data


def packet_to_features(record: PacketRecord, feature_keys: Sequence[str]) -> Dict[str, float]:
    features = record.to_dict()
    return {key: float(features.get(key, 0.0)) for key in feature_keys}


def parse_tcpdump_line(line: str) -> Optional[PacketRecord]:
    match = PACKET_LINE_RE.match(line.strip())
    if not match:
        return None
    parts = match.group("rest").split()
    if len(parts) < 4:
        return None
    protocol = parts[0]
    src_value = parts[1]
    dst_value = parts[3] if parts[2] == ">" else parts[2]
    length = 0
    for token in reversed(parts):
        if token.isdigit():
            length = int(token)
            break
    src_ip, src_port = _split_ip_port(src_value)
    dst_ip, dst_port = _split_ip_port(dst_value)
    now = time.time()
    return PacketRecord(
        timestamp=now,
        src_ip=src_ip,
        dst_ip=dst_ip,
        src_port=src_port,
        dst_port=dst_port,
        protocol=protocol,
        length=length,
    )


def _split_ip_port(value: str) -> Tuple[str, Optional[int]]:
    # TCPDump represents ports by appending ".{port}" to the IP.
    # IPv6 addresses already contain ":", so avoid splitting on colon and instead rely
    # on the last period when a numeric suffix exists.
    if "." in value:
        host, suffix = value.rsplit(".", 1)
        if suffix.isdigit():
            return host, int(suffix)
    return value, None


class TcpDumpCapture:
   

    def __init__(
        self,
        interface: str = "lo",
        packet_limit: int = 200,
        use_sudo: bool = False,
    ) -> None:
        self.interface = interface
        self.packet_limit = packet_limit
        self.use_sudo = use_sudo

    def capture(self, timeout: int = 10) -> List[PacketRecord]:
        command = [
            "tcpdump",
            "-n",
            "-l",
            "-i",
            self.interface,
            "-c",
            str(self.packet_limit),
        ]
        if self.use_sudo:
            command.insert(0, "sudo")
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        assert process.stdout
        records: List[PacketRecord] = []
        start = time.time()
        try:
            for line in process.stdout:
                if timeout and time.time() - start > timeout:
                    process.terminate()
                    break
                parsed = parse_tcpdump_line(line)
                if parsed:
                    records.append(parsed)
        finally:
            process.stdout.close()
            process.wait()
        return records



