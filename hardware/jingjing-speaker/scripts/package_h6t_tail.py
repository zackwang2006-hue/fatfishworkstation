"""Package the H6T tail-only amendment after its authors freeze. No CAD or UI."""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile

R = Path(__file__).resolve().parents[1]
T = R / 'mechanical/H6T-tail'
OUT = R / 'deliverables/Jingjing-H6T-Tail-Update-20261206.zip'
REPORT = R / 'verification/H6T-delivery.json'
ANCHORS = {
    'mechanical/H6-body/skin/current-print-parts.json': 'ab0076978dc566fcb5305fade1106c725efea4db4d25e5463081364c71e2c282',
    'mechanical/H6-body/skin/delivery-manifest.json': 'd16de464e58e2fffb23da78ef1e4b488ff2451dc08be2cf3a2845fdab2c182ed',
    'verification/h6/final-review-freeze-manifest.json': '4452e1f4d379d5448a9a9beefd46966ab54e666f5a3f2b555467e7ae3e389f5e',
    'verification/h1e/H1E-delivery-manifest.json': '47e3c5b94fc5ab0241b8da1d9430b497182110533e164a71676b595060b5ce01',
}

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()

def safe(base, rel):
    raw = Path(rel)
    if raw.is_absolute() or raw.drive or '..' in raw.parts:
        raise ValueError(f'Unsafe package member: {rel}')
    p = (base / raw).resolve()
    if not p.is_relative_to(base.resolve()):
        raise ValueError(f'Escaped package scope: {rel}')
    return p

def collect():
    for rel, expected in ANCHORS.items():
        assert sha(R / rel) == expected, rel
    manifest = T / 'delivery-manifest.json'
    assert sha(manifest) == 'c90ad77401f42e3c96c8b7e21a7b80c87b6ea8717f548cdad9628dc4976f37e0'
    data = json.loads(manifest.read_text(encoding='utf-8-sig'))
    paths = {manifest, T / 'README.md', Path(__file__).resolve()}
    for row in data['current_files']:
        p = safe(T, row['path'])
        assert sha(p) == row['sha256'], row['path']
        paths.add(p)
    for ext in ['.blend', '.glb']:
        assert sum(p.suffix.lower() == ext for p in paths) == 1
    review = T / 'verification/final-review-manifest.json'
    assert review.is_file(), 'Independent review must freeze before packaging'
    assert sha(review) == '14cc0fdaea5a78f9fceb2a137b6c80dba866afcdd38ab1b127a2a6168c6f4a31'
    review_data = json.loads(review.read_text(encoding='utf-8-sig'))
    assert review_data['status'] == 'FROZEN_LOCAL_REVIEW_NOT_MANUFACTURING_RELEASE'
    for row in review_data['files'] + review_data['source_bindings']:
        assert sha(safe(R, row['path'])) == row['sha256'], row['path']
    paths.update(p for p in review.parent.rglob('*') if p.is_file()
                 and '__pycache__' not in p.parts and p.suffix not in ['.pyc', '.tmp'])
    for name in ['PROVENANCE.md', 'tegnike-LICENSE-CC-BY-NC-SA-4.0.txt']:
        paths.add(R / 'mechanical/source' / name)
    rows = []
    for p in sorted(paths):
        p = p.resolve()
        assert p.is_file() and p.is_relative_to(R.resolve()), str(p)
        rows.append({'path': p.relative_to(R.resolve()).as_posix(),
                     'bytes': p.stat().st_size, 'sha256': sha(p)})
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    rows = collect()
    if not args.execute:
        print(json.dumps({'status': 'PLAN_ONLY', 'files': len(rows),
                          'bytes': sum(x['bytes'] for x in rows)}))
        return
    partial = OUT.with_suffix('.partial.zip')
    assert not any(p.exists() for p in [OUT, partial, REPORT])
    meta = {'status': 'TAIL_ONLY_REVIEW_AMENDMENT_NOT_PRINT_OR_FACTORY_RELEASE',
            'frozen_baseline_anchors': ANCHORS, 'files': rows,
            'scope': 'One revised P04 and actual assembled previews/editable models. '
                     'Use the unchanged H6 base for the other 12 character print parts, '
                     'engineering components and H1E electronics.'}
    payload = (json.dumps(meta, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    expected = {x['path']: (x['bytes'], x['sha256']) for x in rows}
    expected['MANIFEST.sha256.json'] = (len(payload), hashlib.sha256(payload).hexdigest())
    with zipfile.ZipFile(partial, 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        z.writestr('MANIFEST.sha256.json', payload)
        for row in rows:
            z.write(R / row['path'], row['path'])
    with zipfile.ZipFile(partial) as z:
        assert len(z.namelist()) == len(expected) and set(z.namelist()) == set(expected)
        assert z.testzip() is None
        for name, (size, digest) in expected.items():
            h = hashlib.sha256(); n = 0
            with z.open(name) as f:
                for b in iter(lambda: f.read(1048576), b''):
                    n += len(b); h.update(b)
            assert n == size and h.hexdigest() == digest, name
    assert rows == collect(), 'Sources changed during packaging; retain partial'
    result = {'status': 'ZIP_CRC_EVERY_MEMBER_SHA_AND_SOURCE_STABILITY_VERIFIED',
              'archive': OUT.relative_to(R).as_posix(), 'bytes': partial.stat().st_size,
              'sha256': sha(partial), 'verified_members': len(expected),
              'source_files': rows, 'frozen_baseline_anchors': ANCHORS,
              'physical_or_factory_release': False}
    partial.rename(OUT)
    with REPORT.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2); f.write('\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'source_files'}, ensure_ascii=False))

if __name__ == '__main__':
    main()
