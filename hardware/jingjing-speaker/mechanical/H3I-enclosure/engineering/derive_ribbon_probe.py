"""A full-width routing probe, explicitly not a manufacturable harness release."""
from pathlib import Path
import json, math
import numpy as np

HERE=Path(__file__).resolve().parent
P0=np.array([-6.5,39.473,100.0])
P3=np.array([0.0,25.95,116.0])
P1=P0+np.array([0,0,8.0]); P2=P3-np.array([0,0,8.0])
t=np.linspace(0,1,201)
point=(1-t)[:,None]**3*P0+3*((1-t)**2*t)[:,None]*P1+3*((1-t)*t*t)[:,None]*P2+t[:,None]**3*P3
v=3*(1-t)[:,None]**2*(P1-P0)+6*((1-t)*t)[:,None]*(P2-P1)+3*t[:,None]**2*(P3-P2)
a=6*(1-t)[:,None]*(P2-2*P1+P0)+6*t[:,None]*(P3-2*P2+P1)
T=v/np.linalg.norm(v,axis=1)[:,None]
W=np.array([1,0,0])[None,:]-T*T[:,0,None]
W=W/np.linalg.norm(W,axis=1)[:,None]
N=np.cross(T,W)
corners=np.array([point+s*13.5*W+q*.6*N for s in [-1,1] for q in [-1,1]]).transpose(1,0,2)
k=np.linalg.norm(np.cross(v,a),axis=1)/np.linalg.norm(v,axis=1)**3
r=1/k[k>1e-12]
dy=abs(P3[1]-P0[1]);dz=P3[2]-P0[2]
out={'status':'FULL_WIDTH_GEOMETRY_PROBE_BLOCKED_FOR_HARNESS_RELEASE',
     'units':'mm','start':'Main cap engineering reserve +w exit; exact termination datum pending',
     'end':'Audio cap engineering reserve -w exit; exact termination datum pending',
     'bezier_control_points_world_mm':[p.tolist() for p in [P0,P1,P2,P3]],
     'crosssection_mm':[27,1.2],'section_width_rule':'ProjectworldX into plane normal to tangent; endpoints widthworldX. This is a geometric sweep, not proof of a developable or unstrained ribbon.',
     'centerline_length_mm':float(np.linalg.norm(np.diff(point,axis=0),axis=1).sum()),
     'sampled_min_centerline_curvature_radius_mm':float(r.min()),
     'full_probe_bbox_world_mm':[corners.reshape(-1,3).min(0).tolist(),corners.reshape(-1,3).max(0).tolist()],
     'coplanar_YZ_if_centers_X_aligned':{'requires_main_or_audio_native_connector_position_change':True,'X_mismatch_mm':float(P3[0]-P0[0]),'Y_offset_mm':dy,'Z_gap_mm':dz,'two_equal_tangent_arc_radius_mm':(dy**2+dz**2)/(4*dy),'two_arc_turn_each_deg':math.degrees(2*math.atan2(dy,dz))},
     'do_not_freeze_length_from_centerline':True,
     'why_not_passed':['Actual cable minimum static bend radius not verified; sampled curve can be much tighter thanR10 engineering trial','6.5mm lateral offset bends a27mmwide ribbon edgewise unless an intentional twist/fold or connector shift is designed','Connector exit datums are conservative reserve edges, not measured clamp slot coordinates','Sweep contains no cable elasticity, fold thickness buildup, termination tails or installation slack','No collision checks against all real PCBparts, carrier, cover or unmodified decorative skin','Continuity1to1/key/rededge must be drawn and tested; no alternate signal pinout is authorized'],
     'next_layout_choices':[{'option':'align header centers then planarS','action':'If appearance/structure allows, next ECAD revision can shift J101orJ2 6.5mm inworldX and provide sufficient vertical gap for verified bendradius; preserve1to1net order','native_change_made':False},{'option':'deliberate soft reverse loop','action':'CAD a larger service loop using the actual cable construction and actual clamped exit; reservefull27mmwidth and layers. A rearward loop is limitedbycover aroundY42 and acousticduct aboveZ128, so it cannot be accepted as a free line.'}],
     'sample_count':len(point),'samples':[{'center':p.tolist(),'width_axis':w.tolist(),'thickness_axis':n.tolist(),'corners':c.tolist()} for p,w,n,c in zip(point,W,N,corners)]}
(HERE/'ribbon-route-probe.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
np.savez_compressed(HERE/'ribbon-route-probe.npz',center=point,tangent=T,width_axis=W,thickness_axis=N,corners=corners)
print({k:v for k,v in out.items() if k not in ['samples','why_not_passed','next_layout_choices']})
