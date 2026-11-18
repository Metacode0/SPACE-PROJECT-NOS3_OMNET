"""웹 콘솔 서버 시험: 시뮬레이션 시작 요청 값을 명령에 그대로 넣지 않는다."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "console"))
import server  # noqa: E402


class FakeRequest:
    def __init__(self, body):
        self.match_info = {"action": "start"}
        self.can_read_body = True
        self._body = body

    async def json(self):
        return self._body


def make_app(live: Path) -> server.App:
    app = server.App.__new__(server.App)   # 원본·pcap을 읽는 __init__은 건너뛴다
    app.args = SimpleNamespace(live="test-live")
    app.live = live
    return app


def test_sim_start_rejects_values_outside_allowlist(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(server, "run_cmd", lambda argv: (1, ""))          # 실행 중인 시뮬레이션 없음
    monkeypatch.setattr(server.subprocess, "Popen", lambda *a, **k: started.append(a))
    app = make_app(tmp_path)
    for ui in ["Qtenv; touch /tmp/x", "$(id)", ["Qtenv"], "cmdenv"]:
        resp = asyncio.run(app.sim_ctl(FakeRequest({"ui": ui})))
        assert resp.status == 400, ui
    assert started == []


def test_sim_start_runs_run_sh_without_shell(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(server, "run_cmd", lambda argv: (1, ""))
    monkeypatch.setattr(server.subprocess, "Popen", lambda argv, **k: started.append(argv))
    resp = asyncio.run(make_app(tmp_path).sim_ctl(FakeRequest({"ui": "Qtenv"})))
    assert resp.status == 200
    assert started == [[str(tmp_path / "scripts" / "run.sh"), "sim", "Qtenv"]]   # 셸 문자열이 아니라 인자 목록
    assert (tmp_path / "logs" / "sim-web-qtenv.log").exists()


# ---------------------------------------------------------------- NOS3 연계

def make_nos3_app(tmp_path: Path) -> server.App:
    script = tmp_path / "nos3.sh"
    script.write_text('#!/bin/sh\necho "Warning: overwriting previous environment for x"\necho "args: $*"\n')
    script.chmod(0o755)
    app = make_app(tmp_path)
    app.nos3_script = script
    return app


def test_nos3_action_rejects_values_outside_allowlist(tmp_path):
    app = make_nos3_app(tmp_path)
    for action in ["rm -rf /", ["noop"], None, "status; id"]:
        resp = asyncio.run(app.nos3_action(FakeRequest({"action": action})))
        assert resp.status == 400, action


def test_nos3_action_runs_fixed_arguments_and_hides_env_warnings(tmp_path):
    import json
    resp = asyncio.run(make_nos3_app(tmp_path).nos3_action(FakeRequest({"action": "noop"})))
    body = json.loads(resp.text)
    assert body == {"ok": True, "output": "args: send CFS_RADIO TO_NOOP"}


class FakeModel:
    """PacketHub이 쓰는 것만: IP → 노드, (출발, 도착, 포트) → 흐름."""
    NODES = {"10.30.20.12": "jn-gsw", "10.30.10.12": "jn-crypto", "10.30.1.11": "jn-nos3"}
    FLOWS = {6010: "C1", 8010: "S3", 8011: "S4", 6011: "C2"}

    def node_of(self, ip):
        return self.NODES.get(ip, ip)

    def flow(self, src, dst, sport, dport):
        return self.FLOWS.get(dport)

    def path_links(self, a, b):
        return []


def test_packet_hub_counts_nos3_hops_and_node_traffic(tmp_path):
    import json
    samples = json.loads((Path(__file__).parent / "data" / "nos3_samples.json").read_text())
    frame = {k: bytes.fromhex(v["first_frame"]) for k, v in samples.items()}
    spec = {"up": [{"flow": "C1", "site": "ctl"}, {"flow": "S3", "site": "gs"}, {"flow": "S3", "site": "sat"}],
            "down": [{"flow": "S4", "site": "sat"}, {"flow": "S4", "site": "gs"}, {"flow": "C2", "site": "ctl"}]}
    hub = server.PacketHub(FakeModel(), tmp_path, None, server.nos3_link.LinkMonitor(spec))

    async def feed():
        await hub.add("ctl", 10.0, frame["cmd_fc2"])
        await hub.add("ctl", 10.0, frame["cmd_fc2"])        # 같은 관측점에서 다시 기록된 같은 패킷은 한 번만
        await hub.add("gs", 10.1, frame["tc_frame"])
        await hub.add("sat", 10.2, frame["tc_frame"])       # 같은 프레임이 위성 쪽 관측점도 지났다
        await hub.add("sat", 11.0, frame["tm_frame"])
        await hub.add("gs", 11.1, frame["tm_frame"])
        await hub.add("ctl", 11.2, frame["tlm_0871"])
    asyncio.run(feed())
    snap = hub.link.snapshot()
    assert [h["count"] for h in snap["up"]] == [1, 1, 1]
    assert [h["count"] for h in snap["down"]] == [1, 1, 1]
    assert snap["commands"][0]["delivered"] is True
    assert snap["telemetry"][0]["count"] == 1
    gsw = hub.traffic.snapshot("jn-gsw")
    assert gsw["sent"]["nos3"][0] == 1 and gsw["recv"]["nos3"][0] == 1
    assert {p["node"] for p in gsw["peers"]} == {"jn-crypto"}


# ---------------------------------------------------------------- 흐름 판정의 우주·NOS3 처리, 시뮬레이션 시각 한도

def test_sim_time_limit_from_ini(tmp_path):
    ini = tmp_path / "omnetpp.ini"
    ini.write_text('[General]\nnetwork = X\nsim-time-limit = 7200s\n')
    assert server.sim_time_limit(ini) == 7200.0
    assert server.sim_time_limit(tmp_path / "없음.ini") is None


class FakeHub:
    def __init__(self, link=None):
        self.link = link
        self.sent = []

    async def broadcast(self, msg):
        self.sent.append(msg)


def flow_app(tmp_path, elevation, link=None):
    app = make_app(tmp_path)
    app.flow_results = {}
    app.hub = FakeHub(link)
    app.satellite_elevation = lambda: elevation   # (앙각, 차폐각)
    return app


def test_space_flow_is_skipped_when_satellite_is_below_horizon(tmp_path):
    app = flow_app(tmp_path, (-40.0, 5.0))
    r = asyncio.run(app.run_flow({"id": "S1", "src": "jn-fep", "dst": "jn-sat", "port": 8010, "expect": "allow",
                                  "scope": "space-pass"}))
    assert r["status"] == "SKIP" and "앙각 -40.0°" in r["output"]
    assert app.hub.sent[0]["result"]["id"] == "S1"


def test_nos3_flow_is_judged_from_link_observations(tmp_path):
    link = server.nos3_link.LinkMonitor({"up": [{"flow": "C1", "site": "ctl", "label": "COSMOS → CryptoLib"}],
                                         "down": []})
    link.observe("C1", "ctl", {"kind": "cmd", "packets": [], "frame": {}}, t=100.0)
    flow = {"id": "C1", "src": "jn-gsw", "dst": "jn-crypto", "port": 6010, "expect": "allow", "scope": "nos3"}
    assert asyncio.run(flow_app(tmp_path, (30.0, 5.0), link).run_flow(flow))["status"] == "PASS"
    link.observe("C2", "ctl", {"kind": "tlm", "packets": [], "frame": {}}, t=400.0)   # 시각만 흐른다
    assert asyncio.run(flow_app(tmp_path, (30.0, 5.0), link).run_flow(flow))["status"] == "FAIL"
    assert asyncio.run(flow_app(tmp_path, (-30.0, 5.0), link).run_flow(flow))["status"] == "SKIP"


def test_model_json_has_zone_info():
    """그래프 배치에 쓰는 구역 메타(사이트·Purdue 수준)."""
    info = server.Model(REPO / "sot/ot_target", REPO / "live_ot").as_json()["zone_info"]
    assert info["gn-dmz"] == {"site": "gn", "site_name": "경남", "level": 3.5, "transit": False}
    assert info["wan"]["site"] is None and info["wan"]["transit"] is True
