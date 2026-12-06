"""Apply reviewed library pin aliases without altering the semantic design."""
from pathlib import Path
import json, hashlib

ROOT = Path(__file__).resolve().parents[1]
source = ROOT/'requirements/h1-power-interface.json'
mapping = ROOT/'verification/h1/native-main-pin-mapping.json'
data = json.loads(source.read_text(encoding='utf-8'))
review = json.loads(mapping.read_text(encoding='utf-8'))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(source) == review['frozen_input_sha256']
parts = {p['ref']: p for p in data['components']}
for item in review['components']:
    part = parts[item['ref']]
    assert part['code'] == item['code']
    aliases = item['desired_pin_to_actual_pin']
    pins = {aliases.get(str(k),str(k)): v for k,v in part['pins'].items()}
    pins.update(item['extra_native_pin_connections'])
    nc = [aliases.get(str(k),str(k)) for k in part.get('nc_pins',[])]
    assert pins == item['actual_pin_to_net'], part['ref']
    assert set(nc) == set(item['actual_nc_pins']), part['ref']
    part['pins'], part['nc_pins'] = pins, nc
data['native_derivation'] = {
    'semantic_source': str(source), 'semantic_sha256': sha(source),
    'mapping_source': str(mapping), 'mapping_sha256': sha(mapping),
    'note': 'Library pin aliases and grounded SW4 frame tabs only; no semantic circuit change.'
}
supplements=[]
for ref,net in [('TP1','UART_TX'),('TP2','UART_RX'),('TP3','GND'),('TP4','3V3_DIG')]:
    supplements.append({'ref':ref,'code':'','mpn':'PCB copper test point',
      'value':net+' test point','package':'Test-Point-0.5mm',
      'pins':{'1':net},'nc_pins':[],'group':'Debug','page':'Main',
      'dnp':False,'add_into_bom':False,'native_supplement_kind':'pcb_test_point',
      'note':'Native system-library copper test pad, no purchased part. Pad size and mask checked after PCB import.',
      'native_device_uuid':'d45be48edf5f4f4eb9e20c75671b7f3b'})
data['native_supplements']={'reason':'Instantiate UART and reference PCB test pads','components':supplements}
data['components'].extend(supplements)
dest = ROOT/'verification/h1/h1-main-native-design.json'
dest.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'path':str(dest),'sha256':sha(dest),'purchased_component_instances':len(parts),'native_total':len(data['components'])}))
