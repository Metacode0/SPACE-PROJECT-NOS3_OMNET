#!/usr/bin/env bash
# Run inside the disposable NOS3 container created by run.py.
set -euo pipefail
sim="$NOS3_DIR/sims/build/bin"
cpu="$NOS3_DIR/fsw/build/exe/cpu1"
mkdir -p /tmp/cpu/cf /tmp/simulator /tmp/dynamics/NOS3InOut
cp "$cpu/core-cpu1" /tmp/cpu
cp -r "$cpu/data" /tmp/cpu/
cp "$cpu/cf/"*.{tbl,txt} /tmp/cpu/cf/
for module in hwlib sch generic_st generic_imu generic_rw generic_mag generic_fss generic_css generic_torquer generic_eps mgr; do
    cp "$cpu/cf/$module.so" /tmp/cpu/cf/
done
cp /evidence/st_observe.so /tmp/cpu/cf/
cp /evidence/generic_adcs.so /tmp/cpu/cf/
# Only the flight components needed for a scheduled attitude determination run.
awk -F, '/^!/ {exit} {name=$2; gsub(/ /,"",name); if(name ~ /^(hwlib|sch|generic_adcs|generic_st|generic_imu|generic_rw|generic_mag|generic_fss|generic_css|generic_torquer|generic_eps|mgr)$/) print}' "$cpu/cf/cfe_es_startup.scr" > /tmp/cpu/cf/cfe_es_startup.scr
echo 'CFE_APP, st_observe, ST_ObserveMain, ST_OBSERVE, 78, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr
if [[ "${ST_RUNTIME_SELFTEST:-}" == 1 ]]; then
    cp /evidence/{st_check,st_link}.so /tmp/cpu/cf/
    echo 'CFE_APP, st_check, SelftestMain, ST_CHECK, 79, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr
    echo 'CFE_APP, st_link, SelftestLinkMain, ST_LINK, 80, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr
fi
echo '!' >> /tmp/cpu/cf/cfe_es_startup.scr
cp /tmp/cpu/cf/cfe_es_startup.scr /evidence/startup.scr
ln -s "$SIM42"/{Model,World,42} /tmp/dynamics/
cp "$SIM42"/NOS3InOut/*.txt /tmp/dynamics/NOS3InOut/
sed -i '/Graphics Front End/s/^TRUE/FALSE/; /Sim Duration/s/^[0-9.]\+/50.0/' /tmp/dynamics/NOS3InOut/Inp_Sim.txt
# Use the output table matching the installed 42 CSV writer.
cp "$SIM42/MetaCode/Inp_ScOutput.txt" /tmp/dynamics/NOS3InOut/
sed -i -E '/! Sc(ST)? Tlm Enabled/s/^[A-Z]+ +[0-9.]+/TRUE  0.01/' /tmp/dynamics/NOS3InOut/Inp_ScOutput.txt
cp /tmp/dynamics/NOS3InOut/{Inp_Sim,Inp_ScOutput,SC_NOS3}.txt /evidence/
cp /tmp/cpu/cf/{Inp_DI,Inp_ADAC}.txt /evidence/
cp "$sim/sim_log_config.xml" /tmp/simulator/
cd /tmp/simulator
sleep 120 | /usr/bin/nos_engine_server_standalone -f "$sim/nos_engine_server_config.json" > /evidence/engine.log 2>&1 &
sleep 1
(cd /tmp/dynamics && exec ./42 NOS3InOut > /evidence/42.log 2>&1) &
dynamics=$!
sleep 2
for device in generic-reactionwheel-sim0 generic-reactionwheel-sim1 generic-reactionwheel-sim2 generic-torquer-sim gps generic-css-sim generic-mag-sim generic-fss-sim generic-imu-sim generic-star-tracker-sim generic-eps-sim generic-thruster-sim; do
    "$sim/nos3-single-simulator" -f /dtwin/nos3-simulator.xml "$device" > "/evidence/${device}.log" 2>&1 &
done
(cd /tmp/cpu && exec ./core-cpu1 -R PO > /evidence/cfs.log 2>&1) &
core=$!
sleep 1
TERM=xterm script -qec "$sim/nos3-single-simulator -f /dtwin/nos3-simulator.xml time" /dev/null >/evidence/time.log 2>&1 &
for ((attempt=0; attempt<80; attempt++)); do
    if [[ -z "${bound:-}" ]] && python3 - "$core" > /tmp/build-id.json <<'PY'
import hashlib, json, os, sys
from pathlib import Path
pid = sys.argv[1]
directory = Path('/tmp/cpu/cf')
names = ['generic_adcs']
if os.environ.get('ST_RUNTIME_SELFTEST') == '1':
    names.extend(['st_check', 'st_link'])
mappings = Path(f'/proc/{pid}/maps').read_text().splitlines()
loaded = {}
for name in names:
    module = directory/(name+'.so')
    s = module.stat()
    for line in mappings:
        seg, perms, offset, dev, inode, *path = line.split()
        if ('x' in perms and path == [str(module)] and int(inode) == s.st_ino and
            tuple(int(n,16) for n in dev.split(':')) == (os.major(s.st_dev),os.minor(s.st_dev))):
            loaded[name] = dict(app=name,sha256=hashlib.sha256(module.read_bytes()).hexdigest(),mapping=line,pid=pid)
            break
    else:
        sys.exit(1)
result = dict(loaded['generic_adcs'])
if len(names)>1:
    result['runtime_modules'] = {name: loaded[name] for name in names[1:]}
print(json.dumps(result))
PY
    then cp /tmp/build-id.json /evidence/loaded.json; bound=yes; fi
    if ! kill -0 "$dynamics" 2>/dev/null; then break; fi
    sleep 1
done
if kill -0 "$dynamics" 2>/dev/null; then
    echo "42 did not finish the observation window" >&2
    exit 1
fi
wait "$dynamics"
for name in Sc.csv ScST.csv Epoch.csv; do
    if [[ -f "/tmp/dynamics/NOS3InOut/$name" ]]; then cp "/tmp/dynamics/NOS3InOut/$name" /evidence/; fi
done
[[ -s /evidence/loaded.json && -s /evidence/bus.ccsds && -s /evidence/Sc.csv && -s /evidence/ScST.csv ]]
