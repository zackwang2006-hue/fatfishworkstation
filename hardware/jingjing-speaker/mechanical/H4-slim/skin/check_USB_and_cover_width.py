from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent
s={'__file__':str(ROOT/'probe_frozen_stack.py')};exec(compile((ROOT/'probe_frozen_stack.py').read_text().split('strip=[]')[0],str(ROOT/'probe_frozen_stack.py'),'exec'),s)
rows=[]
for label,lo,hi in [('old_REJECTED',[5.9,-5,45],[23.9,5,76]),('rear_J1B12p32_6_REJECTED',[3.68,14,45],[21.68,24,76]),('rear_J1B12p32_2p4',[3.68,17.6,45],[21.68,27.6,76])]:
 hits=[]
 for name in s['meshes']:
  for z0,z1,meaning in [(45,68.4,'below_lowest_skirt_hem_visible_region'),(68.4,76,'hem_transition_region')]:
   low=np.array([lo[0],lo[1],z0]);high=np.array([hi[0],hi[1],z1]);r=s['clipped_triangles'](s['meshes'][name],low,high)
   if r['triangle_count']:hits.append({'source':name,'region':meaning,**r})
 rows.append({'candidate':label,'plug_box_mm':[lo,hi],'hits':hits})
width=[]
for z in [90,94,97,100,105,110]:
 width.append({'z':z,'rear_crossings':[{**s['cross'](z,x)} for x in [-34,-32,-29,-27,27,29,32,34]]})
rep={'status':'EXACT_TRIANGLE_BOX_USB_AND_SOURCE_COVER_WIDTH_SCREEN','usb':rows,'width_probes':width,'limits':['Plug18x10 nominal envelope is not selected connector/cable verification.','Zero surface intersection does not prove cable bend clearance or housing opening.','Width samples are actual surfaces, not certified shell thickness.']}
(ROOT/'evidence/USB-and-cover-width-screen.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rows,indent=2));print([(r['z'],[(p['x'],p['rear']) for p in r['rear_crossings']]) for r in width])
