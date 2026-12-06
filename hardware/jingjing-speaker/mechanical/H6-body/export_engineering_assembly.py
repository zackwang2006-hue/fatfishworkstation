"""Combined assembly of current native solid parts and explicitly named envelopes."""
from pathlib import Path
import cadquery as cq,json,hashlib,shutil
R=Path(__file__).resolve().parent;assy=cq.Assembly(name='H6_slim_engineering_candidate');items=[];sources=[]
excluded=[]
report_sources=[('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware'),('neck-hardware-report.json','neck-hardware'),('arm-hardware-report.json','arm-hardware'),('hair-hardware-report.json','hair-hardware')]
# Require the final arm/hair locks explicitly; never silently export a stale
# partial assembly while a newly introduced physical joint is missing.
for rp,folder in report_sources:
 assert (R/rp).is_file(),f'Missing final hardware inventory: {rp}'
for rp,folder in report_sources:
 p=R/rp;d=json.loads(p.read_text());sources.append({'report':rp,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 for part in d['parts']:
  if part.get('role')=='integrated_shell_construction_feature':
   excluded.append(part['name']);continue
  name=part['name'];assert name not in items;items.append(name)
  s=cq.importers.importStep(str(R/folder/(name+'.step'))).val()
  assert s.isValid() and len(s.Solids())==1
  assy.add(s,name=name,color=cq.Color(*part.get('color',[.25,.28,.34])))
out=R/'H6_engineering_assembly.step'
if out.exists():
 h=R/'history'/('engineering-assembly-'+hashlib.sha256(out.read_bytes()).hexdigest()[:12]);h.mkdir(parents=True,exist_ok=True)
 if not(h/out.name).exists():shutil.copy2(out,h/out.name)
 rp=R/'combined-assembly-report.json'
 if rp.exists()and not(h/rp.name).exists():shutil.copy2(rp,h/rp.name)
assy.save(str(out));reread=cq.importers.importStep(str(out)).val()
rep={'status':'COMBINED_NATIVE_SOLID_ASSEMBLY_WITH_EXPLICIT_ENVELOPES','parts':len(items),'STEP_reread_solids':len(reread.Solids()),'sources':sources,'excluded_integrated_features':excluded,'file':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'limits':['Character and freeform curved cover are inBlender/GLB andSTL, not approximated as a bounding box in thisSTEP.','Front microphone cradles are fused into the closed torso STL and omitted here as separate physical parts.','ENV/REF/MATED/FFC objects are declared space allocations. Do not sum their volumes as actual electronic mass.','See independent review for contact exceptions, fit scope, physical tests and manufacturing gaps.','Front hair magnet bodies are supplied by the final skin manifest/scene alongside the freeform printed parts; they are not duplicated as native STEP solids in this engineering-only assembly.']}
(R/'combined-assembly-report.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rep))
