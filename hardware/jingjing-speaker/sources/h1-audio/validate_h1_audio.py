"""Independent intent checks. Does not inspect native EDA geometry or validate silicon."""
import json, hashlib
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
p=ROOT/'requirements/h1-audio-design.json'
d=json.loads(p.read_text('utf8')); cs=d['components']; by={c['ref']:c for c in cs}
checks=[]
def check(name,condition,details=''):
    checks.append(dict(name=name,passed=bool(condition),details=details))
def pins(ref):return by[ref]['pins']
def edge(a,b,value):
    return [c['ref'] for c in cs if not c['dnp'] and set(c['pins'].values())=={a,b} and c['value'].split()[0]==value]

check('unique references',len(by)==len(cs))
check('all components have sourcing and explicit DNP',all(c['code'] and c['mpn'] and type(c['dnp']) is bool for c in cs),'Product identity only, no stock guarantee')
known={'U101':33,'U102':21,'U103':6,'U104':10,'MIC101':4,'MIC102':4,'J101':20}
for ref,c in by.items():
    size=known.get(ref,2)
    connected=set(c['pins']); nc=set(c['nc_pins'])
    check('pin coverage '+ref,connected.isdisjoint(nc) and connected|nc=={str(i) for i in range(1,size+1)})
check('NC exceptions only documented unused pins',by['U101']['nc_pins']==['12','13','14'] and by['U102']['nc_pins']==['7'] and by['U103']['nc_pins']==['4'] and by['U104']['nc_pins']==[])
for ref,power,ground in [('U101',[6,7,22,23],[8,21,33]),('U102',[3,4,11],[5,10,21]),('U104',[8],[3])]:
    check('supply and EP '+ref,all(pins(ref)[str(x)]=='3V3_AUDIO' for x in power) and all(pins(ref)[str(x)]=='GND' for x in ground))
check('ADC DAC independent serial clocks',pins('U101')['9']=='ADC_BCLK' and pins('U101')['10']=='ADC_LRCK' and pins('U102')['6']=='DAC_BCLK' and pins('U102')['8']=='DAC_LRCK')
check('shared single MCLK input',pins('U101')['5']==pins('U102')['2']=='AUDIO_MCLK' and d['gpio']['AUDIO_MCLK']==16)
check('ADC source termination',bool(edge('ADC_SDOUT_RAW','ADC_SDOUT','51R')))
for net in ['ADC_AD0','ADC_AD1','DAC_CE']:
    check('address strap '+net,bool(edge(net,'GND','10k')))
check('no audio-board duplicate I2C pullup',not any(set(c['pins'].values()) in [{'I2C_SDA','3V3_AUDIO'},{'I2C_SCL','3V3_AUDIO'}] for c in cs))
check('physical mute default',bool(edge('MIC_HW_RUN','GND','10k')) and pins('U103')['3']==pins('U104')['1']==pins('U104')['5']=='MIC_HW_RUN')
check('mic supply switch discharge topology',pins('U103')['1']=='3V3_AUDIO' and pins('U103')['5']==pins('U103')['6']=='MIC_VDD' and pins('U103')['2']=='GND')
check('mute low means both COM to ground',pins('U104')['7']==pins('U104')['9']=='GND' and pins('U104')['6']=='MIC2_CLAMPED' and pins('U104')['10']=='MIC1_CLAMPED','TI TS5A23157 truth table, NC means contact')
for n in [1,2]:
    check('ZTS pinout '+str(n),pins(f'MIC10{n}')=={'1':f'MIC{n}_OUT','2':'GND','3':'GND','4':'MIC_VDD'})
    check('mic AC signal coupling '+str(n),bool(edge(f'MIC{n}_CLAMPED',f'ADC_MIC{n}P','1uF')) and bool(edge('GND',f'ADC_MIC{n}N','1uF')))
check('exactly two Class1 microphone bypass capacitors',sum(c['code']=='C2168319' and c['group']=='MIC' for c in cs)==2)
for net in ['ADC_REFP12','ADC_REFQ12','ADC_MICBIAS12','ADC_REFQM','ADC_MICBIAS34','ADC_REFP34','ADC_REFQ34','ADC_MIC4P','ADC_MIC4N','DAC_DACVREF','DAC_ADCVREF','DAC_VMID']:
    check('reference or unused input capacitor '+net,bool(edge(net,'GND','1uF')))
for a,b,value in [('AEC_P0','AEC_N0','10nF'),('AEC_P1','AEC_N1','2.2nF'),('AEC_P2','AEC_N2','4.3k'),('AEC_P3','AEC_N3','100pF')]:
    check('AEC differential bridge '+value,bool(edge(a,b,value)))
for side,out in [('P','DAC_OUTP'),('N','DAC_OUTN')]:
    path=[(f'DAC_RAW_{side}',f'DAC_COUPLED_{side}','1uF'),(f'DAC_COUPLED_{side}',out,'0R'),(out,f'AEC_{side}_IN','0R'),(f'AEC_{side}_IN',f'AEC_{side}0','2.2k'),(f'AEC_{side}0',f'AEC_{side}0A','470nF'),(f'AEC_{side}0A',f'AEC_{side}1','10k'),(f'AEC_{side}1',f'AEC_{side}2','20k'),(f'AEC_{side}2',f'AEC_{side}3','0R'),(f'AEC_{side}3',f'AEC_{side}_ADC','220nF'),(f'AEC_{side}_ADC',f'ADC_MIC3{side}','1uF')]
    check('AEC complete symmetric branch '+side,all(edge(*e) for e in path))
check('no PA switching output reference',not any('PA_OUT' in n or 'SPK_' in n for c in cs for n in c['pins'].values()))
counts=Counter(n for c in cs if not c['dnp'] for n in c['pins'].values())
check('every connected net has at least two physical endpoints',all(v>=2 for v in counts.values()),str({n:v for n,v in counts.items() if v<2}))
cap=0
for c in cs:
    if c['ref'].startswith('C') and set(c['pins'].values()) in [{'3V3_AUDIO','GND'},{'MIC_VDD','GND'}]:
        v=c['value'].split()[0];cap+=float(v[:-2]) if v.endswith('uF') else float(v[:-2])/1000
check('ferrite downstream nominal capacitor budget',abs(cap+10.1-15.8)<1e-8,f'{cap+10.1:.2f}uF including main10.1uF; excludes reference pins behind silicon. Not a filter stability test.')
c=d['clock_contract']
check('frame arithmetic ADC',c['adc']['bclk_hz']==16000*4*16 and c['adc']['ws_width_bclk']==32)
check('frame arithmetic DAC',c['dac']['bclk_hz']==16000*2*16 and c['dac']['ws_width_bclk']==16)
check('physical reference mapped to third AFE channel',c['dma_slot_physical_channels']==[1,3,2,4] and c['afe_mmr_indices']==[0,2,1] and c['initial_physical_gain_db']['3']==0)
result=dict(artifact=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),scope='Only independent JSON connectivity/design-intent checks. Not native ERC, PCB DRC, firmware or hardware validation.',passed=sum(x['passed'] for x in checks),failed=sum(not x['passed'] for x in checks),checks=checks)
out=ROOT/'sources/h1-audio/audio-intent-check.json';out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
print(json.dumps({k:result[k] for k in ['passed','failed','sha256','scope']},ensure_ascii=False))
if result['failed']:
    print(json.dumps([x for x in checks if not x['passed']],ensure_ascii=False,indent=2));raise SystemExit(1)
