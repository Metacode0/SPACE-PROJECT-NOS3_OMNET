"""Regression checks for assessment scope, sample identity, and operational evidence."""
import copy
import json
import math
import sys
from pathlib import Path

import pytest

LIVE = Path(__file__).resolve().parents[2] / "live_ot"
sys.path.insert(0, str(LIVE / "services" / "assurance"))
sys.path.insert(0, str(LIVE / "tools"))
from measure import attitude_deg, evaluate_limits, measurements, reference_tests, run_tests
from observation_input import bind


def example(name):
    return json.loads((LIVE / "assurance" / (name + ".json")).read_bytes())


def test_reference_unit_and_double_cover():
    good = example("nominal")
    assert all(row["pass"] for row in reference_tests(good))
    assert [row["requirement"] for row in reference_tests(example("unit-error")) if not row["pass"]] == ["UNIT-TIME"]
    q = [1, 2, 3, 4]
    assert attitude_deg(good, q, [-v for v in q]) == 0
    assert attitude_deg(good, [0, 0, 0, 1], [1e-12, 0, 0, 1]) > 0


def test_development_limits_and_operational_samples():
    # This threshold covers a synthetic regression case, not an adopted mission limit.
    limit = {"id": "test-delay", "metric": "delay_ms", "maximum": 250,
             "source": "reference-observation.json", "revision": "test", "clause": "time pair",
             "applicability": "analytical test vector"}
    profile, obs = example("nominal"), example("reference-observation")
    plan = {"limits": [limit], "samples": [obs]}
    assert all(row["pass"] for row in run_tests(profile, plan))
    assert not evaluate_limits([limit], {"delay_ms": 251})[0]["pass"]
    with pytest.raises(ValueError):
        run_tests(profile, {"limits": [limit], "samples": []})
    invalid = copy.deepcopy(plan)
    invalid["limits"][0]["clause"] = ""
    with pytest.raises(ValueError):
        run_tests(profile, invalid)
    with pytest.raises(ValueError):
        measurements(profile, dict(obs, received_ns=0))
    with pytest.raises(ValueError):
        attitude_deg(profile, [math.nan, 0, 0, 1], [0, 0, 0, 1])


def test_source_binding_and_clock(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps(dict(started_utc="test", config="Run", inputs={"a": "b"})))
    obs = example("reference-observation")
    (tmp_path / "trace.jsonl").write_text(json.dumps(obs) + "\n")
    loc = {"file": "trace.jsonl", "line": 1}
    spec = dict(data_id=obs["data_id"], clock=obs["clock"],
                records={"generated_ns": loc, "received_ns": loc})
    bound = bind(tmp_path, spec)
    assert measurements(example("nominal"), bound) == {"delay_ms": 250}
    assert len(bound["records"]["received_ns"]["sha256"]) == 64
    with pytest.raises(ValueError):
        bind(tmp_path, dict(spec, clock="different"))
    with pytest.raises(ValueError):
        bind(tmp_path, dict(spec, data_id="wrong sequence"))


def test_published_component_predicates():
    from measure import component_checks
    plan = example("nos3-component-plan")
    assert all(row["pass"] for row in run_tests(example("nominal"), plan))
    hk, adcs = plan["samples"]
    hk["component_test"]["first_new_packet_ns"] = None
    assert component_checks(hk, plan["procedures"])[0]["pass"] is False
    hk["component_test"]["window_end_ns"] -= 1
    with pytest.raises(ValueError, match="incomplete"):
        component_checks(hk, plan["procedures"])
    adcs["actual_xyzw"] = [0.1, 0, 0, 0.9]
    assert [x["pass"] for x in component_checks(adcs, plan["procedures"])] == [False, True, True, False]
    adcs["component_test"]["seconds_since_command"] = 59
    with pytest.raises(ValueError, match="precedes"):
        component_checks(adcs, plan["procedures"])


def test_cosmos4_camera_window_and_missing_packet(tmp_path):
    import struct
    from cosmos_observation import extract
    (tmp_path / "manifest.json").write_text('{"started_utc":"fixture"}')
    header = b"COSMOS4_TLM_".ljust(128, b" ")
    data = bytes.fromhex("08c8c000000000")
    def field(raw, width):
        return len(raw).to_bytes(width, "big") + raw
    def packet(sec, flags):
        return (struct.pack(">BII", flags, sec, 0) + field(b"ARDUCAM", 1) +
                field(b"ARDUCAM_HK_TLM_T", 1) + field(data, 4))
    (tmp_path / "test.bin").write_bytes(header + packet(10, 0x80) + packet(12, 0))
    mark = {"start_utc_ns": 10_000_000_000, "end_utc_ns": 16_000_000_000, "data_id": "a",
            "request": "CAM_SEND_HK_CC", "procedure": "ARDUCAM-HK-WAIT"}
    obs = extract(tmp_path, "test.bin", mark, tmp_path)
    assert obs["record_number"] == 2
    assert obs["component_test"]["first_new_packet_ns"] == 12_000_000_000
    with pytest.raises(ValueError, match="no eligible"):
        extract(tmp_path, "test.bin", dict(mark, end_utc_ns=11_000_000_000), tmp_path)
