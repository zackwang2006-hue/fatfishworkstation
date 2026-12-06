"""Verify the recorded native close/reopen against H0 design and CAD coordinates.

This is a tooling/geometry check, never an electrical release gate.
"""
from pathlib import Path
import collections
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def latest(pattern):
    paths = sorted((ROOT/'verification'/'cli').glob(pattern))
    if not paths:
        raise ValueError('Missing evidence '+pattern)
    return paths[-1]

before_path = latest('*verify-h0-corrected-query.json')
after_path = latest('*verify-native-clean-reopen.json')
before = read(before_path)['result']['value']
after_record = read(after_path)
assert after_record['returncode'] == 0 and after_record['result']['ok']
after = after_record['result']['value']
parameters_path = ROOT/'mechanical'/'parameters.json'
params = read(parameters_path)
specs = {'MainPower': ('main_pcb', ['U1','U2','U3','U4','U5']),
         'AudioFrontEnd': ('audio_pcb', ['U101','U102','MIC101','MIC102'])}
checks = []
def check(name, passed, **details):
    checks.append({'check': name, 'passed': bool(passed), **details})

def compare_objects(old, new, holes=False):
    # LCEDA serializes mil values to four decimals and may reorder arrays.
    # Compare identified objects at 0.00001 mm, far below fabrication tolerance.
    a={x['ref']:x for x in old}; b={x['ref']:x for x in new}
    if set(a)!=set(b):return False, None
    deviations=[]
    for ref,x in a.items():
        y=b[ref]
        deviations.extend([abs(x['x_mm']-y['x_mm']),abs(x['y_mm']-y['y_mm'])])
        if holes:
            if x['metallization']!=y['metallization'] or x['hole'][0]!=y['hole'][0]:return False,None
            deviations.append(abs(x['hole'][1]-y['hole'][1])*0.0254)
        elif x['rotation']!=y['rotation']:return False,None
    largest=max(deviations,default=0)
    return largest<0.00001,largest

check('two_boards', sorted(b['name'] for b in after['boards']) == sorted(specs))
for b in after['boards']:
    key, refs = specs[b['name']]
    design = params[key]
    previous = next(x for x in before['boards'] if x['name']==b['name'])
    check(b['name']+'_schematic_refs', sorted(x['ref'] for x in b['schematicComponents'])==sorted(refs))
    check(b['name']+'_pcb_refs', sorted(x['ref'] for x in b['pcbComponents'])==sorted(refs))
    check(b['name']+'_four_copper_layers', b['copperLayers']==4)
    same,error=compare_objects(previous['pcbComponents'],b['pcbComponents'])
    check(b['name']+'_roundtrip_parts',same,max_error_mm=error,tolerance_mm=0.00001)
    same,error=compare_objects(previous['holes'],b['holes'],holes=True)
    check(b['name']+'_roundtrip_holes',same,max_error_mm=error,tolerance_mm=0.00001)
    check(b['name']+'_four_holes', len(b['holes'])==4)
    for i, xy in enumerate(design['mount_holes_uv']):
        h = next(x for x in b['holes'] if x['ref']==f'H{i+1}')
        error = max(abs(xy[0]-h['x_mm']),abs(xy[1]-h['y_mm']))
        check(b['name']+f'_H{i+1}_cad_alignment', error<0.01,
              error_mm=error,tolerance_mm=0.01)
        check(b['name']+f'_H{i+1}_NPTH_2p7',h['metallization'] is False and
              h['hole'][0]=='ROUND' and abs(h['hole'][1]*0.0254-2.7)<0.001)
    if b['name']=='AudioFrontEnd':
        for ref, world in zip(['MIC101','MIC102'], design['microphone_centres_world']):
            c = next(x for x in b['pcbComponents'] if x['ref']==ref)
            ox,oy,oz=design['local_origin_world']
            check(ref+'_cad_alignment',abs(c['x_mm']+ox-world[0])<0.01 and
                  abs(c['y_mm']+oz-world[2])<0.01 and abs(oy-world[1])<0.01)

sections = []
native = ROOT/'ecad'/'Jingjing-Speaker-H0'
for path in sorted([*native.rglob('*.esch2'), *native.rglob('*.epcb2')]):
    current=None
    for line in path.read_text(encoding='utf-8').splitlines():
        if '||' not in line: continue
        head,body=line.split('||',1)
        header=json.loads(head)
        payload_text=body.rstrip('|')
        # Native operation-log deletion records intentionally have no body.
        payload=json.loads(payload_text) if payload_text else None
        if header['type']=='DOCHEAD':
            if current: sections.append(current)
            current={'file':path.relative_to(native).as_posix(),
                     'document':payload,'record_counts':{}}
        if current:
            counts=current['record_counts'];t=header['type'];counts[t]=counts.get(t,0)+1
    if current: sections.append(current)

float_pin_count=sum(len(x.get('primitives',[])) for b in after['boards']
                    for x in b['schematicDrc'] if x.get('rule')=='CHECKFLOATPIN')
report={
    'revision':'H0-A-2026-12-05',
    'status':'passed' if all(x['passed'] for x in checks) else 'failed',
    'scope':'Native toolchain and preliminary CAD-to-PCB coordinates only',
    'fabrication_ready':False,
    'native_editor':'LCEDA Pro 4.1.71 headless',
    'input_evidence':[str(p.relative_to(ROOT)).replace('\\','/') for p in [before_path,after_path,parameters_path]],
    'input_sha256':{str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in [before_path,after_path,parameters_path]},
    'checks':checks,
    'schematic_unconnected_pins':float_pin_count,
    'pcb_drc_result_counts':{b['name']:len(b['pcbDrc']) for b in after['boards']},
    'limitations':['133 floating pins remain intentional at the device-inventory stage.',
                  'Library electrical pin types are Undefined; independent net rules required at H1.',
                  'No completed circuit or routing: zero PCB DRC findings does not permit fabrication.',
                  'Mechanical coordinates are provisional; component footprints, clock mode, connectors and speaker still require freeze.'],
    'native_file_sections':sections,
}
dest=ROOT/'verification'/'native-roundtrip-report.json'
dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'report':str(dest),'status':report['status'],'checks':len(checks),
                  'floating_pins':float_pin_count},ensure_ascii=False))
if report['status']!='passed':raise SystemExit(1)
