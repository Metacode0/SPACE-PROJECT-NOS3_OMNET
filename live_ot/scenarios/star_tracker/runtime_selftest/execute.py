"""Send a fixed self-test event over the modeled link to an operating cFS test app."""
import argparse
import json
import os
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import time

from scapy.layers.inet import UDP
from scapy.layers.l2 import Ether
from scapy.utils import RawPcapReader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from link import run_model
from run import save, sha


def write_stimulus(path, token):
    with path.open("xb") as f:
        f.write(struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 0))
        # INET's producer reads ahead. The second record is past the model horizon.
        for sec in (200, 300):
            payload = bytes(4) + token
            f.write(struct.pack("<IIII", sec, 0, len(payload), len(payload)) + payload)


def udp_observations(path, port):
    packets = []
    with RawPcapReader(str(path)) as stream:
        for data, meta in stream:
            udp = Ether(data).getlayer(UDP)
            if udp is not None and udp.dport == port:
                packets.append((meta.sec*1000000 + meta.usec, bytes(udp.payload)[:udp.len-8]))
    return packets


def verify_wire(out, request):
    flight = out/"flight"
    response = (flight/"cfs-report.ccsds").read_bytes()
    if len(response) < 26 or (int.from_bytes(response[:2],"big") != 0x09fe or
            int.from_bytes(response[4:6],"big")+7 != len(response) or
            not response.endswith(b"STR1"+request[4:])):
        raise ValueError("Invalid self-test telemetry identity, length or run ID")
    observations = {}
    for label, path, port, payload in (
            ("ground_tx", out/"ground.pcap", 8010, request), ("obc_rx", out/"obc.pcap", 8010, request),
            ("obc_tx", out/"obc.pcap", 8011, response), ("ground_rx", out/"ground.pcap", 8011, response)):
        records = udp_observations(path, port)
        if len(records) != 1 or records[0][1] != payload:
            raise ValueError(f"{label}: expected a single byte-identical packet")
        observations[label] = records[0][0]
    if list(observations.values()) != sorted(observations.values()):
        raise ValueError("model PCAP order mismatch")
    if any((flight/p).read_bytes() != request for p in ("obc-request.bin","app-handled.bin")):
        raise ValueError("onboard processing did not match exactly one ground request")
    return observations


def run(out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    flight = out/"flight"
    default_omnet = Path.home()/"omnetpp-6.0.3"
    if not (default_omnet/"setenv").is_file():
        default_omnet = Path.home()/"omnetpp-work/omnetpp-6.0.3"
    omnet = Path(os.environ.get("LIVE_OMNET_ROOT", default_omnet))
    inet = Path(os.environ.get("LIVE_INET_EMU", Path.home()/"inet-4.5.4-emu"))
    library = out/"libSelftestEndpoint.so"
    subprocess.run(["g++", "-std=c++17", "-O2", "-fPIC", "-shared", "-DINET_IMPORT",
                    "-I", inet/"src", "-I", omnet/"include", HERE/"SelftestEndpoint.cc",
                    "-L", inet/"src", "-lINET", "-L", omnet/"lib", "-loppsim", "-o", library], check=True)
    request = b"STQ1"+secrets.token_bytes(16)
    write_stimulus(out/"stimulus.pcap", request)
    with (out/"flight.log").open("w") as log, subprocess.Popen(
            [sys.executable, HERE.parent/"run.py", flight, "--mode", "inertial", "--runtime-selftest"],
            stdout=log, stderr=subprocess.STDOUT) as proc:
        deadline = time.monotonic()+60
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError("flight stopped before ready, see flight.log")
            if all((flight/f).is_file() and (flight/f).stat().st_size for f in
                   ("app.ready","loaded.json","bus.ccsds")):
                break
            time.sleep(.1)
        else:
            raise TimeoutError("no operating app, baseline telemetry or cFS mapping")
        preflight_bytes = (flight/"bus.ccsds").stat().st_size
        if any((flight/f).exists() for f in ("obc-request.bin","app-handled.bin","cfs-report.ccsds")):
            raise ValueError("self-test output preceded the uplink")
        run_model(out, ini=HERE/"link.ini", config="RuntimeSelftest", extra_ned=[HERE], libraries=[library])
        if proc.wait(timeout=120):
            raise RuntimeError("baseline test failed after exchange, see flight.log")
    times = verify_wire(out, request)
    loaded = json.loads((flight/"loaded.json").read_bytes())
    for module in ("st_check", "st_link"):
        mapping = loaded["runtime_modules"][module]
        if mapping["pid"] != loaded["pid"] or mapping["sha256"] != sha(flight/(module+".so")):
            raise ValueError("self-test module identity or process mismatch")
    paths = ["stimulus.pcap","ground.pcap","obc.pcap","flight/startup.scr","flight/app.ready",
             "flight/obc-request.bin","flight/app-handled.bin","flight/cfs-report.ccsds",
             "flight/st_check.so","flight/st_link.so","flight/loaded.json","flight/dt.json",
             "flight/report.json","flight/link.json","flight/cfs.log"]
    result = dict(status="PASS", run_id=request[4:].hex(), mode="one live cFS process and one bidirectional OMNeT++ run",
                  pre_request_bus_bytes=preflight_bytes, cfs_pid=loaded["pid"],
                  modeled_pcap_time_us=times, request_count=1, handled_count=1, ground_report_count=1,
                  runtime_binary_upload="NOT_TESTED", evidence={p:sha(out/p) for p in paths})
    save(out/"result.json", result)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
