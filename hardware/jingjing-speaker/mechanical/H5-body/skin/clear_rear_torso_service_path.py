"""Remove actual localized withdrawal undercuts from the rear torso, preserving decorative silhouette."""
from pathlib import Path
import trimesh,numpy as np,manifold3d as md,json,hashlib,shutil
R=Path(__file__).resolve().parent;p=R/'output/H5_torso_rear_clearance.stl';fp=R/'output/H5_torso_front_integrated_clearance.stl';H=R/'evidence/history-rear-torso-undercut';H.mkdir(exist_ok=True);backup=H/'rear_before_service_clearance.stl'
if not backup.exists():shutil.copy2(p,backup)
rear=trimesh.load_mesh(backup);front=trimesh.load_mesh(fp)
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
def mesh(m):
 a=m.to_mesh64();q=trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False);q.merge_vertices(digits_vertex=10);return q
def box(lo,hi):return trimesh.creation.box(np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(lo)+hi)/2))
fm=man(front);rm=man(rear);collisions=[];cuts=[]
for y in np.arange(0,8.001,.1):
 o=md.Manifold.batch_boolean([rm,fm.translate([0,-float(y),0])],md.OpType.Intersect)
 if o.volume()>.0001:
  q=mesh(o);collisions.append({'pull_Y':float(y),'overlap_in_rear_coordinates_mm3':float(o.volume()),'bounds':q.bounds.tolist()})
  for c in q.split(only_watertight=False):
   if abs(c.volume)>.00001:cuts.append(man(box(c.bounds[0]-.15,c.bounds[1]+.15)))
print('REAR_UNDERCUTS',len(collisions),len(cuts),flush=True);result=md.Manifold.batch_boolean([rm,*cuts],md.OpType.Subtract).simplify(.003);out=mesh(result);out.export(p,file_type='stl_ascii');q=trimesh.load_mesh(p,process=True);print('REAR_PATH_RELOAD',q.is_volume,len(q.split(only_watertight=False)),q.volume);assert q.is_volume and len(q.split(only_watertight=False))==1
tests=[];new=man(q)
for y in np.arange(0,35.001,.25):tests.append({'Y':float(y),'overlap_mm3':max(0,float(md.Manifold.batch_boolean([new.translate([0,float(y),0]),fm],md.OpType.Intersect).volume()))})
rep={'status':'LOCAL_REAR_TORSO_UNDERCUTS_REMOVED_FOR_REARWARD_SERVICE','before_sha256':hashlib.sha256(backup.read_bytes()).hexdigest(),'front_sha256':hashlib.sha256(fp.read_bytes()).hexdigest(),'rear_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'actual_collision_samples':collisions,'clearance_around_each_collision_island_bbox_mm':.15,'removed_volume_mm3':float(rear.volume-q.volume),'final_volume_mm3':float(q.volume),'closed_components':1,'actual_0p25mm_path_recheck':tests,'maximum_overlap_mm3':max(t['overlap_mm3']for t in tests),'limits':['Localized finite-step geometric path check, not manufacturing tolerance or hand/tool approval.','Original decorative layer/hair extraction remains separate.']};(R/'evidence/rear-torso-service-path-repair.json').write_text(json.dumps(rep,indent=2));print('REAR_PATH_READY',rep['maximum_overlap_mm3'],rep['removed_volume_mm3'],flush=True)
