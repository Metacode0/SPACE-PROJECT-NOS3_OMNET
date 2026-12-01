"""Run both software-only scenario experiments and export their IV&V review evidence."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from run import HERE, save, sha


NASA = "https://swehb.nasa.gov/spaces/SITE/pages/119242809/NASA-STD-8739.8B"


def load(path):
    return json.loads(path.read_bytes())


def run_review(capture, output):
    capture = capture.resolve()
    output = output.resolve()
    dt = load(capture / "dt.json")
    baseline = capture / "generic_adcs.so"
    build = sha(baseline)
    if not build == dt["sha256"] == load(capture / "loaded.json")["sha256"]:
        raise ValueError("DT, archived binary, and normal cFS load records identify different builds")
    bus_hash = sha(capture / "bus.ccsds")
    if bus_hash != load(capture / "report.json")["files"]["bus.ccsds"]:
        raise ValueError("archived telemetry differs from the normal capture report")
    output.mkdir(parents=True, exist_ok=False)
    attitude = output / "attitude"
    link = output / "downlink"
    subprocess.run([sys.executable, HERE/"closed_loop/run.py", attitude], check=True)
    if load(attitude / "inputs.json")["module_sha256"] != build:
        raise ValueError("the installed ADCS module differs from the archived DT module")
    subprocess.run([sys.executable, HERE/"downlink_batch.py", capture, link], check=True)
    pointing = load(attitude / "summary.json")
    delivery = load(link / "summary.json")
    if delivery["source_sha256"] != bus_hash:
        raise ValueError("downlink playback differs from the archived telemetry")
    paths = [baseline, *(capture/name for name in ("dt.json", "loaded.json", "report.json", "bus.ccsds")),
             *(attitude/name for name in ("inputs.json", "summary.json", "normal.csv", "offset30.csv")),
             link/"summary.json"]
    for case in ("normal", "single_batch"):
        paths.extend(link/case/name for name in ("deliveries.csv", "ground.pcap", "telemetry.pcap"))
        scalar, = (link/case).glob("*.sca")
        paths.append(scalar)

    queue = {}
    for case in ("normal", "single_batch"):
        run = delivery[case]
        missing = run["sent"] - run["ground_received"]
        queue[case] = {
            "reports_unseen_at_model_stop": missing,
            "rf_queue_overflow_count": run["satellite_rf_queue_overflow"],
            "aggregate_counts_match": missing == run["satellite_rf_queue_overflow"],
            "delivered_median_release_to_ground_ms": run["median_release_to_ground_ms"],
        }
    review = {
        "standard": {"document": "NASA-STD-8739.8B", "url": NASA,
                     "4.4.2.41": "Review relationships among tests, code and allocated functions.",
                     "4.4.2.42": "Review objective criteria for nominal and off-nominal requirements.",
                     "4.4.2.43": "Review results against the associated acceptance criteria."},
        "baseline": {"build_sha256": build, "capture_sha256": bus_hash,
                     "dt_component_checks": {r["case"]: r["passed"] for r in dt["checks"]}},
        "attitude": {"execution": "installed ADCS routine in 42 with equivalent fixed reference",
                     "hypothesis": "an update biases attitude computed from healthy Star Tracker data",
                     "limited_evidence": "Controller error alone does not measure body pointing.",
                     "median_window_s": pointing["normal"]["final_window_s"],
                     "conditions": {case: {
                         "controller_error_deg": row["final_window_controller_median_deg"],
                         "independent_body_error_deg": row["final_window_body_median_deg"],
                         "body_x_axis_error_deg": row["final_window_body_x_axis_median_deg"],
                         "body_z_axis_error_deg": row["final_window_body_z_axis_median_deg"],
                     } for case, row in pointing.items()}},
        "downlink": {"execution": "two schedules of the same archived frames in OMNeT++",
                     "hypothesis": "concentrated report release can reduce downlink availability",
                     "limited_evidence": "Ground reception alone does not locate loss.",
                     "conditions": queue},
        "mission_acceptance": {"status": "NOT_EVALUATED",
                               "reason": "No mission-approved pointing limit or delivery deadline supplied."},
        "attack_entry_and_onboard_detection": "NOT_EVALUATED",
        "evidence_sha256": {os.path.relpath(p, output): sha(p) for p in paths},
    }
    staging = output/"review.tmp"
    save(staging, review)
    staging.replace(output/"review.json")
    return output/"review.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="completed normal NOS3/cFS run")
    parser.add_argument("output", type=Path, help="new results directory")
    args = parser.parse_args()
    print(run_review(args.capture, args.output))
