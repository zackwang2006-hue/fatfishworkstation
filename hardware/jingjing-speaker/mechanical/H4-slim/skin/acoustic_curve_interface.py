"""Actual curved cover interface rings for root CAD duct/seal design."""
from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent
ns={'__file__':str(ROOT/'cover_mount_interfaces.py')};exec(compile((ROOT/'cover_mount_interfaces.py').read_text().split('rows=[]')[0],str(ROOT/'cover_mount_interfaces.py'),'exec'),ns)
ray=ns['ray'];vo=ns['vo'];vi=ns['vi'];rings=[]
for radius in [18.0,19.0,19.8,20.1,20.8]:
 p=[]
 for angle in np.linspace(0,2*np.pi,181)[:-1]:
  x=float(radius*np.cos(angle));z=float(131+radius*np.sin(angle));p.append({'x':x,'z':z,'inner_Y':ray(vi,x,z),'outer_Y':ray(vo,x,z)})
 rings.append({'radius':radius,'center_Z':131,'inner_Y_min':min(a['inner_Y'] for a in p),'inner_Y_max':max(a['inner_Y'] for a in p),'points':p})
rep={'status':'ACTUAL_CURVED_COVER_RING_DATA_FOR_DUCT_NOT_ACOUSTIC_APPROVAL','cover_file':'output/SKIN_H4_curved_cover_closed_blank.stl','axis':[0,1,0],'suggested_driver_max_radius':20.1,'suggested_driver_front_Y':12.0,'cup_lip_radius20p8_Ymax_with0p3':11.54,'rings':rings,'limitations':['Ring data from real cover triangles, not an assumed planar grille.','Duct/gasket must avoid the moving diaphragm and preserve driver rim fixing; hardware drawing defines actual usable rim.','Rear chamber volume and acoustic response require final CAD and measurement.']}
(ROOT/'evidence/acoustic-curve-interface.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print([(r['radius'],r['inner_Y_min'],r['inner_Y_max']) for r in rings])
