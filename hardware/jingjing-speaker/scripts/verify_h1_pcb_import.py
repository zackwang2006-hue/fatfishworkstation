"""Compare actual native PCB pad nets, identities and mounts with reviewed intent.

This is an import check, not routing/DRC/manufacturing approval.
"""
from pathlib import Path
import argparse,json,hashlib,collections,datetime
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('evidence',type=Path,nargs='+');ap.add_argument('--output',type=Path,default=ROOT/'verification/h1/pcb-import-comparison.json');args=ap.parse_args()
specs={'MainPower':('verification/h1/h1-main-native-design.json',[[5,5],[60,5],[5,50],[60,50]]),'AudioFrontEnd':('requirements/h1-audio-design.json',[[4,4],[56,4],[4,21],[56,21]])}
reports=[];records=[]
for path in args.evidence:
 record=json.loads(path.read_text(encoding='utf-8'));assert record['returncode']==0 and record['result']['ok'] is True
 value=record['result']['value']
 for item in value.get('boards',[value]):records.append((path,item))
for path,r in records:
 source,holes=specs[r['board']];design=json.loads((ROOT/source).read_text(encoding='utf-8'))
 expected={c['ref']:c for c in design['components']};actual={c['ref']:c for c in r['components']};errors=[]
 if len(actual)!=len(r['components']):errors.append({'code':'DUPLICATE_REFS'})
 if set(actual)!=set(expected):errors.append({'code':'COMPONENT_SET','missing':sorted(set(expected)-set(actual)),'extra':sorted(set(actual)-set(expected))})
 for ref,c in actual.items():
  if ref not in expected:continue
  p=expected[ref]
  if (c.get('code') or '')!=p['code']:errors.append({'ref':ref,'code':'SUPPLIER_MISMATCH'})
  pads=collections.defaultdict(list)
  for pad in c['pins']:pads[str(pad['padNumber'])].append(pad)
  want=set(p['pins'])|set(map(str,p.get('nc_pins',[])))
  if set(pads)!=want:errors.append({'ref':ref,'code':'PAD_NUMBER_SET','expected':sorted(want),'actual':sorted(pads)})
  for number,physical in pads.items():
   target=p['pins'].get(number,'')
   for pad in physical:
    if (pad.get('net') or '')!=target:errors.append({'ref':ref,'pin':number,'code':'PAD_NET','expected':target,'actual':pad.get('net')})
 if r['copperLayers']!=4:errors.append({'code':'COPPER_LAYER_COUNT'})
 if len(r['holes'])!=4:errors.append({'code':'MOUNT_HOLE_COUNT'})
 for i,xy in enumerate(holes,1):
  found=[h for h in r['holes'] if h['ref']=='H'+str(i)]
  if len(found)!=1:errors.append({'code':'MOUNT_HOLE_REF','hole':i});continue
  h=found[0]
  # Native import quantizes some centres to 0.1 mil (2.54 um). The project's
  # existing ECAD/MCAD nominal alignment tolerance is 0.01 mm, not 1 um.
  if max(abs(h['x_mm']-xy[0]),abs(h['y_mm']-xy[1]))>.01:errors.append({'code':'MOUNT_POSITION','hole':i})
  if h['metallization'] is not False or h['hole'][0]!='ROUND' or abs(h['hole'][1]*.0254-2.7)>.001:errors.append({'code':'NPTH_DRILL','hole':i})
 def leaves(items):
  found=[]
  for item in items:
   if 'list' in item:found.extend(leaves(item['list']))
   else:found.append(item)
  return found
 violations=leaves(r.get('drc',[]))
 reports.append({'board':r['board'],'status':'pass' if not errors else 'fail','components':len(actual),'physical_pads':sum(len(c['pins']) for c in actual.values()),'errors':errors,
  'source':source,'source_sha256':hashlib.sha256((ROOT/source).read_bytes()).hexdigest(),'evidence':str(path.resolve()),'evidence_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
  'native_pcb_drc_violation_count':len(violations),'native_pcb_drc_categories':dict(collections.Counter(v.get('errorType','unknown') for v in violations)),'drc_status':'UNROUTED: violations preserved; no routing release claimed'})
result={'status':'pass' if all(r['status']=='pass' for r in reports) else 'fail','scope':'native SCH-to-PCB import, pad nets, identity and mounting holes only','fabricationReady':False,'boards':reports}
args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
raise SystemExit(0 if result['status']=='pass' else 1)
