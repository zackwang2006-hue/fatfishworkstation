from geometry_core import *
from triangle_prism_trial import tr
P=R/'construction/triangle-prisms';C=R/'construction/cloth-regions';C.mkdir(parents=True,exist_ok=True);O=R/'output/parts';records=[]
def load(n):return mm(trimesh.load_mesh(P/(n+'.stl')))
def box(lo,hi):return mf.Manifold.cube(np.asarray(hi)-lo).translate(lo)
def save(name,q,coverage):
 p=C/(name+'.stl');m=tr(q);m.export(p);rd=trimesh.load_mesh(p);parts=sorted(rd.split(only_watertight=False),key=lambda x:x.volume,reverse=True);records.append({'name':name,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(rd.volume),'bounds_mm':rd.bounds.tolist(),'closed':bool(rd.is_volume),'component_volumes_mm3':[float(x.volume)for x in parts],'source_coverage':coverage});print(name,'components',len(parts),'volume',rd.volume,flush=True)
ids=[0,2,3,6,7,8,9,12,13,18,19,20,21];cloth=mf.Manifold.batch_boolean([load(f'Body_component{i:03d}')for i in ids],mf.OpType.Add)
for side,lo,hi in [('Left',[-100,-100,100],[-24,100,240]),('Right',[24,-100,100],[100,100,240])]:
 q=(cloth^box(lo,hi))+mm(trimesh.load_mesh(O/f'H6_{side}_hand_forearm_core.stl'));save('H6_'+side+'_sleeve_arm_raw',q,{'Body_components':ids,'region':{'bounds_mm':[lo,hi]},'hand_forearm_components':[14,17]if side=='Left'else[15,16]})
save('H6_central_cloth_layer_raw',cloth^box([-24,-100,164],[24,100,220]),{'Body_components':ids,'region':'absX<=24,Z164..220'})
save('H6_collar_layer_for_head_raw',cloth^box([-24,-100,220],[24,100,240]),{'Body_components':ids,'region':'absX<=24,Z220..240'})
skirt=mf.Manifold.batch_boolean([load(f'Spring_59_skirt_component{i:03d}')for i in range(8)],mf.OpType.Add);save('H6_skirt_apron_frills_raw',skirt,{'Spring_59_skirt_components':list(range(8))})
(E/'cloth-regions-construction.json').write_text(json.dumps({'status':'SOURCE_SURFACE_REGIONS_PENDING_CONNECTIONS_AND_CLEARANCES','parts':records},indent=2))
