#!/usr/bin/env bash
# Build a reload-compatible ATTACK candidate without replacing the flight baseline.
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LIVE_ROOT="$(cd -- "$HERE/../.." && pwd)"
NOS3_DIR="${NOS3_DIR:-/home/nos3/nos3}"
OUT="${1:-$LIVE_ROOT/results/attack-update-artifacts}"
BUILD="${ATTACK_UPDATE_BUILD_DIR:-$LIVE_ROOT/runtime/attack-update-build}"
DBOX="${NOS3_BUILD_IMAGE:-ivvitc/nos3-64:20251107}"
OUT="$(realpath -m "$OUT")"
BUILD="$(realpath -m "$BUILD")"
mkdir -p "$OUT" "$BUILD"

docker run --rm \
    -u "$(id -u):$(id -g)" \
    -v "$NOS3_DIR:$NOS3_DIR" \
    -v "$LIVE_ROOT:$LIVE_ROOT" \
    -v "$BUILD:$BUILD" \
    -v "$OUT:$OUT" \
    -w "$NOS3_DIR" \
    "$DBOX" bash -c '
        set -euo pipefail
        cmake -S "$1/fsw/cfe" -B "$2" \
            -DCMAKE_BUILD_TYPE=MinSizeRel \
            -DMISSIONCONFIG="../cfg/build/nos3" \
            -DMISSION_DEFS="$1/cfg/build/nos3_defs" \
            -DCFS_APP_PATH="baseline_apps:apps/sbn/modules/protocol:../components:"
        arch="$2/amd64-nos3/default_cpu1"
        cmake --build "$arch" --target attack -j"$(nproc)"
    ' _ "$NOS3_DIR" "$BUILD"

IMAGE="$(find "$BUILD" -path '*/attack/fsw/cfs/attack.so' -type f -print -quit)"
[[ -n "$IMAGE" && -f "$IMAGE" ]] || { echo "attack.so build output not found" >&2; exit 1; }
BASELINE="$NOS3_DIR/fsw/build/exe/cpu1/cf/attack.so"
[[ -f "$BASELINE" ]] || { echo "flight baseline not found: $BASELINE" >&2; exit 1; }

cp -f "$IMAGE" "$OUT/attack-v2.so"
cp -f "$BASELINE" "$OUT/attack-baseline.so"
# The flight loader only needs dynamic symbols and relocation data.  Removing
# compiler debug sections keeps the CFDP transaction comfortably inside one
# contact window without changing the executable code.
strip --strip-unneeded "$OUT/attack-v2.so"
sha256sum "$OUT/attack-baseline.so" "$OUT/attack-v2.so" >"$OUT/SHA256SUMS"

nm -D "$OUT/attack-v2.so" | grep ' ATTACK_AppMain$' >/dev/null
grep -a -q 'telemetry-load-v2' "$OUT/attack-v2.so"
cmp -s "$OUT/attack-baseline.so" "$OUT/attack-v2.so" && {
    echo "candidate unexpectedly matches baseline" >&2
    exit 1
}

printf 'built: %s\nmanifest: %s\n' "$OUT/attack-v2.so" "$OUT/SHA256SUMS"
