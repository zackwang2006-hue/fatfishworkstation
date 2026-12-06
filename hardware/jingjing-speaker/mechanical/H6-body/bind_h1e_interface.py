"""Bind reused unchanged electronic geometry to independently equal H1E interface."""
from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parent;H=R.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
old=H/'requirements/h1d-mechanical-interface.json';new=H/'requirements/h1e-mechanical-interface.json'
a=json.loads(old.read_text(encoding='utf-8-sig'));b=json.loads(new.read_text(encoding='utf-8-sig'))
assert a['boards']==b['boards']and a['connector_extras']==b['connector_extras']
history=R/'history/h1e-interface-binding';history.mkdir(parents=True,exist_ok=True)
for n in ['internals-report.json','harness-report.json']:
 p=R/n;dest=history/(sha(p)[:12]+'-'+n)
 if not dest.exists():shutil.copy2(p,dest)
p=R/'internals-report.json';d=json.loads(p.read_text());d.update(revision='H6-P0-H1E-equivalent-native-interface',native_source='requirements/h1e-mechanical-interface.json',native_source_sha256=sha(new))
d['electronic_geometry_generation_interface']={'path':old.relative_to(H).as_posix(),'sha256':sha(old),'note':'Geometry reused from H5; not falsely described as regenerated. Boards and connector extras verified equal to current H1E.'}
for row in d['parts']:
 if row['name'].startswith('PCB_'):row['note']='Original H1D physical outline/holes, verified unchanged against H1E. Copper/mask/paste not represented in this mechanical envelope.'
p.write_text(json.dumps(d,indent=2),encoding='utf8')
p=R/'harness-report.json';d=json.loads(p.read_text());d['native_interface_sha256']=sha(new);d['geometry_generation_native_h1d_sha256']=sha(old);d['validated_current_interface']='requirements/h1e-mechanical-interface.json'
for row in d['base_report_inputs']:row['sha256']=sha(R/row['report'])
p.write_text(json.dumps(d,indent=2),encoding='utf8')
p=H/'requirements/h5-wire-mechanical-spec.json';wire=json.loads(p.read_text());wire.update(revision='H6-H1E-equivalent-geometry-wire-spec',harness_report_sha256=sha(R/'harness-report.json'));wire['FFC']['native_interface_sha256']=sha(new);wire['H6_derivation']={'source_spec_sha256':sha(p),'source_generation_interface_sha256':sha(old),'new_native_interface_sha256':sha(new),'geometry_changed':False,'limitations':'FFC SKU, insertion depth, flex limits, crimps and actual speaker terminals remain unqualified.'}
(H/'requirements/h6-wire-mechanical-spec.json').write_text(json.dumps(wire,indent=2),encoding='utf8')
rep={'status':'PASS_IDENTICAL_BOARDS_AND_CONNECTOR_EXTRAS','old_native_sha256':sha(old),'new_native_sha256':sha(new),'internals_report_sha256':sha(R/'internals-report.json'),'harness_report_sha256':sha(R/'harness-report.json'),'wire_spec_sha256':sha(H/'requirements/h6-wire-mechanical-spec.json'),'physical_component_and_wire_meshes_modified':False}
(R/'evidence/h1e-interface-binding.json').write_text(json.dumps(rep,indent=2),encoding='utf8');print(json.dumps(rep))
