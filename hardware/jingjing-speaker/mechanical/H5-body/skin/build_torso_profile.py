"""Closed central torso engineering foundation, preserving separate arms/frills/face as references."""
from pathlib import Path
import numpy as np,trimesh,json
R=Path(__file__).resolve().parent;d=np.load(R/'input/Body_components.npz');core=trimesh.Trimesh(d['vertices'],d['faces'][d['component_0']],process=False);shirt=trimesh.Trimesh(d['vertices'],d['faces'][d['component_2']],process=False);center=np.array([0.,5.]);angles=np.arange(360)*np.pi/180;dirs=np.stack([np.cos(angles),np.sin(angles)],axis=1);zs=np.arange(164.,220.001,.5);rr=[];miss=[]
def radius(m,z,mode):
 seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,z]);a=seg[:,0,:2]-center;e=seg[:,1,:2]-seg[:,0,:2];r=[]
 for q in dirs:
  den=q[0]*e[:,1]-q[1]*e[:,0];ok=abs(den)>1e-8;rs=(a[:,0]*e[:,1]-a[:,1]*e[:,0])/np.where(ok,den,1);ts=(a[:,0]*q[1]-a[:,1]*q[0])/np.where(ok,den,1);p=rs[ok&(ts>=-1e-6)&(ts<=1+1e-6)&(rs>2)];r.append(float(p.min()if mode=='first'else p.max())if len(p)else np.nan)
 return np.array(r)
for z in zs:
 r=radius(core,z,'first');front=radius(shirt,z,'last');r=np.where(np.isfinite(front)&(dirs[:,1]<-.5),np.maximum(r,front),r);bad=~np.isfinite(r);good=np.where(~bad)[0];miss.append({'z':float(z),'missing':int(bad.sum())});assert len(good)>30;r[bad]=np.interp(np.where(bad)[0],np.r_[good-360,good,good+360],np.tile(r[good],3));rr.append(r-.6)
rad=np.array(rr);v=np.stack([rad*np.cos(angles),center[1]+rad*np.sin(angles),np.broadcast_to(zs[:,None],rad.shape)],axis=2).reshape(-1,3);f=[];n=360;nr=len(zs)
for i in range(nr-1):
 for j in range(n):
  a=i*n+j;b=i*n+(j+1)%n;c=(i+1)*n+(j+1)%n;dd=(i+1)*n+j;f.extend([[a,b,c],[a,c,dd]])
v=np.vstack([v,[0,5,zs[0]],[0,5,zs[-1]]]);bottom=len(v)-2;top=bottom+1
for j in range(n):f.extend([[bottom,(j+1)%n,j],[top,(nr-1)*n+j,(nr-1)*n+(j+1)%n]])
m=trimesh.Trimesh(v,np.array(f),process=True)
if m.volume<0:m.invert()
assert m.is_watertight;m.export(R/'output/H5_torso_outer_solid_construction.stl');np.savez_compressed(R/'input/torso_radial_profile.npz',z=zs,theta=angles,radius=rad,center=center)
report={'status':'TORSO_ENGINEERING_ENVELOPE_SOURCE_COMPONENTS_NOT_ART_SKIN_PRINT_APPROVAL','source_components':[0,2],'central_core_choice':'FirstoutwardintersectionofcentralBodycomponent0;frontshirtcomponent2onlyinfront60degreessector. Arms/sleevesnotjoinedacrossairgaps.','outward_inset_mm':.6,'bounds_mm':m.bounds.tolist(),'missing_radial_cells':miss,'sample_radii':[{ 'z':float(z),'frontY':float(5-rad[i,270]),'rearY':float(5+rad[i,90]),'rightX':float(rad[i,0]),'leftX':float(-rad[i,180])}for i,z in enumerate(zs)if i%10==0],'limits':['Ahiddenload-bearingfoundation;doesnotclaimallartistclothdetailsorarmshollowed.','Outerfirst-hitnonconvexregionsneedvisualoverlayandactualCADintersectionreview.']};(R/'evidence/torso-profile-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report['sample_radii'],indent=2))
