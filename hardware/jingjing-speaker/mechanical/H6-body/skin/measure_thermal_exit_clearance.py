from geometry_core import *
p=O/'H6_curved_cover_restored_airways.stl';m=trimesh.load_mesh(p);defs=json.loads((H/'evidence/finished-cover-parts-report.json').read_text())
d=np.load(R.parents[1]/'H4-slim/skin/evidence/curved-cover-closed-blank.npz');outer=trimesh.Trimesh(d['outer_vertices'],d['outer_faces'],process=False)
rows=[]
for i,a in enumerate(defs['vents']):
 nx,nz=40,12;points=np.array([[a['x']-a['width']/2+(ix+.5)*a['width']/nx,-20,a['z']-a['height']/2+(iz+.5)*a['height']/nz]for ix in range(nx)for iz in range(nz)]);dirs=np.tile([0,1,0],(len(points),1))
 loc,ri,ti=outer.ray.intersects_location(points,dirs,multiple_hits=True);surf=np.full(len(points),np.nan)
 for v,r in zip(loc,ri):surf[r]=v[1]
 assert np.isfinite(surf).all();loc,ri,ti=m.ray.intersects_location(points,dirs,multiple_hits=True);clear=np.full(len(points),np.inf);first={}
 for v,r,f in zip(loc,ri,ti):
  dist=v[1]-surf[r]
  if dist>=-1e-5 and dist<clear[r]:clear[r]=dist;first[int(r)]={'point_mm':v.tolist(),'distance_mm':float(dist),'face':int(f)}
 area=a['width']*a['height'];finite=clear[np.isfinite(clear)];near=[v for k,v in first.items()if v['distance_mm']<5];rows.append({'index':i,**a,'projected_area_mm2':area,'equal_area_samples':len(points),'minimum_positive_clearance_mm':float(finite.min())if len(finite)else None,'near_2mm_blocked_projected_area_mm2':float((clear<2).mean()*area),'near_5mm_blocked_projected_area_mm2':float((clear<5).mean()*area),'remaining_projected_area_with_5mm_clearance_mm2':float((clear>=5).mean()*area),'near_5mm_hit_bbox_mm':[np.min([h['point_mm']for h in near],axis=0).tolist(),np.max([h['point_mm']for h in near],axis=0).tolist()]if near else None,'near_hit_samples':near})
out={'status':'ACTUAL_RESTORED_COVER_EXTERNAL_THERMAL_CLEARANCE_SCREEN','path':str(p.relative_to(R)),'sha256':sha(p),'method':'Each actual nominal rectangle split40x12 equal area cells; axis+Y first physical-cover hit from original curved outer surface. Includes integral thickened bow/tail, excludes other assembly parts.','vents':rows,'limits':['Projected sample area is a geometric screen, not effective fluid area or natural-convection/temperature evidence.','Final full-print-part assembly can add obstructions and must be independently reviewed.']};(E/'thermal-exit-restored-cover-screen.json').write_text(json.dumps(out,indent=2));print(json.dumps([{k:v for k,v in r.items()if k!='near_hit_samples'}for r in rows if r['near_5mm_blocked_projected_area_mm2']>0],indent=2))
