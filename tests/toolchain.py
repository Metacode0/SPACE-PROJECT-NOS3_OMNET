"""시험이 쓰는 외부 설치 위치와, model/test 시험망을 Cmdenv로 돌리는 도우미.

설치 위치는 환경 변수로 바꿀 수 있고, 기본은 홈 폴더다(live_ot/scripts/env.sh와 같은 기본값).
"""
import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OMNET = Path(os.environ.get("LIVE_OMNET_ROOT", Path.home() / "omnetpp-6.0.3"))
INET = Path(os.environ.get("LIVE_INET_EMU", Path.home() / "inet-4.5.4-emu"))   # 에뮬레이션 기능을 켠 INET 빌드
NOS3 = Path(os.environ.get("NOS3_DIR", Path.home() / "nos3"))
KIT42 = Path(os.environ.get("NOS3_42_KIT", Path.home() / ".nos3" / "42" / "Kit"))   # 42 소스(시각·좌표 변환)

DTWIN_LIB = REPO / "model" / "src" / "libdtwin.so"
INET_LIB = INET / "src" / "libINET.so"
NO_DTWIN_BUILD = "libdtwin.so 또는 INET 에뮬레이션 빌드 없음"   # 건너뛸 때 보이는 이유


def have_dtwin_build() -> bool:
    """libdtwin.so와 INET 에뮬레이션 빌드가 모두 있는가. 없으면 INET 안에서 도는 시험을 건너뛴다."""
    return DTWIN_LIB.exists() and INET_LIB.exists()


def cmdenv_command(test_dir: Path, *args: str, exec_opp_run: bool = False) -> str:
    """test_dir의 omnetpp.ini를 Cmdenv로 돌리는 bash 명령줄. args는 그대로(따옴표가 필요하면 붙여서) 뒤에 붙인다.

    exec_opp_run이면 bash가 opp_run으로 바뀌어, 시그널(SIGTERM)이 시뮬레이션에 바로 간다.
    """
    exclusions = ";".join((INET / ".nedexclusions").read_text().split())
    opp_run = "exec opp_run" if exec_opp_run else "opp_run"
    return (f"source {OMNET}/setenv -q; source {INET}/setenv -q; "
            f"{opp_run} -u Cmdenv -l {INET}/src/INET -l {REPO}/model/src/dtwin "
            f"-n {REPO}/model/ned:{test_dir}:{INET}/src -x '{exclusions}' -f omnetpp.ini " + " ".join(args))


def run_cmdenv(test_dir: Path, *args: str, timeout: float) -> subprocess.CompletedProcess:
    """cmdenv_command를 test_dir에서 돌린다. 실패하면 출력 끝부분을 보이고 멈춘다."""
    p = subprocess.run(["bash", "-c", cmdenv_command(test_dir, *args)], cwd=test_dir,
                       capture_output=True, text=True, timeout=timeout)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    return p


def read_sca_files(result_dir: Path) -> str:
    """결과 폴더의 .sca 파일을 모두 이어 붙인 내용."""
    return "\n".join(f.read_text() for f in result_dir.glob("*.sca"))


def scalar_reader(sca_text: str, network: str):
    """sca 내용에서 스칼라 값을 찾는 함수 scalar(모듈, 이름)를 돌려준다. 모듈은 network 아래 경로이고, 없으면 None."""
    def scalar(module: str, name: str) -> float | None:
        m = re.search(rf"^scalar {re.escape(network)}\.{re.escape(module)} {re.escape(name)} (\S+)$", sca_text, re.M)
        return float(m.group(1)) if m else None
    return scalar
