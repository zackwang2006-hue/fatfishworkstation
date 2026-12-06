from pathlib import Path
import trimesh,manifold3d as mf,numpy as np,json,hashlib,shutil,time
R=Path(__file__).resolve().parent;B=R.parent;H=R.parents[2];V=R/'trial-05';C=V/'construction';O=V/'output';C.mkdir(parents=True,exist_ok=True);O.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def ld(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def out(n,q,folder=C):
 a=q.to_mesh();t=trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False);p=folder/(n+'.stl');t.export(p);m=trimesh.load_mesh(p,process=True);return {'name':n,'path':p.relative_to(H).as_posix(),'sha256':sha(p),'volume_mm3':float(t.volume),'STL_watertight':bool(m.is_watertight),'STL_components':len(m.split(only_watertight=False)),'bounds_mm':m.bounds.tolist(),'com_mm':m.center_mass.tolist()}
cp=R/'trial-04/output/H6_face_core_with_rear_hair_lock.stl';hp=R/'trial-04/output/H6_rear_hair_keyed_M2.stl';ap=B/'arm-joints/output/H6_Left_arm_two_key_M2.stl';core=ld(cp);hair=ld(hp);arm=ld(ap);rows=[]
for name,q,lo,hi,length in [('core_hidden_inner_edges',core,[-18,8,225],[18,19,258],8.),('left_arm_hidden_hair_edge',arm,[-34,3,173],[-25,24,209],2.)]:
 local=q^box(lo,hi);kernel=box([-.1,-length-.1,-.1],[.1,.1,.1]);print(name,'local triangles',local.num_tri(),flush=True)
 sweep=local.minkowski_sum(kernel);print(name,'sweep ready',sweep.num_tri(),flush=True);rr=out(name+'_continuous_sweep_negative',sweep);rr['removed_hair_mm3']=abs((hair^sweep).volume());rr['translation_range_Y_mm']=[-length,0];rr['box_clearance_each_axis_mm']=.1;rows.append(rr);hair=hair-sweep
parts=[out('H6_rear_hair_keyed_M2',hair,O)];shutil.copy2(cp,O/cp.name);parts.append({'name':cp.stem,'path':(O/cp.name).relative_to(H).as_posix(),'sha256':sha(O/cp.name),'unchanged_from_trial04':True})
rep={'sources':[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in[cp,hp,ap]],'operations':rows,'parts':parts,'assembly_precondition':'Remove both magnet-retained front hair modules before rear withdrawal. Their core-side magnets stay fitted.','limits':['Continuous exact-Manifold Minkowski geometric sweep, .1mm clearance; printer shrinkage not measured.','Final mesh closure/full-body paths still checked independently.']};(V/'report.json').write_text(json.dumps(rep,indent=2));print(json.dumps(rep,indent=2))
