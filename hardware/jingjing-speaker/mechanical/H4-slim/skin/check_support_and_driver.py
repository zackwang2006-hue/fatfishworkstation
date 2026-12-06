from pathlib import Path
import numpy as np,json,trimesh,hashlib
from scipy.interpolate import LinearNDInterpolator
ROOT=Path(__file__).resolve().parent;d=np.load(ROOT/'evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];i=d['inner_vertices'];interp=LinearNDInterpolator(v[:,[0,2]],i[:,1]);cover=trimesh.load_mesh(ROOT/'output/SKIN_H4_curved_cover_closed_blank.stl')
support=ROOT.parent/'support/output/S4_05_hidden_upper_fork.stl'
fork=trimesh.load_mesh(support);hit=trimesh.boolean.intersection([cover,fork],engine='manifold');probes=[]
for radius in [20.1,20.8,22]:
 for zc in [129,130,131]:
  grid=np.array([(x,z) for x in np.arange(-radius,radius+.001,.25) for z in np.arange(zc-radius,zc+radius+.001,.25) if x*x+(z-zc)**2<=radius**2]);yy=interp(grid);m=int(np.nanargmin(yy));probes.append({'radius':radius,'center_Z':zc,'flat_rear_face_limit_Y':float(yy[m]),'limiting_XZ':grid[m].tolist(),'missing':int(np.isnan(yy).sum()),'wall_clearance0p3_Y_limit':float(yy[m]-.3)})
rep={'status':'ACTUAL_FORK_COVER_INTERSECTION_AND_DRIVER_REAR_FACE_SCREEN','cover_sha256':hashlib.sha256((ROOT/'output/SKIN_H4_curved_cover_closed_blank.stl').read_bytes()).hexdigest(),'fork_path':str(support),'fork_sha256':hashlib.sha256(support.read_bytes()).hexdigest(),'intersection_mm3':float(hit.volume) if len(hit.faces) else 0.0,'intersection_bounds_mm':hit.bounds.tolist() if len(hit.faces) else None,'disc_inner_cover_screen':probes,'limits':['Cover includes all inner wall, before speaker-hole removal; flat disc reaching this limit touches cover locally.','Disc grid is0.25mm necessary geometry screen; actual driver flange and mounting seal require full solid validation.','No sound quality inference from available volume.']}
(ROOT/'evidence/support-and-driver-screen.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rep,indent=2))
