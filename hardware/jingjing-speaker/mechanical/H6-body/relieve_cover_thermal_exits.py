"""Local underside relief at two upper vents; preserve the remote tail surface.

The original vent opens freely at its left end. A bounded slot-shaped air gap
connects the near roof to that free end; no claimed heat-transfer coefficient.
"""
from pathlib import Path
import json, hashlib
import numpy as np
import trimesh
import manifold3d as mf
R=Path(__file__).resolve().parent;B=R.parents[1]
C=R/'joints/construction/cover-thermal-side-relief';C.mkdir(parents=True,exist_ok=True)
source=R/'skin/output/parts/H6_curved_cover_restored_airways.stl'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(source)=='9ecb7bbb522be7c8223cc44cabc85ee1495a187468a81586aea7ce8ead19cc95'
def solid(m):
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
 assert q.status()==mf.Error.NoError
 return q
def mesh(q):
 t=q.to_mesh64();return trimesh.Trimesh(t.vert_properties[:,:3],t.tri_verts,process=False)
def save(q,p):
 p.write_text(trimesh.exchange.stl.export_stl_ascii(mesh(q)),encoding='ascii')
 return trimesh.load_mesh(p,process=True)
defs_p=B/'mechanical/H5-body/skin/evidence/finished-cover-parts-report.json'
defs=json.loads(defs_p.read_text('utf8'))
npz=B/'mechanical/H4-slim/skin/evidence/curved-cover-closed-blank.npz'
d=np.load(npz);v=d['outer_vertices'];f=d['outer_faces'];n=len(v)
back=v.copy();back[:,1]=-40;counts={};direct={}
for tri in f:
 for a,b in zip(tri,np.roll(tri,-1)):
  key=tuple(sorted((int(a),int(b))));counts[key]=counts.get(key,0)+1;direct[key]=(int(a),int(b))
side=[]
for key,c in counts.items():
 if c==1:
  a,b=direct[key];side.extend([[a,b+n,b],[a,a+n,b+n]])
closed=trimesh.Trimesh(np.vstack([v,back]),np.vstack([f,f[:,::-1]+n,side]),process=True)
if closed.volume<0:closed.invert()
assert closed.is_volume
cap=solid(closed).translate((0,1.10,0))
cuts=[]
for i in [12,15]:
 a=defs['vents'][i];assert a['x']==7
 lo=np.array([a['x']-a['width']/2,-20,a['z']-a['height']/2])
 hi=np.array([a['x']+a['width']/2,60,a['z']+a['height']/2])
 cuts.append(mf.Manifold.cube(hi-lo).translate(lo)^cap)
cut=mf.Manifold.batch_boolean(cuts,mf.OpType.Add)
original=trimesh.load_mesh(source,process=True);q=solid(original)
old_p=B/'mechanical/H5-body/skin/output/H5_curved_perforated_cover_with_duct.stl'
old=solid(trimesh.load_mesh(old_p,process=True))
old_loss=abs((old^cut).volume());assert old_loss<1e-7,old_loss
save(cut,C/'two_vent_underside_negative.stl')
out=q-cut
dest=R/'joints/output/H6_curved_cover_thermal_side_relief.stl'
assert not dest.exists(),'Retain prior candidate before changing a relief'
saved=save(out,dest)
groups=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy')
components=[]
for i,ids in enumerate(groups):
 m=saved.submesh([ids],append=True,repair=False)
 components.append({'id':i,'faces':len(m.faces),'is_volume':bool(m.is_volume),'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist()})
 if len(groups)>1:(C/f'raw_component_{i:03d}.stl').write_text(trimesh.exchange.stl.export_stl_ascii(m),encoding='ascii')
report={'status':'LOCAL_THERMAL_UNDERSIDE_CANDIDATE_REQUIRES_INDEPENDENT_PATH_AND_APPEARANCE_REVIEW',
 'sources':[{'path':p.relative_to(B).as_posix(),'sha256':sha(p)}for p in [source,defs_p,npz,old_p]],
 'output':{'path':dest.relative_to(R).as_posix(),'sha256':sha(dest),'closed':bool(saved.is_volume),'components':components,'volume_mm3':float(saved.volume)},
 'vents':[12,15],'cap_offset_from_original_curved_surface_mm':1.10,
 'removed_volume_mm3':float(q.volume()-out.volume()),'old_engineering_cover_loss_mm3':old_loss,
 'bounds_change_mm':(saved.bounds-original.bounds).tolist(),
 'intent':'Two original5x1.5mm vents: open a shallow channel under thickened decoration to their existing clear left ends. Remote tail, screw seats, original shell and other vents remain untouched.',
 'limits':['No assertion that all vent rays have5mm axial clearance; the two near roofs use side exits.',
 'Air-path continuity, visible surface change, remaining thickness and final assembly must be checked on this exact candidate.',
 'No airflow, natural convection or temperature result is claimed.']}
(R/'evidence/cover-thermal-side-relief.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print(json.dumps(report,indent=2),flush=True)
assert saved.is_volume and len(groups)==1,'No discarded components are allowed'
