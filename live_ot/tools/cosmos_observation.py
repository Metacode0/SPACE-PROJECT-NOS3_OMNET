"""Extract a ground observation from a completed COSMOS 4 telemetry log (read only)."""
import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "console"))
from nos3_link import parse_cosmos


def extract(run, filename, marker, nos3):
    # Marker times belong to the same ground UTC clock as COSMOS received_time.
    root = run.resolve(strict=True)
    path = (root / filename).resolve(strict=True)
    relative = path.relative_to(root)
    manifest = (root / "manifest.json").read_bytes()
    if not json.loads(manifest).get("started_utc"):
        raise ValueError("missing run identity")
    start = marker["start_utc_ns"]
    if type(start) is not int or marker["procedure"] not in ("ARDUCAM-HK-WAIT", "GENERIC-ADCS-INERTIAL-QBN"):
        raise ValueError("invalid procedure marker")
    camera = marker["procedure"] == "ARDUCAM-HK-WAIT"
    target, packet = ("ARDUCAM", "ARDUCAM_HK_TLM_T") if camera else ("GENERIC_ADCS", "GENERIC_ADCS_GNC")
    # The ADCS observation window is explicit so a much later packet cannot stand in for the test.
    end = marker["end_utc_ns"]
    earliest = start if camera else start + 60_000_000_000
    if type(end) is not int or end < earliest:
        raise ValueError("incomplete observation window")
    if camera and marker.get("request") != "CAM_SEND_HK_CC":
        raise ValueError("wrong camera request")
    if not camera and marker.get("target_xyzw") != [0, 0, 0, 1]:
        raise ValueError("expected identity target from the procedure record")
    hasher = hashlib.sha256()
    choice = None
    with path.open("rb") as log:
        def take(n):
            if n > 16 * 1024 * 1024:
                raise ValueError("oversized COSMOS record")
            value = log.read(n)
            if len(value) != n:
                raise ValueError("truncated COSMOS log")
            hasher.update(value)
            return value

        def field(n):
            return take(int.from_bytes(take(n), "big"))

        if not take(128).startswith(b"COSMOS4_TLM_"):
            raise ValueError("expected COSMOS4_TLM log")
        index = 0
        while True:
            flags = log.read(1)
            if not flags:
                break
            index += 1
            hasher.update(flags)
            if flags[0] & 0x40:
                field(4)
            sec, usec = struct.unpack(">II", take(8))
            if usec >= 1_000_000:
                raise ValueError("invalid COSMOS time")
            stamp = sec * 1_000_000_000 + usec * 1000
            name, kind, data = field(1), field(1), field(4)
            if (not flags[0] & 0x80 and name.decode("ascii") == target and kind.decode("ascii") == packet
                    and earliest <= stamp <= end and (choice is None or stamp < choice[0])):
                choice = (stamp, index, data)
    if choice is None:
        # Absence from one log does not prove monitoring continued throughout the wait.
        raise ValueError("no eligible packet in this log; no verdict")
    stamp, index, data = choice
    if len(data) < 7 or int.from_bytes(data[4:6], "big") + 7 != len(data):
        raise ValueError("invalid CCSDS packet length")
    event = {"procedure": marker["procedure"], "packet": packet}
    obs = {"run": root.name, "data_id": marker["data_id"], "clock": "COSMOS ground UTC ns",
           "source": str(relative), "source_sha256": hasher.hexdigest(), "record_number": index,
           "run_manifest_sha256": hashlib.sha256(manifest).hexdigest(), "component_test": event,
           "marker": marker, "received_utc_ns": stamp}
    if camera:
        if int.from_bytes(data[:2], "big") != 0x08C8:
            raise ValueError("wrong ARDUCAM HK message ID for referenced component revision")
        event.update(request=marker["request"], wait_start_ns=start, window_end_ns=end, first_new_packet_ns=stamp)
    else:
        definition = nos3 / "components/generic_adcs/gsw/GENERIC_ADCS/cmd_tlm/GENERIC_ADCS_TLM.txt"
        raw = definition.read_bytes()
        gnc = next((d for d in parse_cosmos(raw.decode()) if d.name == packet), None)
        if gnc is None:
            raise ValueError("missing GNC telemetry definition")
        if int.from_bytes(data[:2], "big") != gnc.stream_id:
            raise ValueError("ADCS packet ID differs from the dictionary")
        fields = {item.name: item for item in gnc.items}
        def number(key, fmt):
            item = fields[key]
            if item.offset is None or item.offset % 8 or item.bits != struct.calcsize(fmt) * 8:
                raise ValueError("unsupported field layout: " + key)
            return struct.unpack_from(("<" if item.endian == "LITTLE_ENDIAN" else ">") + fmt,
                                      data, item.offset // 8)[0]
        if number("MODE", "B") != 3 or number("Q_VALID", "B") != 1:
            raise ValueError("sample is outside inertial mode or has no valid estimated attitude")
        obs.update(target_xyzw=marker["target_xyzw"], actual_xyzw=[number("QBN_"+str(i), "d") for i in range(4)],
                   frame="NOS3 GENERIC_ADCS inertial to body, xyzw", dictionary_sha256=hashlib.sha256(raw).hexdigest())
        event.update(mode="INERTIAL_MODE", seconds_since_command=(stamp-start)/1e9)
    return obs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("log")
    parser.add_argument("marker", type=Path)
    parser.add_argument("--nos3", type=Path, default=Path(os.environ.get("NOS3_DIR", Path.home() / "nos3")))
    args = parser.parse_args()
    print(json.dumps(extract(args.run, args.log, json.loads(args.marker.read_bytes()), args.nos3), allow_nan=False))
