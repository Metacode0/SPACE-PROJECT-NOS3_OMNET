"""Static and build regressions for the isolated ATTACK telemetry-delay scenario."""
from pathlib import Path
import hashlib
import os
import subprocess

import yaml


REPO = Path(__file__).resolve().parents[2]
NOS3 = Path.home() / "nos3"
SCENARIO = REPO / "live_ot/scenarios/telemetry_delay"


def test_delay_scenario_isolates_burst_from_antenna_and_los():
    config = yaml.safe_load((REPO / "live_ot/scenarios/nos3_tm_delay.yaml").read_text())
    text = str(config).lower()
    assert "antenna" not in text
    assert "bias" not in text
    assert "los" not in text
    bursts = config["experiment"]["bursts"]
    assert bursts == sorted(set(bursts))
    assert all(1 <= value <= 1000 for value in bursts)


def test_attack_load_is_commanded_in_band_and_bounded():
    source = (NOS3 / "components/attack/fsw/cfs/src/attack_app.c").read_text()
    messages = (NOS3 / "components/attack/fsw/cfs/src/attack_msg.h").read_text()
    cosmos = (NOS3 / "components/attack/gsw/ATTACK/cmd_tlm/ATTACK_CMD.txt").read_text()
    telemetry = (NOS3 / "components/attack/gsw/ATTACK/cmd_tlm/ATTACK_TLM.txt").read_text()
    assert "ATTACK_SET_LOAD_CC" in source and "ATTACK_STOP_LOAD_CC" in source
    assert "ATTACK_HK_FLOOD_MAX_BURST" in source
    assert "CFE_SB_POLL" in source
    assert "nanosleep" in source and "10000000ULL" in source
    assert "ATTACK_SetLoad_cmd_t" in messages
    assert "ATTACK_SET_LOAD_CC" in cosmos and "ATTACK_STOP_LOAD_CC" in cosmos
    assert "CCSDS_STREAMID       16 UINT 0x09F0" in telemetry
    assert "CCSDS_STREAMID       16 UINT 0x09F1" in telemetry
    assert "/tmp/spychain" not in source
    assert "mkfifo(" not in source


def test_runner_uses_cfdp_radio_measurement_and_rollback_without_bias():
    runner = (REPO / "live_ot/scripts/run_nos3_tm_delay.sh").read_text()
    assert "cfdp-send" in runner
    assert "camera-probe" in runner
    assert "attack-load" in runner and "attack-stop" in runner
    assert "baseline-stop-command.log" in runner
    assert "candidate-start-command.log" in runner
    assert "CFE_ES_RELOAD_APP" not in runner
    assert "CFE_ES_START_APP" in runner and "SLOT_APP" in runner
    assert "docker restart sc01_nos_fsw" in runner
    assert "candidate-stop-command.log" not in runner
    assert "attack-v2-" in runner and "'/attack.so'" in runner
    assert "ot_sim.py bias" not in runner
    assert "spychain" not in runner


def test_attack_candidate_build_preserves_entrypoint(tmp_path):
    image = "ivvitc/nos3-64:20251107"
    if subprocess.run(["docker", "image", "inspect", image], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode:
        return
    out = tmp_path / "artifacts"
    env = dict(os.environ, ATTACK_UPDATE_BUILD_DIR=str(tmp_path / "build"))
    subprocess.run([SCENARIO / "build_attack_update.sh", out], check=True, env=env,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
    baseline, candidate = out / "attack-baseline.so", out / "attack-v2.so"
    assert hashlib.sha256(baseline.read_bytes()).digest() != hashlib.sha256(candidate.read_bytes()).digest()
    symbols = subprocess.check_output(["nm", "-D", candidate], text=True)
    assert " ATTACK_AppMain" in symbols and " ATTACK_UpdateVariant" in symbols
    assert b"telemetry-load-v2" in candidate.read_bytes()
