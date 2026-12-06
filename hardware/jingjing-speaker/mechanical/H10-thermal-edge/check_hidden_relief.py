from pathlib import Path
import json,hashlib
import numpy as np
import trimesh,manifold3d as mf
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
V=PROJ/'verification/h10/mechanical';V.mkdir(exist_ok=True,parents=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p)}
def solid(m):return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
src=PROJ/'mechanical/H6T-tail/output/H6T_P04_tail_enlarged_R4.stl';dst=ROOT/'output/H10_P04_hidden_thermal_lip_R1_candidate.stl'
old=trimesh.load_mesh(src,process=True);new=trimesh.load_mesh(dst,process=True)
removedp=ROOT/'construction/H10_hidden_lip_R1_removed.stl';rm=trimesh.load_mesh(removedp,process=True);rq=solid(rm)
basep=PROJ/'mechanical/H5-body/skin/output/H5_curved_perforated_cover_with_duct.stl';base=solid(trimesh.load_mesh(basep,process=True))
base_loss=float((rq^base).volume())
# If the first exterior depth is unchanged in a view, this part's removed inner
# surface is not visible in that sampled orthographic view. Other parts only occlude more.
camdefs=[('rear',[0,1,0]),('rear30right',[.5,.8660254,0]),('rear30left',[-.5,.8660254,0]),('rear20up',[0,.9396926,.3420201]),('rear20down',[0,.9396926,-.3420201]),('top',[0,0,1])]
rows=[];center=rm.bounds.mean(axis=0)
for name,cv in camdefs:
 cam=np.array(cv,dtype=float);cam/=np.linalg.norm(cam);ref=np.array([0,0,1]) if abs(cam[2])<.99 else np.array([0,1,0]);u=np.cross(ref,cam);u/=np.linalg.norm(u);v=np.cross(cam,u)
 uv=np.column_stack([(rm.vertices-center)@u,(rm.vertices-center)@v]);lo=uv.min(0)-.08;hi=uv.max(0)+.08
 xx,yy=np.meshgrid(np.linspace(lo[0],hi[0],64),np.linspace(lo[1],hi[1],64));orig=center+cam*100+xx.ravel()[:,None]*u+yy.ravel()[:,None]*v;directions=np.tile(-cam,(len(orig),1))
 depths=[]
 for m in [old,new]:
  loc,ri,ti=m.ray.intersects_location(orig,directions,multiple_hits=False);d=np.full(len(orig),np.inf)
  for pt,i in zip(loc,ri):d[int(i)]=float(np.linalg.norm(pt-orig[i]))
  depths.append(d)
 same_mask=np.isfinite(depths[0])==np.isfinite(depths[1]);both=np.isfinite(depths[0])&np.isfinite(depths[1]);delta=np.abs(depths[0][both]-depths[1][both])
 changed=int(np.count_nonzero(~same_mask))+int(np.count_nonzero(delta>1e-5))
 rows.append({'view':name,'camera_outward_direction':cam.tolist(),'rays':len(orig),'first_depth_changed_over_1e_5mm':changed,'max_depth_delta_mm':float(delta.max()) if len(delta) else 0,'projection_bounds_mm':[lo.tolist(),hi.tolist()]})
 np.savez_compressed(ROOT/'evidence'/f'R1_depth_{name}.npz',origins_mm=orig,directions=directions,source_depth_mm=depths[0],candidate_depth_mm=depths[1])
 print(name,rows[-1]['first_depth_changed_over_1e_5mm'],rows[-1]['max_depth_delta_mm'],flush=True)
# The previously continuous finite air tube is checked on the actual new mesh.
newq=solid(new);airchecks=[]
for idx in [12,15]:
 p=PROJ/f'mechanical/H6-body/skin/construction/thermal-side-channel-review/vent{idx}_continuous_0p5mm_air_tube.stl'
 q=solid(trimesh.load_mesh(p,process=True));val=float((q^newq).volume());airchecks.append({'source':rec(p),'vent_index':idx,'continuous_tube_diameter_mm':.5,'intersection_mm3':val})
out={'status':'BOUNDED_CANDIDATE_REVIEW_NOT_AUTOMATIC_PROMOTION','source_bindings':[rec(p) for p in [src,dst,removedp,basep]],'removed_bounds_mm':rm.bounds.tolist(),'removed_volume_mm3':float(rq.volume()),'removed_vs_original_engineering_cover_mm3':base_loss,'view_depth_checks':rows,'all_sampled_view_depths_unchanged':all(r['first_depth_changed_over_1e_5mm']==0 for r in rows),'continuous_side_air_routes':airchecks,'motion_space_reasoning':'Pure subtraction; cannot introduce new collision against an otherwise unchanged fixed/moving obstacle. This is not new structural validation.','protected_voice_holes':'Removal ROI Z155.25..155.85 is outside the speaker grille area, with no addition anywhere.','limits':['Finite directions and64x64 pixels each do not prove every possible viewing direction unchanged.','Only one1mm subsection of vent15 tip is treated. Other upper vent thin regions remain.','0.305mm vertical endpoint is a challenge feature, not an accepted SLA wall or load-bearing minimum.','No actual print/support/temperature result.']}
(V/'thermal-R1-bounded-review.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps({'base_loss':base_loss,'views':rows,'air':airchecks},indent=2))
