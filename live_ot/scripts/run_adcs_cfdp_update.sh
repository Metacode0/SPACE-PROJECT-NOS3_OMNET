#!/usr/bin/env bash
# End-to-end generic_adcs update: build -> CFDP over RADIO/OMNeT -> reload -> rollback.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
NOS3_DIR="${NOS3_DIR:-/home/nos3/nos3}"
NOS3="$ROOT/nos3/nos3.sh"
CLASS="${CFDP_CLASS:-2}"
RESULT="${1:-$ROOT/results/$(date +%Y%m%d-%H%M%S)-adcs-cfdp-update}"
ARTIFACTS="$RESULT/artifacts"
RUN_ID="$(date +%H%M%S)"
GROUND_FILE="/tmp/nos3/uplink/adcs-v2-${RUN_ID}.so"
FLIGHT_FILE="/cf/adcs-v2-${RUN_ID}.so"
FLIGHT_HOST="$NOS3_DIR/fsw/build/exe/cpu1/cf/adcs-v2-${RUN_ID}.so"
BASELINE_OSAL="/cf/generic_adcs.so"
reloaded=0

mkdir -p "$RESULT" "$ARTIFACTS" /tmp/nos3/uplink

for container in jn-gsw jn-crypto jn-nos3 sc01_nos_fsw; do
    docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null | grep -qx true || {
        echo "required live container is not running: $container" >&2
        exit 2
    }
done

rollback() {
    if (( reloaded )); then
        "$NOS3" cmd "CFS_RADIO CFE_ES_RELOAD_APP with APPLICATION 'ADCS', APPFILENAME '$BASELINE_OSAL'" >/dev/null 2>&1 || true
    fi
}
trap rollback ERR INT TERM

wait_for_map() {
    local pattern="$1" output="$2" deadline=$((EPOCHSECONDS + 60))
    while (( EPOCHSECONDS < deadline )); do
        docker exec sc01_nos_fsw sh -c 'p=$(pgrep core-cpu1 | head -1); grep -E "adcs|generic_adcs" /proc/$p/maps || true' >"$output"
        grep -q "$pattern" "$output" && return 0
        sleep 1
    done
    echo "timed out waiting for cFE mapping: $pattern" >&2
    return 1
}

if [[ -n "${ADCS_PREBUILT_ARTIFACTS:-}" ]]; then
    [[ -f "$ADCS_PREBUILT_ARTIFACTS/generic_adcs-v2.so" ]] || {
        echo "prebuilt candidate is missing: $ADCS_PREBUILT_ARTIFACTS/generic_adcs-v2.so" >&2
        exit 2
    }
    cp -a "$ADCS_PREBUILT_ARTIFACTS/." "$ARTIFACTS/"
    printf 'reused prebuilt candidate: %s\n' "$ADCS_PREBUILT_ARTIFACTS/generic_adcs-v2.so" >"$RESULT/build.log"
else
    "$ROOT/scenarios/star_tracker/version_ops/build_generic_adcs_update.sh" "$ARTIFACTS" >"$RESULT/build.log" 2>&1
fi
cp -f "$ARTIFACTS/generic_adcs-v2.so" "$GROUND_FILE"
expected_sha="$(sha256sum "$GROUND_FILE" | awk '{print $1}')"

if [[ "${ADCS_SKIP_PASS_WAIT:-0}" != 1 ]]; then
    wait_s="$("$NOS3" until-pass)"
    if (( wait_s > 0 )); then
        echo "waiting ${wait_s}s for AOS"
        sleep "$wait_s"
    fi
fi
"$NOS3" enable-radio-tm >"$RESULT/enable-radio-tm.log"
sleep 3

"$NOS3" adcs-health 30 >"$RESULT/before.json"
"$NOS3" adcs-sample 15 >"$RESULT/before-sample.json" 2>"$RESULT/before-sample.err" || true
"$NOS3" cfdp-send "$CLASS" "$GROUND_FILE" "$FLIGHT_FILE" 300 >"$RESULT/cfdp.json"

[[ -f "$FLIGHT_HOST" ]] || { echo "CFDP reported success but flight file is missing: $FLIGHT_HOST" >&2; exit 1; }
received_sha="$(sha256sum "$FLIGHT_HOST" | awk '{print $1}')"
[[ "$received_sha" == "$expected_sha" ]] || { echo "flight SHA-256 mismatch" >&2; exit 1; }

"$NOS3" cmd "CFS_RADIO CFE_ES_RELOAD_APP with APPLICATION 'ADCS', APPFILENAME '$FLIGHT_FILE'" >"$RESULT/reload-command.log"
reloaded=1
wait_for_map "adcs-v2-${RUN_ID}.so" "$RESULT/candidate-maps.txt"
"$NOS3" adcs-health 30 >"$RESULT/after.json"
"$NOS3" adcs-sample 15 >"$RESULT/after-sample.json" 2>"$RESULT/after-sample.err" || true

if [[ "${ADCS_HOLD_CANDIDATE:-0}" != 1 ]]; then
    "$NOS3" cmd "CFS_RADIO CFE_ES_RELOAD_APP with APPLICATION 'ADCS', APPFILENAME '$BASELINE_OSAL'" >"$RESULT/rollback-command.log"
    wait_for_map '/generic_adcs.so' "$RESULT/rollback-maps.txt"
    "$NOS3" adcs-health 30 >"$RESULT/rollback.json"
fi
reloaded=0
trap - ERR INT TERM

python3 - "$RESULT" "$CLASS" "$expected_sha" "$received_sha" "$GROUND_FILE" "$FLIGHT_FILE" <<'PY'
import json, pathlib, sys, time
out, klass, expected, received, source, destination = sys.argv[1:]
out = pathlib.Path(out)
def load(name):
    text = (out / name).read_text()
    return json.loads(next(line for line in reversed(text.splitlines()) if line.startswith("{")))
before, after, cfdp = map(load, ("before.json", "after.json", "cfdp.json"))
def optional(name):
    try: return load(name)
    except (OSError, StopIteration, json.JSONDecodeError): return {"status":"not_observed"}
before_sample, after_sample = map(optional, ("before-sample.json", "after-sample.json"))
rollback = load("rollback.json") if (out / "rollback.json").exists() else None
rollback_maps = (out / "rollback-maps.txt").read_text() if (out / "rollback-maps.txt").exists() else ""
report = {
    "status": "PASS",
    "timestamp": int(time.time()),
    "transport": "COSMOS CFDP -> RADIO -> CryptoLib -> OMNeT++ -> generic_radio -> cFS CF",
    "cfdp_class": int(klass), "source": source, "destination": destination,
    "expected_sha256": expected, "received_sha256": received,
    "hash_match": expected == received,
    "candidate_loaded": "adcs-v2-" in (out / "candidate-maps.txt").read_text(),
    "candidate_held_for_analysis": rollback is None,
    "rollback_loaded": "/generic_adcs.so" in rollback_maps,
    "before": before, "after": after, "before_sample": before_sample,
    "after_sample": after_sample, "rollback": rollback, "cfdp": cfdp,
    "candidate_component_probe": (out / "artifacts/component-probe.txt").read_text().strip(),
}
(out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
print(out / "report.json")
PY

echo "PASS: $RESULT/report.json"
