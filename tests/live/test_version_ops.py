"""Regression checks for the reviewable and allowlisted cFS ADCS update."""
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO = Path(__file__).resolve().parents[2]
SCENARIO = REPO/"live_ot/scenarios/star_tracker/version_ops"
spec = importlib.util.spec_from_file_location("version_ops_execute", SCENARIO/"execute.py")
version_ops_execute = importlib.util.module_from_spec(spec)
spec.loader.exec_module(version_ops_execute)
decode_report = version_ops_execute.decode_report


def build(tmp_path):
    subprocess.run([sys.executable, SCENARIO/"build_release.py", Path.home()/"nos3", tmp_path], check=True)
    return json.loads((tmp_path/"component.json").read_text())


def test_before_after_sources_and_component_trigger(tmp_path):
    component = build(tmp_path)
    patch = (tmp_path/"release1-to-release2.patch").read_text()
    assert "SCENARIO_BIAS_DEG 0.0" in patch
    assert "SCENARIO_BIAS_DEG 30.0" in patch
    assert all(row["passed"] for release in component.values() for row in release["checks"])
    assert component["release1.so"]["checks"][1]["triggered"] is False
    assert component["release2.so"]["checks"][1]["triggered"] is True


def test_decoder_binds_release_session_and_declared_effect(tmp_path):
    component = build(tmp_path)
    session = bytes(range(16))
    layout = component["release2.so"]
    report = bytearray(layout["report_size"])
    report[:2] = (0x09FA).to_bytes(2, "big")
    report[4:6] = (len(report)-7).to_bytes(2, "big")
    header = layout["header_size"]
    report[header:header+4] = b"REL2"
    report[header+4:header+20] = session
    report[header+20:header+24] = (4).to_bytes(4, sys.byteorder)
    report[header+24] = 1
    import struct
    half = __import__("math").radians(15)
    struct.pack_into("=8d", report, layout["values_offset"], 0, 0, 0, 1,
                     0, 0, __import__("math").sin(half), __import__("math").cos(half))
    path = tmp_path/"report.ccsds"
    path.write_bytes(report)
    assert decode_report(path, component, 2, session)["delta_deg"] == pytest.approx(30)
    report[header+24] = 0
    path.write_bytes(report)
    with pytest.raises(ValueError, match="declared scenario"):
        decode_report(path, component, 2, session)


def test_allowlist_uses_exact_received_hash(tmp_path):
    component = build(tmp_path)
    approved = component["release2.so"]["sha256"]
    assert hashlib.sha256((tmp_path/"release2.so").read_bytes()).hexdigest() == approved
    changed = bytearray((tmp_path/"release2.so").read_bytes())
    changed[-1] ^= 1
    assert hashlib.sha256(changed).hexdigest() != approved


def test_real_generic_adcs_candidate_preserves_interface_and_cfdp_uses_radio():
    nos = Path.home() / "nos3"
    adcs = nos / "components/generic_adcs"
    cmake = (adcs / "fsw/cfs/CMakeLists.txt").read_text()
    source = (adcs / "fsw/shared/generic_adcs_adac.c").read_text()
    server = (nos / "gsw/cosmos/config/tools/cmd_tlm_server/cmd_tlm_server.txt").read_text()
    cf = (nos / "cfg/nos3_defs/tables/cf_def_config.c").read_text()
    assert 'GENERIC_ADCS_ST_Z_BIAS_DEG "0"' in cmake
    assert "void ADCS_AppMain(void)" in (adcs / "fsw/cfs/src/generic_adcs_app.c").read_text()
    assert "Generic_ADCS_UpdateVariant" in source
    radio = server.split("INTERFACE RADIO", 1)[1].split("INTERFACE_TARGET", 1)[0]
    assert all(item in radio for item in ("TARGET PDU_RX", "TARGET PDU_TX", "interfaces/cfdp_protocol"))
    assert "0x1FFD, /* input message id */" in cf
    assert "0x0FFD, /* output message id */" in cf


def test_real_generic_adcs_candidate_build_and_component_probe(tmp_path):
    image = "ivvitc/nos3-64:20251107"
    if subprocess.run(["docker", "image", "inspect", image], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode:
        pytest.skip(f"missing {image}")
    out = tmp_path / "artifacts"
    env = dict(os.environ, ADCS_UPDATE_BUILD_DIR=str(tmp_path / "build"))
    subprocess.run([SCENARIO / "build_generic_adcs_update.sh", out], check=True, env=env,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
    baseline, candidate = out / "generic_adcs-baseline.so", out / "generic_adcs-v2.so"
    assert hashlib.sha256(baseline.read_bytes()).digest() != hashlib.sha256(candidate.read_bytes()).digest()
    assert "qbn_xyzw=0.000000000000,0.000000000000,0.258819045103,0.965925826289 valid=1" \
           in (out / "component-probe.txt").read_text()
    symbols = subprocess.check_output(["nm", "-D", candidate], text=True)
    assert " ADCS_AppMain" in symbols and " Generic_ADCS_UpdateVariant" in symbols
