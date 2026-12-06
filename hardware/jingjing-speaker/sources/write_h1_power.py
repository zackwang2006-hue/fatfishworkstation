from pathlib import Path
import json, math, hashlib, datetime
ROOT=Path(__file__).resolve().parent.parent
parts=[]
def add(ref,code,mpn,value,package,pins,group,nc=(),dnp=False,note='',**extra):
    x=dict(ref=ref,code=code,mpn=mpn,value=value,package=package,pins={str(k):v for k,v in pins.items()},nc_pins=[str(i) for i in nc],group=group,page='Main',dnp=dnp,note=note)
    if code:x['source_url']='https://www.lcsc.com/product-detail/'+code+'.html'
    x.update(extra);parts.append(x);return x
passives={x['key']:x for x in json.loads((ROOT/'sources/h1-audio/passives-verified.json').read_text(encoding='utf8'))}
for key,code,mpn,value,pkg in [
 ('R1K','C21190','0603WAF1001T5E','1k 1%','0603'),('R22','C23345','0603WAF220JT5E','22R 1%','0603'),('R47K','C25819','0603WAF4702T5E','47k 1%','0603'),('R22K','C31850','0603WAF2202T5E','22k 1%','0603'),
 ('R330K','C23137','0603WAF3303T5E','330k 1%','0603'),('R120K','C25808','0603WAF1203T5E','120k 1%','0603'),('R150K','C22807','0603WAF1503T5E','150k 1%','0603'),('R24K9','C25962','0603WAF2492T5E','24.9k 1%','0603'),('R900K','C407504','0603WAF9003T5E','900k 1%','0603'),
 ('R1K65','C22845','0603WAF1651T5E','1.65k 1%','0603'),('R34K8P','C861338','RT0603BRD0734K8L','34.8k 0.1% 25ppm/K','0603'),('R10KP','C95204','RT0603BRD0710KL','10k 0.1% 25ppm/K','0603'),
 ('C4N7','C1621','CL10B472KB8NNNC','4.7nF 50V X7R 10%','0603'),('C6P8','C318672','CL10C6R8CB8NNNC','6.8pF 50V C0G +/-0.25pF','0603'),('C4U7','C86039','GRM21BR71A475KA73L','4.7uF 10V X7R 10%','0805'),('C10U','C86038','GRM21BR71A106KE51L','10uF 10V X7R 10%','0805')]:
    passives[key]=dict(code=code,mpn=mpn,value=value,package=pkg,url='https://www.lcsc.com/product-detail/'+code+'.html',checked_date='2026-12-05',stock='not_verified_for_order')
def p(ref,key,a,b,group,note='',dnp=False):
    v=passives[key];return add(ref,v['code'],v['mpn'],v['value'],v['package'],{1:a,2:b},group,dnp=dnp,note=note)

# USB-C fixed 5 V sink, no PD. Actual native symbol numbering must be mapped to the manufacturer terminal names.
usb={k:'GND' for k in ['A1','A12','B1','B12','S1','S2','S3','S4']}
usb.update({k:'USB_VBUS_RAW' for k in ['A4','A9','B4','B9']})
usb.update(A5='USB_CC1',B5='USB_CC2',A6='USB_DP_CONN',B6='USB_DP_CONN',A7='USB_DM_CONN',B7='USB_DM_CONN')
add('J1','C49261571','HX-TYPE-C 16P 180 LT H13.0','USB-C vertical 16P H13mm','vertical SMT + 4 shell stakes',usb,'USB',nc=['A8','B8'],note='Manufacturer p1 terminal names; S1..S4 denote shell stakes, not verified native pad labels. Map native pin numbers before wiring. No external 5.1k Rd because TUSB320 supplies Rd.',native_pin_mapping_required=True)
add('D1','C7519','USBLC6-2SC6','USB data ESD','SOT-23-6',{1:'USB_DM_CONN',2:'GND',3:'USB_DP_CONN',4:'USB_DP_CONN',5:'5V_SYS',6:'USB_DM_CONN'},'USB',note='Pin5 uses protected 5V_SYS; diode routing with short GND. Not DC overvoltage protection or USB compliance certification.')
for ref,net in [('D2','USB_CC1'),('D3','USB_CC2')]:add(ref,'C19224','PESD5V0S1BA,115','CC ESD bidirectional 5V','SOD-323',{1:net,2:'GND'},'USB',note='Bidirectional polarity interchangeable; no PD.')
add('D4','C84316','SM6T6V8A','VBUS surge TVS 5.8V standoff','SMB',{1:'USB_VBUS_RAW',2:'GND'},'InputProtection',note='1=K and2=A are intended polarity; native library must confirm. 10.5V /13.4V pulse clamp protects 28V-rated eFuse input, NOT 5.5V loads.',native_pin_mapping_required=True)
p('R1','R22','USB_DM_CONN','USB_DM_MCU','USB','Place near U1; differential route 90ohm target after stackup.')
p('R2','R22','USB_DP_CONN','USB_DP_MCU','USB')
p('C1','C100N','USB_VBUS_RAW','GND','InputProtection','50V input bypass; direct connector capacitance kept low.')
add('U6','C3662807','TPS259474ARPWR','Adjustable OVLO circuit-breaker eFuse','VQFN-HR10 RPW 2x2mm',{1:'EFUSE_UVLO',2:'EFUSE_OVLO',4:'GND',5:'USB_VBUS_RAW',6:'5V_SYS',7:'EFUSE_DVDT',8:'GND',9:'EFUSE_ILM'},'InputProtection',nc=[3,10],note='PG unused; PGTH tiedGND. ITIMER open is fastest circuit-breaker response; do not ground. This variant is circuit-breaker, not continuous active current limit. A suffix auto-retry. Pin map TI p5-6.')
p('R3','R24K9','USB_VBUS_RAW','EFUSE_UVLO','InputProtection','Nominal rising UVLO4.188V; falling3.804V.')
p('R4','R10K','EFUSE_UVLO','GND','InputProtection')
p('R5','R34K8P','USB_VBUS_RAW','EFUSE_OVLO','InputProtection','0.1% critical resistor; do not substitute1%.')
p('R6','R10KP','EFUSE_OVLO','EFUSE_OVLO_BOTTOM','InputProtection','Bottom leg10k +22ohm. The22ohm trims worst-case trip below5.5V with temperature/leakage budget.')
p('R7','R22','EFUSE_OVLO_BOTTOM','GND','InputProtection')
p('R8','R1K65','EFUSE_ILM','GND','InputProtection','CC3A-only. 3334/1650=2.0206Atyp; +/-10%IC and1%R ->1.801..2.245A; add100ppm/K60K resistor drift ->~1.79..2.26A. Total OUTload includesAON; upstreamowncurrent<1mAbudget, farbelow3A. Circuit-breaker not currentclamp; actualtransientsunmeasured.')
p('C2','C4N7','EFUSE_DVDT','GND','InputProtection','Nominal slew0.426V/ms (~11.75ms to5V); no ITIMER capacitor.')
p('C3','C1U','5V_SYS','GND','InputProtection')
add('U7','C80670','LP5907MFX-3.3/NOPB','3.3V always-on CC LDO','SOT-23-5',{1:'5V_SYS',2:'GND',3:'5V_SYS',5:'3V3_AON'},'AlwaysOn',nc=[4],note='Independent AON domain avoids deadlock when main buck disabled. TUSB VDD recommended max5.0V, so never directlyVBUS5.25V.')
p('C4','C1U','5V_SYS','GND','AlwaysOn');p('C5','C1U','3V3_AON','GND','AlwaysOn');p('C6','C100N','3V3_AON','GND','AlwaysOn')
add('U4','C132554','TUSB320LAIRWBR','USB-C sink current detection GPIO mode','X2QFN12 RWB 1.6x1.6mm',{1:'USB_CC1',2:'USB_CC2',3:'GND',4:'CC_VBUS_DET',7:'CC_OUT1',8:'CC_OUT2',10:'GND',11:'GND',12:'3V3_AON'},'TypeC',nc=[5,6,9],note='PORTlow=UFP; ADDRfloating=GPIO; EN_Nlowenabled. BothOUT1andOUT2mustbelowfor3A. Defaultand1.5AOFF. No MCU connection to AON outputs. TI p3,p12 Table3;3.5VVDDrequirementfor3AadvertisingisDFPonly, thisboardisUFP.')
p('R9','R900K','USB_VBUS_RAW','CC_VBUS_DET','TypeC','Required900kohm +/-1% series VBUS_DET, TI p9/19.')
p('C7','C100N','3V3_AON','GND','TypeC')
p('R10','R10K','3V3_AON','CC_OUT1','TypeC','OUT1 open-drain pull-up.')
p('R11','R22K','CC_OUT1','Q_ENABLE_BASE','TypeC');p('R12','R100K','Q_ENABLE_BASE','GND','TypeC')
add('Q1','C20526','MMBT3904(RANGE:100-300)','OUT1 enable inhibit','SOT-23',{1:'Q_ENABLE_BASE',2:'GND',3:'SYS_ENABLE'},'TypeC',note='JSCJ p1:1B2E3C. OUT1 high/unattached/default ->Q1on->main disabled. Q2 also inhibits whenOUT2high, requiringbothlow.')
p('R13','R10K','3V3_AON','SYS_ENABLE','TypeC');p('R14','R100K','SYS_ENABLE','GND','TypeC');p('C8','C100N','SYS_ENABLE','GND','TypeC','RC holds initial enable low while Q1 establishes state; verify startup waveform.')
p('R15','R2K2','3V3_AON','LOW_POWER_LED_A','TypeC')
add('LED1','C2296','KT-0805Y','Insufficient USB supply yellow LED','0805',{1:'LOW_POWER_LED_A',2:'SYS_ENABLE'},'TypeC',note='Manufacturer p2 drawing visually inspected:1ANODE+,2CATHODE-. Confirm native pin polarity before importing. Lights only when main disabled with5Vpresent. No MCU required.',native_pin_mapping_required=True)

add('U2','C141836','TLV62569DBVR','3.3V synchronous buck','SOT-23-5',{1:'SYS_ENABLE',2:'GND',3:'BUCK_SW',4:'5V_SYS',5:'BUCK_FB'},'Buck',note='TI p3 pad map; p8-9 reference2.2uH4.7uF10uF. U3 deliberately absent: removed independent audio LDO to avoid differential rail shutdown/backfeed.')
add('L1','C3039735','XAL4020-222ME','2.2uH shielded inductor','4x4mm',{1:'BUCK_SW',2:'3V3_DIG'},'Buck',note='Coilcraft reference part named in TI TLV62569 Table2. Verify native package land pattern and transient current.')
p('C9','C4U7','5V_SYS','GND','Buck');p('C10','C100N','5V_SYS','GND','Buck')
for ref in ['C11','C12']:p(ref,'C10U','3V3_DIG','GND','Buck','Check effective capacitance vs DC bias; total directly visible output includingMCU10uF is30uF.')
p('R16','R330K','3V3_DIG','BUCK_FB_TOP_MID','Buck');p('R17','R120K','BUCK_FB_TOP_MID','BUCK_FB','Buck');p('R18','R100K','BUCK_FB','GND','Buck','0.6*(1+(330k+120k)/100k)=3.3V nominal; low-currentaccuracy per datasheet, not exact3.300V.')
p('C13','C6P8','3V3_DIG','BUCK_FB','Buck','TI optional feedforward6.8pF for100k lower divider; DNP until stability verification.',True)
add('FB1','C79382','BLM21PG121SN1D','120ohm@100MHz 3A DCRmax0.03ohm','0805',{1:'3V3_DIG',2:'3V3_AUDIO'},'AudioPower',note='Common DC domain; no independent regulator/discharge. At100mA drop<=3mV / loss0.3mW using initial DCR rating; lifetime posttest DCR can be higher. Validate bead/cap ringing and power-down against0.3V I/O-over-rail limit.')
p('C14','C10U','3V3_AUDIO','GND','AudioPower');p('C15','C100N','3V3_AUDIO','GND','AudioPower')
p('R19','R0','3V3_DIG','3V3_AUDIO','AudioPower','Alternative to FB1 only, never both populated. Use if bead resonances/noise worse.',True)

mcu={1:'GND',2:'3V3_DIG',3:'MCU_EN',4:'USER_KEY_N',6:'MIC_MUTE_SENSE',9:'MCU_MCLK',10:'I2C_SDA',11:'I2C_SCL',12:'MCU_DAC_SDIN',13:'USB_DM_MCU',14:'USB_DP_MCU',16:'STRAP_GPIO46',17:'MCU_DAC_BCLK',18:'ADC_SDOUT',19:'MCU_ADC_BCLK',20:'MCU_ADC_LRCK',22:'MCU_DAC_LRCK',25:'MCU_PA_ENABLE',26:'STRAP_GPIO45',27:'BOOT_N',36:'UART_RX',37:'UART_TX',40:'GND',41:'GND'}
add('U1','C2913202','ESP32-S3-WROOM-1-N16R8','ESP32-S3 16MBflash8MBPSRAM','18x25.5mm PCB antenna module',mcu,'MCU',nc=[n for n in range(1,42) if n not in mcu],note='GPIO35/36/37 unavailable with octalPSRAM; GPIO3leftNC bootstrapdefault. GPIO0boot externalpullup;GPIO45/46pulldowns. GPIO4userkey,6muteread,48PA. UnusedGPIO5/7/15/21/47 etc reserved,not wired. Moduleantenna copper/component keepout per manufacturer.')
p('C17','C10U','3V3_DIG','GND','MCU');p('C18','C100N','3V3_DIG','GND','MCU')
p('R21','R10K','3V3_DIG','MCU_EN','MCU');p('C19','C1U','MCU_EN','GND','MCU','10ms RC startup; brownout enabled in firmware; not precision reset supervisor.')
p('R22','R10K','3V3_DIG','BOOT_N','MCU');p('R23','R10K','STRAP_GPIO45','GND','MCU');p('R24','R10K','STRAP_GPIO46','GND','MCU');p('R25','R10K','3V3_DIG','USER_KEY_N','MCU');p('C20','C100N','USER_KEY_N','GND','MCU')
for ref,net in [('SW1','MCU_EN'),('SW2','BOOT_N'),('SW3','USER_KEY_N')]:add(ref,'C318884','TS-1187A-B-A-B','Normally-open tactile button','SMD4pad',{ 'A':net,'B':net,'C':'GND','D':'GND'},'MCU',note='Manufacturer drawing names A/B same contact, C/D same contact. Explicit native numeric-pad mapping required; never assign guessed1/2/3/4.',native_pin_mapping_required=True)
for ref,a,b in [('R26','MCU_MCLK','AUDIO_MCLK'),('R27','MCU_ADC_BCLK','ADC_BCLK'),('R28','MCU_ADC_LRCK','ADC_LRCK'),('R29','MCU_DAC_BCLK','DAC_BCLK'),('R30','MCU_DAC_LRCK','DAC_LRCK'),('R31','MCU_DAC_SDIN','DAC_SDIN')]:p(ref,'R51',a,b,'AudioInterface','Source termination near MCU. ADC_SDOUT source termination is on Audio board; do not duplicate.')
add('SW4','C2939725','SS-12D07VG3','Physical microphone privacy SPDT','THT3pin2mm',{1:'MIC_RUN_FEED',2:'MIC_HW_RUN',3:'GND'},'Privacy',note='Manufacturer SHORTING make-before-break, so1k resistor mandatory on3V3throw. Pin2intended centerCOM; native geometry/terminal mapping must be confirmed. 1and3swappable only if run/mute silkscreen corrected.',native_pin_mapping_required=True)
p('R32','R1K','3V3_AUDIO','MIC_RUN_FEED','Privacy','Limits make-before-break transition3.3mA. Audio10k pulldown yieldsRUN~3.0V; TI VIHmet.')
p('R33','R47K','MIC_HW_RUN','MIC_MUTE_SENSE','Privacy','MCU read-only;47k prevents firmware output overriding hard switch. Common3.3V DCdomain; no AONbackfeed.')
pinseq=['GND','3V3_AUDIO','GND','AUDIO_MCLK','GND','ADC_BCLK','ADC_LRCK','ADC_SDOUT','GND','DAC_BCLK','DAC_LRCK','DAC_SDIN','GND','I2C_SDA','I2C_SCL','MIC_HW_RUN','GND','DAC_OUTP','DAC_OUTN','GND']
add('J2','C9144','2.54-2*10P弯简牛','Keyed20pinIDC Audio interface','2x10 rightangleTHT2.54mm',dict(enumerate(pinseq,1)),'AudioInterface',note='33.02x9mm body;1-to-1 keyed20wirecable<=50mm. Root must verify native pin1/odd/even orientation vs source triangle and mating cable. J101 identical logic. Never route classD speaker over this cable.')

add('U5','C112137','PAM8302AADCR','Mono analog-input classD2Wclean target','SOP-8',{1:'PA_SD_N',3:'PA_INP',4:'PA_INN',5:'SPK_P_RAW',6:'5V_SYS',7:'GND',8:'SPK_N_RAW'},'PowerAmplifier',nc=[2],note='5.5Vrecommended6Vabsolute. 5V4ohm1%THD1.8Wminimum2Wtyp;2.5Wspecifiedat10%THD. Both outputs are driven BTL; neither ground.')
p('R34','R1K','MCU_PA_ENABLE','PA_SD_N','PowerAmplifier');p('R35','R10K','PA_SD_N','GND','PowerAmplifier','Hard default shutdown during MCU reset/unpowered. Firmware: hold low until validDACclock/data and10ms settling, then controlled ramp; reverse order to shut down.')
p('C21','C100N','DAC_OUTP','PA_COUPLED_P','PowerAmplifier');p('C22','C100N','DAC_OUTN','PA_COUPLED_N','PowerAmplifier')
p('R36','R150K','PA_COUPLED_P','PA_INP','PowerAmplifier','External150k plusinternal10k:gain150/160=0.9375(-0.56dB). DACdifferential1.8Vrmsassumption->1.6875Vrmsoutput/~0.712W4ohm, leaving headroom for low5V_SYS approachingUVLO. Includes already1uF seriescaps onAudio board;effectiveeacharm~90.9nF;approxper-armfc10.94Hz. Firmwareinitialtotalamplitudecap-3dBFSand150HzspeechHP. PAinternalgainandDACfullscalehaveunguaranteedtolerances;verifybeforeincreasing.')
p('R37','R150K','PA_COUPLED_N','PA_INN','PowerAmplifier','Matchedgainleg; no17.5dBfullscaleconfiguration. Default does not claim2Woutput; loweringto100krequiresvoltage/clippingtestandBOMrevision.')
p('C23','C1U','5V_SYS','GND','PowerAmplifier');p('C24','C10U','5V_SYS','GND','PowerAmplifier')
p('R38','R0','SPK_P_RAW','SPK_P','PowerAmplifier','UNI-ROYAL p4:0603jumper1Arated/2Aoverload/<50mohm. At2W4ohm0.707Arms,loss<25mW. Each speaker lead must be short/twisted; EMI bead substitution only after validation.')
p('R39','R0','SPK_N_RAW','SPK_N','PowerAmplifier','Same1AratingasR38. Do not add outputtoGND capacitors arbitrarily; evaluate EMI with actualwirelength.')
add('J3','C131337','B2B-PH-K-S(LF)(SN)','Speaker connector2mm2pin','JSTPH verticalTHT',{1:'SPK_P',2:'SPK_N'},'PowerAmplifier',note='JSTPH2A withAWG24. MatePHR-2 +SPH-002T-P0.5S; verify housing/pin1; do not attach grounded scopeclip tospeakeroutputs.')
p('R40','R2K2','3V3_AUDIO','I2C_SDA','AudioInterface','OnlyboardlevelI2Cpullup pair. At100pFestimatedt_r~0.8473RC=186ns;400kHzrequires<300ns andactualbusC<~161pF. CheckcodecIOLandwaveforms.')
p('R41','R2K2','3V3_AUDIO','I2C_SCL','AudioInterface','Audio board intentionally has no duplicatedpullups. Low-levelsink~1.5mA.')
p('R42','R10K','3V3_AON','CC_OUT2','TypeC','OUT2 independentopen-drainpullup; mustnotonlyuseOUT2becauseDefaultattachedalsohasOUT2low.')
p('R43','R22K','CC_OUT2','Q_ENABLE2_BASE','TypeC');p('R44','R100K','Q_ENABLE2_BASE','GND','TypeC')
add('Q2','C20526','MMBT3904(RANGE:100-300)','OUT2 enable inhibit','SOT-23',{1:'Q_ENABLE2_BASE',2:'GND',3:'SYS_ENABLE'},'TypeC',note='CollectorparallelQ1. EitherOUThigh->SYS_ENABLElow; onlybothOUTslow=3Aallowmainstartup.')

doc=dict(schema_version='1.0',revision='H1-power-interface-A-frozen',date='2026-12-05',board='Main',status='frozen_design_input_not_native_ERC_or_hardware_verified',scope='Main electrical intent; audio in h1-audio-design.json; native pin aliases must be reviewed before wire generation',components=parts,
 omitted_refs={'U3':'Independent audio LP5907 removed; FB1 supplies same3.3V DCdomain. U7 is always-on LDO.'},
 interface={'J2':dict(enumerate(pinseq,1)),'cable':'keyedIDC20conductor1-to-1, redstripepin1,<=50mm; orientation/clearance/nativefootprint audit pending'},
 gpio={'4':'USER_KEY_N','6':'MIC_MUTE_SENSE(read-only)','8':'DAC_SDIN','9':'DAC_BCLK','10':'ADC_SDOUT','11':'ADC_BCLK','12':'ADC_LRCK','14':'DAC_LRCK','16':'AUDIO_MCLK','17':'I2C_SDA','18':'I2C_SCL','19':'USB_D-','20':'USB_D+','43':'UART_TX','44':'UART_RX','48':'PA_ENABLE'},
 firmware_output_limits={'initial_total_DAC_PCM_gain_max_dB':-3,'initial_speech_highpass_Hz':150,'not_a_measured_audio_setting':True,'release_condition':'VerifyES8311fullscalevoltage/PAclipping/speakerSPL/eFusepeakbeforeincreasing.'},
 external_items=[dict(ref='SPK1',code='C50387224',mpn='XHXDZ40MM-4Ω3W-TFHM',value='4ohm3Wnominalspeaker',dimensions_mm={'diameter':40,'diameter_tolerance':0.2,'depth':6.3,'depth_tolerance':0.2,'magnet_diameter':16.3},pins={'P':'SPK_P','N':'SPK_N'},source_url='https://www.lcsc.com/product-detail/C50387224.html',note='Originalp6mechanical drawing visually inspected. NoenclosureTSparametersavailable;2Wcleanoutputtargetrequiresactualacoustictest.'),dict(ref='CAB1',mpn='20-way IDC female-female 2.54mm pitch keyed, custom<=50mm',code=None,note='Procurement/terminal exactPN pending; logical straight-through pin1-to1 documented, not an approved ready cable SKU.')],
 testpoints=[{'name':n,'net':n} for n in ['USB_VBUS_RAW','5V_SYS','3V3_AON','CC_OUT1','CC_OUT2','SYS_ENABLE','3V3_DIG','3V3_AUDIO','GND','UART_TX','UART_RX','BOOT_N','MCU_EN','PA_SD_N']],
 truth_table=[{'OUT1':'H','OUT2':'H','advertisement':'unattachedDefault','main_buck':'OFF','insufficient_power_LED':'ON'},{'OUT1':'H','OUT2':'L','advertisement':'attachedDefault','main_buck':'OFF','insufficient_power_LED':'ON'},{'OUT1':'L','OUT2':'H','advertisement':'1.5A','main_buck':'OFF','insufficient_power_LED':'ON'},{'OUT1':'L','OUT2':'L','advertisement':'3A','main_buck':'ON','insufficient_power_LED':'OFF'}],
 supply_requirement='USB-C5VsourcewithCC3Aadvertisement; nominal5V3Aadapter. NoPDnegotiation. Default/1.5AonlyAONindicatorandmainOFF.',
 source_manifests=['../sources/source-manifest.json','../sources/h1-source-manifest.json'],
 not_manufacturing_release=True,unmeasured=['allactualpower/thermal/audio/USBESD/currenttransients','buck-bead-capstabilityandpowerdownI/Ooverrail','CCstartupglitchandTUSBattach/detachcurrentresponse','nativeERC/DRC/footprintgeometry','speakerSPL/AEC/voiceperformance'])
assert len({p['ref'] for p in parts})==len(parts)
for x in parts:
    assert not(set(x['pins'])&set(x['nc_pins'])),x['ref']
    assert all(x[k] is not None for k in ['ref','mpn','pins','group','page','dnp','note'])
    x['inventory_status']='catalog_identity_verified; order-time_stock_not_committed'
(ROOT/'requirements/h1-power-interface.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
(ROOT/'sources/h1-main-passives-verified.json').write_text(json.dumps(passives,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('wrote',len(parts),'components; unique refs; no connected/NC overlap')
