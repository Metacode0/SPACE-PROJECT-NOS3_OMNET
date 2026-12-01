"""Regression checks for the AOS/update/FAST mission demonstrator."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
RUNNER = REPO / "live_ot/scripts/run_adcs_mission_demo.py"
REPORTER = REPO / "live_ot/scenarios/star_tracker/closed_loop/mission_report.py"
CONFIG = REPO / "live_ot/scenarios/adcs_mission.yaml"
NOS3_SCRIPT = REPO / "live_ot/nos3/nos3.sh"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def row(t, angle_deg):
    import math
    half = math.radians(angle_deg) / 2
    values = {"t": t, "est_valid": 1, "body_x": 0, "body_y": 0,
              "body_z": math.sin(half), "body_w": math.cos(half),
              "est_x": 0, "est_y": 0, "est_z": math.sin(half), "est_w": math.cos(half)}
    values.update({f"wheel_h_{axis}": 0.01 for axis in "xyz"})
    return values


def test_report_binds_candidate_hash_and_measures_pointing(tmp_path):
    reporter = load(REPORTER, "mission_report_test")
    module = tmp_path / "candidate-module.so"
    module.write_bytes(b"received candidate")
    fields = list(row(0, 0))
    for case, angle in (("baseline", 1), ("candidate", 30)):
        with (tmp_path / f"{case}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerows([row(0, angle), row(1, angle)])
    digest = hashlib.sha256(module.read_bytes()).hexdigest()
    (tmp_path / "inputs.json").write_text(json.dumps({"time_mode": "FAST", "duration_s": 1,
        "modules_sha256": {"baseline": "0" * 64, "candidate": digest}}))
    reporter.main(tmp_path)
    report = json.loads((tmp_path / "mission-impact.json").read_text())
    assert report["artifact_identity"]["candidate"] == digest
    assert report["baseline"]["final_window_body_median_deg"] < 2
    assert report["candidate"]["final_window_body_median_deg"] > 29


def test_runner_declares_real_and_fast_scopes_and_always_rolls_back():
    text = RUNNER.read_text()
    assert '"CFDP_UPLINK"' in text and "run_adcs_cfdp_update.sh" in text
    assert '"FAST_ORBIT"' in text and "closed_loop/run.py" in text
    assert '"fast_scope": "42 dynamics and received ADCS module; no OMNeT packets"' in text
    assert '"CONTACT_REPLAY"' in text and "wait_contact_telemetry" in text
    assert '"network_scope": "actual CFDP upload and actual post-jump ADCS telemetry"' in text
    assert 'a.next_contact == "off"' in text and 'state.skip("CONTACT_REPLAY"' in text
    assert "finally:" in text and "rollback_candidate" in text
    assert '"science-state"' in text and '"science-configure"' in text
    assert 'contact-science-state.json' in text and 'science-restored.json' in text


def test_science_context_requires_every_operational_precondition():
    runner = load(RUNNER, "mission_science_context_test")
    assert runner.SCIENCE_ACTIVE == {
        "eps_switch_1": "ON",
        "star_tracker_enabled": "ENABLED",
        "adcs_mode": "INERTIAL",
        "momentum_management": "ON",
        "spacecraft_mode": "SCIENCE",
    }
    runner.require_science_state(dict(runner.SCIENCE_ACTIVE), runner.SCIENCE_ACTIVE, "test")
    wrong = dict(runner.SCIENCE_ACTIVE, adcs_mode="PASSIVE")
    try:
        runner.require_science_state(wrong, runner.SCIENCE_ACTIVE, "test")
    except RuntimeError as exc:
        assert "adcs_mode" in str(exc)
    else:
        raise AssertionError("PASSIVE ADCS must not satisfy the science context")


def test_nos3_science_commands_are_in_band_verified_and_reversible():
    text = NOS3_SCRIPT.read_text()
    for command in (
        "GENERIC_EPS_RADIO GENERIC_EPS_SWITCH_CC",
        "GENERIC_STAR_TRACKER_RADIO GENERIC_STAR_TRACKER_ENABLE_CC",
        "GENERIC_ADCS_RADIO GENERIC_ADCS_SET_MODE_CC with GNC_MODE INERTIAL_MODE",
        "GENERIC_ADCS_RADIO GENERIC_ADCS_INERTIAL_QUATERNION_CC",
        "GENERIC_ADCS_RADIO GENERIC_ADCS_SET_MOMENTUM_MANAGEMENT_CC",
        "MGR_RADIO MGR_SET_MODE_CC with SPACECRAFT_MODE SCIENCE",
    ):
        assert command in text
    assert "science-state)" in text and "science-restore)" in text
    assert "science-state telemetry timeout" in text
    assert "science-route-on)" in text and "science-route-off)" in text
    assert "MSGID 2371" in text


def test_next_contact_default_is_explicit_and_bounded():
    import yaml
    cfg = yaml.safe_load(CONFIG.read_text())
    assert cfg["next_contact_mode"] in ("phase-jump", "off")
    assert 1 <= cfg["duration_s"] <= 86400
