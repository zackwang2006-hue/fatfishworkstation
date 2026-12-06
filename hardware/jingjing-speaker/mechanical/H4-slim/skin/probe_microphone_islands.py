"""Necessary exterior probe for two local10x12 microphone islands; no skin mutation."""
from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;s={'__file__':str(ROOT/'probe_compact.py')};exec(compile((ROOT/'probe_compact.py').read_text().split('boards=[]')[0],str(ROOT/'probe_compact.py'),'exec'),s)
cross=s['cross'];cache={}
def front(x,z):
 p=cross(round(float(z),3),float(x));return p['front'],p['rear']
def normalize(v):return v/np.linalg.norm(v)
def pose(x,z,depth):
 y=front(x,z)[0];a=front(x+.35,z)[0];b=front(x-.35,z)[0];c=front(x,z+.35)[0];d=front(x,z-.35)[0]
 if None in [y,a,b,c,d]:return None
 dx=(a-b)/.7;dz=(c-d)/.7;u=normalize(np.array([1,dx,0.]));w=normalize(np.array([dx,-1,dz]));v=normalize(np.cross(w,u));port=np.array([x,y,z]);o=port-w*depth-u*5-v*8.375
 return o,u,v,w,port
boxes=[('PCB',[0,0,-1],[10,12,0]),('JST_A',[2,1.03,0],[8,5.28,3.2]),('MIC_A',[3,7.4,0],[7,10.6,1.1]),('C0G_B',[3.1,7,-2.95],[6.9,9,-1])]
rows=[]
for x in [22,24,25]:
 for z in [185,189,193,195,197,199]:
  for depth in [4.5,5.2]:
   p=pose(x,z,depth)
   if p is None:continue
   o,u,v,w,port=p;mins=[];missing=0
   for label,lo,hi in boxes:
    for a in np.linspace(lo[0],hi[0],4):
     for b in np.linspace(lo[1],hi[1],4):
      for c in [lo[2],hi[2]]:
       pt=o+u*a+v*b+w*c;fr,bk=front(pt[0],pt[2])
       if fr is None:missing+=1;continue
       mins.append(min(pt[1]-fr,bk-pt[1]))
   rows.append({'mic_port_world':port.tolist(),'board_A_to_outer_surface_along_normal_mm':depth,'mic_air_path_nominal_mm':depth-1.1,'PCB_local_to_world':np.array([[u[0],v[0],w[0],o[0]],[u[1],v[1],w[1],o[1]],[u[2],v[2],w[2],o[2]],[0,0,0,1]]).tolist(),'min_Y_exterior_margin_sample_mm':min(mins) if mins else None,'missing_samples':missing})
rows.sort(key=lambda r:(r['missing_samples'],-r['min_Y_exterior_margin_sample_mm']))
rep={'status':'MIC_ISLAND_NECESSARY_EXTERIOR_PROBES_NOT_FIT_OR_ACOUSTIC_RELEASE','board_mm':[10,12,1],'mic_local_port':[5,8.375,1.1],'candidates':rows,'limits':['Only one side explored; symmetry must be checked against actual left surface.','Y directional proxy is not normal wall thickness or hollow-cavity validation.','No local printable clamp, elastic boot, acoustic seal or wire routing yet.']}
(ROOT/'evidence/microphone-island-probes.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rows[:5],indent=2))
