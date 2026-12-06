"""Small original-contour cover edge extensions over the true tray-ear exit, not a larger body."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib,shutil,manifold3d as md
from scipy.interpolate import LinearNDInterpolator
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';H=R/'evidence/history-tray-ear-cover';H.mkdir(exist_ok=True)
scope={'__file__':str(H4/'skin/probe_compact.py')};src=(H4/'skin/probe_compact.py').read_text();exec(compile(src.split('boards=[]')[0],scope['__file__'],'exec'),scope);cross=scope['cross']
d=np.load(H4/'skin/evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];inn=d['inner_vertices'];grid=v.reshape(-1,61,3);ig=inn.reshape(-1,61,3);zz=grid[:,0,2];oldwidth=grid[:,-1,0];interp=LinearNDInterpolator(v[:,[0,2]],v[:,1]);ii=LinearNDInterpolator(inn[:,[0,2]],inn[:,1])
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
def gridmesh(a,b):
 nr,nc,_=a.shape;a=a.reshape(-1,3);b=b.reshape(-1,3);n=len(a);f=[]
 for i in range(nr-1):
  for j in range(nc-1):
   k=i*nc+j;f.extend([[k,k+nc,k+1],[k+1,k+nc,k+nc+1]])
 bd=list(range(nc))+[i*nc+nc-1 for i in range(1,nr)]+list(range(n-2,n-nc-1,-1))+[i*nc for i in range(nr-2,0,-1)];w=[]
 for c,e in zip(bd,bd[1:]+bd[:1]):w.extend([[c,e,e+n],[c,e+n,c+n]])
 m=trimesh.Trimesh(np.vstack([a,b]),np.vstack([f,np.array(f)[:,::-1]+n,w]),process=True);m.fix_normals();assert m.is_volume;return m
patches=[];profiles=[]
for side in[-1,1]:
 out=[];inside=[]
 for z in np.arange(102,113.001,.25):
  ow=float(np.interp(z,zz,oldwidth));nw=max(ow+.1,float(np.interp(z,[102,106,110.5,113],[33,32.2,32.2,float(np.interp(113,zz,oldwidth))])))
  yr=float(np.interp(z,zz,grid[:,0 if side<0 else -1,1]));ir=float(np.interp(z,zz,ig[:,0 if side<0 else -1,1]));base=cross(z,side*ow)['rear'];a=[];b=[]
  for x in np.linspace(ow-.35,nw,13)*side:
   if abs(x)<ow-1e-6:y=float(interp(x,z));yi=float(ii(x,z))
   else:dy=cross(z,x)['rear']-base;y=yr+dy;yi=ir+dy
   a.append([x,y,z]);b.append([x,yi,z])
  out.append(a);inside.append(b)
  if side==1:profiles.append([float(z),ow,nw])
 patches.append(gridmesh(np.array(out),np.array(inside)))
p=R/'output/H5_curved_perforated_cover_with_duct.stl';backup=H/'cover_before_ear_extensions.stl'
if not backup.exists():shutil.copy2(p,backup)
old=trimesh.load_mesh(backup);m=md.Manifold.batch_boolean([man(old),*[man(x)for x in patches]],md.OpType.Add).simplify(.001);q=m.to_mesh64();out=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);out.merge_vertices(digits_vertex=10);out.export(p,file_type='stl_ascii');out=trimesh.load_mesh(p,process=True);cc=out.split(only_watertight=False);good=[c for c in cc if c.is_volume and c.volume>100];bad=[c for c in cc if c not in good];print('EAR_COVER',out.is_volume,len(cc),[(len(c.faces),float(c.volume))for c in bad],flush=True);assert len(good)==1 and all(abs(c.volume)<.1 for c in bad)
for i,c in enumerate(bad):c.export(H/f'residue_{i}.stl')
good[0].export(p,file_type='stl_ascii');out=trimesh.load_mesh(p,process=True);assert out.is_volume and len(out.split(only_watertight=False))==1
rep={'status':'CURVED_COVER_LOCAL_SIDE_EDGES_EXTENDED_OVER_TRAY_EAR_SERVICE_EXIT','Z_range':[102,113],'halfwidth_profile_Z_old_new':profiles,'method':'Continue measured source rear-Y difference from each original cover edge; original lower4 screw seats and grille unchanged.','cover_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(out.volume),'added_volume_mm3':float(out.volume-old.volume),'closed_components':1,'limits':['No widening of original source body; source rear window must correspond to new coverage.','Complete static/removal checks and manufacturing remain separate.']};(R/'evidence/tray-ear-cover-extension.json').write_text(json.dumps(rep,indent=2));rrp=R/'evidence/finished-cover-parts-report.json';rr=json.loads(rrp.read_text());rr.update({'cover_sha256':rep['cover_sha256'],'cover_volume_mm3':rep['volume_mm3'],'tray_ear_edge_extension':'tray-ear-cover-extension.json'});rrp.write_text(json.dumps(rr,indent=2));print('COVER_EARS_READY',rep['cover_sha256'])
