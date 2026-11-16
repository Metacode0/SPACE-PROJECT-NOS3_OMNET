"""실시간 스케줄러 시험: 시뮬레이션이 벽시계보다 뒤처진 동안에도 TAP 프레임을 읽는가.

INET 4.5.4 RealTimeScheduler는 기다릴 시간이 있을 때만 외부 장치를 읽는다. 시뮬레이션이 뒤처지면
(Qtenv 일반 Run 모드, 부하 폭주) 외부 프레임을 하나도 읽지 않는다. dtwin::DtRealTimeScheduler는
뒤처진 동안 1 ms마다 읽는다. model/test/realtime의 폭주망으로 두 스케줄러를 비교한다.
사용자·네트워크 네임스페이스(unshare)를 쓰므로 sudo가 필요 없다.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from toolchain import have_dtwin_build

PROBE = Path(__file__).with_name("probe.py")
UNSHARE = ["unshare", "--user", "--map-root-user", "--net"]   # 사용자·네트워크 네임스페이스(sudo 없이 TAP을 만든다)


def can_unshare() -> bool:
    if shutil.which("unshare") is None:
        return False
    return subprocess.run(UNSHARE + ["true"], capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not (have_dtwin_build() and can_unshare()),
                                reason="libdtwin.so·INET 에뮬레이션 빌드·사용자 네임스페이스 중 하나가 없음")


def probe(config: str, tmp_path: Path) -> dict:
    p = subprocess.run(UNSHARE + [sys.executable, str(PROBE), config, str(tmp_path / config)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-1500:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_dt_scheduler_reads_tap_while_behind(tmp_path):
    r = probe("Dt", tmp_path)
    assert r["read"] >= 0.95 * r["sent"], r
    assert r["dt_line"].startswith("DtRealTimeScheduler: 뒤처진 동안"), r


def test_inet_scheduler_starves_tap_while_behind(tmp_path):
    """원본의 약점을 기록해 둔다. INET이 이 동작을 고치면 이 시험이 실패하고, 보강이 필요 없어졌다는 신호다."""
    r = probe("Inet", tmp_path)
    assert r["read"] < 0.5 * r["sent"], r
