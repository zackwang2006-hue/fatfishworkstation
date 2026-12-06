"""Actual original R3e triangle sections; necessary-space screen, not a hollow shell."""
from pathlib import Path
import json,hashlib,numpy as np,trimesh
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent;SRC=ROOT/'input'
raw=np.load(SRC/'R3e_actual_meshes.npz');meta=json.loads((SRC/'R3e_actual_meshes.json').read_text())
meshes={r['source']:trimesh.Trimesh(raw[r['key']+'_vertices']*1.2,raw[r['key']+'_faces'],process=False) for r in meta['meshes']};cache={}
def section(name,z):
 key=(name,round(float(z),5))
 if key not in cache:cache[key]=trimesh.intersections.mesh_plane(meshes[name],[0,0,1],[0,0,z])
 return cache[key]
def crossings(name,z,x):
 s=section(name,z)
 if len(s)==0:return []
 a=s[:,0,:2];b=s[:,1,:2];d=b[:,0]-a[:,0];ok=np.abs(d)>1e-9;t=(x-a[:,0])/np.where(ok,d,1);ok&=(t>=-1e-7)&(t<=1+1e-7);v=np.sort((a[:,1]+t*(b[:,1]-a[:,1]))[ok]);out=[]
 for y in v:
  if not out or y-out[-1]>.01:out.append(float(y))
 return out
def cross(z,x):
 by={n:crossings(n,z,x) for n in ['Spring_59_skirt','Body']};allv=sum(by.values(),[])
 return {'x':float(x),'z':float(z),'front':min(allv) if len(allv)>1 else None,'rear':max(allv) if len(allv)>1 else None,'source_crossings':by}
def common_range(z0,z1,halfwidth,step=1):
 rows=[]
 for z in np.arange(z0,z1+.0001,step):
  cs=[cross(z,x) for x in np.linspace(-halfwidth,halfwidth,int(halfwidth*4)+1)];valid=[v for v in cs if v['front'] is not None]
  rows.append({'z':float(z),'Y_front_plus2':max((r['front']+2 for r in valid),default=None),'Y_rear_minus2':min((r['rear']-2 for r in valid),default=None),'missing':len(cs)-len(valid),'limiting_front':max(valid,key=lambda r:r['front']) if valid else None,'limiting_rear':min(valid,key=lambda r:r['rear']) if valid else None})
 return {'z_range':[z0,z1],'X_range':[-halfwidth,halfwidth],'common_Y_range_after_2mm_Y_proxy':[max(r['Y_front_plus2'] for r in rows if r['Y_front_plus2'] is not None),min(r['Y_rear_minus2'] for r in rows if r['Y_rear_minus2'] is not None)],'missing':sum(r['missing'] for r in rows),'rows':rows}
boards=[]
for kind,width,depth,zs in [('main',50,40,[85,88,90,92,95]),('audio',32,25,[105,110,115,120])]:
 for z in zs:
  r=common_range(z-1.6,z+10,width/2+2,.8);r.update({'kind':kind,'board_width_depth':[width,depth],'board_A_Z':z,'component_height_assumed':10});r['common_Y_slack_for_board_depth']=r['common_Y_range_after_2mm_Y_proxy'][1]-r['common_Y_range_after_2mm_Y_proxy'][0]-depth;boards.append(r)
speakers=[]
for center in [120,125,130,135,140,145]:
 rows=[]
 for z in np.arange(center-22,center+22.001,1):
  w=np.sqrt(max(0,22**2-(z-center)**2));cs=[cross(z,x) for x in np.linspace(-w,w,max(3,int(w*4)+1))];cs=[c for c in cs if c['front'] is not None]
  rows.append({'z':float(z),'halfwidth':float(w),'front_max_plus2':max((r['front']+2 for r in cs),default=None),'rear_min_minus2':min((r['rear']-2 for r in cs),default=None),'rear_min_plus3':min((r['rear']+3 for r in cs),default=None)})
 speakers.append({'center_Z':center,'test_outer_diameter':44,'common_Y_front':max(r['front_max_plus2'] for r in rows),'flat_rear_Y_max_original_plus3':min(r['rear_min_plus3'] for r in rows),'flat_rear_Y_max_original_minus2':min(r['rear_min_minus2'] for r in rows),'rows':rows})
samples=[{'z':z,'crossings':[cross(z,x) for x in [-27,-25,-20,-16,0,16,20,25,27]]} for z in range(80,171,5)]
report={'status':'NECESSARY_EXTERIOR_SCREEN_NOT_INTERNAL_FIT','source_npz_sha256':hashlib.sha256((SRC/'R3e_actual_meshes.npz').read_bytes()).hexdigest(),'original_source_blend_sha256':meta['source_sha256'],'uniform_scale':1.2,'hardware_scale':1.0,'method':'Actual horizontal triangle/plane segments, all source-specific Y crossings at <=0.5mm lateral sampling; use extreme envelope only for necessary-space rejection. Multiple internal cloth/body layers are not assumed hollow. Board samples include +2mm X extent, +/-2mm Y proxy and A-side10mm height; not normal-wall proof.','boards':boards,'speaker_outer44':speakers,'actual_crossings':samples,'limits':['Original open/multilayer skin must be reconstructed into a closed engineering wall; these are exterior necessary bounds.','Body arms can contribute outer segments at upper levels; source crossings retained for independent review.','Speaker flange/grille and sealed rear volume cannot be inferred solely from cylinder fit.']}
(ROOT/'evidence/compact-section-screen.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
for r in boards:print(r['kind'],r['board_A_Z'],[round(x,2) for x in r['common_Y_range_after_2mm_Y_proxy']],'depth_slack',round(r['common_Y_slack_for_board_depth'],2),'missing',r['missing'])
for r in speakers:print('speaker',r['center_Z'],'front',round(r['common_Y_front'],2),'rear<=',round(r['flat_rear_Y_max_original_minus2'],2),'skin+3',round(r['flat_rear_Y_max_original_plus3'],2))
fig,axs=plt.subplots(2,3,figsize=(12,8))
for ax,z in zip(axs.flat,[85,95,110,125,140,155]):
 for n,col in [('Spring_59_skirt','#174995'),('Body','#c65b2c')]:
  for s in section(n,z):ax.plot(s[:,0],s[:,1],color=col,lw=.5)
 ax.set(xlim=(-58,58),ylim=(-42,52),title=f'Z={z} mm, actual triangles');ax.set_aspect('equal');ax.grid(alpha=.2)
fig.suptitle('H4 scale 1.20: skirt blue / Body orange; source surfaces, not hollow cavity');fig.tight_layout();fig.savefig(ROOT/'preview/actual-compact-sections.png',dpi=140)
