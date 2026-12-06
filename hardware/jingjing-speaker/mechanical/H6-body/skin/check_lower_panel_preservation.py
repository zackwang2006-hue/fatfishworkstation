from geometry_core import *
B=R.parent;oldp=B/'joints/output/H6_curved_cover_thermal_side_relief.stl';newp=O/'H6_curved_cover_lower_panel_service.stl';old,new=[trimesh.load_mesh(p)for p in[oldp,newp]]
sets=[];counts=[]
for m in[old,new]:
 t=np.round(m.triangles[m.triangles[:,:,2].min(axis=1)>90.5],8)
 s=np.sort(np.ascontiguousarray(t).view([('x','f8'),('y','f8'),('z','f8')]).reshape(-1,3),axis=1)
 a=np.ascontiguousarray(s).view('V72').reshape(-1);sets.append(np.unique(a));counts.append(len(t))
removed=len(np.setdiff1d(sets[0],sets[1]));added=len(np.setdiff1d(sets[1],sets[0]));print('HIGH_TRIANGLES',counts,'difference',removed,added,flush=True)
def solid(m):return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
original_fragment=B/'joints/construction/skirt-stand-service/raw_component_001.stl';frag=trimesh.load_mesh(original_fragment);q=solid(frag);co=solid(new);retained=float((q^co).volume());lost=float((q-co).volume())
rec={'status':'EXPLICIT_SOURCE_TRIANGLE_AND_ORIGINAL_PANEL_ACCOUNTING','sources':[{'path':str(p),'sha256':sha(p)}for p in[oldp,newp,original_fragment]],'high_region':{'threshold_Z_mm':90.5,'canonical_triangle_rounding_mm':1e-8,'source_triangles':counts[0],'current_triangles':counts[1],'source_missing_canonical_triangles':removed,'current_added_canonical_triangles':added,'triangles_exact_within_rounding':removed==0 and added==0},'original_detached_center_panel':{'original_volume_mm3':float(frag.volume),'retained_in_current_cover_mm3':retained,'removed_for_clearance_or_seam_mm3':lost,'note':'The original center return is assigned to the moving cover; any numerical or hidden interface loss is explicitly reported, not silently called an unchanged full volume.'}}
(E/'lower-panel-preservation-review.json').write_text(json.dumps(rec,indent=2));print(json.dumps(rec,indent=2),flush=True)
rp=E/'lower-service-pair-author-review.json';rr=json.loads(rp.read_text());hist=R/'construction/lower-rear-service-panel/failed-high-region-boolean-review.json'
if 'cover_above_Z90p5_symmetric_difference_mm3'in rr:
 hist.write_text(json.dumps(rr,indent=2));rr['withdrawn_failed_measurement']={'field':'cover_above_Z90p5_symmetric_difference_mm3','value':rr.pop('cover_above_Z90p5_symmetric_difference_mm3'),'reason':'Co-planar global Boolean returned a negative signed volume; unusable as preservation evidence. Original result retained.'}
rr['high_region_preservation_evidence']='evidence/lower-panel-preservation-review.json';rp.write_text(json.dumps(rr,indent=2))
