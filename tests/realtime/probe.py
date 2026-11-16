"""사용자·네트워크 네임스페이스 안에서 실행한다: unshare --user --map-root-user --net python3 probe.py CONFIG RESULTDIR

RtStarve를 Cmdenv로 띄우고, TAP(dtrt0)의 커널 쪽에서 프레임 NUM_FRAMES개를 보낸 뒤
INET이 실제로 읽어 간 수(TAP의 tx_packets: 사용자 공간이 read()한 프레임 수)를 JSON으로 출력한다.
"""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # 시험 밖에서 따로 실행되는 스크립트다(pytest conftest가 없다)
from toolchain import REPO, cmdenv_command  # noqa: E402

TEST = REPO / "model" / "test" / "realtime"
TAP = "dtrt0"              # omnetpp.ini의 *.ep.eth[0].device
NUM_FRAMES = 200
FRAME_INTERVAL = 0.01      # s, 보내는 프레임 사이 간격
TAP_WAIT_STEP = 0.05       # s, TAP이 생겼는지 확인하는 간격
TAP_WAIT_TRIES = 400       # 확인 횟수(최대 20 s)


def tx_read() -> int | None:
    """TAP의 tx 패킷 수 = 사용자 공간(INET)이 read()로 가져간 프레임 수. 장치가 없으면 None."""
    p = subprocess.run(["ip", "-j", "-s", "link", "show", "dev", TAP], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    return json.loads(p.stdout)[0]["stats64"]["tx"]["packets"]


def main() -> int:
    config, out = sys.argv[1], sys.argv[2]
    subprocess.run(["ip", "link", "set", "lo", "up"], check=True)
    cmd = cmdenv_command(TEST, "-c", config, f"--result-dir={out}", "--cmdenv-express-mode=true", exec_opp_run=True)
    Path(out).mkdir(parents=True, exist_ok=True)
    log_path = Path(out) / "sim.log"
    with log_path.open("w") as log_fh:
        sim = subprocess.Popen(["bash", "-c", cmd], cwd=TEST, stdout=log_fh, stderr=subprocess.STDOUT)
    # 새 네트워크 네임스페이스에서도 /sys/class/net은 바깥(호스트) 것을 보여 주므로 ip 명령으로 확인한다
    for _ in range(TAP_WAIT_TRIES):                    # NED 읽기와 초기화가 끝나야 TAP이 생긴다(수 초)
        if tx_read() is not None:
            break
        time.sleep(TAP_WAIT_STEP)
    else:
        sim.kill()
        print(json.dumps({"error": "TAP이 생기지 않았다", "log": log_path.read_text()[-1500:]}, ensure_ascii=False))
        return 1
    Path(f"/proc/sys/net/ipv6/conf/{TAP}/disable_ipv6").write_text("1")  # 커널이 스스로 보내는 IPv6 ND를 막는다
    subprocess.run(["ip", "link", "set", TAP, "up"], check=True)
    time.sleep(1.0)                                    # 폭주가 시작되어 시뮬레이션이 뒤처진 뒤에 보낸다
    read0 = tx_read()
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW)
    s.bind((TAP, 0))
    # 브로드캐스트 목적지, 로컬 MAC 출발지, 실험용 EtherType 0x88B5. 본문은 이더넷 최소 길이(46 B)로 채운다
    frame = bytes.fromhex("ffffffffffff" "02000a000099" "88b5") + b"dtwin-starve-probe".ljust(46, b".")
    for _ in range(NUM_FRAMES):
        s.send(frame)
        time.sleep(FRAME_INTERVAL)
    time.sleep(1.0)
    read = tx_read() - read0
    sim.terminate()                                    # Cmdenv는 SIGTERM에서도 finish·endRun을 부른다
    sim.wait(timeout=30)
    log = log_path.read_text()
    print(json.dumps({"config": config, "sent": NUM_FRAMES, "read": read,
                      "dt_line": next((line for line in log.splitlines() if line.startswith("DtRealTimeScheduler")), "")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
