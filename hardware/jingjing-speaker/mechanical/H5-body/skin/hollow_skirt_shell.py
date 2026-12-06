"""Closed shell: exact radial outer loft minus Euclidean-eroded interior, real service/leg/USB apertures."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
from scipy.ndimage import distance_transform_edt
from skimage.measure import marching_cubes
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parent;d=np.load(R/'input/skirt_radial_profile.npz');zs=d['z'];rad=d['radius'];center=d['center'];pitch=.5
xs=np.arange(-58,58.001,pitch);ys=np.arange(-40,52.001,pitch);zz=np.arange(74,166.001,pitch);X,Y=np.meshgrid(xs,ys,indexing='ij');theta=np.mod(np.arctan2(Y-center[1],X-center[0]),2*np.pi)*180/np.pi;low=np.floor(theta).astype(int);frac=theta-low;radius=np.hypot(X-center[0],Y-center[1]);inside=np.zeros((len(xs),len(ys),len(zz)),dtype=bool)
for k,z in enumerate(zz):
 if z<zs[0]or z>zs[-1]:continue
 p=rad[int(round((z-zs[0])/.5))];rr=p[low]*(1-frac)+p[(low+1)%360]*frac;inside[:,:,k]=radius<rr
dist=distance_transform_edt(inside,sampling=(pitch,)*3);v,f,_,_=marching_cubes(dist,level=3.203,spacing=(pitch,)*3,allow_degenerate=False);v+=np.array([xs[0],ys[0],zz[0]]);inner=trimesh.Trimesh(v,f,process=True)
if inner.volume<0:inner.invert()
assert inner.is_watertight;inner.export(R/'output/H5_skirt_eroded_inner_construction.stl');outer=trimesh.load_mesh(R/'output/H5_skirt_outer_solid_construction.stl');shell=trimesh.boolean.difference([outer,inner],engine='manifold');shell.export(R/'output/H5_skirt_closed_wall_before_ports.stl')
def box(lo,hi):return trimesh.creation.box(extents=np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(lo)+hi)/2))
cuts=[]
# Exact H4 source-rear open profile creates a mating opening, not a closed decorative plane.
profile=[(90.8,32),(102,32),(110,29),(132,24),(146,20),(151,17),(154,13),(158,11.5),(161.2,9.9)]
for(a,ha),(b,hb)in zip(profile,profile[1:]):
 vv=np.array([[-ha,0,a],[ha,0,a],[hb,0,b],[-hb,0,b],[-ha,80,a],[ha,80,a],[hb,80,b],[-hb,80,b]]);ff=np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]);p=trimesh.Trimesh(vv,ff,process=True)
 if p.volume<0:p.invert()
 cuts.append(p)
# Two underside leg/decoration sockets, USB, mute and separate support passage.
for x in[-12,12]:
 T=np.eye(4);T[:3,3]=[x,3,77];c=trimesh.creation.cylinder(1,12,sections=64,transform=T);c.vertices[:,0]=(c.vertices[:,0]-x)*9+x;c.vertices[:,1]=(c.vertices[:,1]-3)*7+3;cuts.append(c)
cuts.extend([box([3.38,17.3,72],[21.98,27.9,86]),box([-19,19.85,72],[-6,24.95,86]),box([-9,27.5,72],[9,32.8,86])])
# Open cable/upper torso neck through the waist cap with a true wall edge.
T=np.eye(4);T[:3,3]=[0,5,163];cuts.append(trimesh.creation.cylinder(13,10,sections=96,transform=T));shell=trimesh.boolean.difference([shell,*cuts],engine='manifold');shell.export(R/'output/H5_skirt_engineering_shell_ports.stl');q=trimesh.load_mesh(R/'output/H5_skirt_engineering_shell_ports.stl',process=True);components=q.split(only_watertight=False);good=[p for p in components if p.volume>1e-4];tiny=[p for p in components if p.volume<=1e-4];assert len(good)==1 and all(abs(p.volume)<.01 for p in tiny);history=R/'evidence/history-skirt-port-roundtrip';history.mkdir(exist_ok=True);q.export(history/'full_before_fragment_cleanup.stl')
for i,p in enumerate(tiny):p.export(history/f'fragment_{i}.stl')
q=good[0];q.export(R/'output/H5_skirt_engineering_shell_ports.stl');q=trimesh.load_mesh(R/'output/H5_skirt_engineering_shell_ports.stl',process=True);components=q.split(only_watertight=False);assert q.is_watertight and q.is_winding_consistent and len(components)==1
# Independent surface-distance samples against actual outer loft triangles.
tri=outer.triangles;tree=cKDTree(tri.mean(axis=1));sample=inner.vertices[::max(1,len(inner.vertices)//20000)];_,idx=tree.query(sample,k=12);closest=trimesh.triangles.closest_point(tri[idx.reshape(-1)],np.repeat(sample,12,axis=0));distance=np.linalg.norm(closest-np.repeat(sample,12,axis=0),axis=1).reshape(-1,12).min(axis=1)
report={'status':'CLOSED_ENGINEERING_SKIRT_SHELL_WITH_REAL_PORTS_CANDIDATE','method':'Actualclothradialouterloft;0.5mmvoxelEuclidean3.203mmerosiondefinesindependentinnerboundary;realManifoldportcuts.','pitch_mm':pitch,'erosion_level_mm':3.203,'removed_numerical_fragments':[{'volume_mm3':float(p.volume),'faces':len(p.faces)}for p in tiny],'sampled_inner_to_outer_minimum_mm':float(distance.min()),'distance_sample_count':len(sample),'wall_ports_file':'output/H5_skirt_engineering_shell_ports.stl','sha256':hashlib.sha256((R/'output/H5_skirt_engineering_shell_ports.stl').read_bytes()).hexdigest(),'watertight_STL_reload':bool(q.is_watertight),'connected_boundary_components':len(components),'part_volumes_mm3':[float(p.volume)for p in components],'source_input_profile_sha256':hashlib.sha256((R/'input/skirt_radial_profile.npz').read_bytes()).hexdigest(),'limits':['Nearest12triangle-distanceissamplingnotcertifiedglobalminimum;ports/rimsareseparatewallchecks.','Twolegopeningsaredecorationsocketsnotverifiedload-bearingfits.','H4rearcoverandremovableframefit/attachmentstillmustbeactuallychecked.','Hardwareandwireintersectionsarenotimpliedbywatertightlabel.']};(R/'evidence/skirt-closed-shell-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
