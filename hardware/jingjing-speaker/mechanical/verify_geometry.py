"""Check real STEP solids and key integration clearances; does not replace DFM/testing."""
from pathlib import Path
import json
import cadquery as cq

HERE=Path(__file__).resolve().parent
OUT=HERE/'output'
P=json.loads((HERE/'parameters.json').read_text(encoding='utf-8'))
names=['01_skirt_front','02_skirt_rear_service_shell','05_sealed_speaker_rear_chamber','REF_main_pcb_65x55','REF_dual_mic_audio_pcb','REF_speaker_40mm_envelope']
parts={n:cq.importers.importStep(str(OUT/(n+'.step'))).val() for n in names}
pairs=[('01_skirt_front','REF_main_pcb_65x55'),('02_skirt_rear_service_shell','REF_main_pcb_65x55'),('01_skirt_front','REF_dual_mic_audio_pcb'),('02_skirt_rear_service_shell','REF_dual_mic_audio_pcb'),('05_sealed_speaker_rear_chamber','REF_main_pcb_65x55'),('05_sealed_speaker_rear_chamber','REF_dual_mic_audio_pcb'),('05_sealed_speaker_rear_chamber','REF_speaker_40mm_envelope')]
checks=[]
shell_presence=[]
for name in ['01_skirt_front','02_skirt_rear_service_shell']:
    bb=parts[name].BoundingBox(); volume=parts[name].Volume()
    shell_presence.append({'part':name,'volume_mm3':round(volume,3),'extents_mm':[round(bb.xlen,3),round(bb.ylen,3),round(bb.zlen,3)],'pass_body_present':volume>10000 and bb.xlen>115 and bb.zlen>110})
for a,b in pairs:
    vol=abs(parts[a].intersect(parts[b]).Volume())
    checks.append({'a':a,'b':b,'intersection_volume_mm3':round(vol,6),'pass_no_interference':vol<0.05})
o=P['main_pcb']['local_origin_world']; c=P['main_pcb']['component_clearance_front']
component=cq.Workplane('XY').box(65,c,55).val().translate((0,o[1]-c/2,o[2]+27.5))
vol=abs(component.intersect(parts['05_sealed_speaker_rear_chamber']).Volume())
checks.append({'a':'main_pcb_front_10mm_component_envelope','b':'05_sealed_speaker_rear_chamber','intersection_volume_mm3':round(vol,6),'pass_no_interference':vol<0.05})
report={'status':'PRELIMINARY_UNPRINTED','method':'BRep intersection and minimum structural extents of exported and reimported STEP parts','shell_presence':shell_presence,'both_shells_present':all(s['pass_body_present'] for s in shell_presence),'checks':checks,'all_checked_pairs_clear':all(c['pass_no_interference'] for c in checks),'limitations':['Fasteners, audio-board bracket, wiring bends, gasket compression and real component packages not checked','Character decorative part attachments are not manufacturing-frozen','Acoustic, RF, thermal, power and physical assembly tests not run']}
(OUT/'interface_clearance_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
