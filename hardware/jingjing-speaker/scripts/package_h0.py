"""Package the H0 draft with evidence; explicitly not H4 fabrication release."""
from pathlib import Path
import hashlib
import json
import zipfile
import datetime
import argparse

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--revision',default='H0A-R1')
opts=parser.parse_args()
if not all(c.isalnum() or c in '-_' for c in opts.revision):raise SystemExit('Invalid revision')
validation=json.loads((ROOT/'verification'/'acceptance-matrix-validation.json').read_text(encoding='utf-8'))
assert validation['status']=='passed'
assert validation['matrix_sha256']==hashlib.sha256((ROOT/'requirements'/'acceptance-matrix.json').read_bytes()).hexdigest()
OUT=ROOT/'deliverables'
OUT.mkdir(exist_ok=True)
target=OUT/f'Jingjing-Speaker-{opts.revision}-20261205.zip'
if target.exists():
    raise SystemExit('Refuse overwriting an existing candidate package')
manifest_path=ROOT/'verification'/'artifact-manifest.json'
files=[]
for p in sorted(ROOT.rglob('*')):
    if not p.is_file():continue
    rel=p.relative_to(ROOT)
    if any(x in ('.venv','__pycache__','deliverables') for x in rel.parts):continue
    if p==manifest_path or p.suffix=='.pyc':continue
    data=p.read_bytes()
    files.append({'path':rel.as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
manifest={'version':'H0-A-2026-12-05','fabrication_ready':False,
          'scope':'Native unwired engineering baseline, preliminary CAD, references and evidence',
          'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'files':files}
manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for entry in files:
        z.write(ROOT/entry['path'],'jingjing-speaker/'+entry['path'])
    z.write(manifest_path,'jingjing-speaker/verification/artifact-manifest.json')
with zipfile.ZipFile(target) as z:
    invalid=z.testzip()
    assert invalid is None,invalid
    for entry in files:
        content=z.read('jingjing-speaker/'+entry['path'])
        assert hashlib.sha256(content).hexdigest()==entry['sha256'],entry['path']
report={'package':target.name,'bytes':target.stat().st_size,
        'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'included_files':len(files)+1,'crc_and_all_file_hashes':'passed',
        'fabrication_ready':False,'native_reopen_evidence':'verification/native-roundtrip-report.json',
        'note':'This packages the H0 baseline only. H1/H2/H4 remain incomplete.'}
(OUT/(target.stem+'-verification.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
