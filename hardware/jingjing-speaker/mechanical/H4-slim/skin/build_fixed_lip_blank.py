"""Independent closed curved lip under service cover; no source cutting yet."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
from shapely.geometry import Polygon,Point
ROOT=Path(__file__).resolve().parent;d=np.load(ROOT/'evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];f=d['outer_faces'];inner=d['inner_vertices'];nc=61;nr=len(v)//nc
idx=list(range(nc))+[i*nc+nc-1 for i in range(1,nr)]+list(range(nr*nc-2,nr*nc-nc-1,-1))+[i*nc for i in range(nr-2,0,-1)]
boundary=Polygon(v[idx][:,[0,2]]).boundary;c=v[f][:,:,[0,2]].mean(1)
mounts=np.array([[-30,97],[30,97],[-8,158],[8,158]]);mount_radii=np.array([2.5,2.5,3.5,3.5])
chosen=np.array([Point(*p).distance(boundary)<3.2 or np.any(np.linalg.norm(mounts-p,axis=1)<mount_radii) for p in c])
# Resolve vertex-only joins by adding the adjacent original faces, never isolated shards.
for iteration in range(8):
 ed=np.sort(np.vstack([f[chosen][:,[0,1]],f[chosen][:,[1,2]],f[chosen][:,[2,0]]]),axis=1);ee,ct=np.unique(ed,axis=0,return_counts=True);degree=np.bincount(ee[ct==1].ravel(),minlength=len(v));bad=np.where(degree>2)[0]
 if not len(bad):break
 chosen|=np.isin(f,bad).any(1)
assert not len(bad)
ff=f[chosen];used=np.unique(ff);remap=np.full(len(v),-1,dtype=int);remap[used]=np.arange(len(used));ff=remap[ff];back=inner[used].copy();back[:,1]-=.3;front=back.copy();front[:,1]-=2.5;n=len(back)
count={};directions={}
for face in ff:
 for a,b in zip(face,np.roll(face,-1)):
  k=tuple(sorted((int(a),int(b))));count[k]=count.get(k,0)+1;directions[k]=(int(a),int(b))
wall=[]
for k,cnt in count.items():
 if cnt!=1:continue
 a,b=directions[k];wall.extend([[a,b+n,b],[a,a+n,b+n]])
m=trimesh.Trimesh(np.vstack([back,front]),np.vstack([ff,ff[:,::-1]+n,np.array(wall)]),process=True);assert m.is_watertight and m.is_winding_consistent
if m.volume<0:m.invert()
path=ROOT/'output/SKIN_H4_fixed_curved_lip_blank.stl';m.export(path)
cover=trimesh.load_mesh(ROOT/'output/SKIN_H4_curved_cover_closed_blank.stl');hit=trimesh.boolean.intersection([m,cover],engine='manifold')
report={'status':'CLOSED_FIXED_LIP_BLANK_PENDING_CARRIER_AND_FASTENERS','method':'Border3.2mm in projected XZ plus R3.5mount pads; rear face follows cover inner minus0.3mm; thickness2.5mm alongY. Curved blank not ornamental source skin.','cover_to_lip_clearance_Y':.3,'lip_thickness_Y':2.5,'normal_minimum_wall_not_claimed':True,'vertices':len(m.vertices),'faces':len(m.faces),'connected_components':len(m.split()),'watertight':bool(m.is_watertight),'volume_mm3':float(m.volume),'cover_overlap_mm3':float(hit.volume) if len(hit.faces) else 0.0,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'limits':['Carrier join and attachment holes not built into this blank.','Y clearance is not normal clearance; gasket/contact and assembly forces need validation.','Main-lift and tool-access path not validated by lip closure.']}
(ROOT/'evidence/fixed-curved-lip-blank-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');np.savez_compressed(ROOT/'evidence/fixed-curved-lip-blank.npz',vertices=m.vertices,faces=m.faces);print(json.dumps(report,indent=2))
