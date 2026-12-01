#!/usr/bin/env python3
"""디지털 트윈 웹 통제 콘솔.

    python3 console/server.py --live live_ot     # 실행하면 http://localhost:8080/?token=… 주소를 출력한다

실행 폴더(--live)의 console.yaml이 관측점(pcap), 원본(SoT), 방화벽 차단 로그를 정한다.

한 화면에서 하는 일
- 토폴로지(원본 SoT와 같은 배치)와 실시간 링크 활동(HTTP 파랑, PostgreSQL 초록, OT·우주 보라)
- 패킷 목록과 계층별 상세·16진수(INET 라우터·방화벽 pcap 실시간 해석, 흐름 ID 표시)
- 방화벽 차단 이벤트(DtFirewall *-drops.csv 실시간, 패킷 목록에 빨간 행으로 섞인다)
- 업무 흐름 실행(한 개, 전체, 연속), 결과. 차단 흐름(expect: deny)은 막혀야 통과
- 노드별 브라우저 셸(컨테이너 안 실제 셸, xterm.js)
- Wireshark: 실행별 pcap 내려받기, 실시간 스트림(파이프), Decode-As 설정

보안: 127.0.0.1에만 열고, 실행할 때마다 새로 만드는 토큰이 있어야 API·셸에 접근한다. 웹소켓은 Origin도 확인한다.
브라우저의 다른 웹페이지가 localhost로 셸을 여는 것을 막기 위해서다.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import fcntl
import functools
import importlib.util
import itertools
import json
import os
import pty
import re
import secrets
import shlex
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

import networkx as nx
import yaml
from aiohttp import WSMsgType, web
from aiohttp.client_exceptions import ClientConnectionResetError

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools" / "gen"))
import dissect  # noqa: E402
import nos3_link  # noqa: E402
import netcmds  # noqa: E402
import satstatus  # noqa: E402
import dbview  # noqa: E402
import sot_to_omnet  # noqa: E402  Qtenv 화면과 같은 배치(canvas_layout)를 쓴다
import space  # noqa: E402

SITES: dict[str, str] = {}       # 관측점 키 → pcap 파일 이름(console.yaml에서 채운다)
SITE_LABEL: dict[str, str] = {}  # 관측점 키 → 화면 이름
SIM_UIS = ("Cmdenv", "Qtenv")   # /api/sim/start가 받는 실행 화면
# 웹 콘솔에서 부를 수 있는 NOS3 명령(nos3.sh 인자). 요청 값을 명령에 그대로 넣지 않는다
NOS3_ACTIONS = {
    "noop": ("send", "CFS_RADIO TO_NOOP"),      # 운용자 경로(관제실 → OMNeT++ 관제망 → COSMOS 중계)로 NOOP 하나
    "enable_tm": ("send-tm-on",),               # 운용자 경로로 cFS 무선 텔레메트리 켜기
    "cosmos_status": ("status",),               # COSMOS RADIO 인터페이스 집계·패킷별 수
    "sync": ("sync",),                          # NOS3(42)와 우리 궤도의 시각 차·위치 차
}
NOS3_ACTION_TIMEOUT_S = 90
SHUTDOWN_TIMEOUT_S = 3    # 끌 때 남은 요청(실시간 pcap 스트림 등)을 기다리는 시간
SIM_IDLE_S = 10           # 시뮬레이션이 돌고 있는데 이만큼 새 pcap 기록이 없으면 멈춘 것으로 본다
NOS3_SEEN_WINDOW_S = 120  # NOS3 흐름: 이 안(시뮬레이션 초)에 관측점에서 보였으면 통과
SPACE_MARGIN_DEG = 1      # 우주 흐름: 앙각이 차폐각 + 이만큼 위일 때만 판정한다(flows.py와 같다)
NOS3_OUTPUT_MAX = 4000
MISSION_DURATION_S = 5739.0       # 550 km circular-orbit approximation used by the demonstrator
PORT_PROTOS = ("tcp", "udp", "http", "pg", "ccsds", "modbus", "acu", "nos3")   # 포트가 있는 프로토콜. 흐름 ID를 붙인다
ICMP_INFO = {8: "ping 요청", 0: "ping 응답"}
DROP_PROTO_NAME = {"6": "TCP", "17": "UDP", "1": "ICMP"}               # 차단 로그의 IP 프로토콜 번호

PCAP_HEADER_LEN = 24
PCAP_RECORD_HEADER_LEN = 16
PCAP_MAGIC_LE = (0xA1B2C3D4, 0xA1B23C4D)   # 리틀 엔디언으로 읽어 이 값이면 리틀 엔디언 파일(마이크로초·나노초)

RING_SIZE = 4000      # 기억하는 최근 패킷 수. 상세·16진수는 이 안에서만 볼 수 있다
DEDUP_MAX = 8000      # 같은 패킷 찾기용 키가 이보다 많아지면
DEDUP_TRIM = 2000     # 오래된 키부터 이만큼 버린다
CATCH_UP_YIELD = 200  # pcap 기록을 이만큼 읽을 때마다 이벤트 루프에 양보한다
BACKLOG = 400         # 새로 연결한 화면에 먼저 보내는 패킷 수
FLOW_TIMEOUT_S = 25   # 흐름 하나를 기다리는 시간. 차단 흐름은 보통 여기까지 기다린다
TIMEOUT_RC = 124      # 시간 초과를 나타내는 종료 코드(timeout 명령과 같다)


def read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_console_config(live: Path) -> dict:
    cfg = read_yaml(live / "console.yaml")
    SITES.clear()
    SITE_LABEL.clear()
    for key, pcap in cfg["pcaps"].items():
        SITES[key] = pcap["file"]
        SITE_LABEL[key] = pcap.get("label", key)
    return cfg


def sim_time_limit(ini: Path) -> float | None:
    """omnetpp.ini의 sim-time-limit(초). 없으면 None."""
    try:
        m = re.search(r"^sim-time-limit\s*=\s*([0-9.]+)\s*s\b", ini.read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return float(m.group(1)) if m else None


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def endpoint_node(ref: str) -> str:
    """'노드.인터페이스' → 노드."""
    return ref.split(".")[0]


def display_path(path: Path) -> str:
    """저장소 안이면 저장소 기준 상대 경로로 보인다."""
    # Path.is_relative_to() was added in Python 3.9; NOS3's host image uses
    # Python 3.8, so use relative_to() as the membership test as well.
    try:
        return str(path.relative_to(REPO))
    except ValueError:
        return str(path)


async def to_thread(func, /, *args, **kwargs):
    """Python 3.8-compatible equivalent of asyncio.to_thread()."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, functools.partial(func, *args, **kwargs))


class Model:
    """원본(SoT)·생성물에서 읽는 정적 정보."""

    def __init__(self, sot: Path, live: Path, title: str = ""):
        self.sot, self.live, self.title = sot, live, title
        self.topo = read_yaml(sot / "topology.yaml")
        self.ipam = read_yaml(sot / "ipam.yaml")
        self.policy = read_yaml(sot / "policy.yaml")
        explain = sot / "explain.yaml"   # 쉬운 설명(Qtenv 툴팁과 같은 원천). 없으면 빈 것
        self.explain = read_yaml(explain) if explain.exists() else {}
        bindings = json.loads((live / "simulations/generated/bindings.json").read_text())
        self.bindings = {e["node"]: e for e in bindings["endpoints"]}
        self.ip_node = {i["addr"].split("/")[0]: endpoint_node(i["if"]) for i in self.ipam["interfaces"]}
        self.graph = nx.Graph()
        for link in self.topo["links"]:
            self.graph.add_edge(endpoint_node(link["a"]), endpoint_node(link["b"]), id=link["id"])
        self.flow_by_key = {(f["src"], f["dst"], f["port"]): f["id"] for f in self.policy["flows"]}
        self.node_by_id = {n["id"]: n for n in self.topo["nodes"]}
        self._paths: dict[tuple[str, str], list[str]] = {}
        self.layout = sot_to_omnet.canvas_layout(sot)

    def label(self, node: str | None) -> str:
        n = self.node_by_id.get(node or "")
        return n.get("label", node) if n else (node or "?")

    def node_of(self, ip: str | None) -> str | None:
        return self.ip_node.get(ip, ip) if ip else None

    def path_links(self, a: str, b: str) -> list[str]:
        """두 노드 사이 최단 경로의 링크 ID들(화면에서 링크를 강조할 때 쓴다)."""
        key = (a, b)
        if key not in self._paths:
            try:
                p = nx.shortest_path(self.graph, a, b)
                self._paths[key] = [self.graph[u][v]["id"] for u, v in zip(p, p[1:])]
            except (nx.NetworkXException, KeyError):
                self._paths[key] = []
        return self._paths[key]

    def flow(self, src: str, dst: str, sport: int | None, dport: int | None) -> str | None:
        """정책 흐름 ID. 응답 방향이면 ID 뒤에 ↩를 붙인다."""
        f = self.flow_by_key.get((src, dst, dport))
        if f:
            return f
        r = self.flow_by_key.get((dst, src, sport))
        return f"{r}↩" if r else None

    @functools.cached_property
    def zone_names(self) -> dict[str, str]:
        """구역 ID → 화면 이름(예: gn-ctl → 경남 · L1 기본 제어). Qtenv 바닥판 이름과 같다.
        바닥판이 없는 구역은 '사이트 · L수준'으로 부른다."""
        names = {pl["zone"]: pl["label"] for pl in self.layout["plates"]}
        site_name = {s["id"]: s["name"] for s in self.topo["sites"]}
        for z in self.topo["zones"]:
            names.setdefault(z["id"], f"{site_name.get(z.get('site'), 'WAN')} · L{float(z['level']):g}")
        return names

    def zone_label(self, zone: str) -> str:
        return self.zone_names.get(zone, zone)

    def as_json(self) -> dict:
        zone_site = {z["id"]: z.get("site") for z in self.topo["zones"]}
        site_name = {st["id"]: st["name"] for st in self.topo["sites"]}

        def cross_site(f: dict) -> bool:
            return zone_site.get(self._zone(f["src"])) != zone_site.get(self._zone(f["dst"]))

        links = [{"id": link["id"], "a": endpoint_node(link["a"]), "b": endpoint_node(link["b"]),
                  "channel": link["channel"], "length_m": link["length_m"]} for link in self.topo["links"]]
        return {
            "title": self.title or self.layout["view"].get("title", ""),
            "nodes": [self._node_json(n) for n in self.topo["nodes"]],
            "links": links,
            "flows": [dict(f, cross_site=cross_site(f)) for f in self.policy["flows"]],
            "plates": self.layout["plates"], "sites": self.layout["sites"], "size": self.layout["size"],
            "zones": self.zone_names,
            "zone_info": {z["id"]: {"site": z.get("site"), "site_name": site_name.get(z.get("site")),
                                    "level": float(z["level"]), "transit": bool(z.get("transit"))}
                          for z in self.topo["zones"]},
            "sot": display_path(self.sot),
            "pcaps": {k: SITE_LABEL[k] for k in SITES},
            "explain": self.explain,
        }

    def _node_json(self, n: dict) -> dict:
        b = self.bindings.get(n["id"], {})
        return {"id": n["id"], "label": n.get("label", n["id"]), "role": n["role"], "zone": n.get("zone"),
                "realization": n.get("realization"), "function": n.get("function"),
                "ip": b.get("ip") or self._first_ip(n["id"]),
                "mac": b.get("mac"), "gateway": b.get("gateway"), "tap": b.get("tap"),
                "pos": self.layout["pos"].get(n["id"])}

    def _first_ip(self, node: str) -> str | None:
        return next((ip for ip, owner in self.ip_node.items() if owner == node), None)

    def _zone(self, node: str) -> str | None:
        return self.node_by_id.get(node, {}).get("zone")


def pcap_endian(header: bytes) -> str:
    """pcap 파일 머리의 매직 번호로 바이트 순서를 정한다(struct 형식 문자)."""
    return "<" if struct.unpack("<I", header[:4])[0] in PCAP_MAGIC_LE else ">"


def read_pcap_record(fh, endian: str) -> tuple[float, bytes] | None:
    """지금 위치에서 레코드 하나를 읽는다(시각 s, 프레임). 아직 다 쓰이지 않았으면 None."""
    rec = fh.read(PCAP_RECORD_HEADER_LEN)
    if len(rec) < PCAP_RECORD_HEADER_LEN:
        return None
    ts_s, ts_us, incl, _ = struct.unpack(endian + "IIII", rec)
    data = fh.read(incl)
    if len(data) < incl:
        return None
    return ts_s + ts_us / 1e6, data


def complete_records_len(chunk: bytes) -> int:
    """chunk 앞부분에서 끝까지 다 들어온 레코드들의 바이트 수(리틀 엔디언 pcap)."""
    pos = 0
    while pos + PCAP_RECORD_HEADER_LEN <= len(chunk):
        (incl,) = struct.unpack("<I", chunk[pos + 8:pos + 12])
        end = pos + PCAP_RECORD_HEADER_LEN + incl
        if end > len(chunk):
            break
        pos = end
    return pos


def merge_pcaps(paths: list[Path]) -> bytes:
    """여러 pcap을 시각 순서로 합친다(Wireshark에서 한 번에 열기용). 같은 패킷이 여러 관측점에 있으면 그대로 둔다."""
    header, records = None, []
    for p in paths:
        if not p.exists() or p.stat().st_size < PCAP_HEADER_LEN:
            continue
        data = p.read_bytes()
        header = header or data[:PCAP_HEADER_LEN]
        off = PCAP_HEADER_LEN
        while off + PCAP_RECORD_HEADER_LEN <= len(data):
            ts_s, ts_us, incl, _ = struct.unpack("<IIII", data[off:off + PCAP_RECORD_HEADER_LEN])
            end = off + PCAP_RECORD_HEADER_LEN + incl
            records.append((ts_s, ts_us, data[off:end]))
            off = end
    records.sort(key=lambda r: (r[0], r[1]))
    return (header or b"") + b"".join(r[2] for r in records)


def read_new_lines(path: Path, offsets: dict[Path, int]) -> list[str]:
    """지난번에 읽은 곳부터 끝난 줄만 읽는다. 아직 줄바꿈이 오지 않은 마지막 조각은 다음에 읽는다."""
    off = offsets.get(path, 0)
    try:
        with path.open(encoding="utf-8") as fh:
            fh.seek(off)
            chunk = fh.read()
    except OSError:
        return []
    lines = chunk.split("\n")
    rest = lines.pop()
    offsets[path] = off + len(chunk.encode()) - len(rest.encode())
    return lines


def dedup_key(d: dict, t: float) -> tuple:
    """같은 IP 패킷을 알아보는 키(출발, 도착, IP ID, 프로토콜). ARP에는 IP ID가 없어 동작과 시각(ms)을 쓴다."""
    arp_time = round(t, 3) if d["proto"] == "arp" else None
    return (d.get("src"), d.get("dst"), d.get("ipid"), d.get("ipproto"), d.get("op"), arp_time)


def packet_info(d: dict, src: str | None, dst: str | None) -> str:
    """패킷 목록의 '내용' 칸."""
    proto = d["proto"]
    if proto == "arp":
        if d.get("op") == 1:
            return f"{src} 이(가) 묻는다: {dst}의 MAC?"
        return f"{src} 응답(MAC 알려 줌)"
    if proto == "icmp":
        return ICMP_INFO.get(d.get("icmp_type"), f"ICMP {d.get('icmp_type')}")
    if d.get("frag_offset"):
        return f"IP 조각 · {d['frag_offset']} B부터"
    if proto not in PORT_PROTOS:
        return f"IP proto {d.get('ipproto')}"
    if not d.get("flags") and d.get("ipproto") == dissect.IP_UDP:
        info = f"UDP {d['sport']}→{d['dport']} len={d['payload_len']}"
    else:
        info = f"{d['sport']}→{d['dport']} [{' '.join(d['flags'])}] len={d['payload_len']}"
    if d.get("app"):
        info += f" · {d['app']}"
    return info


class NodeTraffic:
    """노드(컨테이너)별로 콘솔이 본 패킷을 센다: 프로토콜별 보낸·받은 수와 바이트, 상대 노드별 수."""

    def __init__(self):
        self.nodes: dict[str, dict] = {}

    def _node(self, node: str) -> dict:
        return self.nodes.setdefault(node, {"sent": {}, "recv": {}, "peers": {}, "first_t": None, "last_t": None})

    def add(self, src: str | None, dst: str | None, proto: str, length: int, t: float) -> None:
        for node, way, peer in ((src, "sent", dst), (dst, "recv", src)):
            if not node:
                continue
            n = self._node(node)
            counts = n[way].setdefault(proto, [0, 0])
            counts[0] += 1
            counts[1] += length
            if peer:
                pair = n["peers"].setdefault(peer, [0, 0])   # [보낸 수, 받은 수]
                pair[0 if way == "sent" else 1] += 1
            n["first_t"] = t if n["first_t"] is None else n["first_t"]
            n["last_t"] = t

    def snapshot(self, node: str, peers: int = 8) -> dict:
        n = self.nodes.get(node)
        if not n:
            return {"node": node, "sent": {}, "recv": {}, "peers": [], "first_t": None, "last_t": None}
        top = sorted(n["peers"].items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:peers]
        return {"node": node, "sent": n["sent"], "recv": n["recv"], "first_t": n["first_t"], "last_t": n["last_t"],
                "peers": [{"node": p, "sent": c[0], "recv": c[1]} for p, c in top]}


class PacketHub:
    """관측점 pcap들을 따라가며 패킷을 해석하고, 같은 IP 패킷은 한 번만 목록에 올린다.
    방화벽 차단 로그(*-drops.csv)도 따라가며 차단 이벤트를 같은 목록에 올린다."""

    def __init__(self, model: Model, results: Path, drops_glob: str | None = None,
                 link: nos3_link.LinkMonitor | None = None):
        self.model, self.results, self.drops_glob = model, results, drops_glob
        self.link = link                  # NOS3 연계 구간 집계(console.yaml에 nos3:가 있을 때)
        self.traffic = NodeTraffic()
        self.site_t: dict[str, float] = {}   # 관측점마다 지금 실행 pcap에서 읽은 마지막 시각
        self.last_record_wall = 0.0       # 마지막으로 pcap 기록을 읽은 벽시계
        self.ring: collections.deque = collections.deque(maxlen=RING_SIZE)
        self.raw: dict[int, bytes] = {}
        self.drop_layers: dict[int, list] = {}
        self.drop_counts: dict[str, int] = {}
        self.by_key: dict[tuple, dict] = {}
        self.next_id = 1
        self.clients: set = set()
        self.run_dir: Path | None = None

    @property
    def latest_t(self) -> float:
        """지금 실행에서 본 가장 늦은 pcap 시각(= 시뮬레이션 시각)."""
        return max(self.site_t.values(), default=0.0)

    def new_run(self) -> None:
        """새 실행이 시작되면 실행별 집계(NOS3 구간, 노드 트래픽)를 비운다."""
        self.traffic = NodeTraffic()
        if self.link:
            self.link = nos3_link.LinkMonitor(self.link.spec)

    def latest(self) -> Path | None:
        f = self.results / "LATEST"
        return Path(f.read_text().strip()) if f.exists() else None

    async def tail(self, site: str) -> None:
        """관측점 pcap 하나를 계속 따라 읽는다. 새 실행이 시작되면(LATEST가 바뀌면) 그 실행의 파일로 옮긴다."""
        current, fh, off, endian = None, None, 0, "<"
        caught_up = 0
        while True:
            run = self.latest()
            path = run / SITES[site] if run else None
            if path != current:
                if fh:
                    fh.close()
                fh, current = None, path
                self.site_t[site] = 0.0
                if run != self.run_dir:
                    first_run = self.run_dir is None
                    self.run_dir = run
                    if not first_run:
                        self.new_run()
                    await self.broadcast({"type": "run", "run": run.name if run else None})
            if fh is None and current and current.exists() and current.stat().st_size >= PCAP_HEADER_LEN:
                fh = current.open("rb")
                endian = pcap_endian(fh.read(PCAP_HEADER_LEN))
                off = PCAP_HEADER_LEN
            if fh is None:
                await asyncio.sleep(0.5)
                continue
            fh.seek(off)
            record = read_pcap_record(fh, endian)
            if record is None:
                await asyncio.sleep(0.15)
                continue
            t, data = record
            off += PCAP_RECORD_HEADER_LEN + len(data)
            self.site_t[site] = max(self.site_t.get(site, 0.0), t)
            await self.add(site, t, data)
            caught_up += 1
            if caught_up % CATCH_UP_YIELD == 0:   # 큰 pcap을 따라잡는 동안에도 웹 요청에 답한다
                await asyncio.sleep(0)

    def _new_packet(self, *, t: float, site: str, src: str | None, dst: str | None, proto: str,
                    flow: str | None, info: str, length: int, path: list[str]) -> dict:
        pkt = {"id": self.next_id, "t": round(t, 6), "wall": time.time(), "sites": [site], "src": src, "dst": dst,
               "proto": proto, "flow": flow, "info": info, "len": length, "path": path}
        self.next_id += 1
        return pkt

    def _observe_link(self, flow: str | None, site: str, d: dict, t: float) -> None:
        if self.link and "nos3" in d:
            self.link.observe((flow or "").rstrip("↩"), site, d["nos3"], t)

    async def add(self, site: str, t: float, data: bytes) -> None:
        self.last_record_wall = time.time()
        d = dissect.dissect(data, detail=False)   # 목록용: 텔레메트리 필드는 상세를 열 때 푼다
        if d["proto"] == "other" and "src" not in d:
            return
        key = dedup_key(d, t)
        if key in self.by_key:  # 라우터가 받을 때와 보낼 때, 또는 다른 관측점에서 다시 본 같은 패킷
            pkt = self.by_key[key]
            if site not in pkt["sites"]:
                pkt["sites"].append(site)
                self._observe_link(pkt["flow"], site, d, t)   # 같은 패킷이 다음 관측점을 지났다
                await self.broadcast({"type": "seen", "id": pkt["id"], "site": site})
            return
        src, dst = self.model.node_of(d.get("src")), self.model.node_of(d.get("dst"))
        flow = self.model.flow(src, dst, d.get("sport"), d.get("dport")) if d["proto"] in PORT_PROTOS else None
        path = self.model.path_links(src, dst) if d["proto"] != "arp" and src and dst else []
        pkt = self._new_packet(t=t, site=site, src=src, dst=dst, proto=d["proto"], flow=flow,
                               info=packet_info(d, src, dst), length=d["len"], path=path)
        self.by_key[key] = pkt
        if len(self.by_key) > DEDUP_MAX:
            for k in list(self.by_key)[:DEDUP_TRIM]:
                del self.by_key[k]
        self._remember(pkt)
        self.raw[pkt["id"]] = data
        self._observe_link(flow, site, d, t)
        self.traffic.add(src, dst, d["proto"], d["len"], t)
        await self.broadcast({"type": "pkt", "pkt": pkt})

    async def tail_drops(self) -> None:
        """DtFirewall 차단 로그(CSV)를 따라간다. 방화벽마다 파일 하나, 첫 줄은 머리글."""
        offsets: dict[Path, int] = {}
        run_seen = None
        while True:
            run = self.latest()
            if run != run_seen:
                offsets, run_seen = {}, run
                self.drop_counts = {}
            if run and self.drops_glob:
                for f in sorted(run.glob(self.drops_glob)):
                    for line in read_new_lines(f, offsets):
                        if line and not line.startswith("simtime,"):
                            await self.add_drop(line)
            await asyncio.sleep(0.3)

    async def add_drop(self, line: str) -> None:
        cols = line.split(",")
        if len(cols) < 10:
            return
        t, fw, zin, zout, sip, dip, proto, sport, dport, reason = cols[:10]
        fw = fw.replace("_", "-")                    # CSV에는 NED 이름(gn_fw_ctl)이 남는다
        m = self.model
        src, dst = m.node_of(sip), m.node_of(dip)
        pname = DROP_PROTO_NAME.get(proto, proto)
        flow = m.flow(src, dst, int(sport or 0), int(dport or 0)) if proto in ("6", "17") else None
        self.drop_counts[fw] = self.drop_counts.get(fw, 0) + 1
        info = f"{m.label(fw)} 차단 · {pname} {dport} · {m.zone_label(zin)} → {m.zone_label(zout)} · {reason}"
        pkt = self._new_packet(t=float(t), site=fw, src=src, dst=dst, proto="drop", flow=flow,
                               info=info, length=0, path=[])
        self.drop_layers[pkt["id"]] = [{"name": "방화벽 차단(DtFirewall)", "fields": [
            ("방화벽", f"{m.label(fw)} ({fw})"),
            ("들어온 구역", f"{m.zone_label(zin)} ({zin})"),
            ("나갈 구역", f"{m.zone_label(zout)} ({zout})"),
            ("출발", f"{sip} {m.label(src)}"),
            ("도착", f"{dip} {m.label(dst)}"),
            ("프로토콜", pname),
            ("포트", f"{sport} → {dport}"),
            ("사유", reason),
            ("시뮬레이션 시각", t),
        ]}]
        self._remember(pkt)
        await self.broadcast({"type": "pkt", "pkt": pkt})

    def _remember(self, pkt: dict) -> None:
        if len(self.ring) == self.ring.maxlen:   # 밀려날 패킷의 원본·차단 상세도 함께 버린다
            old = self.ring[0]["id"]
            self.raw.pop(old, None)
            self.drop_layers.pop(old, None)
        self.ring.append(pkt)

    async def broadcast(self, msg: dict) -> None:
        dead = []
        text = json.dumps(msg, ensure_ascii=False)
        for ws in self.clients:
            try:
                await ws.send_str(text)
            except (ConnectionResetError, ClientConnectionResetError, RuntimeError):
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


def run_cmd(cmd: list[str], timeout: float = 10) -> tuple[int, str]:
    """명령을 실행해 (종료 코드, 표준 출력+오류)를 돌려준다. 없는 명령이나 시간 초과는 TIMEOUT_RC."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return TIMEOUT_RC, str(e)


def docker_states() -> dict[str, str]:
    """컨테이너 이름 → docker ps 상태(예: Up 3 minutes). docker를 쓸 수 없으면 빈 dict."""
    rc, out = run_cmd(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}"])
    if rc != 0:
        return {}
    return dict(line.split("\t", 1) for line in out.splitlines() if "\t" in line)


def tc_wired(binding: dict) -> bool:
    """TAP 입구에서 컨테이너 veth로 넘기는 tc 필터가 있으면 INET 망과 이어진 것이다."""
    _, out = run_cmd(["tc", "filter", "show", "dev", binding["tap"], "ingress"])
    return f"redirect to device {binding['veth_host']}" in out.lower()


def pcap_sizes(run_dir: Path | None) -> dict[str, int]:
    sizes = {}
    for key, name in SITES.items():
        path = run_dir / name if run_dir else None
        sizes[key] = path.stat().st_size if path and path.exists() else 0
    return sizes


def handle_shell_message(master: int, m: dict) -> None:
    """브라우저 셸에서 온 메시지: 키 입력이거나 터미널 크기 바꾸기."""
    if m.get("type") == "input":
        os.write(master, m["data"].encode())
    elif m.get("type") == "resize":
        size = struct.pack("HHHH", int(m["rows"]), int(m["cols"]), 0, 0)
        fcntl.ioctl(master, termios.TIOCSWINSZ, size)


class App:
    def __init__(self, args):
        self.args = args
        self.live = REPO / args.live
        self.cfg = load_console_config(self.live)
        sot = REPO / (args.sot or self.cfg.get("sot") or "sot/current_02")
        self.model = Model(sot, self.live, self.cfg.get("title", ""))
        nos3_spec = self.cfg.get("nos3")
        self.nos3_script = self.live / nos3_spec["script"] if nos3_spec and nos3_spec.get("script") else None
        link = nos3_link.LinkMonitor(nos3_spec) if nos3_spec else None
        self.hub = PacketHub(self.model, self.live / "results", self.cfg.get("drops"), link)
        self.flows = load_module(self.live / "tools" / "flows.py", "flows_mod")
        # 우주 구간(있는 실행 폴더만): 컨테이너 FDS와 같은 궤도 식(services/ot_sim.py)으로 패스를 계산한다
        self.runtime = Path(os.environ.get("LIVE_RUNTIME") or self.live / "runtime")
        orbit_src = self.live / "services" / "ot_sim.py"
        self.ot_sim = load_module(orbit_src, "ot_sim_mod") if orbit_src.exists() else None
        banner_src = self.live / "tools" / "node_banner.py"
        self.banner = load_module(banner_src, "node_banner_mod") if banner_src.exists() else None
        self.sim_limit = sim_time_limit(self.live / "simulations" / "omnetpp.ini")
        self.token = args.token or secrets.token_urlsafe(18)
        self.allowed_origins = {f"http://localhost:{args.port}", f"http://127.0.0.1:{args.port}"}
        self.loop_task: asyncio.Task | None = None
        self.loop_state = {"running": False, "sent": 0, "ok": 0, "fail": 0}
        self.flow_results: dict[str, dict] = {}
        self.mission_script = self.live / "scripts" / "run_adcs_mission_demo.py"
        self.mission_state_file = self.runtime / "adcs-mission" / "state.json"
        self.mission_config_file = self.live / "scenarios" / "adcs_mission.yaml"

    # -------------------------------------------------------------- 보안

    @web.middleware
    async def auth(self, request: web.Request, handler):
        if request.path.startswith("/static/") or request.path == "/favicon.ico":
            return await handler(request)
        tok = request.query.get("token") or request.cookies.get("dt_token") or request.headers.get("X-DT-Token")
        if not secrets.compare_digest(tok or "", self.token):
            return web.Response(status=401, text="토큰이 필요하다. 서버를 실행한 터미널에 출력된 주소로 연다.")
        if request.path.startswith("/ws/"):
            origin = request.headers.get("Origin", "")
            if origin not in self.allowed_origins:
                return web.Response(status=403, text=f"허용되지 않은 Origin: {origin}")
        resp = await handler(request)
        if request.path == "/" and isinstance(resp, web.StreamResponse):
            resp.set_cookie("dt_token", self.token, httponly=True, samesite="Strict")
        return resp

    # -------------------------------------------------------------- 페이지·모델·상태

    async def index(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(HERE / "static" / "index.html")

    async def model_json(self, request: web.Request) -> web.StreamResponse:
        return web.json_response(self.model.as_json())

    def sim_ui(self) -> str | None:
        """이 실행 폴더의 시뮬레이션이 도는 화면(Qtenv·Cmdenv). 돌지 않으면 None."""
        _, out = run_cmd(["pgrep", "-af", f"opp_run.*{self.args.live}"])
        procs = [line for line in out.splitlines() if "opp_run" in line and "pgrep" not in line]
        if any("-u Qtenv" in line for line in procs):
            return "Qtenv"
        if procs:
            return "Cmdenv"
        return None

    async def status(self, request: web.Request) -> web.StreamResponse:
        states = docker_states()
        containers = {n: states.get(n, "없음") for n in self.model.bindings}
        wired = {n: tc_wired(e) for n, e in self.model.bindings.items()}
        sim = self.sim_ui()
        run_dir = self.hub.latest()
        hub = self.hub
        idle = round(time.time() - hub.last_record_wall, 1) if hub.last_record_wall else None
        traffic = {n: [sum(c[0] for c in v["sent"].values()), sum(c[0] for c in v["recv"].values())]
                   for n, v in hub.traffic.nodes.items() if n in self.model.bindings}
        return web.json_response({
            "containers": containers, "wired": wired, "sim": sim, "run": run_dir.name if run_dir else None,
            "pcaps": pcap_sizes(run_dir), "loop": self.loop_state, "packets": hub.next_id - 1,
            "drops": hub.drop_counts, "flow_results": self.flow_results, "traffic": traffic,
            "sim_clock": {"t": round(hub.latest_t, 1), "limit": self.sim_limit, "idle_s": idle,
                          "idle_limit_s": SIM_IDLE_S},
        })

    async def space_state(self, request: web.Request) -> web.StreamResponse:
        sc = space.load_json(self.runtime / "scenario.json") if self.ot_sim else None
        if not sc:
            return web.json_response({"available": False})
        nos3 = self.runtime / "nos3"
        st = space.state(self.ot_sim.orbit_azel, sc, time.time(), space.load_json(nos3 / "time.json"),
                         space.follow_running(nos3 / "follow.pid"), subpoint=getattr(self.ot_sim, "subpoint", None))
        return web.json_response(dict(st, available=True))

    async def nos3_state(self, request: web.Request) -> web.StreamResponse:
        """NOS3 연계 구간: 관측점별 수·속도, 명령 기록과 위성 도달, 텔레메트리 MID별 수·끊김, 시각 맞춤 상태."""
        if not self.hub.link:
            return web.json_response({"available": False})
        nos3_dir = self.runtime / "nos3"
        timing = space.load_json(nos3_dir / "time.json") or {}
        names = nos3_link.dictionary()

        def decode(mid: int, data: bytes) -> dict:
            defn = names.tlm.get(mid)
            return dict(names.decode(defn, data)) if defn else {}

        return web.json_response(dict(
            self.hub.link.snapshot(), available=True,
            status=satstatus.build(self.hub.link.latest(), decode),
            sync={"offset": timing.get("offset"), "delta": timing.get("delta"),
                  "follow": space.follow_running(nos3_dir / "follow.pid")},
            dictionary={"tlm": len(names.tlm), "cmd": len(names.cmd)},
            actions=list(NOS3_ACTIONS) if self.nos3_script and self.nos3_script.exists() else []))

    async def nos3_action(self, request: web.Request) -> web.StreamResponse:
        body = await request.json() if request.can_read_body else {}
        action = body.get("action") if isinstance(body, dict) else None
        if not isinstance(action, str) or action not in NOS3_ACTIONS:
            return web.json_response({"error": f"action은 {'|'.join(NOS3_ACTIONS)} 중 하나"}, status=400)
        if not (self.nos3_script and self.nos3_script.exists()):
            return web.json_response({"error": "이 실행 폴더에는 NOS3 연계가 없다"}, status=404)
        proc = await asyncio.create_subprocess_exec(str(self.nos3_script), *NOS3_ACTIONS[action],
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), NOS3_ACTION_TIMEOUT_S)
        except asyncio.TimeoutError:
            proc.kill()
            return web.json_response({"ok": False, "output": f"{NOS3_ACTION_TIMEOUT_S} s 안에 끝나지 않았다"})
        lines = [line for line in out.decode(errors="replace").splitlines()
                 if not line.startswith("Warning: overwriting previous environment")]   # env.sh의 setenv 경고
        return web.json_response({"ok": proc.returncode == 0, "output": "\n".join(lines)[-NOS3_OUTPUT_MAX:]})

    async def mission_state(self, request: web.Request) -> web.StreamResponse:
        """Evidence state written atomically by the AOS/update/FAST orchestrator."""
        state = space.load_json(self.mission_state_file) or {"status": "IDLE", "stage": None,
                                                               "message": "실행 전"}
        pid = state.get("pid")
        running = isinstance(pid, int) and Path(f"/proc/{pid}").exists() and state.get("status") == "RUNNING"
        settings = read_yaml(self.mission_config_file) if self.mission_config_file.exists() else {}
        mode = settings.get("next_contact_mode", "phase-jump")
        duration = float(settings.get("duration_s", MISSION_DURATION_S))
        return web.json_response(dict(state, available=self.mission_script.exists(), running=running,
                                      fixed_duration_s=duration, default_next_contact_mode=mode,
                                      config_file=display_path(self.mission_config_file)))

    async def mission_start(self, request: web.Request) -> web.StreamResponse:
        if not self.mission_script.exists():
            return web.json_response({"error": "ADCS 임무 시나리오 실행기가 없다"}, status=404)
        old = space.load_json(self.mission_state_file) or {}
        pid = old.get("pid")
        if isinstance(pid, int) and Path(f"/proc/{pid}").exists() and old.get("status") == "RUNNING":
            return web.json_response({"error": "이미 ADCS 임무 시나리오가 실행 중이다"}, status=409)
        body = await request.json() if request.can_read_body else {}
        requested_mode = body.get("next_contact", "phase-jump") if isinstance(body, dict) else "phase-jump"
        if requested_mode not in ("phase-jump", "off"):
            return web.json_response({"error": "next_contact는 phase-jump|off 중 하나"}, status=400)
        settings = read_yaml(self.mission_config_file) if self.mission_config_file.exists() else {}
        duration = float(settings.get("duration_s", MISSION_DURATION_S))
        # Only the allowlisted mode reaches argv. Browser input can never supply a command or path.
        log = self.live / "logs/adcs-mission-web.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("w") as stream:
            proc = subprocess.Popen([sys.executable, str(self.mission_script),
                                     "--duration", str(duration), "--next-contact", requested_mode],
                                    stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        return web.json_response({"started": True, "pid": proc.pid, "duration_s": duration,
                                  "next_contact": requested_mode})

    # -------------------------------------------------------------- 데이터(DB)

    def db_nodes(self) -> list[str]:
        """DB 컨테이너: 실제 컨테이너 가운데 ID가 -db로 끝나는 것(dev-db·test-db·ops-db)."""
        return [n for n in self.model.bindings if n.endswith("-db")]

    def db_seed_file(self, node: str) -> Path:
        return self.live / "services" / "db" / f"{node}.sql"

    def _db_card(self, node: str) -> dict:
        n = self.model.node_by_id.get(node, {})
        card = {"node": node, "label": self.model.label(node), "zone": self.model.zone_label(n.get("zone", "")),
                "ip": self.model.bindings[node]["ip"], "seed": self.db_seed_file(node).exists()}
        try:
            card.update(ok=True, tables=dbview.tables(node))
        except dbview.DbError as e:
            card.update(ok=False, error=str(e), tables=[])
        return card

    async def db_list(self, request: web.Request) -> web.StreamResponse:
        cards = await asyncio.gather(*(to_thread(self._db_card, n) for n in self.db_nodes()))
        return web.json_response({"dbs": list(cards)})

    async def db_rows(self, request: web.Request) -> web.StreamResponse:
        node, table = request.match_info["node"], request.match_info["table"]
        if node not in self.db_nodes():
            return web.json_response({"error": "없는 DB"}, status=404)
        try:
            return web.json_response(await to_thread(dbview.rows, node, table))
        except KeyError:
            return web.json_response({"error": "그 DB에 없는 테이블"}, status=400)
        except dbview.DbError as e:
            return web.json_response({"error": str(e)}, status=502)

    async def db_erd(self, request: web.Request) -> web.StreamResponse:
        """세 DB의 ERD(테이블·열·외래키)와 DB 사이 참조(explain.yaml db_links: 번호·지문으로 잇는 것)."""
        def one(node: str) -> dict:
            try:
                return dict(dbview.erd(node), node=node, label=self.model.label(node), ok=True)
            except dbview.DbError as e:
                return {"node": node, "label": self.model.label(node), "ok": False, "error": str(e), "tables": [], "fks": []}
        dbs = await asyncio.gather(*(to_thread(one, n) for n in self.db_nodes()))
        return web.json_response({"dbs": list(dbs), "links": self.model.explain.get("db_links", [])})

    async def db_trace(self, request: web.Request) -> web.StreamResponse:
        def one(node: str) -> list[dict]:
            try:
                return dbview.events(node)
            except dbview.DbError:
                return []
        nodes = self.db_nodes()
        per_db = dict(zip(nodes, await asyncio.gather(*(to_thread(one, n) for n in nodes))))
        return web.json_response({"workflows": dbview.trace(per_db),
                                  "labels": {n: self.model.label(n) for n in nodes}})

    async def db_seed(self, request: web.Request) -> web.StreamResponse:
        """예시 업무 데이터를 넣는다(관리 경로, 다시 눌러도 같은 결과). 시뮬레이션 망이 멈춰 있어도 된다."""
        def one(node: str) -> dict:
            f = self.db_seed_file(node)
            if not f.exists():
                return {"node": node, "ok": False, "message": "예시 데이터 파일이 없다"}
            ok, msg = dbview.seed(node, f.read_text(encoding="utf-8"))
            return {"node": node, "ok": ok, "message": msg}
        results = await asyncio.gather(*(to_thread(one, n) for n in self.db_nodes()))
        return web.json_response({"results": list(results)})

    async def node_commands(self, request: web.Request) -> web.StreamResponse:
        """셸 빠른 명령: 이 노드가 시작하는 흐름과 장비 손 명령(live_ot/tools/node_banner.py)."""
        node = request.match_info["node"]
        if node not in self.model.bindings:
            return web.json_response({"error": "없는 컨테이너"}, status=404)
        cmds = list(self.banner.commands(node)) if self.banner else []
        cmds += self.net_commands(node)
        return web.json_response({"node": node, "commands": cmds})

    _tools_cache: dict[str, set] = {}

    def container_tools(self, node: str) -> set:
        """컨테이너 안에 있는 네트워크 도구. 한 번 물어 기억한다(이미지는 바뀌지 않는다)."""
        if node not in self._tools_cache:
            rc, out = run_cmd(["docker", "exec", node, "sh", "-c", netcmds.PROBE])
            self._tools_cache[node] = netcmds.tools_from(out) if rc == 0 else set()
        return self._tools_cache[node]

    def net_commands(self, node: str) -> list[dict]:
        """주소·경로·이웃·게이트웨이·TTL·홉·포트 점검 명령. 컨테이너에 있는 도구만, 실제 주소로."""
        b = self.model.bindings.get(node, {})
        me = {"ip": b.get("ip"), "gateway": b.get("gateway"), "ifname": b.get("ifname")}
        flows = [f for f in self.model.policy["flows"] if f.get("scope") != "nos3" and node in (f["src"], f["dst"])]
        peers = []
        for p in netcmds.pick_peers(node, flows):
            peers.append({"label": self.model.label(p["node"]), "ip": self.model.bindings.get(p["node"], {}).get("ip"),
                          "port": p["port"], "expect": p["expect"]})
        peers = [p for p in peers if p["ip"]]
        if not peers:
            peers = self.sample_peers(node)   # 정책 흐름이 없는 노드(예: 공격자 호스트)도 실제 주소로 보이게
        return netcmds.net_commands(me, peers, self.container_tools(node))

    def sample_peers(self, node: str) -> list[dict]:
        """정책 흐름이 없는 노드에 넣을 보기용 상대: 같은 구역의 실제 컨테이너 하나와 다른 사이트 하나.
        포트는 그 상대가 받는 허용 흐름의 포트(없으면 443)를 쓴다. 붙여 넣어 바로 돌릴 수 있게 한다."""
        me = self.model.node_by_id.get(node, {})
        my_zone = me.get("zone")
        my_site = self._site_of(node)
        port_for = {}
        for f in self.model.policy["flows"]:
            if f["expect"] == "allow" and f.get("scope") != "nos3":
                port_for.setdefault(f["dst"], f["port"])

        def host(pred) -> dict | None:
            for n in self.model.topo["nodes"]:
                nid = n["id"]
                if nid == node or nid not in self.model.bindings or n.get("role") not in ("host", "server"):
                    continue
                if pred(n):
                    return {"label": self.model.label(nid), "ip": self.model.bindings[nid]["ip"],
                            "port": port_for.get(nid, 443), "expect": "allow"}
            return None

        peers = []
        same = host(lambda n: n.get("zone") == my_zone)        # 같은 망: 방화벽 없이 닿는다
        other = host(lambda n: self._site_of(n["id"]) not in (my_site, None) and n.get("zone") != my_zone)
        if same:
            peers.append(same)
        if other:
            peers.append(dict(other, expect="deny"))           # 다른 사이트: 방화벽에서 끊기는 모습을 본다
        return peers

    def _site_of(self, node: str) -> str | None:
        zone = self.model.node_by_id.get(node, {}).get("zone")
        return next((z.get("site") for z in self.model.topo["zones"] if z["id"] == zone), None)

    async def node_state(self, request: web.Request) -> web.StreamResponse:
        node = request.match_info["node"]
        if node not in self.model.node_by_id:
            return web.json_response({"error": "없는 노드"}, status=404)
        snap = self.hub.traffic.snapshot(node)
        snap["flows"] = [dict(f, result=self.flow_results.get(f["id"])) for f in self.model.policy["flows"]
                         if node in (f["src"], f["dst"])]
        return web.json_response(snap)

    async def packet_detail(self, request: web.Request) -> web.StreamResponse:
        pid = int(request.match_info["pid"])
        if pid in self.hub.drop_layers:
            return web.json_response({"id": pid, "layers": self.hub.drop_layers[pid],
                                      "hex": ["(방화벽 차단 기록이다. 버려진 프레임 자체는 pcap의 같은 시각에서 볼 수 있다)"]})
        raw = self.hub.raw.get(pid)
        if raw is None:
            return web.json_response({"error": "목록에서 밀려난 패킷"}, status=404)
        d = dissect.dissect(raw)
        layers = [{"name": layer["name"], "fields": [[str(k), str(v)] for k, v in layer["fields"]]}
                  for layer in d["layers"]]
        return web.json_response({"id": pid, "layers": layers, "hex": dissect.hexdump(raw)})

    # -------------------------------------------------------------- 흐름

    def _flow_result(self, f: dict, status: str, seconds: float, output: str) -> dict:
        r = {"id": f["id"], "status": status, "seconds": round(seconds, 3), "output": output[-160:],
             "at": time.strftime("%H:%M:%S")}
        self.flow_results[f["id"]] = r
        return r

    def satellite_elevation(self) -> tuple[float, float] | None:
        """(지금 앙각, 차폐각). 우주 구간이 없는 실행 폴더면 None."""
        sc = space.load_json(self.runtime / "scenario.json") if self.ot_sim else None
        if not sc:
            return None
        return self.ot_sim.elevation_now(sc), self.ot_sim.horizon_mask(sc)

    def judge_nos3_flow(self, f: dict) -> tuple[str, str]:
        """NOS3 흐름은 탐침을 보낼 수 없어(실제 NOS3 트래픽) 관측점에서 최근에 보였는지로 판정한다."""
        snap = self.hub.link.snapshot() if self.hub.link else {"up": [], "down": []}
        hops = [h for h in snap["up"] + snap["down"] if h["flow"] == f["id"]]
        seen = [h for h in hops if h["age"] is not None and h["age"] <= NOS3_SEEN_WINDOW_S]
        if seen:
            where = ", ".join(f"{SITE_LABEL.get(h['site'], h['site'])} {h['count']}개" for h in seen)
            return "PASS", f"최근 {NOS3_SEEN_WINDOW_S} s 안에 관측: {where}"
        return "FAIL", f"최근 {NOS3_SEEN_WINDOW_S} s 안에 관측점에서 보이지 않았다(패스 중 텔레메트리를 켜고 다시 판정)"

    async def run_flow(self, f: dict) -> dict:
        """흐름 하나를 판정한다. 허용 흐름은 성공해야, 차단 흐름은 실패해야 PASS다.
        우주 흐름은 위성이 보일 때만 보내고(아니면 SKIP), NOS3 흐름은 관측점 집계로 판정한다."""
        scope = f.get("scope")
        if scope in ("space-pass", "nos3"):
            sky = self.satellite_elevation()
            if sky and sky[0] < sky[1] + SPACE_MARGIN_DEG and scope == "space-pass":
                r = self._flow_result(f, "SKIP", 0, f"위성이 안 보여 판정하지 않음(앙각 {sky[0]:.1f}°, 차폐 {sky[1]:g}°)")
                await self.hub.broadcast({"type": "flow", "result": r})
                return r
            if scope == "nos3":
                status, text = self.judge_nos3_flow(f)
                if status == "FAIL" and sky and sky[0] < sky[1] + SPACE_MARGIN_DEG:
                    status, text = "SKIP", f"위성이 안 보이고 최근 관측도 없다(앙각 {sky[0]:.1f}°)"
                r = self._flow_result(f, status, 0, text)
                await self.hub.broadcast({"type": "flow", "result": r})
                return r
        ip = self.model.bindings[f["dst"]]["ip"]
        cmd, want = self.flows.flow_cmd("docker", f, ip)
        t0 = time.monotonic()
        proc = await asyncio.create_subprocess_exec("docker", "exec", f["src"], "sh", "-c", cmd,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), FLOW_TIMEOUT_S)
            rc = proc.returncode
        except asyncio.TimeoutError:
            proc.kill()
            out, rc = b"(timeout)", TIMEOUT_RC
        text = out.decode(errors="replace").strip()
        if f["expect"] == "allow":
            ok = rc == 0 and want in text
        else:
            ok = rc != 0
        r = self._flow_result(f, "PASS" if ok else "FAIL", time.monotonic() - t0, text)
        await self.hub.broadcast({"type": "flow", "result": r})
        return r

    async def flow_one(self, request: web.Request) -> web.StreamResponse:
        fid = request.match_info["fid"]
        f = next((x for x in self.model.policy["flows"] if x["id"] == fid), None)
        if not f:
            return web.json_response({"error": "없는 흐름"}, status=404)
        return web.json_response(await self.run_flow(f))

    async def flow_all(self, request: web.Request) -> web.StreamResponse:
        res = [await self.run_flow(f) for f in self.model.policy["flows"]]
        return web.json_response({"results": res, "passed": sum(r["status"] == "PASS" for r in res), "total": len(res)})

    async def _run_counted(self, f: dict) -> None:
        r = await self.run_flow(f)
        self.loop_state["sent"] += 1
        self.loop_state["ok" if r["status"] == "PASS" else "fail"] += 1

    async def _traffic_loop(self, interval: float) -> None:
        # 허용 흐름은 차례로 보낸다. 차단 흐름은 시간 초과까지 기다려야 하므로 한 바퀴에 하나씩 따로 보낸다
        flows = self.model.policy["flows"]
        allow = [f for f in flows if f["expect"] == "allow"]
        deny = [f for f in flows if f["expect"] == "deny"]
        background: set[asyncio.Task] = set()
        try:
            for lap in itertools.count():
                if deny:
                    task = asyncio.create_task(self._run_counted(deny[lap % len(deny)]))
                    background.add(task)
                    task.add_done_callback(background.discard)
                for f in allow:
                    await self._run_counted(f)
                    await asyncio.sleep(interval)
        finally:
            for task in background:
                task.cancel()
            self.loop_state["running"] = False

    async def loop_ctl(self, request: web.Request) -> web.StreamResponse:
        body = await request.json() if request.can_read_body else {}
        action = request.match_info["action"]
        loop_active = self.loop_task is not None and not self.loop_task.done()
        if action == "start" and not loop_active:
            interval = float(body.get("interval", 1.5))
            self.loop_state.update(running=True, sent=0, ok=0, fail=0)
            self.loop_task = asyncio.create_task(self._traffic_loop(interval))
        elif action == "stop" and self.loop_task:
            self.loop_task.cancel()
        return web.json_response(self.loop_state)

    # -------------------------------------------------------------- 시뮬레이션

    async def sim_ctl(self, request: web.Request) -> web.StreamResponse:
        action = request.match_info["action"]
        if action == "start":
            _, sims = run_cmd(["pgrep", "-f", f"opp_run.*{self.args.live}"])
            if sims.strip():
                return web.json_response({"error": "이미 시뮬레이션이 실행 중이다"}, status=409)
            ui = (await request.json()).get("ui", "Cmdenv") if request.can_read_body else "Cmdenv"
            if ui not in SIM_UIS:   # 요청 값을 명령에 그대로 넣지 않는다
                return web.json_response({"error": f"ui는 {'|'.join(SIM_UIS)} 중 하나"}, status=400)
            log_path = self.live / "logs" / f"sim-web-{ui.lower()}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("w") as log:   # 자식이 파일을 물려받으므로 여기서는 닫아도 된다
                subprocess.Popen([str(self.live / "scripts" / "run.sh"), "sim", ui], stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=True)
            return web.json_response({"started": ui})
        if action == "stop":
            rc, _ = run_cmd(["pkill", "-f", f"opp_run.*--result-dir={self.live}/results"])
            return web.json_response({"stopped": rc == 0})
        return web.json_response({"error": "start|stop"}, status=400)

    # -------------------------------------------------------------- pcap (Wireshark)

    async def pcap_file(self, request: web.Request) -> web.StreamResponse:
        site = request.match_info["site"]
        run_dir = self.hub.latest()
        if not run_dir:
            return web.Response(status=404, text="실행 없음")
        if site == "all":
            data = merge_pcaps([run_dir / f for f in SITES.values()])
        elif site in SITES:
            data = (run_dir / SITES[site]).read_bytes()
        else:
            return web.Response(status=404)
        return web.Response(body=data, content_type="application/vnd.tcpdump.pcap",
                            headers={"Content-Disposition": f'attachment; filename="{run_dir.name}-{site}.pcap"'})

    async def pcap_live(self, request: web.Request) -> web.StreamResponse:
        """Wireshark 파이프용 실시간 스트림: curl.exe -sN URL | Wireshark.exe -k -i -"""
        site = request.match_info["site"]
        if site not in SITES:
            return web.Response(status=404)
        resp = web.StreamResponse(headers={"Content-Type": "application/vnd.tcpdump.pcap"})
        await resp.prepare(request)
        run_dir = self.hub.latest()
        path = run_dir / SITES[site]
        while not path.exists() or path.stat().st_size < PCAP_HEADER_LEN:
            await asyncio.sleep(0.5)
        with path.open("rb") as fh:
            await resp.write(fh.read(PCAP_HEADER_LEN))
            off = fh.seek(0, os.SEEK_END)  # 지금부터 들어오는 패킷만
            while True:
                fh.seek(off)
                chunk = fh.read()
                whole = complete_records_len(chunk)  # 레코드 경계를 지키며 보낸다
                if whole:
                    await resp.write(chunk[:whole])
                    off += whole
                await asyncio.sleep(0.2)

    # -------------------------------------------------------------- 웹소켓

    async def ws_packets(self, request: web.Request) -> web.StreamResponse:
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        # 시작 직후에는 관측점별로 따라잡느라 순서가 섞이므로 시각으로 다시 줄 세운다
        backlog = sorted(list(self.hub.ring)[-BACKLOG:], key=lambda p: p["t"])
        hello = {"type": "hello", "run": self.hub.run_dir.name if self.hub.run_dir else None, "backlog": backlog}
        try:
            await ws.send_str(json.dumps(hello, ensure_ascii=False))
        except (ConnectionResetError, ClientConnectionResetError, RuntimeError):
            return ws
        self.hub.clients.add(ws)
        try:
            async for _ in ws:
                pass
        finally:
            self.hub.clients.discard(ws)
        return ws

    def shell_script(self, node: str) -> str:
        """노드 안내문을 보인 뒤 컨테이너 셸로 바꾼다. 프롬프트에 노드 ID와 IP를 넣는다."""
        ip = self.model.bindings[node]["ip"]
        banner = self.live / "tools" / "node_banner.py"
        prompt = f"[{node} {ip}] \\w # "
        return (f"python3 {shlex.quote(str(banner))} {shlex.quote(node)}; "
                f"exec docker exec -it -e PS1={shlex.quote(prompt)} {shlex.quote(node)} sh")

    async def ws_shell(self, request: web.Request) -> web.StreamResponse:
        node = request.match_info["node"]
        if node not in self.model.bindings:
            return web.Response(status=404, text="없는 노드")
        ws = web.WebSocketResponse(heartbeat=20)
        await ws.prepare(request)
        master, slave = pty.openpty()
        proc = await asyncio.create_subprocess_exec("bash", "-c", self.shell_script(node),
                                                    stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()

        def readable():
            try:
                data = os.read(master, 65536)
            except OSError:
                data = b""
            queue.put_nowait(data)
        loop.add_reader(master, readable)

        async def pump():   # 셸 출력 → 브라우저. 빈 데이터는 셸이 끝났다는 뜻이다
            while True:
                data = await queue.get()
                if not data:
                    await ws.close()
                    return
                try:
                    await ws.send_bytes(data)
                except (ConnectionResetError, ClientConnectionResetError, RuntimeError):
                    return
        pump_task = asyncio.create_task(pump())
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    handle_shell_message(master, json.loads(msg.data))
        finally:
            loop.remove_reader(master)
            pump_task.cancel()
            if proc.returncode is None:
                proc.terminate()
            os.close(master)
        return ws


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--live", default="live_ot", help="실행 폴더(저장소 기준). 그 안의 console.yaml을 읽는다")
    ap.add_argument("--sot", help="원본 SoT 폴더(기본: console.yaml의 sot)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--token", help="고정 토큰(기본: 실행할 때마다 새로 만든다)")
    args = ap.parse_args()
    app_state = App(args)
    app = web.Application(middlewares=[app_state.auth])
    app.add_routes([
        web.get("/", app_state.index),
        web.get("/api/model", app_state.model_json),
        web.get("/api/status", app_state.status),
        web.get("/api/space", app_state.space_state),
        web.get("/api/nos3", app_state.nos3_state),
        web.post("/api/nos3/action", app_state.nos3_action),
        web.get("/api/mission", app_state.mission_state),
        web.post("/api/mission/start", app_state.mission_start),
        web.get("/api/node/{node}", app_state.node_state),
        web.get("/api/node/{node}/commands", app_state.node_commands),
        web.get("/api/packet/{pid}", app_state.packet_detail),
        web.get("/api/db", app_state.db_list),
        web.get("/api/db/trace", app_state.db_trace),
        web.get("/api/db/erd", app_state.db_erd),
        web.post("/api/db/seed", app_state.db_seed),
        web.get("/api/db/{node}/{table}", app_state.db_rows),
        web.post("/api/flow/{fid}", app_state.flow_one),
        web.post("/api/flows/all", app_state.flow_all),
        web.post("/api/loop/{action}", app_state.loop_ctl),
        web.post("/api/sim/{action}", app_state.sim_ctl),
        web.get("/pcap/{site}.pcap", app_state.pcap_file),
        web.get("/pcap/{site}/live", app_state.pcap_live),
        web.get("/ws/packets", app_state.ws_packets),
        web.get("/ws/shell/{node}", app_state.ws_shell),
        web.static("/static", HERE / "static"),
    ])

    async def start_tailers(app):
        for site in SITES:
            app[f"tail_{site}"] = asyncio.create_task(app_state.hub.tail(site))
        app["tail_drops"] = asyncio.create_task(app_state.hub.tail_drops())
    app.on_startup.append(start_tailers)

    async def stop_background(app):   # 끝없이 도는 pcap 따라읽기·차단 로그·연속 트래픽을 끝내고, 열린 화면 연결을 닫는다
        tasks = [app[k] for k in list(app) if isinstance(k, str) and k.startswith("tail_")]
        if app_state.loop_task:
            tasks.append(app_state.loop_task)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for ws in list(app_state.hub.clients):
            await ws.close()
    app.on_shutdown.append(stop_background)
    where = f"{args.live}, {app_state.model.sot.relative_to(REPO)}"
    print(f"웹 콘솔({where}): http://localhost:{args.port}/?token={app_state.token}", flush=True)
    web.run_app(app, host=args.host, port=args.port, print=None, shutdown_timeout=SHUTDOWN_TIMEOUT_S)
    return 0


if __name__ == "__main__":
    sys.exit(main())
