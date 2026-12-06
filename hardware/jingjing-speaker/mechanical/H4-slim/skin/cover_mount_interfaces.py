"""Measure cover screw-axis intersections from actual closed-shell triangles."""
from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;d=np.load(ROOT/'evidence/curved-cover-closed-blank.npz');f=d['outer_faces'];vo=d['outer_vertices'];vi=d['inner_vertices']
def ray(v,x,z):
 t=v[f];p=t[:,:,[0,2]];a=p[:,1]-p[:,0];b=p[:,2]-p[:,0];det=a[:,0]*b[:,1]-a[:,1]*b[:,0];ok=np.abs(det)>1e-9;q=np.array([x,z])-p[:,0];den=np.where(ok,det,1);s=(q[:,0]*b[:,1]-q[:,1]*b[:,0])/den;u=(a[:,0]*q[:,1]-a[:,1]*q[:,0])/den;ok&=(s>=-1e-8)&(u>=-1e-8)&(s+u<=1+1e-8);yy=t[:,0,1]+s*(t[:,1,1]-t[:,0,1])+u*(t[:,2,1]-t[:,0,1]);assert ok.any(),(x,z);return float(yy[ok].mean())
rows=[]
for x,z in [(-30,97),(30,97),(-8,158),(8,158)]:
 outer=ray(vo,x,z);inner=ray(vi,x,z);around=[(ray(vo,x+3*np.cos(t),z+3*np.sin(t)),ray(vi,x+3*np.cos(t),z+3*np.sin(t))) for t in np.linspace(0,2*np.pi,49)[:-1]]
 rows.append({'centre_XZ':[x,z],'axis':[0,1,0],'hole_diameter_mm':2.4,'outer_Y':outer,'inner_Y':inner,'drill_cylinder_endpoints_mm':[[x,inner-3,z],[x,outer+3,z]],'fixed_lip_rear_Y_at_centre':inner-.3,'fixed_boss_rear_Y_no_collision_limit':min(p[1] for p in around)-.3,'R3_neighborhood_outer_Y_range':[min(p[0] for p in around),max(p[0] for p in around)],'R3_neighborhood_inner_Y_range':[min(p[1] for p in around),max(p[1] for p in around)]})
report={'status':'MEASURED_CURVED_COVER_MOUNT_AXES_NOT_YET_DRILLED','cover_top_Z':162,'cover_top_halfwidth':10.5,'mounts':rows,'fixed_lip_proposal':{'width_in_XZ_mm':3,'cover_to_lip_clearance_Y_mm':.3,'lip_thickness_Y_min_mm':2.0,'method':'Fixed border beneath cover, rear face derived from actual inner cover minus0.3; make independent closed ring. Bosses join inner carrier; no reliance on ornamental skin for bearing.'},'limits':['Screw bearing lands on a curved surface require local spot-face/boss detail; raw cylindrical holes are not a finished fastening design.','Cover attachment bosses and acoustic duct must avoid one another; root CAD freezes dimensions.']}
(ROOT/'evidence/cover-mount-interfaces.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(rows,indent=2))
