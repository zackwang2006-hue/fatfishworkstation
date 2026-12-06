from pathlib import Path
import numpy as np,json,trimesh,hashlib
R=Path(__file__).resolve().parent;fp=R/'output/H5_torso_front_integrated_clearance.stl';front=trimesh.load_mesh(fp);pose=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text());rows=[]
for p in pose['placements']:
 name='H5_Mic'+p['side'].title()+'_MIC_front_cradle';cp=R.parent/'harness'/(name+'.stl');cradle=trimesh.load_mesh(cp);missing=trimesh.boolean.difference([cradle,front],engine='manifold');T=np.array(p['board_local_to_world']);tri=(front.triangles-T[:3,3])@T[:3,:3];a=tri[:,0];e1=tri[:,1]-a;e2=tri[:,2]-a;direction=np.array([0.,0,1]);h=np.cross(direction,e2);det=np.einsum('ij,ij->i',e1,h);ii=np.flatnonzero(abs(det)>1e-12);seat=[]
 for angle in np.arange(0,360,45):
  origin=np.array([3+1.8*np.cos(np.deg2rad(angle)),5.125+1.8*np.sin(np.deg2rad(angle)),2.8]);inv=1/det[ii];s=origin-a[ii];u=np.einsum('ij,ij->i',s,h[ii])*inv;q=np.cross(s,e1[ii]);v=q@direction*inv;t=np.einsum('ij,ij->i',e2[ii],q)*inv;ok=(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(t>=0)&(t<=2);seat.append({'angle':int(angle),'surface_w':float(2.8+t[ok].min())if ok.any()else None})
 rows.append({'side':p['side'],'cradle_sha256':hashlib.sha256(cp.read_bytes()).hexdigest(),'cradle_volume':float(cradle.volume),'cradle_minus_final_shell_mm3':abs(float(missing.volume)),'boot_annular_seat_samples':seat})
(R/'evidence/preserved-mic-bearing-and-seal-interfaces.json').write_text(json.dumps({'status':'ACTUAL_CRADLE_PRESERVATION_AND_NOMINAL_BOOT_SEAT_CHECK','front_sha256':hashlib.sha256(fp.read_bytes()).hexdigest(),'rows':rows,'limits':['Sampling does not establish full seal contact pressure or manufacturing tolerances.']},indent=2));print(json.dumps(rows,indent=2))
