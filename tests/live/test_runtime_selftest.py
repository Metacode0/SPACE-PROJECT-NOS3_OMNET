"""End-to-end receipt must match one run ID, one app action, and both captures."""
import struct
import sys
from pathlib import Path

import pytest
from scapy.all import Ether, IP, UDP, Raw, wrpcap

BENCH = Path(__file__).resolve().parents[2]/"live_ot/scenarios/star_tracker/runtime_selftest"
sys.path.insert(0,str(BENCH))
from execute import verify_wire


def frame(port, payload, stamp):
    packet = Ether()/IP()/UDP(dport=port)/Raw(load=payload)
    packet.time = stamp
    return packet


@pytest.mark.parametrize("fault", ["none", "duplicate_reply", "different_handler_id", "wrong_tm_length"])
def test_evidence_rejects_false_completion(tmp_path, fault):
    flight = tmp_path/"flight"
    flight.mkdir()
    token = bytes(range(16))
    request = b"STQ1"+token
    data = bytes(10)+b"STR1"+token
    response = struct.pack("!HHH",0x09fe,0xc000,len(data)-1)+data
    (flight/"obc-request.bin").write_bytes(request)
    (flight/"app-handled.bin").write_bytes(bytes(20) if fault == "different_handler_id" else request)
    if fault == "wrong_tm_length":
        response = response[:4]+bytes(2)+response[6:]
    (flight/"cfs-report.ccsds").write_bytes(response)
    ground = [frame(8010,request,1),frame(8011,response,4)]
    if fault == "duplicate_reply":
        ground.append(frame(8011,response,5))
    wrpcap(str(tmp_path/"ground.pcap"),ground)
    wrpcap(str(tmp_path/"obc.pcap"),[frame(8010,request,2),frame(8011,response,3)])
    if fault == "none":
        assert verify_wire(tmp_path,request)["ground_rx"] == 4000000
    else:
        with pytest.raises(ValueError):
            verify_wire(tmp_path,request)
