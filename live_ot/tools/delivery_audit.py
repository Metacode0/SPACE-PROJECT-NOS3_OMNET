"""Audit known delivery dependencies without extracting or executing an archive."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile


# A review inventory, not an exhaustive dependency resolver.
DEPENDENCIES = {
    "live_ot/scripts/run.sh": ["live_ot/scripts/assurance.sh", "live_ot/services/assurance/store.py"],
    "console/server.py": ["console/dbview.py", "console/netcmds.py", "console/space.py",
                          "live_ot/tools/evidence_review.py"],
    "console/static/app.js": ["console/static/datatab.js", "console/static/graph.js"],
    "live_ot/scripts/run_adcs_mission_demo.py": ["live_ot/tools/evidence_review.py"],
    "live_ot/scripts/run_nos3_tm_delay.sh": ["live_ot/tools/evidence_review.py"],
    "live_ot/scenarios/star_tracker/closed_loop/mission_report.py": ["live_ot/tools/evidence_review.py"],
}


def digest(stream):
    result = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        result.update(block)
    return result.hexdigest()


def audit(archive, repo):
    rows = []
    with tarfile.open(archive, "r:*") as bundle:
        files = [member for member in bundle.getmembers() if member.isfile()]
        for caller, dependencies in DEPENDENCIES.items():
            for dependency in dependencies:
                expected = "SPACE_PROJECT/" + dependency
                matches = [member for member in files
                           if member.name == expected or member.name.endswith("/" + expected)]
                local = repo / dependency
                local_sha = None
                if local.is_file():
                    with local.open("rb") as stream:
                        local_sha = digest(stream)
                bundled_sha = None
                if len(matches) == 1:
                    with bundle.extractfile(matches[0]) as stream:
                        bundled_sha = digest(stream)
                rows.append({"caller": caller, "dependency": dependency,
                             "archive_matches": len(matches), "local_present": local.is_file(),
                             "local_sha256": local_sha, "archive_sha256": bundled_sha,
                             "matches_current_workspace": bool(local_sha and local_sha == bundled_sha)})
    with archive.open("rb") as stream:
        archive_sha = digest(stream)
    return {"assessment_type": "read_only_known_dependency_audit",
            "status": "NEEDS_REVIEW", "archive": str(archive.resolve()), "archive_sha256": archive_sha,
            "dependencies": rows,
            "missing_from_archive": sorted({row["dependency"] for row in rows if row["archive_matches"] == 0}),
            "standalone_reproducibility_verified": False,
            "limitation": "Selected known dependencies only. A delta bundle also requires an exact recipient base and clean-environment validation."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.archive, args.repo)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(args.output)


if __name__ == "__main__":
    main()
