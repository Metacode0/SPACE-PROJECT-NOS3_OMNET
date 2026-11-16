#!/usr/bin/env python3
"""노드 셸 콘솔 안내문(OT 구조): 한국어 이름·역할, 주소, 이 노드가 시작하는 흐름의 예시 명령.

    node_banner.py NODE      (웹 콘솔이 셸을 열 때 부른다)
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SOT = ROOT.parent / "sot" / "ot_target"
sys.path.insert(0, str(ROOT / "tools"))
from flows import OT_NODES, flow_cmd  # noqa: E402

NOS3_NODES = ("jn-gsw", "jn-crypto", "jn-nos3")
SIM = "python3 /sim/ot_sim.py"
RAW_HTTP = r"printf 'GET /hi HTTP/1.0\r\n\r\n' | nc -w 3 <IP> 443"


def tip(cmd: str, why: str) -> str:
    """예시 명령 한 줄: 명령을 70칸에 맞추고 # 뒤에 설명."""
    return f"    {cmd:<70} # {why}"


def nos3_tips(node: str) -> list[str]:
    return ["  NOS3 경계 컨테이너다(NASA NOS3 이미지). 명령은 호스트 셸에서 보낸다:",
            "    live_ot/nos3/nos3.sh cmd 'CFS_RADIO TO_NOOP'          # COSMOS → CryptoLib → 우주 링크 → cFS",
            "    live_ot/nos3/nos3.sh enable-radio-tm                  # cFS 무선 텔레메트리 켜기",
            "    live_ot/nos3/nos3.sh gui                              # COSMOS 도구 모음(명령 보내기·패킷 보기)",
            f"  로그: 이 셸 밖에서 docker logs -f {node}"]


def ot_tips(node: str, ip: dict) -> list[str]:
    """OT·우주 장비 컨테이너(python3만 있다): ot_sim.py 손 명령."""
    lines = []
    direct = {"gn-ccs": f"{SIM} tc {ip['gn-egse']} 5001 HK_REQ PWR_ON",
              "jn-mcs": f"{SIM} tc {ip['jn-fep']} 5100 PING ADCS_STATUS",
              "gn-scada": f"{SIM} regs {ip['gn-tvac-plc']}",
              "jn-fds": f"{SIM} point {ip['jn-acu']} 135 45"}
    if node in direct:
        lines.append(tip(direct[node], "장비에 직접 명령"))
    space = {"jn-fep": [(f"{SIM} udptc {ip['jn-sat']} 8010 PING", "우주 링크로 위성에 TC(위성이 보일 때만 답)"),
                        (f"{SIM} tc 127.0.0.1 5100 LINK_STATUS", "링크 상태(AOS/LOS, 최근 비컨 수)")],
             "jn-fds": [(f"{SIM} pass", "지금 위성 앙각·방위·거리, 다음 AOS"),
                        (f"{SIM} bias 15", "지향 방위에 15° 오차 주입(bias 0으로 끔) → 링크가 끊긴다")],
             "jn-sat": [(f"{SIM} udpping {ip['jn-fep']} 8011 hi", "하향 링크로 FEP에 PING")],
             "jn-mcs": [(f"{SIM} udptc {ip['jn-sat']} 8010 X", "관제가 위성에 직접(막혀야 함, N11)")]}
    lines += [tip(cmd, why) for cmd, why in space.get(node, [])]
    lines += [tip(f"{SIM} send <IP> <포트> 보낼 글자", "아무 TCP 포트로 글자 보내기"),
              tip(f"{SIM} listen 7000", "이 장비에서 받기(같은 구역 장비가 send)"),
              "  이 컨테이너에는 ping·nc가 없다(python3만 있다). 장비 로그: 이 셸 밖에서 docker logs -f " + node]
    return lines


def business_tips(gateway: str) -> list[str]:
    """업무 컨테이너(busybox 도구가 있다)."""
    return [tip(f"ping -c 3 {gateway}", "게이트웨이(방화벽) 응답 시간"),
            tip("traceroute -n <IP>", "지나는 홉. 구역이 다르면 방화벽에서 끊긴다"),
            tip(RAW_HTTP, "원시 HTTP 요청"),
            tip("nc -lk -p 9000 > /dev/null", "받는 쪽(같은 구역 컨테이너)"),
            tip("dd if=/dev/zero bs=1k count=1000 | nc -w 2 <IP> 9000", "1 MB 대량 전송")]


def banner(node: str) -> list[str]:
    topo = yaml.safe_load((SOT / "topology.yaml").read_text(encoding="utf-8"))
    policy = yaml.safe_load((SOT / "policy.yaml").read_text(encoding="utf-8"))
    endpoints = json.loads((ROOT / "simulations" / "generated" / "bindings.json").read_text())["endpoints"]
    bindings = {e["node"]: e for e in endpoints}
    ip = {k: v["ip"] for k, v in bindings.items()}
    info = next(x for x in topo["nodes"] if x["id"] == node)
    zone = next(z for z in topo["zones"] if z["id"] == info["zone"])
    me = bindings[node]
    lines = [f"■ {info.get('label', node)} ({node}) · {zone.get('note', zone['id'])}",
             f"  {info.get('function', '')}",
             f"  lab0 {me['ip']}/{me['prefixlen']}  게이트웨이 {me['gateway']}  · Purdue L{zone['level']}",
             "  이 셸의 트래픽은 INET 시뮬레이션 망과 방화벽을 지난다. 허용되지 않은 연결은 방화벽에서 막힌다.", ""]

    # NOS3 흐름은 실제 트래픽 관측으로 판정하므로 복사해서 실행할 명령이 없다
    outgoing = [f for f in policy["flows"] if f["src"] == node and f.get("scope") != "nos3"]
    if outgoing:
        lines.append("  이 노드가 시작하는 흐름(복사해서 실행):")
        for f in outgoing:
            cmd, _ = flow_cmd("docker", f, ip[f["dst"]])
            verdict = "허용" if f["expect"] == "allow" else "차단되어야 함"
            lines.append(tip(cmd, f"{f['id']} → {f['dst']} ({verdict})"))
    incoming = [f for f in policy["flows"] if f["dst"] == node and f["expect"] == "allow"]
    if incoming:
        lines.append("  들어오는 흐름: " + ", ".join(f"{f['id']}←{f['src']}" for f in incoming))

    lines.append("  직접 보내 보기(더 많은 예: live_ot/README.md \"손으로 패킷 보내기\"):")
    if node in NOS3_NODES:
        lines += nos3_tips(node)
    elif node in OT_NODES:
        lines += ot_tips(node, ip)
    else:
        lines += business_tips(me["gateway"])
    return lines + ["", ""]


if __name__ == "__main__":
    print("\n".join(banner(sys.argv[1])))
