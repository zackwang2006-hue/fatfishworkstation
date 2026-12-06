"""Read-only evidence/data validation. Does not perform EDA ERC or DRC."""
from pathlib import Path
import hashlib,json,datetime
ROOT=Path(__file__).resolve().parent
manifest=json.loads((ROOT/'source-manifest.json').read_text(encoding='utf-8'))
audit=json.loads((ROOT.parent/'requirements/component-pin-audit.json').read_text(encoding='utf-8'))
sources={s['id']:s for s in manifest['sources']}
checks=[]
for s in sources.values():
    assert s['status']=='downloaded_and_parsed',s['id']
    data=(ROOT/s['path']).read_bytes()
    assert data.startswith(b'%PDF'),s['id']
    assert hashlib.sha256(data).hexdigest()==s['sha256'],s['id']
    assert len(data)==s['bytes'],s['id']
checks.append(f'{len(sources)} PDF signatures, byte lengths and SHA256 hashes valid')
def walk(value):
    if isinstance(value,dict):
        if 'source_id' in value:
            s=sources[value['source_id']]
            assert all(1<=p<=s['pages'] for p in value['pdf_pages_1_based']),value
        for v in value.values():walk(v)
    elif isinstance(value,list):
        for v in value:walk(v)
walk(audit)
checks.append('Every evidence reference identifies a downloaded source and an in-range PDF page')
for c in audit['components']:
    p={x['number']:x['name'] for x in c['pins']}
    assert len(p)==len(c['pins']),c['ref']
    for domain in c.get('power_domains',[]):
        assert all(pin in p for pin in domain['pins']),c['ref']
checks.append(f"{len(audit['components'])} component pin lists have unique pads and valid power-domain pad references")
mcu=next(c for c in audit['components'] if c['ref']=='U_MCU')
mp={p['number']:p['name'] for p in mcu['pins']}
gpios=[]
for row in audit['gpio_draft']['pins']:
    assert 'GPIO'+str(row['gpio']) in mp[row['module_pad']],row
    assert row['gpio'] not in audit['gpio_draft']['internal_flash_psram_unavailable'],row
    gpios.append(row['gpio'])
assert len(gpios)==len(set(gpios))
checks.append('GPIO draft matches module pad mapping, has no duplicate allocation, excludes N16R8 internal PSRAM GPIOs')
assert audit['not_a_complete_schematic'] and not audit['erc_drc_performed'] and not audit['physical_performance_measured']
result={'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'PASS_H0_DATA_CHECKS_ONLY','checks':checks,'not_checked':['Symbol graphics against all pin electrical types','PCB footprint dimensions/land pattern','Native EDA ERC/DRC','Complete netlist and power sequencing','Driver audio framing','Electrical/acoustic/thermal measurements'],'open_gate_ids':[g['id'] for g in audit['open_gates']]}
(ROOT/'validation-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
