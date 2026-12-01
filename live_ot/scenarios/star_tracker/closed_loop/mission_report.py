"""Summarise baseline/candidate 42 FAST traces without inventing a network result."""
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from evidence_review import FAST_SCOPE


def qangle(row, prefix, goal):
    q = [float(row[f"{prefix}_{axis}"]) for axis in "xyzw"]
    norm = math.sqrt(sum(v*v for v in q))
    if not math.isfinite(norm) or abs(norm - 1.0) > 1e-5:
        raise ValueError(f"invalid {prefix} quaternion")
    dot = min(1.0, abs(sum(a*b for a, b in zip(q, goal))))
    return math.degrees(2.0 * math.acos(dot))


def one(path):
    rows = list(csv.DictReader(path.open()))
    if len(rows) < 2:
        raise ValueError(f"incomplete trace: {path}")
    t = [float(r["t"]) for r in rows]
    if any(not math.isfinite(v) for v in t) or any(b <= a for a, b in zip(t, t[1:])):
        raise ValueError(f"non-monotonic trace: {path}")
    # 42 and generic_adcs use x,y,z,w; identity has the real component last.
    body = [qangle(r, "body", (0.0, 0.0, 0.0, 1.0)) for r in rows]
    valid_estimates = [qangle(r, "est", (0.0, 0.0, 0.0, 1.0))
                       for r in rows if float(r["est_valid"]) == 1.0]
    momentum = [math.sqrt(sum(float(r[f"wheel_h_{axis}"])**2 for axis in "xyz")) for r in rows]
    if any(not math.isfinite(v) for v in momentum):
        raise ValueError(f"non-finite wheel momentum: {path}")
    tracker_fixture_valid = (sum(float(r["st_valid"]) == 1.0 for r in rows)
                             if all("st_valid" in r for r in rows) else None)
    model_tracker_valid = (sum(float(r["model_st_valid"]) == 1.0 for r in rows)
                           if all("model_st_valid" in r for r in rows) else None)
    tail_at = t[0] + (t[-1] - t[0]) * 0.9
    tail = [v for when, v in zip(t, body) if when >= tail_at]
    good = sum(v <= 5.0 for v in body)
    return {
        "samples": len(rows), "simulated_duration_s": t[-1] - t[0],
        "trace_start_s": t[0], "trace_end_s": t[-1],
        "peak_body_pointing_error_deg": max(body),
        "final_body_pointing_error_deg": body[-1],
        "final_window_body_median_deg": statistics.median(tail),
        "valid_estimate_samples": len(valid_estimates),
        "tracker_fixture_valid_samples": tracker_fixture_valid,
        "model_tracker_valid_samples": model_tracker_valid,
        "peak_estimated_attitude_error_deg": max(valid_estimates) if valid_estimates else None,
        "peak_wheel_momentum_nms": max(momentum),
        "pointing_within_5deg_percent": 100.0 * good / len(body),
    }


def main(out):
    inputs = json.loads((out/"inputs.json").read_text())
    actual_digest = hashlib.sha256((out/"candidate-module.so").read_bytes()).hexdigest()
    if actual_digest != inputs["modules_sha256"]["candidate"]:
        raise ValueError("candidate file hash differs from recorded analysis input")
    baseline, candidate = one(out/"baseline.csv"), one(out/"candidate.csv")
    duration = inputs["duration_s"]
    if not isinstance(duration, (float, int)) or isinstance(duration, bool) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("invalid requested duration")
    if any(abs(trace["simulated_duration_s"] - duration) > 0.11 for trace in (baseline, candidate)):
        raise ValueError("trace duration does not cover requested analysis interval")
    if any(abs(baseline[k] - candidate[k]) > 1e-6 for k in ("trace_start_s", "trace_end_s")):
        raise ValueError("baseline and candidate cover different time intervals")
    delta = {
        "peak_body_pointing_error_deg": candidate["peak_body_pointing_error_deg"] - baseline["peak_body_pointing_error_deg"],
        "final_window_body_median_deg": candidate["final_window_body_median_deg"] - baseline["final_window_body_median_deg"],
        "pointing_within_5deg_percentage_points": candidate["pointing_within_5deg_percent"] - baseline["pointing_within_5deg_percent"],
    }
    result = {
        "status": "COMPLETE", "engine": "42 + received generic_adcs module",
        "time_mode": inputs["time_mode"], "requested_duration_s": inputs["duration_s"],
        "artifact_identity": inputs["modules_sha256"],
        "candidate_file_hash_verified": True,
        "measurement_scope": FAST_SCOPE,
        "interpretation": "Controlled simulation comparison; not a live full-cFS orbit or observed ground telemetry",
        "baseline": baseline, "candidate": candidate, "candidate_minus_baseline": delta,
    }
    (out/"mission-impact.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(out/"mission-impact.json")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
