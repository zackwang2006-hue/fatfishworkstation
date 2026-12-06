"""Alternative blue-hair/maid-headband region, never face mesh deformation."""
from pathlib import Path
import json,numpy as np,math
R=Path(__file__).resolve().parent;ns={'__file__':str(R/'probe_H5_mics.py')};exec(compile((R/'probe_H5_mics.py').read_text().split('rows=[]\nfor half')[0],str(R/'probe_H5_mics.py'),'exec'),ns);first=ns['first'];rows=[]
def screen(T):
 pts=np.array(np.meshgrid(np.linspace(-1.5,7.5,5),np.linspace(-5.5,10.5,7),[-7.2,2.])).reshape(3,-1).T;worst=999;bad=0;limit=None
 for q in pts@T[:3,:3].T+T[:3,3]:
  f=first([q[0],-100,q[2]],[0,1,0]);b=first([q[0],100,q[2]],[0,-1,0])
  if not f or not b:bad+=1;continue
  m=min(q[1]-f['point_mm'][1],b['point_mm'][1]-q[1])
  if m<worst:worst=m;limit=q.tolist()
 return {'minimum_margin':worst,'missing':bad,'limiting_world_sample':limit}
for half in [21,22,23,24]:
 for z in [272,276,280,284,288,292]:
  surfaces=[]
  for side in [-1,1]:
   h=first([side*half,-100,z],[0,1,0])
   if not h:break
   if h['source']=='Head' and z<280:break
   P=np.array(h['point_mm']);n=np.array(h['normal']);n=n if n[1]<0 else-n;directions=[('surface_normal',n),('forward',[0,-1,0])]
   for a in [-30,-15,15,30]:
    t=math.radians(a);directions.extend([(f'h_{a}',[math.sin(t),-math.cos(t),0]),(f'v_{a}',[0,-math.cos(t),math.sin(t)])])
   hits=[]
   for name,d in directions:
    d=np.array(d);d=d/np.linalg.norm(d);hit=first(P+d*.05,d,.05);hits.append({'direction':name,'axis':d.tolist(),'hit':hit})
   surfaces.append({'side':'left'if side<0 else'right','source':h['source'],'port_world_mm':P.tolist(),'normal':n.tolist(),'outward_rays':hits,'clearance':min([a['hit']['distance_mm']+.05 for a in hits if a['hit']],default=50.)})
  if len(surfaces)<2:continue
  for tilt in [0,15,30,45]:
   for spin in [0,90]:
    for depth in [3.8,5.5,7.5]:
     pair=[]
     for a in surfaces:
      side=-1 if a['side']=='left'else 1;P=np.array(a['port_world_mm']);t=math.radians(tilt);w=np.array([0,-math.cos(t),math.sin(t)]);u=np.array([1.,0,0]);v=np.cross(w,u)
      if spin:u,v=-side*v,side*u
      T=np.eye(4);T[:3,:3]=np.stack([u,v,w],axis=1);T[:3,3]=P-w*depth-u*3-v*5.125;m=screen(T);r=dict(a);r.update({'outward_axis':w.tolist(),'board_local_to_world':T.tolist(),'full_screw_mount_screen':m,'actual_microphone_top_port_world_mm':(P-w*(depth-1.1)).tolist(),'assembled_top_port_world_mm':(P-w*(depth-1.25)).tolist(),'straight_duct_length_mm':depth-1.1,'assembled_straight_air_path_mm':depth-1.25});pair.append(r)
     rows.append({'half':half,'z':z,'tilt':tilt,'spin':spin,'depth':depth,'minimum_margin':min(p['full_screw_mount_screen']['minimum_margin']for p in pair),'missing':sum(p['full_screw_mount_screen']['missing']for p in pair),'outward_clearance':min(a['clearance']for a in pair),'placements':pair})
rows.sort(key=lambda a:(a['missing'],a['outward_clearance']<10,a['minimum_margin']<1.5,a['depth'],-a['minimum_margin']));(R/'evidence/H5-head-mic-probes.json').write_text(json.dumps({'status':'HEAD_REGION_ENVELOPE_NECESSARY_SCREEN_NOT_HOLLOW_FIT','candidates':rows},indent=2));print(json.dumps([{k:v for k,v in r.items()if k!='placements'}for r in rows[:12]],indent=2))
