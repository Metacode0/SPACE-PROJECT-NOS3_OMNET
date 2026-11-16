#!/usr/bin/env bash
# NOS3 원본 빌드는 그대로 두고, 같은 컴파일 옵션으로 고친 사본 세 개를 live_ot/runtime/nos3/에 만든다.
#   standalone                     CryptoLib standalone(UDP). 원본 libcryptolib.so에 링크한다
#   lib/libgeneric_radio_sim.so    generic radio 모의기 플러그인(UDP)
#   lib/libnos_time_driver.so      밀림 없는 NOS3 시각 구동기
# 왜: NOS3 1.7.4는 CryptoLib↔radio-sim을 TCP로 빌드한다(STANDALONE_TCP=1, TCP_GROUND=1). 위성 링크는 패스 동안만 열리는데,
# TCP 방식은 시작할 때 접속하지 못하면 CryptoLib이 끝나 버린다. 두 값만 0으로 바꾼다.
# 시각 구동기는 10 ms가 지나면 틱을 보내고 기준 시각을 '지금'으로 다시 잡는다(_then = _now). 그래서 틱마다 10 ms를 넘긴
# 몇 µs가 쌓여 NOS3 시계가 벽시계보다 느려진다(2026-11-16 측정: 36분에 0.78 s, 42 위치 차 6 km). 기준 시각을
# '예정 시각 + 간격'으로 잡게 고친다. 1초 넘게 뒤처지면(일시정지 뒤 등) 따라잡지 않고 지금으로 다시 맞춘다
# NOS3 이미지(ivvitc/nos3-64) 안에서 컴파일한다(1분 안쪽).
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../scripts/env.sh"
NOS3_DIR="${NOS3_DIR:-$HOME/nos3}"
OUT="$LIVE_RUNTIME/nos3"   # nos3.sh가 여기서 찾는다
DBOX="$(sed -n 's/^ *DBOX="\(.*\)"/\1/p' "$NOS3_DIR/scripts/env.sh" | head -1)"
mkdir -p "$OUT/lib" "$OUT/obj"

cmake_flag() {  # CMake flags.make의 값 하나: cmake_flag 파일 이름
    sed -n "s/^$2 = //p" "$1"
}
RADIO_CMAKE="$NOS3_DIR/sims/build/generic_radio/CMakeFiles/generic_radio_sim.dir"   # radio 모의기 플러그인
TIME_CMAKE="$NOS3_DIR/sims/build/nos_time_driver/CMakeFiles/nos_time_driver.dir"     # 시각 구동기 플러그인
CRYPTO_CMAKE="$NOS3_DIR/gsw/build/support/CMakeFiles/standalone.dir"               # CryptoLib standalone

# 원본과 같은 컴파일 명령에서 TCP 플래그만 0으로 바꾼다. 링크 명령은 출력 경로만 바꾼다
RADIO_CXX="c++ $(cmake_flag "$RADIO_CMAKE/flags.make" CXX_DEFINES | sed 's/-DTCP_GROUND=1/-DTCP_GROUND=0/') $(cmake_flag "$RADIO_CMAKE/flags.make" CXX_INCLUDES) $(cmake_flag "$RADIO_CMAKE/flags.make" CXX_FLAGS)"
RADIO_LINK="$(sed "s# -o libgeneric_radio_sim.so # -o $OUT/lib/libgeneric_radio_sim.so #; s#CMakeFiles/generic_radio_sim.dir/src/\([a-z0-9_]*\)\.cpp\.o#$OUT/obj/\1.o#g" "$RADIO_CMAKE/link.txt")"
CRYPTO_CC="cc $(cmake_flag "$CRYPTO_CMAKE/flags.make" C_DEFINES | sed 's/-DSTANDALONE_TCP=1/-DSTANDALONE_TCP=0/') $(cmake_flag "$CRYPTO_CMAKE/flags.make" C_INCLUDES) $(cmake_flag "$CRYPTO_CMAKE/flags.make" C_FLAGS)"
if ! grep -q "TCP_GROUND=0" <<<"$RADIO_CXX" || ! grep -q "STANDALONE_TCP=0" <<<"$CRYPTO_CC"; then
    echo "컴파일 옵션에서 TCP 플래그를 찾지 못했다" >&2
    exit 1
fi
TIME_CXX="c++ $(cmake_flag "$TIME_CMAKE/flags.make" CXX_DEFINES) $(cmake_flag "$TIME_CMAKE/flags.make" CXX_INCLUDES) $(cmake_flag "$TIME_CMAKE/flags.make" CXX_FLAGS)"
TIME_LINK="$(sed "s# -o libnos_time_driver.so # -o $OUT/lib/libnos_time_driver.so #; s#CMakeFiles/nos_time_driver.dir/src/time_driver.cpp.o#$OUT/obj/time_driver.o#" "$TIME_CMAKE/link.txt")"

# 시각 구동기 소스 사본에서 틱 기준 시각을 고친다(원본 줄을 못 찾으면 멈춘다)
mkdir -p "$OUT/src"
python3 - "$NOS3_DIR/sims/nos_time_driver/src/time_driver.cpp" "$OUT/src/time_driver.cpp" <<'PY'
import re, sys
src = open(sys.argv[1], encoding="utf-8").read()
fixed, n = re.subn(r"(int64_t ticks_per_second = 1000000/_real_microseconds_per_tick;\s*\n(\s*))_then = _now;",
                   lambda m: m.group(1) + "/* dtwin: 다음 틱은 이번 틱의 예정 시각 + 간격(밀림이 쌓이지 않는다) */\n"
                   + m.group(2) + "_then.tv_usec += _real_microseconds_per_tick;\n"
                   + m.group(2) + "while (_then.tv_usec >= 1000000) { _then.tv_usec -= 1000000; _then.tv_sec++; }\n"
                   + m.group(2) + "if (time_diff() > 1000000.0) _then = _now;   /* 1 s 넘게 뒤처지면 다시 맞춘다 */", src)
if n != 1:
    sys.exit("시각 구동기 소스에서 고칠 줄(_then = _now)을 찾지 못했다")
open(sys.argv[2], "w", encoding="utf-8").write(fixed)
PY

cat > "$OUT/build.sh" <<SH
set -eu
cd $NOS3_DIR/sims/build/generic_radio
for s in generic_radio_hardware_model generic_radio_42_data_provider generic_radio_data_provider generic_radio_data_point; do
  $RADIO_CXX -c $NOS3_DIR/components/generic_radio/sim/src/\$s.cpp -o $OUT/obj/\$s.o
done
$RADIO_LINK
cd $NOS3_DIR/sims/build/nos_time_driver
$TIME_CXX -c $OUT/src/time_driver.cpp -o $OUT/obj/time_driver.o
$TIME_LINK
cd $NOS3_DIR/gsw/build/support
$CRYPTO_CC -c $NOS3_DIR/components/cryptolib/support/standalone/standalone.c -o $OUT/obj/standalone.o
cc -g $OUT/obj/standalone.o -o $OUT/standalone -Wl,-rpath,$NOS3_DIR/gsw/build/src $NOS3_DIR/gsw/build/src/libcryptolib.so -lpthread -lgcrypt
SH
docker run --rm -u "$(id -u):$(id -g)" -v "$NOS3_DIR:$NOS3_DIR:ro" -v "$OUT:$OUT" "$DBOX" bash "$OUT/build.sh"
ls -la "$OUT/standalone" "$OUT/lib/libgeneric_radio_sim.so" "$OUT/lib/libnos_time_driver.so"
