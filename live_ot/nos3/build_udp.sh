#!/usr/bin/env bash
# NOS3 1.7.4는 CryptoLib↔radio-sim을 TCP로 빌드한다(STANDALONE_TCP=1, TCP_GROUND=1). 위성 링크는 패스 동안만 열리는데,
# TCP 방식은 시작할 때 접속하지 못하면 CryptoLib이 끝나 버린다. 원본 빌드는 그대로 두고, 같은 컴파일 옵션에서 이 두 값만 0으로
# 바꾼 사본 두 개를 live_ot/runtime/nos3/에 만든다:
#   standalone                     CryptoLib standalone(UDP). 원본 libcryptolib.so에 링크한다
#   lib/libgeneric_radio_sim.so    generic radio 모의기 플러그인(UDP)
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
CRYPTO_CMAKE="$NOS3_DIR/gsw/build/support/CMakeFiles/standalone.dir"               # CryptoLib standalone

# 원본과 같은 컴파일 명령에서 TCP 플래그만 0으로 바꾼다. 링크 명령은 출력 경로만 바꾼다
RADIO_CXX="c++ $(cmake_flag "$RADIO_CMAKE/flags.make" CXX_DEFINES | sed 's/-DTCP_GROUND=1/-DTCP_GROUND=0/') $(cmake_flag "$RADIO_CMAKE/flags.make" CXX_INCLUDES) $(cmake_flag "$RADIO_CMAKE/flags.make" CXX_FLAGS)"
RADIO_LINK="$(sed "s# -o libgeneric_radio_sim.so # -o $OUT/lib/libgeneric_radio_sim.so #; s#CMakeFiles/generic_radio_sim.dir/src/\([a-z0-9_]*\)\.cpp\.o#$OUT/obj/\1.o#g" "$RADIO_CMAKE/link.txt")"
CRYPTO_CC="cc $(cmake_flag "$CRYPTO_CMAKE/flags.make" C_DEFINES | sed 's/-DSTANDALONE_TCP=1/-DSTANDALONE_TCP=0/') $(cmake_flag "$CRYPTO_CMAKE/flags.make" C_INCLUDES) $(cmake_flag "$CRYPTO_CMAKE/flags.make" C_FLAGS)"
if ! grep -q "TCP_GROUND=0" <<<"$RADIO_CXX" || ! grep -q "STANDALONE_TCP=0" <<<"$CRYPTO_CC"; then
    echo "컴파일 옵션에서 TCP 플래그를 찾지 못했다" >&2
    exit 1
fi

cat > "$OUT/build.sh" <<SH
set -eu
cd $NOS3_DIR/sims/build/generic_radio
for s in generic_radio_hardware_model generic_radio_42_data_provider generic_radio_data_provider generic_radio_data_point; do
  $RADIO_CXX -c $NOS3_DIR/components/generic_radio/sim/src/\$s.cpp -o $OUT/obj/\$s.o
done
$RADIO_LINK
cd $NOS3_DIR/gsw/build/support
$CRYPTO_CC -c $NOS3_DIR/components/cryptolib/support/standalone/standalone.c -o $OUT/obj/standalone.o
cc -g $OUT/obj/standalone.o -o $OUT/standalone -Wl,-rpath,$NOS3_DIR/gsw/build/src $NOS3_DIR/gsw/build/src/libcryptolib.so -lpthread -lgcrypt
SH
docker run --rm -u "$(id -u):$(id -g)" -v "$NOS3_DIR:$NOS3_DIR:ro" -v "$OUT:$OUT" "$DBOX" bash "$OUT/build.sh"
ls -la "$OUT/standalone" "$OUT/lib/libgeneric_radio_sim.so"
