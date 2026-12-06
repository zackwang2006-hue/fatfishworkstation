from pathlib import Path
import json,shutil
ROOT=Path(__file__).resolve().parent;p=ROOT/'evidence/finished-cover-parts-report.json';report=json.loads(p.read_text());rb=json.loads((ROOT/'evidence/exported-parts-readback.json').read_text());hist=ROOT/'evidence/history-stl-roundtrip/finished-cover-parts-before-readback.json'
if not hist.exists():shutil.copy2(p,hist)
report['outputs_before_STL_readback']=report['outputs'];report['outputs']=[]
for r in rb['parts']:
 report['outputs'].append({'name':Path(r['file']).stem,'faces':r['faces'],'volume_mm3':r['volume_mm3'],'connected_components':r['all_boundary_components_after_STL_reload'],'watertight':r['watertight_after_STL_reload'],'sha256':r['sha256']})
report['cover_lip_overlap_mm3']=rb['cover_lip_final_overlap_mm3'];report['final_actual_fork_clearance']=rb['cover_fork_final_overlap_mm3'];report['authoritative_STL_readback']='evidence/exported-parts-readback.json';p.write_text(json.dumps(report,indent=2),encoding='utf-8')
