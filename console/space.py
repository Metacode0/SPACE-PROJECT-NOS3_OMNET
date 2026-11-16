"""웹 콘솔의 우주 구간 상태. 시나리오 파일(runtime/scenario.json)로 지금 위성 위치와 앞뒤 패스를 계산한다.

궤도 식은 컨테이너 비행역학(FDS)이 쓰는 live_ot/services/ot_sim.py의 orbit_azel을 그대로 받는다.
INET DtOrbitMobility(model/src/OrbitMath.h)와 같은 식이라, 콘솔·컨테이너·INET이 같은 패스를 본다.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

AzEl = Callable[[dict, float], tuple[float, float, float]]   # (시나리오, 시나리오 시각 s) → (방위°, 앙각°, 거리 m)

BEFORE_S = 30 * 60          # 지난 30분부터
AFTER_S = 3 * 3600          # 앞으로 3시간까지 그린다(550 km 궤도 약 2바퀴)
STEP_S = 10                 # 그림용 표본 간격(패스 하나 약 10분 → 60개)
EDGE_TOL_S = 0.5            # AOS·LOS 이분법을 멈추는 폭
EPOCH_MATCH_S = 0.01        # NOS3(42)의 epoch가 시나리오 epoch와 이만큼 안이면 맞춘 것으로 본다


def _edge(azel: AzEl, sc: dict, lo: float, hi: float, mask: float) -> float:
    """lo와 hi 사이에서 앙각이 mask를 지나는 시각(이분법, EDGE_TOL_S 안쪽)."""
    above_lo = azel(sc, lo)[1] >= mask
    while hi - lo > EDGE_TOL_S:
        mid = (lo + hi) / 2
        if (azel(sc, mid)[1] >= mask) == above_lo:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def passes(azel: AzEl, sc: dict, t0: float, t1: float, mask: float, step: float = STEP_S) -> list[dict]:
    """[t0, t1] 안의 패스 목록. 시각은 시나리오 시각(s). 구간 끝에 걸린 패스는 끝을 구간 경계로 둔다."""
    out: list[dict] = []
    el0 = azel(sc, t0)[1]
    cur = {"aos": t0, "max_el": el0} if el0 >= mask else None
    prev_t = t = t0
    while t < t1:
        t = min(t + step, t1)
        el = azel(sc, t)[1]
        if cur is None and el >= mask:
            cur = {"aos": _edge(azel, sc, prev_t, t, mask), "max_el": el}
        elif cur is not None and el < mask:
            cur["los"] = _edge(azel, sc, prev_t, t, mask)
            out.append(cur)
            cur = None
        if cur is not None:
            cur["max_el"] = max(cur["max_el"], el)
        prev_t = t
    if cur is not None:
        cur["los"] = t1
        out.append(cur)
    return out


def load_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def follow_running(pidfile: Path) -> bool:
    """run.sh가 띄운 nos3.sh follow가 살아 있는지. PID가 다른 프로세스에 재사용됐으면 아니라고 본다."""
    try:
        pid = pidfile.read_text().strip()
        return b"nos3.sh" in Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False


def state(azel: AzEl, sc: dict, now: float, nos3: dict | None = None, follow: bool = False) -> dict:
    """화면에 그릴 우주 구간 상태. 시각은 모두 지금 기준 상대 초(앞이 +)."""
    epoch = float(sc["epoch"])
    sc_now = now - epoch                        # 지금의 시나리오 시각
    mask = float(sc.get("horizon_mask_deg", 0))
    az, el, rng = azel(sc, sc_now)
    track = [[k, round(azel(sc, sc_now + k)[1], 1)] for k in range(-BEFORE_S, AFTER_S + 1, STEP_S)]
    rel_passes = [{"aos": round(p["aos"] - sc_now, 1), "los": round(p["los"] - sc_now, 1),
                   "max_el": round(p["max_el"], 1)}
                  for p in passes(azel, sc, sc_now - BEFORE_S, sc_now + AFTER_S, mask)]
    out = {
        "site": sc["site"].get("name", ""), "mask": mask,
        "az": round(az, 1), "el": round(el, 1), "range_km": round(rng / 1000), "visible": el >= mask,
        "pass": next((p for p in rel_passes if p["aos"] <= 0 < p["los"]), None),
        "next": next((p for p in rel_passes if p["aos"] > 0), None),
        "passes": rel_passes, "track": track, "window": [-BEFORE_S, AFTER_S], "orbit": sc["orbit"],
    }
    if nos3:
        out["nos3"] = {"offset": nos3.get("offset"), "delta": nos3.get("delta"), "follow": follow,
                       "synced_epoch": abs(float(nos3.get("epoch", 0)) - epoch) < EPOCH_MATCH_S}
    return out
