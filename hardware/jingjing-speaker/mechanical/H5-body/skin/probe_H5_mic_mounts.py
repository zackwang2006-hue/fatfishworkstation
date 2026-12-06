"""Full screw-fixed9x16x9.2 mount, actual multi-ray surface and variable orientation."""
from pathlib import Path
import json,numpy as np,math
R=Path(__file__).resolve().parent;ns={'__file__':str(R/'probe_H5_mics.py')};exec(compile((R/'probe_H5_mics.py').read_text().split('rows=[]\nfor half')[0],str(R/'probe_H5_mics.py'),'exec'),ns)
first=ns['first'];rows=[]
def screen(T):
 lo=[-1.5,-5.5,-7.2];hi=[7.5,10.5,2.];pts=np.array(np.meshgrid(np.linspace(lo[0],hi[0],5),np.linspace(lo[1],hi[1],7),[lo[2],hi[2]])).reshape(3,-1).T;worst=999;bad=0;limit=None
 for q in pts@T[:3,:3].T+T[:3,3]:
  f=first([q[0],-100,q[2]],[0,1,0],source='Body');b=first([q[0],100,q[2]],[0,-1,0],source='Body')
  if not f or not b:bad+=1;continue
  m=min(q[1]-f['point_mm'][1],b['point_mm'][1]-q[1])
  if m<worst:worst=m;limit=q.tolist()
 return {'minimum_margin':worst,'missing':bad,'limiting_world_sample':limit}
base=json.loads((R/'evidence/H5-microphone-directional-probes.json').read_text())['candidates']
for b in base:
 if b['minimum_outward_clearance']<10:continue
 for tilt in [-15,0,15,30,45]:
  for spin in [0,90]:
   for depth in [3.8,5.5,7.5]:
    pair=[]
    for a in b['placements']:
     side=-1 if a['side']=='left' else 1;P=np.array(a['port_world_mm']);t=math.radians(tilt);w=np.array([0,-math.cos(t),math.sin(t)]);u=np.array([1.,0,0]);v=np.cross(w,u)
     if spin:u,v=-side*v,side*u
     T=np.eye(4);T[:3,:3]=np.stack([u,v,w],axis=1);T[:3,3]=P-w*depth-u*3-v*5.125;m=screen(T)
     row=dict(a);row.update({'outward_axis':w.tolist(),'board_local_to_world':T.tolist(),'full_screw_mount_screen':m,'actual_microphone_top_port_world_mm':(P-w*(depth-1.1)).tolist(),'assembled_top_port_world_mm':(P-w*(depth-1.25)).tolist(),'straight_duct_length_mm':depth-1.1,'assembled_straight_air_path_mm':depth-1.25});pair.append(row)
    rows.append({'half':b['half'],'z':b['z'],'tilt':tilt,'spin':spin,'depth':depth,'minimum_margin':min(p['full_screw_mount_screen']['minimum_margin']for p in pair),'missing':sum(p['full_screw_mount_screen']['missing']for p in pair),'outward_clearance':b['minimum_outward_clearance'],'placements':pair})
rows.sort(key=lambda a:(a['missing'],-a['minimum_margin']));(R/'evidence/H5-full-screw-mount-probes.json').write_text(json.dumps({'status':'FULL_SCREW_MOUNT_NECESSARY_SCREEN','local_box':[[-1.5,-5.5,-7.2],[7.5,10.5,2]],'candidates':rows},indent=2));print(json.dumps([{k:v for k,v in r.items()if k!='placements'}for r in rows[:12]],indent=2))
