"""Local operator's fixed allowlisted update and read-only process attestation."""
import hashlib
import json
import os
from pathlib import Path
import sys

data = Path("/evidence")
slot = Path("/tmp/cpu/cf/version_report.so")
pins = json.loads(Path("/ops/approved.json").read_text())


def approved(name):
    value = pins[name]
    return value["sha256"] if isinstance(value, dict) else value


def sha(b):
    return hashlib.sha256(b).hexdigest()


def status():
    pid = int((data/"cfs.pid").read_text())
    proc = Path("/proc")/str(pid)
    stat = slot.stat()
    maps = []
    for line in (proc/"maps").read_text().splitlines():
        part = line.split()
        if len(part)==6 and "x" in part[1] and part[5]==str(slot) and int(part[4])==stat.st_ino:
            major, minor = (int(x,16) for x in part[3].split(":"))
            if os.makedev(major, minor)==stat.st_dev:
                maps.append(line)
    return dict(pid=pid, start_ticks=(proc/"stat").read_text().rsplit(")",1)[1].split()[19],
                boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                executable=os.readlink(proc/"exe"), inode=stat.st_ino, maps=maps,
                sha256=sha(slot.read_bytes()))


def activate():
    # Read exactly one fixed artifact; no request-supplied filename, entry point,
    # destination or app ID. Persist only the locally pinned release.
    content=(data/"received-v2.bin").read_bytes()
    if sha(content)!=approved("release2.so"):
        raise ValueError("received release does not match onboard approval")
    now=status()
    mark=Path("/tmp/cpu/approved-restart")
    if now["sha256"]==approved("release1.so") and now["maps"]:
        tmp=slot.with_suffix(".new")
        tmp.write_bytes(content)
        tmp.chmod(0o500)
        os.replace(tmp,slot)
    elif now["sha256"]!=approved("release2.so"):
        raise ValueError("unexpected active release")
    mark.touch()


if sys.argv[1:] == ["activate"]:
    activate()
elif sys.argv[1:] == ["status"]:
    print(json.dumps(status()))
else:
    raise SystemExit(2)
