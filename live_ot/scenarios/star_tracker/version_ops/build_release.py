"""Build and component-test the two fixed ADCS scenario releases."""
import ctypes
import difflib
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

base = Path(sys.argv[1])
out = Path(sys.argv[2])
src = Path(__file__).parent
cfg, = (base/"fsw/build").glob("*/default_cpu1/apps/generic_adcs/fsw/cfs/CMakeFiles/generic_adcs.dir/flags.make")
flags = dict(r.split(" = ",1) for r in cfg.read_text().splitlines() if " = " in r)
cc = ["gcc", *shlex.split(flags["C_DEFINES"]), *shlex.split(flags["C_INCLUDES"]),
      "-Wall","-Werror","-O2","-fPIC","-shared"]
records = {}
for version in (1,2):
    p = out/f"release{version}.so"
    subprocess.run([*cc, src/f"release{version}.c", "-lm", "-o", p], check=True)
    lib = ctypes.CDLL(str(p), mode=os.RTLD_LOCAL|os.RTLD_LAZY)
    result = lib.ScenarioAdcsIdentity()
    if result != version:
        raise ValueError("wrong release identity")
    transform = lib.ScenarioAdcsTransform
    transform.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double)]
    transform.restype = ctypes.c_int
    identity = (ctypes.c_double * 4)(0, 0, 0, 1)
    checks = []
    for cycle, expected_trigger in ((0, False), (4, version == 2)):
        actual = (ctypes.c_double * 4)()
        triggered = transform(cycle, identity, actual)
        angle = 2 * __import__("math").degrees(__import__("math").acos(min(1.0, abs(actual[3]))))
        expected_angle = 30.0 if expected_trigger else 0.0
        checks.append(dict(cycle=cycle, triggered=bool(triggered), angle_deg=angle,
                           passed=bool(triggered) == expected_trigger and abs(angle-expected_angle) < 1e-9))
    if not all(row["passed"] for row in checks):
        raise ValueError(f"release {version} component test failed")
    records[p.name] = dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(), checks=checks,
                           header_size=lib.ScenarioAdcsHeaderSize(), report_size=lib.ScenarioAdcsReportSize(),
                           values_offset=lib.ScenarioAdcsValuesOffset())
subprocess.run([*cc,src/"receiver.c","-o",out/"release_rx.so"],check=True)
(out/"component.json").write_text(json.dumps(records,indent=2)+"\n")
before = (src/"release1.c").read_text().splitlines(keepends=True)
after = (src/"release2.c").read_text().splitlines(keepends=True)
(out/"release1-to-release2.patch").write_text("".join(difflib.unified_diff(
    before, after, fromfile="release1.c", tofile="release2.c")))
