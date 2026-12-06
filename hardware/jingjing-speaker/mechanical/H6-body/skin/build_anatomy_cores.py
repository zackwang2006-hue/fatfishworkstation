"""Close hidden boundaries of source anatomy; retain original visible triangulation."""
from geometry_core import *
O=R/'construction/anatomy';O.mkdir(parents=True,exist_ok=True)
records=[]
for source,ids in [('Head',[0,1,2,3]),('Body',[1,4,5,10,11,14,15,16,17])]:
 comps=component_meshes(source)
 for i in ids:
  p=O/f'{source}_{i:03d}.stl'
  try:
   q,loops=cap_hidden(comps[i]);q.export(p);records.append({'source':source,'component':i,'path':str(p.relative_to(R)),'closed':True,'volume_mm3':float(q.volume),'bounds':q.bounds.tolist(),'hidden_caps':loops});print(source,i,'OK',q.volume,flush=True)
  except Exception as ex:records.append({'source':source,'component':i,'closed':False,'error':repr(ex)});print(source,i,'FAIL',repr(ex),flush=True)
(E/'anatomy-cap-trials.json').write_text(json.dumps(records,indent=2))
