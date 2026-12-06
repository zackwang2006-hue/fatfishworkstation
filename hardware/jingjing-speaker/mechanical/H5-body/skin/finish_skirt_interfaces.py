"""True skirt service shell: explicit physical clearance to final carrier, PCB, harness and closures."""
from pathlib import Path
import json,numpy as np,trimesh,hashlib,manifold3d as md,sys
R=Path(__file__).resolve().parent;D=R.parent;H4=D.parent/'H4-slim';H=R/'evidence/history-skirt-interface';H.mkdir(exist_ok=True)
V=D/'variants/main87-audio106'if '--variant'in sys.argv else D
def man(a):return md.Manifold(md.Mesh64(np.ascontiguousarray(a.vertices,dtype=np.float64),np.ascontiguousarray(a.faces,dtype=np.uint64)))
def mesh(m):
 q=m.simplify(.003).to_mesh64();t=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);t.merge_vertices(digits_vertex=10);return t
def diff(a,b):return mesh(md.Manifold.batch_boolean([man(a),*[man(x)for x in b]],md.OpType.Subtract))
def dilate(a,gap):
 base=man(a);ls=[base]
 for k in range(3):
  for sign in[-1,1]:ls.append(base.translate((np.eye(3)[k]*sign*gap).tolist()))
 return mesh(md.Manifold.batch_boolean(ls,md.OpType.Add))
def box(lo,hi):return trimesh.creation.box(np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(lo)+hi)/2))
shell=trimesh.load_mesh(R/'output/H5_skirt_engineering_shell_ports.stl',process=True);parts=[];inputs=[]
for rp,folder in[(V/'internals-report.json',V/'internals'),(D/'support/cad-report.json',D/'support/output'),(V/'harness-report.json',V/'harness'),(H4/'cover-hardware-report.json',H4/'cover-hardware')]:
 report=json.loads(rp.read_text());inputs.append({'path':str(rp),'sha256':hashlib.sha256(rp.read_bytes()).hexdigest()});parts.extend((folder/(p['name']+'.stl'),p['name'])for p in report['parts'])
for n in['SKIN_H4_curved_perforated_cover_with_duct','SKIN_H4_fixed_curved_lip_with_seats']:parts.append((H4/'skin/output'/(n+'.stl'),n))
for n in['H5_torso_front_integrated_clearance','H5_torso_rear_clearance']:parts.append((R/'output'/(n+'.stl'),n))
cuts=[];rows=[]
for path,name in parts:
 m=trimesh.load_mesh(path,process=True)
 if np.any(np.minimum(m.bounds[1],shell.bounds[1])-np.maximum(m.bounds[0],shell.bounds[0])<=1e-7):continue
 overlap=mesh(md.Manifold.batch_boolean([man(shell),man(m)],md.OpType.Intersect));v=abs(float(overlap.volume))
 if v<=.00001:continue
 gap=.15 if name.startswith(('PCB_','ENV_','H5_Mic'))else .08
 print('CUT',name,v,flush=True);cuts.append(dilate(m,gap));rows.append({'part':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'initial_overlap_mm3':v,'axis_shift_clearance_mm':gap})
# Genuine downward exterior paths after Main moved +2mm; bodies/legs are not cut.
cuts.extend([box([3.38,17.3,44],[21.98,27.9,89]),box([-19,19.85,44],[-6,24.95,89])])
out=diff(shell,cuts);path=R/'output/H5_skirt_shell_clearance.stl';out.export(path,file_type='stl_ascii');q=trimesh.load_mesh(path,process=True);q.export(H/'raw_after_clearance.stl');cc=q.split(only_watertight=False);good=[c for c in cc if c.is_volume and c.volume>1];bad=[c for c in cc if c not in good];print('RELOAD',q.is_volume,'components',len(cc),'main',[(len(c.faces),float(c.volume),c.is_volume)for c in sorted(cc,key=lambda c:abs(c.volume),reverse=True)[:6]],flush=True)
assert len(good)==1 and all(abs(c.volume)<.2 for c in bad),'Nontrivial fragmentation or open boundary; preserve evidence, do not call printable.'
for i,c in enumerate(bad):c.export(H/f'residue_{i}.stl')
good[0].export(path,file_type='stl_ascii');q=trimesh.load_mesh(path,process=True);assert q.is_volume and len(q.split(only_watertight=False))==1
(R/'evidence/skirt-final-clearance-report.json').write_text(json.dumps({'status':'CLOSED_SKIRT_PART_WITH_ACTUAL_HARDWARE_CLEARANCES_CANDIDATE','path':str(path.relative_to(R)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'volume_mm3':float(q.volume),'closed_connected_boundaries':1,'source_reports':inputs,'subtracted_actual_parts':rows,'unattached_slivers_removed':[{'volume_mm3':float(c.volume),'bounds':c.bounds.tolist(),'faces':len(c.faces)}for c in bad],'limits':['Unattached sub-.2mm3 slivers from hardware cutouts were physically removed and archived, not counted as useful parts.','Six-axis shifted clearance is explicit geometry, not a certified isotropic tolerance offset.','Skirt-to-carrier clamping/contact details and full wall-thickness/tolerance verification remain production gates.','Artist apron/ruffle/arms/leg surfaces remain separate open decoration references.']},indent=2));print('SKIRT_READY',q.volume,flush=True)
