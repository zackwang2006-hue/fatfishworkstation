from pathlib import Path
import json,numpy as np
ROOT=Path(__file__).resolve().parent
scope={'__file__':str(ROOT/'probe_compact.py')};exec(compile((ROOT/'probe_compact.py').read_text().split('boards=[]')[0],str(ROOT/'probe_compact.py'),'exec'),scope)
common=scope['common_range'];crossings=scope['crossings'];cross=scope['cross'];section=scope['section'];meshes=scope['meshes']
main=common(82.4,94,27,.4);audio=common(100.2,106,18,.4)
dense_main=[{'board_A_Z':z,**common(z-1.6,z+10,27,.2)} for z in [85,86,87,88]]
# Exact triangle/box clipping: a surface test, no assumption of source solidity.
def clip(poly,axis,bound,keep_low):
 out=[]
 for a,b in zip(poly,np.roll(poly,-1,axis=0)):
  da=(a[axis]-bound)*(1 if keep_low else -1);db=(b[axis]-bound)*(1 if keep_low else -1);ina=da<=1e-8;inb=db<=1e-8
  if ina:out.append(a)
  if ina!=inb:out.append(a+(b-a)*da/(da-db))
 return np.array(out)
def clipped_triangles(mesh,lo,hi):
 tri=mesh.triangles;mask=np.all(tri.max(1)>=lo,axis=1)&np.all(tri.min(1)<=hi,axis=1);pts=[];count=0
 for p in tri[mask]:
  for axis in range(3):
   p=clip(p,axis,lo[axis],False)
   if len(p)<3:break
   p=clip(p,axis,hi[axis],True)
   if len(p)<3:break
  if len(p)>=3:pts.extend(p.tolist());count+=1
 return {'triangle_count':count,'intersection_bounds_mm':[np.min(pts,axis=0).tolist(),np.max(pts,axis=0).tolist()] if pts else None}
strip=[]
for n,m in meshes.items():
 hit=clipped_triangles(m,np.array([-6,26,0]),np.array([6,29,112]))
 if hit['triangle_count']:strip.append({'source':n,**hit})
profile=[{'z':z,'center':cross(z,0),'edges':[cross(z,-6),cross(z,6)]} for z in range(65,116,2)]
rep={'status':'FROZEN_STACK_NECESSARY_SCREEN_NOT_FIT_RELEASE','main_A_Z84_REJECTED':main,'dense_main_0p2mm_Z_steps':dense_main,'main_Y_requested':[-15,25],'audio_A_Z103p5':audio,'audio_Y_requested':[-12,13],'strip_assumed_box_mm':[[-6,26,0],[6,29,112]],'strip_exact_triangle_box_hits':strip,'rear_skin_profile':profile,'limits':['Main84 fails due source folds near Z83.2/X-22; finer probes provided for alternatives.','Main B-side tall USB/mute need their localized positions tested separately, not included as a full-board box.','Strip width12mm is an explicit assumption pending root CAD.','Triangle/box hits locate source intersections, not contact/penetration volume or load path validity.','Rear skin absent between legs means strip visible unless separately covered; visibility is not itself a structural collision.']}
(ROOT/'evidence/frozen-stack-and-spine-screen.json').write_text(json.dumps(rep,indent=2),encoding='utf-8')
print('MAIN84',main['common_Y_range_after_2mm_Y_proxy'],'AUDIO103.5',audio['common_Y_range_after_2mm_Y_proxy']);print('STRIP',json.dumps(strip))
