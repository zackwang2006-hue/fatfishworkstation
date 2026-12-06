"""STL round-trip topology cleanup and real frozen-fork clearance, retaining evidence."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib,shutil
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output';H=ROOT/'evidence/history-stl-roundtrip';H.mkdir(exist_ok=True)
rows=[]
def clean(path,label):
 original=trimesh.load_mesh(path,process=True);parts=original.split(only_watertight=False);keepers=[p for p in parts if p.is_watertight and p.volume>1e-5];others=[p for p in parts if p not in keepers];assert len(keepers)==1
 assert all(abs(p.volume)<1e-5 for p in others),[(p.volume,p.is_watertight) for p in others]
 for index,p in enumerate(others):p.export(H/f'{label}_zero_residue_{index:03d}.stl')
 keepers[0].export(path);loaded=trimesh.load_mesh(path,process=True);allparts=loaded.split(only_watertight=False);assert loaded.is_watertight and loaded.is_winding_consistent and len(allparts)==1
 return {'removed_zero_volume_boundary_fragments':len(others),'removed_faces':sum(len(p.faces) for p in others),'watertight_after_STL_reload':True,'all_boundary_components_after_STL_reload':len(allparts),'faces':len(loaded.faces),'volume_mm3':float(loaded.volume)}
cp=OUT/'SKIN_H4_curved_perforated_cover_with_duct.stl';lp=OUT/'SKIN_H4_fixed_curved_lip_with_seats.stl'
for p in [cp,lp]:
 if not (H/p.name).exists():shutil.copy2(p,H/p.name)
lr=clean(lp,'lip');cover=trimesh.load_mesh(cp);forkp=ROOT.parent/'support/output/S4_05_hidden_upper_fork.stl';fork=trimesh.load_mesh(forkp);before=trimesh.boolean.intersection([cover,fork],engine='manifold');cover=trimesh.boolean.difference([cover,fork],engine='manifold');cover.export(cp);cr=clean(cp,'cover')
cover=trimesh.load_mesh(cp);lip=trimesh.load_mesh(lp);a=trimesh.boolean.intersection([cover,lip],engine='manifold');b=trimesh.boolean.intersection([cover,fork],engine='manifold')
for p,r in [(cp,cr),(lp,lr)]:r.update({'file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()});rows.append(r)
rep={'status':'PASS_STL_TOPOLOGY_ROUNDTRIP_AND_NAMED_NOMINAL_CLEARANCES_ONLY','parts':rows,'fork_sha256':hashlib.sha256(forkp.read_bytes()).hexdigest(),'actual_cover_fork_removed_mm3':float(before.volume) if len(before.faces) else 0.,'cover_fork_final_overlap_mm3':float(b.volume) if len(b.faces) else 0.,'cover_lip_final_overlap_mm3':float(a.volume) if len(a.faces) else 0.,'limits':['No tolerance clearance implied by nominal subtraction.','All complex external/body/native package intersections are separate checks.','Local cover wall near fork clearance needs print-process assessment.']}
(ROOT/'evidence/exported-parts-readback.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps(rep,indent=2))
