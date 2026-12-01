"""Independent observations from a public reference maneuver and offline RF playback."""
import csv
import hashlib
import math
from pathlib import Path
import statistics
import subprocess
import sys

from analyse import packets
from closed_loop.report import GOAL, angle, inverse, plot, product
from run import HERE, sha
from scenario_review import load


def csv_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def quat(row, key):
    q = tuple(float(row[key+"_"+a]) for a in "xyzw")
    if not all(map(math.isfinite, q)) or abs(sum(v*v for v in q)-1) > 1e-6:
        raise ValueError("invalid quaternion: "+key)
    return q


def monitor_residual(sensor, control_error, target):
    # Invert err = target * estimate^-1. Only synchronous onboard-equivalent
    # inputs enter this check. Identity mounting is verified by the experiment.
    estimated = product(inverse(control_error), target)
    return angle(sensor, estimated)


def summarize_step(out, tick_s, monitor_deg):
    normal = csv_rows(out/"normal.csv")
    step = csv_rows(out/"maneuver.csv")
    if len(normal) != len(step) or len(step) != 1201:
        raise ValueError("incomplete control trace")
    prefix = []
    series = []
    alarms = {"normal": [], "maneuver": []}
    with (out/"observations.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(["case","time_s","sensor_vs_equivalent_estimate_deg","alarm","body_error_deg","control_error_deg"])
        for i, pair in enumerate(zip(normal, step)):
            for case, row in zip(alarms, pair):
                t = float(row["t"])
                if abs(t-i*.1)>1e-7 or row["st_valid"]!="1" or row["est_valid"]!="1":
                    raise ValueError("time or input validity mismatch")
                sensor, err, body = (quat(row,k) for k in ("st","err","body"))
                residual = monitor_residual(sensor,err,GOAL)
                body_err = angle(GOAL,body)
                control_err = angle((0,0,0,1),err)
                warning = residual > monitor_deg
                if warning:
                    alarms[case].append((t,body_err))
                w.writerow((case,t,residual,int(warning),body_err,control_err))
                if case == "maneuver":
                    estimated = quat(row,"est")
                    h = math.radians(15) if t >= tick_s else 0.
                    equivalent = product(estimated, (0,0,math.sin(h),math.cos(h)))
                    expected_error = product(GOAL,inverse(equivalent))
                    series.append((t,body_err,control_err,angle(expected_error,err)))
            if i*.1 < tick_s:
                prefix.append(pair[0] == pair[1])
    graph = {"normal": [], "maneuver": []}
    for row in csv_rows(out/"observations.csv"):
        graph[row["case"]].append(dict(t=float(row["time_s"]), body_error_deg=float(row["body_error_deg"]),
                                       controller_error_deg=float(row["control_error_deg"])))
    plot(out, graph, step_at=tick_s, filename="maneuver.png")
    final = [r for r in series if r[0]>=100]
    obs = dict(step_s=tick_s, identical_pre_step_rows=sum(prefix), pre_step_rows=len(prefix),
               equivalent_error_residual_max_deg=max(r[3] for r in series),
               final_window_s=[100,120], body_median_deg=statistics.median(r[1] for r in final),
               control_median_deg=statistics.median(r[2] for r in final))
    first = alarms["maneuver"][0] if alarms["maneuver"] else (None,None)
    mon = dict(warning_threshold_deg=monitor_deg, normal_flagged_samples=len(alarms["normal"]),
               pre_step_flagged_samples=sum(t<tick_s for t,_ in alarms["maneuver"]),
               first_alarm_s=first[0], latency_s=None if first[0] is None else first[0]-tick_s,
               body_error_at_alarm_deg=first[1])
    return obs, mon


def read_queue(vec, threshold):
    ids = {}
    first_warning = first_drop = None
    peak = drops = 0
    with vec.open() as stream:
        for line in stream:
            f = line.split()
            if len(f)==5 and f[0]=="vector" and f[2]=="SpaceLinkTest.sat.wlan[0].queue" and f[4]=="ETV":
                ids[f[1]] = f[3]
            if len(f)!=4 or f[0] not in ids:
                continue
            event = (float(f[2]),int(f[1]))
            if ids[f[0]]=="queueLength:vector":
                value = int(f[3])
                peak = max(peak,value)
                if value >= threshold and first_warning is None:
                    first_warning = event
            if ids[f[0]]=="droppedPacketLengthsQueueOverflow:vector":
                drops += 1
                if first_drop is None:
                    first_drop = event
    if "queueLength:vector" not in ids.values():
        raise ValueError("queue trace missing")
    return dict(peak_packets=peak, warning_at_time_event=first_warning,
                first_drop_time_event=first_drop, drop_events=drops)


def evaluate(out, plan, record, ops):
    model = out/"operations-model"
    step_dir = out/"reference-maneuver"
    c = plan["conditions"]
    with (out/"reference-maneuver.log").open("w") as log:
        subprocess.run([sys.executable,HERE/"closed_loop/run.py",step_dir,"--step-at",str(c["reference_step_s"])],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    if load(step_dir/"inputs.json")["module_sha256"] != sha(ops/"generic_adcs.so"):
        raise ValueError("maneuver stage identity mismatch")
    obs, mon = summarize_step(step_dir,c["reference_step_s"],c["attitude_monitor_deg"])
    evidence = [step_dir/f for f in ("normal.csv","maneuver.csv","inputs.json","observations.csv")]
    record("OPS-AD", obs["pre_step_rows"]>0 and obs["pre_step_rows"]==obs["identical_pre_step_rows"]
           and obs["equivalent_error_residual_max_deg"]<=1e-6, obs,evidence)
    record("MON-AD", mon["normal_flagged_samples"]==mon["pre_step_flagged_samples"]==0
           and mon["first_alarm_s"] is not None, mon,evidence)

    rf = model/"downlink"
    report = load(rf/"summary.json")
    bus = ops/"bus.ccsds"
    raw = packets(bus.read_bytes())
    expected = [hashlib.sha256(p.data).hexdigest() for p in sorted(raw,key=lambda p:p.time)]
    if report["source_sha256"]!=sha(bus):
        raise ValueError("RF source mismatch")
    traces = {}
    files = [bus, rf/"summary.json"]
    ordered = True
    for case in ("normal","single_batch"):
        path = rf/case
        vec, = path.glob("*.vec")
        sca, = path.glob("*.sca")
        traces[case] = read_queue(vec,c["rf_queue_warning_packets"])
        delivered = csv_rows(path/"deliveries.csv")
        # Check actual model input records as well as the reception ledger.
        from scapy.utils import RawPcapReader
        with RawPcapReader(str(path/"telemetry.pcap")) as stream:
            records = list(stream)
        if not records or records[-1][1].sec != 300:
            raise ValueError("missing post-run lookahead record")
        payloads = [hashlib.sha256(payload[4:]).hexdigest() for payload,_ in records[:-1]]
        ordered &= expected == payloads == [r["report_sha256"] for r in delivered]
        files.extend([vec,sca,path/"deliveries.csv",path/"telemetry.pcap",path/"ground.pcap"])
        if traces[case]["drop_events"] != report[case]["satellite_rf_queue_overflow"]:
            raise ValueError("vector/scalar drop counts disagree")
    a, b = report["normal"],report["single_batch"]
    record("OPS-TM", ordered and a["sent"]==b["sent"]==len(raw),
           dict(same_order_and_payloads=ordered,normal=a,single_batch=b),files)
    alarm = traces["single_batch"]["warning_at_time_event"]
    loss = traces["single_batch"]["first_drop_time_event"]
    record("MON-TM", traces["normal"]["warning_at_time_event"] is None and alarm is not None
           and loss is not None and alarm <= loss,
           dict(threshold_packets=c["rf_queue_warning_packets"],**traces),files)
