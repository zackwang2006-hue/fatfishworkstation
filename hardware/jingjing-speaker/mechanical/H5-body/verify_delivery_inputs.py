"""Check current mechanical file bindings without starting any application UI."""
from pathlib import Path
import json,hashlib,trimesh
R=Path(__file__).resolve().parent;H=R.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sources=[('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]
rows=[]
for rp,folder in sources:
 for item in json.loads((R/rp).read_text(encoding='utf8'))['parts']:
  p=R/folder/(item['name']+'.stl');m=trimesh.load_mesh(p,process=True);rows.append(dict(name=item['name'],role=item.get('role'),watertight=bool(m.is_watertight),winding=bool(m.is_winding_consistent),sha256=sha(p)))
assert all(q['watertight']and q['winding']for q in rows)
checks=[];nsha=sha(H/'requirements/h1d-mechanical-interface.json')
ir=json.loads((R/'internals-report.json').read_text());hr=json.loads((R/'harness-report.json').read_text());assert ir['native_source_sha256']==hr['native_interface_sha256']==nsha
checks.append('Internal parts and cable geometry bind the same current native mechanical interface.')
for p in hr['base_report_inputs']:assert sha(R/p['report'])==p['sha256']
co=json.loads((R/'combined-assembly-report.json').read_text());assert sha(R/co['file'])==co['sha256'];assert co['parts']==co['STEP_reread_solids']==305
for s in co['sources']:assert sha(R/s['report'])==s['sha256']
checks.append('Combined STEP binds current five engineering reports and has305 reread solids.')
skin=R/'skin';d=json.loads((skin/'delivery-manifest.json').read_text())
for row in d['current_files']:assert sha(skin/row['path'])==row['sha256'],row['path']
assembly=json.loads((skin/'evidence/H5-source-assembly.json').read_text())
for source in assembly['root_report_inputs']:assert sha(R/source['path'])==source['sha256'],source['path']
checks.append('Frozen rendered character assembly binds current engineering reports; every skin delivery file hash matches.')
wr=json.loads((H/'requirements/h5-wire-mechanical-spec.json').read_text());assert wr['harness_report_sha256']==sha(R/'harness-report.json');assert wr['FFC']['native_interface_sha256']==nsha
checks.append('Wire specification binds current cable geometry and connector positions.')
out=dict(status='PASS_CURRENT_REFERENCED_ENGINEERING_STL_AND_DELIVERY_BINDINGS',parts=len(rows),rows=rows,checks=checks,native_interface_sha256=nsha,limits=['This includes declared occupied envelopes; it does not certify actual component geometry or printing.','Full decorative figure manufacture and physical tests remain separate gates.','Native electrical route completion is not inferred from matching mechanical placement.'])
p=R/'evidence/current-engineering-stl-closure.json'
if p.exists():
 old=R/'history'/('engineering-input-verification-'+sha(p)+'.json')
 if not old.exists():old.write_bytes(p.read_bytes())
p.write_text(json.dumps(out,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in out.items()if k!='rows'}))
