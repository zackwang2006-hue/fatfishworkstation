from geometry_core import *
from triangle_prism_trial import tr
P=R/'construction/triangle-prisms';rows=json.loads((E/'preserved-surface-construction-report.json').read_text())['parts'];records=[];solids=[]
for src in [x['source']for x in j['meshes']if 'hair'in x['source'].lower()]:
 p=P/(src+'.stl')
 if not p.exists():p=R/next(x['path']for x in rows if x['source']==src)
 m=trimesh.load_mesh(p);assert m.is_volume,(src,'notvolume');q=mm(m);solids.append(q);records.append({'source':src,'path':str(p.relative_to(R)),'volume_mm3':float(m.volume),'sha256':sha(p)})
union=mf.Manifold.batch_boolean(solids,mf.OpType.Add);pieces=sorted(union.decompose(),key=lambda x:x.volume(),reverse=True);out=[];C=R/'construction/hair-united';C.mkdir(parents=True,exist_ok=True)
for i,q in enumerate(pieces):
 m=tr(q);p=C/f'hair_component_{i:02d}.stl';m.export(p);out.append({'index':i,'path':str(p.relative_to(R)),'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist(),'vertices':len(m.vertices),'closed':bool(trimesh.load_mesh(p).is_volume)})
(E/'hair-union-connectivity.json').write_text(json.dumps({'source_parts':records,'union_components':out,'status':'CONSTRUCTION_NOT_FINAL_ATTACHMENTS'},indent=2));print(json.dumps(out,indent=2),flush=True)
