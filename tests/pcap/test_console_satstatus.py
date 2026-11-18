"""위성 상태: NOS3 텔레메트리의 마지막 값을 일반 사용자가 읽는 값으로 바꾼다."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "console"))
import satstatus  # noqa: E402

EPS = {"RAW_BATTERY_VOLTAGE": "25199", "RAW_BATTERY_TEMPERATURE": "9000", "RAW_BUS_3P3V": "3300",
       "RAW_BUS_5P0V": "5000", "RAW_BUS_12V": "12000", "RAW_EPS_TEMPERATURE": "12000", "RAW_SA_VOLTAGE": "31000"}
GPS = {"LAT": "19.5474", "LON": "127.25", "ALT": "550123.0", "VEL_X": "2853", "VEL_Y": "-751.5", "VEL_Z": "7076"}
MGR = {"SPACECRAFT_MODE": "3", "BOOT_COUNTER": "19", "ANOM_REBOOT_COUNTER": "1"}
IMU = {"X_ANGULAR_RATE": "-0.00762045", "Y_ANGULAR_RATE": "-0.0014931", "Z_ANGULAR_RATE": "-0.0103623"}
CSS = {f"RAW_CSS_{i}": v for i, v in enumerate(["974", "0", "0", "227", "4", "0"])}
LATEST = {
    0x091A: {"name": "GENERIC_EPS GENERIC_EPS_HK_TLM", "age": 3.0, "fields": EPS},
    0x0871: {"name": "NOVATEL_OEM615 NOVATEL_OEM615_DATA_TLM", "age": 1.0, "fields": GPS},
    0x08F8: {"name": "MGR MGR_HK_TLM", "age": 5.0, "fields": MGR},
    0x0926: {"name": "GENERIC_IMU GENERIC_IMU_DATA_TLM", "age": 1.0, "fields": IMU},
    0x0911: {"name": "GENERIC_CSS GENERIC_CSS_DATA_TLM", "age": 1.0, "fields": CSS},
    0x0805: {"name": "CFS CFE_TIME_HKPACKET", "age": 2.0, "fields": {"SECONDSMET": "3725"}},
}


def build(latest=LATEST):
    return satstatus.build({mid: dict(r, data=b"") for mid, r in latest.items()}, lambda mid, data: latest[mid]["fields"])


def reading(groups, group, label):
    g = next(x for x in groups if x["key"] == group)
    return next(r for r in g["readings"] if r["label"] == label)


def test_power_uses_cosmos_conversions():
    s = build()
    assert reading(s["groups"], "power", "배터리 전압")["value"] == "25.2 V"
    assert reading(s["groups"], "power", "배터리 온도")["value"] == "30.0 °C"
    assert reading(s["groups"], "power", "태양전지 전압")["value"] == "31.0 V"
    rail = reading(s["groups"], "power", "3.3 V 전원선")
    assert rail["value"] == "3.30 V" and rail["state"] == "ok"


def test_mode_is_named_in_plain_words():
    m = reading(build()["groups"], "mode", "운용 모드")
    assert m["value"] == "임무 수행" and m["state"] == "ok"
    assert reading(build()["groups"], "mode", "비정상 재시작")["value"] == "1회"


def test_gps_position_and_speed():
    s = build()
    assert s["gps"] == {"lat": 19.55, "lon": 127.25, "alt_km": 550.1, "age": 1.0}
    assert reading(s["groups"], "position", "속도")["value"] == "7.67 km/s"


def test_attitude_rate_in_degrees_per_second_and_sunlight():
    g = build()["groups"]
    assert reading(g, "attitude", "회전 속도")["value"] == "0.74 °/s"
    assert reading(g, "attitude", "햇빛")["value"] == "받는 중(낮)"


def test_clock_is_human_duration():
    assert reading(build()["groups"], "computer", "켠 뒤 지난 시간")["value"] == "1시간 2분 5초"


def test_nothing_received_gives_empty_groups_with_hint():
    s = satstatus.build({}, lambda mid, data: {})
    assert s["received"] == 0 and s["gps"] is None
    assert all(not g["readings"] for g in s["groups"])


def test_safe_mode_is_a_warning():
    latest = {**LATEST, 0x08F8: {"name": "MGR MGR_HK_TLM", "age": 5.0, "fields": dict(MGR, SPACECRAFT_MODE="1")}}
    m = reading(build(latest)["groups"], "mode", "운용 모드")
    assert m["value"] == "안전 모드" and m["state"] == "warn"
