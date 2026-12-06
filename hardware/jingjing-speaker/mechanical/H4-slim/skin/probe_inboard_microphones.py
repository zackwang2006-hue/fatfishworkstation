from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;ns={'__file__':str(ROOT/'probe_microphone_islands.py')};exec(compile((ROOT/'probe_microphone_islands.py').read_text().split('rows=[]')[0],str(ROOT/'probe_microphone_islands.py'),'exec'),ns)
angle=np.deg2rad(-30);u=np.array([1.,0,0]);v=np.array([0,np.sin(angle),np.cos(angle)]);w=np.cross(u,v)
boxes=ns['boxes']+[('FULL_EDGE_CLIP',[-1.8,-1.5,-4.3],[11.8,13.5,1.4]),('MATED_SH',[1.8,-1.22,0],[8.2,5.48,3.35])];rows=[]
for half in [15,16,17,18]:
 for z in [192,196,200,204]:
  for depth in [6.0,6.5,7.0]:
   pair=[]
   for x in [-half,half]:
    y=ns['front'](x,z)[0]
    if y is None:break
    p=np.array([x,y,z]);o=p-w*depth-u*5-v*8.375;values=[];bad=0
    for name,lo,hi in boxes:
     for a in np.linspace(lo[0],hi[0],5):
      for b in np.linspace(lo[1],hi[1],5):
       for c in [lo[2],hi[2]]:
        q=o+u*a+v*b+w*c;fr,bk=ns['front'](q[0],q[2])
        if fr is None:bad+=1;continue
        values.append(min(q[1]-fr,bk-q[1]))
    pair.append({'x':x,'port':[x,y,z],'min':min(values) if values else -999,'missing':bad})
   if len(pair)==2:rows.append({'halfspacing':half,'z':z,'depth':depth,'minimum_both':min(p['min'] for p in pair),'missing':sum(p['missing'] for p in pair),'pair':pair})
rows.sort(key=lambda a:(a['missing'],-a['minimum_both']));(ROOT/'evidence/inboard-full-clip-probes.json').write_text(json.dumps({'status':'NECESSARY_FULL_CLIP_SCREEN_PENDING_ACTUAL_RENDER','candidates':rows},indent=2));print(json.dumps(rows[:8],indent=2))
