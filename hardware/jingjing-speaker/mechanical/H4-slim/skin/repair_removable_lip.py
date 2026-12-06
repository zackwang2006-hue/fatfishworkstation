"""Real nominal carrier clearances and radial screw-head clearance; no tolerance release."""
from pathlib import Path
import json,shutil,hashlib,numpy as np,trimesh
R=Path(__file__).resolve().parent;O=R/'output';H=R/'evidence/history-fixed-lip-service-failure';H.mkdir(exist_ok=True)
cp=O/'SKIN_H4_curved_perforated_cover_with_duct.stl';lp=O/'SKIN_H4_fixed_curved_lip_with_seats.stl';carp=R.parent/'internals/H4_01_fixed_inner_carrier_cup.stl'
for p in [cp,lp,R/'evidence/finished-cover-parts-report.json']:
 if not (H/p.name).exists():shutil.copy2(p,H/p.name)
c=trimesh.load_mesh(H/cp.name);l=trimesh.load_mesh(H/lp.name);carrier=trimesh.load_mesh(carp);before=trimesh.boolean.intersection([l,carrier],engine='manifold');l=trimesh.boolean.difference([l,carrier],engine='manifold')
rep=json.loads((R/'evidence/finished-cover-parts-report.json').read_text());cuts=[]
for m in rep['mounts']:
 T=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);y=m['outer_screw_flat_seat_Y'];T[:3,3]=[m['x'],(y+60)/2,m['z']];cuts.append(trimesh.creation.cylinder(2.0,60-y,sections=96,transform=T))
 T[:3,3]=[m['x'],10,m['z']];l=trimesh.boolean.difference([l,trimesh.creation.cylinder(1.25,100,sections=96,transform=T)],engine='manifold')
c=trimesh.boolean.difference([c,*cuts],engine='manifold');out=[]
for p,mesh in [(cp,c),(lp,l)]:
 mesh.export(p);q=trimesh.load_mesh(p,process=True);pieces=q.split(only_watertight=False);good=[a for a in pieces if a.is_watertight and a.volume>1e-5];bad=[a for a in pieces if not(a.is_watertight and a.volume>1e-5)];assert len(good)==1;assert all(abs(a.volume)<1e-5 for a in bad)
 for i,a in enumerate(bad):a.export(H/(p.stem+f'_zero_{i}.stl'))
 good[0].export(p);q=trimesh.load_mesh(p,process=True);assert q.is_watertight and len(q.split(only_watertight=False))==1
 out.append({'file':str(p.relative_to(R)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'faces':len(q.faces),'volume_mm3':float(q.volume),'closed_boundary_components':1,'discarded_zero_volume_boundaries':len(bad)})
l=trimesh.load_mesh(lp);c=trimesh.load_mesh(cp);lc=trimesh.boolean.intersection([l,carrier],engine='manifold');cl=trimesh.boolean.intersection([c,l],engine='manifold')
report={'status':'REMOVABLE_PRESSURE_FRAME_NOMINAL_CLEARANCE_CANDIDATE','parts':out,'carrier_sha256':hashlib.sha256(carp.read_bytes()).hexdigest(),'lip_carrier_removed_mm3':float(before.volume),'lip_carrier_remaining_mm3':float(lc.volume) if len(lc.faces) else 0.,'cover_lip_remaining_mm3':float(cl.volume) if len(cl.faces) else 0.,'head_spotface_radius_mm':2.0,'actual_head_radius_mm':1.9,'pressure_frame_M2_clearance_diameter_mm':2.5,'assembly_order':['Remove four M2 cover screws','Remove curved cover','Remove pressure frame along +Y; independent swept path review required','Remove stand fixing screws and audio cradle','Remove Main following reviewed lift/extraction path'],'limits':['Nominal subtraction is not manufacturing clearance.','Pressure frame is captured by four cover screws; it is not permanently glued.','Full source animated skin is not a printable closed shell.']}
(R/'evidence/removable-frame-clearance-repair.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
