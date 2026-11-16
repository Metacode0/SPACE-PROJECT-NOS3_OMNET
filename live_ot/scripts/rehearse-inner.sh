#!/usr/bin/env bash
# rehearse-userns.sh가 사용자·네트워크 네임스페이스 안에서 부르는 리허설 본체. 직접 부르지 않는다.
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
GEN="$LIVE_GEN"
SIM="$LIVE_ROOT/services/ot_sim.py"
WORK="$(mktemp -d)"

kill_tree() {  # 프로세스와 그 자식 전부
    local p
    for p in $(ps -o pid= --ppid "$1" 2>/dev/null); do
        kill_tree "$p"
    done
    kill "$1" 2>/dev/null || true
}
cleanup() {
    local j
    for j in $(jobs -p); do
        kill_tree "$j"
    done
    wait 2>/dev/null
    rm -rf "$WORK"
}
trap cleanup EXIT
ip link set lo up

# 실제 단말마다 네트워크 네임스페이스 하나(잠만 자는 프로세스가 붙들고 있다)
declare -A PID IP
while read -r n a; do
    unshare --net sleep 100000 &
    PID[$n]=$!
    IP[$n]=$a
done < <(endpoints)
sleep 0.5

# net-up.sh는 docker inspect … NAME으로 컨테이너 PID를 묻는다. 가짜 docker가 이름에 맞는 네임스페이스 PID를 답한다
mkdir -p "$WORK/bin"
{
    echo '#!/usr/bin/env bash'
    echo 'case "${@: -1}" in'
    for n in "${!PID[@]}"; do
        echo "  $n) echo ${PID[$n]};;"
    done
    echo '  *) echo 0;; esac'
} > "$WORK/bin/docker"
chmod +x "$WORK/bin/docker"
SUDO_USER=root PATH="$WORK/bin:$PATH" "$GEN/net-up.sh" | tail -1

# 업무 서비스 대신 쓰는 HTTP 자리표시 서버(443)
cat > "$WORK/placeholder_http.py" <<'PY'
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = f"placeholder {sys.argv[1]}".encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("0.0.0.0", 443), H).serve_forever()
PY

# 시나리오는 리허설 전용 폴더에 둔다(실제 실행 중인 컨테이너가 읽는 live_ot/runtime을 건드리지 않는다)
export LIVE_RUNTIME="$WORK/runtime"
in_ns() {  # 노드 네임스페이스에서 명령을 뒤로 띄운다. 기록: $WORK/노드.log
    local n="$1"; shift
    nsenter -t "${PID[$n]}" -n env NODE="$n" SCENARIO="$LIVE_RUNTIME/scenario.json" "$@" > "$WORK/$n.log" 2>&1 &
}
GS_IP="$(sotip jn-gs-rf.eth0)"
# 리허설은 시작할 때 이미 패스 중이게 한다(시나리오 시각 200 s = 앙각 약 18°, 670 s까지 보인다)
export LIVE_PASS_OFFSET="${LIVE_PASS_OFFSET:-200}"
mkdir -p "$LIVE_RUNTIME"
python3 "$LIVE_REPO/tools/space/space_scenario.py" runtime "$LIVE_ROOT/space.yaml" "$LIVE_RUNTIME/scenario.json" --offset "$LIVE_PASS_OFFSET" >/dev/null

# 역할과 환경 변수는 run.sh up과 같다
for n in "${!PID[@]}"; do
    case "$n" in
    workload-driver) ;;
    *-db) in_ns "$n" python3 -c 'import socket; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("0.0.0.0",5432)); s.listen(16)
while True: c,_=s.accept(); c.close()' ;;
    gn-egse) in_ns "$n" python3 "$SIM" egse ;;
    gn-tvac-plc) in_ns "$n" python3 "$SIM" plc ;;
    jn-fep) in_ns "$n" env SAT="${IP[jn-sat]}" python3 "$SIM" fep ;;
    jn-acu) in_ns "$n" env ANTENNA="$GS_IP:5201" python3 "$SIM" acu ;;
    jn-sat) in_ns "$n" env FEP="${IP[jn-fep]}" python3 "$SIM" sat ;;
    jn-gsw|jn-crypto|jn-nos3) ;;   # NOS3 경계 노드: 리허설에서는 프로세스를 두지 않는다(NOS3 흐름은 건너뛴다)
    gn-ccs) in_ns "$n" env EGSE="${IP[gn-egse]}" TEST_API="${IP[test-api]}" PERIOD=3 python3 "$SIM" ccs ;;
    gn-scada) in_ns "$n" env PLC="${IP[gn-tvac-plc]}" PERIOD=2 python3 "$SIM" scada ;;
    jn-mcs) in_ns "$n" env FEP="${IP[jn-fep]}" OPS_API="${IP[ops-api]}" PERIOD=3 python3 "$SIM" mcs ;;
    jn-fds) in_ns "$n" env ACU="${IP[jn-acu]}" PERIOD=1 python3 "$SIM" fds ;;
    *) in_ns "$n" python3 "$WORK/placeholder_http.py" "$n" ;;
    esac
done

# 시뮬레이션(Cmdenv)을 뒤로 띄우고 "Running simulation"이 찍힐 때까지 기다린다(최대 60 s)
rm -f "$LIVE_ROOT/results/LATEST"
LIVE_RUN_SUFFIX=-rehearsal "$LIVE_ROOT/scripts/run.sh" sim Cmdenv Run > "$WORK/sim-console.log" 2>&1 &
SIMP=$!
for i in $(seq 1 60); do
    RUN_DIR="$(cat "$LIVE_ROOT/results/LATEST" 2>/dev/null || true)"
    [[ "$RUN_DIR" == *-rehearsal && -f "$RUN_DIR/sim.log" ]] && grep -q "Running simulation" "$RUN_DIR/sim.log" && break
    if ! kill -0 $SIMP 2>/dev/null; then
        echo "시뮬레이션이 시작하지 못했다:"
        grep -v '^Warning' "$WORK/sim-console.log" | tail -15
        exit 1
    fi
    sleep 1
done
# L1 링 RSTP 수렴: migrateTime 3s + forwardDelay 6s × 2 = 15s. 그 전에는 링 포트가 프레임을 버린다
sleep 20
echo "리허설 실행: $RUN_DIR"

pids=()
for n in "${!PID[@]}"; do
    pids+=(--pid "$n=${PID[$n]}")
done
rc=0
python3 "$LIVE_ROOT/tools/flows.py" once --run-dir "$RUN_DIR" --mode netns "${pids[@]}" || rc=1
echo "--- OT 장비 로그(마지막 줄) ---"
for n in gn-ccs gn-scada jn-mcs jn-fds jn-fep jn-sat; do
    echo "$n: $(tail -1 "$WORK/$n.log" | cut -c1-150)"
done
mkdir -p "$RUN_DIR/devices" && cp "$WORK"/*.log "$RUN_DIR/devices/" 2>/dev/null || true   # 장비 로그 전체(AOS/LOS 등)
cp "$WORK/sim-console.log" "$RUN_DIR/console.log" 2>/dev/null || true
exit $rc
