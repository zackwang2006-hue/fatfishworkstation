"""Clear actual steel crossing at the extended lower service lip, and seat cover edge against skirt."""
from pathlib import Path
import numpy as np,trimesh,manifold3d as md,json,hashlib,shutil
R=Path(__file__).resolve().parent;D=R.parent;H=R/'evidence/history-extended-closure-intersections';H.mkdir(exist_ok=True)
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
def expanded(m,delta):
 a=man(m);return md.Manifold.batch_boolean([a,*[a.translate((np.eye(3)[k]*s*delta).tolist())for k in range(3)for s in[-1,1]]],md.OpType.Add)
def save(m,p,label):
 q=m.to_mesh64();a=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);a.merge_vertices(digits_vertex=10);a.export(p,file_type='stl_ascii');a=trimesh.load_mesh(p,process=True);cc=a.split(only_watertight=False);good=[c for c in cc if c.is_volume and c.volume>100];bad=[c for c in cc if c not in good];print(label,a.is_volume,len(cc),[(len(c.faces),float(c.volume))for c in bad],flush=True);assert len(good)==1 and all(abs(c.volume)<.1 for c in bad)
 for i,c in enumerate(bad):c.export(H/(label+f'_residue_{i}.stl'))
 good[0].export(p,file_type='stl_ascii');a=trimesh.load_mesh(p,process=True);assert a.is_volume and len(a.split(only_watertight=False))==1;return a
forkp=D/'support/output/S4_05_hidden_upper_fork.stl';fork=trimesh.load_mesh(forkp);pts=np.vstack([fork.vertices,fork.vertices-[0,50,0]]);sweep=trimesh.convex.convex_hull(pts);cut=expanded(sweep,.08);records=[]
for name in ['H5_curved_perforated_cover_with_duct','H5_removable_curved_bezel']:
 p=R/'output'/(name+'.stl');backup=H/(name+'_before.stl')
 if not backup.exists():shutil.copy2(p,backup)
 base=trimesh.load_mesh(backup);result=md.Manifold.batch_boolean([man(base),cut],md.OpType.Subtract);out=save(result,p,name);records.append({'part':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(out.volume),'removed_mm3':float(base.volume-out.volume),'reason':'Actual steel fork conservative -Y50 sweep +.08mm clears rearward removal and the lower frame-crossing notch.'})
# New curved side extensions meet fixed skirt with explicit clearance, never overlap.
p=R/'output/H5_skirt_shell_clearance.stl';backup=H/'skirt_before_new_edge_seat.stl'
if not backup.exists():shutil.copy2(p,backup)
base=trimesh.load_mesh(backup);cover=trimesh.load_mesh(R/'output/H5_curved_perforated_cover_with_duct.stl');result=md.Manifold.batch_boolean([man(base),expanded(cover,.08)],md.OpType.Subtract);out=save(result,p,'skirt');records.append({'part':p.stem,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(out.volume),'removed_mm3':float(base.volume-out.volume),'reason':'Actual new curved cover edge +.08mm matching hidden skirt seat.'})
(R/'evidence/extended-closure-joints-repair.json').write_text(json.dumps({'status':'REAL_STEEL_NOTCH_AND_CURVED_COVER_SEAT_CLEARED','fork_sha256':hashlib.sha256(forkp.read_bytes()).hexdigest(),'parts':records,'limits':['Fork has genuine crossing notches at lower closure edge; not an ornamental skin leak.','Exact independent static and service tests still required; production gaps and strength remain candidates.']},indent=2));print('EXTENDED_JOINTS_READY',records,flush=True)
