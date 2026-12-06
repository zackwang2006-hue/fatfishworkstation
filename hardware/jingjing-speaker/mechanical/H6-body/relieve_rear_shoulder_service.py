"""Bounded right inner seam relief from every independently measured contact."""
from pathlib import Path
import json,hashlib
import numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;B=R.parents[1]
C=R/'joints/construction/rear-shoulder-service';C.mkdir(parents=True,exist_ok=True)
rp=B/'verification/h6/body-contact-localization-rear.json'
d=json.loads(rp.read_text('utf8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
sources=[B/p['path'] for p in d['sources']]
for p,row in zip(sources,d['sources']):assert sha(p)==row['sha256']
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError
 return q,m
def save(q,p):
 t=q.to_mesh64();m=trimesh.Trimesh(t.vert_properties[:,:3],t.tri_verts,process=False)
 p.write_text(trimesh.exchange.stl.export_stl_ascii(m),encoding='ascii')
 return trimesh.load_mesh(p,process=True)
boxes=[]
for probe in d['positive_intersection_probes']:
 for piece in probe['pieces']:
  if piece['volume_mm3']>1e-6:
   b=np.array(piece['bounds_mm']).reshape(2,3);b[:,1]-=probe['offset_mm'];boxes.append(b)
a=np.array(boxes);lo=a[:,0].min(0)-.05;hi=a[:,1].max(0)+.05
assert lo[0]>20 and hi[0]<23 and lo[2]>213 and hi[2]<216
cut=mf.Manifold.cube(hi-lo).translate(lo)
rear,rm=load(sources[0]);front,fm=load(sources[1]);out=rear-cut
save(cut,C/'actual_contact_bound_plus0p05_negative.stl')
save(rear^cut,C/'removed_inner_seam.stl')
dest=R/'joints/output/H6_rear_torso_shoulder_service.stl';assert not dest.exists()
saved=save(out,dest);groups=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy')
record={'status':'LOCAL_REAR_SHOULDER_SERVICE_CANDIDATE','sources':[{'path':p.relative_to(B).as_posix(),'sha256':sha(p)}for p in [rp]+sources],
 'contact_pieces':len(boxes),'negative_bounds_mm':[lo.tolist(),hi.tolist()],
 'output':{'path':dest.relative_to(R).as_posix(),'sha256':sha(dest),'closed':bool(saved.is_volume),'components':len(groups),'volume_mm3':float(saved.volume)},
 'removed_volume_mm3':float((rear^cut).volume()),'removed_bounds_mm':list((rear^cut).bounding_box()),
 'bounds_change_mm':(saved.bounds-rm.bounds).tolist(),
 'limits':['The intended CAD edit is one local bounding groove covering the observed failure region with0.05mm allowance. Exact external triangulation identity is not asserted; see the independent actual-file report for numerical retriangulation differences.',
 'Actual finite motion is a geometry check, not a tolerance/strength/physical handling qualification.','Independent final full assembly and source binding remain required.']}
(R/'evidence/rear-shoulder-service-relief.json').write_text(json.dumps(record,indent=2)+'\n','utf8')
assert saved.is_volume and len(groups)==1,'Preserve failed candidate if not one closed piece'
actual,_=load(dest);poses=np.unique(np.r_[np.arange(0,3.0001,.1),np.arange(0,35.0001,.25)])
checks=[]
for t in poses:
 v=abs(float((actual.translate([0,float(t),0])^front).volume()));checks.append({'dy_mm':float(t),'intersection_mm3':v})
record['motion']={'pose_count':len(checks),'max_intersection_mm3':max(p['intersection_mm3']for p in checks),'threshold_mm3':.01,'passed':all(p['intersection_mm3']<=.01 for p in checks),'samples':checks}
record['sources_stable']=all(sha(B/p['path'])==p['sha256']for p in record['sources'])
(R/'evidence/rear-shoulder-service-relief.json').write_text(json.dumps(record,indent=2)+'\n','utf8')
print(json.dumps({k:v for k,v in record.items()if k!='motion'},indent=2),flush=True)
print(json.dumps({k:v for k,v in record['motion'].items()if k!='samples'}),flush=True)
