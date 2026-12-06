"""Search body-inward local Mic bundle routing against actual current parts."""
from pathlib import Path
import json,hashlib,sys,shutil,cadquery as cq,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1];OLD=R.parent/'H5-body';sys.path.insert(0,str(OLD))
from wire_geometry import rounded_wire
O=R/'harness-route-trials-waist';O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def manifold(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32))),m.bounds
doc=read(OLD/'harness-report.json');current=read(R/'harness-report.json');obstacles=[];sources=[];allow={tuple(sorted([a['a'],a['b']]))for a in current['intentional_contacts']}
names=[q['name']for q in doc['wire_routes']if'four_wire_bundle'in q['name']]
for rp,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware'),('neck-hardware-report.json','neck-hardware')]:
 p=R/rp;sources.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)})
 for row in read(p)['parts']:
  if row['name']in names or row.get('role')=='integrated_shell_construction_feature':continue
  p=R/folder/(row['name']+'.stl');m,bb=manifold(p);obstacles.append((row['name'],m,bb))
paths=[R/'joints/output/H6_torso_front_with_neck_lock.stl',R/'joints/output/H6_torso_rear_lock_service_slot.stl',OLD/'skin/output/H5_curved_perforated_cover_with_duct.stl',OLD/'skin/output/H5_removable_curved_bezel.stl']
paths += [R/'skin/output/parts'/(n+'.stl')for n in['H6_skirt_leg_installation_clearance','H6_head_rearhair_print_candidate','H6_bang_leftlock_print_candidate','H6_right_frontlock_print_candidate','H6_Left_sleeve_arm_connected_candidate','H6_Right_sleeve_arm_connected_candidate']]
for p in paths:
 assert p.is_file(),p
 m,bb=manifold(p);obstacles.append((p.stem,m,bb));sources.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)})
attempts=[];selected=[]
for name in names:
 route=next(q for q in doc['wire_routes']if q['name']==name);oldp=np.array(route['control_points_mm']);sg=-1 if'MicLeft'in name else 1
 variants=[(None,[sg*10,5,173],[[sg*4.5,0,180],[sg*6,0,186]]),(None,[sg*10,5,173],[[sg*6,-2,180],[sg*8,-2,186]]),(None,[sg*10,5,173],[[sg*6,1,180],[sg*10,1,187]]),(None,[sg*10,5,173],[[sg*6,5,180],[sg*6,5,186]]),(None,[sg*10,5,176],[[sg*13,8,182],[sg*16,6,187]]),(None,[sg*10,5,176],[[sg*13,2,182],[sg*16,2,187]])]
 for index,(p6,p7,extra)in enumerate(variants):
  p=oldp.copy().tolist()
  if p6 is not None:p[6]=p6
  p[7]=p7
  if extra is not None:p[8:8]=extra if isinstance(extra[0],list) else[extra]
  dest=O/(name+'-candidate-'+str(index));dest.mkdir(exist_ok=True)
  try:
   s,route_info=rounded_wire(p,3,1.9);cq.exporters.export(s,str(dest/'route.step'));cq.exporters.export(s,str(dest/'route.stl'),tolerance=.025,angularTolerance=.08);m,bb=manifold(dest/'route.stl')
   hits=[];tiny=[];intentional=[]
   for other,q,ob in obstacles:
    if(np.minimum(bb[1],ob[1])-np.maximum(bb[0],ob[0])<=1e-5).any():continue
    common=m^q;v=abs(common.volume())
    row={'other':other,'intersection_mm3':v}
    if v>.01:
     vertices=common.to_mesh().vert_properties[:,:3];row['bounds_mm']=[vertices.min(0).tolist(),vertices.max(0).tolist()]
    if v>.01:(intentional if tuple(sorted([name,other]))in allow else hits).append(row)
    elif v>1e-7:tiny.append(row)
   item={'name':name,'candidate':index,'control_points_mm':p,'length_mm':route_info['centreline_length_mm'],'hits':hits,'tiny':tiny,'intentional':intentional}
   attempts.append(item);print(json.dumps(item),flush=True)
   if not hits:
    selected.append((name,dest,s,route_info,item));break
  except Exception as e:
   item={'name':name,'candidate':index,'error':str(e),'control_points_mm':p};attempts.append(item);print(json.dumps(item),flush=True)
report={'status':'LOCAL_ROUTE_CANDIDATES_PASS'if len(selected)==2 else'NO_ALL_CLEAR_ROUTE_YET','sources':sources,'attempts':attempts,'selected':[x[4]for x in selected],'source_files_stable':all(sha(H/q['path'])==q['sha256']for q in sources),'limits':['Actual cable diameter/bend radius/crimp/twist/retention is still allocated and unpurchased.','Candidate artwork can change; final frozen full assembly requires independent recheck.','Electrical endpoints, Mic placement, voice circuit and mouth airways remain unchanged.']}
(R/'evidence/mic-bundle-reroute-search.json').write_text(json.dumps(report,indent=2),encoding='utf8')
if '--apply'not in sys.argv or len(selected)!=2 or not report['source_files_stable']:raise SystemExit(0 if len(selected)==2 else 2)
hist=R/'history/mic-bundles-before-body-inward-reroute';hist.mkdir(parents=True,exist_ok=True)
for p in [R/'harness-report.json',H/'requirements/h6-wire-mechanical-spec.json']:
 target=hist/(sha(p)[:12]+'-'+p.name)
 if not target.exists():shutil.copy2(p,target)
for name,dest,s,route_info,item in selected:
 for ext in ['step','stl']:
  target=R/'harness'/(name+'.'+ext);save=hist/(name+'.'+ext)
  if not save.exists():shutil.copy2(target,save)
  shutil.copy2(dest/('route.'+ext),target)
 c=s.Center();bb=s.BoundingBox();row=next(v for v in current['parts']if v['name']==name);row.update(volume_mm3=s.Volume(),com_mm=[c.x,c.y,c.z],bounds_mm=[[bb.xmin,bb.ymin,bb.zmin],[bb.xmax,bb.ymax,bb.zmax]],note='H6 inward reroute avoids actual printable hair at waist. Fixed end points /1.9mm bundle /3mm analytic centreline bend radius unchanged. Physical wire/bend/retention not qualified.')
 route_info['name']=name;i=next(i for i,q in enumerate(current['wire_routes'])if q['name']==name);current['wire_routes'][i]=route_info
current['H6_waist_reroute']={'evidence':'evidence/mic-bundle-reroute-search.json','changed_names':names,'other_58_parts_unchanged':True,'electrical_interfaces_unchanged':True};current['H6_geometry_reuse_note']='All H5 wire geometry reused except two explicitly body-inward Mic main bundles; named routes and local evidence updated.'
(R/'harness-report.json').write_text(json.dumps(current,indent=2),encoding='utf8')
print('APPLIED_TWO_H6_MIC_BUNDLES')
