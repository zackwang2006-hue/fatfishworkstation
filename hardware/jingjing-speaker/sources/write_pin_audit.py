"""Emit reviewable H0 pin evidence/design inputs; this is not an EDA netlist."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / 'requirements' / 'component-pin-audit.json'
def ev(sid, *pages):
    return {'source_id':sid, 'pdf_pages_1_based':list(pages)}
def pins(names):
    return [{'number':str(i+1),'name':name} for i,name in enumerate(names.split('|'))]
def component(ref, mpn, code, package, names, evidence, **extra):
    return dict(ref=ref,mpn=mpn,lcsc_code=code,product_url=f'https://www.lcsc.com/product-detail/{code}.html',package=package,pins=pins(names),evidence=evidence,**extra)

components = [
component('U_MCU','ESP32-S3-WROOM-1-N16R8','C2913202','18 x 25.5 x 3.1 mm PCB antenna module; 40 perimeter pads + GND EP',
 'GND|3V3|EN|GPIO4|GPIO5|GPIO6|GPIO7|GPIO15|GPIO16|GPIO17|GPIO18|GPIO8|GPIO19_USB_D-|GPIO20_USB_D+|GPIO3|GPIO46|GPIO9|GPIO10|GPIO11|GPIO12|GPIO13|GPIO14|GPIO21|GPIO47|GPIO48|GPIO45|GPIO0|GPIO35|GPIO36|GPIO37|GPIO38|GPIO39|GPIO40|GPIO41|GPIO42|RXD0_GPIO44|TXD0_GPIO43|GPIO2|GPIO1|GND|GND_EPAD',
 [ev('esp32-s3-wroom-1-datasheet',3,11,12,13,14,15,16,27)],
 power_domains=[{'pins':['2'],'name':'3V3','operating_V':[3.0,3.6],'design_net':'3V3_DIG'}],
 unavailable_gpios=[35,36,37],strapping_gpios=[0,3,45,46],
 design_note='N16R8 has 16 MB flash and 8 MB Octal PSRAM. GPIO numbers are not module pad numbers. Preserve EN, BOOT, USB and UART recovery.'),
component('U_ADC','ES7210','C365743','QFN-32 4 x 4 mm, pitch 0.4 mm, EP nominal 2.8 x 2.8 mm',
 'AD0|AD1|CDATA|CCLK|MCLK|VDDP|VDDD|GNDD|SCLK|LRCK|SDOUT1_TDMOUT|SDOUT2_TDMIN|INT|DMIC_CLK|MIC1N|MIC1P_DMIC_SDA|REFP12|REFQ12|MIC2P|MIC2N|GNDA|VDDA|VDDM|MICBIAS12|REFQM|MICBIAS34|MIC4N|MIC4P|REFP34|REFQ34|MIC3P_DMIC_SDA|MIC3N|E_GND',
 [ev('es7210-rev22-datasheet',2,4,5,6,7,8,10),ev('korvo-2-v3.1.2-schematic',4)],
 power_domains=[{'pins':['6'],'name':'VDDP_IO','operating_V':[1.6,3.6],'design_net':'3V3_AUDIO'}, {'pins':['7'],'name':'VDDD_core','operating_V':[1.6,3.6],'design_net':'3V3_AUDIO'}, {'pins':['22','23'],'name':'VDDA_VDDM_analog','operating_V':[1.6,3.6],'design_net':'3V3_AUDIO'}],
 i2c_address_7bit='0x40',address_straps={'AD0':'10k to GND','AD1':'10k to GND'},
 power_sequence=['VDDP and VDDD on/off within 10 ms','VDDD on whenever VDDA on','Prefer supplies on, low power via registers, then stop clock','VDDD 3.3 V +/-10% above 24 kHz single-speed or 48 kHz double-speed'],
 design_note='EP number 33 comes from Korvo reference symbol; manufacturer pin table enumerates 1-32. Check land pattern separately. AEC analog input is MIC3P31/MIC3N32, not a microphone supply.'),
component('U_DAC','ES8311','C962342','QFN-20 3 x 3 mm, pitch 0.4 mm, EP nominal 1.7 x 1.7 mm',
 'CCLK|MCLK|PVDD|DVDD|DGND|SCLK_DMIC_SCL|ASDOUT|LRCK|DSDIN|AGND|AVDD|OUTP|OUTN|DACVREF|ADCVREF|VMID|MIC1N|MIC1P_DMIC_SDA|CDATA|CE|GND_EPAD',
 [ev('es8311-rev10-datasheet',6,8,11,30),ev('korvo-2-v3.1.2-schematic',4)],
 power_domains=[{'pins':['3','4'],'name':'PVDD_IO_DVDD_core','operating_V':[1.6,3.6],'design_net':'3V3_AUDIO'}, {'pins':['11'],'name':'AVDD','operating_V':[1.7,3.6],'design_net':'3V3_AUDIO'}],
 i2c_address_7bit='0x18',address_straps={'CE':'10k to GND'},
 design_note='EP number 21 from Korvo symbol. OUTP12/OUTN13 are differential analog output. Disable unused ADC in registers; Korvo ties MIC1P18 and MIC1N17 to ground.'),
component('U_PA','PAM8302AADCR','C112137','SO-8 (LCSC calls SOP-8)',
 'SD_N|NC|IN+|IN-|VO+|VDD|GND|VO-', [ev('pam8302a-datasheet',1,2,3,7,8,9)],
 power_domains=[{'pins':['6'],'name':'VDD','operating_V':[2.0,5.5],'design_net':'5V_SYS_PROTECTED'}],
 status='preferred_PA_replacement',logic={'SD_N_low_max_V':0.4,'SD_N_high_min_V':1.2},
 reference_design={'input_cap_each_F':1e-7,'supply_near_pin_F':[1e-6,1e-5],'gain_dB_typ':23.5,'gain_equation_dB':'20*log10(150000/(10000+R_external))','enable_delay_ms_typ':10},
 output={'load_ohm':4,'supply_V':5,'power_W_at_1pct_THD_min':1.8,'power_W_at_1pct_THD_typ':2.0,'power_W_at_10pct_THD_typ':2.5},
 design_note='Absolute 6.0 V rating is at NO input signal, not operating allowance. No pin-2 bypass capacitor. BTL speaker between pins5/8, neither to ground. Input resistors from NS4150 cannot be reused unchanged.'),
component('MIC_L_MIC_R','ZTS6216','C481302','2.75 x 1.85 x 1.00 mm top-port MEMS; land pattern unresolved',
 'OUT|GND|GND|VDD',[ev('zts6216-datasheet',1,2,3,6,7)],
 power_domains=[{'pins':['4'],'name':'VDD','operating_V':[1.5,3.6],'design_net':'MIC_VDD_SWITCHED'}],
 status='conditional_pending_footprint_review',sensitivity_dBV_per_Pa_typ=-38,SNR_dBA_typ=65,supply_current_uA_typ=120,supply_current_uA_max=150,
 design_note='Korvo mic has opposite pins1/4. ZTS top port must face acoustic hole. Datasheet p7 mentions different model ZTS6117 and PCB sound hole: do not freeze footprint from this text. Manufacturer warns against Class 2 dielectrics near mic.'),
component('U_BUCK','TLV62569DBVR','C141836','DBV SOT-23-5','EN|GND|SW|VIN|FB',[ev('tlv62569-datasheet',3,4)],
 power_domains=[{'pins':['4'],'name':'VIN','operating_V':[2.5,5.5],'design_net':'5V_SYS_PROTECTED'}],
 design_note='2 A buck candidate for 3V3_DIG. DBV5 has no PG pin; do not copy P6 variant symbol. Inductor/feedback/capacitance selection remains H1, not complete power stage.'),
component('U_AUDIO_LDO','LP5907MFX-3.3/NOPB','C80670','DBV SOT-23-5','IN|GND|EN|NC|OUT',[ev('lp5907-datasheet',1,3,4,5,11,12)],
 power_domains=[{'pins':['1'],'name':'IN','operating_V':[2.2,5.5],'design_net':'5V_SYS_PROTECTED'},{'pins':['5'],'name':'OUT','nominal_V':3.3,'maximum_current_A':0.25,'design_net':'3V3_AUDIO'}],
 design_note='Use 5 V input, not 3.3 V input for fixed 3.3 V regulation. Check ceramic effective capacitance and output-discharge/backfeed conditions before shutdown design.'),
component('U_CC','TUSB320LAIRWBR','C132554','RWB X2QFN-12','CC1|CC2|PORT|VBUS_DET|ADDR|INT_N_OUT3|SDA_OUT1|SCL_OUT2|ID|GND|EN_N|VDD',[ev('tusb320lai-datasheet',3,4)],
 status='candidate_not_yet_final_USB_power_path',i2c_address_7bit='0x47',
 design_note='PORT=GND UFP; ADDR=GND I2C0x47; VBUS_DET via external900k to VBUS; no parallel discrete Rd without reference review. Not USB PD, eFuse, OVP or current limiter. Non-failsafe pins may backfeed with VDD off. 3.3 V I2C requires VDD >=3 V.'),
component('REJECTED_PA','NS4150B','C189961','MSOP-8','CTRL|Bypass|INP|INN|VON|VCC|GND|VOP',[ev('ns4150b-datasheet',2,3)],
 status='rejected_for_direct_USB_VBUS',power_domains=[{'pins':['6'],'name':'VCC','operating_V':[3.0,5.0],'absolute_max_V':5.25}],
 design_note='Merchant 5.25 V is not the recommended operating maximum. Retain as rejected evidence, do not populate alongside PAM8302A.')
]

gpio = [
 (16,9,'AUDIO_MCLK','U_ADC.5 and U_DAC.2'),
 (17,10,'I2C_SDA','U_ADC.3, U_DAC.19, optional U_CC.7'),
 (18,11,'I2C_SCL','U_ADC.4, U_DAC.1, optional U_CC.8'),
 (8,12,'I2S_DAC_DATA','U_DAC.9'),(9,17,'I2S_BCLK','U_ADC.9 and U_DAC.6 via option links'),
 (14,22,'I2S_LRCK','U_ADC.10 and U_DAC.8 via option links'),(10,18,'I2S_ADC_DATA','U_ADC.11 via series51ohm reference'),
 (11,19,'RESERVED_ADC_BCLK','unpopulated alternative ADC clock route if split buses required'),
 (12,20,'RESERVED_ADC_LRCK','unpopulated alternative ADC frame route if split buses required'),
 (48,25,'PA_ENABLE','U_PA.1 with pull-down'),(6,6,'MIC_MUTE_STATE','physical switch sense; electrical implementation H1'),
 (4,4,'USER_KEY','user key'),(5,5,'STATUS_LED','LED driver/current limit H1'),
 (19,13,'USB_D-','USB connector via ESD/route design H1'),(20,14,'USB_D+','USB connector via ESD/route design H1'),
 (0,27,'BOOT','download button, retain weak pull-up behavior'),(43,37,'UART0_TX','test pad'),(44,36,'UART0_RX','test pad')
]

# These are Korvo REFERENCE designators/nets, not fabricated final-board designators.
reference_edges = []
def edge(ref, value, a, b, dnp=False):
    reference_edges.append({'reference_designator':ref,'value':value,'endpoints':[a,b],'populate_default':not dnp,'evidence':ev('korvo-2-v3.1.2-schematic',4)})
for row in [
 ('C76','1uF','ES8311.OUTP12','DAC_P_PRE0'),('R123','0ohm','DAC_P_PRE0','DAC_AOUTLP'),
 ('C75','1uF','ES8311.OUTN13','DAC_N_PRE0'),('R121','0ohm','DAC_N_PRE0','DAC_AOUTLN'),
 ('R131','0ohm','DAC_AOUTLP','AEC_P_IN'),('R144','0ohm','DAC_AOUTLN','AEC_N_IN'),
 ('R133','2.2k','AEC_P_IN','AEC_P0'),('R141','2.2k','AEC_N_IN','AEC_N0'),
 ('C95','10nF','AEC_P0','AEC_N0'),('C93','0.47uF','AEC_P0','AEC_P0A'),('C102','0.47uF','AEC_N0','AEC_N0A'),
 ('R134','10k','AEC_P0A','AEC_P1'),('R142','10k','AEC_N0A','AEC_N1'),('C96','2.2nF','AEC_P1','AEC_N1'),
 ('R135','20k','AEC_P1','AEC_P2'),('R145','20k','AEC_N1','AEC_N2'),('R137','4.3k','AEC_P2','AEC_N2'),
 ('R136','0ohm','AEC_P2','AEC_P3'),('R143','0ohm','AEC_N2','AEC_N3'),('C98','100pF','AEC_P3','AEC_N3'),
 ('C94','0.22uF','AEC_P3','ADC_MIC3P'),('C103','0.22uF','AEC_N3','ADC_MIC3N'),
 ('C35','1uF','ADC_MIC3P','ES7210.MIC3P31'),('C34','1uF','ADC_MIC3N','ES7210.MIC3N32')]:
    edge(*row)
edge('R132','0ohm','PA_OUT+','AEC_P_IN',True)
edge('R140','0ohm','PA_OUT-','AEC_N_IN',True)
edge('R138','3.3k','AEC_P3','AEC_N3',True)

audit = {
 'schema_version':1,'date':'2026-12-05','stage':'H0 facts and H1 design inputs',
 'not_a_complete_schematic':True,'not_a_native_eda_netlist':True,'erc_drc_performed':False,'physical_performance_measured':False,
 'source_manifest':'../sources/source-manifest.json','pin_number_convention':'package pad number; MCU GPIO recorded separately; PDF pages 1-based',
 'components':components,
 'gpio_draft':{'status':'proposed_not_frozen','evidence':[ev('korvo-2-v3.1.2-schematic',2,4),ev('esp32-s3-wroom-1-datasheet',11,12,13,14,15,16)],
   'pins':[dict(gpio=g,module_pad=str(p),net=n,connection=c) for g,p,n,c in gpio],
   'differences_from_korvo':['Move LRCK from GPIO45 strap to GPIO14','Reserve independent ADC BCLK11/LRCK12 option until shared TDM/I2S mode proven'],
   'reserved_straps':[3,45,46],'internal_flash_psram_unavailable':[35,36,37]},
 'audio_format':{'status':'H1_GATE_UNRESOLVED','target_sample_rate_Hz':16000,'target_afe_inputs':['MIC1','MIC2','AEC_REF_MIC3'],
   'adc_physical_channels':{'MIC1':['16','15'],'MIC2':['19','20'],'AEC_REF_MIC3':['31','32'],'unused_MIC4':['28','27']},
   'clock_master':'ESP32-S3 draft; codec and ADC slaves','candidate_mclk_Hz':4096000,'candidate_mclk_note':'256*Fs is a candidate only; validate chosen ES7210 register clock divisors and ES8311 mode together',
   'mandatory_checks':['Pin physical channels are not DMA slots','ES7210 TDM I2S example channel order is 1,3,2,4; DSP mode differs','Do not assert 4-slot ADC and ordinary stereo DAC share a compatible BCLK/LRCK until driver framing is audited','No independent unsynchronized clock masters','AFE resampling, channel map and AEC delay require recorded proof'],
   'evidence':[ev('es7210-rev22-datasheet',3,5,6),ev('es8311-rev10-datasheet',8)]},
 'korvo_reference_aec_edges':reference_edges,
 'aec_warning':'Default reference taps pre-PA differential DAC. Does not capture PA clipping/nonlinearity. PA-feedback option DNP; never populate both feeds. C95/C96/C98 and R137/R138 bridge P/N, NOT ground.',
 'open_gates':[
  {'id':'ELEC-H1-01','topic':'Audio clock and DMA slots','done_when':'Pinned driver version + init registers + mode/sample/channel map prove concurrent ADC and DAC compatibility'},
  {'id':'ELEC-H1-02','topic':'Mic land pattern and acoustics','done_when':'Resolve ZTS6216 p7 model mismatch; cross-check pad numbering/top port/coordinates with vendor package drawing before footprint freeze'},
  {'id':'ELEC-H1-03','topic':'USB power input','done_when':'Select USB-C connector, ESD, OVP/current limit/inrush path; current-advertisement policy works before high-power loads enable'},
  {'id':'ELEC-H1-04','topic':'Buck power stage','done_when':'Select inductor, feedback divider and effective capacitors; verify 3V3 tolerance/load transient/layout against TI'},
  {'id':'ELEC-H1-05','topic':'Hardware microphone mute','done_when':'Physical cutoff/clamp plus LED/sense cannot be bypassed by firmware; no MIC OUT/ADC/I2C backfeed under every power state'},
  {'id':'ELEC-H1-06','topic':'Native EDA and packaging','done_when':'Editable symbol+footprints reviewed pad by pad; native schematic and PCB; ERC/DRC reports plus any waivers retained; no unmeasured performance claim'}
 ]
}
OUT.parent.mkdir(parents=True,exist_ok=True)
OUT.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(OUT)
