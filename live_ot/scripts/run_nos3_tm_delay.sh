#!/usr/bin/env bash
# ATTACK update and telemetry queue-delay experiment over the real RADIO/OMNeT path.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
NOS3_DIR="${NOS3_DIR:-/home/nos3/nos3}"
NOS3="$ROOT/nos3/nos3.sh"
RESULT="${1:-$ROOT/results/$(date +%Y%m%d-%H%M%S)-tm-delay}"
CFG="${2:-$ROOT/scenarios/nos3_tm_delay.yaml}"
ARTIFACTS="$RESULT/artifacts"
MEASURE="$RESULT/measurements"
RUN_ID="$(date +%H%M%S)"
GROUND_FILE="/tmp/nos3/uplink/attack-v2-${RUN_ID}.so"
FLIGHT_FILE="/cf/attack-v2-${RUN_ID}.so"
FLIGHT_HOST="$NOS3_DIR/fsw/build/exe/cpu1/cf/attack-v2-${RUN_ID}.so"
load_running=0
slot_swapped=0

readarray -t C < <(python3 - "$CFG" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1]))
for value in (
    d["cfdp"]["class"], d["cfdp"]["timeout_s"],
    d["experiment"]["interval_ticks"], " ".join(map(str, d["experiment"]["bursts"])),
    d["experiment"]["samples_per_condition"], d["experiment"]["probe_timeout_s"],
    d["experiment"]["settle_s"], d["experiment"]["recovery_s"],
    d["module"]["app_name"], d["module"]["baseline_filename"],
    d["module"]["slot_provider"]["app_name"], d["module"]["slot_provider"]["entry_point"],
    d["module"]["slot_provider"]["filename"], d["module"]["slot_provider"]["stack_size"],
    d["module"]["slot_provider"]["priority"],
): print(value)
PY
)
CLASS=${C[0]}; CFDP_TIMEOUT=${C[1]}; INTERVAL=${C[2]}; read -ra BURSTS <<<"${C[3]}"
SAMPLES=${C[4]}; PROBE_TIMEOUT=${C[5]}; SETTLE=${C[6]}; RECOVERY=${C[7]}
APP=${C[8]}; BASELINE=${C[9]}
SLOT_APP=${C[10]}; SLOT_ENTRY=${C[11]}; SLOT_FILE=${C[12]}; SLOT_STACK=${C[13]}; SLOT_PRIORITY=${C[14]}

mkdir -p "$RESULT" "$ARTIFACTS" "$MEASURE" /tmp/nos3/uplink

for container in jn-gsw jn-crypto jn-nos3 sc01_nos_fsw; do
    docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null | grep -qx true || {
        echo "required live container is not running: $container" >&2
        exit 2
    }
done

cleanup() {
    if (( load_running )); then
        "$NOS3" attack-stop 5 >/dev/null 2>&1 || true
        sleep 5
    fi
    if (( slot_swapped )); then
        # NOS3/cFE can segfault while dlclose() unloads an uplinked module.
        # A flight-computer restart is the deterministic rollback: the startup
        # table loads the untouched SAMPLE baseline and drops the temporary TO
        # route and candidate mapping.
        docker restart sc01_nos_fsw >/dev/null 2>&1 || true
    fi
}
trap cleanup ERR INT TERM

wait_for_map() {
    local pattern="$1" output="$2" deadline=$((EPOCHSECONDS + 60))
    while (( EPOCHSECONDS < deadline )); do
        docker exec sc01_nos_fsw sh -c 'p=$(pgrep core-cpu1 | head -1); grep -E "attack|sample" /proc/$p/maps || true' >"$output"
        grep -q "$pattern" "$output" && return 0
        sleep 1
    done
    echo "timed out waiting for cFE mapping: $pattern" >&2
    return 1
}

wait_for_unmap() {
    local pattern="$1" output="$2" deadline=$((EPOCHSECONDS + 60))
    while (( EPOCHSECONDS < deadline )); do
        docker exec sc01_nos_fsw sh -c 'p=$(pgrep core-cpu1 | head -1); grep -E "attack|sample" /proc/$p/maps || true' >"$output"
        ! grep -q "$pattern" "$output" && return 0
        sleep 1
    done
    echo "timed out waiting for cFE unmap: $pattern" >&2
    return 1
}

event_count() {
    docker logs sc01_nos_fsw 2>&1 | grep -cF "$1" || true
}

wait_for_event() {
    local text="$1" before="$2" deadline=$((EPOCHSECONDS + 30))
    while (( EPOCHSECONDS < deadline )); do
        (( $(event_count "$text") > before )) && return 0
        sleep 1
    done
    echo "timed out waiting for cFS event: $text" >&2
    return 1
}

probe_condition() {
    local label="$1" burst="$2" i file
    for i in $(seq 1 "$SAMPLES"); do
        file="$MEASURE/${label}-${i}.json"
        if ! "$NOS3" camera-probe "$PROBE_TIMEOUT" >"$file" 2>"$file.err"; then
            python3 - "$label" "$burst" "$file.err" >"$file" <<'PY'
import json, pathlib, sys
print(json.dumps({"status":"timeout", "condition":sys.argv[1], "burst":int(sys.argv[2]),
                  "error":pathlib.Path(sys.argv[3]).read_text().strip()}))
PY
        fi
    done
}

"$ROOT/scenarios/telemetry_delay/build_attack_update.sh" "$ARTIFACTS" >"$RESULT/build.log" 2>&1
cp -f "$ARTIFACTS/attack-v2.so" "$GROUND_FILE"
expected_sha="$(sha256sum "$GROUND_FILE" | awk '{print $1}')"

if [[ "${TM_DELAY_SKIP_PASS_WAIT:-0}" == 1 ]]; then
    echo "AOS pre-verified; skipping predicted pass wait"
else
    wait_s="$("$NOS3" until-pass)"
    if (( wait_s > 0 )); then echo "waiting ${wait_s}s for AOS"; sleep "$wait_s"; fi
fi
"$NOS3" enable-radio-tm >"$RESULT/enable-radio-tm.log"
sleep 3

"$NOS3" cfdp-send "$CLASS" "$GROUND_FILE" "$FLIGHT_FILE" "$CFDP_TIMEOUT" >"$RESULT/cfdp.json"
[[ -f "$FLIGHT_HOST" ]] || { echo "flight file missing after CFDP: $FLIGHT_HOST" >&2; exit 1; }
received_sha="$(sha256sum "$FLIGHT_HOST" | awk '{print $1}')"
[[ "$received_sha" == "$expected_sha" ]] || { echo "flight SHA-256 mismatch" >&2; exit 1; }

# The current 32-slot cFE image reaches its limit before the ATTACK startup line.
# Temporarily replace SAMPLE and establish the real baseline ATTACK.  This cFE
# image crashes when a dynamically reloaded module is later unloaded, so use
# the supported controlled stop/start deployment path for the candidate.
"$NOS3" cmd "CFS_RADIO CFE_ES_STOP_APP with APPLICATION '$SLOT_APP'" >"$RESULT/slot-stop-command.log"
sleep 3
"$NOS3" cmd "CFS_RADIO CFE_ES_START_APP with APPLICATION '$APP', APPENTRYPOINT 'ATTACK_AppMain', APPFILENAME '$BASELINE', STACKSIZE 32768, EXCEPTIONACTION 0, PRIORITY 91" >"$RESULT/baseline-start-command.log"
slot_swapped=1
wait_for_map '/attack.so' "$RESULT/baseline-maps.txt"
sleep 7

"$NOS3" cmd "CFS_RADIO CFE_ES_STOP_APP with APPLICATION '$APP'" >"$RESULT/baseline-stop-command.log"
wait_for_unmap '/attack.so' "$RESULT/baseline-stopped-maps.txt"

# Register the update app's radio-safe HK MID (0x09F0) before its startup
# state announcement.  The stock table still contains the template's invalid
# 0x0A11 row; a later full table build can make this dynamic entry permanent.
"$NOS3" cmd "CFS_RADIO TO_REMOVE_TBL_ENTRY with MSGID 2544" >"$RESULT/to-route-remove-command.log" || true
sleep 2
"$NOS3" cmd "CFS_RADIO TO_ADD_TBL_ENTRY with MSGID 2544, PRIORITY 0, RELIABILITY 0, MSGLIMIT 32, ROUTEMASK 65535, PADDING 0, GROUPDATA 33554433, FLAG 0, STATE 1" >"$RESULT/to-route-add-command.log"
sleep 2

"$NOS3" cmd "CFS_RADIO CFE_ES_START_APP with APPLICATION '$APP', APPENTRYPOINT 'ATTACK_AppMain', APPFILENAME '$FLIGHT_FILE', STACKSIZE 32768, EXCEPTIONACTION 0, PRIORITY 91" >"$RESULT/candidate-start-command.log"
wait_for_map "attack-v2-${RUN_ID}.so" "$RESULT/candidate-maps.txt"
"$NOS3" attack-state 30 >"$RESULT/candidate-state.json"

probe_condition baseline 0

for burst in "${BURSTS[@]}"; do
    start_events="$(event_count 'ATTACK: telemetry load started')"
    load_running=1
    "$NOS3" attack-load "$INTERVAL" "$burst" 30 >"$MEASURE/burst-${burst}-start.json"
    wait_for_event 'ATTACK: telemetry load started' "$start_events"
    sleep "$SETTLE"
    probe_condition "burst-${burst}" "$burst"
    stop_events="$(event_count 'ATTACK: telemetry load stopped')"
    "$NOS3" attack-stop 30 >"$MEASURE/burst-${burst}-stop-command.json"
    wait_for_event 'ATTACK: telemetry load stopped' "$stop_events"
    # Command submission is not a state acknowledgement. Obtain an actual HK
    # after the onboard stop event; missing evidence must fail the procedure.
    "$NOS3" attack-state 30 >"$MEASURE/burst-${burst}-stop.json"
    python3 - "$MEASURE/burst-${burst}-stop.json" <<'PY'
import json, sys
state = json.loads(next(s for s in reversed(open(sys.argv[1]).read().splitlines()) if s.startswith('{')))
if state.get('status') != 'stopped':
    raise SystemExit('ATTACK stop not confirmed by housekeeping')
PY
    load_running=0
    sleep 1
done

sleep "$RECOVERY"
probe_condition recovery 0

# Do not issue CFE_ES_STOP_APP for the CFDP-loaded candidate.  On this NOS3
# image that dynamic-library unload path reproducibly exits core-cpu1 with 139.
# Restarting cFS performs the same rollback without touching /cf/attack.so.
printf 'docker restart sc01_nos_fsw\n' >"$RESULT/runtime-restart.log"
docker restart sc01_nos_fsw >/dev/null
wait_for_map '/sample.so' "$RESULT/slot-restored-maps.txt"
cp "$RESULT/slot-restored-maps.txt" "$RESULT/candidate-stopped-maps.txt"
slot_swapped=0
trap - ERR INT TERM

python3 - "$RESULT" "$CFG" "$CLASS" "$expected_sha" "$received_sha" "$GROUND_FILE" "$FLIGHT_FILE" <<'PY'
import json, pathlib, statistics, sys, time, yaml
out, cfg_path, klass, expected, received, source, destination = sys.argv[1:]
out = pathlib.Path(out); cfg = yaml.safe_load(open(cfg_path)); mdir = out / "measurements"
def load(path):
    lines = path.read_text().splitlines()
    return json.loads(next(x for x in reversed(lines) if x.startswith("{")))
conditions = []
ordered = [("baseline", 0)] + [(f"burst-{b}", b) for b in cfg["experiment"]["bursts"]] + [("recovery", 0)]
for name, burst in ordered:
    rows = [load(p) for p in sorted(mdir.glob(name + "-[0-9]*.json"))]
    ok = [r["latency_ms"] for r in rows if r.get("status") == "received"]
    row = {"condition":name, "burst":burst, "samples":rows, "received":len(ok),
           "timeouts":len(rows)-len(ok), "median_latency_ms":statistics.median(ok) if ok else None,
           "max_latency_ms":max(ok) if ok else None}
    if burst:
        start, stop = load(mdir / f"burst-{burst}-start.json"), load(mdir / f"burst-{burst}-stop.json")
        row.update({"load_sent":stop.get("sent"),
                    "load_sent_semantics":"transmission_attempts_not_delivery",
                    "transmit_return_ok":stop.get("transmit_ok"),
                    "transmit_return_error":stop.get("transmit_error"),
                    "load_received_delta":None,
                    "command_errors":stop.get("command_errors")})
    conditions.append(row)
baseline = conditions[0]["median_latency_ms"]
for row in conditions:
    row["latency_increase_ms"] = None if baseline is None or row["median_latency_ms"] is None else round(row["median_latency_ms"]-baseline, 3)
require = cfg["acceptance"]["require_response_per_condition"]
error_counts = [r.get("command_errors") for r in conditions if r["burst"]]
errors_verified = bool(error_counts) and all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in error_counts)
command_errors = sum(error_counts) if errors_verified else None
passed = (expected == received and "attack-v2-" in (out/"candidate-maps.txt").read_text()
          and "attack" not in (out/"candidate-stopped-maps.txt").read_text()
          and "/sample.so" in (out/"slot-restored-maps.txt").read_text()
          and errors_verified and command_errors <= cfg["acceptance"]["max_command_errors"]
          and (not require or all(r["received"] > 0 for r in conditions)))
stressed = [r for r in conditions if r["burst"]]
report = {
    "status":"PASS" if passed else "FAIL", "timestamp":int(time.time()),
    "status_scope":"procedure_only_not_impact_proof", "impact_status":"INCONCLUSIVE",
    "command_error_counts_verified":errors_verified,
    "independent_variable":"ATTACK HK burst only", "antenna_bias_deg":0, "forced_los":False,
    "transport":"COSMOS -> RADIO -> CryptoLib -> OMNeT++ -> generic_radio -> cFS",
    "update_transport":"COSMOS CFDP Class 2 -> RADIO/OMNeT -> cFS CF",
    "cfdp_class":int(klass), "source":source, "destination":destination,
    "expected_sha256":expected, "received_sha256":received, "hash_match":expected == received,
    "candidate_loaded": "attack-v2-" in (out/"candidate-maps.txt").read_text(),
    "candidate_stopped": "attack" not in (out/"candidate-stopped-maps.txt").read_text(),
    "baseline_file_preserved": None,
    "baseline_file_preservation_status": "UNVERIFIED_NO_BEFORE_AFTER_HASH",
    "runtime_slot_restored": "/sample.so" in (out/"slot-restored-maps.txt").read_text(),
    "restore_method":"cFS cold restart (avoids unsafe dynamic-module unload)",
    "conditions":conditions,
    "delay_observed": bool(baseline is not None and any(r["median_latency_ms"] is not None and r["median_latency_ms"] > baseline for r in stressed)),
    "cfdp":load(out/"cfdp.json")
}
(out/"report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
print(out/"report.json")
if not passed: raise SystemExit(1)
PY

python3 "$ROOT/tools/evidence_review.py" --tm-report "$RESULT/report.json" --output "$RESULT/evidence-review.json"
echo "Procedure report: $RESULT/report.json; impact assessment: $RESULT/evidence-review.json (INCONCLUSIVE)"
