"""Actual R4 root/cover-interface identity and bounded wall-chord sensitivity."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np,trimesh
B=Path(__file__).resolve().parents[3];R=Path(__file__).resolve().parents[1];O=R/'verification';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
newp=R/'output/H6T_P04_tail_enlarged_R4.stl';oldp=B/'mechanical/H6-body/skin/output/parts/H6_rear_cover_final.stl';wp=R/'evidence/P04-vertex-warp-R4.npz';dp=B/'mechanical/H5-body/skin/evidence/finished-cover-parts-report.json'
assert sha(newp)=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7';src=[{'path':p.relative_to(B).as_posix(),'sha256':sha(p)}for p in [newp,oldp,wp,dp]]
d=np.load(wp);v=d['source_vertices_mm'];w=d['target_vertices_mm'];f=d['faces'];changed=np.linalg.norm(w-v,axis=1)>1e-10;mask=v[:,0]+v[:,1]<=50
root={'old_coordinate_rule':'X+Y<=50mm fixed region including tail root','vertices':int(mask.sum()),'exactly_unchanged':bool(np.array_equal(v[mask],w[mask]))}
defs=json.loads(dp.read_text('utf8'));fm=changed[f].any(1);regions=[]
for a in defs['mounts']:
 tri=v[f];lo=np.array([a['x']-3.5,-20,a['z']-3.5]);hi=np.array([a['x']+3.5,60,a['z']+3.5]);sel=np.all(tri.max(1)>=lo,1)&np.all(tri.min(1)<=hi,1)
 regions.append({'axis_x_z_mm':[a['x'],a['z']],'inspection_box_mm':[lo.tolist(),hi.tolist()],'faces':int(sel.sum()),'changed_faces':int((sel&fm).sum())})
old=trimesh.load_mesh(oldp,process=True);new=trimesh.load_mesh(newp,process=True)
ids=np.flatnonzero(fm&(old.area_faces>1e-4)&(new.area_faces>1e-4));rng=np.random.default_rng(6107);ids=np.sort(rng.choice(ids,min(len(ids),800),replace=False))
def chord(m):
 orig=m.triangles_center[ids]-m.face_normals[ids]*.002;dirs=-m.face_normals[ids];loc,ri,_=m.ray.intersects_location(orig,dirs,multiple_hits=True);vals=np.full(len(ids),np.nan)
 for p,i in zip(loc,ri):
  dist=float((p-orig[i])@dirs[i])+.002
  if dist>.005 and dist<30 and (not np.isfinite(vals[i])or dist<vals[i]):vals[i]=dist
 return vals
a=chord(old);b=chord(new);valid=np.isfinite(a)&np.isfinite(b);ratio=np.divide(b,a,out=np.full(len(a),np.nan),where=valid);worst=np.argsort(np.where(valid,ratio,np.inf))[:12]
rows=[{'face':int(ids[i]),'source_center_mm':old.triangles_center[ids[i]].tolist(),'new_center_mm':new.triangles_center[ids[i]].tolist(),'old_inward_ray_chord_mm':float(a[i]),'new_inward_ray_chord_mm':float(b[i]),'ratio':float(ratio[i])}for i in worst if valid[i]]
out={'scope':'Root/interface exact identity plus finite wall-chord screen; not print strength qualification','source_bindings':src,'root_region':root,'four_fastener_regions':regions,'root_connected_scope':'Actual single closed connected STL with unchanged root-region vertices and topology, as separately verified by R4-shape-independent. This proves no detached geometric root, not stress capacity.','chord_samples':len(ids),'valid_paired_chords':int(valid.sum()),'old_min_chord_mm':float(np.nanmin(a)),'new_min_chord_mm':float(np.nanmin(b)),'new_below0p4_while_old_atleast0p4_count':int(((b<.4)&(a>=.4)&valid).sum()),'lowest_chord_ratios':rows,'passed_root_and_mount_identity':root['exactly_unchanged']and all(x['changed_faces']==0 for x in regions),'limits':['Inward normal chord is a finite local thickness proxy. Curvature, a cavity, a grazing surface or a thin feature in another direction can bias it; no whole-field minimum thickness or printable-wall approval.','A larger tail increases lever load at the retained root; material,orientation,support removal,adhesion and handling strength remain untested.','The0.4mm marker is a comparative review flag, not a universal printer capability.'],'all_sources_stable':all(sha(B/x['path'])==x['sha256']for x in src),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
p=O/'R4-root-preservation-independent.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n','utf8');print(json.dumps({'root_mount':out['passed_root_and_mount_identity'],'chords':out['valid_paired_chords'],'old_min':out['old_min_chord_mm'],'new_min':out['new_min_chord_mm'],'new_sub0p4':out['new_below0p4_while_old_atleast0p4_count']}),flush=True)
