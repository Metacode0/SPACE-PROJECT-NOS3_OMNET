#!/usr/bin/env bash
# Build a separately configured, reload-compatible generic_adcs research image.
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LIVE_ROOT="$(cd -- "$HERE/../../.." && pwd)"
NOS3_DIR="${NOS3_DIR:-/home/nos3/nos3}"
OUT="${1:-$LIVE_ROOT/results/adcs-update-artifacts}"
BUILD="${ADCS_UPDATE_BUILD_DIR:-$LIVE_ROOT/runtime/adcs-update-build}"
OUT="$(realpath -m "$OUT")"
BUILD="$(realpath -m "$BUILD")"
INSTALL="$BUILD/install"
DBOX="${NOS3_BUILD_IMAGE:-ivvitc/nos3-64:20251107}"

mkdir -p "$OUT" "$BUILD" "$INSTALL"

docker run --rm \
    -u "$(id -u):$(id -g)" \
    -v "$NOS3_DIR:$NOS3_DIR" \
    -v "$LIVE_ROOT:$LIVE_ROOT" \
    -v "$BUILD:$BUILD" \
    -v "$OUT:$OUT" \
    -w "$NOS3_DIR" \
    -e MISSIONCONFIG="../cfg/build/nos3" \
    -e CFS_APP_PATH="baseline_apps:apps/sbn/modules/protocol:../components:" \
    "$DBOX" bash -c '
        set -euo pipefail
        cmake -S "$1/fsw/cfe" -B "$2" \
            -DCMAKE_BUILD_TYPE=debug \
            -DCMAKE_INSTALL_PREFIX="$3" \
            -DMISSIONCONFIG="../cfg/build/nos3" \
            -DMISSION_DEFS="$1/cfg/build/nos3_defs" \
            -DCFS_APP_PATH="baseline_apps:apps/sbn/modules/protocol:../components:"
        arch="$2/amd64-nos3/default_cpu1"
        cmake -S "$1/fsw/cfe" -B "$arch" \
            -DGENERIC_ADCS_ST_Z_BIAS_DEG=30 \
            -DGENERIC_ADCS_UPDATE_VARIANT=st-z-bias-30-v2
        cmake --build "$arch" --target generic_adcs -j"$(nproc)"
        flags="$arch/apps/generic_adcs/fsw/cfs/CMakeFiles/generic_adcs.dir/flags.make"
        c_defines="$(sed -n "s/^C_DEFINES = //p" "$flags" | sed -E "s/ -DGENERIC_ADCS_UPDATE_VARIANT=[^ ]+//")"
        c_includes="$(sed -n "s/^C_INCLUDES = //p" "$flags")"
        gcc $c_defines $c_includes -Wall -Werror \
            "$4/probe_generic_adcs.c" -o "$2/probe_generic_adcs" \
            -Wl,--no-as-needed -ldl -lm
        "$2/probe_generic_adcs" \
            "$arch/apps/generic_adcs/fsw/cfs/generic_adcs.so" \
            "$1/fsw/build/exe/cpu1/cf/Inp_ADAC.txt" > "$5/component-probe.txt"
    ' _ "$NOS3_DIR" "$BUILD" "$INSTALL" "$HERE" "$OUT"

IMAGE="$(find "$BUILD" -path '*/generic_adcs/fsw/cfs/generic_adcs.so' -type f -print -quit)"
[[ -n "$IMAGE" && -f "$IMAGE" ]] || { echo "generic_adcs.so build output not found" >&2; exit 1; }

cp -f "$IMAGE" "$OUT/generic_adcs-v2.so"
cp -f "$NOS3_DIR/fsw/build/exe/cpu1/cf/generic_adcs.so" "$OUT/generic_adcs-baseline.so"
cp -f "$NOS3_DIR/components/generic_adcs/fsw/shared/generic_adcs_adac.c" "$OUT/generic_adcs_adac.c"
cp -f "$NOS3_DIR/components/generic_adcs/fsw/cfs/CMakeLists.txt" "$OUT/CMakeLists.txt"
printf '%s\n' 'GENERIC_ADCS_UPDATE_VARIANT=st-z-bias-30-v2' \
    'GENERIC_ADCS_ST_Z_BIAS_DEG=30' > "$OUT/candidate-config.txt"
sha256sum "$OUT/generic_adcs-baseline.so" "$OUT/generic_adcs-v2.so" > "$OUT/SHA256SUMS"

nm -D "$OUT/generic_adcs-v2.so" | grep ' ADCS_AppMain$' >/dev/null
grep -a -q 'st-z-bias-30-v2' "$OUT/generic_adcs-v2.so"
cmp -s "$OUT/generic_adcs-baseline.so" "$OUT/generic_adcs-v2.so" && {
    echo "candidate unexpectedly matches baseline" >&2
    exit 1
}

printf 'built: %s\nmanifest: %s\n' "$OUT/generic_adcs-v2.so" "$OUT/SHA256SUMS"
