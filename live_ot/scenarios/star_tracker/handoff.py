"""Pass the observed build identity and DT vectors through the existing site services."""
import argparse
import json
import subprocess
from pathlib import Path

from run import HERE, save, sha


def handoff(out):
    live = HERE.parents[1]
    cli = str(live/"scripts/assurance.sh")
    report = json.loads((out/"report.json").read_bytes())
    link = json.loads((out/"link.json").read_bytes())
    for name, digest in report["files"].items():
        if sha(out/name) != digest:
            raise ValueError("changed evidence file " + name)
    if link["source_sha256"] != sha(out/"bus.ccsds") or link["ground_sha256"] != sha(out/"ground.pcap"):
        raise ValueError("downlink provenance mismatch")
    obs = json.loads((out/"observation.json").read_bytes())
    if obs["source_sha256"] != sha(out/"paired.json") or obs["report_sha256"] != sha(out/"report.json"):
        raise ValueError("stale observation")
    # Ground profile and candidate module are distinct artifacts. Only evidence
    # and a digest of the flight module are passed through the three services.
    profile = json.loads((live/"assurance/nominal.json").read_bytes())
    profile["flight_module_sha256"] = sha(out/"generic_adcs.so")
    save(out/"ground-profile.json", profile)
    save(out/"test-plan.json", dict(limits=[], samples=[], flight_dt=json.loads((out/"dt.json").read_bytes())))
    wf = subprocess.check_output([cli, "id"], text=True).strip()
    def action(*args):
        return json.loads(subprocess.check_output([cli, *args], text=True))
    test = action("test", wf, out/"ground-profile.json", out/"test-plan.json")
    staged = action("release", wf, "S3pace lab fixture")
    ops = action("observe", wf, out/"observation.json")
    save(out/"handoff.json", dict(workflow=wf, test=test, handoff=staged, observation=ops))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    handoff(parser.parse_args().output)
