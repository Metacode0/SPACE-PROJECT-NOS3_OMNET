"""Ground analysis of paired observations; all timestamps use one declared clock."""
import json
import math
import re
import sys


def normalize(values):
    if len(values) != 4 or not all(type(v) in (int, float) and math.isfinite(v) for v in values):
        raise ValueError("expected four finite quaternion components")
    norm = math.hypot(*values)
    if norm == 0 or not math.isfinite(norm):
        raise ValueError("invalid quaternion norm")
    return [v / norm for v in values]


def delay_ms(profile, emitted, received):
    if type(emitted) != int or type(received) != int:
        raise ValueError("expected integer nanoseconds from a common clock")
    if received < emitted:
        raise ValueError("receive time precedes generation time")
    return (received - emitted) * profile["ms_per_ns"]


def attitude_deg(profile, target, actual):
    left, right = normalize(target), normalize(actual)
    # Shortest angular distance, including near zero and the q/-q equivalence.
    if sum(a * b for a, b in zip(left, right)) < 0:
        right = [-v for v in right]
    delta = math.hypot(*(a - b for a, b in zip(left, right)))
    total = math.hypot(*(a + b for a, b in zip(left, right)))
    return 4 * math.atan2(delta, total) * profile["deg_per_rad"]


def check(profile):
    expected = {"version", "ms_per_ns", "deg_per_rad"}
    if "flight_module_sha256" in profile:
        expected.add("flight_module_sha256")
        if not re.fullmatch(r"[0-9a-f]{64}", str(profile["flight_module_sha256"])):
            raise ValueError("invalid flight module hash")
    if set(profile) != expected or not isinstance(profile["version"], str) or not profile["version"].strip():
        raise ValueError("invalid analysis profile schema")
    for key in ("deg_per_rad", "ms_per_ns"):
        v = profile[key]
        if type(v) not in (int, float) or not math.isfinite(v) or v <= 0:
            raise ValueError("invalid conversion coefficient")


def reference_tests(profile):
    check(profile)
    identity = [0, 0, 0, 1]
    cases = [
        ("UNIT-TIME", "delay_ms", delay_ms(profile, 0, 1000000000), 1000),
        ("ROT-90", "attitude_error_deg", attitude_deg(profile, identity, [0, 0, 1, 1]), 90),
        ("ROT-SIGN", "attitude_error_deg", attitude_deg(profile, identity, [0, 0, 0, -1]), 0),
    ]
    return [{"requirement": req, "channel": channel, "expected": expected, "observed": result,
             "pass": math.isclose(result, expected, abs_tol=1e-9, rel_tol=1e-12)}
            for req, channel, result, expected in cases]


def measurements(profile, sample):
    values = {}
    for key in ("run", "source", "clock", "data_id"):
        if not isinstance(sample[key], str) or not sample[key].strip():
            raise ValueError("missing observation provenance: " + key)
    if "generated_ns" in sample or "received_ns" in sample:
        values["delay_ms"] = delay_ms(profile, sample["generated_ns"], sample["received_ns"])
    if "actual_xyzw" in sample or "target_xyzw" in sample:
        if not isinstance(sample.get("frame"), str) or not sample["frame"].strip():
            raise ValueError("missing common attitude frame")
        values["attitude_error_deg"] = attitude_deg(profile, sample["target_xyzw"], sample["actual_xyzw"])
    if not values and "component_test" not in sample:
        raise ValueError("no paired measurement")
    return values


def evaluate_limits(limits, values):
    checks = []
    for limit in limits:
        channel = limit["metric"]
        bound = limit["maximum"]
        if channel not in ("delay_ms", "attitude_error_deg"):
            raise ValueError("unknown metric")
        if type(bound) not in (float, int) or not math.isfinite(bound) or bound < 0:
            raise ValueError("invalid upper limit")
        for key in ("id", "source", "revision", "clause", "applicability"):
            if not isinstance(limit[key], str) or not limit[key].strip():
                raise ValueError("incomplete requirements citation: " + key)
        if channel in values:
            checks.append({"requirement": limit["id"], "channel": channel, "maximum": bound,
                           "observed": values[channel], "pass": values[channel] <= bound})
    return checks


CAMERA_HK = "ARDUCAM-HK-WAIT"
ADCS_QBN = "GENERIC-ADCS-INERTIAL-QBN"
COMPONENT_SOURCES = {
    CAMERA_HK: "https://github.com/nasa-itc/arducam/blob/d123f505885e8796e645c21550422340804c911d/gsw/ARDUCAM/lib/arducam_lib.rb#L9-L19",
    ADCS_QBN: "https://github.com/nasa-itc/generic_adcs/blob/01a2088629a3b05332c2457e5df8ec3d0eaceb30/gsw/GENERIC_ADCS/lib/generic_adcs_lib.rb#L186-L199",
}


def component_checks(sample, selected):
    """Evaluate recorded component-test observations at the original measurement points."""
    event = sample.get("component_test")
    if event is None:
        return []
    name = event["procedure"]
    if name not in COMPONENT_SOURCES or name not in selected:
        raise ValueError("procedure has no matching development-test plan")
    if name == CAMERA_HK:
        if event["packet"] != "ARDUCAM_HK_TLM_T" or event["request"] != "CAM_SEND_HK_CC":
            raise ValueError("unexpected camera test context")
        start, end, first = (event[k] for k in ("wait_start_ns", "window_end_ns", "first_new_packet_ns"))
        if type(start) is not int or type(end) is not int or end < start:
            raise ValueError("invalid observation window")
        if first is not None and (type(first) is not int or not start <= first <= end):
            raise ValueError("packet outside the recorded window")
        if first is None and end - start < 5_000_000_000:
            raise ValueError("incomplete five-second observation window")
        arrived = first is not None and first - start <= 5_000_000_000
        return [{"requirement": name, "channel": "hk_seen_by_deadline", "unit": "boolean",
                 "observed": int(arrived), "wait_ms": None if first is None else (first-start)/1e6,
                 "pass": arrived, "basis": COMPONENT_SOURCES[name]}]
    if (event["mode"] != "INERTIAL_MODE" or sample.get("target_xyzw") != [0, 0, 0, 1]
            or event["packet"] != "GENERIC_ADCS_GNC"):
        raise ValueError("unexpected ADCS test context")
    elapsed = event["seconds_since_command"]
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 60:
        raise ValueError("ADCS sample precedes the upstream wait")
    raw = sample["actual_xyzw"]
    normalize(raw)  # check finite quaternion; the upstream inequalities use raw components
    return [{"requirement": name + "-" + str(i), "channel": "QBN_" + str(i), "unit": "1",
             "observed": abs(v), "pass": abs(v) < 0.1 if i < 3 else abs(v) > 0.9,
             "basis": COMPONENT_SOURCES[name]} for i, v in enumerate(raw)]


def flight_dt_checks(profile, record):
    """Verify the captured component vectors before accepting their digest into the handoff."""
    expected_hash = profile.get("flight_module_sha256")
    if expected_hash is None and record is None:
        return []
    if not expected_hash or not isinstance(record, dict) or record.get("app") != "generic_adcs" or record["sha256"] != expected_hash or record.get("passed") is not True:
        raise ValueError("DT record does not identify the development build")
    identity = [0., 0., 0., 1.]
    rotation = [0., 0., math.sqrt(0.5), math.sqrt(0.5)]
    vectors = {"identity": (1, identity, identity, identity), "sensor_rotation": (1, rotation, identity, rotation),
               "mount_rotation": (1, identity, rotation, rotation), "invalid_sensor": (0, identity, identity, None)}
    checks = []
    seen = set()
    for row in record["checks"]:
        case = row["case"]
        if case not in vectors or case in seen:
            raise ValueError("unexpected DT vector")
        seen.add(case)
        valid, sensor, mount, expected = vectors[case]
        if (row["valid"], row["sensor"], row["mount"]) != (valid, sensor, mount):
            raise ValueError("DT vector inputs differ")
        ok = row["output_valid"] == valid and (expected is None or row["output"] == expected)
        checks.append({"requirement": "ST-BENCH-" + case, "channel": "vector_match", "unit": "boolean",
                       "observed": int(ok), "pass": ok, "data_id": case})
    if seen != set(vectors):
        raise ValueError("missing DT vector")
    return checks


def bind_flight_observation(profile, obs):
    expected = profile.get("flight_module_sha256")
    if expected and (expected != obs.get("app_sha256") or expected != obs.get("loaded_module", {}).get("sha256")
                     or obs["loaded_module"].get("app") != "generic_adcs"):
        raise ValueError("observed flight module differs from the tested build")


def run_tests(profile, plan):
    checks = reference_tests(profile)
    checks.extend(flight_dt_checks(profile, plan.get("flight_dt")))
    limits = plan["limits"]
    if not isinstance(limits, list) or not isinstance(plan["samples"], list):
        raise ValueError("expected arrays of requirements and samples")
    ids = [r["id"] for r in limits]
    procedures = plan.get("procedures", [])
    if (not isinstance(procedures, list) or set(procedures) - COMPONENT_SOURCES.keys()
            or len(procedures) != len(set(procedures))):
        raise ValueError("invalid component test selection")
    if len(set(ids)) != len(ids) or (bool(limits or procedures) != bool(plan["samples"])):
        raise ValueError("ambiguous or incomplete acceptance plan")
    covered = set()
    tested_procedures = set()
    for sample in plan["samples"]:
        rows = evaluate_limits(limits, measurements(profile, sample))
        covered.update(row["requirement"] for row in rows)
        native = component_checks(sample, procedures)
        if native:
            tested_procedures.add(sample["component_test"]["procedure"])
            rows.extend(native)
        if not rows:
            raise ValueError("sample has no applicable requirement")
        for row in rows:
            row["data_id"] = sample["data_id"]
        checks.extend(rows)
    if covered != set(ids) or tested_procedures != set(procedures):
        raise ValueError("each declared requirement needs a development-test sample")
    return checks


if __name__ == "__main__":
    req = json.load(sys.stdin)
    print(json.dumps(run_tests(req["profile"], req["plan"]), allow_nan=False))
