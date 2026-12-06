"""Extend the current curved closure down to Z87.5 along measured original skirt; retain four seats."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib,shutil,manifold3d as md
from scipy.interpolate import LinearNDInterpolator
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';H=R/'evidence/history-lower-service-extension';H.mkdir(exist_ok=True)
scope={'__file__':str(H4/'skin/probe_compact.py')};src=(H4/'skin/probe_compact.py').read_text();exec(compile(src.split('boards=[]')[0],scope['__file__'],'exec'),scope);cross=scope['cross']
d=np.load(H4/'skin/evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];inn=d['inner_vertices'];row=np.isclose(v[:,2],90);xx=v[row,0];oo=v[row,1];ii=inn[row,1];order=np.argsort(xx);xx=xx[order];oo=oo[order];ii=ii[order]
outerinterp=LinearNDInterpolator(v[:,[0,2]],v[:,1]);innerinterp=LinearNDInterpolator(inn[:,[0,2]],inn[:,1])
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
def shellgrid(front,back):
 nr,nc,_=front.shape;a=front.reshape(-1,3);b=back.reshape(-1,3);n=len(a);f=[]
 for i in range(nr-1):
  for j in range(nc-1):
   k=i*nc+j;f.extend([[k,k+nc,k+1],[k+1,k+nc,k+nc+1]])
 boundary=list(range(nc))+[i*nc+nc-1 for i in range(1,nr)]+list(range(n-2,n-nc-1,-1))+[i*nc for i in range(nr-2,0,-1)]
 walls=[]
 for c,e in zip(boundary,boundary[1:]+boundary[:1]):walls.extend([[c,e,e+n],[c,e+n,c+n]])
 q=trimesh.Trimesh(np.vstack([a,b]),np.vstack([f,np.array(f)[:,::-1]+n,walls]),process=True);q.fix_normals();assert q.is_volume;return q
xs=np.linspace(-33,33,121);zs=np.linspace(87.5,90.5,13);out=[];inside=[];allow=[]
for z in zs:
 orow=[];irow=[]
 for x in xs:
  if z>=90:y=float(outerinterp(x,z));yi=float(innerinterp(x,z))
  else:
   delta=cross(z,x)['rear']-cross(90,x)['rear'];y=float(np.interp(x,xx,oo)+delta);yi=float(np.interp(x,xx,ii)+delta)
  orow.append([x,y,z]);irow.append([x,yi,z]);allow.append(y-cross(z,x)['rear'])
 out.append(orow);inside.append(irow)
out=np.array(out);inside=np.array(inside);coverpatch=shellgrid(out,inside);bezelback=inside.copy();bezelback[:,:,1]-=.3;bezelfront=bezelback.copy();bezelfront[:,:,1]-=2.5;bezelpatch=shellgrid(bezelback,bezelfront)
reports=[]
for name,patch in [('H5_curved_perforated_cover_with_duct',coverpatch),('H5_removable_curved_bezel',bezelpatch)]:
 p=R/'output'/(name+'.stl');backup=H/(name+'_before_extension.stl')
 if not backup.exists():shutil.copy2(p,backup)
 old=trimesh.load_mesh(backup);result=md.Manifold.batch_boolean([man(old),man(patch)],md.OpType.Add).simplify(.001)
 q=result.to_mesh64();a=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);a.merge_vertices(digits_vertex=10);a.export(p,file_type='stl_ascii');a=trimesh.load_mesh(p,process=True);cc=a.split(only_watertight=False);print(name,a.is_volume,len(cc),a.volume,flush=True)
 good=[c for c in cc if c.is_volume and c.volume>100];bad=[c for c in cc if c not in good];assert len(good)==1 and all(abs(c.volume)<.1 for c in bad)
 for i,c in enumerate(bad):c.export(H/(name+f'_residue_{i}.stl'))
 good[0].export(p,file_type='stl_ascii');a=trimesh.load_mesh(p,process=True);assert a.is_volume and len(a.split(only_watertight=False))==1
 reports.append({'part':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(a.volume),'added_volume_mm3':float(a.volume-old.volume),'bounds_mm':a.bounds.tolist(),'closed_components':1,'residues':[{'faces':len(c.faces),'signed_volume_mm3':float(c.volume)}for c in bad]})
rep={'status':'CURVED_LOWER_EDGE_EXTENDED_FOR_TRUE_AUDIO_TRAY_EXIT_CANDIDATE','domain_added_Z':[87.5,90.0],'X_extent':[-33,33],'method':'Current cover outer/inner row Z90 extended by actual original source rear Y(X,Z) differences; Z90..90.5 overlaps the unchanged existing graph. No flat box or uniform body widening.','added_patch_source_rear_allowance_Y_range':list(map(float,[min(allow),max(allow)])),'mount_axes_and_seats_unchanged':True,'parts':reports,'limits':['Service sweep and complete assembly static interference checked separately.','Tessellated union simplification .001mm, manufacturing and seam tolerance not certified.']};(R/'evidence/lower-service-extension.json').write_text(json.dumps(rep,indent=2));np.savez_compressed(R/'input/cover_lower_extension_surface.npz',outer=out,inner=inside)
reportpath=R/'evidence/finished-cover-parts-report.json';rr=json.loads(reportpath.read_text());rr.update({'lower_extension':'lower-service-extension.json','domain_Z_mm':[87.5,162],'cover_sha256':reports[0]['sha256'],'cover_volume_mm3':reports[0]['volume_mm3'],'bezel_sha256':reports[1]['sha256']});reportpath.write_text(json.dumps(rr,indent=2))
