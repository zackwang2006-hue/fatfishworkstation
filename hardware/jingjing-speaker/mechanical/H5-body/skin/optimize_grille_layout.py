from pathlib import Path
import numpy as np,json,math
from scipy.ndimage import distance_transform_edt,map_coordinates
R=Path(__file__).resolve().parent;d=np.load(R/'input/grille_nearfield_grid.npz');x=d['x'];z=d['z'];field=distance_transform_edt(d['distance']>=5.2,sampling=(.15,.15));pitch=3.2;dy=pitch*np.sqrt(3)/2;best=[]
base=np.array([[(i+.5*(j&1))*pitch,j*dy]for j in range(-8,9)for i in range(-8,9)])
for angle in np.arange(0,60,2):
 rot=np.array([[np.cos(np.deg2rad(angle)),-np.sin(np.deg2rad(angle))],[np.sin(np.deg2rad(angle)),np.cos(np.deg2rad(angle))]])
 for ox in np.arange(0,pitch,.2):
  for oz in np.arange(0,dy,.2):
   p=(base+[ox,oz])@rot.T;p=p[np.linalg.norm(p,axis=1)<=17.2+1e-8];p[:,1]+=131;q=map_coordinates(field,np.array([(p[:,0]-x[0])/.15,(p[:,1]-z[0])/.15]),order=1,mode='constant',cval=0);valid=p[q>=1.32];score=(len(valid),float(q[q>=1.32].sum()))
   if not best or score>best[0]:best=[score,float(angle),[float(ox),float(oz)],valid]
score,angle,phase,p=best;pair=np.linalg.norm(p[:,None]-p[None,:],axis=2)+np.eye(len(p))*1000;area=.5*48*1.2**2*np.sin(2*np.pi/48)*len(p);report={'status':'OPTIMIZED_HEX_GRILLE_CANDIDATE_REQUIRES_EXACT_RAY_RECHECK','old_holes':109,'old_any_aperture_sample_under2mm':19,'old_whole_holes_remaining_after_closing_under2':90,'old_whole_holes_clear5mm':84,'new_hole_count':len(p),'hole_diameter_mm':2.4,'pitch_mm':pitch,'rotation_deg':angle,'phase_mm':phase,'minimum_center_distance_mm':float(pair.min()),'minimum_nominal_web_mm':float(pair.min()-2.4),'projected_polygon_area_mm2':float(area),'grille_hole_centers_XZ':p.tolist(),'source_grid_spacing_mm':.15,'source_distance_threshold_mm':5.2,'required_grid_clearance_radius_mm':1.32,'limits':['Grid clearance is a necessary sampled screen; recheck all exact aperture samples before geometry mutation.','Area cannot predict acoustic response.']};(R/'evidence/grille-layout-proposal.json').write_text(json.dumps(report,indent=2));print({k:v for k,v in report.items()if k!='grille_hole_centers_XZ'})
