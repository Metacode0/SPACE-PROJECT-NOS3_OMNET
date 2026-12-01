#!/usr/bin/env bash
set -euo pipefail
cpu="$NOS3_DIR/fsw/build/exe/cpu1"
sim="$NOS3_DIR/sims/build/bin"
mkdir -p /tmp/cpu/cf /tmp/simulator
cp "$cpu/core-cpu1" /tmp/cpu/
cp -r "$cpu/data" /tmp/cpu/
cp "$cpu"/cf/{sch.so,sch_def_msgtbl.tbl,sch_def_schtbl.tbl} /tmp/cpu/cf/
cp /approved/release_rx.so /tmp/cpu/cf/
cp "/approved/release${INITIAL_RELEASE}.so" /tmp/cpu/cf/version_report.so
cat > /tmp/cpu/cf/cfe_es_startup.scr <<'SCR'
CFE_APP, sch, SCH_AppMain, SCH, 40, 16384, 0x0, 0;
CFE_APP, release_rx, ReleaseObserverMain, RELEASE_RX, 78, 32768, 0x0, 0;
CFE_APP, version_report, VersionReporterMain, VERSION_REPORT, 79, 32768, 0x0, 0;
!
SCR
cp /tmp/cpu/cf/cfe_es_startup.scr /evidence/startup.scr
cp "$sim/sim_log_config.xml" /tmp/simulator/
cd /tmp/simulator
tail -f /dev/null | /usr/bin/nos_engine_server_standalone -f "$sim/nos_engine_server_config.json" >/dev/null 2>&1 &
sleep 1
TERM=xterm script -qec "$sim/nos3-single-simulator -f $NOS3_DIR/cfg/sims/nos3-simulator.xml time" /dev/null >/dev/null 2>&1 &
cd /tmp/cpu
echo "$$" >/evidence/cfs.pid
exec ./core-cpu1 -R PO
