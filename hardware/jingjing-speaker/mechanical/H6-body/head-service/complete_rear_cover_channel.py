"""One full-path-derived, three-window relief; frozen front modules stay fixed."""
from pathlib import Path
import hashlib,json
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];O=Path(__file__).resolve().parent/'revision2';C=O/'construction';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sources=[]
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume;sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def save(q,p):
 z=q.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False);m.export(p,file_type='stl_ascii')
rear=load(O/'H6_rear_hair_hidden_service.stl');cover=load(D/'skin/output/parts/H6_curved_cover_lower_panel_service.stl');rows=[]
windows=[('left_lower',[-32.75,13.1,145.4],[-31.0,14.9,147.6]),('right_lower',[30.9,13.1,145.4],[32.1,14.9,147.6]),('left_upper',[-36.85,9.5,149.0],[-35.5,10.9,150.5])]
for name,lo,hi in windows:
 seed=cover^box([lo[0]-.03,0,lo[2]-.03],[hi[0]+.03,80,hi[2]+.03]);negative=seed.minkowski_sum(box([-.03,-45.03,-.03],[.03,.03,.03]))^box(lo,hi);cut=rear^negative;v=float(cut.volume());assert v>=-1e-8 and v<5,(name,v)
 save(cut,C/(name+'_actual_removed.stl'));save(negative,C/(name+'_continuous_channel_negative.stl'));rear=rear-negative;rows.append({'window':name,'bounds_mm':[lo,hi],'actual_removed_mm3':v,'actual_removed_bounds_mm':list(cut.bounding_box()),'method':'Actual cover within source window swept continuously-45mmY with0.03mm box clearance, then bounded to the explicit inner-curl window.'});print(rows[-1],flush=True)
raw=C/'H6_rear_hair_complete_raw.stl';save(rear,raw);m=trimesh.load_mesh(raw,process=True);ss=sorted(m.split(only_watertight=False,repair=False),key=lambda q:len(q.faces),reverse=True);assert ss[0].is_volume;residue=[]
for i,q in enumerate(ss[1:],1):
 p=C/f'rear_complete_inner_trim{i:02}.stl';q.export(p,file_type='stl_ascii');r={'path':p.relative_to(B).as_posix(),'sha256':sha(p),'area_mm2':float(q.area),'signed_volume_mm3':float(q.volume),'closed':bool(q.is_volume),'bounds_mm':q.bounds.tolist(),'faces':len(q.faces)};residue.append(r)
 assert (q.area==0 and q.volume==0)or(q.is_volume and q.volume<.001 and max(q.extents)<.4),r
out=O/'H6_rear_hair_hidden_service_complete.stl';assert not out.exists();ss[0].export(out,file_type='stl_ascii');m=trimesh.load_mesh(out,process=True);_,c=np.unique(np.sort(m.edges,axis=1),axis=0,return_counts=True);assert m.is_volume and len(m.split(only_watertight=False,repair=False))==1 and np.all(c==2)
rec={'status':'BOUNDED_FULL_PATH_REAR_CHANNEL_CANDIDATE_AWAITING_INDEPENDENT_SERVICE','sources':sources,'localization_source':{'path':(O/'rear-cover-full-path-diagnostic.json').relative_to(B).as_posix(),'sha256':sha(O/'rear-cover-full-path-diagnostic.json')},'windows':rows,'explicit_inner_finishing_residues':residue,'output':{'path':out.relative_to(B).as_posix(),'sha256':sha(out),'faces':len(m.faces),'volume_mm3':float(m.volume),'single_closed_all_edges_two':True},'limits':['Bounded inner-return material removed; actual exterior/strength/printing and full path independent verification remain separate.','No front module, core, P01/P02/P04 or hardware file edited.']};(O/'complete-rear-channel-author.json').write_text(json.dumps(rec,indent=2)+'\n','utf8');print(rec['output'],flush=True)
