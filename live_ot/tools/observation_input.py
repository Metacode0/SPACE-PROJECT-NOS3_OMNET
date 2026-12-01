"""Bind a normalized measurement to files from a completed simulation run."""
import argparse
import hashlib
import json
from pathlib import Path


def bind(run_dir, spec):
    root = run_dir.resolve(strict=True)
    run_manifest = root / "manifest.json"
    manifest_bytes = run_manifest.read_bytes()
    manifest = json.loads(manifest_bytes)
    if not all(manifest.get(key) for key in ("started_utc", "config", "inputs")):
        raise ValueError("invalid SPACE run manifest")
    sources = spec.get("records")
    if not isinstance(sources, dict) or not sources:
        raise ValueError("expected records mapping in observation specification")
    obs = {k: spec[k] for k in ("data_id", "clock")}
    fields = set(sources)
    for pair in ({"generated_ns", "received_ns"}, {"target_xyzw", "actual_xyzw"}):
        if fields & pair and not pair <= fields:
            raise ValueError("both endpoints of a measurement are required")
    if fields - {"generated_ns", "received_ns", "target_xyzw", "actual_xyzw", "component_test"}:
        raise ValueError("unknown measurement field")
    if "actual_xyzw" in fields:
        obs["frame"] = spec["frame"]
    provenance = {}
    for field, locator in sources.items():
        path = (root / locator["file"]).resolve(strict=True)
        relative = path.relative_to(root)
        line = locator["line"]
        if type(line) is not int or line < 1:
            raise ValueError("line must be one-based")
        row = None
        hasher = hashlib.sha256()
        with path.open("rb") as data:
            for i, text in enumerate(data, 1):
                hasher.update(text)
                if i == line:
                    row = json.loads(text)
        if row is None or row["data_id"] != obs["data_id"]:
            raise ValueError("no matching sample at " + str(relative))
        label = "frame" if field.endswith("_xyzw") else "clock"
        if row[label] != obs[label]:
            raise ValueError("incompatible " + label)
        obs[field] = row[field]
        provenance[field] = {"file": str(relative), "line": line, "sha256": hasher.hexdigest()}
    obs.update(run=root.name, source="normalized SPACE run records",
               run_manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(), records=provenance)
    return obs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("spec", type=Path)
    args = ap.parse_args()
    print(json.dumps(bind(args.run_dir, json.loads(args.spec.read_bytes())), allow_nan=False))
