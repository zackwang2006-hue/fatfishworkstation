"""Compare captured native library pin records to H0 manufacturer evidence."""
from pathlib import Path
import json,hashlib,re,datetime
ROOT=Path(__file__).resolve().parent.parent
capture=ROOT/'verification/cli/20261205T124758696642Z_build-h0-native.json'
baseline=ROOT/'requirements/component-pin-audit.json'
j=json.loads(capture.read_text(encoding='utf-8'))
audit=json.loads(baseline.read_text(encoding='utf-8'))
by_code={c['lcsc_code']:c for c in audit['components']}
def canonical(name):
    n=name.upper()
    if re.fullmatch(r'IO\d+',n):n='GPIO'+n[2:]
    if n in ['GND_EPAD','E_GND','EP']:return 'GND'
    aliases={'N/C':'NC','SD#':'SD_N','RXD0_GPIO44':'RXD0','TXD0_GPIO43':'TXD0',
       'GPIO19_USB_D-':'GPIO19','GPIO20_USB_D+':'GPIO20',
       'MIC1P_DMIC_SDA':'MIC1P','MIC3P_DMIC_SDA':'MIC3P',
       'MIC1P/DMIC_SDA':'MIC1P','MIC3P/DMIC_SDA':'MIC3P'}
    if n in aliases:return aliases[n]
    return n.replace('/','_')
records=[]
for b in j['result']['value']['boards']:
    for r in b['pinRecords']:
        expected=by_code[r['code']]
        ep={p['number']:p['name'] for p in expected['pins']}
        ap={str(p['pinNumber']):p['pinName'] for p in r['pins']}
        comparison=[]
        for number in sorted(set(ep)|set(ap),key=int):
            e=ep.get(number); a=ap.get(number)
            match=e is not None and a is not None and canonical(e)==canonical(a)
            comparison.append({'pad':number,'evidence_name':e,'library_name':a,'status':'exact' if e==a else ('accepted_alias' if match else 'MISMATCH')})
        undefined=[str(p['pinNumber']) for p in r['pins'] if p.get('pinType') in [None,'Undefined']]
        records.append({'board':b['name'],'ref':r['ref'],'lcsc_code':r['code'],'mpn':expected['mpn'],
          'device_uuid':r['deviceUuid'],'footprint_uuid':r['footprintUuid'],'footprint_name':r['footprintName'],
          'evidence':expected['evidence'],'expected_pin_count':len(ep),'captured_pin_count':len(r['pins']),
          'duplicate_pin_numbers':len(ap)!=len(r['pins']),
          'status':'PIN_NUMBER_NAME_MATCH' if all(p['status']!='MISMATCH' for p in comparison) and len(ap)==len(r['pins']) else 'MISMATCH',
          'pins':comparison,'undefined_electrical_type_pads':undefined})
result={'schema_version':1,'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'scope':'Read-only audit of captured library symbol pinNumber/pinName; native project not changed',
 'status':'PASS_PIN_NUMBERS_AND_NAMES_WITH_REVIEW_GAPS' if all(r['status']=='PIN_NUMBER_NAME_MATCH' for r in records) else 'FAIL_PIN_MATCH',
 'inputs':[{'path':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [capture,baseline]],
 'totals':{'instances':len(records),'pins':sum(r['captured_pin_count'] for r in records),'mismatches':sum(p['status']=='MISMATCH' for r in records for p in r['pins']),'accepted_aliases':sum(p['status']=='accepted_alias' for r in records for p in r['pins']),'undefined_electrical_types':sum(len(r['undefined_electrical_type_pads']) for r in records)},
 'alias_policy':'Explicit IO/GPIO, UART/USB alternate-function annotation, grounded EP, active-low SD notation, slash/underscore and omitted DMIC alternate function only; never collapse IN+/- or VO+/-',
 'records':records,
 'review_gaps':[
  {'id':'LIB-H1-01','severity':'must_resolve_before_trusting_ERC','finding':'All 133 captured symbol pins have pinType Undefined. A no-error ERC result would not prove proper power/input/output connectivity.','action':'Set reviewed electrical pin types in project-controlled symbols, or add an independent typed-netlist check; retain the actual ERC coverage limitation.'},
  {'id':'LIB-H1-02','severity':'footprint_review','finding':'ES7210 library footprint name contains EP2.7; manufacturer package EP nominal is 2.8 mm, range 2.7-2.9. Land pattern is not necessarily identical to package metal size.','action':'Inspect actual pad geometry, solder mask/paste and thermal pad layout. Do not accept/reject only from the library name.'},
  {'id':'LIB-H1-03','severity':'footprint_review','finding':'Both ZTS6216 symbols match 1 OUT / 4 VDD, but data-sheet p7 has model/soundhole ambiguity.','action':'Confirm actual library pad coordinates and top-port orientation against authoritative mechanical drawing before layout release.'},
  {'id':'LIB-H1-04','severity':'scope_limit','finding':'This capture records schematic symbol pins, not PCB pad dimensions/rotations, symbol-to-footprint mapping geometry or connected nets.','action':'Perform footprint and netlist/ERC/DRC audit in H0-B/H1. Current native inventory is unwired and not fabrication-ready.'}
 ],
 'not_performed':['Native project edits','PCB footprint geometry extraction','Symbol electrical-type repair','Complete schematic/netlist review','ERC/DRC','Electrical/acoustic/thermal test']}
(ROOT/'verification/library-pin-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'status':result['status'],'totals':result['totals'],'output':str(ROOT/'verification/library-pin-audit.json')},ensure_ascii=False,indent=2))
