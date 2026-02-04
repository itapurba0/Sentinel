"""Generate synthetic traffic bursts meant to trip Sentinel's anomaly detector."""

from __future__ import annotations

import argparse
import random
import time
from typing import Iterable

from scapy.all import IP, UDP, TCP, Raw, send


def build_attack_packet(target: str, protocol: str, payload_size: int) -> IP:
    port = random.randint(1024, 65535)
    proto = protocol.lower()
    if proto == "tcp":
        payload = Raw(load=random.randbytes(payload_size)) if payload_size else Raw(load=b"ATTACK")
        return IP(dst=target) / TCP(dport=port, flags="S") / payload
    return IP(dst=target) / UDP(dport=port) / Raw(load=random.randbytes(payload_size) if payload_size else b"ATTACK")


def generate_attack(
    interface: str, targets: Iterable[str], protocol: str, burst: int, delay: float, payload_size: int
) -> None:
    packets_sent = 0
    while packets_sent < burst:
        for target in targets:
            packet = build_attack_packet(target, protocol, payload_size)
            send(packet, iface=interface, verbose=False)
            packets_sent += 1
            if packets_sent >= burst:
                break
            time.sleep(delay)


def main() -> None:
    parser = argparse.ArgumentParser(description="Send mock attack packets over the specified interface")
    parser.add_argument("--interface", required=True, help="Network interface to send packets through")
    parser.add_argument("--targets", nargs="+", default=["127.0.0.1"], help="Destination IPs (space separated)")
    parser.add_argument("--protocol", choices=["tcp", "udp"], default="tcp", help="L4 protocol to craft")
    parser.add_argument("--burst", type=int, default=100, help="Total number of packets to send")
    parser.add_argument("--delay", type=float, default=0.05, help="Seconds between packets")
    parser.add_argument("--payload", type=int, default=64, help="Size of random payload bytes")
    args = parser.parse_args()
    print("Starting mock attack: ", args)
    generate_attack(args.interface, args.targets, args.protocol, args.burst, args.delay, args.payload)


if __name__ == "__main__":
    main()