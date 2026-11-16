"""Qtenv 차단 표시 필터 시험: live_ot 설정의 detailsFilter가 방화벽 정책 차단만 고르는지 INET 클래스로 확인한다.

큐 넘침까지 그리면 텔레메트리가 몰릴 때 그림이 수천 개로 불어나 Qtenv가 실시간을 놓친다(2026-11-11).
시각화기는 Qtenv에서만 돌기 때문에, 패턴을 작은 C++ 프로그램으로 직접 맞춰 본다.
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from toolchain import INET, INET_LIB, OMNET, REPO

SRC = Path(__file__).with_name("drop_filter_check.cc")

pytestmark = pytest.mark.skipif(not (INET_LIB.exists() and shutil.which("clang++")),
                                reason="INET 빌드 또는 clang++ 없음")


@pytest.fixture(scope="module")
def checker(tmp_path_factory):
    exe = tmp_path_factory.mktemp("dropfilter") / "drop_filter_check"
    cmd = ["clang++", "-std=c++17", "-O0", "-DINET_IMPORT", f"-I{OMNET}/include", f"-I{INET}/src", str(SRC), "-o", str(exe),
           f"-L{OMNET}/lib", f"-L{INET}/src", "-lINET", "-loppsim", "-loppcommon",
           f"-Wl,-rpath,{OMNET}/lib:{INET}/src"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]

    def check(pattern: str) -> str:
        """패턴 하나를 맞춰 본 결과 줄("acl=… queue=…" 또는 "PARSE ERROR")"""
        return subprocess.run([str(exe), pattern], capture_output=True, text=True, timeout=30).stdout.strip()
    return check


def test_live_drop_filter_draws_only_firewall_drops(checker):
    ini = (REPO / "live_ot" / "simulations" / "omnetpp.ini").read_text(encoding="utf-8")
    m = re.search(r'^\*\.visualizer\.packetDropVisualizer\[0\]\.detailsFilter\s*=\s*"([^"]*)"', ini, re.M)
    assert m, "live_ot omnetpp.ini에 detailsFilter가 없다"
    assert checker(m.group(1)) == "acl=1 queue=0"


def test_exact_reason_name_does_not_match(checker):
    """값이 "-1 (OTHER_PACKET_DROP)" 꼴이라 이름만 쓰면 아무것도 고르지 못한다(처음 넣었던 패턴)."""
    assert checker("reason =~ OTHER_PACKET_DROP") == "acl=0 queue=0"
    assert checker("reason(OTHER_PACKET_DROP)") == "PARSE ERROR"
