"""위성 상태: NOS3 텔레메트리의 마지막 값을 일반 사용자가 읽을 수 있는 값으로 바꾼다.

입력은 LinkMonitor.latest()(MID별 마지막 원본)와 decode(mid, data) → {필드 이름: 글자}다.
단위 변환은 NOS3 COSMOS 정의(READ_CONVERSION)를 따른다. 예: 전원 전압 = 원값 × 0.001 V,
온도 = 원값 × 0.01 − 60 °C (gsw/cosmos/COMPONENTS/GENERIC_EPS/cmd_tlm/GENERIC_EPS_TLM.txt).
값이 없는 칸은 만들지 않는다. 화면은 빈 묶음에 "아직 받은 값 없음"을 쓴다.
"""
from __future__ import annotations

import math
from typing import Callable

Decode = Callable[[int, bytes], dict]

RAIL_TOLERANCE = 0.05   # 전원선(3.3·5·12 V)이 공칭값에서 이 비율 안이면 정상

MODES = {1: ("안전 모드", "warn", "문제가 생겨 꼭 필요한 일만 하며 지상 명령을 기다리는 상태"),
         2: ("안전 모드(재시작 뒤)", "warn", "다시 켜진 뒤 안전 모드로 기다리는 상태"),
         3: ("임무 수행", "ok", "정상적으로 임무(관측 등)를 수행하는 상태"),
         4: ("임무 수행(재시작 뒤)", "ok", "다시 켜진 뒤 임무를 이어 가는 상태")}

GROUPS = [("mode", "운용 모드", "위성이 지금 어떤 상태로 일하고 있는지"),
          ("power", "전원", "배터리와 태양전지, 장비에 들어가는 전기"),
          ("position", "위치(GPS)", "위성에 달린 GPS가 알려 준 위치"),
          ("attitude", "자세(방향)", "위성이 어느 쪽을 보고 얼마나 도는지"),
          ("comms", "통신", "지상 명령을 받고 상태값을 내려보내는 장치"),
          ("computer", "위성 컴퓨터", "비행 소프트웨어(cFS)의 시계와 버전")]


def _num(fields: dict, key: str) -> float | None:
    try:
        return float(fields[key])
    except (KeyError, TypeError, ValueError):
        return None


def _duration(sec: float) -> str:
    s = int(sec)
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    if h:
        return f"{h}시간 {m}분 {s}초"
    return f"{m}분 {s}초" if m else f"{s}초"


def _find(latest: dict, suffix: str) -> tuple[int, dict] | None:
    """패킷 이름이 suffix로 끝나는 텔레메트리."""
    for mid, r in latest.items():
        if r["name"].endswith(suffix):
            return mid, r
    return None


def build(latest: dict[int, dict], decode: Decode) -> dict:
    """{"received", "groups": [{key, title, about, readings: [{label, value, state, note, age}]}], "gps"}."""
    groups = {key: {"key": key, "title": title, "about": about, "readings": []} for key, title, about in GROUPS}
    cache: dict[str, tuple[dict, float] | None] = {}

    def fields(suffix: str) -> tuple[dict, float] | None:
        if suffix not in cache:
            hit = _find(latest, suffix)
            cache[suffix] = None
            if hit:
                mid, r = hit
                try:
                    cache[suffix] = (decode(mid, r["data"]) or {}, r["age"])
                except Exception:   # 정의와 맞지 않는 패킷이면 그 칸만 뺀다
                    cache[suffix] = None
        return cache[suffix]

    def add(group: str, label: str, value: str, age: float, state: str = "", note: str = "") -> None:
        groups[group]["readings"].append({"label": label, "value": value, "state": state, "note": note, "age": age})

    # 운용 모드
    if (hit := fields("MGR_HK_TLM")):
        f, age = hit
        mode = _num(f, "SPACECRAFT_MODE")
        if mode is not None:
            name, state, note = MODES.get(int(mode), (f"알 수 없음({int(mode)})", "warn", ""))
            add("mode", "운용 모드", name, age, state, note)
        if (boots := _num(f, "BOOT_COUNTER")) is not None:
            add("mode", "켜진 횟수", f"{int(boots)}회", age, note="위성 컴퓨터가 지금까지 켜진 횟수")
        if (anom := _num(f, "ANOM_REBOOT_COUNTER")) is not None:
            add("mode", "비정상 재시작", f"{int(anom)}회", age, "warn" if anom else "ok",
                "문제로 저절로 다시 켜진 횟수. 늘어나면 원인을 찾아야 한다")

    # 전원
    if (hit := fields("GENERIC_EPS_HK_TLM")):
        f, age = hit
        if (v := _num(f, "RAW_BATTERY_VOLTAGE")) is not None:
            add("power", "배터리 전압", f"{v * 0.001:.1f} V", age, note="배터리에 남은 힘. 그늘(밤)에 내려가고 낮에 충전된다")
        if (v := _num(f, "RAW_BATTERY_TEMPERATURE")) is not None:
            add("power", "배터리 온도", f"{v * 0.01 - 60:.1f} °C", age)
        if (v := _num(f, "RAW_SA_VOLTAGE")) is not None:
            add("power", "태양전지 전압", f"{v * 0.001:.1f} V", age, note="햇빛을 받으면 올라가고 그늘에서는 0에 가깝다")
        for key, nominal, label in (("RAW_BUS_3P3V", 3.3, "3.3 V 전원선"), ("RAW_BUS_5P0V", 5.0, "5 V 전원선"),
                                    ("RAW_BUS_12V", 12.0, "12 V 전원선")):
            if (v := _num(f, key)) is not None:
                volts = v * 0.001
                ok = abs(volts - nominal) <= nominal * RAIL_TOLERANCE
                add("power", label, f"{volts:.2f} V", age, "ok" if ok else "warn",
                    "장비에 들어가는 전기. 공칭값 ±5% 안이면 정상")
        if (v := _num(f, "RAW_EPS_TEMPERATURE")) is not None:
            add("power", "전원 장치 온도", f"{v * 0.01 - 60:.1f} °C", age)

    # 위치(GPS)
    gps = None
    if (hit := fields("NOVATEL_OEM615_DATA_TLM")):
        f, age = hit
        lat, lon, alt = _num(f, "LAT"), _num(f, "LON"), _num(f, "ALT")
        if lat is not None and lon is not None:
            gps = {"lat": round(lat, 2), "lon": round(lon, 2), "alt_km": round(alt / 1000, 1) if alt else None, "age": age}
            ns, ew = ("북위" if lat >= 0 else "남위"), ("동경" if lon >= 0 else "서경")
            add("position", "위치", f"{ns} {abs(lat):.2f}°, {ew} {abs(lon):.2f}°", age, note="위성 바로 아래 땅의 위치")
        if alt is not None:
            add("position", "고도", f"{alt / 1000:,.0f} km", age, note="땅에서 위성까지의 높이")
        vel = [_num(f, k) for k in ("VEL_X", "VEL_Y", "VEL_Z")]
        if all(x is not None for x in vel):
            add("position", "속도", f"{math.sqrt(sum(x * x for x in vel)) / 1000:.2f} km/s", age,
                note="지구를 도는 속도. 서울–부산을 1분 안에 지나는 빠르기다")

    # 자세
    if (hit := fields("GENERIC_IMU_DATA_TLM")):
        f, age = hit
        rates = [_num(f, f"{a}_ANGULAR_RATE") for a in "XYZ"]
        if all(r is not None for r in rates):
            deg = math.degrees(math.sqrt(sum(r * r for r in rates)))
            add("attitude", "회전 속도", f"{deg:.2f} °/s", age, "ok" if deg < 1 else "warn",
                "위성이 스스로 도는 빠르기. 0에 가까울수록 자세가 안정적이다")
    if (hit := fields("GENERIC_CSS_DATA_TLM")):
        f, age = hit
        raw = [_num(f, f"RAW_CSS_{i}") for i in range(6)]
        raw = [x for x in raw if x is not None]
        if raw:
            lit = max(raw) > 100
            add("attitude", "햇빛", "받는 중(낮)" if lit else "그늘(밤)", age,
                note="태양 센서가 햇빛을 느끼는지. 지구 그림자에 들어가면 밤이다")
    if (hit := fields("GENRW_HK_TLM_T")):
        f, age = hit
        on = [_num(f, f"DEVICE_ENABLED_RW{i}") for i in range(3)]
        on = [x for x in on if x is not None]
        if on:
            n = sum(1 for x in on if x)
            add("attitude", "반작용 휠", f"{len(on)}개 중 {n}개 켜짐", age, "ok" if n == len(on) else "warn",
                "안에서 바퀴를 돌려 위성 방향을 바꾸는 장치")
    if (hit := fields("GENERIC_STAR_TRACKER_HK_TLM")):
        f, age = hit
        if (v := _num(f, "DEVICE_ENABLED")) is not None:
            add("attitude", "별 추적기", "켜짐" if v else "꺼짐", age, note="별 사진으로 위성 방향을 정밀하게 재는 장치")

    # 통신
    if (hit := fields("CI_HKPACKET")):
        f, age = hit
        if (v := _num(f, "CMDCOUNTER")) is not None:
            add("comms", "받은 명령 수", f"{int(v)}개", age, note="명령 수신기가 받아들인 지상 명령")
        if (v := _num(f, "ERRCOUNTER")) is not None:
            add("comms", "잘못된 명령", f"{int(v)}개", age, "warn" if v else "ok")
    if (hit := fields("TO_HKPACKET")):
        f, age = hit
        if (v := _num(f, "ENABLEDROUTES")) is not None:
            add("comms", "텔레메트리 내려보내기", "켜짐" if v else "꺼짐", age, "ok" if v else "warn",
                "꺼져 있으면 위성이 상태값을 지상으로 보내지 않는다(NOS3 탭에서 켠다)")

    # 위성 컴퓨터
    if (hit := fields("CFE_TIME_HKPACKET")):
        f, age = hit
        if (v := _num(f, "SECONDSMET")) is not None:
            add("computer", "켠 뒤 지난 시간", _duration(v), age, note="위성 시계(임무 경과 시간)")
    if (hit := fields("CFE_ES_HKPACKET")):
        f, age = hit
        ver = [_num(f, k) for k in ("CFEMAJORVERSION", "CFEMINORVERSION", "CFEREVISION")]
        if all(x is not None for x in ver):
            add("computer", "비행 소프트웨어", "cFE " + ".".join(str(int(x)) for x in ver), age)

    return {"received": len(latest), "groups": list(groups.values()), "gps": gps}
