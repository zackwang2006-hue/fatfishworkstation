"""True P04 thermal-channel crop; faceted BREP explicitly retains mesh-origin precision."""
from pathlib import Path
import json,hashlib,time
import numpy as np
import trimesh,manifold3d as mf
import cadquery as cq
from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
for sub in ['output','construction','evidence']:(ROOT/sub).mkdir(exist_ok=True,parents=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
def solid(m):
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError;return q
def tm(q):
 d=q.to_mesh64();return trimesh.Trimesh(d.vert_properties[:,:3],d.tri_verts,process=False)
def write(q,p):
 p.write_text(trimesh.exchange.stl.export_stl_ascii(tm(q)),encoding='ascii');m=trimesh.load_mesh(p,process=True)
 return m
src=PROJ/'mechanical/H6T-tail/output/H6T_P04_tail_enlarged_R4.stl'
assert sha(src)=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7'
m=trimesh.load_mesh(src,process=True);q=solid(m)
lo=np.array([3.5,8,149.5]);hi=np.array([10.5,26,157]);roi=mf.Manifold.cube(hi-lo).translate(lo)
region=q^roi;shift=np.array([-3.5,-8,-148]);r=region.translate(shift)
fixture=mf.Manifold.cube([8,18,3]).translate([-8,0,0])
fixture-=mf.Manifold.cylinder(3.2,1.5,1.5,64).translate([-4,12,-.1])
for x in [-6,-3]:
 for y in [3,6]:fixture-=mf.Manifold.cylinder(.9,.6,.6,48).translate([x,y,2.2])
coupon=r+fixture
assert coupon.status()==mf.Error.NoError and len(coupon.decompose())==1
loss=float((r-coupon).volume());add=float(((coupon-r)^roi.translate(shift)).volume());assert abs(loss)<1e-8 and abs(add)<1e-8
stl=ROOT/'output/C22_formal_P04_thermal_channel.stl';step=stl.with_suffix('.step');assert not stl.exists() and not step.exists()
cm=write(coupon,stl);assert cm.is_volume and len(trimesh.graph.connected_components(cm.face_adjacency,nodes=np.arange(len(cm.faces))))==1
write(r,ROOT/'construction/C22_exact_source_region.stl');write(fixture,ROOT/'construction/C22_nonrepresentative_fixture.stl')
# Manifold mesh vertices/faces are exact construction input; no smoothing or fit.
raw=coupon.to_mesh64();np.savez_compressed(ROOT/'construction/C22_lossless_mesh64.npz',vert_properties=raw.vert_properties,tri_verts=raw.tri_verts,merge_from_vert=raw.merge_from_vert,merge_to_vert=raw.merge_to_vert)
sew=BRepBuilderAPI_Sewing(1e-7,True,True,True,False)
face_count=0
for i,tri in enumerate(cm.triangles):
 if np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))<1e-12:raise RuntimeError('Degenerate source triangle; do not silently remove')
 wire=cq.Wire.makePolygon([cq.Vector(*p) for p in [*tri,tri[0]]]);face=cq.Face.makeFromWires(wire);sew.Add(face.wrapped);face_count+=1
sew.Perform();sewn=cq.Shape.cast(sew.SewedShape());shells=sewn.Shells();assert len(shells)==1
brep=cq.Solid.makeSolid(shells[0]);assert brep.isValid() and len(brep.Solids())==1
cq.exporters.export(brep,str(step));back=cq.importers.importStep(str(step)).val();assert back.isValid() and len(back.Solids())==1
b=back.BoundingBox();bounds=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]]
assert abs(back.Volume()-cm.volume)<1e-5 and np.max(np.abs(np.asarray(bounds)-cm.bounds))<2e-6
T=np.eye(4);T[:3,3]=shift
airchecks=[]
for idx in [12,15]:
 ap=PROJ/f'mechanical/H6-body/skin/construction/thermal-side-channel-review/vent{idx}_continuous_0p5mm_air_tube.stl'
 aq=solid(trimesh.load_mesh(ap,process=True)).translate(shift);iv=float((coupon^aq).volume());assert iv<1e-8
 airchecks.append({'vent_index':idx,'source':rec(ap),'tube_diameter_mm':.5,'intersection_mm3':iv})
point=np.array([7.8157868944172515,15.345382358231952,155.25]);local=point+shift
hit=cm.ray.intersects_location([local+[0,0,.0005]],[[0,0,1]],multiple_hits=True)[0];zexit=min(x[2] for x in hit if x[2]>local[2]+1e-4)
chord=float(zexit-local[2]);assert abs(chord-.008574449759038316)<1e-6
report={'status':'C22_GEOMETRY_COUPON_NOT_PRINT_OR_THERMAL_RELEASE','source_path_base':'project-relative','source':rec(src),'id':'C22','files':[rec(stl),rec(step)],'world_to_coupon_matrix':T.tolist(),'source_ROI_world_mm':[lo.tolist(),hi.tolist()],'representative_ROI_coupon_mm':[(lo+shift).tolist(),(hi+shift).tolist()],'source_region_volume_mm3':float(region.volume()),'representative_material_removed_mm3':loss,'representative_material_added_mm3':add,'coupon_volume_mm3':float(cm.volume),'coupon_bounds_mm':cm.bounds.tolist(),'STL_single_closed_body':True,'STL_faces':len(cm.faces),'STEP_readback':{'valid':True,'solids':1,'faces':len(back.Faces()),'volume_mm3':back.Volume(),'bounds_mm':bounds,'volume_difference_to_STL_mm3':back.Volume()-cm.volume},'model_precision':{'representation':'Piecewise-planar BREP sewn from actual source-derived STL triangles. Not recovered analytic/NURBS surfaces.','source_tessellation_accuracy_mm':None,'source_tessellation_accuracy_status':'Unknown; cannot infer physical accuracy from tight sewing tolerance.','sewing_tolerance_mm':1e-7,'generated_triangle_faces':face_count,'remeshing_smoothing_or_surface_fit_applied':False},'nonrepresentative_fixture':{'coupon_bounds_mm':[[-8,0,0],[0,18,3]],'grip_hole':{'center_XY_mm':[-4,12],'diameter_mm':3,'axis':[0,0,1]},'ID_marks':'2x2 blind dots Ø1.2/depth0.8 atX−6/−3,Y3/6; mark meansC22.','restraint_limit':'Hold only fixture. It changes global part restraint and heat transfer; do not extrapolate to full cover thermal or structural ratings.'},'crop_boundary_warning':'Planar caps on ROI cuts are newly exposed cut faces, not original external P04 surfaces. Material inside ROI equals formal P04; whole-part thermal surroundings are not reproduced.','features':[{'id':'C22-V12','type':'upper_vent','world_center_XZ_mm':[7,151.8],'nominal_opening_width_height_mm':[5,1.5]},{'id':'C22-V15','type':'upper_vent','world_center_XZ_mm':[7,154.5],'nominal_opening_width_height_mm':[5,1.5]},{'id':'C22-E01','type':'retained_formal_thin_terminal','world_point_mm':point.tolist(),'coupon_point_mm':local.tolist(),'probe_direction':[0,0,1],'source_and_coupon_directional_chord_mm':chord,'warning':'Directional chord, not global minimum wall or accepted SLA limit.'}], 'continuous_air_routes':airchecks,'formal_source_modified':False,'H10_trim_candidate_used':False,'limits':['Actual slicing/material/support-removal not done.','Original thin tip intentionally retained for empirical process testing.','No sealed speaker cup occurs in this ROI; never use this coupon as permission to drill the real sound chamber.']}
(ROOT/'coupon-manifest.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'files':report['files'],'source_region_volume_mm3':region.volume(),'STEP_faces':len(back.Faces()),'retained_critical_chord_mm':chord,'closed':True},indent=2))
