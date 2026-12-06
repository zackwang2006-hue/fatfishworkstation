"""Combined assembly of current native solid parts and explicitly named envelopes."""
from pathlib import Path
import cadquery as cq,json,hashlib
R=Path(__file__).resolve().parent;assy=cq.Assembly(name='H5_slim_engineering_candidate');items=[];sources=[]
excluded=[]
for rp,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]:
 p=R/rp;d=json.loads(p.read_text());sources.append({'report':rp,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 for part in d['parts']:
  if part.get('role')=='integrated_shell_construction_feature':
   excluded.append(part['name']);continue
  name=part['name'];assert name not in items;items.append(name)
  s=cq.importers.importStep(str(R/folder/(name+'.step'))).val()
  assert s.isValid() and len(s.Solids())==1
  assy.add(s,name=name,color=cq.Color(*part.get('color',[.25,.28,.34])))
out=R/'H5_engineering_assembly.step';assy.save(str(out));reread=cq.importers.importStep(str(out)).val()
rep={'status':'COMBINED_NATIVE_SOLID_ASSEMBLY_WITH_EXPLICIT_ENVELOPES','parts':len(items),'STEP_reread_solids':len(reread.Solids()),'sources':sources,'excluded_integrated_features':excluded,'file':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'limits':['Character and freeform curved cover are inBlender/GLB andSTL, not approximated as a bounding box in thisSTEP.','Front microphone cradles are fused into the closed torso STL and omitted here as separate physical parts.','ENV/REF/MATED/FFC objects are declared space allocations. Do not sum their volumes as actual electronic mass.','See independent review for contact exceptions, fit scope, physical tests and manufacturing gaps.']}
(R/'combined-assembly-report.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rep))
