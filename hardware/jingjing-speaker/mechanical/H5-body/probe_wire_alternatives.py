from pathlib import Path
import cadquery as cq,numpy as np,json
from wire_geometry import rounded_wire
R=Path(__file__).resolve().parent;O=R/'wire-alternatives';O.mkdir(exist_ok=True)
mic=json.loads((R/'skin/evidence/H5-microphone-interface-tight.json').read_text());p=[]
for q in mic['placements']:
 sg=-1 if q['side']=='left' else 1;T=np.array(q['board_local_to_world'])
 def pt(v):return (T@np.r_[v,1])[:3]
 path=[(sg*20.62,0,106.2),(sg*24,0,106.2),(sg*24,-1.5,133),(sg*21,-1.5,142),(sg*17,-1.5,149),(sg*16,0,168),(sg*16,0,188),pt((3,-18,1.4)),pt((3,-12,1.4))]
 s,r=rounded_wire(path,3,1.9);p.append(('Mic_'+q['side'],s,r))
s,r=rounded_wire([(17,5.55,93.65),(17,5.55,96.8),(24,2,96.8),(24,2,116),(26,2,120),(26,2,125),(22.5,2,125)],3,2.5);p.append(('Speaker_side',s,r))
for n,s,r in p:
 cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.025,angularTolerance=.08)
 cq.exporters.export(s,str(O/(n+'.step')))
 hits=[];b=s.BoundingBox();ba=np.array([[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]])
 for rp,f in [('internals-report.json','internals'),('support/cad-report.json','support/output')]:
  for a in json.loads((R/rp).read_text())['parts']:
   bb=np.array(a['bounds_mm'])
   if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-6):continue
   v=s.intersect(cq.importers.importStep(str(R/f/(a['name']+'.step'))).val()).Volume()
   if v>.01:hits.append({'part':a['name'],'volume_mm3':v})
 r['intersections']=hits;r['name']=n;r['bounds_mm']=ba.tolist()
(O/'report.json').write_text(json.dumps([r for n,s,r in p],indent=2),encoding='utf8');print(json.dumps([dict(name=n,hits=r['intersections']) for n,s,r in p]))

