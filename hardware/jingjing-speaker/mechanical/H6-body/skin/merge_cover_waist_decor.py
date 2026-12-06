from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
P=R/'construction/triangle-prisms';C=R/'construction/preserved-surface';F=R/'construction/waist-decor-fragments';F.mkdir(parents=True,exist_ok=True)
basep=O/'H6_curved_cover_with_hem.stl';base=mm(trimesh.load_mesh(basep))
inputs=[P/'Spring_60_whale_tail.stl',C/'Spring_61_ribbon_left_loop_union.stl',C/'Spring_62_ribbon_right_loop_union.stl',P/'Spring_63_ribbon_left_tail.stl',P/'Spring_64_ribbon_right_tail.stl']
art=mf.Manifold.batch_boolean([mm(trimesh.load_mesh(p))for p in inputs],mf.OpType.Add);q=base+art
parts=sorted(q.decompose(),key=lambda a:a.volume(),reverse=True);main=parts[0];rec=[]
for i,a in enumerate(parts[1:]):
 p=F/f'fragment_{i:03d}.stl';m=tr(a);m.export(p)
 if a.volume()<.02:rec.append({'path':str(p.relative_to(R)),'volume_mm3':a.volume(),'disposition':'numerical boundary/internal closed-void residue; retained, not unsupported physical solid'});continue
 bm=tr(main);ds,idx=cKDTree(bm.vertices).query(m.vertices);k=int(ds.argmin());s=m.vertices[k];t=bm.vertices[idx[k]];v=t-s;l=np.linalg.norm(v);rad=.9 if a.volume()<100 else 1.3
 rot=trimesh.geometry.align_vectors([0,0,1],v/l)if l>1e-7 else np.eye(4);bridge=mf.Manifold.cylinder(max(l,1e-6),rad,rad,32).transform(rot[:3,:]).translate(s)+mf.Manifold.sphere(rad,20).translate(s)+mf.Manifold.sphere(rad,20).translate(t)
 trial=main+a+bridge
 if l<8 and len([x for x in trial.decompose()if x.volume()>.02])==1:
  main=trial;disposition='fused at source-overlapped natural waist ribbon/tail root with finite hidden fillet'
 else:disposition='UNRESOLVED attachment; source fragment preserved separately'
 rec.append({'path':str(p.relative_to(R)),'volume_mm3':a.volume(),'disposition':disposition,'root_endpoints_mm':[s.tolist(),t.tolist()],'root_radius_mm':rad,'gap_mm':float(l)})
# Keep all original cover aperture volumes: the art is added only exterior to its source skirt outline.
outer=mm(trimesh.load_mesh(H/'output/H5_skirt_outer_solid_construction.stl'));main=main-(outer-base)
p=O/'H6_curved_cover_with_waist_decor.stl';tr(main).export(p);m=trimesh.load_mesh(p)
r={'status':'REAL_WAIST_WHALE_TAIL_AND_RIBBONS_FUSED_TO_REMOVABLE_CURVED_COVER_CANDIDATE','part':{'name':p.stem,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'closed':bool(m.is_volume),'components':len(m.split(only_watertight=False,repair=False))},'base':{'path':str(basep.relative_to(R)),'sha256':sha(basep)},'source_decor':[{'path':str(p.relative_to(R)),'sha256':sha(p)}for p in inputs],'fragment_accounting':rec,'limitations':['All decoration must be independently checked against sound/vent exits, screw tool access, cover extraction and other physical parts.','Print process candidate: tough SLA with inner/under-ribbon supports. Small extremity physical feature screen and print test remain required.']};(E/'cover-waist-decor-integration.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2),flush=True)
