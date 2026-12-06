from pathlib import Path
import trimesh,numpy as np,json,hashlib
R=Path(__file__).resolve().parent;H=R/'evidence/history-torso-raw-boundaries';H.mkdir(exist_ok=True);rows=[]
for label in['front_integrated','rear']:
 p=R/'output'/('H5_torso_'+label+'_raw.stl');m=trimesh.load_mesh(p,process=True);comps=m.split(only_watertight=False);good=[c for c in comps if c.is_watertight and c.volume>.01];small=[c for c in comps if c not in good];assert len(good)==1 and all(abs(c.volume)<.01 for c in small);m.export(H/p.name)
 for i,c in enumerate(small):c.export(H/(label+f'_residue_{i}.stl'))
 m=good[0]
 if label=='front_integrated':
  cuts=[]
  for x in[-8,8]:
   T=np.eye(4);T[:3,3]=[x,-6,163];cuts.append(trimesh.creation.cylinder(3.6,6,sections=96,transform=T))
  m=trimesh.boolean.difference([m,*cuts],engine='manifold')
 out=R/'output'/('H5_torso_'+label+'_candidate.stl');m.export(out);q=trimesh.load_mesh(out,process=True);assert q.is_watertight and q.is_winding_consistent
 rows.append({'file':str(out.relative_to(R)),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'closed_components':len(q.split(only_watertight=False)),'volume_mm3':float(q.volume),'raw_residues':[{'faces':len(c.faces),'signed_volume_mm3':float(c.volume)}for c in small]})
(R/'evidence/torso-closed-part-readback.json').write_text(json.dumps({'status':'CLOSED_FRONT_WITH_INTEGRATED_CRADLES_AND_REAR_SUBSET','parts':rows,'limits':['Rearfastenersandstaticwholeassemblystillpending.','SeparateartistBodyarmslegsclothesarenotdeclaredclosed.']},indent=2));print(json.dumps(rows,indent=2))
