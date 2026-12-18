#!/usr/bin/env python3
"""Build the Pages preview and manifest-defined student archive."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    out = args.output_dir.resolve()
    if out == ROOT or ROOT in out.parents:
        if out == ROOT:
            raise SystemExit('output directory cannot be the repository root')
    out.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((ROOT / 'STUDENT-PACKAGE-MANIFEST.json').read_text(encoding='utf-8'))
    entries = manifest['included']
    if len(entries) != manifest['included_file_count']:
        raise SystemExit('student manifest file count is inconsistent')
    if sum(item['size_bytes'] for item in entries) != manifest['included_bytes']:
        raise SystemExit('student manifest byte count is inconsistent')
    for item in entries:
        source = ROOT / item['path']
        if not source.is_file():
            raise SystemExit(f"manifest source is missing: {item['path']}")
        if source.stat().st_size != item['size_bytes'] or sha256(source) != item['sha256']:
            raise SystemExit(f"manifest verification failed: {item['path']}")

    package = out / 'dcssf-student-package.zip'
    with zipfile.ZipFile(package, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for item in entries:
            archive.write(ROOT / item['path'], item['path'])
    with zipfile.ZipFile(package) as archive:
        names = set(archive.namelist())
        if names != {item['path'] for item in entries}:
            raise SystemExit('student archive membership differs from manifest')
        for item in entries:
            data = archive.read(item['path'])
            if len(data) != item['size_bytes'] or hashlib.sha256(data).hexdigest() != item['sha256']:
                raise SystemExit(f"student archive verification failed: {item['path']}")

    site = out / 'pages-preview'
    if site.exists():
        shutil.rmtree(site)
    for item in entries:
        source = ROOT / item['path']
        target = site / item['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    (site / 'index.html').write_text('''<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="refresh" content="0; url=manual/index.html"><title>Manuali DCSSF</title><link rel="canonical" href="manual/index.html"></head><body><p><a href="manual/index.html">Apri i manuali DCSSF</a></p></body></html>
''', encoding='utf-8')
    print(f'Package: {package} ({len(entries)} files, {package.stat().st_size} bytes)')
    print(f'Pages preview: {site}')

if __name__ == '__main__':
    main()
