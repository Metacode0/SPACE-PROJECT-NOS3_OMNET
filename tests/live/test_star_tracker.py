"""Evidence integrity regressions for the Star Tracker assessment."""
import sys
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[2] / "live_ot/scenarios/star_tracker"
sys.path.insert(0, str(BENCH))
from analyse import GNC, packets, truth_table
from measure import bind_flight_observation, flight_dt_checks


def test_truncated_and_wrong_topic_never_enter_downlink():
    packet = bytes.fromhex("0943c0000005000000010010")
    assert packets(packet)[0].mid == GNC
    for invalid in (packet[:-1], packet + b"\0", b"\x19" + packet[1:], b"\x08\x00" + packet[2:]):
        with pytest.raises(ValueError):
            packets(invalid)


def test_repeated_42_value_is_only_bound_in_one_contiguous_interval(tmp_path):
    (tmp_path/"Sc.csv").write_text("Sc_Time,Sc_qn_1,Sc_qn_2,Sc_qn_3,Sc_qn_4\n"
                                  + "".join(f"{i},0,0,0,1\n" for i in range(5)))
    header = "ScST_Time,Sc_ST1_Valid,Sc_ST1_qn_1,Sc_ST1_qn_2,Sc_ST1_qn_3,Sc_ST1_qn_4\n"
    history = "0,0,0,0,0,0\n1,1,0,0,0,1\n2,1,0,0,0,1\n"
    st = tmp_path/"ScST.csv"
    st.write_text(header + history)
    code = (32768, 32768, 32768, 65535)
    assert truth_table(tmp_path)[code][0] == 1
    st.write_text(header + history + "3,0,0,0,0,0\n4,1,0,0,0,1\n")
    assert truth_table(tmp_path)[code] is None


def test_site_binding_rejects_a_different_loaded_build_and_incomplete_dt():
    profile = {"flight_module_sha256": "a"*64}
    loaded = {"app": "generic_adcs", "sha256": "a"*64}
    obs = {"app_sha256": "a"*64, "loaded_module": loaded}
    bind_flight_observation(profile, obs)
    with pytest.raises(ValueError):
        bind_flight_observation(profile, dict(obs, loaded_module=dict(loaded, sha256="b"*64)))
    with pytest.raises(ValueError):
        flight_dt_checks(profile, dict(loaded, passed=True, checks=[]))
    with pytest.raises(ValueError):
        flight_dt_checks({}, dict(loaded, passed=True, checks=[]))
