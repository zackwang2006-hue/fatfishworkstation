"""Prospective C1 pose only: exact engineering STEP and actual current character STL."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
import cadquery as cq
import trimesh
import manifold3d as mf
ROOT=Path(__file__).resolve().parent;B=ROOT.parent/'H6-body';PROJ=ROOT.parent.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bind(p):return {'path':str(p.relative_to(PROJ)).replace('\\','/'),'sha256':sha(p)}
def load(p):return json.loads(p.read_text(encoding='utf-8'))
lo=np.array([13.05,10.85,84.35]);hi=np.array([13.95,12.55,85.4]);sz=hi-lo
candidate=cq.Workplane('XY').box(*sz,centered=False).translate(tuple(lo)).val()
cm=mf.Manifold.cube(tuple(sz)).translate(tuple(lo))
idx=load(B/'skin/current-print-parts.json')
checks=[];sources=[];counts={'engineering_considered':0,'engineering_BRep_tests':0,'character_considered':0,'character_mesh_tests':0};excluded=[]
for rel,folder in idx['engineering_reports']:
 p=B/rel;d=load(p);sources.append(bind(p))
 for part in d['parts']:
  name=part['name'];role=part.get('role','physical')
  if role=='integrated_shell_construction_feature' or name=='ENV_MainPower_C1':excluded.append(name);continue
  counts['engineering_considered']+=1
  bounds=np.array(part['bounds_mm']);overlap=np.minimum(hi,bounds[1])-np.maximum(lo,bounds[0])
  if np.any(overlap< -1e-6):continue
  f=B/folder/(name+'.step');s=cq.importers.importStep(str(f)).val();assert s.isValid()
  v=candidate.intersect(s).Volume();counts['engineering_BRep_tests']+=1
  checks.append({'name':name,'method':'actual_STEP_BRep_intersection','source':bind(f),'intersection_mm3':v,'exceeds_0p01':v>.01})
for part in idx['print_parts']:
 f=B/'skin'/part['path']
 if part['id']=='P04':f=ROOT.parent/'H6T-tail/output/H6T_P04_tail_enlarged_R4.stl'
 counts['character_considered']+=1;m=trimesh.load_mesh(f,process=True)
 overlap=np.minimum(hi,m.bounds[1])-np.maximum(lo,m.bounds[0]);sources.append(bind(f))
 if np.any(overlap< -1e-6):continue
 assert m.is_watertight and m.is_winding_consistent
 mm=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,dtype=np.float64),np.asarray(m.faces,dtype=np.uint64)))
 assert mm.status()==mf.Error.NoError
 v=(cm^mm).volume();counts['character_mesh_tests']+=1
 checks.append({'name':part['id']+'_'+part['name'],'method':'actual_closed_STL_Manifold_intersection','source':bind(f),'intersection_mm3':v,'exceeds_0p01':v>.01})
for x in sources:assert sha(PROJ/x['path'])==x['sha256']
r={'status':'PROSPECTIVE_C1_GEOMETRY_SCREEN_NOT_NATIVE_IMPLEMENTATION','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'candidate':{'native_board':'MainPower','side':'B','origin_local_mm':[11.5,13.3],'rotation_deg':270,'world_from_board':[[-1,0,0,25],[0,-1,0,25],[0,0,1,87],[0,0,0,1]],'world_allocated_body_bounds_mm':[lo.tolist(),hi.tolist()],'height_includes_source_max_0p9_plus_installation_0p15_mm':True,'component_code':'C14663','role':'box component allocation, not vendor certified 3D'},'source_interface':bind(PROJ/'requirements/h1e-mechanical-interface.json'),'old_C1_STEP':bind(B/'internals/ENV_MainPower_C1.step'),'counts':counts,'excluded_replaced_or_integrated':excluded,'sources':sources,'checks':checks,'failures':[x for x in checks if x['exceeds_0p01']],'limits':['Only supplied C1 body allocation tested; no native component move or copper/DRC changes made.','Candidate is exact nominal allocated box, not manufacturing/placement tolerance qualification.','No role mesh, engineering part, H6/H6T/H1E file was modified.','Touching own PCB at Z85.4 is nominal surface contact, not counted as a permitted positive overlap.']}
(ROOT/'evidence').mkdir(exist_ok=True);p=ROOT/'evidence/C1-candidate-mechanical-screen.json';p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'counts':counts,'failures':r['failures'],'checks':checks,'sha256':sha(p)},ensure_ascii=True))
