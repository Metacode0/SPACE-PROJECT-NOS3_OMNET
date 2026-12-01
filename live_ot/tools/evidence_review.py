"""Read-only assessment of recorded experiment evidence; never drives a testbed."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


SCIENCE_FIELDS = ("eps_switch_1", "star_tracker_enabled", "adcs_mode",
                  "momentum_management", "spacecraft_mode")
FAST_SCOPE = {
    "execution": "separate_42_process_with_adcs_function_adapter",
    "sensor_input": "42_body_truth_as_continuously_valid_tracker_fixture",
    "full_cfs_execution": False,
    "continuous_nos3_orbit": False,
    "fast_final_state_transferred_to_contact_replay": False,
    "ground_observed_pointing_error": False,
    "artifact_hash_meaning": "byte_identity_only_not_authorization",
}


def number(value):
    return (isinstance(value, (float, int)) and not isinstance(value, bool)
            and math.isfinite(value))


def restoration(before, after):
    """Five matching mode fields alone cannot establish a complete restoration."""
    before, after = before or {}, after or {}
    matched = [key for key in SCIENCE_FIELDS
               if key in before and key in after and before[key] == after[key]]
    missing = [key for key in SCIENCE_FIELDS if key not in before or key not in after]
    mismatched = [key for key in SCIENCE_FIELDS
                  if key in before and key in after and before[key] != after[key]]
    # These runners do not capture/verify these properties. Do not infer them
    # from a reload acknowledgement, a fresh HK packet, or a successful exit.
    unverified = ["original_target_quaternion", "original_telemetry_routes",
                  "restored_module_identity"]
    return {"status": "FAIL" if mismatched else "PARTIAL",
            "verified_fields": matched, "missing_fields": missing,
            "mismatched_fields": mismatched, "unverified": unverified,
            "full_restoration_verified": False}


def telemetry(report):
    """Describe samples without treating a higher median as causal proof."""
    conditions, reasons = [], []
    for row in report.get("conditions", []):
        samples = row.get("samples", [])
        values = [s["latency_ms"] for s in samples
                  if s.get("status") == "received" and number(s.get("latency_ms"))
                  and s["latency_ms"] >= 0]
        invalid = sum(s.get("status") == "received" and
                      (not number(s.get("latency_ms")) or s["latency_ms"] < 0)
                      for s in samples)
        name = row.get("condition", "unnamed")
        if len(values) < 30:
            reasons.append(f"{name}: fewer_than_30_valid_samples")
        if invalid:
            reasons.append(f"{name}: invalid_latency_samples")
        if row.get("burst") and any(not number(row.get(k)) or row[k] < 0
                                    for k in ("load_sent", "load_received_delta")):
            reasons.append(f"{name}: measured_load_counters_missing")
        conditions.append({"condition": name, "burst": row.get("burst", 0),
                           "attempts": len(samples), "valid_responses": len(values),
                           "invalid_responses": invalid,
                           "nonresponses": sum(s.get("status") != "received" for s in samples),
                           "median_latency_ms": statistics.median(values) if values else None,
                           "max_latency_ms": max(values) if values else None})
    baselines = [r for r in conditions if r["condition"] == "baseline"]
    baseline = baselines[0]["median_latency_ms"] if len(baselines) == 1 else None
    if baseline is None:
        reasons.append("unique_valid_baseline_missing")
    if not any(r["burst"] for r in conditions):
        reasons.append("stress_conditions_missing")
    for row in conditions:
        median = row["median_latency_ms"]
        row["median_delta_ms"] = median - baseline if median is not None and baseline is not None else None
    reasons.extend(["independent_repeated_trials_not_verified",
                    "queue_delay_and_loss_not_measured",
                    "contact_conditions_not_controlled_in_report",
                    "request_response_identity_not_verified"])
    increased = any(r["burst"] and r["median_delta_ms"] is not None
                    and r["median_delta_ms"] > 0 for r in conditions)
    return {"status": "INCONCLUSIVE", "procedure_status": report.get("procedure_status", report.get("status", "UNKNOWN")),
            "descriptive_delay_increase": increased, "overload_causality_established": False,
            "denial_of_service_established": False, "conditions": conditions,
            "limitations": reasons,
            "sample_screen_note": "30 is a descriptive quality screen, not a power calculation or proof threshold",
            "baseline_file_preservation": "UNVERIFIED",
            "restoration_scope": "module_slot_only; full_runtime_state_not_verified"}


def read_record(path):
    data = json.loads(path.read_text())
    return data, {"path": str(path.resolve()),
                  "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tm-report", type=Path)
    parser.add_argument("--mission-dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.tm_report and not args.mission_dir:
        parser.error("provide --tm-report or --mission-dir")
    result = {"schema_version": 1, "assessment_type": "offline_review_not_a_new_run", "sources": []}
    if args.tm_report:
        data, source = read_record(args.tm_report)
        result["telemetry"] = telemetry(data)
        result["sources"].append(source)
    if args.mission_dir:
        records = {}
        for name in ("science-before.json", "science-restored.json", "impact/mission-impact.json"):
            records[name], source = read_record(args.mission_dir / name)
            result["sources"].append(source)
        result["restoration"] = restoration(records["science-before.json"], records["science-restored.json"])
        result["fast"] = {"scope": FAST_SCOPE, "recorded_metrics": records["impact/mission-impact.json"]}
    # Exclusive creation protects historical evidence from accidental overwrite.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    print(args.output)


if __name__ == "__main__":
    main()
