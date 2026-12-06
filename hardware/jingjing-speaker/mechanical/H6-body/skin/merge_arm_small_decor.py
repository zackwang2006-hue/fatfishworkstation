from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
B=R.parent;rows=[];log=[];F=R/'construction/arm-small-decor';F.mkdir(parents=True,exist_ok=True)
allrows=json.loads((E/'remaining-trim-coverage.json').read_text())['parts']
for side,sign in [('Left',-1),('Right',1)]:
 basep=B/f'arm-joints/output/H6_{side}_arm_two_key_M2.stl';base=mm(trimesh.load_mesh(basep));sr=[x for x in allrows if x['source']=='Body'and'path'in x and sign*np.mean(np.array(x['source_bounds_mm'])[:,0])>24]
 add=mf.Manifold.batch_boolean([mm(trimesh.load_mesh(R/x['path']))for x in sr],mf.OpType.Add);q=base+add;components=sorted(q.decompose(),key=lambda a:a.volume(),reverse=True);main=components[0]
 for i,a in enumerate(components[1:]):
  p=F/f'{side}_component{i:03d}.stl';tr(a).export(p)
  if a.volume()<.02:log.append({'side':side,'volume_mm3':a.volume(),'path':str(p.relative_to(R)),'disposition':'closed internal void filled / <.02mm3 residual explicit surface finishing reference'});continue
  m=tr(a);bm=tr(main);ds,idx=cKDTree(bm.vertices).query(m.vertices);k=int(ds.argmin());v=bm.vertices[idx[k]]-m.vertices[k];l=np.linalg.norm(v);rad=.55;rot=trimesh.geometry.align_vectors([0,0,1],v/l)if l>1e-7 else np.eye(4);bridge=mf.Manifold.cylinder(max(l,1e-6),rad,rad,24).transform(rot[:3,:]).translate(m.vertices[k])+mf.Manifold.sphere(rad,16).translate(m.vertices[k])+mf.Manifold.sphere(rad,16).translate(bm.vertices[idx[k]])
  assert l<3,(side,i,l);main=main+a+bridge;log.append({'side':side,'volume_mm3':a.volume(),'path':str(p.relative_to(R)),'disposition':'physical hidden root fillet','gap_mm':l,'radius_mm':rad})
 p=O/f'H6_{side}_arm_dressed_print_candidate.stl';tr(main).export(p);m=trimesh.load_mesh(p);rows.append({'name':p.stem,'path':str(p.relative_to(R)),'sha256':sha(p),'base_path':str(basep),'base_sha256':sha(basep),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'closed':bool(m.is_volume),'components':len(m.split(only_watertight=False,repair=False)),'source_Body_component_ids':[x['component']for x in sr],'added_material_volume_mm3':float((main-base).volume()),'added_material_bounds_mm':tr(main-base).bounds.tolist()});print(json.dumps(rows[-1]),flush=True)
(E/'arm-small-decor-integration.json').write_text(json.dumps({'status':'SOURCE_SLEEVE_AND_GLOVE_DETAILS_MERGED_REAL_PARTS','parts':rows,'fragments':log,'limits':['Root locating keys/M2 axes unchanged. Added source details require whole-part static and skirt service recheck.']},indent=2))
