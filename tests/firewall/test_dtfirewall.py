"""DtFirewall 단독 시험(Docker 없이 INET 안에서): 허용·차단·연결 추적·같은 구역 통과.

model/test/firewall의 시험망을 Cmdenv로 돌리고 스칼라와 차단 로그를 확인한다.
libdtwin.so와 INET 에뮬레이션 빌드가 없으면 건너뛴다.
"""
import re

import pytest

from toolchain import NO_DTWIN_BUILD, REPO, have_dtwin_build, read_sca_files, run_cmdenv, scalar_reader

TEST = REPO / "model" / "test" / "firewall"

pytestmark = pytest.mark.skipif(not have_dtwin_build(), reason=NO_DTWIN_BUILD)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("fw")
    run_cmdenv(TEST, f"--result-dir={out}", "--cmdenv-express-mode=true", timeout=300)
    scalar = scalar_reader(read_sca_files(out), "FirewallTest")
    return scalar, (out / "fw-drops.csv").read_text()


def test_allowed_tcp_passes_with_stateful_replies(run):
    scalar, _ = run
    assert scalar("hostB.app[0]", "packetReceived:sum(packetBytes)") == 100000  # a→b 80 전체 전달


def test_port_without_rule_is_blocked_and_logged(run):
    scalar, log = run
    assert scalar("hostB.app[1]", "packetReceived:sum(packetBytes)") == 0      # a→b 22
    assert re.search(r",a,b,\S+,\S+,6,\d+,22,허용 규칙 없음", log)


def test_new_connection_from_reply_side_is_blocked(run):
    scalar, log = run
    assert scalar("hostA.app[2]", "packetReceived:sum(packetBytes)") == 0      # b→a 8080
    assert re.search(r",b,a,\S+,\S+,6,\d+,8080,", log)


def test_allowed_ping_and_intra_zone(run):
    scalar, _ = run
    assert scalar("hostA.app[3]", "pingRxSeq:count") == 5                     # a→b ping 5/5
    assert scalar("hostA2.app[0]", "packetReceived:sum(packetBytes)") == 5000  # 같은 구역 a
    assert scalar("fw.acl", "intraZone") > 0
