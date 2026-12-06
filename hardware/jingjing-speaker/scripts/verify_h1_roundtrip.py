"""Verify the actual saved native project after closing and reopening its copy."""
from pathlib import Path
import json,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
def latest(label):return sorted((ROOT/'verification/cli').glob('*'+label+'.json'))[-1]
def read(p):
 r=json.loads(p.read_text(encoding='utf-8'));assert r['returncode']==0 and r['result']['ok'] is True;return r['result']['value']
before_path=latest('h1-native-before-close');after_path=latest('h1-native-after-reopen')
a=read(before_path);b=read(after_path);checks=[]
def check(name,passed,**details):checks.append(dict(name=name,passed=bool(passed),**details))
check('two_boards',set(x['board'] for x in b['boards'])=={'MainPower','AudioFrontEnd'})
totals={'components':0,'schematic_pins':0,'pcb_pads':0,'nc':0,'pages':0}
for board in b['boards']:
 name=board['board'];prior=next(x for x in a['boards'] if x['board']==name)
 def electrical_netlist(raw):
  d=json.loads(raw);d.pop('projectId',None)
  for c in d['components'].values():c['props'].pop('Channel ID',None)
  return d
 # Copy registration creates a new projectId. Three privacy symbols acquired
 # new internal Channel IDs during the recorded visual-only repair. No other
 # attribute, supplier, designator, pin or network field is excluded.
 check(name+'_schematic_netlist_unchanged',electrical_netlist(prior['netlist'])==electrical_netlist(board['netlist']))
 def canonical_sch(rows):return {c['ref']:{'code':c['code'],'pins':sorted(c['pins'],key=lambda p:p['pinNumber'])} for c in rows}
 check(name+'_all_nc_flags_and_pin_types',canonical_sch(prior['schematicComponents'])==canonical_sch(board['schematicComponents']))
 check(name+'_schematic_native_DRC_zero',board['schematicDrc']==[])
 check(name+'_four_copper_layers',board['copperLayers']==4)
 check(name+'_one_board_outline',len(board['outlines'])==1)
 check(name+'_outline_persisted',board['outlines']==prior['outlines'])
 pa={x['ref']:x for x in prior['components']};pb={x['ref']:x for x in board['components']}
 check(name+'_pcb_component_set',set(pa)==set(pb))
 max_error=0;identity=True;padnets=True
 for ref,c in pb.items():
  old=pa[ref];max_error=max(max_error,abs(c['x_mm']-old['x_mm']),abs(c['y_mm']-old['y_mm']))
  identity &= (c['code'],c['layer'],c['rotation'])==(old['code'],old['layer'],old['rotation'])
  def pin_signature(pins):return sorted((str(p['padNumber']),p.get('net') or '',round(p['x']*.0254,3),round(p['y']*.0254,3),p['layer']) for p in pins)
  padnets &= pin_signature(c['pins'])==pin_signature(old['pins'])
 check(name+'_placement_persisted',identity and max_error<=.01,max_coordinate_error_mm=max_error,tolerance_mm=.01)
 check(name+'_pad_nets_and_geometry_persisted',padnets)
 old_holes={h['ref']:h for h in prior['holes']};new_holes={h['ref']:h for h in board['holes']};mounts=set(old_holes)==set(new_holes)
 mount_error=0
 for ref,h in new_holes.items():
  old=old_holes[ref]
  mounts &= (h['metallization'],h['hole'][0])==(old['metallization'],old['hole'][0])
  mount_error=max(mount_error,abs(h['x_mm']-old['x_mm']),abs(h['y_mm']-old['y_mm']),abs(h['hole'][1]-old['hole'][1])*.0254)
 check(name+'_mounts_persisted',mounts and mount_error<.00001,max_coordinate_or_diameter_error_mm=mount_error,tolerance_mm=.00001)
 totals['components']+=len(board['components']);totals['pages']+=len(board['pages'])
 totals['pcb_pads']+=sum(len(c['pins']) for c in board['components'])
 totals['schematic_pins']+=sum(len(c['pins']) for c in board['schematicComponents'])
 totals['nc']+=sum(p['noConnected'] for c in board['schematicComponents'] for p in c['pins'])
report={'status':'pass' if all(x['passed'] for x in checks) else 'fail','scope':'native editor close/copy/reopen and logical/placement persistence only','fabricationReady':False,
 'before_evidence':str(before_path),'after_evidence':str(after_path),'before_sha256':hashlib.sha256(before_path.read_bytes()).hexdigest(),'after_sha256':hashlib.sha256(after_path.read_bytes()).hexdigest(),
 'checks':checks,'totals':totals,'ignored_non_electrical_netlist_fields':['projectId','components.*.props.Channel ID'],
 'limits':['PCB is unrouted and most components remain in an explicit staging grid.','J1 footprint manufacturing gap remains blocked.','Native undefined electrical pin types limit ERC; source reviews are separate evidence.']}
out=ROOT/'verification/h1/native-roundtrip-report.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':report['status'],'checks':len(checks),'failed':[c for c in checks if not c['passed']],'totals':totals},ensure_ascii=False));sys.exit(0 if report['status']=='pass' else 1)
