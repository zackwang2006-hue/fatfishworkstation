from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;ns={'__file__':str(ROOT/'probe_microphone_islands.py')};exec(compile((ROOT/'probe_microphone_islands.py').read_text().split('rows=[]')[0],str(ROOT/'probe_microphone_islands.py'),'exec'),ns)
boxes=ns['boxes']+[('FULL_EDGE_CLIP',[-1.8,-1.5,-4.3],[11.8,13.5,1.4]),('MATED_SH',[1.8,-1.22,0],[8.2,5.48,3.35])];rows=[]
for half in [17,18,19,20]:
 for z in [184,188,192,196,200]:
  for angle in [15,25,35,45]:
   depth=6.5;pair=[]
   for side in [-1,1]:
    x=half*side;y=ns['front'](x,z)[0]
    if y is None:break
    t=np.deg2rad(angle);u=np.array([0.,0,-side]);v=np.array([side*np.cos(t),np.sin(t),0.]);w=np.cross(u,v);port=np.array([x,y,z]);o=port-w*depth-u*5-v*8.375;values=[];bad=0
    for name,lo,hi in boxes:
     for a in np.linspace(lo[0],hi[0],4):
      for b in np.linspace(lo[1],hi[1],4):
       for c in [lo[2],hi[2]]:
        q=o+u*a+v*b+w*c;fr,bk=ns['front'](q[0],q[2])
        if fr is None:bad+=1;continue
        values.append(min(q[1]-fr,bk-q[1]))
    M=np.eye(4);M[:3,:3]=np.stack([u,v,w],axis=1);M[:3,3]=o;pair.append({'side':'left' if side<0 else 'right','port_world_mm':port.tolist(),'outward_axis':w.tolist(),'board_local_to_world':M.tolist(),'min_margin':min(values) if values else -999,'missing':bad,'actual_microphone_top_port_world_mm':(port-w*5.25).tolist()})
   if len(pair)==2:rows.append({'halfspacing':half,'z':z,'outward_angle_from_front':angle,'depth':depth,'minimum_both':min(p['min_margin'] for p in pair),'missing':sum(p['missing'] for p in pair),'actual_spacing':float(np.linalg.norm(np.array(pair[0]['actual_microphone_top_port_world_mm'])-pair[1]['actual_microphone_top_port_world_mm'])),'placements':pair})
rows.sort(key=lambda a:(a['missing'],-a['minimum_both']));(ROOT/'evidence/horizontal-full-clip-probes.json').write_text(json.dumps({'status':'NECESSARY_FULL_CLIP_SCREEN_PENDING_ACTUAL_RENDER','candidates':rows},indent=2));print(json.dumps(rows[:4],indent=2))
