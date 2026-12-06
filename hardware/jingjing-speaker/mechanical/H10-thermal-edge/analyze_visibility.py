from pathlib import Path
import json,hashlib
import numpy as np
import trimesh
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
(ROOT/'evidence').mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=json.loads((PROJ/'mechanical/H8-print-prep/part-inspection-plan.json').read_text(encoding='utf-8'))
thinpath=PROJ/'mechanical/H8-print-prep/thin-feature-review/upper_thermal_relief_edges.json'
thin=json.loads(thinpath.read_text(encoding='utf-8'))
small=sorted([p for p in thin['probes'] if p['normal_chord_mm']<.3],key=lambda a:a['normal_chord_mm'])
origins=np.array([p['exit_point_world_mm'] for p in small])
dirs=np.array([[0,1,0],[.5,.8660254,0],[-.5,.8660254,0],[0,.9396926,.3420201],[0,.9396926,-.3420201],[0,0,1.]])
dirs/=np.linalg.norm(dirs,axis=1)[:,None]
rows=[{'source_probe':p,'exit_surface_witness_mm':origins[i].tolist(),'outward_views':[]} for i,p in enumerate(small)]
hits={};sources=[]
for part in plan['parts']:
 if not part['id'].startswith('P'):continue
 path=PROJ/part['source']['path_from_project_root'];assert sha(path)==part['source']['sha256'];sources.append({'id':part['id'],'path':str(path.relative_to(PROJ)).replace('\\','/'),'sha256':sha(path)})
 m=trimesh.load_mesh(path,process=True)
 rr=np.repeat(origins,len(dirs),axis=0);dd=np.tile(dirs,(len(origins),1));rr+=dd*.002
 loc,ri,ti=m.ray.intersects_location(rr,dd,multiple_hits=True)
 for pt,j in zip(loc,ri):
  dist=float(np.linalg.norm(pt-rr[j]));key=int(j)
  if dist<.004:continue
  if key not in hits or dist<hits[key]['distance_mm']:hits[key]={'part':part['id'],'distance_mm':dist,'point_mm':pt.tolist()}
 if part['id']=='P04':
  target=m;normals=m.face_normals
  for i,p in enumerate(small):rows[i]['exit_face_normal']=normals[p['exit_triangle']].tolist()
 print('Probed',part['id'],flush=True)
for i,row in enumerate(rows):
 for j,d in enumerate(dirs):row['outward_views'].append({'direction':d.tolist(),'nearest_hit':hits.get(i*len(dirs)+j)})
# Vertical scan at the critical x gives finite candidate retreat distances.
critical=np.array([7.8157868944172515,15.345382358231952,155.25])
ys=np.linspace(13.5,16.2,109);pts=np.column_stack([np.full(len(ys),critical[0]),ys,np.full(len(ys),155.2501)])
loc,ri,ti=target.ray.intersects_location(pts,np.tile([0,0,1],(len(pts),1)),multiple_hits=True)
roof={}
for pt,i in zip(loc,ri):
 if pt[2]<156.7:roof[int(i)]=min(float(pt[2]),roof.get(int(i),np.inf))
inside=target.contains(pts)
scan=[{'Y_mm':float(y),'probe_starts_inside_material':bool(inside[i]),'first_surface_Z_mm':roof.get(i),'vertical_material_interval_mm':None if i not in roof or not inside[i] else roof[i]-155.25} for i,y in enumerate(ys)]
report={'status':'FINITE_VIEW_AND_REAL_ROOF_ANALYSIS_NOT_ALL_ANGLE_VISIBILITY_PROOF','sources':sources,'thin_source':{'path':str(thinpath.relative_to(PROJ)).replace('\\','/'),'sha256':sha(thinpath)},'probe_count':len(rows),'rays_per_probe':len(dirs),'rays_start_offset_mm':.002,'ignore_near_numerical_hit_below_mm':.004,'probes':rows,'critical_vertical_roof_scan':scan,'limits':['Rays are selected finite directions; a hidden hit is not permission to change every exterior face.','No texture-based hiding and no current part modified.']}
(ROOT/'evidence/thermal-visibility-and-roof.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'first_probe':rows[0],'roof_at_or_above_0p3':next((r for r in reversed(scan) if r['vertical_material_interval_mm'] is not None and r['vertical_material_interval_mm']>=.3),None)},indent=2))
