"""Directed, deterministic face-normal probes in named risk regions, not whole-shell qualification."""
from pathlib import Path
import json,hashlib,gc
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent;O=ROOT/'thin-feature-review';O.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=json.loads((ROOT.parent/'H7-print-prep/process-plan-19-parts.json').read_text(encoding='utf-8'))
parts={p['id']:p for p in plan['parts']}
regions=[
('P11','left_front_hair_tip','Z169.49..178',lambda c:(c[:,2]<178),[0,1]),
('P12','right_front_hair_tip','Z169.49..178',lambda c:(c[:,2]<178),[0,1]),
('P13','rear_hair_low_tips','Z142.95..153',lambda c:(c[:,2]<153),[0,1]),
('P04','accepted_enlarged_tail_distal','X>40,Y>60',lambda c:(c[:,0]>40)&(c[:,1]>60),[0,2]),
('P04','upper_thermal_relief_edges','X4.4..9.6,Y8..32,Z151..155.3',lambda c:(c[:,0]>4.4)&(c[:,0]<9.6)&(c[:,1]>8)&(c[:,1]<32)&(c[:,2]>151)&(c[:,2]<155.3),[1,2]),
('E01','speaker_rim_outer_wall','R_XZ=21.90..22.05 around(0,131),Y4.6..8.4',lambda c:(np.hypot(c[:,0],c[:,2]-131)>21.9)&(np.hypot(c[:,0],c[:,2]-131)<22.05)&(c[:,1]>4.6)&(c[:,1]<8.4),[0,2]),
('E01','upper_torso_load_post','nearX=+/-8,Y=-6,Z161.8..165.5',lambda c:(np.minimum(np.hypot(c[:,0]-8,c[:,1]+6),np.hypot(c[:,0]+8,c[:,1]+6))<3.55)&(c[:,2]>161.8)&(c[:,2]<165.5),[0,2]),
('E05','base_roof_top','Z~0,X-70..70,Y-50..70',lambda c:(np.abs(c[:,2])<.001)&(np.abs(c[:,0])<70)&(c[:,1]>-50)&(c[:,1]<70),[0,1])]
results=[];mesh_cache={}
for pid,name,definition,selector,axes in regions:
 p=parts[pid];source=PROJ/p['baseline']['path_from_project_root'];assert sha(source)==p['baseline']['sha256']
 if pid not in mesh_cache:
  mesh_cache[pid]=trimesh.load_mesh(source,process=True)
 m=mesh_cache[pid];assert m.is_watertight and m.is_winding_consistent and m.volume>0
 ids=np.flatnonzero(selector(m.triangles_center)&(m.area_faces>1e-8));assert len(ids),name
 cent=m.triangles_center[ids];order=np.lexsort((cent[:,1],cent[:,2],cent[:,0]));ids=ids[order]
 selected=ids[np.unique(np.linspace(0,len(ids)-1,min(256,len(ids)),dtype=int))]
 origins=m.triangles_center[selected];norm=m.face_normals[selected];eps=.0005
 loc,ri,fi=m.ray.intersects_location(origins-norm*eps,-norm,multiple_hits=False)
 probes=[]
 for point,j,k in zip(loc,ri,fi):
  d=float(np.linalg.norm(point-origins[j]));cos=float(np.dot(norm[j],m.face_normals[k]))
  probes.append({'source_triangle':int(selected[j]),'point_world_mm':origins[j].tolist(),'inward_direction':(-norm[j]).tolist(),'exit_triangle':int(k),'exit_point_world_mm':point.tolist(),'normal_chord_mm':d,'opposite_normal_dot':cos,'opposing_wall_like':cos<-.5,'below_0p8_review_trigger':d<.8,'below_0p3_challenge_range':d<.3})
 chord=np.array([x['normal_chord_mm'] for x in probes]);opp=[x['normal_chord_mm'] for x in probes if x['opposing_wall_like']]
 r={'id':name,'part_id':pid,'source':p['baseline'],'ROI_definition_world_mm':definition,'selection':'Every eligible face enumerated; at most256 evenly indexed samples after lexicographic face-centre sort. No random sampling.','eligible_face_count':len(ids),'probes_requested':len(selected),'probes_with_exit':len(probes),'initial_inward_offset_mm':eps,'normal_chord_min_mm':float(chord.min()) if len(chord) else None,'normal_chord_percentiles_mm':np.percentile(chord,[5,50,95]).tolist() if len(chord) else [],'opposing_wall_like_count':len(opp),'opposing_wall_like_min_mm':min(opp) if opp else None,'below_0p8_count':sum(x['below_0p8_review_trigger'] for x in probes),'below_0p3_count':sum(x['below_0p3_challenge_range'] for x in probes),'probes':probes,'qualification':'LOCAL_DIRECTED_GEOMETRY_WARNING_ONLY_NOT_MINIMUM_WALL_CERTIFICATE','limits':['Terminal/curved/grazing surfaces may produce small chords; even an opposing normal is not a structural thickness guarantee.','256 samples cannot prove unprobed faces or final slicer feature resolution.','0.8mm is a generic SLA review trigger from JLC service guidance, not selected resin approval; long hairs and large skins may need more.','No automatic thickening, clipping or appearance changes applied.']}
 path=O/f'{name}.json';path.write_text(json.dumps(r,indent=2),encoding='utf-8')
 fig,ax=plt.subplots(figsize=(7,5));pts=np.array([x['point_world_mm'] for x in probes])
 sc=ax.scatter(pts[:,axes[0]],pts[:,axes[1]],c=np.minimum(chord,2),s=12,cmap='viridis',vmin=0,vmax=2);fig.colorbar(sc,ax=ax,label='directed normal chord mm (clipped at2)')
 ax.set_xlabel('XYZ'[axes[0]]+' mm');ax.set_ylabel('XYZ'[axes[1]]+' mm');ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_title(name+'\nLocal risk probes; not global minimum wall',fontsize=10)
 fig.tight_layout();fig.savefig(O/f'{name}.png',dpi=160);plt.close(fig)
 results.append({k:v for k,v in r.items() if k!='probes'});print(pid,name,'n',len(probes),'min',r['normal_chord_min_mm'],flush=True)
report={'status':'DIRECTED_THIN_FEATURE_REVIEW_NOT_PRINT_RELEASE','regions':results,'source_geometry_modified':False,'pending':['Supplier feature-resolution/support-removal review of actual thin regions.','Actual SLA material/print/cure coupon result; no blanket strengthening assumption.','Complete layer-based islands/suction cups and global wall-thickness analysis remain unperformed.']}
(ROOT/'directed-thin-feature-review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('DONE',len(results),'directed regions',flush=True)
