"""Check the evidence gates that separate nominal OT from modeled impacts."""
import math
from pathlib import Path
import sys

import pytest

BENCH = Path(__file__).resolve().parents[2]/"live_ot/scenarios/star_tracker"
sys.path.insert(0, str(BENCH))
from staged_evaluation import check_attitude_ot, declared_tests
from operations_assessment import monitor_residual, read_queue


def test_dt_rejects_duplicate_and_missing_cases():
    names = ["identity", "sensor_rotation", "mount_rotation", "invalid_sensor"]
    result = dict(checks=[dict(case=k, passed=True) for k in names], passed=True)
    assert declared_tests(result)
    result["checks"][-1]["case"] = "identity"
    assert not declared_tests(result)


def test_ot_rejects_unaccounted_valid_and_invalid_cycles():
    r = dict(paired=2, paired_with_truth=2, paired_with_sensor=2, input_cycles=3,
             modes={"3":2}, excluded=dict(invalid_input=1, invalid_input_output_invalid=1),
             maximum_deg=dict(reference_flight_deg=0., sensor_input_deg=0.))
    assert check_attitude_ot(r)
    r["excluded"]["invalid_input_output_invalid"] = 0
    assert not check_attitude_ot(r)
    r["excluded"]["invalid_input_output_invalid"] = 1
    r["paired_with_truth"] = 1
    assert not check_attitude_ot(r)


def test_monitor_uses_only_synchronous_sensor_and_command_information():
    identity = (0.,0.,0.,1.)
    assert monitor_residual(identity,identity,identity) == 0
    h = math.radians(15)
    assert monitor_residual(identity,(0.,0.,math.sin(h),math.cos(h)),identity) == pytest.approx(30)


def test_queue_warning_preserves_event_order_at_same_time(tmp_path):
    f = tmp_path/"queue.vec"
    f.write_text("vector 2 SpaceLinkTest.sat.wlan[0].queue queueLength:vector ETV\n"
                 "vector 4 SpaceLinkTest.sat.wlan[0].queue droppedPacketLengthsQueueOverflow:vector ETV\n"
                 "2 11 248 160\n4 20 248 800\n")
    r = read_queue(f,160)
    assert r["warning_at_time_event"] == (248,11)
    assert r["first_drop_time_event"] == (248,20)
    assert r["drop_events"] == 1
