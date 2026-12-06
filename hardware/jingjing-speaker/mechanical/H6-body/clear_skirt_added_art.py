"""Preserve skirt structure while clearing added clothing from real mechanisms."""
from pathlib import Path
import json,hashlib,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1];C=R/'joints/construction/skirt-art-clearance';C.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 q=mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)));assert q.status()==mf.Error.NoError
 return q,m.bounds
def export(p,q):
 a=q.to_mesh();m=trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=True);m.export(p)
 m=trimesh.load_mesh(p,process=True)
 return {'path':p.relative_to(H).as_posix(),'sha256':sha(p),'closed':bool(m.is_volume),'components':len(m.split(only_watertight=False)),'volume_mm3':float(m.volume),'com_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist()}
def bb_overlap(a,b):return np.all(np.minimum(a[1],b[1])-np.maximum(a[0],b[0])>1e-6)
src=R/'joints/output/H6_skirt_hand_service_clearance.stl';assert sha(src)=='f2f8ea48442d328b6cdce352bd9893712257643b5682ace431854acdc90787f5'
bp=R/'skin/output/parts/H6_skirt_leg_installation_clearance.stl';current,bb=load(src);base,_=load(bp);original=current
print('PARTITIONING_PROTECTED_BASE_AND_ADDED_ART',flush=True)
protected=current^base;added=current-base
audit=H/'verification/h6/arm-dressed-skirt-static-independent.json';doc=read(audit)
sources=[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in [src,bp,audit]]
parts={}
for row in doc['sources']:
 p=H/row['path']
 if p.suffix!='.stl' or p==src:continue
 assert sha(p)==row['sha256'],p
 if p.stem in parts:continue
 q,bbq=load(p);parts[p.stem]=(q,bbq,p);sources.append(row)
operations=[]
def clear(label,name,delta=(0,0,0),initial=(0,0,0),allowance=.2):
 global added
 q,ob,p=parts[name];delta=np.asarray(delta,float);initial=np.asarray(initial,float)
 bounds=np.array([np.minimum(ob[0]+initial,ob[0]+initial+delta)-allowance,np.maximum(ob[1]+initial,ob[1]+initial+delta)+allowance])
 if not bb_overlap(bb,bounds):return
 # Exact box rejection prevents dozens of irrelevant Minkowski operations.
 boundsbox=mf.Manifold.cube(bounds[1]-bounds[0]).translate(bounds[0])
 if abs((added^boundsbox).volume())<1e-7:return
 if np.linalg.norm(delta)==0 and abs((added^q).volume())<.01:return
 simplified=q.simplify(.005)
 low=np.minimum(delta,0)-allowance;dims=np.abs(delta)+2*allowance
 print('CLEARING',label,name,flush=True)
 sweep=simplified.translate(initial).minkowski_sum(mf.Manifold.cube(dims).translate(low))
 # Positive protected base includes old solid interfaces. Only additional art
 # is eligible for trimming; hand cuts already removed from current stay empty.
 removed=added^sweep;v=abs(removed.volume())
 if v<1e-7:return
 added=added-sweep
 namefile=f'{len(operations):03}_{label}_{name}'
 ex=export(C/(namefile+'_removed.stl'),removed)
 operations.append({'label':label,'name':name,'source_sha256':sha(p),'translation_mm':delta.tolist(),'initial_mm':initial.tolist(),'axis_allowance_mm':allowance,'cutter_simplification_mm':.005,'removed_mm3':v,'protected_base_lost_mm3':abs((removed^base).volume()),'removed_geometry':ex})
 print('REMOVED',name,v,flush=True)
for row in doc['static_hits']:
 if row['a']=='H6_skirt_hand_service_clearance':clear('static',row['b'])
for name,dy in [('H5_curved_perforated_cover_with_duct',50),('H5_removable_curved_bezel',50),('H6_rear_torso_arm_service',35)]:clear('service',name,(0,dy,0))
for name in list(parts):
 if name.startswith(('ENV_AudioFrontEnd_','PCB_AudioFrontEnd','H4_02_','H4_14_','H4_15_','S4_21_upper_M3_nut_'))or name=='H5_FFC_20way_fold_envelope':clear('audio_exit',name,(0,35,0))
 if name.startswith(('ENV_MainPower_','PCB_MainPower')):
  clear('main_nudge',name,(0,-.5,0))
  clear('main_lift',name,(0,0,16.5),(0,-.5,0))
  clear('main_exit',name,(0,65.5,0),(0,-.5,16.5))
current=protected+added
raw=export(C/'H6_skirt_art_after_hardware_raw.stl',current)
fragments=[]
for i,q in enumerate(sorted(current.decompose(),key=lambda s:abs(s.volume()),reverse=True)[1:],1):fragments.append(export(C/f'H6_skirt_art_trim_fragment_{i}.stl',q))
out=R/'joints/output/H6_skirt_hardware_service_clearance.stl';part=export(out,current)
hits=[];tiny=[]
for name,(q,ob,p)in parts.items():
 if not bb_overlap(bb,ob):continue
 v=abs((current^q).volume())
 if v>.01:hits.append({'other':name,'intersection_mm3':v})
 elif v>1e-7:tiny.append({'other':name,'intersection_mm3':v})
rep={'status':'SKIRT_ADDED_ART_LOCAL_STATIC_PASS'if not hits and part['closed']and part['components']==1 else'SKIRT_ADDED_ART_REPAIR_REQUIRES_REVIEW','sources':sources,'source_files_stable':all(sha(H/x['path'])==x['sha256']for x in sources),'part':part,'raw':raw,'fragments':fragments,'operations':operations,'removed_mm3':abs((original-current).volume()),'protected_base_removed_mm3':abs(((original-current)^base).volume()),'unexpected_added_mm3':abs((current-original).volume()),'static_hits_over0p01_mm3':hits,'small_static_intersections':tiny,'limits':['Cuts apply only to added clothing outside the protected engineering skirt; earlier hand/leg relief remains empty.','Service cutters reference the named frozen mechanical cover/body parts. Final dressed cover, torso and hair must be independently rechecked.','Continuous Minkowski cutter used with0.005mm simplification and0.2mm axis-aligned allowance; sampled actual moving assembly is still required.','Static and service tool geometry does not qualify actual tolerances, strength, sound or airflow.']}
(R/'evidence/skirt-added-art-hardware-clearance.json').write_text(json.dumps(rep,indent=2),encoding='utf8')
print(json.dumps({'status':rep['status'],'part':part,'removed_mm3':rep['removed_mm3'],'protected_base_lost':rep['protected_base_removed_mm3'],'fragments':fragments,'hits':hits,'sources_stable':rep['source_files_stable']}),flush=True)
