"""Direct local clearances. Never globally split/rejoin the coplanar base mesh."""
from pathlib import Path
import json,hashlib,io,sys,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1];C=R/'joints/construction/skirt-direct';C.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def load(p):
 t=trimesh.load_mesh(p,process=True);assert t.is_volume,p
 q=mf.Manifold(mf.Mesh64(np.asarray(t.vertices,np.float64),np.asarray(t.faces,np.uint64)));assert q.status()==mf.Error.NoError,p
 return q,t.bounds
def mesh(q):
 x=q.to_mesh64();return trimesh.Trimesh(x.vert_properties[:,:3],x.tri_verts,process=False)
def serialized(q):
 data=mesh(q).export(file_type='stl_ascii').encode('ascii')
 t=trimesh.load_mesh(io.BytesIO(data),file_type='stl',process=True)
 return data,t
def bbox_hits(a,b):return np.all(np.minimum(a[1],b[1])-np.maximum(a[0],b[0])>1e-6)
src=R/'joints/output/H6_skirt_hand_service_clearance.stl';assert sha(src)=='f2f8ea48442d328b6cdce352bd9893712257643b5682ace431854acdc90787f5'
bp=R/'skin/output/parts/H6_skirt_leg_installation_clearance.stl';current,bb=load(src);base,_=load(bp);original=current
audit=H/'verification/h6/arm-dressed-skirt-static-independent.json';doc=read(audit)
sources=[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in [src,bp,audit]];parts={}
replace={'H5_curved_perforated_cover_with_duct':R/'skin/output/parts/H6_curved_cover_waist_seam_candidate.stl','H6_rear_torso_arm_service':R/'skin/output/parts/H6_rear_torso_waist_seam_candidate.stl'}
for row in doc['sources']:
 p=H/row['path']
 if p.suffix!='.stl' or p==src or p.stem in parts:continue
 name=p.stem;p=replace.get(name,p);q,bq=load(p);parts[name]=(q,bq,p);sources.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)})
ops=[];failures=[]
def operation(label,name,delta=(0,0,0),initial=(0,0,0)):
 global current
 q,bq,p=parts[name];delta=np.asarray(delta,float);initial=np.asarray(initial,float);moving=bool(np.linalg.norm(delta)>0)
 bounds=np.array([np.minimum(bq[0]+initial,bq[0]+initial+delta)-.2,np.maximum(bq[1]+initial,bq[1]+initial+delta)+.2])
 if not bbox_hits(bb,bounds):return
 if not moving and abs((current^q).volume())<.01:return
 # Carrier and existing waist joints have real original contact surfaces.
 # They must not be blindly dilated into the load-bearing base.
 known={'H6_01_carrier_with_leg_keys':0,'H4_10_main_nylon_nut_-1_21':0,'H4_11_main_nylon_screw_-1_21':0,'H4_10_main_nylon_nut_1_21':0,'H5_MicLeft_four_wire_bundle':.05,'H5_MicRight_four_wire_bundle':.05,'S4_05_hidden_upper_fork':0,'H5_removable_curved_bezel':.05,'H6_front_torso_arm_mount':0,'H6_rear_torso_arm_service':0}
 margins=[known[name]]if not moving and name in known else[.2,.1,.05,0]
 attempts=[]
 for margin in margins:
  print('DIRECT_CUT',label,name,margin,flush=True)
  if margin==0 and not moving:sweep=q
  else:
   eps=max(margin,1e-7);low=np.minimum(delta,0)-eps;dims=np.abs(delta)+2*eps
   # Keep exact source shape for nominal-contact cuts. Positive allowances
   # exceed the declared simplification tolerance by at least tenfold.
   shape=q if margin==0 else q.simplify(.005)
   sweep=shape.translate(initial).minkowski_sum(mf.Manifold.cube(dims).translate(low))
  basehit=abs((sweep^base).volume())
  attempt={'margin_mm':margin,'protected_base_intersection_mm3':basehit};attempts.append(attempt)
  if basehit>1e-5:
   attempt['rejected']='would remove original protected structure';continue
  removed=abs((current^sweep).volume())
  if removed<1e-7:
   ops.append({'label':label,'name':name,'attempts':attempts,'removed_mm3':0,'note':'Already clear for selected source and path.'});return
  candidate=current-sweep;data,t=serialized(candidate)
  attempt.update(removed_mm3=removed,roundtrip_closed=bool(t.is_volume),roundtrip_components=len(t.split(only_watertight=False)))
  if not t.is_volume:
   sp=sorted(t.split(only_watertight=False),key=lambda s:abs(s.volume),reverse=True)
   if sp[0].is_volume and all(abs(s.volume)<1e-9 and len(s.faces)<=10 for s in sp[1:]):
    # An explicitly recorded zero-volume tetra was created at the slotted
    # screw contact. It is not a printable island or an exterior detail.
    rem=[]
    for k,s in enumerate(sp[1:]):
     fp=C/f'zero-volume-{len(ops):03}-{name}-{k}.stl';s.export(fp,file_type='stl_ascii');rem.append({'path':fp.relative_to(H).as_posix(),'signed_volume_mm3':float(s.volume),'faces':len(s.faces),'bounds_mm':s.bounds.tolist()})
    attempt['zero_volume_residuals_removed']=rem
    t=sp[0];data=t.export(file_type='stl_ascii').encode('ascii')
    candidate=mf.Manifold(mf.Mesh64(np.asarray(t.vertices,np.float64),np.asarray(t.faces,np.uint64)))
    attempt.update(roundtrip_closed=True,roundtrip_components=1)
  if not t.is_volume:
   fp=C/f'failed-{len(ops):03}-{label}-{name}-{margin}.stl';fp.write_bytes(data);attempt['failed_file']=fp.relative_to(H).as_posix();continue
  current=candidate;ops.append({'label':label,'name':name,'source':p.relative_to(H).as_posix(),'source_sha256':sha(p),'translation_mm':delta.tolist(),'initial_mm':initial.tolist(),'selected_margin_mm':margin,'nominal_contact_requires_print_fit_qualification':margin==0,'attempts':attempts,'removed_mm3':removed,'roundtrip_sha256':hashlib.sha256(data).hexdigest(),'roundtrip_components':attempt['roundtrip_components']});(C/'last-accepted-checkpoint.stl').write_bytes(data);(C/'checkpoint-operations.json').write_text(json.dumps(ops,indent=2),encoding='utf8');print('ACCEPTED',name,margin,removed,flush=True);return
 failures.append({'label':label,'name':name,'attempts':attempts})
 print('UNRESOLVED',name,flush=True)
for row in doc['static_hits']:
 if row['a']=='H6_skirt_hand_service_clearance':operation('static',row['b'])
for name,dy in ([]if '--static-only'in sys.argv else[('H5_curved_perforated_cover_with_duct',50),('H5_removable_curved_bezel',50),('H6_rear_torso_arm_service',35)]):operation('service',name,(0,dy,0))
for name in ([]if '--static-only'in sys.argv else list(parts)):
 if name.startswith(('ENV_AudioFrontEnd_','PCB_AudioFrontEnd','H4_02_','H4_14_','H4_15_','S4_21_upper_M3_nut_'))or name=='H5_FFC_20way_fold_envelope':operation('audio_exit',name,(0,35,0))
 if name.startswith(('ENV_MainPower_','PCB_MainPower')):
  operation('main_nudge',name,(0,-.5,0));operation('main_lift',name,(0,0,16.5),(0,-.5,0));operation('main_exit',name,(0,65.5,0),(0,-.5,16.5))
data,t=serialized(current);raw=C/'H6_skirt_direct_raw.stl';raw.write_bytes(data)
pieces=sorted(t.split(only_watertight=False),key=lambda z:abs(z.volume),reverse=True);rows=[]
for i,s in enumerate(pieces):
 p=C/f'component_{i:03}.stl';s.export(p,file_type='stl_ascii');rows.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p),'closed':bool(s.is_volume),'volume_mm3':float(s.volume),'bounds_mm':s.bounds.tolist()})
hits=[]
for name,(q,bq,p)in parts.items():
 if bbox_hits(bb,bq):
  v=abs((current^q).volume())
  if v>.01:hits.append({'name':name,'intersection_mm3':v})
report={'status':'DIRECT_LOCAL_SKIRT_CANDIDATE','sources':sources,'sources_stable':all(sha(H/x['path'])==x['sha256']for x in sources),'raw':{'path':raw.relative_to(H).as_posix(),'sha256':sha(raw),'closed':bool(t.is_volume),'components':len(pieces),'volume_mm3':float(t.volume)},'components':rows,'operations':ops,'unresolved':failures,'static_hits':hits,'limits':['Original base was only queried for cutter overlap; no global base/added-art partition or restoration performed.','Zero extra allowance is explicitly nominal contact, not manufacturing tolerance or physical assembly approval.','Per-operation actual ASCII STL roundtrip is checked; final component roots, full assembly and service still need independent review.','Service moves retain the existing conditional connector/flex-cable parking assumptions; not a physical service release.']}
(R/'evidence/skirt-direct-clearance.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps({'raw':report['raw'],'component_volumes':[x['volume_mm3']for x in rows[:10]],'unresolved_count':len(failures),'static_hits':hits,'sources_stable':report['sources_stable']}),flush=True)
