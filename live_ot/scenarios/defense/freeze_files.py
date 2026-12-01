#!/usr/bin/env python3
"""Freeze closed NOS3 data files for identical transfer cohorts across conditions.

Caller must close DS recording first. Stability checks detect concurrent writes;
this tool does not infer that an old file belongs to a new experiment.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path


def freeze(sources, output, provenance):
    output.mkdir(parents=True, exist_ok=False)
    records = []
    names = [p.name for p in sources]
    if len(set(names)) != len(names):
        raise ValueError('duplicate basenames')
    for source in sources:
        before = source.stat()
        data = source.read_bytes()
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise RuntimeError(f'file changed while reading: {source}')
        if not data:
            raise ValueError(f'empty file: {source}')
        target = output / source.name
        target.write_bytes(data)
        records.append(dict(name=source.name, source=str(source.resolve()),
                            size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                            source_mtime_ns=after.st_mtime_ns))
    manifest = dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    provenance=provenance, files=records,
                    total_bytes=sum(r['size'] for r in records))
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return manifest


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--provenance', required=True)
    p.add_argument('files', type=Path, nargs='+')
    a = p.parse_args()
    print(json.dumps(freeze(a.files, a.output, a.provenance), indent=2))
