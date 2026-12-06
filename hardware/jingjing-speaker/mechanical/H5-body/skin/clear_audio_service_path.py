"""Clear the actual tray, FFC and extended removable bezel swept rearward, from hidden structural skirt only."""
from pathlib import Path
import numpy as np,trimesh,manifold3d as md,json,hashlib,shutil
R=Path(__file__).resolve().parent;D=R.parent;H=R/'evidence/history-audio-service';H.mkdir(exist_ok=True);p=R/'output/H5_skirt_shell_clearance.stl';backup=H/'skirt_before_audio_service.stl'
if not backup.exists():shutil.copy2(p,backup)
spec=[(D/'internals/H4_02_removable_audio_stand_cradle.stl',35),(D/'harness/H5_FFC_20way_fold_envelope.stl',35),(R/'output/H5_removable_curved_bezel.stl',50)]
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
def output(a,path):
 q=a.to_mesh64();m=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);m.merge_vertices(digits_vertex=10);m.export(path,file_type='stl_ascii');return trimesh.load_mesh(path,process=True)
base=trimesh.load_mesh(backup);bm=man(base);cutters=[];records=[]
for path,dist in spec:
 m=trimesh.load_mesh(path);pts=np.vstack([m.vertices,m.vertices+[0,dist,0]]);copies=[pts]
 for k in range(3):
  for s in[-1,1]:copies.append(pts+np.eye(3)[k]*s*.12)
 env=trimesh.convex.convex_hull(np.vstack(copies));cutters.append(man(env));hit=md.Manifold.batch_boolean([bm,man(env)],md.OpType.Intersect);hm=output(hit,H/(path.stem+'_sweep_removed.stl')) if hit.num_tri() else None
 records.append({'part':path.stem,'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'distance_Y_mm':dist,'method':'Convex hull of actual triangle vertices and +Y endpoint; six axis shifts .12mm. Conservative continuous enclosing sweep, not just trajectory samples.','removed_mm3':float(hit.volume()),'removed_bounds_mm':hm.bounds.tolist()if hm is not None else None})
result=md.Manifold.batch_boolean([bm,*cutters],md.OpType.Subtract).simplify(.002);out=output(result,p);cc=out.split(only_watertight=False);print('AUDIO_SERVICE',out.is_volume,len(cc),out.volume,flush=True);good=[c for c in cc if c.is_volume and c.volume>100];bad=[c for c in cc if c not in good];assert len(good)==1 and all(abs(c.volume)<.2 for c in bad)
for i,c in enumerate(bad):c.export(H/f'residue_{i}.stl')
good[0].export(p,file_type='stl_ascii');out=trimesh.load_mesh(p,process=True);assert out.is_volume and len(out.split(only_watertight=False))==1
for row,(path,dist) in zip(records,spec):
 mm=man(trimesh.load_mesh(path));vals=[]
 for y in np.arange(0,dist+.001,.25):vals.append(max(0.,float(md.Manifold.batch_boolean([man(out),mm.translate([0,float(y),0])],md.OpType.Intersect).volume())))
 row['actual_0p25mm_sample_max_overlap_mm3']=max(vals)
rep={'status':'ACTUAL_AUDIO_TRAY_FFC_AND_EXTENDED_BEZEL_REARWARD_ACCESS_STRUCTURAL_SKIRT_CLEARED','source_harness_report_sha256':hashlib.sha256((D/'harness-report.json').read_bytes()).hexdigest(),'source_internals_report_sha256':hashlib.sha256((D/'internals-report.json').read_bytes()).hexdigest(),'source_skirt_sha256':hashlib.sha256(backup.read_bytes()).hexdigest(),'skirt_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(out.volume),'total_removed_mm3':float(base.volume-out.volume),'closed_components':1,'sweeps':records,'residues':[{'faces':len(c.faces),'signed_volume_mm3':float(c.volume)}for c in bad],'limits':['Only engineering skirt is cut, original front legs and skirt retained. Rear source aperture is separately extended under real curved cover.','Full sequence must remove cover and bezel before tray/FFC; connectors/wires disconnected and parked as documented.','Convex enclosing sweeps may remove more hidden material than a minimal exact swept solid; production wall and stress not certified.']};(R/'evidence/audio-service-path-repair.json').write_text(json.dumps(rep,indent=2));print(json.dumps(rep,indent=2),flush=True)
