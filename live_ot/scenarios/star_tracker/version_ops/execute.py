"""Run one modeled upload, allowlisted cFE replacement, and triggered ADCS report."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import time

from scapy.layers.inet import IP, UDP, defragment
from scapy.layers.l2 import Ether
from scapy.utils import RawPcapReader

HERE = Path(__file__).resolve().parent
STAR = HERE.parent
sys.path.insert(0, str(STAR))
from link import run_model


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def write_report(out, result):
    before, after = result["reports"]["before"], result["reports"]["after"]
    process_before, process_after = result["process"]["before"], result["process"]["after"]
    digest = result["hashes"]["installed"]
    report = f"""# cFS ADCS 앱 운용 중 교체 통합성적서

- 판정: **{result['status']}**
- 실행 세션: `{result['session']}`
- 실행 범위: OMNeT++ 파일 전달, 탑재 수신·승인, cFE 앱 reload, 전후 CCSDS 텔레메트리

## 판정 결과

| 확인 항목 | 결과 |
|---|---|
| 송신·위성 수신·설치 SHA-256 | `{digest}`로 일치 |
| OMNeT++ 관측 시각 | 지상 {result['modeled_transfer']['ground_pcap_time_us']} µs → 위성 {result['modeled_transfer']['obc_pcap_time_us']} µs |
| cFE 프로세스 연속성 | PID {process_before['pid']}, start ticks {process_before['start_ticks']} 유지 |
| 앱 매핑 교체 | inode {process_before['inode']} → {process_after['inode']} |
| 교체 전 보고 | `{before['tag']}`, cycle {before['cycle']}, 발현 {before['triggered']}, 자세 차이 {before['delta_deg']:.6f}° |
| 교체 후 보고 | `{after['tag']}`, cycle {after['cycle']}, 발현 {after['triggered']}, 자세 차이 {after['delta_deg']:.6f}° |

## 해석 경계

이 시험은 연구용 별도 cFS 앱의 고정 입력에 대해 v2가 선언된 주기부터 Z축 +30°를 적용하는지 확인한다. 실제 `generic_adcs` 비행 앱이나 실제 무선 장비를 교체한 결과로 확대 해석하지 않는다. 망 구간은 OMNeT++ 이산사건 모델이며, 탑재 실행은 실제 NOS3 빌드의 cFE 프로세스다.

## 원본 증거

- 기계 판정과 전체 해시: `result.json` (SHA-256 `{sha(out/'result.json')}`)
- 변경 전후 소스 차이: `approved/release1-to-release2.patch`
- 전송 관측: `ground.pcap`, `obc.pcap`
- 탑재 수신 파일: `flight/received-v2.bin`
- 전후 텔레메트리: `flight/v1.ccsds`, `flight/v2.ccsds`
- cFE 실행 기록: `flight.log`, `flight/v1-app.log`, `flight/v2-app.log`
"""
    (out/"REPORT.ko.md").write_text(report)


def write_upload(path, artifact):
    payload = artifact.read_bytes()
    with path.open("xb") as stream:
        stream.write(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 0))
        for sec in (200, 300):
            wire = bytes(4) + payload
            stream.write(struct.pack("<IIII", sec, 0, len(wire), len(wire)))
            stream.write(wire)


def udp_payloads(path, port=8010):
    fragments = []
    with RawPcapReader(str(path)) as packets:
        for raw, meta in packets:
            frame = Ether(raw)
            if frame.haslayer(IP):
                # The recorder pads Ethernet fragments; trim to the IPv4 total
                # length before reassembly so padding never enters the artifact.
                observed = frame[IP]
                packet = IP(bytes(observed)[:observed.len])
                packet.time = meta.sec + meta.usec / 1000000
                fragments.append(packet)
    result = []
    for packet in defragment(fragments):
        udp = packet.getlayer(UDP)
        if udp is not None and udp.dport == port:
            result.append((round(packet.time * 1000000), bytes(udp.payload)[:udp.len-8]))
    return result


def verify_transfer(out, artifact):
    expected = artifact.read_bytes()
    result = {}
    for name in ("ground", "obc"):
        packets = udp_payloads(out/f"{name}.pcap")
        if len(packets) != 1 or packets[0][1] != expected:
            raise ValueError(f"{name}: expected one byte-identical update datagram")
        result[name + "_pcap_time_us"] = packets[0][0]
    received = out/"flight/received-v2.bin"
    if received.read_bytes() != expected:
        raise ValueError("onboard file differs from the modeled update bytes")
    if result["ground_pcap_time_us"] > result["obc_pcap_time_us"]:
        raise ValueError("modeled receive preceded modeled send")
    return result


def decode_report(path, component, release, session):
    data = path.read_bytes()
    layout = component[f"release{release}.so"]
    header = layout["header_size"]
    if len(data) != layout["report_size"] or int.from_bytes(data[:2], "big") != 0x09FA:
        raise ValueError(f"invalid release {release} CCSDS report")
    if int.from_bytes(data[4:6], "big") + 7 != len(data):
        raise ValueError("CCSDS report length mismatch")
    tag = data[header:header+4].decode("ascii")
    observed_session = data[header+4:header+20]
    cycle = int.from_bytes(data[header+20:header+24], sys.byteorder)
    triggered = bool(data[header+24])
    values = struct.unpack_from("=8d", data, layout["values_offset"])
    input_q, output_q = values[:4], values[4:]
    dot = min(1.0, abs(sum(a*b for a, b in zip(input_q, output_q))))
    angle = 2 * math.degrees(math.acos(dot))
    expected_tag = f"REL{release}"
    if tag != expected_tag or observed_session != session:
        raise ValueError("release report identity mismatch")
    expected_trigger = release == 2
    expected_angle = 30.0 if expected_trigger else 0.0
    if triggered != expected_trigger or abs(angle-expected_angle) > 1e-6:
        raise ValueError("release report does not show the declared scenario behavior")
    return dict(tag=tag, session=session.hex(), cycle=cycle, triggered=triggered,
                input_xyzw=input_q, output_xyzw=output_q, delta_deg=angle,
                sha256=sha(path))


def container_json(name, action):
    raw = subprocess.check_output(["docker", "exec", name, "python3",
                                   "/bench/version_ops/onboard.py", action], text=True)
    return json.loads(raw) if action == "status" else None


def wait_for(path, timeout, process=None):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file() and path.stat().st_size:
            return
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"flight process stopped before {path.name}")
        time.sleep(.1)
    raise TimeoutError(f"timed out waiting for {path}")


def run(out, nos3, image):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    flight = out/"flight"
    flight.mkdir()
    approved = out/"approved"
    approved.mkdir()
    session = secrets.token_bytes(16)
    (flight/"session.bin").write_bytes(session)

    image_id = subprocess.check_output(["docker", "image", "inspect", "-f", "{{.Id}}", image], text=True).strip()
    subprocess.run(["docker", "run", "--rm", "--network", "none",
                    "--user", f"{os.getuid()}:{os.getgid()}",
                    "-v", f"{nos3}:{nos3}:ro", "-v", f"{STAR}:/bench:ro",
                    "-v", f"{approved}:/output", image_id,
                    "python3", "/bench/version_ops/build_release.py", str(nos3), "/output"], check=True)
    component = json.loads((approved/"component.json").read_bytes())
    (out/"approved.json").write_bytes((approved/"component.json").read_bytes())

    default_omnet = Path.home()/"omnetpp-6.0.3"
    if not (default_omnet/"setenv").is_file():
        default_omnet = Path.home()/"omnetpp-work/omnetpp-6.0.3"
    omnet = Path(os.environ.get("LIVE_OMNET_ROOT", default_omnet))
    inet = Path(os.environ.get("LIVE_INET_EMU", Path.home()/"inet-4.5.4-emu"))
    library = out/"libUploadEndpoint.so"
    subprocess.run(["g++", "-std=c++17", "-O2", "-fPIC", "-shared", "-DINET_IMPORT",
                    "-I", inet/"src", "-I", omnet/"include", HERE/"UploadEndpoint.cc",
                    "-L", inet/"src", "-lINET", "-L", omnet/"lib", "-loppsim", "-o", library], check=True)
    write_upload(out/"update.pcap", approved/"release2.so")

    name = "s3-adcs-" + session.hex()[:12]
    args = ["docker", "run", "--rm", "--name", name, "--network", "none",
            "--user", f"{os.getuid()}:{os.getgid()}", "--sysctl", "fs.mqueue.msg_max=10000",
            "--ulimit", "rtprio=99", "--cap-add", "SYS_NICE",
            "--add-host", "nos-engine-server:127.0.0.1",
            "--add-host", "sc01-nos-engine-server:127.0.0.1",
            "--add-host", "fortytwo:127.0.0.1", "--add-host", "nos-fsw:127.0.0.1",
            "-v", f"{nos3}:{nos3}:ro", "-v", f"{STAR}:/bench:ro",
            "-v", f"{flight}:/evidence", "-v", f"{approved}:/approved:ro",
            "-v", f"{out/'approved.json'}:/ops/approved.json:ro",
            "-e", f"NOS3_DIR={nos3}", "-e", "INITIAL_RELEASE=1"]
    with (out/"flight.log").open("w") as log, subprocess.Popen(
            [*args, image_id, "bash", "/bench/version_ops/boot.sh"],
            stdout=log, stderr=subprocess.STDOUT) as proc:
        try:
            wait_for(flight/"v1.ccsds", 60, proc)
            before = container_json(name, "status")
            run_model(out, ini=HERE/"link.ini", config="ScenarioAppUpload",
                      extra_ned=[HERE], libraries=[library])
            wire = verify_transfer(out, approved/"release2.so")
            container_json(name, "activate")
            wait_for(flight/"v2.ccsds", 60, proc)
            after = container_json(name, "status")
        finally:
            if proc.poll() is None:
                subprocess.run(["docker", "stop", "-t", "3", name], check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            proc.wait(timeout=15)

    expected1 = component["release1.so"]["sha256"]
    expected2 = component["release2.so"]["sha256"]
    if before["sha256"] != expected1 or not before["maps"]:
        raise ValueError("baseline release is not mapped from the approved inode")
    if after["sha256"] != expected2 or not after["maps"] or after["inode"] == before["inode"]:
        raise ValueError("replacement release is not mapped from a new approved inode")
    if before["pid"] != after["pid"] or before["start_ticks"] != after["start_ticks"] or before["boot_id"] != after["boot_id"]:
        raise ValueError("cFE process identity changed during app replacement")

    reports = {"before": decode_report(flight/"v1.ccsds", component, 1, session),
               "after": decode_report(flight/"v2.ccsds", component, 2, session)}
    evidence_paths = ["update.pcap", "ground.pcap", "obc.pcap", "approved.json", "flight.log",
                      "approved/release1.so", "approved/release2.so", "approved/release_rx.so",
                      "approved/component.json", "approved/release1-to-release2.patch",
                      "flight/received-v2.bin", "flight/startup.scr", "flight/v1.ccsds", "flight/v2.ccsds",
                      "flight/v1-app.log", "flight/v2-app.log"]
    result = dict(status="PASS", session=session.hex(), modeled_transfer=wire,
                  hashes=dict(ground_artifact=sha(approved/"release2.so"),
                              onboard_received=sha(flight/"received-v2.bin"),
                              installed=after["sha256"]),
                  process=dict(before=before, after=after), reports=reports,
                  evidence={path: sha(out/path) for path in evidence_paths})
    save(out/"result.json", result)
    write_report(out, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--nos3", type=Path, default=Path.home()/"nos3")
    parser.add_argument("--image", default="ivvitc/nos3-64:20251107")
    args = parser.parse_args()
    run(args.output, args.nos3.resolve(), args.image)
