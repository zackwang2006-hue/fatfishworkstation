from pathlib import Path
import numpy as np,json
from mathutils import Vector
R=Path(__file__).resolve().parent;ns={'__file__':str(R/'probe_H5_mics.py')};exec(compile((R/'probe_H5_mics.py').read_text().split('rows=[]\nfor half')[0],str(R/'probe_H5_mics.py'),'exec'),ns);bt=next(t for n,t in ns['trees']if n=='Body');interface=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text());rows=[]
for a in interface['placements']:
 T=np.array(a['board_local_to_world']);out=[]
 for r in[0,.8,1.6,2.,2.5,3.0,3.5]:
  for angle in np.linspace(0,2*np.pi,96,endpoint=False)if r else[0]:
   u=3+r*np.cos(angle);v=5.125+r*np.sin(angle);p=T[:3,:3]@np.array([u,v,50])+T[:3,3];h=bt.ray_cast(Vector(p)/1000,-Vector(T[:3,2]),.08)
   if h[0]is None:out.append({'r':r,'u':u,'v':v,'w':None});continue
   local=T[:3,:3].T@(np.array(h[0])*1000-T[:3,3]);out.append({'r':r,'u':u,'v':v,'w':float(local[2])})
 rows.append({'side':a['side'],'samples':out,'radii':[{'radius':r,'min_w':min(p['w']for p in out if p['r']==r and p['w']is not None),'max_w':max(p['w']for p in out if p['r']==r and p['w']is not None)}for r in[0,.8,1.6,2.,2.5,3.,3.5]]})
(R/'evidence/mic-port-surface-seat-profile.json').write_text(json.dumps({'status':'ACTUAL_BODY_CURVED_SURFACE_LOCAL_W_SAMPLES','placements':rows},indent=2));print(json.dumps([{k:v for k,v in a.items()if k!='samples'}for a in rows],indent=2))
