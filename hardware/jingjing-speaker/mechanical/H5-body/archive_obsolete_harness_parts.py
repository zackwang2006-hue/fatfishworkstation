"""Keep stale generated parts out of active assembly without deleting evidence."""
from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parent;S=(R/'harness').resolve();D=(R/'evidence/history/superseded-harness-files').resolve()
assert S.parent==R and D.is_relative_to(R)
D.mkdir(parents=True,exist_ok=True)
keep={p['name'] for p in json.loads((R/'harness-report.json').read_text())['parts']};log=[]
for f in S.iterdir():
 if f.suffix not in ['.stl','.step'] or f.stem in keep:continue
 src=f.resolve();assert src.parent==S
 h=hashlib.sha256(src.read_bytes()).hexdigest();dest=(D/(f.stem+'_'+h[:12]+f.suffix)).resolve();assert dest.parent==D and not dest.exists()
 shutil.move(str(src),str(dest));log.append(dict(original=str(src.relative_to(R)),archive=str(dest.relative_to(R)),sha256=h))
out=D/('move-'+hashlib.sha256(json.dumps(log,sort_keys=True).encode()).hexdigest()[:12]+'.json');out.write_text(json.dumps(log,indent=2),encoding='utf8');print(json.dumps({'archived':len(log)}))
