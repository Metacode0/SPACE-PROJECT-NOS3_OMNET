"""웹 콘솔의 우주 구간 상태. 시나리오 파일(runtime/scenario.json)로 지금 위성 위치와 앞뒤 패스를 계산한다.

궤도 식은 컨테이너 비행역학(FDS)이 쓰는 live_ot/services/ot_sim.py의 orbit_azel을 그대로 받는다.
INET DtOrbitMobility(model/src/OrbitMath.h)와 같은 식이라, 콘솔·컨테이너·INET이 같은 패스를 본다.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable, Tuple

AzEl = Callable[[dict, float], Tuple[float, float, float]]   # (시나리오, 시나리오 시각 s) → (방위°, 앙각°, 거리 m)

BEFORE_S = 30 * 60          # 지난 30분부터
AFTER_S = 3 * 3600          # 앞으로 3시간까지 그린다(550 km 궤도 약 2바퀴)
FAR_S = 36 * 3600           # 3시간 안에 패스가 없으면 다음 패스를 여기까지 찾는다(띠에는 그리지 않고 시각만 알린다)
FAR_STEP_S = 60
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


SubPoint = Callable[[dict, float], Tuple[float, float]]   # (시나리오, 시나리오 시각 s) → (위도°, 경도°)

R_EARTH_KM = 6378.137
MU_KM = 398600.4418          # 지구 중력 상수 km³/s²
SKY_STEP_S = 5               # 하늘 지도 경로 표본 간격
SKY_MARGIN_S = 60            # 패스 앞뒤로 더 그리는 시간
GROUND_STEP_S = 30           # 지상 궤적 표본 간격


def orbit_numbers(orbit: dict) -> dict:
    """원궤도의 주기(분)와 속도(km/s)."""
    a = R_EARTH_KM + float(orbit["altitude_km"])
    return {"period_min": round(2 * math.pi * math.sqrt(a ** 3 / MU_KM) / 60, 1),
            "speed_kms": round(math.sqrt(MU_KM / a), 2)}


def footprint_deg(altitude_km: float, mask_deg: float) -> float:
    """지상국이 위성을 차폐각 위로 볼 수 있는 범위의 반지름(지구 중심각, 도).
    위성 직하점이 지상국에서 이 각도 안이면 보인다."""
    eps = math.radians(mask_deg)
    rho = math.asin(R_EARTH_KM / (R_EARTH_KM + altitude_km))
    return math.degrees(math.pi / 2 - eps - math.asin(math.sin(rho) * math.cos(eps)))


def sky_path(azel: AzEl, sc: dict, t0: float, t1: float, step: float = SKY_STEP_S) -> list[list[float]]:
    """[상대 초, 방위°, 앙각°] 목록. 하늘 지도에 그린다(지평선 아래도 넣어 둔다)."""
    out, t = [], t0
    while t <= t1:
        az, el, _ = azel(sc, t)
        out.append([t, round(az, 1), round(el, 1)])
        t += step
    return out


def compass(az: float) -> str:
    """방위각 → 쉬운 방향 말(북, 북동, …)."""
    names = ["북", "북동", "동", "남동", "남", "남서", "서", "북서"]
    return names[int(((az % 360) + 22.5) // 45) % 8]


def state(azel: AzEl, sc: dict, now: float, nos3: dict | None = None, follow: bool = False,
          subpoint: SubPoint | None = None) -> dict:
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
    out["direction"] = compass(az)
    out["station"] = {"lat": sc["site"]["latitude_deg"], "lon": sc["site"]["longitude_deg"]}
    out["orbit_numbers"] = orbit_numbers(sc["orbit"])
    out["footprint_deg"] = round(footprint_deg(float(sc["orbit"]["altitude_km"]), mask), 2)
    # 3시간 안에 패스가 없으면 더 멀리(36시간) 찾는다. 화면이 "다음 교신: 내일 02:14"처럼 말할 수 있게
    if not out["pass"] and not out["next"]:
        far = passes(azel, sc, sc_now + AFTER_S, sc_now + FAR_S, mask, step=FAR_STEP_S)
        if far:
            p = far[0]
            out["next_far"] = {"aos": round(p["aos"] - sc_now, 1), "los": round(p["los"] - sc_now, 1),
                               "max_el": round(p["max_el"], 1)}
    # 하늘 지도: 지금 패스, 없으면 다음 패스를 앞뒤 1분 더해. 시각은 지금 기준 상대 초
    focus = out["pass"] or out["next"] or out.get("next_far")
    if focus:
        sky = sky_path(azel, sc, sc_now + focus["aos"] - SKY_MARGIN_S, sc_now + focus["los"] + SKY_MARGIN_S)
        out["sky"] = [[round(t - sc_now, 1), a, e] for t, a, e in sky]
        out["sky_pass"] = focus
        mx = max(sky, key=lambda r: r[2])
        rise, fall = sky[0], sky[-1]
        out["sky_words"] = {"rise": compass(rise[1]), "set": compass(fall[1]), "peak": compass(mx[1])}
    if subpoint:
        lat, lon = subpoint(sc, sc_now)
        out["sub"] = {"lat": round(lat, 2), "lon": round(lon, 2)}
        period_s = out["orbit_numbers"]["period_min"] * 60
        out["ground"] = [[k, *(round(v, 2) for v in subpoint(sc, sc_now + k))]
                         for k in range(-int(period_s / 2), int(period_s) + 1, GROUND_STEP_S)]
    if nos3:
        out["nos3"] = {"offset": nos3.get("offset"), "delta": nos3.get("delta"), "follow": follow,
                       "synced_epoch": abs(float(nos3.get("epoch", 0)) - epoch) < EPOCH_MATCH_S}
    return out
