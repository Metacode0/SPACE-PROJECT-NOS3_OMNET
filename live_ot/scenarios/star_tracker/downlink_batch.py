"""Offline discrete-event replay of one finite archived telemetry capture, in two schedules."""
import argparse
import csv
import hashlib
import json
import statistics
import struct
from pathlib import Path

from scapy.layers.inet import UDP
from scapy.layers.l2 import Ether
from scapy.utils import RawPcapReader
from analyse import packets
from link import run_model


def evaluate(out, records, grouped):
    out.mkdir()
    release_times = [records[-1][0] if grouped else t for t, _ in records]
    with (out/"telemetry.pcap").open("wb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 0))
        entries = list(zip(release_times, (payload for _, payload in records)))
        for timestamp, payload in entries + [(300000000, records[-1][1])]:
            stream.write(struct.pack("<IIII", *divmod(timestamp, 1000000), len(payload)+4, len(payload)+4))
            stream.write(bytes(4)+payload)
    run_model(out)
    arrival = {}
    with RawPcapReader(str(out/"ground.pcap")) as stream:
        for raw, meta in stream:
            frame = Ether(raw)
            if frame.haslayer(UDP) and frame[UDP].dport == 8011:
                p = bytes(frame[UDP].payload)[:frame[UDP].len-8]
                if p in arrival:
                    raise ValueError("nonunique received report")
                arrival[p] = meta.sec*1000000+meta.usec
    if set(arrival).difference(p for _, p in records):
        raise ValueError("unexpected report")
    delays = []
    with (out/"deliveries.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(("report_sha256", "original_us", "released_us", "ground_us", "release_to_ground_ms"))
        for (original, payload), release in zip(records, release_times):
            received = arrival.get(payload)
            delay = (received-release)/1000 if received is not None else None
            if delay is not None:
                if delay < 0:
                    raise ValueError("negative delay")
                delays.append(delay)
            writer.writerow((hashlib.sha256(payload).hexdigest(), original, release, received, delay))
    scalar_file, = out.glob("*.sca")
    metric = "scalar SpaceLinkTest.sat.wlan[0].queue droppedPacketsQueueOverflow:count "
    overflow, = [int(line[len(metric):]) for line in scalar_file.read_text().splitlines() if line.startswith(metric)]
    return dict(satellite_rf_queue_overflow=overflow, sent=len(records), ground_received=len(delays), unseen_by_260s=len(records)-len(delays),
                median_release_to_ground_ms=statistics.median(delays), max_release_to_ground_ms=max(delays))


def main(capture, out):
    raw = (capture/"bus.ccsds").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if json.loads((capture/"report.json").read_bytes())["files"]["bus.ccsds"] != digest:
        raise ValueError("capture hash mismatch")
    reports = sorted(packets(raw), key=lambda p: p.time)
    if not reports:
        raise ValueError("empty telemetry capture")
    records = [(200000000+round((r.time-reports[0].time)*1e6), r.data) for r in reports]
    if not records or records[-1][0] >= 260000000 or len(set(p for _,p in records)) != len(records):
        raise ValueError("expected distinct archived reports in the simulation window")
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    result = dict(source_sha256=digest)
    for name in ("normal", "single_batch"):
        result[name] = evaluate(out/name, records, name == "single_batch")
    (out/"summary.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.capture, args.output)
