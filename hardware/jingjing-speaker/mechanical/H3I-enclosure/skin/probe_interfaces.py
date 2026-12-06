"""Probe proposed real component envelopes against measured scaled cloth crossings."""
from pathlib import Path
import numpy as np,trimesh,json
ROOT=Path(__file__).resolve().parent
a=np.load(ROOT/'input/R3e_actual_meshes.npz');md=json.loads((ROOT/'input/R3e_actual_meshes.json').read_text());meshes={r['source']:trimesh.Trimesh(a[r['key']+'_vertices']*1.2,a[r['key']+'_faces'],process=False) for r in md['meshes']};cache={}
def seg(z,name='Spring_59_skirt'):
 key=(round(float(z),4),name)
 if key not in cache:cache[key]=trimesh.intersections.mesh_plane(meshes[name],[0,0,1],[0,0,z])
 return cache[key]
def ys(z,x,name='Spring_59_skirt'):
 s=seg(z,name)
 if len(s)==0:return []
 p=s[:,0,:2];q=s[:,1,:2];dx=q[:,0]-p[:,0];ok=np.abs(dx)>1e-8;t=(x-p[:,0])/np.where(ok,dx,1);ok&=(t>=-1e-8)&(t<=1+1e-8);out=np.sort((p[:,1]+t*(q[:,1]-p[:,1]))[ok]);return [float(y) for i,y in enumerate(out) if i==0 or y-out[i-1]>.02]
def span(z,halfwidth,wall=2):
 lo=[];hi=[];missing=[]
 for x in np.linspace(-halfwidth,halfwidth,int(halfwidth*4)+1):
  v=ys(z,x)
  if len(v)<2:missing.append(float(x));continue
  lo.append((min(v)+wall,float(x)));hi.append((max(v)-wall,float(x)))
 return {'z':round(float(z),3),'required_X_range_mm':[-halfwidth,halfwidth],'Y_lower_after_2mm_axial_proxy':max(lo) if lo else None,'Y_upper_after_2mm_axial_proxy':min(hi) if hi else None,'missing_two_crossings_X_mm':missing}
main=[]
for z in np.arange(76,101,2):main.append(span(z,34.5))
audio=[span(z,32) for z in [107.4,109,111,115,119]]
cup=[]
for center in [136,140,145,146]:
 rows=[]
 for z in np.arange(center-23,center+23.01,2):
  hw=np.sqrt(max(0,23**2-(z-center)**2));hits=[]
  for x in np.linspace(-hw,hw,max(3,int(hw*2)+1)):
   sk=ys(z,x);body=ys(z,x,'Body');allv=sk if len(sk)>=2 else body
   if allv:hits.append({'x':float(x),'front':min(allv),'back':max(allv),'surface':'skirt' if len(sk)>=2 else 'Body'})
  rows.append({'z':float(z),'circle_halfwidth':float(hw),'sample_count':len(hits),'frontmost_restrictive_Y_plus2':max((h['front']+2 for h in hits),default=None),'rearmost_restrictive_Y_minus2':min((h['back']-2 for h in hits),default=None),'samples':hits})
 cup.append({'center_Z':center,'outer_diameter_mm':46,'Y_range_requested_mm':[-8,34],'Z_range_mm':[center-23,center+23],'rows':rows})
report={'status':'SPECIFIC_ENVELOPES_EXTERIOR_SCREEN_NOT_FIT_RELEASE','scale':1.2,'method':'Actual horizontal triangle sections, 0.5mm lateral sampling; wall2mm axial-Y proxy and +2mm X extension. Open/multilayer surface cannot establish a valid inset solid.','main_65x55_outer_X_guard69mm':main,'audio60x25_outer_X_guard64mm':audio,'speaker_cup46mm':cup,'allowance':'Rear-only service cover beyond original skin may address Y rear deficiencies; front/side deficiencies need placement change or explicit front shape change not assumed.'}
(ROOT/'evidence/interface-probes.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
for label,rows in [('MAIN',main),('AUDIO',audio)]:
 print(label)
 for r in rows:print(r['z'],r['Y_lower_after_2mm_axial_proxy'],r['Y_upper_after_2mm_axial_proxy'],'missing',len(r['missing_two_crossings_X_mm']))
print('CUP front restrictive max; rear allowance required')
for c in cup:
 valid=[r for r in c['rows'] if r['frontmost_restrictive_Y_plus2'] is not None]
 print(c['center_Z'],max(r['frontmost_restrictive_Y_plus2'] for r in valid),min(r['rearmost_restrictive_Y_minus2'] for r in valid))
