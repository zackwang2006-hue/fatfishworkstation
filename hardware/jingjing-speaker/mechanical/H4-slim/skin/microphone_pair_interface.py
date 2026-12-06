from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent
ns={'__file__':str(ROOT/'probe_microphone_islands.py')};exec(compile((ROOT/'probe_microphone_islands.py').read_text().split('rows=[]')[0],str(ROOT/'probe_microphone_islands.py'),'exec'),ns)
rows=[]
for x in [-25,25]:
 o,u,v,w,p=ns['pose'](x,195,5.2);matrix=np.eye(4);matrix[:3,:3]=np.stack([u,v,w],axis=1);matrix[:3,3]=o;hits=[]
 for name,mesh in ns['s']['meshes'].items():
  tri=mesh.triangles;e1=tri[:,1]-tri[:,0];e2=tri[:,2]-tri[:,0];h=np.cross(w,e2);a=(e1*h).sum(1);ok=np.abs(a)>1e-9;inv=1/np.where(ok,a,1);q0=p-tri[:,0];aa=inv*(q0*h).sum(1);q=np.cross(q0,e1);bb=inv*(q*w).sum(1);tt=inv*(q*e2).sum(1);ok&=(aa>=0)&(bb>=0)&(aa+bb<=1)&(tt>.05)&(tt<40)
  if ok.any():hits.append({'source':name,'distance_from_outer_port_mm':float(tt[ok].min())})
 sensor=p-w*4.1
 rows.append({'side':'left' if x<0 else 'right','port_world_mm':p.tolist(),'outward_axis':w.tolist(),'board_local_to_world':matrix.tolist(),'actual_microphone_top_port_world_mm':sensor.tolist(),'straight_duct_length_mm':4.1,'duct_diameter_candidate_mm':2.4,'outward_40mm_center_ray_hits':hits})
distance=float(np.linalg.norm(np.array(rows[0]['actual_microphone_top_port_world_mm'])-rows[1]['actual_microphone_top_port_world_mm']))
rep={'status':'DUAL_MIC_PLACEMENT_CANDIDATE_NOT_ACOUSTIC_OR_CAVITY_APPROVAL','source':'healthy R3e uniform1.20','board_size_mm':[10,12,1],'local_sensor_port':[5,8.375,1.1],'mic_top_height':1.1,'actual_pair_spacing_mm':distance,'placements':rows,'limits':['Right board necessary exterior probe only; left full component-envelope probe still required.','Original Body has multiple ornamental/skin layers; actual hollowing/clamp/boot is not yet modeled.','A clear center ray does not prove full aperture directivity or acoustic response.']}
(ROOT/'evidence/microphone-pair-interface.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rep,indent=2))
