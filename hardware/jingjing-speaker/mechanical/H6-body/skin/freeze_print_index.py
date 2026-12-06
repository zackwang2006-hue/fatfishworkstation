from geometry_core import *
import shutil
B=R.parent
sources=[
 ('skirt',O/'H6_skirt_cover_exit_service_main.stl','H6_skirt_final'),
 ('torso_front',B/'joints/output/H6_front_dressed_service_final.stl','H6_torso_front_final'),
 ('torso_rear',B/'joints/output/H6_rear_torso_shoulder_service.stl','H6_torso_rear_final'),
 ('rear_cover',O/'H6_curved_cover_lower_panel_service.stl','H6_rear_cover_final'),
 ('bezel',H/'output/H5_removable_curved_bezel.stl','H6_removable_bezel_final'),
 ('left_arm',O/'H6_Left_arm_with_shoulder_fragment.stl','H6_left_arm_final'),
 ('right_arm',O/'H6_Right_arm_with_shoulder_fragment.stl','H6_right_arm_final'),
 ('left_leg_shoe',O/'H6_Left_leg_shoe_print_candidate.stl','H6_left_leg_shoe_final'),
 ('right_leg_shoe',O/'H6_Right_leg_shoe_print_candidate.stl','H6_right_leg_shoe_final'),
 ('head_core',B/'head-service/revision2/H6_head_core_hidden_service.stl','H6_head_core_final'),
 ('front_bang_leftlock',B/'head-service/revision2/H6_front_bang_hidden_service.stl','H6_front_bang_leftlock_final'),
 ('right_frontlock',B/'head-service/revision2/H6_right_frontlock_hidden_service.stl','H6_right_frontlock_final'),
 ('rear_hair',B/'head-service/revision2/H6_rear_hair_hidden_service_complete.stl','H6_rear_hair_final')]
coverage=json.loads((E/'source-component-coverage.json').read_text())
parts=[]
for i,(logical,source,name)in enumerate(sources,1):
 assert source.exists(),source;p=O/(name+'.stl');shutil.copy2(source,p);m=trimesh.load_mesh(p);assert m.is_volume,(logical,'not a valid closed STL');groups=trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy');assert len(groups)==1,(logical,len(groups))
 parts.append({'id':f'P{i:02d}','logical_id':logical,'name':name,'path':str(p.relative_to(R)).replace('\\','/'),'sha256':sha(p),'source_path':str(source),'source_sha256':sha(source),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'watertight':bool(m.is_watertight),'connected_components':1,'material_process_candidate':'Tough SLA resin; single-color print plus author-licensed surface paint/decal. Resin SKU/cure/support removal qualification pending.','density_candidate_g_cm3':1.15,'density_uncertainty_range_g_cm3':[1.05,1.25],'mass_estimate_g':float(m.volume)*.00115,'source_art_mass_replaces':'Covered Body/Head/Hair/Skirt/ribbon source regions are retired, never added to this solid mass.','print_orientation_candidate':'Tilt25-35deg with hidden internal/back supports; facial surface kept free of support tips.'if logical in['head_core','front_bang_leftlock','right_frontlock','rear_hair']else'Orient along primary service/opening axis with supported hidden interior; final slicer/coupon still required.'})
for row in parts:
 row['retired_source_component_keys']=[{'source_key':c['source_key'],'component_index':c['component_index'],'component_geometry_sha256':c['component_geometry_sha256']}for c in coverage['rows']if row['logical_id']in c['logical_destinations']]
 row['coverage_note']='Shared source components may span several physical parts; their art mass is zero and actual material mass is counted from each unique closed solid only.'
magrows=json.loads((E/'head-modules-with-magnets.json').read_text())['hardware_magnets']
for row in magrows:
 row['sku']='S-03-01-N'if'rightlock'not in row['name']else'S-02-01-N';row['datasheet']='https://www.supermagnete.de/data_sheet_'+row['sku']+'.pdf';row['sha256']=sha(R/row['path'])
reports=[['internals-report.json','internals'],['harness-report.json','harness'],['support/cad-report.json','support/output'],['neck-hardware-report.json','neck-hardware'],['arm-hardware-report.json','arm-hardware'],['hair-hardware-report.json','hair-hardware'],['torso-hardware-report.json','torso-hardware'],['cover-hardware-report.json','cover-hardware']]
for rep,folder in reports:assert(B/rep).exists(),rep
out={'status':'UNIQUE_PHYSICAL_PRINT_PARTS_REVIEW_INDEX_NOT_MANUFACTURING_RELEASE','print_parts':parts,'magnet_hardware':magrows,'engineering_reports':reports,'engineering_bindings':[{'path':rep,'sha256':sha(B/rep)}for rep,_ in reports],'source_coverage_path':'evidence/source-component-coverage.json','source_coverage_sha256':sha(E/'source-component-coverage.json'),'assembly_order':['Paint and cure all separate parts; install captured nuts/magnets with checked polarity.','Fit paired legs to carrier keys with0.2mm end gap; match actual adhesive fit test.','Attach arm root keys and M2 screws while torso rear is accessible.','Attach face/neck core on twin locating pins, lock with front-access neck M2.','Fit independent rear hair on two keys and its rear M2; front modules fit last by locating pins/magnets.','For electronic service: remove two front hair modules, unlock/withdraw rear hair, unlock/remove head core if needed, remove curve cover and bezel before internal carrier/PCB service. Upper waist bow belongs to rear torso; lower tails/whale belong to cover.'],'limits':['Thread torque, adhesive/magnet retention, thin-tip handling, supports/cure/shrinkage and first print require actual qualification.','A single closed connected STL is a geometric check, not a guarantee of printability or acoustic/thermal performance.','Original source artwork is retained only as disabled reference; rendered solids and exported GLB use this unique index.']};(R/'current-print-parts.json').write_text(json.dumps(out,indent=2));print('PRINT_INDEX_READY',len(parts),sum(x['volume_mm3']for x in parts),flush=True)
