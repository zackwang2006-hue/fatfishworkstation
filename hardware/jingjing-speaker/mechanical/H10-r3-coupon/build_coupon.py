"""C21: exact R3 right-post/root extraction plus a declared nonrepresentative clamp flange."""
from pathlib import Path
import json,hashlib
import numpy as np
import cadquery as cq
import trimesh
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
for sub in ['output','construction','evidence']:(ROOT/sub).mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
def box(lo,hi):return cq.Workplane('XY').box(*(np.array(hi)-lo)).translate(tuple((np.array(hi)+lo)/2)).val()
def cyl(x,y,z0,z1,r):return cq.Workplane('XY').center(x,y).circle(r).extrude(z1-z0).translate((0,0,z0)).val()
def met(s):
 b=s.BoundingBox();return {'volume_mm3':s.Volume(),'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'valid':s.isValid(),'solids':len(s.Solids())}
src=PROJ/'mechanical/H9-hidden-reinforcement/output/H9_E01_slot_terminal_relief_R3_candidate.step'
assert sha(src)=='e0e06a556dc80885f460701b3a52a2b44db2ea2ad5927231b148fbc6192bf842'
source=cq.importers.importStep(str(src)).val()
roi_lo=[3.5,-11,152];roi_hi=[12.5,7,166];roi=box(roi_lo,roi_hi)
exact=source.intersect(roi);assert exact.isValid() and len(exact.Solids())==1
T=np.eye(4);T[:3,3]=[-8,6,-148]
representative=exact.translate(tuple(T[:3,3]))
flange=box([-11,-11,0],[11,19,4])
for x in [-8,8]:flange=flange.cut(cyl(x,16,-.1,4.1,2.25))
coupon=representative.fuse(flange).clean()
assert coupon.isValid() and len(coupon.Solids())==1
# All fixture material is outside the exact representative ROI (except a contact plane).
localroi=roi.translate(tuple(T[:3,3]));added_inside=coupon.cut(representative).intersect(localroi).Volume()
lost=representative.cut(coupon).Volume();assert added_inside<1e-8 and lost<1e-8
out=ROOT/'output/C21_R3_AF4p2_post_and_root.step';assert not out.exists()
cq.exporters.export(coupon,str(out));cq.exporters.export(coupon,str(out.with_suffix('.stl')),tolerance=.01,angularTolerance=.08)
cq.exporters.export(representative,str(ROOT/'construction/C21_exact_source_region.step'))
cq.exporters.export(flange,str(ROOT/'construction/C21_nonrepresentative_clamp_flange.step'))
back=cq.importers.importStep(str(out)).val();m=trimesh.load_mesh(out.with_suffix('.stl'),process=True)
assert back.isValid() and len(back.Solids())==1 and m.is_volume and len(trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces))))==1
nutp=PROJ/'mechanical/H6-body/internals/H5_16_torso_M2nut_8.step'
nut=cq.importers.importStep(str(nutp)).val().translate(tuple(T[:3,3]));assert coupon.intersect(nut).Volume()<1e-7
report={'status':'C21_TRUE_GEOMETRY_COUPON_NOT_FULL_CARRIER_LOAD_VALIDATION','source_path_base':'project-relative','source':rec(src),'id':'C21','files':[rec(out),rec(out.with_suffix('.stl'))],'world_to_coupon_matrix':T.tolist(),'source_representative_ROI_world_mm':[roi_lo,roi_hi],'source_representative_volume_mm3':exact.Volume(),'nonrepresentative_region':'Clamp flange Z0..4 in coupon coordinates. Representative source starts at Z4. This changes the global restraint; it does not reproduce cup/rails/whole-carrier flexure.','source_added_inside_representative_mm3':added_inside,'source_removed_inside_representative_mm3':lost,'candidate':met(back),'STL_single_closed_body':True,'features':[
 {'id':'C21-F01','type':'actual_R3_side_entry_hex_nut_pocket','centre_mm':[0,0,15],'axis':[0,0,1],'AF_mm':4.2,'Z_range_mm':[14,16],'entry_axis':[0,1,0],'mouth_Y_mm':1.25,'nominal_end_side_web_mm':.8191742076555051},
 {'id':'C21-F02','type':'actual_R3_bore','centre_mm':[0,0,16],'axis':[0,0,1],'diameter_mm':2.4,'Z_range_mm':[13.8,18]},
 {'id':'C21-F03','type':'actual_R3_bearing_roof','Z_range_mm':[16,18],'top_datum_Z_mm':18,'post_diameter_mm':7},
 {'id':'C21-F04','type':'exact_source_lower_root','source_Z_range_mm':[152,160],'coupon_Z_range_mm':[4,12],'warning':'Contains actual curved transverse support and open horizontal interface; not a generic solid cylinder.'},
 {'id':'C21-J01','type':'nonrepresentative_fixture_holes','centres_mm':[[-8,16],[8,16]],'diameter_mm':4.5,'axis':[0,0,1],'Z_range_mm':[0,4],'not_an_M4_fit_calibration':True}
 ],'actual_nut':{'source':rec(nutp),'assembled_intersection_mm3':coupon.intersect(nut).Volume(),'coupon_Z_range_mm':[14.2,15.8]},'test_boundary':{'datum_A':'Clamp flange underside Z0 rests on a rigid flat support across its whole footprint.','fixture_fastening':'Two bench fasteners through C21-J01, with rigid washers. Fixture preload is a separately recorded variable, not a qualified torque.','metal_test_spacer':{'nominal_OD_mm':6,'nominal_ID_mm':2.4,'thickness_mm':2,'placement_Z_mm':[18,20],'source':'Test fixture allocation, not selected procurement SKU or the real torso tab.'},'test_screw':'Real M2x6 source assembly geometry; screw head bears at coupon Z20. Use actual measured screw/nut and record them.','scope':'Metal spacer isolates post roof/nut behavior. It does not test the actual resin torso tab or full character load path.','creep_load':'Select and record axial load/torque/time from the actual material test plan; no safe load, torque or duration is prefilled.','reaction_path':'Screw/spacer -> original post roof and nut capture -> exact cropped root -> nonrepresentative flange -> rigid fixture.'},'limits':['Exact CAD interface does not prove SLA accuracy or repeatable fit.','No face, shell, tail, or current engineering assembly is modified by producing this coupon.','Do not confuse legacy C05 AF4.3 with C21 exact AF4.2.']}
(ROOT/'coupon-manifest.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
template={'id':'C21','source_coupon_SHA256':sha(out),'records':[], 'blank_record':{'sample_id':None,'material_SKU_batch':None,'machine_layer_orientation':None,'support_map_ref':None,'wash_dry_cure_log':None,'measurement_temperature_C':None,'hours_after_cure':None,'paint_state':'UNPAINTED','nut_actual_AF_mm':None,'nut_actual_thickness_mm':None,'screw_actual_length_mm':None,'pocket_AF_mm':None,'pocket_depth_mm':None,'bore_diameter_mm':None,'roof_thickness_mm':None,'end_web_left_mm':None,'end_web_right_mm':None,'top_plane_flatness_mm':None,'insertion_force_N':None,'fixture_preload_record':None,'spacer_actual_thickness_mm':None,'applied_screw_torque_Nm':None,'axial_load_N':None,'hold_duration_h':None,'roof_displacement_initial_mm':None,'roof_displacement_final_mm':None,'residual_displacement_after_unload_mm':None,'visible_crack_whitening':None,'nut_rotation_deg':None,'unload_removal_force_N':None,'failure_photo_refs':[],'acceptance_limit_source':None,'result':'NOT_MEASURED'}}
(ROOT/'C21-measurements-empty.json').write_text(json.dumps(template,indent=2),encoding='utf-8')
print(json.dumps({'files':report['files'],'source_volume':exact.Volume(),'coupon_volume':back.Volume(),'true_source_preserved':added_inside<1e-8 and lost<1e-8},indent=2))
