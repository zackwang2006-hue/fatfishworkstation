from pathlib import Path
import json,trimesh,manifold3d as mf,numpy as np,hashlib
R=Path(__file__).resolve().parent; B=R.parent; H=R.parents[2];V=R/'trial-08';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 t=trimesh.load_mesh(p,process=True);return mf.Manifold(mf.Mesh(np.array(t.vertices,np.float32),np.array(t.faces,np.uint32))),t
subjects={}
for side in ['Left','Right']:
 p=R/f'output/H6_{side}_arm_two_key_M2.stl';subjects[side]=load(p)
subjects['new_front']=load(R/'output/H6_front_torso_arm_mount.stl')
for side in ['Left','Right']:
 for what in ['M2_nut','M2x6_screw']:
  subjects[side+'_'+what]=load(V/f'construction/{side}_{what}.stl')
oldfront,_=load(B/'joints/output/H6_torso_front_with_neck_lock.stl')
# Only changed front volume need collision audit; pre-existing attached/integrated solids are separately labeled.
# Full final front tested; integrated source construction features explicitly excluded below.
records=[];obstacles=[]
for report,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware'),('neck-hardware-report.json','neck-hardware')]:
 p=B/report;j=json.loads(p.read_text());records.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)})
 for row in j['parts']:
  if row.get('role')in ['construction','integrated_shell_construction_feature']:continue
  q=B/folder/(row['name']+'.stl')
  if not q.exists():continue
  # Already integrated cradle features not separate obstacles; evaluate new material to avoid baseline overlap noise.
  obstacles.append((row['name'],q))
hits=[];tested=0;near=[]
for n,(a,at) in subjects.items():
 for nn,p in obstacles:
  t=trimesh.load_mesh(p,process=True)
  gap=np.maximum(t.bounds[0]-at.bounds[1],at.bounds[0]-t.bounds[1]);d=max(gap)
  if d>1:continue
  b,_=load(p);v=abs((a^b).volume());tested+=1
  if v>.01:hits.append({'subject':n,'obstacle':nn,'intersection_mm3':v})
  near.append({'subject':n,'obstacle':nn,'bbox_axis_gap_mm':float(d),'intersection_mm3':v})
print(json.dumps({'tested':tested,'hits':hits},indent=2))
(R/'evidence/final-obstacle-screen.json').write_text(json.dumps({'sources':records,'final_parts':[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in (R/'output').glob('*.stl')],'tested_pairs':tested,'collision_threshold_mm3':.01,'hits':hits,'near':near},indent=2))
