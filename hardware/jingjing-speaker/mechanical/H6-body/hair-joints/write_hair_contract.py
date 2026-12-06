"""Freeze a traceable rear-hair interface; do not rebuild or mutate geometry."""
from pathlib import Path
import json, hashlib, math

R = Path(__file__).resolve().parent
B = R.parent
H = R.parents[2]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def ref(p):
    return {"path": p.relative_to(H).as_posix(), "sha256": sha(p)}

roundtrip = json.loads((R / 'evidence/final-STL-roundtrip.json').read_text())
screen = json.loads((R / 'evidence/final-assembly-screen.json').read_text())
trial4 = json.loads((R / 'trial-04/report.json').read_text())
containment = json.loads((R / 'trial-04/receiver-dense-containment.json').read_text())
assert not screen['static_hits_over0p001']
assert all(not p['hits_over0p001'] for p in screen['paths'])
for p in roundtrip['parts']:
    assert sha(H / p['path']) == p['sha256'] and p['closed'] and p['components'] == 1

density = 1.15  # Explicit provisional resin mass model, not a purchased resin certificate.
mass = []
for p in roundtrip['parts']:
    m = p['volume_mm3'] * density / 1000
    mass.append({'name': p['name'], 'volume_mm3': p['volume_mm3'], 'density_assumed_g_cm3': density,
                 'mass_assumed_g': m, 'com_world_mm': p['com_mm']})
rear = mass[1]
weight = rear['mass_assumed_g'] / 1000 * 9.80665

contract = {
    'revision': 'H6-rear-hair-keyed-M2-01',
    'status': 'GEOMETRY_FROZEN_NOMINAL_ASSEMBLY_CANDIDATE_NOT_PHYSICAL_QUALIFICATION',
    'coordinate_system': 'World mm: X right, Y rear, Z up. Organic source coordinates retained.',
    'unique_print_parts': [dict((k, p[k]) for k in ['name', 'path', 'sha256', 'volume_mm3', 'com_mm', 'bounds_mm', 'closed', 'components']) for p in roundtrip['parts']],
    'source_chain': trial4['sources'],
    'hardware_report': ref(B / 'hair-hardware-report.json'),
    'locating_interface': {
        'axis': [0, 1, 0], 'centres_XZ_mm': [[-9, 252], [9, 252]],
        'integral_core_pins_diameter_mm': 3.0, 'pin_Y_mm': [31.3, 34.3],
        'bearing_face_Y_mm': 31.5, 'engagement_from_bearing_mm': 2.8,
        'rear_pockets_diameter_mm': 3.3, 'pocket_Y_mm': [31.3, 34.6],
        'diametral_clearance_mm': 0.3, 'pocket_blind_wall_nominal_mm': 1.1,
        'core_spreader_bbox_mm': [[-13.3, 24, 248], [13.3, 31.5, 256]],
        'core_spreader_actual_source_overlap_mm3': trial4['core_block_anchor_intersection_mm3'],
        'receiver_source_hair_actual_overlap_mm3': trial4['receiver_source_hair_intersection_mm3'],
        'receiver_method': 'Continuous triangulated backface from actual first +Y hair-material intervals; 65 x 25 grid, up to .35 mm or .45 local thickness embed, rear capped Y35.7. Interior bridge is allowed to cross the original cavity.',
        'receiver_backface_dense_sample_count': containment['samples'],
        'receiver_backface_sample_failure_count': len(containment['failed_outside_first_shell_interval']),
        'minimum_sampled_backface_burial_mm': containment['minimum_backface_burial_mm'],
        'bonding_note': 'Monolithic printed union with real overlap, no adhesive-only load path. Small attachment section and resin print orientation require physical strength evaluation; overlap volume is not an allowable-load rating.'
    },
    'fastener_interface': {
        'screw': 'M2 x 10 socket head candidate, OD3.8 x 2 head, AF1.5 socket; nominal nonhelical geometry',
        'axis_XZ_mm': [0, 252], 'shaft_Y_mm': [25.7, 35.7], 'head_Y_mm': [35.7, 37.7],
        'clearance_shaft_diameter_mm': 2.2, 'rear_counterbore_tool_diameter_mm': 4.3,
        'rear_counterbore_Y_mm': [35.7, 80],
        'nut': 'M2 AF4 x 1.6 candidate', 'nut_Y_mm': [27.6, 29.2],
        'nut_pocket_AF_mm': 4.3, 'nut_pocket_Y_mm': [27.3, 29.2],
        'nut_side_slot_bbox_mm': [[-20, 27.3, 249.85], [0, 29.2, 254.15]],
        'nut_load_direction': '+X into the core from the left, before rear hair assembly',
        'nominal_head_annular_bearing_area_mm2': math.pi * (1.9**2 - 1.1**2),
        'bearing_area_status': 'Analytic nominal annulus; actual mesh contact independently reviewed separately.',
        'appearance': 'Authorized visible functional diameter4.3 rear access hole with recessed black screw; no invented decorative cap.',
        'torque': None, 'torque_status': 'Not specified until actual resin/cure, washer decision and purchased screw/nut trial.'
    },
    'assembly_sequence': [
        'Load M2 nut through the core left-side slot before rear-hair installation; verify antirotation and rear bearing.',
        'Fit core to the torso using the separate neck-lock procedure; both front cosmetic modules remain removed for rear-hair installation.',
        'Bring rear hair from +Y toward -Y onto the two locating pins and seat bearing face Y31.5.',
        'Insert M2x10 from the rear Ø4.3 access opening; tighten with AF1.5 tool only after actual resin torque is qualified.',
        'Attach the two magnetic front cosmetic modules last.'
    ],
    'service_sequence': [
        'Remove both front cosmetic modules and their bonded magnets; retain core-side magnets.',
        'Reach rear M2x10 through Ø4.3 opening with the allocated straight AF1.5 tool; remove screw rearward.',
        'Withdraw rear hair along +Y without rotation, using checked travel0..45mm.',
        'Only then follow independently checked neck-lock/head-core and body service steps; this local report does not assert every whole-product removal sequence.'
    ],
    'verification': {
        'STL_roundtrip': ref(R / 'evidence/final-STL-roundtrip.json'),
        'sampled_assembly': ref(R / 'evidence/final-assembly-screen.json'),
        'receiver_sample': ref(R / 'trial-04/receiver-dense-containment.json'),
        'continuous_local_clearance_operations': ref(R / 'trial-05/report.json'),
        'four_new_parts_against_obstacle_set_count': screen['object_count'],
        'static_intersection_threshold_mm3': 0.001,
        'static_hits_above_threshold': [], 'paths': screen['paths'],
        'not_a_full_81x81_global_static_audit': True,
        'scope': 'Hair/core/new hardware against bound head/body/arm/skirt/upper engineering objects. Sampled motion plus continuous local sweep cuts; final art-integrated torso and whole-assembly order require independent current-source audit.'
    },
    'mass_model': {
        'not_measured': True, 'parts': mass, 'rear_weight_N': weight,
        'gravity_bending_about_joint_X_Nmm': weight * abs(rear['com_world_mm'][1] - 31.5),
        'note': 'Self-weight only, provisional uniform1.15g/cm3 resin. Does not establish handling pull load, pin root strength, creep, impact resistance or whole-product tip stability.'
    },
    'preserved_failures': [
        'Trial01 translated thin-shell union produced disconnected/nonclosed outputs; rejected.',
        'Trial02/03 dense receiver tests found first-material-interval overrun; replaced by trial04 Y35.7 cap.',
        'Trial03 motion with front cosmetics installed collided: therefore removing both front pieces is mandatory.',
        'Original nominal .5mm path missed small core/left-arm contacts; trial05 continuous local sweep plus .1mm clearance removes9.984047mm3 hidden material.',
        'Trial05 raw STL carried16 zero-area/zero-volume residual facets; archived explicitly, only already-watertight main component exported as unique printable rear.'
    ],
    'pending': [
        'Independent current-source full-body/static/service rebind and true backview appearance approval.',
        'Printer/resin specification, shrinkage and clearance coupon, build orientation/support removal and post-cure.',
        'Actual nut/screw dimensions, socket/tool handle space, torque/preload and repeated assembly wear.',
        'Receiver attachment and integral pin root strength, creep/impact/pull validation; no arbitrary force rating.',
        'Final aggregate mass and whole-product stability with all unique printed parts and hardware.'
    ]
}
p = H / 'requirements/h6-rear-hair-mount-interface.json'
p.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
text = f'''# H6 rear-hair mount — frozen geometry, nominal assembly candidate

Two integral Ø3.0 mm core pins enter Ø3.3 mm pockets in the rear-hair receiver. A recessed M2x10 rear screw and an AF4 captive-side-loaded nut clamp the bearing face. The rear functional Ø4.3 mm access hole is intentionally visible; its screw is shown black. No adhesive-only or magnetic rear-hair load path is assumed.

The unique outputs are `output/H6_face_core_with_rear_hair_lock.stl` and `output/H6_rear_hair_keyed_M2.stl`. Both were reloaded from the real STL and are one closed volume. The core includes neck negative v3 `9178c644…b651`. Separate `hair-hardware-report.json` and STEP/STL files carry the two metal parts; the organic bodies must not be double-counted in engineering STEP mass.

The receiver is generated from real inner-hair ray intervals. It overlaps the source hair by 7.660528 mm³ and the core spreader overlaps its source by852.507781 mm³. A 6321-point dense containment check found no sampled backface beyond the first shell interval; minimum sampled burial is0.171463 mm. These are connection and sampled geometry evidence, not a resin strength proof.

Four new parts were checked against an81-object upper assembly set. No static intersection exceeded0.001 mm³. Rear withdrawal was sampled at115 positions to+Y45 mm, with maximum residual intersection0.000404189 mm³. Screw withdrawal, nominal straight AF1.5 access, and nut side load had no excess over the same threshold. This is neither exact zero at every continuous pose nor a full81×81 assembly audit. Construction failure evidence remains intact, including earlier front-module interference and zero-area STL residual facets.

## Required order

Load the nut before rear-hair assembly. Leave both magnetic front cosmetics off, fit rear hair from+Y onto the pins, install the rear M2 screw, then attach the front cosmetics. For maintenance remove **both** front cosmetics first, remove the M2 screw through the rear access hole, and withdraw rear hair along+Y without rotation. Whole neck/core removal follows its separate service procedure.

## Manufacturing and strength boundaries

Core/rear volume is29.790292/26.945496 cm³; at the explicit provisional1.15 g/cm³ resin assumption their masses are{mass[0]['mass_assumed_g']:.3f}/{mass[1]['mass_assumed_g']:.3f} g. Rear weight is{weight:.4f} N and its gravity moment about jointX is{contract['mass_model']['gravity_bending_about_joint_X_Nmm']:.4f} Nmm. Actual resin strength, pin roots, receiver attachment, screw preload/creep, handling pull and impact are untested. Print orientation, post-cure, fit coupons, supplier fastener tolerance, tool handle clearance and repeat-assembly tests remain necessary. Do not derive an allowable handling load from overlap volume or the self-weight estimate.

The machine-readable source/hash contract is `requirements/h6-rear-hair-mount-interface.json`; final skin-integrated body/service and assembly mass are independently re-bound downstream. No PCB or frozen H1E/H5 files were modified.
'''
(R / 'review.md').write_text(text, encoding='utf-8')
files = [p, R / 'review.md', R / 'evidence/final-STL-roundtrip.json', R / 'evidence/final-assembly-screen.json',
         R / 'trial-04/report.json', R / 'trial-04/receiver-dense-containment.json', R / 'trial-05/report.json',
         B / 'hair-hardware-report.json', Path(__file__)]
files += list((R / 'output').glob('*.stl')) + list((B / 'hair-hardware').glob('*'))
files += list((R / 'construction/final-tools').glob('*'))
manifest = {'status': 'FROZEN_GEOMETRY_AND_LOCAL_EVIDENCE_PENDING_INDEPENDENT_GLOBAL_REBIND',
            'files': [ref(f) for f in sorted(set(files)) if f.is_file()]}
(R / 'evidence/interface-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps({'interface': ref(p), 'manifest': ref(R / 'evidence/interface-manifest.json'),
                  'parts': [ref(H / p['path']) for p in roundtrip['parts']]}, indent=2))
