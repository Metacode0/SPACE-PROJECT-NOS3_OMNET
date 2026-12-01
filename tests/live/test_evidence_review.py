"""Evidence interpretation tests: no containers, networking, builds or app updates."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest


REPO = Path(__file__).resolve().parents[2]
MODULE = REPO / "live_ot/tools/evidence_review.py"
spec = importlib.util.spec_from_file_location("evidence_review_test", MODULE)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def condition(name, burst, values):
    return {"condition": name, "burst": burst,
            "samples": [{"status": "received", "latency_ms": value} for value in values],
            "load_sent": None, "load_received_delta": None}


def test_higher_median_and_procedure_pass_do_not_establish_overload():
    report = {"status": "PASS", "baseline_file_preserved": True, "conditions": [
        condition("baseline", 0, [10, 11, 12]), condition("burst", 1, [20, 21, 22])]}
    result = review.telemetry(report)
    assert result["procedure_status"] == "PASS"
    assert result["status"] == "INCONCLUSIVE"
    assert result["descriptive_delay_increase"] is True
    assert result["overload_causality_established"] is False
    assert result["baseline_file_preservation"] == "UNVERIFIED"
    assert any("counters_missing" in reason for reason in result["limitations"])


def test_missing_baseline_does_not_invent_a_delta():
    result = review.telemetry({"conditions": [condition("burst", 1, [20])]})
    assert result["conditions"][0]["median_delta_ms"] is None
    assert result["descriptive_delay_increase"] is False


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, True, "15", None])
def test_invalid_samples_are_not_successful_measurements(value):
    result = review.telemetry({"conditions": [condition("baseline", 0, [value])]})
    assert result["conditions"][0]["valid_responses"] == 0
    assert result["conditions"][0]["invalid_responses"] == 1
    json.dumps(result, allow_nan=False)


def test_many_samples_do_not_substitute_for_experimental_controls():
    result = review.telemetry({"conditions": [condition("baseline", 0, [10] * 100),
                                             condition("burst", 1, [20] * 100)]})
    assert result["status"] == "INCONCLUSIVE"
    assert "independent_repeated_trials_not_verified" in result["limitations"]


def test_modes_only_are_partial_restoration():
    before = dict(zip(review.SCIENCE_FIELDS, ["OFF", "DISABLED", "SUNSAFE", "OFF", "SAFE"]))
    result = review.restoration(before, before)
    assert len(result["verified_fields"]) == 5
    assert result["status"] == "PARTIAL"
    assert result["full_restoration_verified"] is False
    assert "original_target_quaternion" in result["unverified"]
    assert review.restoration(before, dict(before, adcs_mode="INERTIAL"))["status"] == "FAIL"
    assert len(review.restoration({}, {})["missing_fields"]) == 5


def test_cli_preserves_input_and_refuses_overwrite(tmp_path):
    source, destination = tmp_path / "raw.json", tmp_path / "review.json"
    source.write_text('{"status":"PASS","conditions":[]}\n')
    original = source.read_bytes()
    command = [sys.executable, str(MODULE), "--tm-report", str(source), "--output", str(destination)]
    subprocess.run(command, check=True, capture_output=True)
    assessed = destination.read_bytes()
    assert source.read_bytes() == original
    assert json.loads(assessed)["assessment_type"] == "offline_review_not_a_new_run"
    assert subprocess.run(command, capture_output=True).returncode != 0
    assert destination.read_bytes() == assessed


def test_legacy_record_is_reassessed_without_changing_its_procedure_status():
    path = REPO / "live_ot/results/20261128-221237-tm-delay-video/report.json"
    if not path.exists():
        pytest.skip("historical results are not part of source checkout")
    result = review.telemetry(json.loads(path.read_text()))
    assert result["procedure_status"] == "PASS"
    assert result["conditions"][2]["median_delta_ms"] < 0
    assert result["status"] == "INCONCLUSIVE"
