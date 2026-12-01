"""Build only the bench and observer with the project's own cFS header configuration."""
import argparse
import shlex
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFERENCE = "01a2088629a3b05332c2457e5df8ec3d0eaceb30"


def build_reference(nos3, output, common):
    # Compile the public estimator only. It is used exclusively in offline replay.
    component = nos3 / "components/generic_adcs"
    files = ["fsw/cfs/src/generic_adcs_msg.h", "fsw/shared/generic_adcs_adac.c",
             "fsw/shared/generic_adcs_adac.h", "fsw/shared/generic_adcs_utilities.c",
             "fsw/shared/generic_adcs_utilities.h"]
    with tempfile.TemporaryDirectory() as tmp:
        for name in files:
            data = subprocess.check_output(["git", "-c", f"safe.directory={component}", "-C", component,
                                            "show", REFERENCE + ":" + name])
            (Path(tmp)/Path(name).name).write_bytes(data)
        subprocess.run([*common, "-Wno-address-of-packed-member", "-shared", "-fPIC",
                        Path(tmp)/"generic_adcs_adac.c", Path(tmp)/"generic_adcs_utilities.c",
                        "-o", output/"reference-estimator.so", "-lm"], check=True)



def build(nos3, output, selftest=False):
    root = nos3 / "fsw/build"
    flags, = root.glob("*/default_cpu1/apps/generic_adcs/fsw/cfs/CMakeFiles/generic_adcs.dir/flags.make")
    variables = dict(line.split(" = ", 1) for line in flags.read_text().splitlines() if " = " in line)
    common = ["gcc", *shlex.split(variables["C_DEFINES"]), *shlex.split(variables["C_INCLUDES"]), "-Wall", "-Werror"]
    if selftest:
        for src, module in (("app.c", "st_check.so"), ("bridge.c", "st_link.so")):
            subprocess.run([*common, "-shared", "-fPIC", HERE/"runtime_selftest"/src, "-o", output/module],
                           check=True)
        subprocess.run(["python3", HERE/"runtime_selftest/dt.py", output], check=True)
    build_reference(nos3, output, common)
    subprocess.run([*common, "-shared", "-fPIC", HERE/"observe.c", "-o", output/"st_observe.so"], check=True)
    subprocess.run([*common, HERE/"replay.c", "-o", output/"replay", "-Wl,--no-as-needed", "-lm", "-ldl"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nos3", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    build(args.nos3, args.output, args.selftest)
