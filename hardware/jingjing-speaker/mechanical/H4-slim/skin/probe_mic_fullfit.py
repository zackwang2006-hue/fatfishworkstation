from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;ns={'__file__':str(ROOT/'probe_microphone_islands.py')};exec(compile((ROOT/'probe_microphone_islands.py').read_text().split('rows=[]')[0],str(ROOT/'probe_microphone_islands.py'),'exec'),ns)
boxes=ns['boxes']+[('FULL_EDGE_CLIP',[-1.8,-1.5,-4.3],[11.8,13.5,1.4]),('MATED_SH',[1.8,-1.22,0],[8.2,5.48,3.35])]
pts=np.vstack([np.array(np.meshgrid(np.linspace(lo[0],hi[0],4),np.linspace(lo[1],hi[1],4),[lo[2],hi[2]])).reshape(3,-1).T for name,lo,hi in boxes]);rows=[]
for half in [18,20,22,24,26]:
 for z in [174,178,182,186,190,194]:
  for angle in [20,35,50,65]:
   for depth in [6.5,8.5,10.5,12.5]:
    pair=[]
    for side in [-1,1]:
     x=half*side;y=ns['front'](x,z)[0]
     if y is None:break
     t=np.deg2rad(angle);u=np.array([0.,0,-side]);v=np.array([side*np.cos(t),np.sin(t),0.]);w=np.cross(u,v);P=np.array([x,y,z]);o=P-w*depth-u*5-v*8.375;vs=[];bad=0
     for q in pts@np.stack([u,v,w])+o:
      fr,bk=ns['front'](q[0],q[2])
      if fr is None:bad+=1;continue
      vs.append(min(q[1]-fr,bk-q[1]))
     T=np.eye(4);T[:3,:3]=np.stack([u,v,w],axis=1);T[:3,3]=o
     pair.append({'side':'left' if side<0 else 'right','port_world_mm':P.tolist(),'outward_axis':w.tolist(),'board_local_to_world':T.tolist(),'min_margin':min(vs) if vs else -999,'missing':bad,'actual_microphone_top_port_world_mm':(P-w*(depth-1.1)).tolist(),'assembled_top_port_world_mm':(P-w*(depth-1.25)).tolist()})
    if len(pair)==2:
     sp=float(np.linalg.norm(np.array(pair[0]['actual_microphone_top_port_world_mm'])-pair[1]['actual_microphone_top_port_world_mm']));rows.append({'halfspacing':half,'z':z,'angle':angle,'board_A_to_surface':depth,'air_path_assembled':depth-1.25,'minimum_both':min(p['min_margin'] for p in pair),'missing':sum(p['missing'] for p in pair),'actual_spacing':sp,'placements':pair})
rows.sort(key=lambda a:(a['missing'],a['actual_spacing']<29,-a['minimum_both']));(ROOT/'evidence/mic-fullfit-sweep.json').write_text(json.dumps({'status':'NECESSARY_EXTERIOR_ONLY','candidates':rows},indent=2));print(json.dumps(rows[:3],indent=2))
