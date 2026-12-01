"""Replay this bench's four read-only telemetry topics across the existing INET space-link model."""
import argparse
import json
import os
import struct
import subprocess
from collections import Counter
from pathlib import Path

from scapy.utils import RawPcapReader
from scapy.layers.inet import UDP
from scapy.layers.l2 import Ether
from analyse import packets
from run import HERE, sha, save


def ground_link(out):
    out = out.resolve()
    report = json.loads((out/"report.json").read_bytes())
    if report["files"]["bus.ccsds"] != sha(out/"bus.ccsds"):
        raise ValueError("bus capture changed after analysis")
    items = packets((out/"bus.ccsds").read_bytes())
    first = min(p.time for p in items)
    if max(p.time for p in items) - first >= 60:
        raise ValueError("telemetry history exceeds the configured playback window")
    # DLT_NULL prefixes the telemetry with the four-byte AF_UNSPEC family. Rebase their source
    # times into the existing Track configuration's visible portion of the pass.
    with (out/"telemetry.pcap").open("wb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 0))
        for p in sorted(items, key=lambda record: record.time):
            micros = round((200 + p.time - first) * 1e6)
            stream.write(struct.pack("<IIII", *divmod(micros, 1000000), 4+len(p.data), 4+len(p.data)))
            stream.write(bytes(4) + p.data)
        # INET 4.5.4's reader errors on its first read past EOF. Schedule a
        # lookahead record past the simulation limit; it is never transmitted.
        stream.write(struct.pack("<IIII", 300, 0, 4+len(items[-1].data), 4+len(items[-1].data)))
        stream.write(bytes(4) + items[-1].data)
    run_model(out)
    observed = Counter()
    with RawPcapReader(str(out/"ground.pcap")) as stream:
        for data, _ in stream:
            frame = Ether(data)
            if frame.haslayer(UDP) and frame[UDP].dport == 8011:
                observed[bytes(frame[UDP].payload)[:frame[UDP].len-8]] += 1
    expected = Counter(p.data for p in items)
    result = dict(run=out.name, mode="time-shifted telemetry playback over SpaceLinkTest/Track",
                  sent=len(items), received=sum(observed.values()), missing=sum((expected-observed).values()),
                  unexpected=sum((observed-expected).values()), source_sha256=report["files"]["bus.ccsds"],
                  ground_sha256=sha(out/"ground.pcap"), link_config_sha256=sha(HERE/"link.ini"))
    save(out/"link.json", result)
    return result


def run_model(out, ini=HERE/"link.ini", config="StarTracker", extra_ned=(), libraries=()):
    repo = HERE.parents[2]
    omnet = Path(os.environ.get("LIVE_OMNET_ROOT", Path.home()/"omnetpp-6.0.3"))
    if not (omnet/"setenv").exists() and "LIVE_OMNET_ROOT" not in os.environ:
        omnet = Path.home()/"omnetpp-work/omnetpp-6.0.3"
    inet = Path(os.environ.get("LIVE_INET_EMU", Path.home()/"inet-4.5.4-emu"))
    args = ["opp_run", "-u", "Cmdenv", "-l", inet/"src/INET", "-l", repo/"model/src/dtwin",
            *(arg for library in libraries for arg in ("-l", library)), "-n",
            ":".join(map(str, [repo/"model/ned", repo/"model/test/space", inet/"src", *extra_ned])), "-x",
            ";".join((inet/".nedexclusions").read_text().split()), "-f", ini, "-c", config,
            f"--result-dir={out}"]
    env = dict(os.environ, PATH=f"{omnet}/bin:"+os.environ["PATH"],
               LD_LIBRARY_PATH=f"{omnet}/lib:{inet}/src:"+os.environ.get("LD_LIBRARY_PATH",""))
    with (out/"link.log").open("w") as log:
        subprocess.run(args, env=env, cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(json.dumps(ground_link(parser.parse_args().output), indent=2))
