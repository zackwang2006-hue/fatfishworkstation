"""Source-bound head revision geometry limits; author check, independent review separate."""
from pathlib import Path
import hashlib,json
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];O=Path(__file__).resolve().parent;P=O/'revision2';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sources=[]
def load(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False,repair=False))==1
 return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def cyl(r,y0,y1,x,z):return mf.Manifold.cylinder(y1-y0,r,r,96).rotate([-90,0,0]).translate([x,y0,z])
names={'core':(D/'hair-joints/output/H6_face_core_with_rear_hair_lock.stl',P/'H6_head_core_hidden_service.stl'),'left':(D/'skin/output/parts/H6_bang_leftlock_pair_ready.stl',P/'H6_front_bang_hidden_service.stl'),'right':(D/'skin/output/parts/H6_right_frontlock_pair_ready.stl',P/'H6_right_frontlock_hidden_service.stl'),'rear':(D/'hair-joints/output/H6_rear_hair_keyed_M2.stl',P/'H6_rear_hair_hidden_service_complete.stl')};items={};deltas=[]
for key,(a,b)in names.items():
 old,new=load(a),load(b);items[key]=(old,new);delta=old-new;added=new-old;deltas.append({'part':key,'original_volume_mm3':float(old.volume()),'new_volume_mm3':float(new.volume()),'removed_mm3':abs(float(delta.volume())),'added_mm3':abs(float(added.volume())),'removed_bounds_mm':list(delta.bounding_box())})
checks=[]
def ck(label,key,region):
 old,new=items[key];a=old^region;b=new^region;removed=abs(float((a-b).volume()));added=abs(float((b-a).volume()));checks.append({'id':label,'part':key,'region_bounds_mm':list(region.bounding_box()),'missing_mm3':removed,'added_mm3':added,'within_0p001_mm3':max(removed,added)<=.001})
ck('CORE_NECK_KEY_AND_M2', 'core',box([-12,-25,219],[12,18,233]))
ck('CORE_REAR_HAIR_KEY_M2', 'core',box([-18,20,246],[18,80,261]))
ck('REAR_HAIR_KEY_M2', 'rear',box([-18,20,246],[18,80,261]))
ck('CORE_FACE_FRONT_Y_LE_MINUS9p05','core',box([-70,-80,219],[70,-9.05,280]))
ck('CORE_FACE_BELOW_Z246p95','core',box([-70,-80,219],[70,20,246.95]))
for x in [-12,12]:ck('LEFT_PEG_'+str(x),'left',cyl(1.1,-17.05,-8.15,x,260))
for z in [248,253]:ck('RIGHT_PEG_'+str(z),'right',cyl(1.,-1.55,4.85,18,z))
ck('CORE_LEFT_MAGNET_BOSS','core',cyl(2.55,-19.8,-15.75,0,264))
ck('CORE_RIGHT_MAGNET_BACK_SEAT','core',cyl(1.76,1.6005,2.2001,18,250.5))
for key,(r,y0,y1,x,z)in [('left',(2.55,-22.2,-19.7,0,264)),('right',(1.8,-1.55,.35,18,250.5))]:ck(key.upper()+'_MAGNET_SEAT',key,cyl(r,y0,y1,x,z))
assert all(sha(B/r['path'])==r['sha256']for r in sources)
r={'scope':'Author explicit protected interface and material-difference screen; independent confirmation and actual exterior rendering remain required.','sources':sources,'part_changes':deltas,'checks':checks,'limits':['The whole artistic Head surface is not unchanged: high rear/side root material is removed to release the pins. Named front/lower face regions are checked separately.','Boolean numeric threshold is explicit; dimensions, magnet adhesive strength, resin stress, fit and durability are not certified.','Locating pegs and neck/rearM2 regions are checked against actual prior solids, not only coordinates or bounding boxes.']};(P/'protected-interfaces-author.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps({'changes':deltas,'failed':[x for x in checks if not x['within_0p001_mm3']]},indent=2),flush=True)
