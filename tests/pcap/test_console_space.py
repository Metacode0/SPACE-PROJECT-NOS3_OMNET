"""웹 콘솔 우주 구간 상태(console/space.py) 시험: 컨테이너 FDS와 같은 궤도 식으로 패스를 찾는다."""
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "console"))
import space  # noqa: E402

spec = importlib.util.spec_from_file_location("ot_sim", REPO / "live_ot" / "services" / "ot_sim.py")
ot_sim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ot_sim)

SC = {"epoch": 1_000_000.0, "site": {"name": "고흥", "latitude_deg": 34.43, "longitude_deg": 127.53},
      "orbit": {"altitude_km": 550, "inclination_deg": 97.6, "raan_deg": 137, "arg_latitude0_deg": 12},
      "horizon_mask_deg": 5}


def test_pass_edges_match_fds_next_aos():
    # FDS next_aos(10 s 간격)와 콘솔 패스 시작(이분법)이 10 s 안에서 같다
    aos_fds, _ = ot_sim.next_aos(SC, 0.0, 5)
    first = space.passes(ot_sim.orbit_azel, SC, 0.0, 3 * 3600, 5)[0]
    assert abs(first["aos"] - aos_fds) <= 10
    assert first["los"] > first["aos"] and first["max_el"] >= 5
    # 끝점에서 앙각이 정말 mask를 지난다
    assert abs(ot_sim.orbit_azel(SC, first["aos"])[1] - 5) < 0.1
    assert abs(ot_sim.orbit_azel(SC, first["los"])[1] - 5) < 0.1


def test_state_relative_times_and_current_pass():
    p = space.passes(ot_sim.orbit_azel, SC, 0.0, 3 * 3600, 5)[0]
    mid = (p["aos"] + p["los"]) / 2
    st = space.state(ot_sim.orbit_azel, SC, SC["epoch"] + mid,
                     nos3={"offset": 0.03, "delta": 0.38, "epoch": SC["epoch"]}, follow=True)
    assert st["visible"] and st["pass"] is not None
    assert st["pass"]["aos"] < 0 < st["pass"]["los"]                  # 지금 기준 상대 초
    assert st["next"] is None or st["next"]["aos"] > st["pass"]["los"]
    assert st["track"][0][0] == -space.BEFORE_S and st["track"][-1][0] == space.AFTER_S
    assert st["nos3"] == {"offset": 0.03, "delta": 0.38, "follow": True, "synced_epoch": True}


def test_state_before_pass_has_next():
    p = space.passes(ot_sim.orbit_azel, SC, 0.0, 3 * 3600, 5)[0]
    st = space.state(ot_sim.orbit_azel, SC, SC["epoch"] + p["aos"] - 120)
    assert not st["visible"] and st["pass"] is None
    assert 119 <= st["next"]["aos"] <= 121 and "nos3" not in st


def test_follow_running_rejects_reused_pid(tmp_path):
    pf = tmp_path / "follow.pid"
    pf.write_text("1\n")                         # PID 1은 nos3.sh follow가 아니다
    assert not space.follow_running(pf)
    assert not space.follow_running(tmp_path / "none.pid")
