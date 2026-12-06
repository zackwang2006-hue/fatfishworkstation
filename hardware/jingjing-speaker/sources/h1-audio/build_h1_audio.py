"""Create the reviewable audio net-list input, not an EDA/manufacturing release."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTS = {
    'R0': ('C21189','0603WAF0000T5E','0R','0603'),
    'R51': ('C23197','0603WAF510JT5E','51R 1%','0603'),
    'R100': ('C22775','0603WAF1000T5E','100R 1%','0603'),
    'R2K2': ('C4190','0603WAF2201T5E','2.2k 1%','0603'),
    'R4K3': ('C23159','0603WAF4301T5E','4.3k 1%','0603'),
    'R10K': ('C25804','0603WAF1002T5E','10k 1%','0603'),
    'R20K': ('C4184','0603WAF2002T5E','20k 1%','0603'),
    'R100K': ('C25803','0603WAF1003T5E','100k 1%','0603'),
    'C1U': ('C15849','CL10A105KB8NNNC','1uF 50V X5R 10%','0603'),
    'C100N': ('C14663','CC0603KRX7R9BB104','100nF 50V X7R 10%','0603'),
    'C100NC0G': ('C2168319','C1206C104J3GACTU','100nF 25V C0G 5%','1206'),
    'C470N': ('C1623','CL10B474KA8NNNC','470nF 25V X7R 10%','0603'),
    'C220N': ('C21120','CL10B224KA8NNNC','220nF 25V X7R 10%','0603'),
    'C10N': ('C57112','0603B103K500NT','10nF 50V X7R 10%','0603'),
    'C2N2': ('C1604','0603B222K500NT','2.2nF 50V X7R 10%','0603'),
    'C100P': ('C14858','CL10C101JB8NNNC','100pF 50V C0G 5%','0603'),
}
components = []
counter = {'R':101,'C':101}
def add(ref, code, mpn, value, package, pins, group, note='', nc=(), names=None):
    c = dict(ref=ref,code=code,mpn=mpn,value=value,package=package,
             pins={str(k):v for k,v in pins.items()},nc_pins=list(map(str,nc)),
             group=group,page='Audio',dnp=False,note=note)
    c['source_url'] = f'https://www.lcsc.com/product-detail/{code}.html'
    if names: c['pin_names'] = {str(k):v for k,v in names.items()}
    components.append(c)
    return ref
def passive(key,a,b,group,note=''):
    kind=key[0]; ref=f'{kind}{counter[kind]}';counter[kind]+=1
    code,mpn,value,package=PARTS[key]
    return add(ref,code,mpn,value,package,{1:a,2:b},group,note)

adc_names=['AD0','AD1','CDATA','CCLK','MCLK','VDDP','VDDD','GNDD','SCLK','LRCK','SDOUT1_TDMOUT','SDOUT2_TDMIN','INT','DMIC_CLK','MIC1N','MIC1P','REFP12','REFQ12','MIC2P','MIC2N','GNDA','VDDA','VDDM','MICBIAS12','REFQM','MICBIAS34','MIC4N','MIC4P','REFP34','REFQ34','MIC3P','MIC3N','EP']
adc={1:'ADC_AD0',2:'ADC_AD1',3:'I2C_SDA',4:'I2C_SCL',5:'AUDIO_MCLK',6:'3V3_AUDIO',7:'3V3_AUDIO',8:'GND',9:'ADC_BCLK',10:'ADC_LRCK',11:'ADC_SDOUT_RAW',15:'ADC_MIC1N',16:'ADC_MIC1P',17:'ADC_REFP12',18:'ADC_REFQ12',19:'ADC_MIC2P',20:'ADC_MIC2N',21:'GND',22:'3V3_AUDIO',23:'3V3_AUDIO',24:'ADC_MICBIAS12',25:'ADC_REFQM',26:'ADC_MICBIAS34',27:'ADC_MIC4N',28:'ADC_MIC4P',29:'ADC_REFP34',30:'ADC_REFQ34',31:'ADC_MIC3P',32:'ADC_MIC3N',33:'GND'}
add('U101','C365743','ES7210','ES7210','QFN32-EP 4x4mm',adc,'ADC','All four supply domains 3V3_AUDIO. ADC channel 4 AC grounded; keep all 4 slots active. EP33 is a real ground connection.',nc=[12,13,14],names=dict(enumerate(adc_names,1)))
dac_names=['CCLK','MCLK','PVDD','DVDD','DGND','SCLK','ASDOUT','LRCK','DSDIN','AGND','AVDD','OUTP','OUTN','DACVREF','ADCVREF','VMID','MIC1N','MIC1P','CDATA','CE','EP']
dac={1:'I2C_SCL',2:'AUDIO_MCLK',3:'3V3_AUDIO',4:'3V3_AUDIO',5:'GND',6:'DAC_BCLK',8:'DAC_LRCK',9:'DAC_SDIN',10:'GND',11:'3V3_AUDIO',12:'DAC_RAW_P',13:'DAC_RAW_N',14:'DAC_DACVREF',15:'DAC_ADCVREF',16:'DAC_VMID',17:'GND',18:'GND',19:'I2C_SDA',20:'DAC_CE',21:'GND'}
add('U102','C962342','ES8311','ES8311','QFN20-EP 3x3mm',dac,'DAC','DAC-only codec mode. Unused ADC input pins grounded following Korvo p4; ASDOUT explicitly NC. EP21 GND.',nc=[7],names=dict(enumerate(dac_names,1)))
add('U103','C2149796','TPS22919DCKR','MIC power switch','SC70-6',
    {1:'3V3_AUDIO',2:'GND',3:'MIC_HW_RUN',5:'MIC_VDD',6:'MIC_VDD'},'MUTE',
    'QOD5 tied to VOUT6 enables discharge. Do not claim reverse-current blocking. NC4 left open.',nc=[4],names={1:'IN',2:'GND',3:'ON',4:'NC',5:'QOD',6:'VOUT'})
add('U104','C11133','TS5A23157DGSR','Dual SPDT microphone signal clamp','VSSOP10 DGS',
    {1:'MIC_HW_RUN',2:'MIC1_SWITCH_NO',3:'GND',4:'MIC2_SWITCH_NO',5:'MIC_HW_RUN',6:'MIC2_CLAMPED',7:'GND',8:'3V3_AUDIO',9:'GND',10:'MIC1_CLAMPED'},'MUTE',
    'IN=0 connects COM to NC contact GND; IN=1 connects COM to NO microphone. NC1/NC2 are contacts, NOT unconnected pins. No powered-off isolation claim.',names={1:'IN1',2:'NO1',3:'GND',4:'NO2',5:'IN2',6:'COM2',7:'NC2',8:'V+',9:'NC1',10:'COM1'})
for n in [1,2]:
    add(f'MIC10{n}','C481302','ZTS6216','Analog MEMS microphone','PROJECT_ZTS6216_TOPPORT_2.75x1.85',
        {1:f'MIC{n}_OUT',2:'GND',3:'GND',4:'MIC_VDD'},'MIC',
        'Project footprint from ZTS p6/p7 mechanical drawings; 1=OUT,4=VDD. Top acoustic port; no bottom PCB acoustic hole.',names={1:'OUT',2:'GND',3:'GND',4:'VDD'})
connector={1:'GND',2:'3V3_AUDIO',3:'GND',4:'AUDIO_MCLK',5:'GND',6:'ADC_BCLK',7:'ADC_LRCK',8:'ADC_SDOUT',9:'GND',10:'DAC_BCLK',11:'DAC_LRCK',12:'DAC_SDIN',13:'GND',14:'I2C_SDA',15:'I2C_SCL',16:'MIC_HW_RUN',17:'GND',18:'DAC_OUTP',19:'DAC_OUTN',20:'GND'}
add('J101','C9144','2.54-2*10P','20-way right-angle keyed IDC header','THT 2x10 2.54mm right-angle',connector,'INTERCONNECT',
    'Short keyed shrouded header. Body33.02x9mm; right-angle total projection13.9mm. Manufacturer drawing marks pin1 only: native numbering/orientation must be checked. Straight keyed20-way cable<=50mm, continuity1-to-1. Pins18/19 are AFTER1uF coupling. Replaces oversized C9039.')

# Address straps; only one I2C pull-up pair belongs on main board.
passive('R10K','ADC_AD0','GND','ADC','AD0=0; 7-bit address0x40')
passive('R10K','ADC_AD1','GND','ADC','AD1=0')
passive('R10K','DAC_CE','GND','DAC','CE=0; 7-bit address0x18')
passive('R51','ADC_SDOUT_RAW','ADC_SDOUT','ADC','Series termination next to U101 pin11; do not add a second main-board series resistor.')
passive('R10K','MIC_HW_RUN','GND','MUTE','One default-mute pull-down. With main-board 1k RUN series resistor, VIH about3.0V. GPIO6 is a 47k isolated sense input, never an authority.')
# Direct rail capacitance audio board:4.5uF; switched microphone rail:1.2uF.
for label,key in [('U101.6','C100N'),('U101.7','C100N'),('U101.22','C1U'),('U101.23','C1U')]:
    passive(key,'3V3_AUDIO','GND','ADC','Local bypass '+label)
for label,key in [('U102.3','C100N'),('U102.4','C100N'),('U102.11','C1U')]:
    passive(key,'3V3_AUDIO','GND','DAC','Local bypass '+label)
passive('C1U','3V3_AUDIO','GND','MUTE','TPS22919 input bypass; away from microphones')
passive('C100N','3V3_AUDIO','GND','MUTE','TS5A23157 V+ bypass')
passive('C1U','MIC_VDD','GND','MUTE','TPS22919 output bypass; away from microphones')
for n in [1,2]:
    passive('C100NC0G','MIC_VDD','GND','MIC',f'MIC10{n} local bypass, Class1 C0G near microphone; 1206 footprint')
    passive('R100',f'MIC{n}_OUT',f'MIC{n}_SWITCH_NO','MIC','Small series resistor at analog switch; not a guarantee against arbitrary overvoltage')
    passive('R100K',f'MIC{n}_OUT','GND','MIC','Output bleed; check microphone loading and power-transition behavior on hardware')
    passive('C1U',f'MIC{n}_CLAMPED',f'ADC_MIC{n}P','MIC','AC coupling at ADC end, away from microphones')
    passive('C1U','GND',f'ADC_MIC{n}N','MIC','Pseudo-differential AC return; capacitor required, do not short ADC bias to ground')
for net in ['ADC_REFP12','ADC_REFQ12','ADC_MICBIAS12','ADC_REFQM','ADC_MICBIAS34','ADC_REFP34','ADC_REFQ34']:
    passive('C1U',net,'GND','ADC','Korvo p4 reference/bias decoupling; not an external microphone power source')
for net in ['ADC_MIC4P','ADC_MIC4N']:
    passive('C1U',net,'GND','ADC','Unused analog channel AC-grounded; keep fourth DMA slot and discard samples')
for net in ['DAC_DACVREF','DAC_ADCVREF','DAC_VMID']:
    passive('C1U',net,'GND','DAC','Korvo p4 reference decoupling')

# Differential AEC network: reproduce populated Korvo default DAC reference.
for side,out in [('P','DAC_OUTP'),('N','DAC_OUTN')]:
    passive('C1U',f'DAC_RAW_{side}',f'DAC_COUPLED_{side}','DAC','Korvo C76/C75. Main-board PAM input has additional coupling; include both in high-pass calculation.')
    passive('R0',f'DAC_COUPLED_{side}',out,'DAC','Korvo R123/R121')
    passive('R0',out,f'AEC_{side}_IN','AEC','Korvo DAC source-select R131/R144. PA/Class-D feedback alternative intentionally absent.')
    passive('R2K2',f'AEC_{side}_IN',f'AEC_{side}0','AEC','Korvo R133/R141')
    passive('C470N',f'AEC_{side}0',f'AEC_{side}0A','AEC','Korvo C93/C102')
    passive('R10K',f'AEC_{side}0A',f'AEC_{side}1','AEC','Korvo R134/R142')
    passive('R20K',f'AEC_{side}1',f'AEC_{side}2','AEC','Korvo R135/R145')
    passive('R0',f'AEC_{side}2',f'AEC_{side}3','AEC','Korvo R136/R143')
    passive('C220N',f'AEC_{side}3',f'AEC_{side}_ADC','AEC','Korvo C94/C103')
    passive('C1U',f'AEC_{side}_ADC',f'ADC_MIC3{side}','AEC','Korvo C35/C34 ADC input coupling')
passive('C10N','AEC_P0','AEC_N0','AEC','Korvo C95: bridge across differential pair, NOT two capacitors to ground')
passive('C2N2','AEC_P1','AEC_N1','AEC','Korvo C96: differential bridge')
passive('R4K3','AEC_P2','AEC_N2','AEC','Korvo R137: differential attenuation shunt, NOT grounded')
passive('C100P','AEC_P3','AEC_N3','AEC','Korvo C98: differential bridge; optional R1383.3k intentionally absent as reference DNP')

gpio={'AUDIO_MCLK':16,'I2C_SDA':17,'I2C_SCL':18,'ADC_BCLK':11,'ADC_LRCK':12,'ADC_SDOUT':10,'DAC_BCLK':9,'DAC_LRCK':14,'DAC_SDIN':8,'PA_ENABLE':48,'MIC_HW_RUN_SENSE':6}
data={
 'schema_version':'1.0','revision':'H1-audio-A','date':'2026-12-05','board':'Audio','units':'SI values shown in component value strings',
 'status':'design_input_not_native_ERC_or_hardware_verified',
 'scope':'Audio PCB complete connection intent; main power/PA/MCU/physical switch are owned by h1-main-design and connected through J101.',
 'components':components,'connector':{'ref':'J101','pins':{str(k):v for k,v in connector.items()},'cable':'keyed straight20conductors <=50mm; verify1->1'},
 'gpio':gpio,
 'clock_contract':{'sample_rate_hz':16000,'mclk_hz':4096000,'mclk_source':'I2S0 RX master GPIO16; always run while DAC active','clock_source':'same ESP-IDF I2S_CLK_SRC_DEFAULT PLL source for both controllers',
  'adc':{'controller':0,'direction':'RX','mcu_role':'master','codec_role':'slave','format':'Philips TDM','data_bits':16,'slot_bits':16,'slots':4,'slot_mask':15,'bclk_hz':1024000,'ws_hz':16000,'ws_width_bclk':32,'bit_shift':True,'left_align':True,'mic_selected':15,'codec_sample_info':{'sample_rate':16000,'bits_per_sample':16,'channel':4,'channel_mask':15,'mclk_multiple':256}},
  'dac':{'controller':1,'direction':'TX','mcu_role':'master','codec_role':'slave','format':'Philips standard I2S','data_bits':16,'slot_bits':16,'slots':2,'bclk_hz':512000,'ws_hz':16000,'ws_width_bclk':16,'mclk_gpio':'I2S_GPIO_UNUSED; physical input comes from I2S0 GPIO16','codec_sample_info':{'sample_rate':16000,'bits_per_sample':16,'channel':2,'channel_mask':3,'mclk_multiple':256},'payload':'duplicate mono PCM into L/R to avoid channel-selection ambiguity','codec_mode':'DAC only; use_mclk=true; master_mode=false; mclk_div=256; no_dac_ref=true; pa_pin=-1 (PA managed explicitly)'},
  'dma_slot_physical_channels':[1,3,2,4],'afe_mmr_indices':[0,2,1],'unused_dma_index':3,'initial_physical_gain_db':{'1':30,'2':30,'3':0,'4':0},
  'lifecycle':'Keep ADC RX channel clocking while muted or playing. Do not close/disable I2S0 just because upload stops. Do not independently change playback sample rate; resample TTS to16k first.',
  'validation':'Source-checked design contract only; no firmware build, logic-analyzer trace or runtime proof in this batch.'},
 'i2c':{'seven_bit_addresses':{'U101':'0x40','U102':'0x18'},'esp_codec_dev_1_6_2_ctrl_if_addr':{'U101':'0x80','U102':'0x30'},'warning':'Native ESP-IDF uses7bit; esp_codec_dev1.6.2 constants/ctrl adapter use8bit form. Do not apply a double shift. Single pullup pair on main to3V3_AUDIO.'},
 'power_capacitance_budget_uF':{'audio_direct_nominal':4.5,'microphone_switched_nominal':1.2,'main_output_nominal':10.1,'total_nominal':15.8,'all_positive_tolerance_10pct_upper_estimate':17.38,'reference_pin_caps_not_direct_output_caps':True,'source':'Main3V3_DIG Buck -> lowDCR ferrite ->3V3_AUDIO; independent audio LDO removed. AON LDO only supplies CC logic.','effective_capacitance_and_filter_validation':'pending actual DCbias/ESR, Buck output stability, ferrite LC damping and radio/audio load-step noise'},
 'independent_checks_required':['complete pin coverage including EP','no NC on power/reference/required clock pins','only one clock driver per net','ADC/DAC BCLK and LRCK different nets','I2C voltage/address/pullup ownership','differential AEC bridge topology','mute truth table with analog pin meanings','same20pin connector map on both boards','digital source supply versus3V3_AUDIO power sequencing','native netlist roundtrip comparison; Undefined pinType is not ERC'],
 'omitted_reference_dnp':['Korvo R132/R140 PA-output AEC source selectors: not present, no Class-D direct path to ADC','Korvo R1383.3k differential shunt: not present, preserve default DNP behavior'],
 'pending':['Native library symbol and footprint matching for all Ccodes, including C2168319 supplier-page URL locale difference','Native schematic/ERC-independent netlist checks and PCB routing','Firmware compile and live ADC/DAC clock timing; single-channel signal injection to confirm DMA order','Physical mute transitions, unpowered/backfeed and residual pickup tests','AEC/ASR latency, clipping/noise, Buck/ferrite supply stability and ripple, thermal and EMC hardware tests'],
 'sources':{'primary_review':'h1-audio-review.md','manifest':'../sources/h1-audio/source-manifest.json','vendor_product_data':'../sources/h1-audio/passives-verified.json'},
}
(ROOT/'requirements/h1-audio-design.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
products=[]
for key,(code,mpn,value,package) in PARTS.items():
    url=f'https://www.lcsc.com/product-detail/{code}.html'
    if code=='C2168319':url='https://www.lcsc.com/es/product-detail/C2168319.html?is_substitute=1&original_product_code=C3849930&original_unit_price=0.2033'
    products.append(dict(key=key,code=code,mpn=mpn,value=value,package=package,url=url,checked_date='2026-12-05',evidence='LCSC product page title/attributes read; no inventory/price/lead-time commitment',stock='unknown'))
(ROOT/'sources/h1-audio/passives-verified.json').write_text(json.dumps(products,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'components':len(components),'populated':sum(not c['dnp'] for c in components),'resistors':counter['R']-101,'capacitors':counter['C']-101},ensure_ascii=False))
