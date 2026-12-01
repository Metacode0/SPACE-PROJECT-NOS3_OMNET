"""Run two fixed inertial references on the NOS3 42 model, using installed ADCS."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def setting(path, marker, value):
    lines = path.read_text().splitlines()
    index, = [i for i, line in enumerate(lines) if marker in line]
    lines[index] = value + "   !" + lines[index].split("!", 1)[1]
    path.write_text("\n".join(lines) + "\n")


def inside(nos, sim, out, step_at, duration=120.0, candidate=None):
    cfg_dir = nos / "fsw/build/exe/cpu1/cf"
    module = cfg_dir / "generic_adcs.so"
    adac = cfg_dir / "Inp_ADAC.txt"
    flags, = (nos / "fsw/build").glob("*/default_cpu1/apps/generic_adcs/fsw/cfs/CMakeFiles/generic_adcs.dir/flags.make")
    opts = dict(line.split(" = ", 1) for line in flags.read_text().splitlines() if " = " in line)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        subprocess.run(["gcc", *shlex.split(opts["C_DEFINES"]), *shlex.split(opts["C_INCLUDES"]),
                        "-Wall", "-Werror", "-c", HERE/"control.c", "-o", work/"control.o"], check=True)
        objects = sorted((sim/"Object").glob("*.o"))
        subprocess.run(["gcc", "-Wall", "-Werror", "-I", sim/"Include", "-I", sim/"Kit/Include",
                        "-I", sim/"Kit/Source", HERE/"plant.c", work/"control.o", *objects,
                        "-Wl,--wrap=FlightSoftWare", "-o", work/"bench42", "-lglut", "-lGLU",
                        "-lGL", "-ldl", "-lm", "-lpthread"], check=True)
        for name in ("Model", "World"):
            (work/name).symlink_to(sim/name)
        config = out/"configuration"
        config.mkdir()
        for path in (sim/"NOS3InOut").glob("*.txt"):
            shutil.copyfile(path, config/path.name)
        shutil.copyfile(sim/"MetaCode/Inp_ScOutput.txt", config/"Inp_ScOutput.txt")
        for marker, value in [("Time Mode", "FAST"), ("Sim Duration", f"{duration:.3f}  0.01"),
                              ("Graphics Front End", "FALSE")]:
            setting(config/"Inp_Sim.txt", marker, value)
        # This is a controlled component-comparison geometry, not a continuation
        # of the wall-clock NOS3 ephemeris. plant.c supplies the 42 body attitude
        # as an ideal, continuously valid tracker fixture so occultation does not
        # confound the candidate-bias A/B comparison; raw model validity is logged.
        setting(config/"Inp_Sim.txt", "Date (UTC)", "11 25 2026")
        setting(config/"Inp_Sim.txt", "Time (UTC)", "5 33 42.000")
        setting(config/"Orb_LEO.txt", "RV Initial Position", "638.921181  4847.882082  -4908.044553")
        setting(config/"Orb_LEO.txt", "RV Initial Velocity", "-0.691217485  -5.418780420  -5.262375829")
        setting(config/"SC_NOS3.txt", "Ang Vel wrt", "NQN")
        setting(config/"SC_NOS3.txt", "Ang Vel (deg/sec)", "0 0 0")
        # 42 and generic_adcs both store quaternions as x,y,z,w.  Identity is
        # therefore 0,0,0,1, matching the in-band science pointing command.
        setting(config/"SC_NOS3.txt", "! Quaternion", "0 0 0 1")
        setting(config/"Inp_IPC.txt", "Number of Sockets", "0")
        shutil.copyfile(adac, out/"Inp_ADAC.txt")
        mission = candidate is not None
        cases = (["baseline", "candidate"] if mission else
                 (["normal", "offset30"] if step_at is None else ["normal", "offset30", "maneuver"]))
        for case in cases:
            run_dir = work/case
            shutil.copytree(config, run_dir)
            selected_module = candidate if case == "candidate" else module
            env = dict(os.environ, BENCH_MODULE=str(selected_module), BENCH_ADAC=str(adac),
                       BENCH_CSV=str(out/(case+".csv")))
            env.pop("BENCH_OFFSET_CASE", None)
            env.pop("BENCH_REFERENCE_STEP_TICK", None)
            if case == "maneuver":
                env["BENCH_REFERENCE_STEP_TICK"] = str(step_at * 100)
            if case == "offset30":
                env["BENCH_OFFSET_CASE"] = "1"
            with (out/(case+".log")).open("w") as log:
                subprocess.run([work/"bench42", case], cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT,
                               check=True, timeout=max(120, int(duration / 5)))
        modules = ({"baseline": digest(module), "candidate": digest(candidate)} if mission else
                   {"installed": digest(module)})
        (out/"inputs.json").write_text(json.dumps(dict(module_sha256=digest(module), modules_sha256=modules,
            duration_s=duration, time_mode="FAST", controlled_epoch_utc="2026-11-25T05:33:42Z",
            tracker_fixture="42 body truth as continuously valid star-tracker input",
            controlled_orbit_state={"position_km": [638.921181, 4847.882082, -4908.044553],
                                    "velocity_km_s": [-0.691217485, -5.418780420, -5.262375829]},
            adac_sha256=digest(adac),
            objects_sha256={p.name: digest(p) for p in objects},
            source_sha256={name: digest(HERE/name) for name in ("control.c", "plant.c", "run.py")}), indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--nos", type=Path, default=Path.home()/"nos3")
    p.add_argument("--sim", type=Path, default=Path.home()/".nos3/42")
    p.add_argument("--image", default="ivvitc/nos3-64:20251107")
    p.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--step-at", type=int, choices=range(1,120), metavar="SECONDS")
    p.add_argument("--duration", type=float, default=120.0,
                   help="42 simulated seconds (mission comparison may use one orbital period)")
    p.add_argument("--candidate", type=Path,
                   help="compare this received ADCS module with the installed baseline in 42 FAST mode")
    a = p.parse_args()
    if a.inside:
        inside(a.nos, a.sim, a.output, a.step_at, a.duration, a.candidate)
        return
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    candidate_in_container = None
    if a.candidate:
        if not a.candidate.is_file():
            p.error(f"candidate does not exist: {a.candidate}")
        candidate_copy = out/"candidate-module.so"
        shutil.copyfile(a.candidate, candidate_copy)
        candidate_in_container = Path("/evidence/candidate-module.so")
    image = subprocess.check_output(["docker", "image", "inspect", "-f", "{{.Id}}", a.image], text=True).strip()
    (out/"image.txt").write_text(image+"\n")
    subprocess.run(["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
                    "-e", "GCOV_PREFIX=/tmp/gcov", "-v", f"{a.nos}:{a.nos}:ro", "-v", f"{a.sim}:/sim:ro",
                    "-v", f"{HERE}:/bench:ro", "-v", f"{out}:/evidence", image,
                    "python3", "/bench/run.py", "/evidence", "--nos", a.nos, "--sim", "/sim", "--inside",
                    "--duration", str(a.duration),
                    *(["--candidate", str(candidate_in_container)] if candidate_in_container else []),
                    *(["--step-at", str(a.step_at)] if a.step_at is not None else [])], check=True)
    report = HERE/("mission_report.py" if a.candidate else "report.py")
    subprocess.run(["python3", report, out], check=True)


if __name__ == "__main__":
    main()
