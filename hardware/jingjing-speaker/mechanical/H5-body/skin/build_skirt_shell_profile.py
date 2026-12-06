"""Engineering shell derived from actual principal skirt triangles; no widening of character."""
from pathlib import Path
import numpy as np,json,trimesh,hashlib
from scipy.ndimage import gaussian_filter1d
R=Path(__file__).resolve().parent;d=np.load(R/'input/Spring_59_skirt_components.npz');selected=np.concatenate([d[f'component_{k}'] for k in [49,0,1,20,2,7,10]]);mesh=trimesh.Trimesh(d['vertices'],d['faces'][selected],process=False);fallback=trimesh.Trimesh(d['vertices'],d['faces'][d['component_2']],process=False)
zs=np.arange(76.,164.001,.5);angles=np.arange(360)*np.pi/180;dirs=np.stack([np.cos(angles),np.sin(angles)],axis=1);center=np.array([0.,5.]);radii=[];missing=[]
def rays(m,z):
 seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,z]);a=seg[:,0,:2]-center;b=seg[:,1,:2]-center;e=b-a;out=[]
 for q in dirs:
  den=q[0]*e[:,1]-q[1]*e[:,0];ok=np.abs(den)>1e-8;r=(a[:,0]*e[:,1]-a[:,1]*e[:,0])/np.where(ok,den,1);t=(a[:,0]*q[1]-a[:,1]*q[0])/np.where(ok,den,1);valid=r[ok&(t>=-1e-6)&(t<=1+1e-6)&(r>2)];out.append(float(valid.max())if len(valid)else np.nan)
 return np.array(out)
for z in zs:
 a=rays(mesh,z);bad=~np.isfinite(a);missing.append({'z':float(z),'missing_main_angles':int(bad.sum())});known=np.where(~bad)[0]
 if len(known)>20:
  # Periodic interpolation only bridges original open seam/hem omissions.
  xx=np.r_[known-360,known,known+360];yy=np.tile(a[known],3);a[bad]=np.interp(np.where(bad)[0],xx,yy)
 else:a[:]=np.nan
 if z<92:
  f=rays(fallback,z);a=np.where(np.isfinite(a),a,np.where(np.isfinite(f),f-3,np.nan))
 radii.append(a)
rad=np.array(radii)
for j in range(360):
 valid=np.isfinite(rad[:,j]);rad[:,j]=np.interp(zs,zs[valid],rad[valid,j])
# Shell sits behind decorated surface. Preserve every sampled radial outer fold except
# the explicitly interpolated original open seams, never expand to satisfy electronics.
rad-=.35
verts=np.stack([center[0]+rad*np.cos(angles),center[1]+rad*np.sin(angles),np.broadcast_to(zs[:,None],rad.shape)],axis=2).reshape(-1,3);faces=[];n=360;nz=len(zs)
for i in range(nz-1):
 for j in range(n):
  a=i*n+j;b=i*n+(j+1)%n;c=(i+1)*n+(j+1)%n;dd=(i+1)*n+j;faces.extend([[a,b,c],[a,c,dd]])
v=np.vstack([verts,[0,5,zs[0]],[0,5,zs[-1]]]);bottom=len(verts);top=bottom+1
for j in range(n):faces.extend([[bottom,(j+1)%n,j],[top,(nz-1)*n+j,(nz-1)*n+(j+1)%n]])
m=trimesh.Trimesh(v,np.array(faces),process=True)
if m.volume<0:m.invert()
assert m.is_watertight and m.is_winding_consistent;m.export(R/'output/H5_skirt_outer_solid_construction.stl');np.savez_compressed(R/'input/skirt_radial_profile.npz',z=zs,theta=angles,radius=rad,center=center)
report={'status':'ACTUAL_SKIRT_RADIAL_ENGINEERING_ENVELOPE_NOT_HOLLOW_YET','source_components':[49,0,1,20,2,7,10],'source_exact_vertices_faces_sha256':hashlib.sha256(d['vertices'].tobytes()+d['faces'][selected].tobytes()).hexdigest(),'z_range_mm':[76,164],'angular_step_degrees':1,'z_step_mm':.5,'main_outer_inset_mm':.35,'filled_missing_main_angles':missing,'construction_solid_watertight':True,'solid_volume_mm3':float(m.volume),'limits':['Sevenactualclothcomponentsdefineclothingfoundation;remainingmissingradialcellsinterpolatedexplicitly.','Lowerengineeringrim76mmisnotareproductionofscallopeddecorativehem.','Detailedapron,ruffles,bows,hairandfaceareseparatedecorationsnotpartofthisclosedshell.']};(R/'evidence/skirt-profile-report.json').write_text(json.dumps(report,indent=2));print('outer',m.bounds.tolist(),m.volume,'missing',sum(a['missing_main_angles']for a in missing))
