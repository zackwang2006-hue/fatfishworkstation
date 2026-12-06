from pathlib import Path
import json,hashlib,datetime,math
R=Path(__file__).resolve().parent.parent
j=R/'requirements/h1-power-interface.json'
d=json.loads(j.read_text(encoding='utf8'))
a=json.loads((R/'requirements/h1-audio-design.json').read_text(encoding='utf8'))
b=json.loads((R/'requirements/component-pin-audit.json').read_text(encoding='utf8'))
p={x['ref']:x for x in d['components']}; checks=[]
def check(name,ok,evidence):
    checks.append(dict(name=name,passed=bool(ok),evidence=evidence))
check('88 unique component references',len(p)==len(d['components'])==88,len(p))
check('required component schema complete',all(all(k in x for k in ['ref','code','mpn','value','pins','nc_pins','group','page','dnp','note']) for x in p.values()),'all88')
check('no pin simultaneously connected andNC',all(not(set(x['pins'])&set(x['nc_pins'])) for x in p.values()),'all88')
for ref in ['U1','U2','U4','U5','U7']:
    old=next(x for x in b['components'] if x['mpn']==p[ref]['mpn'])
    actual=set(p[ref]['pins'])|set(p[ref]['nc_pins']); expected={str(x['number']) for x in old['pins']}
    check(ref+' full manufacturer pin coverage',actual==expected,dict(expected=sorted(expected),actual=sorted(actual)))
check('U6 covers10manufacturerpins',set(p['U6']['pins'])|set(p['U6']['nc_pins'])=={str(i) for i in range(1,11)},'TI p5-6')
audioj=next(x for x in a['components'] if x['ref']=='J101')
check('20pin Main/Audio identical logical interfaces',p['J2']['pins']==audioj['pins'],dict(main=p['J2']['code'],audio=audioj['code']))
for ref,net in [('R40','I2C_SDA'),('R41','I2C_SCL')]:check(ref+' correctI2Cpullup',p[ref]['pins']=={'1':'3V3_AUDIO','2':net} and p[ref]['code']=='C4190',p[ref])
check('PAhardwaregain150k',all(p[x]['code']=='C22807' and p[x]['value']=='150k 1%' for x in ['R36','R37']),'bothlegs150k')
check('PAhardshutdownpull',p['R35']['pins']=={'1':'PA_SD_N','2':'GND'} and p['R35']['code']=='C25804','10kdefaultOFF')
check('noindependentaudioLDO', 'U3' not in p and p['FB1']['pins']=={'1':'3V3_DIG','2':'3V3_AUDIO'},'sameDCdomain')
check('OUT1/OUT2notshortedtogether',p['U4']['pins']['7']!=p['U4']['pins']['8'],'separatebasesandpullups')
check('NPNcollectorwiredANDpermission',p['Q1']['pins']['3']==p['Q2']['pins']['3']=='SYS_ENABLE' and p['Q1']['pins']['1']!=p['Q2']['pins']['1'],'eitherNPNonforcesOFF')
for row in d['truth_table']:
    allowed=(row['OUT1']=='L' and row['OUT2']=='L')
    check('CCtruth_'+row['advertisement'],(row['main_buck']=='ON')==allowed,row)
check('RILM1.65k',p['R8']['code']=='C22845' and p['R8']['pins']=={'1':'EFUSE_ILM','2':'GND'},p['R8'])
hashchecks=[]
for name in ['source-manifest.json','h1-source-manifest.json']:
    man=json.loads((R/'sources'/name).read_text(encoding='utf8'))
    items=man.get('sources',[])
    for s in items:
        if s.get('sha256'):
            path=R/'sources'/s['path'];digest=hashlib.sha256(path.read_bytes()).hexdigest()
            hashchecks.append(dict(source=s['id'],matches=digest==s['sha256']))
check('downloadedPDFhashesmatch',all(s['matches'] for s in hashchecks),hashchecks)
nums=dict(ilim_typ_A=3334/1650,ilim_min_A=3334/1650*.9/1.01,ilim_max_A=3334/1650*1.1/.99,ilim_min_with60K_A=3334/1650*.9/1.016,ilim_max_with60K_A=3334/1650*1.1/.984,
 low_voltage_peak_budget_A=2*1.0/(3.75*.8)+2.31/(3.75*.85)+.025,
 normal_peak_budget_A=2*1.0/(4.70*.8)+2.31/(4.70*.85)+.025,
 output_bulk_charge_A=45.8e-6*3.3/.0008,
 cold_start_budget_A=(45.8e-6*3.3/.0008)*3.3/(3.75*.85)+2.31/(3.75*.85)+.025)
check('estimatedpeakbelowminimumtrip',nums['low_voltage_peak_budget_A']<nums['ilim_min_with60K_A'],nums)
check('estimatedtripplusupstreambelowCC3A',nums['ilim_max_with60K_A']+.001<3,nums)
report=dict(timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),stage='H1-frozen-design-input',all_checks_passed=all(x['passed'] for x in checks),check_count=len(checks),checks=checks,estimates_not_measurements=nums,
 artifacts=[dict(path=str(x.relative_to(R)),sha256=hashlib.sha256(x.read_bytes()).hexdigest()) for x in [j,R/'requirements/h1-power-review.md']],
 excluded_from_pass=['nativeERC/DRC','nativepin-alias/polaritymapping','footprintgeometry','prototypepowertransients','AEC/THD/SPL/RFnoise','physicaltemperature/USBcompliance'],
 manual_mapping_refs=[x['ref'] for x in p.values() if x.get('native_pin_mapping_required')])
dest=R/'sources/h1-main-design-validation.json';dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({k:report[k] for k in ['all_checks_passed','check_count','artifacts','manual_mapping_refs']},ensure_ascii=False,indent=2))
assert report['all_checks_passed']
