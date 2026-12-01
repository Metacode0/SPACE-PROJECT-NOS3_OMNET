"""노드 셸에서 망을 살펴보는 명령: 주소·경로·이웃, 게이트웨이, TTL, 홉 추적, 포트.

컨테이너마다 든 도구가 다르다(업무 컨테이너는 busybox, OT 장비는 python3뿐). 그래서 있는 도구만으로 만든다.
명령은 그대로 붙여 넣어 돌릴 수 있게 실제 주소를 넣는다.
"""

from __future__ import annotations

# 컨테이너에 있는지 묻는 도구. 순서는 뜻이 없다
TOOLS = ("ip", "ping", "traceroute", "arping", "nc", "ss", "netstat", "python3", "cat")
PROBE = "for t in " + " ".join(TOOLS) + "; do command -v $t >/dev/null 2>&1 && echo $t; done"


def tools_from(output: str) -> set[str]:
    """PROBE를 컨테이너에서 돌린 출력에서 도구 이름만 고른다."""
    return {line.strip() for line in output.splitlines()} & set(TOOLS)


def pick_peers(node: str, flows: list[dict]) -> list[dict]:
    """이 노드와 정책 흐름으로 이어진 상대 가운데 허용 하나, 차단 하나. 나가는 흐름을 먼저 본다.
    돌려주는 항목: {"node", "port"(나가는 흐름일 때만), "expect"}"""
    out = [{"node": f["dst"], "port": f["port"], "expect": f["expect"]} for f in flows if f["src"] == node]
    inc = [{"node": f["src"], "port": None, "expect": f["expect"]} for f in flows if f["dst"] == node]
    peers, seen = [], set()
    for expect in ("allow", "deny"):
        for p in out + inc:
            if p["expect"] == expect and p["node"] not in seen and p["node"] != node:
                peers.append(p)
                seen.add(p["node"])
                break
    return peers


def _ttl_connect(ip: str, port: int, ttl: int) -> str:
    """ping이 없는 컨테이너에서 TTL을 정해 TCP 연결을 걸어 보는 python 한 줄."""
    return ('python3 -c "import socket as s; c = s.socket(); c.settimeout(3); '
            f"c.setsockopt(s.IPPROTO_IP, s.IP_TTL, {ttl}); print(c.connect_ex(('{ip}', {port})))\"")


def net_commands(me: dict, peers: list[dict], tools: set[str]) -> list[dict]:
    """네트워크 점검 명령 목록. 항목: {"cmd", "why", "kind": "net"}.

    me: {"ip", "gateway", "ifname"}, peers: [{"label", "ip", "port"(없으면 None), "expect"}], tools: 컨테이너에 있는 도구.
    """
    rows: list[tuple[str, str]] = []
    dev, gw = me.get("ifname") or "lab0", me.get("gateway")

    # 이 노드 자신
    if "ip" in tools:
        rows += [(f"ip addr show {dev}", "이 노드의 주소와 MAC"),
                 ("ip route", "경로표: 다른 망으로 나갈 때 거치는 게이트웨이"),
                 ("ip neigh", "이웃(ARP) 표: 같은 망에서 MAC을 알아낸 장비")]
    elif "cat" in tools:
        rows += [(f"cat /sys/class/net/{dev}/address", "이 노드의 MAC"),
                 ("cat /proc/net/arp", "이웃(ARP) 표: 같은 망에서 MAC을 알아낸 장비")]
    if "cat" in tools:
        rows.append(("cat /proc/sys/net/ipv4/ip_default_ttl", "이 노드가 보내는 패킷의 처음 TTL"))
    if "ss" in tools:
        rows.append(("ss -tln", "이 노드가 열어 둔 TCP 포트"))
    elif "netstat" in tools:
        rows.append(("netstat -tln", "이 노드가 열어 둔 TCP 포트"))

    # 게이트웨이(구역을 나가는 첫 홉)
    if gw and "ping" in tools:
        rows.append((f"ping -c 3 {gw}", "게이트웨이(방화벽)까지 왕복 시간. ttl=은 돌아온 패킷에 남은 TTL이다"))
    if gw and "arping" in tools:
        rows.append((f"arping -c 2 -I {dev} {gw}", "게이트웨이의 MAC을 ARP로 묻는다"))

    # 다른 노드까지: 왕복, TTL, 홉, 포트
    for i, p in enumerate(peers):
        name, ip, port = p["label"], p["ip"], p.get("port")
        deny = " (정책으로는 막혀야 한다)" if p["expect"] == "deny" else ""
        if "ping" in tools:
            rows.append((f"ping -c 3 {ip}", f"{name}까지 왕복. 홉을 지날 때마다 TTL이 1씩 준다{deny}"))
            if i == 0:
                rows.append((f"ping -c 1 -t 1 {ip}", "TTL 1로 보내기: 첫 홉이 버리고 Time to live exceeded를 돌려준다"))
                rows.append((f"ping -c 1 -t 3 {ip}", "TTL 3으로 보내기: 세 번째 홉에서 버려진다. 숫자를 올려 가며 어디까지 가는지 본다"))
        if "traceroute" in tools:
            rows.append((f"traceroute -n -q 1 -w 2 -m 8 {ip}", f"TTL을 1부터 올려 {name}까지 지나는 홉을 적는다{deny}"))
        if port and "nc" in tools:
            rows.append((f"nc -w 3 {ip} {port} < /dev/null && echo 열림 || echo 막힘", f"{name}의 {port} 포트에 닿는지{deny}"))
        if port and "ping" not in tools and "python3" in tools:
            rows.append((_ttl_connect(ip, port, 64), f"{name}의 {port} 포트에 TCP 연결(0이면 닿았다){deny}"))
            if i == 0:
                rows.append((_ttl_connect(ip, port, 1), "TTL 1로 TCP 연결: 첫 홉에서 버려져 0이 아닌 값이 나온다"))
    if not peers:
        if "ping" in tools:
            rows.append(("ping -c 1 -t 1 <IP>", "TTL 1로 보내기: 첫 홉이 버리고 Time to live exceeded를 돌려준다"))
        if "traceroute" in tools:
            rows.append(("traceroute -n -q 1 -w 2 -m 8 <IP>", "TTL을 1부터 올려 지나는 홉을 적는다"))
    return [{"cmd": cmd, "why": why, "kind": "net"} for cmd, why in rows]
