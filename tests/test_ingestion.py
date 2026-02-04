from src.ingestion import packet_to_features, parse_tcpdump_line


def test_parse_tcpdump_line_extracts_ports_and_length() -> None:
    line = "12:00:00.123456 IP 192.168.1.10.443 > 10.0.0.5.80: Flags [S], seq 1, length 512"
    record = parse_tcpdump_line(line)
    assert record is not None
    features = packet_to_features(record, ["length", "src_port", "dst_port"])
    assert features["length"] == float(record.length)
    assert features["src_port"] == float(record.src_port)
    assert features["dst_port"] == float(record.dst_port)


def test_parse_tcpdump_line_returns_none_on_invalid_line() -> None:
    assert parse_tcpdump_line("this is not a tcpdump trace") is None
