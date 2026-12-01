#!/usr/bin/env python3
"""Read-only SHA-256 verification of the delivered snapshot; standard library only."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    root = parser.parse_args().root.resolve()
    manifest = json.loads((root / 'MANIFEST_SHA256.json').read_text(encoding='utf-8'))
    failures = []
    checked_bytes = 0
    entries = manifest['files']
    for entry in entries:
        relative = Path(entry['path'])
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            failures.append({'path': entry['path'], 'reason': 'unsafe manifest path'})
            continue
        if not path.is_file():
            failures.append({'path': entry['path'], 'reason': 'missing'})
            continue
        size = path.stat().st_size
        if size != entry['bytes']:
            failures.append({'path': entry['path'], 'reason': 'size differs'})
            continue
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            while block := stream.read(1024 * 1024):
                digest.update(block)
        checked_bytes += size
        if digest.hexdigest() != entry['sha256']:
            failures.append({'path': entry['path'], 'reason': 'SHA-256 differs'})
    report = {
        'passed': not failures,
        'scope': 'Delivered snapshot integrity; no runtime or art-quality claim',
        'files_in_manifest': len(entries),
        'checked_bytes': checked_bytes,
        'failures': failures,
        'note': 'Intentional edits change hashes; unlisted new files are ignored.',
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

