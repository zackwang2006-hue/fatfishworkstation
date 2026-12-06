"""Freeze current artifacts only after successful saved-file readback. No geometry edits."""
from pathlib import Path
import csv,json,hashlib,shutil,datetime
R=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
idx=json.loads((R/'current-print-parts.json').read_text())
rb=json.loads((R/'evidence/final-H6-readback.json').read_text())
assert rb['status'].startswith('PASS_') and rb['index_sha256']==sha(R/'current-print-parts.json')
assert len(idx['print_parts'])==13 and len(idx['magnet_hardware'])==4
for p in idx['print_parts']+idx['magnet_hardware']:assert sha(R/p['path'])==p['sha256']
for binding in idx['engineering_bindings']:assert sha(R.parent/binding['path'])==binding['sha256']
feature=json.loads((R/'evidence/actual-print-feature-screen.json').read_text())
assert feature['source_index_sha256']==sha(R/'current-print-parts.json')
csvpath=R/'physical-print-parts.csv'
with csvpath.open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['ID','logical_id','STL_path','SHA256','volume_mm3','COM_X_mm','COM_Y_mm','COM_Z_mm','density_candidate_g_cm3','estimated_mass_g','process','qualification'])
 for p in idx['print_parts']:w.writerow([p['id'],p['logical_id'],p['path'],p['sha256'],p['volume_mm3'],*p['center_mass_mm'],p['density_candidate_g_cm3'],p['mass_estimate_g'],'Tough SLA resin; paint/decal after curing','Prototype only; thin details/support/cure/fit and strength unqualified'])
files=['README.md','TOOLING.md','current-print-parts.json','physical-print-parts.csv','output/Jingjing_H6_print_parts_review_candidate.blend','output/Jingjing_H6_print_parts_review_candidate.glb','output/H6_original_visible_face_paint.png','output/H6_original_face_paint_opaque.png','evidence/final-H6-readback.json','evidence/final-scene-build.json','evidence/source-component-coverage.json','evidence/actual-print-feature-screen.json','evidence/opaque-face-paint-equivalence.json','evidence/exploded-parts-labels.json','evidence/cover-actual-fastener-clearance.json','evidence/shoulder-fragment-arm-transfer.json','build_final_print_scene.py','readback_final_scene.py','freeze_print_index.py','screen_print_features.py','annotate_final_views.py','make_face_paint_opaque.py','finalize_delivery.py','geometry_core.py']
files += ['evidence/final-H6-engineering-readback.json','evidence/scene-baseline-binding.json','evidence/face-texture-glb-interop.json','check_face_glb_interop.py','evidence/cover-airway-restoration.json','evidence/thermal-exit-restored-cover-screen.json','restore_cover_airways.py','screen_cover_air_openings.py','measure_thermal_exit_clearance.py']
files += ['evidence/scene-export-object-selection.json']
files += ['evidence/thermal-side-channel-independent-review.json','review_thermal_side_channel.py']
files += ['evidence/lower-rear-panel-transfer-progress.json','evidence/lower-panel-cover-union.json','evidence/lower-service-pair-author-review.json','evidence/lower-panel-preservation-review.json','transfer_lower_rear_skirt_panel.py','connect_lower_rear_panel.py','finalize_lower_service_pair.py','check_lower_panel_preservation.py']
files += ['evidence/fixed-skirt-cover-exit-clearance.json','clear_cover_exit_from_fixed_skirt.py','publish_skirt_cover_clearance.py','evidence/physical-cover-paint-policy.json','evidence/head-service-surface-preview-binding.json','review_head_service_surface.py','review_corrected_cover_paint.py']
files += ['evidence/final-H6-GLB-part-topology.json','evidence/final-feature-screen.log']
files += ['render_final_exploded_layout.py','evidence/exploded-layout-source-binding.json']
files += ['evidence/packed-texture-lazy-load-review.json']
files += [p['path']for p in idx['print_parts']+idx['magnet_hardware']]
files += ['preview/'+n+'.png'for n in ['H6_hero','H6_front','H6_rear','H6_side','H6_internal','H6_exploded']]
rows=[]
for rel in sorted(set(files)):
 p=R/rel;assert p.is_file(),rel;assert p.resolve().is_relative_to(R.resolve()) and '..'not in Path(rel).parts
 rows.append({'path':rel.replace('\\','/'),'bytes':p.stat().st_size,'sha256':sha(p)})
assert sum(x['path'].endswith('.blend')for x in rows)==1 and sum(x['path'].endswith('.glb')for x in rows)==1
total_volume=sum(p['volume_mm3']for p in idx['print_parts'])
manifest={'schema':'jingjing-skin-delivery-v1','revision':'H6-physical-print-parts-review-candidate','status':'GEOMETRY_AND_SAVED_FILE_CANDIDATE_NOT_MANUFACTURING_RELEASE','generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'current_files':rows,'physical_print_parts':idx['print_parts'],'purchased_magnet_hardware':idx['magnet_hardware'],'engineering_bindings':idx['engineering_bindings'],'source_coverage':{'path':idx['source_coverage_path'],'sha256':idx['source_coverage_sha256'],'source_mesh_count':67,'source_component_count':393,'open_art_mass_retired':True},'mass_estimate':{'print_volume_mm3':total_volume,'candidate_density_g_cm3':1.15,'print_mass_g':total_volume*.00115,'density_range_g_cm3':[1.05,1.25],'print_mass_range_g':[total_volume*.00105,total_volume*.00125],'excludes':'Engineering metals, base, ballast, rubber, PCB/component envelope allocations, magnets, paint, glue and tolerances; combine only through the root independent mass model.'},'source_reference':{'path':'../../H5-body/skin/output/Jingjing_H5_closed_body_review_candidate.blend','role':'Required reproduction input; packaged separately by the root packager at its original relative path; not an H6 current model.'},'images':'Six real Blender renders of the indexed physical solids plus painted texture; no artistic skin overlays. Internal view hides selected outer parts for inspection; exploded view is a labeled part diagram, not an automatically verified assembly animation.','limits':['Thirteen individually closed solids do not establish manufacturing qualification.','Thin hair/lace extremities remain subject to the recorded ray screen and printer/resin first-article trials; no global certified minimum thickness is asserted.','Magnet retention, adhesive durability, screw torque, support removal, shrinkage, thermal and acoustic performance require physical validation.','Original source UV/art arrays are retained unchanged only in a disabled reference collection. Physical parts include recorded hidden fit cuts, seams, small edge finishing and finite connections.','Use the root independent assembly/service/stability review with these exact hashes; do not inherit old candidate passes.'],'history_policy':'Earlier candidates, failed cuts and intermediate large models remain in the workspace. Only current_files are this delivery; construction artifacts are not print parts.'}
out=R/'delivery-manifest.json'
if out.exists():
 hist=R/'construction/delivery-manifest-history';hist.mkdir(parents=True,exist_ok=True);shutil.copy2(out,hist/(sha(out)+'.json'))
out.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'manifest':str(out),'sha256':sha(out),'current_files':len(rows),'print_parts':13,'magnet_hardware':4,'volume_mm3':total_volume},ensure_ascii=False))
