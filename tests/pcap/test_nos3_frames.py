"""NOS3 연계 구간 해석(console/nos3_link.py) 시험: 실제 실행 pcap에서 뽑은 명령·텔레메트리·TC/TM 프레임으로 본다.

표본(data/nos3_samples.json)은 live_ot 실행(2026-11-16)의 jn_fw_ctl.pcap·jn_gs_rf.pcap에서 뽑았다.
"""
import json
import struct
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "console"))
sys.path.insert(0, str(REPO / "live_ot" / "services"))
import dissect  # noqa: E402
import nos3_link as nos3  # noqa: E402
import ot_sim  # noqa: E402

SAMPLES = json.loads((Path(__file__).parent / "data" / "nos3_samples.json").read_text())


def payload(name: str) -> bytes:
    return bytes.fromhex(SAMPLES[name]["udp_payload"])


def frame(name: str) -> bytes:
    return bytes.fromhex(SAMPLES[name]["first_frame"])


# COSMOS 정의 형식(NOS3 gsw/cosmos의 cmd_tlm/*.txt)을 줄인 것
COSMOS_TEXT = '''
COMMAND TO TO_ENABLE_OUTPUT <%= CosmosCfsConfig::PROCESSOR_ENDIAN %> "TO Enable Output Command"
  APPEND_PARAMETER CCSDS_STREAMID 16 UINT MIN_UINT16 MAX_UINT16 0x1880 "CCSDS Packet Identification"  BIG_ENDIAN
  APPEND_PARAMETER CCSDS_SEQUENCE 16 UINT MIN_UINT16 MAX_UINT16 0xC000 "CCSDS Packet Sequence Control" BIG_ENDIAN
  APPEND_PARAMETER CCSDS_LENGTH 16 UINT MIN_UINT16 MAX_UINT16 19 "CCSDS Packet Data Length" BIG_ENDIAN
  APPEND_PARAMETER CCSDS_FC 8  UINT MIN_UINT8 MAX_UINT8 2 "CCSDS Command Function Code"
  APPEND_PARAMETER CCSDS_CHECKSUM 8  UINT MIN_UINT8 MAX_UINT8 0 "CCSDS Command Checksum"
  APPEND_PARAMETER DEST_IP 128 STRING "radio-sim" "Destination IP"
  APPEND_PARAMETER DEST_PORT 16 UINT MIN_UINT16 MAX_UINT16 5011 "Destination Port"

COMMAND TO TO_RESUME_OUTPUT <%= CosmosCfsConfig::PROCESSOR_ENDIAN %> "TO Resume Output Command"
  APPEND_PARAMETER CCSDS_STREAMID 16 UINT MIN_UINT16 MAX_UINT16 0x1880 "CCSDS Packet Identification"  BIG_ENDIAN
  APPEND_PARAMETER CCSDS_SEQUENCE 16 UINT MIN_UINT16 MAX_UINT16 0xC000 "" BIG_ENDIAN
  APPEND_PARAMETER CCSDS_LENGTH 16 UINT MIN_UINT16 MAX_UINT16 1 "" BIG_ENDIAN
  APPEND_PARAMETER CCSDS_FC 8 UINT MIN_UINT8 MAX_UINT8 5 "CCSDS Command Function Code"
  APPEND_PARAMETER CCSDS_CHECKSUM 8 UINT MIN_UINT8 MAX_UINT8 0 ""

TELEMETRY NOVATEL_OEM615 NOVATEL_OEM615_DATA_TLM <%= CosmosCfsConfig::PROCESSOR_ENDIAN %> "NOVATEL_OEM615_Device_tlm_t"
  APPEND_ID_ITEM CCSDS_STREAMID 16 UINT 0x0871 "CCSDS Packet Identification" BIG_ENDIAN
  APPEND_ITEM CCSDS_SEQUENCE 16 UINT "CCSDS Packet Sequence Control" BIG_ENDIAN
  APPEND_ITEM CCSDS_LENGTH 16 UINT "CCSDS Packet Data Length" BIG_ENDIAN
  APPEND_ITEM CCSDS_SECONDS 32 UINT "" BIG_ENDIAN
  APPEND_ITEM CCSDS_SUBSECS 16 UINT "" BIG_ENDIAN
  APPEND_ITEM WEEKS 16 UINT "GPS weeks"   # 줄 끝 주석
    UNITS weeks w
  APPEND_ITEM SPARE 16 UINT ""
  APPEND_ITEM SECONDS_INTO_WEEK 32 UINT "Seconds into the week"
  APPEND_ITEM FRACTIONS 64 FLOAT "Fractions of a second"
  APPEND_ITEM ECEF_X 64 FLOAT "ECEF X"

TELEMETRY LC LC_HKPACKET LITTLE_ENDIAN "loop"
  APPEND_ID_ITEM CCSDS_STREAMID 16 UINT 0x08A7 "" BIG_ENDIAN
  APPEND_ITEM CCSDS_SEQUENCE 16 UINT "" BIG_ENDIAN
  APPEND_ITEM CCSDS_LENGTH 16 UINT "" BIG_ENDIAN
  APPEND_ITEM FIRST 8 UINT ""
  <% (0..3).each do |x| %>
    APPEND_ITEM WP_<%= x %> 2 UINT ""
  <% end %>
  APPEND_ITEM AFTER 8 UINT ""
'''


@pytest.fixture
def dictionary():
    d = nos3.Dictionary.from_texts([COSMOS_TEXT])
    nos3.set_dictionary(d)
    yield d
    nos3.set_dictionary(nos3.Dictionary())   # 다른 시험에 사전이 남지 않게


# ---------------------------------------------------------------- 우주 패킷·프레임

def test_command_packet_header():
    pkts = nos3.space_packets(payload("cmd_fc2"))
    assert len(pkts) == 1
    p = pkts[0]
    assert (p.kind, p.apid, p.mid, p.fc, p.length) == ("TC", 0x080, 0x1880, 2, 20)


def test_tc_frame_from_cryptolib():
    f = nos3.parse_tc_frame(payload("tc_frame"))
    assert f is not None
    assert (f.scid, f.vcid, f.bypass, f.length, f.spi) == (3, 0, True, 46, 1)
    assert len(f.iv) == nos3.SDLS_IV_LEN
    assert [(p.mid, p.fc) for p in f.packets] == [(0x1880, 2)]


def test_tm_frame_with_idle_fill():
    f = nos3.parse_tm_frame(payload("tm_frame"))
    assert f is not None
    assert (f.scid, f.vcid, f.mc_count, f.vc_count, f.spi) == (3, 1, 1, 0, 5)
    assert [(p.mid, p.seq, p.length) for p in f.packets] == [(0x0871, 1650, 84)]
    assert f.idle_bytes == 1676 and not f.truncated


def test_tm_frame_first_fragment_only():
    # 1790 B 프레임은 IP 조각으로 나뉜다. 첫 조각(1472 B)만으로도 텔레메트리 패킷은 보인다
    f = nos3.parse_tm_frame(payload("tm_frame")[:1472])
    assert [p.mid for p in f.packets] == [0x0871]
    assert f.truncated


def test_ot_sim_space_link_is_not_a_nos3_frame():
    # 같은 UDP 8010·8011을 OT 모의기(FEP ↔ 위성)도 쓴다. 그 CCSDS+JSON 패킷을 NOS3 프레임으로 잘못 보지 않는다
    tc = ot_sim.ccsds_pack(0x301, True, 7, {"cmd": "PING"})
    tm = ot_sim.ccsds_pack(0x302, False, 7, {"lat": 1.0})
    assert nos3.parse_tc_frame(tc) is None and nos3.parse_tm_frame(tc) is None
    assert nos3.parse_tc_frame(tm) is None and nos3.parse_tm_frame(tm) is None


# ---------------------------------------------------------------- COSMOS 사전

def test_dictionary_names_and_command_fields(dictionary):
    assert dictionary.tlm_name(0x0871) == "NOVATEL_OEM615 NOVATEL_OEM615_DATA_TLM"
    assert dictionary.cmd_name(0x1880, 2) == "TO TO_ENABLE_OUTPUT"
    assert dictionary.cmd_name(0x1880, 5) == "TO TO_RESUME_OUTPUT"
    fields = dict(dictionary.decode(dictionary.cmd[(0x1880, 2)], payload("cmd_fc2")))
    assert fields == {"DEST_IP": "radio-sim", "DEST_PORT": "5011"}   # 숫자는 cFS(x86) 리틀 엔디언


def test_dictionary_telemetry_fields(dictionary):
    data = payload("tlm_0871")
    fields = dict(dictionary.decode(dictionary.tlm[0x0871], data))
    assert set(fields) == {"WEEKS", "SPARE", "SECONDS_INTO_WEEK", "FRACTIONS", "ECEF_X"}
    assert fields["WEEKS"] == str(struct.unpack("<H", data[12:14])[0])
    assert "CCSDS_SEQUENCE" not in fields          # 머리 필드는 패킷 계층에서 따로 보인다


def test_dictionary_stops_at_erb_loop(dictionary):
    # ERB 반복(<% ... %>)이 있는 정의는 그 앞까지만 푼다(뒤 필드의 위치를 알 수 없다)
    names = [i.name for i in dictionary.tlm[0x08A7].items]
    assert names[-1] == "FIRST"


def test_unknown_ids_without_dictionary():
    d = nos3.Dictionary()
    assert d.tlm_name(0x0871) == "MID 0x0871"
    assert d.cmd_name(0x1880, 2) == "MID 0x1880 기능 2"


# ---------------------------------------------------------------- 웹 콘솔 해석기(dissect)와 함께

def test_dissect_command_to_cryptolib(dictionary):
    d = dissect.dissect(frame("cmd_fc2"))
    assert d["proto"] == "nos3"
    assert "TO_ENABLE_OUTPUT" in d["app"]
    assert d["nos3"]["kind"] == "cmd" and d["nos3"]["packets"][0]["name"] == "TO TO_ENABLE_OUTPUT"
    names = [layer["name"] for layer in d["layers"]]
    assert names[:3] == ["Ethernet II", "IPv4", "UDP"]
    assert any("DEST_IP" == k for layer in d["layers"] for k, _ in layer["fields"])


def test_dissect_tm_frame_summary_without_field_decoding(dictionary):
    d = dissect.dissect(frame("tm_frame"), detail=False)   # 패킷 목록용: 필드는 풀지 않는다
    assert d["proto"] == "nos3"
    assert d["nos3"]["kind"] == "tm_frame"
    assert d["nos3"]["frame"]["vc_count"] == 0 and d["nos3"]["frame"]["mc_count"] == 1
    assert d["nos3"]["packets"][0]["name"] == "NOVATEL_OEM615 NOVATEL_OEM615_DATA_TLM"
    assert not any(k == "ECEF_X" for layer in d["layers"] for k, _ in layer["fields"])


def test_dissect_telemetry_to_cosmos_with_fields(dictionary):
    d = dissect.dissect(frame("tlm_0871"))
    assert d["nos3"]["kind"] == "tlm"
    assert any(k == "ECEF_X" for layer in d["layers"] for k, _ in layer["fields"])


def test_dissect_later_ip_fragment_is_not_parsed_as_udp():
    first = frame("tm_frame")
    ip = bytearray(first[14:34])
    struct.pack_into("!H", ip, 6, (1472 + 8) // 8)        # 조각 오프셋만 바꾼 둘째 조각 머리
    second = first[:14] + bytes(ip) + b"\x00" * 40
    d = dissect.dissect(second)
    assert d["proto"] == "other" and d["frag_offset"] == 1480
    assert d["layers"][-1]["name"] == "IPv4 조각"


def test_dissect_ot_sim_space_link_stays_ccsds():
    tc = ot_sim.ccsds_pack(0x301, True, 7, {"cmd": "PING"})
    udp = struct.pack("!HHHH", 40000, 8010, 8 + len(tc), 0) + tc
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 9, 0, 64, 17, 0, bytes([10, 30, 10, 10]),
                     bytes([10, 30, 1, 10]))
    d = dissect.dissect(b"\x02" * 12 + b"\x08\x00" + ip + udp)
    assert d["proto"] == "ccsds"


# ---------------------------------------------------------------- 연계 구간 집계

HOPS = {"up": [{"flow": "C1", "site": "ctl", "label": "COSMOS → CryptoLib"},
               {"flow": "S3", "site": "gs", "label": "지상국 송신"},
               {"flow": "S3", "site": "sat", "label": "위성 수신"}],
        "down": [{"flow": "S4", "site": "sat", "label": "위성 송신"},
                 {"flow": "S4", "site": "gs", "label": "지상국 수신"},
                 {"flow": "C2", "site": "ctl", "label": "CryptoLib → COSMOS"}]}


def info(kind, packets, frame=None):
    return {"kind": kind, "packets": packets, "frame": frame or {}}


def test_link_monitor_counts_hops_rates_and_delivery():
    m = nos3.LinkMonitor(HOPS)
    cmd = {"mid": 0x1880, "fc": 2, "seq": 0, "name": "TO TO_ENABLE_OUTPUT", "kind": "TC", "params": "DEST_PORT=5011"}
    m.observe("C1", "ctl", info("cmd", [cmd]), t=10.0)
    m.observe("S3", "gs", info("tc_frame", [cmd]), t=10.1)
    assert m.snapshot()["commands"][0]["delivered"] is False
    m.observe("S3", "sat", info("tc_frame", [cmd]), t=10.2)
    snap = m.snapshot()
    assert [h["count"] for h in snap["up"]] == [1, 1, 1]
    assert snap["commands"][0]["delivered"] is True
    assert snap["commands"][0]["name"] == "TO TO_ENABLE_OUTPUT"


def test_link_monitor_telemetry_sequence_gaps_and_frame_loss():
    m = nos3.LinkMonitor(HOPS)
    tlm = {"mid": 0x0871, "fc": None, "name": "NOVATEL_OEM615 NOVATEL_OEM615_DATA_TLM", "kind": "TM"}
    for seq, t in [(100, 1.0), (101, 2.0), (104, 3.0)]:       # 102·103이 빠졌다
        m.observe("C2", "ctl", info("tlm", [dict(tlm, seq=seq)]), t=t)
    for mc, t in [(5, 1.0), (6, 2.0), (9, 3.0)]:              # 지상국 수신 프레임 7·8이 빠졌다(마스터 채널 수)
        m.observe("S4", "gs", info("tm_frame", [], {"vc_count": 0, "mc_count": mc}), t=t)
    m.observe("S4", "gs", info("tm_frame", [], {"vc_count": 0, "mc_count": 200}), t=4.0)   # 패스 사이 공백은 손실이 아니다
    for t in (1.0, 1.5, 2.0, 2.5, 3.0):
        m.observe("S4", "sat", info("tm_frame", [], {"vc_count": 0, "mc_count": 0}), t=t)
    snap = m.snapshot()
    row = snap["telemetry"][0]
    assert (row["mid"], row["count"], row["gaps"], row["last_seq"]) == ("0x0871", 3, 2, 104)
    assert snap["downlink"]["frame_gaps"] == 2
    down = {h["site"] + h["flow"]: h for h in snap["down"]}
    assert down["satS4"]["count"] == 5 and down["gsS4"]["count"] == 4
    assert snap["down"][1]["ratio"] == pytest.approx(4 / 5)   # 앞 구간 대비 지난 비율


def test_link_monitor_delivery_is_order_independent():
    # 관측점 pcap을 따로 읽으므로 위성 쪽 프레임을 명령보다 먼저 볼 수 있다. pcap 시각으로 맞춘다
    m = nos3.LinkMonitor(HOPS)
    enable = {"mid": 0x1880, "fc": 2, "seq": 0, "name": "TO TO_ENABLE_OUTPUT", "kind": "TC"}
    resume = dict(enable, fc=5, name="TO TO_RESUME_OUTPUT")
    m.observe("S3", "sat", info("tc_frame", [enable]), t=10.2)
    m.observe("C1", "ctl", info("cmd", [enable]), t=10.0)
    m.observe("C1", "ctl", info("cmd", [resume]), t=10.1)          # 이 명령은 위성에 닿지 않았다
    m.observe("C1", "ctl", info("cmd", [enable]), t=500.0)         # 한참 뒤 같은 명령: 앞의 도달로 치지 않는다
    delivered = [(c["name"], c["t"], c["delivered"]) for c in m.snapshot()["commands"]]
    assert delivered == [("TO TO_ENABLE_OUTPUT", 500.0, False), ("TO TO_RESUME_OUTPUT", 10.1, False),
                         ("TO TO_ENABLE_OUTPUT", 10.0, True)]


# ---------------------------------------------------------------- 운용자 경로(관제실 → COSMOS 중계)와 단계별 도달

OP_HOPS = {"up": [{"flow": "O7", "site": "sup", "label": "관제실 → COSMOS"}] + HOPS["up"], "down": HOPS["down"]}


def test_command_records_each_hop_reached_and_latency():
    m = nos3.LinkMonitor(OP_HOPS)
    noop = {"mid": 0x1880, "fc": 0, "seq": 0, "name": "TO TO_NOOP", "kind": "TC"}
    m.observe("O7", "sup", info("opcmd", [{"kind": "OPCMD", "name": "CFS_RADIO TO_NOOP"}]), t=9.8)
    m.observe("C1", "ctl", info("cmd", [noop]), t=10.0)
    m.observe("S3", "gs", info("tc_frame", [noop]), t=10.1)
    m.observe("S3", "sat", info("tc_frame", [noop]), t=10.25)
    c = m.snapshot()["commands"][0]
    assert c["via"] == "operator" and c["hops"] == [True, True, True, True]
    assert c["delivered"] is True and c["latency_ms"] == 450   # 관제실에서 보낸 때부터 위성이 받은 때까지
    assert [h["count"] for h in m.snapshot()["up"]] == [1, 1, 1, 1]


def test_management_path_command_and_stuck_operator_command():
    m = nos3.LinkMonitor(OP_HOPS)
    enable = {"mid": 0x1880, "fc": 2, "seq": 0, "name": "TO TO_ENABLE_OUTPUT", "kind": "TC"}
    m.observe("C1", "ctl", info("cmd", [enable]), t=20.0)                 # 관리 경로(docker exec)로 들어온 명령
    m.observe("O7", "sup", info("opcmd", [{"kind": "OPCMD", "name": "CFS_RADIO TO_NOOP"}]), t=40.0)   # COSMOS에서 멈춤
    rows = {c["name"]: c for c in m.snapshot()["commands"]}
    assert rows["TO TO_ENABLE_OUTPUT"]["via"] == "management" and rows["TO TO_ENABLE_OUTPUT"]["hops"] == [False, True, False, False]
    stuck = rows["CFS_RADIO TO_NOOP"]
    assert stuck["via"] == "operator" and stuck["hops"] == [True, False, False, False] and stuck["delivered"] is False
