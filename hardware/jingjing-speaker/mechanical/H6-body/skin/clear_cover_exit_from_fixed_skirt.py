"""Localized continuous cover exit clearance from actual independent contacts."""
from geometry_core import *
B=R.parent;P=B.parents[1];F=R/'construction/cover-exit-clearance';F.mkdir(exist_ok=True)
def load(p):
 m=trimesh.load_mesh(p);q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError;return q
def mesh(q):
 d=q.to_mesh64();return trimesh.Trimesh(d.vert_properties[:,:3],d.tri_verts,process=False)
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
sp=O/'H6_skirt_lower_panel_service.stl';cp=O/'H6_curved_cover_lower_panel_service.stl';proof=P/'verification/h6/body-contact-localization-cover.json';d=json.loads(proof.read_text())
assert sha(sp)=='1eb462d05f2e6a2523254d7fd5c7ea726360ef728685f3e94d03041e192e306a';assert sha(cp)=='c5bfeca4404abdbf187cd4eb52c498ea9664f0e2c5c2c748016d67e387f0279c'
skirt=load(sp);cover=load(cp);bbs=[]
for pose in d['positive_intersection_probes']:
 for piece in pose['pieces']:
  if piece['volume_mm3']>1e-6:
   a=np.array(piece['bounds_mm']).reshape(2,3);bbs.append(a)
# Merge all overlapping neighborhoods to avoid repeated cuts along the same seam.
groups=[]
for bb in bbs:
 touched=[i for i,g in enumerate(groups)if np.all(bb[0]<=g[1]+.12)and np.all(bb[1]>=g[0]-.12)]
 if touched:
  selected=[groups[i]for i in touched]+[bb];new=np.array([np.min([a[0]for a in selected],axis=0),np.max([a[1]for a in selected],axis=0)]);groups=[g for i,g in enumerate(groups)if i not in touched]+[new]
 else:groups.append(bb)
cuts=[];records=[]
for i,bb in enumerate(groups):
 lo=bb[0]-.08;hi=bb[1]+.08
 piece=cover^box(lo-[.01,50.1,.01],hi+[.01,.1,.01]);swept=piece.simplify(.002).minkowski_sum(box([-.05,-.05,-.05],[.05,50.05,.05]));neg=swept^box(lo,hi)
 v=float((skirt^neg).volume());records.append({'region':i,'contact_bounds_mm':bb.tolist(),'negative_bounds_mm':[lo.tolist(),hi.tolist()],'removed_candidate_volume_mm3':v,'continuous_cover_motion_mm':[0,50,0],'allocation_mm':.05});cuts.append(neg)
negative=mf.Manifold.batch_boolean(cuts,mf.OpType.Add);nmesh=mesh(negative);(F/'localized_actual_cover_exit_negative.stl').write_text(trimesh.exchange.stl.export_stl_ascii(nmesh));out=skirt-negative
p=O/'H6_skirt_cover_exit_service.stl';p.write_text(trimesh.exchange.stl.export_stl_ascii(mesh(out)));saved=trimesh.load_mesh(p);gs=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy');parts=[]
for i,ids in enumerate(gs):
 a=saved.submesh([ids],append=True,repair=False);parts.append({'id':i,'faces':len(a.faces),'closed':bool(a.is_volume),'volume_mm3':float(a.volume),'bounds_mm':a.bounds.tolist()});(F/f'raw_component_{i:03d}.stl').write_text(trimesh.exchange.stl.export_stl_ascii(a))
basep=O/'H6_skirt_leg_installation_clearance.stl';base=load(basep)
report={'status':'LOCAL_CONTINUOUS_COVER_CLEARANCE_CANDIDATE_REQUIRES_READBACK_AND_INDEPENDENT_MOTION','source':[{'path':str(p),'sha256':sha(p)}for p in[sp,cp,proof,basep]],'output_path':str(p.relative_to(R)),'sha256':sha(p),'removed_volume_mm3':float(skirt.volume()-out.volume()),'original_engineering_base_cut_mm3':float((base^negative).volume()),'regions':records,'components':parts,'limits':['Cuts are bounded to the actual independently reported contact neighborhoods. No global remesh or front-outline widening.','This is a geometry candidate; no manufacturing wall thickness, strength or printed fit release is inferred.']};(E/'fixed-skirt-cover-exit-clearance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
