"""Behavioral guard tests; these are not live-network validation."""
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]

def test_guard_invalid_input_persistence_and_quarantine(tmp_path):
    src=ROOT/'live_ot/scenarios/defense/test_guard.c'
    binary=tmp_path/'guard-test'
    subprocess.run(['gcc','-std=c99','-Wall','-Wextra','-Werror',str(src),'-lm','-o',str(binary)],check=True)
    result=subprocess.run([str(binary)],check=True,capture_output=True,text=True)
    assert 'PASS:' in result.stdout
