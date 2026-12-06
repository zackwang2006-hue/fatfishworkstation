"""Final named review candidate; historical I1/I2 files remain untouched."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
code=(ROOT/'finalize_delivery.py').read_text(encoding='utf-8')
code=code.replace("OUT=ROOT/'output-final';PRE=ROOT/'preview-final';EVI=ROOT/'evidence-final'","OUT=ROOT/'output-delivery';PRE=ROOT/'preview-delivery';EVI=ROOT/'evidence-delivery'")
code=code.replace('SKIN_rear_transition_adapter_USB_open.stl','SKIN_transition_I3_main_component.stl')
code=code.replace("render('H3I_rear_threequarter',155)","render('H3I_I3_rear',155)")
code=code.replace("render('H3I_front_threequarter',28)","render('H3I_I3_front',28)")
code=code.replace("render('H3I_side',90)\n",'')
code=code.replace("render('H3I_internal_front',-28,internal=True,elevation=.4)","render('H3I_I3_internal',-28,internal=True,elevation=.4)")
code=code.replace("render('H3I_rear_service_detail',180,target=(0,.035,.133),field=.145,elevation=0,res=(900,1100))\n",'')
code=code.replace("render('H3I_USB_access_from_below',160,target=(.01,.025,.08),field=.115,elevation=-.38,res=(900,750))\n",'')
code=code.replace('Jingjing_H3I_I2_integrated_candidate','Jingjing_H3I_I3_review_candidate')
code=code.replace('H3I_I2_INTEGRATED_RESEARCH_CANDIDATE_NOT_PRINTABLE_OR_AESTHETIC_RELEASE','H3I_I3_REVIEW_CANDIDATE_BOTTOM_SKIN_JOIN_OPEN_NOT_PRINTABLE')
code=code.replace("'delivery-export.json'","'I3-delivery-export.json'")
code=code.replace("'The closed transition adapter is not welded to the open original cloth/body skin; not a final printable housing.'","'Only the largest cleared adapter component remains.14 unsecured fragments totalling67.25mm3 are archived. Bottom/source-skin interface remains open; not a complete printable housing.'")
code=code.replace('FINAL_SKIN_FILES_READY','I3_FINAL_REVIEW_FILES_READY')
exec(compile(code,str(ROOT/'finalize_delivery.py'),'exec'))
