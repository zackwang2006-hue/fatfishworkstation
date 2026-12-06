from pathlib import Path
import numpy as np,json
ROOT=Path(__file__).resolve().parent;ns={'__file__':str(ROOT/'probe_microphone_islands.py')};exec(compile((ROOT/'probe_microphone_islands.py').read_text().split('rows=[]')[0],str(ROOT/'probe_microphone_islands.py'),'exec'),ns)
rows=[];depth=6.5
for x in [-22,22]:
 z=210.;y=ns['front'](x,z)[0];angle=np.deg2rad(20);u=np.array([1.,0,0]);v=np.array([0,np.sin(angle),np.cos(angle)]);w=np.cross(u,v);p=np.array([x,y,z]);o=p-w*depth-u*5-v*8.375;M=np.eye(4);M[:3,:3]=np.stack([u,v,w],axis=1);M[:3,3]=o;checks=[];missing=0
 for name,lo,hi in ns['boxes']:
  values=[];samples=[]
  for a in np.linspace(lo[0],hi[0],6):
   for b in np.linspace(lo[1],hi[1],6):
    for c in [lo[2],hi[2]]:
     q=o+u*a+v*b+w*c;fr,bk=ns['front'](q[0],q[2])
     if fr is None:missing+=1;continue
     margin=min(q[1]-fr,bk-q[1]);values.append(margin);samples.append({'local_uvw':[float(a),float(b),float(c)],'world_xyz':q.tolist(),'front_back_Y':[fr,bk],'margin':margin})
  checks.append({'component':name,'minimum_Y_exterior_margin_mm':min(values) if values else None,'limiting_sample':min(samples,key=lambda a:a['margin']) if samples else None})
 hits=[]
 for name,mesh in ns['s']['meshes'].items():
  tri=mesh.triangles;e1=tri[:,1]-tri[:,0];e2=tri[:,2]-tri[:,0];h=np.cross(w,e2);aa=(e1*h).sum(1);ok=np.abs(aa)>1e-9;iv=1/np.where(ok,aa,1);q0=p-tri[:,0];uu=iv*(q0*h).sum(1);q=np.cross(q0,e1);vv=iv*(q*w).sum(1);tt=iv*(q*e2).sum(1);ok&=(uu>=0)&(vv>=0)&(uu+vv<=1)&(tt>.05)&(tt<40)
  if ok.any():hits.append({'source':name,'closest_distance_mm':float(tt[ok].min())})
 rows.append({'side':'left' if x<0 else 'right','port_world_mm':p.tolist(),'outward_axis':w.tolist(),'board_local_to_world':M.tolist(),'actual_microphone_top_port_world_mm':(p-w*(depth-1.1)).tolist(),'straight_duct_length_mm':depth-1.1,'duct_inner_diameter_mm':3.0,'length_to_diameter_ratio':(depth-1.1)/3,'full_component_box_necessary_screen':checks,'missing_samples':missing,'front_center_ray_obstructions':hits})
rep={'status':'FRONT_PAIR_PLACEMENT_CANDIDATE_ACTUAL_CLAMP_AND_BODY_CUT_PENDING','board_size_mm':[10,12,1],'sensor_local_top_port':[5,8.375,1.1],'actual_acoustic_port_spacing_mm':float(np.linalg.norm(np.array(rows[0]['actual_microphone_top_port_world_mm'])-rows[1]['actual_microphone_top_port_world_mm'])),'placements':rows,'limits':['Necessary exterior surface bounds do not prove hollow body or full component fit.','Direct5.4mm ducts are explicit candidates, not passed frequency/directivity/AEC tests.','No facial mesh modification required; actual Body drilling and clamp are still pending.']}
(ROOT/'evidence/microphone-front-pair-interface.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rep,indent=2))
