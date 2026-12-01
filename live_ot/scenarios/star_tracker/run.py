"""Collect a fresh, isolated NOS3/42 run and a component DT report for its ADCS module."""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def capture(out, nos3, sim42, image, mode, selftest=False):
    out.mkdir(parents=True, exist_ok=False)
    module = out / "generic_adcs.so"
    shutil.copyfile(nos3/"fsw/build/exe/cpu1/cf/generic_adcs.so", module)
    digest = sha(module)
    image_id = subprocess.check_output(["docker", "image", "inspect", "-f", "{{.Id}}", image], text=True).strip()
    base = ["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{nos3}:{nos3}:ro", "-v", f"{HERE}:/bench:ro", "-v", f"{out}:/evidence",
            "-e", "GCOV_PREFIX=/tmp/gcov"]
    if selftest:
        base.extend(["-e", "ST_RUNTIME_SELFTEST=1"])
    subprocess.run([*base, image_id, "python3", "/bench/build.py", nos3, "/evidence", *(["--selftest"] if selftest else [])], check=True)
    # Mathematical identities for the NOS3 estimator. These are bench checks, not mission limits.
    rotation = [0.0, 0.0, math.sqrt(0.5), math.sqrt(0.5)]
    identity = [0.0, 0.0, 0.0, 1.0]
    cases = [("identity", 1, identity, identity), ("sensor_rotation", 1, rotation, identity),
             ("mount_rotation", 1, identity, rotation), ("invalid_sensor", 0, identity, identity)]
    inputs = "".join(" ".join(map(str, [valid, *q, *mount])) + "\n" for _, valid, q, mount in cases)
    proc = subprocess.run([*base, "-i", image_id, "/evidence/replay", "/evidence/generic_adcs.so"],
                          input=inputs, capture_output=True, text=True, check=True)
    checks = []
    for (name, valid, q, mount), line in zip(cases, proc.stdout.splitlines()):
        flag, *actual = map(float, line.split())
        expected = mount if name == "mount_rotation" else q
        ok = flag == valid and (not valid or actual == expected)
        checks.append(dict(case=name, valid=valid, sensor=q, mount=mount, output=actual, output_valid=flag, passed=ok))
    passed = len(proc.stdout.splitlines()) == len(cases) and len(checks) == len(cases) and all(c["passed"] for c in checks)
    save(out/"dt.json", dict(app="generic_adcs", requested_ot_mode=mode, sha256=digest, image_id=image_id, checks=checks, passed=passed))
    if not passed:
        raise ValueError("component DT failed")
    args = [*base, "--sysctl", "fs.mqueue.msg_max=10000", "--ulimit", "rtprio=99", "--cap-add", "SYS_NICE",
            "-v", f"{sim42}:/sim42:ro", "-v", f"{HERE.parents[1]/'runtime/nos3'}:/dtwin:ro",
            "-e", f"ST_BENCH_MODE={mode}", "-e", f"NOS3_DIR={nos3}", "-e", "SIM42=/sim42"]
    for host in ("nos-engine-server", "sc01-nos-engine-server", "fortytwo", "nos-fsw"):
        args.extend(["--add-host", f"{host}:127.0.0.1"])
    subprocess.run([*args, image_id, "bash", "/bench/capture.sh"], check=True)
    if sha(module) != digest or json.loads((out/"loaded.json").read_bytes())["sha256"] != digest:
        raise ValueError("DT and loaded flight modules differ")
    return base, image_id


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new run directory")
    parser.add_argument("--nos3", type=Path, default=Path.home()/"nos3")
    parser.add_argument("--sim42", type=Path, default=Path.home()/".nos3/42")
    parser.add_argument("--image", default="ivvitc/nos3-64:20251107")
    parser.add_argument("--mode", choices=["passive", "inertial"], default="passive")
    parser.add_argument("--runtime-selftest", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    out, nos3 = args.output.resolve(), args.nos3.resolve()
    base, image_id = capture(out, nos3, args.sim42.resolve(), args.image, args.mode, args.runtime_selftest)
    from analyse import analyse
    report = analyse(out, nos3, [*base, "-i", image_id, "/evidence/replay", "/evidence/generic_adcs.so"])
    from link import ground_link
    link = ground_link(out)
    print(json.dumps({"attitude": report, "downlink": link}, indent=2))
    expected_mode = {"passive": 0, "inertial": 3}[args.mode]
    if not report["paired_with_truth"] or expected_mode not in report["modes"] or link["missing"] or link["unexpected"]:
        raise SystemExit("incomplete scenario evidence; inspect report.json and link.json")
