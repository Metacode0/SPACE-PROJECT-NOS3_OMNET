"""Reduce only the four telemetry topics from the local NOS3 evidence subscriber."""
import csv
import json
import math
import struct
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from run import HERE, save, sha
from build import REFERENCE

sys.path.insert(0, str(HERE.parents[2] / "console"))
sys.path.insert(0, str(HERE.parents[1] / "services/assurance"))
from nos3_link import parse_cosmos, space_packets
from measure import attitude_deg

SENSOR, DI, GNC, AC = 0x0936, 0x0941, 0x0943, 0x0944
PROFILE = {"deg_per_rad": 180 / math.pi}
IDENTITY = (0., 0., 0., 1.)


def packets(data):
    items = space_packets(data)
    if not items or sum(len(p.data) for p in items) != len(data) or any(
            p.kind != "TM" or p.mid not in (SENSOR, DI, GNC, AC) or p.truncated or p.time is None for p in items):
        raise ValueError("incomplete or unexpected telemetry stream")
    return items


def dictionaries(nos3):
    fields, hashes = {}, {}
    for name in ("generic_star_tracker", "generic_adcs"):
        path = nos3 / f"components/{name}/gsw/{name.upper()}/cmd_tlm/{name.upper()}_TLM.txt"
        hashes[name] = sha(path)
        for p in parse_cosmos(path.read_text()):
            fields[p.stream_id] = {i.name: i for i in p.items}
    return fields, hashes


def field(pkt, fields, name):
    item = fields[pkt.mid][name]
    if item.offset is None or item.offset % 8:
        raise ValueError("unaligned telemetry field " + name)
    code = {("FLOAT", 64): "d", ("UINT", 8): "B"}[item.type, item.bits]
    return struct.unpack_from(("<" if item.endian == "LITTLE_ENDIAN" else ">") + code, pkt.data, item.offset // 8)[0]


def truth_table(out):
    # 42 reports its sensor and dynamics on the same simulation tick. Identify a
    # sensor update by all four hardware codes. Reject keys seen in disjoint intervals.
    with (out/"Sc.csv").open() as data:
        body = {row["Sc_Time"]: tuple(float(row[f"Sc_qn_{i}"]) for i in range(1, 5))
                for row in csv.DictReader(data)}
    truth = {}
    previous = None
    with (out/"ScST.csv").open() as data:
        for row in csv.DictReader(data):
            time = row["ScST_Time"]
            key = None
            if row["Sc_ST1_Valid"] == "1":
                key = tuple(int(float(row[f"Sc_ST1_qn_{i}"]) * 32767 + 32768) for i in range(1, 5))
            if key is not None and key != previous:
                truth[key] = (float(time), body[time]) if key not in truth and time in body else None
            previous = key
    return truth


def analyse(out, nos3, replay):
    dt = json.loads((out/"dt.json").read_bytes())
    loaded = json.loads((out/"loaded.json").read_bytes())
    if not dt["passed"] or dt["sha256"] != loaded["sha256"] or sha(out/"generic_adcs.so") != loaded["sha256"]:
        raise ValueError("flight module provenance mismatch")
    items = packets((out/"bus.ccsds").read_bytes())
    fields, dict_hashes = dictionaries(nos3)
    def vector(packet, prefix):
        return tuple(field(packet, fields, prefix + str(i)) for i in range(4))

    frames = defaultdict(list)
    for p in items:
        frames[p.time].append(p)
    sensor = None
    truth = truth_table(out)
    rows = []
    counts = Counter()
    last_di = None
    for stamp, group in sorted(frames.items()):
        sensors = [p for p in group if p.mid == SENSOR]
        if sensors:
            sensor = sensors[-1] if len(sensors) == 1 else None
        inputs = [p for p in group if p.mid == DI]
        if not inputs:
            continue
        prev_di, last_di = last_di, stamp
        if len(inputs) != 1:
            counts["ambiguous_input"] += 1
            continue
        di, = inputs
        if field(di, fields, "ST_VALID") != 1:
            counts["invalid_input"] += 1
            flags = {field(p, fields, "Q_VALID") for p in group if p.mid == GNC}
            counts["invalid_input_output_invalid" if flags == {0} else "invalid_input_unconfirmed"] += 1
            continue
        q, mount = vector(di, "ST_Q_"), vector(di, "ST_QBS_")
        outputs = [p for p in group if p.mid == GNC]
        if not outputs:
            counts["missing_same_time_output"] += 1
            continue
        values = {(field(p, fields, "Q_VALID"), field(p, fields, "MODE"), vector(p, "QBN_")) for p in outputs}
        if len(values) != 1:
            counts["ambiguous_output"] += 1
            continue
        valid, mode, actual = values.pop()
        if valid != 1:
            counts["invalid_output_with_valid_input"] += 1
            continue
        row = dict(cfe_seconds=stamp, di_seq=di.seq, gnc_seqs=[p.seq for p in outputs], mode=mode,
                   input_xyzw=q, mount_xyzw=mount, flight_xyzw=actual)
        # Direct sensor-to-input comparison applies to this identity-mounted bench.
        if (mount == IDENTITY and sensor and prev_di is not None and prev_di < sensor.time <= stamp
                and field(sensor, fields, "STAR_TRACKER_IS_VALID") == 1):
            raw = vector(sensor, "STAR_TRACKER_Q")
            row.update(sensor_seq=sensor.seq, sensor_xyzw=raw, sensor_cfe_seconds=sensor.time,
                       sensor_input_deg=attitude_deg(PROFILE, raw, q))
            match = truth.get(tuple(round(v * 32767 + 32768) for v in raw))
            if match:
                tick, physical = match
                row.update(truth_42_seconds=tick, truth_xyzw=physical,
                           estimate_truth_deg=attitude_deg(PROFILE, physical, actual))
                targets = {vector(p, "INERTIAL_QBN_CMD_") for p in group if p.mid == AC}
                if mode == 3 and len(targets) == 1:
                    target, = targets
                    row.update(commanded_xyzw=target,
                               target_truth_deg=attitude_deg(PROFILE, target, physical))
        rows.append(row)
    if rows:
        stream = "".join(" ".join(map(str, [1, *r["input_xyzw"], *r["mount_xyzw"]]))+"\n" for r in rows)
        for module, key in (("generic_adcs.so", "replay"), ("reference-estimator.so", "reference")):
            command = [*replay[:-1], str(Path(replay[-1]).with_name(module))]
            output = subprocess.check_output(command, input=stream, text=True).splitlines()
            if len(output) != len(rows):
                raise ValueError("incomplete component replay")
            for row, line in zip(rows, output):
                flag, *q = map(float, line.split())
                if flag != 1:
                    raise ValueError("component replay discarded a valid input")
                row[key + "_xyzw"] = q
                row[key + "_flight_deg"] = attitude_deg(PROFILE, q, row["flight_xyzw"])
    save(out/"paired.json", rows)
    peaks = {key: max((r[key] for r in rows if key in r), default=None)
             for key in ("sensor_input_deg", "replay_flight_deg", "reference_flight_deg", "estimate_truth_deg", "target_truth_deg")}
    names = ("generic_adcs.so", "dt.json", "loaded.json", "bus.ccsds", "paired.json", "Sc.csv", "ScST.csv",
             "Inp_Sim.txt", "Inp_ScOutput.txt", "SC_NOS3.txt", "Inp_DI.txt", "Inp_ADAC.txt", "startup.scr",
             "st_observe.so", "replay", "reference-estimator.so", "Epoch.csv")
    report = dict(run=out.name, reference_estimator_commit=REFERENCE, app_sha256=loaded["sha256"], packets_by_mid=dict(Counter(hex(p.mid) for p in items)),
                  input_cycles=sum(1 for p in items if p.mid == DI), excluded=dict(counts), paired=len(rows),
                  paired_with_sensor=sum("sensor_seq" in r for r in rows),
                  paired_with_truth=sum("truth_xyzw" in r for r in rows), modes=dict(Counter(r["mode"] for r in rows)),
                  maximum_deg=peaks, mission_acceptance="NOT_EVALUATED", change_attribution="NOT_EVALUATED",
                  files={name: sha(out/name) for name in names}, dictionary_sha256=dict_hashes)
    save(out/"report.json", report)
    with_truth = [r for r in rows if "truth_xyzw" in r]
    if with_truth:
        # An ordinary operational sample for the existing assurance.sh observe entry point.
        r = max(with_truth, key=lambda v: v["estimate_truth_deg"])
        save(out/"observation.json", dict(run=out.name, data_id=f"DI-{r['di_seq']}", clock="42 acquisition tick",
              source="paired.json", source_sha256=sha(out/"paired.json"), report_sha256=sha(out/"report.json"),
              loaded_module=loaded, app_sha256=dt["sha256"], frame="NOS3 inertial to body xyzw", target_xyzw=r["truth_xyzw"],
              actual_xyzw=r["flight_xyzw"], reference="42 simulated body attitude at sensor acquisition"))
    return report
