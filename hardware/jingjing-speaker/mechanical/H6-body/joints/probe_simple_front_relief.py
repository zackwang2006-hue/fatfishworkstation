from pathlib import Path
import json,hashlib
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1]
def s(p):
 m=trimesh.load_mesh(p,process=True);return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64))),m
front,_=s(D/'joints/output/H6_front_dressed_arm_service.stl');base,bm=s(D/'arm-joints/output/H6_front_torso_arm_mount.stl')
regions=[('L-sleeve',[-40,-2.05,190.15],[-24.1,.10,193.55]),('R-sleeve',[24.1,-2.05,190.15],[40,.10,193.55]),('L-back-shoulder',[-25.55,5.15,215.95],[-24.65,5.7,217.0]),('R-back-shoulder',[24.5,15.85,204.8],[26.2,16.9,205.85])]
rows=[];cut=[]
for name,lo,hi in regions:
 box=mf.Manifold.cube((np.array(hi)-lo).tolist()).translate(lo);q=box^base;v=abs(q.volume());depth=0;bb=None
 if v>1e-8:
  z=q.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=True);_,dist,_=trimesh.proximity.closest_point(bm,np.r_[m.vertices,m.triangles_center,[m.center_mass]]);depth=float(max(dist));bb=m.bounds.tolist()
 rows.append({'name':name,'lo':lo,'hi':hi,'front_removed_mm3':abs((box^front).volume()),'base_cut_mm3':v,'base_max_sampled_depth_mm':depth,'base_intersection_bounds':bb});print(rows[-1],flush=True)
 if v<1e-7:cut.append(box)
out=front-mf.Manifold.batch_boolean(cut,mf.OpType.Add);z=out.to_mesh64();p=D/'joints/construction/H6_front_simple_sleeve_relief.stl';trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False).export(p,file_type='stl_ascii');m=trimesh.load_mesh(p,process=True)
r={'probes':rows,'output':{'path':p.relative_to(B).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'closed':bool(m.is_volume),'components':len(m.split(only_watertight=False)),'volume_mm3':float(m.volume)}};(D/'evidence/simple-front-relief-probe.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(r['output'],flush=True)
