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
    assert body == {"ok": True, "output": "args: cmd CFS_RADIO TO_NOOP"}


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
