"""Verify pinned managed-component bytes; never download or modify dependencies."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parent; P=R.parents[1]
lock=json.loads((P/'verification/h13/firmware/managed-dependency-lock.json').read_text(encoding='utf-8'))
errors=[];count=0
for component in lock['components']:
    base=R/'managed_components'/component['name'].replace('/','__')
    for row in component['files']:
        p=base/row['path'];count+=1
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:
            errors.append(str(p.relative_to(P)))
print(json.dumps({'passed':not errors,'files':count,'errors':errors}))
sys.exit(bool(errors))
