from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;ns={'__file__':str(ROOT/'probe_microphone_islands.py')};exec(compile((ROOT/'probe_microphone_islands.py').read_text().split('rows=[]')[0],str(ROOT/'probe_microphone_islands.py'),'exec'),ns);front=ns['front'];boxes=ns['boxes'];rows=[]
for x in [20.1,20.5,21,22,24]:
 for z in [175,180,185,190,195,200,205,210]:
  y=front(x,z)[0]
  if y is None:continue
  for depth in [4.5,5.2]:
   u=np.array([1.,0,0]);v=np.array([0,0,1.]);w=np.array([0,-1.,0]);port=np.array([x,y,z]);o=port-w*depth-u*5-v*8.375;mins=[];missing=0
   for label,lo,hi in boxes:
    for a in np.linspace(lo[0],hi[0],4):
     for b in np.linspace(lo[1],hi[1],4):
      for c in [lo[2],hi[2]]:
       p=o+u*a+v*b+w*c;fr,bk=front(p[0],p[2])
       if fr is None:missing+=1;continue
       mins.append(min(p[1]-fr,bk-p[1]))
   rows.append({'port':[x,y,z],'depth':depth,'air_path':depth-1.1,'minimum_Y_margin':min(mins) if mins else None,'missing':missing})
rows.sort(key=lambda a:(a['missing'],-a['minimum_Y_margin']));(ROOT/'evidence/front-mic-probes.json').write_text(json.dumps({'status':'NECESSARY_SCREEN_ONLY','candidates':rows},indent=2));print(json.dumps(rows[:10],indent=2))
