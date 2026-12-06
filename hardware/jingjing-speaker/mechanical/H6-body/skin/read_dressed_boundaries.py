from geometry_core import *
F=R/'construction/dressed-roundtrip-boundaries';F.mkdir(parents=True,exist_ok=True);records=[]
for n in ['H6_front_torso_print_candidate','H6_rear_torso_print_candidate','H6_curved_cover_print_candidate']:
 p=O/(n+'.stl');m=trimesh.load_mesh(p);groups=trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy');parts=[]
 for ids in groups:
  f=m.faces[ids];v,inv=np.unique(f,return_inverse=True);a=trimesh.Trimesh(m.vertices[v],inv.reshape(-1,3),process=False);parts.append(a)
 parts.sort(key=lambda a:abs(a.volume),reverse=True);r=[]
 for i,a in enumerate(parts):
  path=F/(n+f'_boundary{i:04d}.stl');a.export(path);r.append({'index':i,'path':str(path.relative_to(R)),'faces':len(a.faces),'signed_volume_mm3':float(a.volume),'area_mm2':float(a.area),'closed':bool(a.is_watertight),'winding':bool(a.is_winding_consistent),'bounds_mm':a.bounds.tolist()})
 rec={'source':str(p.relative_to(R)),'sha256':sha(p),'boundaries':r};records.append(rec);print(n,'count',len(r),'top',[(x['index'],round(x['signed_volume_mm3'],5),x['closed'],x['faces'])for x in r[:12]],'positive_other',sum(max(x['signed_volume_mm3'],0)for x in r[1:]),'negative_sum',sum(min(x['signed_volume_mm3'],0)for x in r[1:]),'open',len([x for x in r if not x['closed']]),flush=True)
(E/'dressed-roundtrip-boundaries.json').write_text(json.dumps({'status':'ACTUAL_STL_BOUNDARY_DIAGNOSTIC','parts':records},indent=2))
