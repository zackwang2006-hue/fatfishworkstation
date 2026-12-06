"""Bind the current character and engineering parts to manufacturing categories.

This is a file-routing register, not an approved shopping list or print release.
Run after the final skin delivery has frozen. No geometry is changed.
"""
from pathlib import Path
from collections import Counter
import hashlib
import json
import datetime

R = Path(__file__).resolve().parent
S = R / 'skin'
sources = []

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    sources.append({'path':p.relative_to(R).as_posix(),'sha256':sha(p)})
    return json.loads(p.read_text(encoding='utf-8-sig'))

def file_row(p):
    if not p.is_file():
        raise FileNotFoundError(p)
    return {'path':p.relative_to(R).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}

delivery = load(S / 'delivery-manifest.json')
idx = load(S / 'current-print-parts.json')
for row in delivery['current_files']:
    assert sha(S / row['path']) == row['sha256'], row['path']
assert delivery['physical_print_parts'] == idx['print_parts']
assert len(idx['print_parts']) == 13 and len(idx['magnet_hardware']) == 4
bindings = {b['path']:b['sha256'] for b in idx['engineering_bindings']}
rows = []
excluded = []
custom_metal = {'S6_03_steel_ballast_12mm','S4_04_rear_angle','S4_05_hidden_upper_fork'}
for report, folder in idx['engineering_reports']:
    assert sha(R / report) == bindings[report], report
    data = load(R / report)
    for p in data['parts']:
        name = p['name']
        role = p.get('role', 'physical')
        if role != 'physical':
            excluded.append({'name':name,'role':role,'report':report,
                'reason':'Do not print/procure this allocation geometry or count it as an extra solid. Actual speaker, FFC, connectors and wires are still required; select them through the electrical BOM and requirements/h6-wire-mechanical-spec.json.'})
            continue
        kind = p['kind']
        if kind == 'polymer':
            route = 'engineering_polymer_print_candidate'
            note = 'Prototype polymer part; choose process/material and fit compensation after heat, strength and dimensional review. Not a validated slicing orientation.'
        elif kind == 'FR4':
            route = 'PCB_from_H1E_ECAD_and_CAM'
            note = 'Use H1E native/CAM/BOM; this STEP/STL only allocates the board outline and mounting holes. Do not print the PCB proxy.'
        elif kind == 'nylon':
            route = 'purchased_nonmetallic_fastener_candidate'
            note = 'Match actual head, drive, thread length, grade and tolerance to the declared interface. Do not substitute printed fasteners.'
        elif kind in ('rubber','silicone'):
            route = 'elastomer_seal_or_pad_candidate'
            note = 'Cut/mould/procure the defined elastomer; hardness, compression, adhesive, sealing and friction remain unqualified.'
        elif kind in ('steel','aluminium'):
            if name in custom_metal or 'spacer' in name:
                route = 'machined_or_dimension_matched_metal_candidate'
            else:
                route = 'purchased_metal_fastener_candidate'
            note = 'Metal construction, never a resin print substitute; actual grade, finish, threads, tolerance and torque still require confirmation.'
        else:
            raise ValueError(('Unclassified physical material',name,kind))
        rows.append({'name':name,'quantity':1,'material_class':kind,'route':route,
            'report':report,'stl':file_row(R / folder / (name+'.stl')),
            'step':file_row(R / folder / (name+'.step')),
            'interface_note':p.get('note',''),'qualification_note':note})
for p in idx['print_parts']:
    rows.append({'name':p['name'],'part_id':p['id'],'quantity':1,
        'material_class':'candidate_tough_resin','route':'character_print_candidate',
        'stl':file_row(S/p['path']),
        'qualification_note':'Source surface/paint and bounded functional cuts; thin extremities, supports, drainage, cure, shrinkage and strength require process validation. See skin/README.md and skin/evidence/actual-print-feature-screen.json.'})
for p in idx['magnet_hardware']:
    rows.append({'name':p['name'],'quantity':1,'material_class':'purchased_magnet',
        'route':'purchased_magnet_candidate','stl':file_row(S/p['path']),
        'qualification_note':'Geometry/nominal catalogue mass only. Do not print; actual polarity, gap, adhesive/capture and holding force remain unqualified.'})
assert len({p['name'] for p in rows}) == len(rows)
assert sum(p['route']=='engineering_polymer_print_candidate' for p in rows) == 6
assert all(sha(R/p['path'])==p['sha256'] for p in sources)
out = R / 'fabrication-part-register.json'
result = {'status':'CURRENT_FILE_ROUTING_NOT_PURCHASE_OR_PRINT_RELEASE',
    'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'sources':sources,'counts_by_route':dict(Counter(p['route'] for p in rows)),
    'unique_character_print_candidates':13,'engineering_polymer_print_candidates':6,
    'total_rigid_polymer_print_candidates':19,'parts':rows,'excluded_allocations':excluded,
    'limits':['This register describes one assembly, not stock availability or a released BOM.',
        'H1E electronic BOM/centroids and the harness specification remain separate authoritative electrical inputs.',
        'ENV/REF/CHECK/MATED/FFC envelopes and integrated microphone front cradles must not become extra prints or duplicate mass.',
        'All STL files use assembled world coordinates; current slicing orientation and support settings are not certified.',
        'Use final assembly/service/stability reports for exact inspection scope; this register does not add a pass.']}
if out.exists():
    hist = R/'history/fabrication-register'
    hist.mkdir(parents=True,exist_ok=True)
    old = hist/(sha(out)+'.json')
    if not old.exists():old.write_bytes(out.read_bytes())
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'register':str(out),'counts':result['counts_by_route'],
    'physical_rows':len(rows),'excluded':len(excluded)},ensure_ascii=False))
