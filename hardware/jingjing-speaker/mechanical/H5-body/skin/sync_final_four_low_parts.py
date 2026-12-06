"""Update four moved low components plus four API-quantized envelopes. No shell/artwork generator runs."""
import bpy,numpy as np,json,hashlib,struct,shutil,math,datetime
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parent;D=R.parent;E=R/'evidence';O=R/'output';PRE=R/'preview'
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
expected={'internals-report.json':'59d483a30d10f05bf85ecb4d678e58ce6df5893d7a06c05a6af85cc246990c47','harness-report.json':'65c72ff8bbf270f753fc82e3f7015477b8dec457380f9b208ab0140e49f28322'}
nativepath=R.parents[2]/'requirements/h1d-mechanical-interface.json';nativehash='dc8457a65326a19d177f0a5e289afb9e985900c66fc465b3cef719b7e1673a76';assert sha(nativepath)==nativehash
for p,h in expected.items():assert sha(D/p)==h,p
realnames={'ENV_AudioFrontEnd_'+n for n in ['C124','R119','R121','C139']};quantizednames={'ENV_AudioFrontEnd_'+n for n in ['U101','R104','C101','C102']};names=realnames|quantizednames;s=bpy.context.scene
assert Path(bpy.data.filepath).resolve()==(O/'Jingjing_H5_closed_body_review_candidate.blend').resolve()
def meshhash(o):
 m=o.data;p=np.array([tuple(v.co)for v in m.vertices],dtype='<f8').tobytes()+np.array([v.vertex_index for v in m.loops],dtype='<i4').tobytes()+np.array([(v.loop_start,v.loop_total,v.material_index)for v in m.polygons],dtype='<i4').tobytes()
 for uv in m.uv_layers:p+=uv.name.encode()+np.array([tuple(v.uv)for v in uv.data],dtype='<f4').tobytes()
 p+=np.array(o.matrix_world,dtype='<f8').tobytes()+json.dumps([m.name if m else None for m in o.data.materials]).encode()
 return hashlib.sha256(p).hexdigest()
before={o.name:meshhash(o)for o in s.objects if o.type=='MESH'};protected={n:h for n,h in before.items()if n not in names};oldreport=json.loads((E/'H5-source-assembly.json').read_text());oldreadback=json.loads((E/'final-H5-readback.json').read_text());oldmanifest=json.loads((R/'delivery-manifest.json').read_text())
shells={row['name']:row['sha256']for row in oldreport['physical_shell_parts']}
for n,h in shells.items():assert sha(O/(n+'.stl'))==h,n
def stlarrays(path):
 b=path.read_bytes();cnt=struct.unpack_from('<I',b,80)[0];assert len(b)==84+50*cnt
 arr=np.frombuffer(b,dtype=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]),offset=84,count=cnt)
 v,ids=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True);return (v/1000).astype('<f4'),ids.reshape(-1,3)
reports=[];cadchecks=[];changed=[];allpaths={}
for rp,folder in [('internals-report.json','internals'),('support/cad-report.json','support/output'),('harness-report.json','harness'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]:
 p=D/rp;q=json.loads(p.read_text());reports.append({'path':rp,'sha256':sha(p),'count':len(q['parts'])})
 for row in q['parts']:
  n=row['name']
  if n.endswith('_MIC_front_cradle'):continue
  os=[x for x in s.objects if x.get('cad_source')==n];assert len(os)==1,(n,len(os));o=os[0];src=D/folder/(n+'.stl');v,f=stlarrays(src);allpaths[n]=(src,sha(src));a=np.array([tuple(z.co)for z in o.data.vertices],dtype='<f4');ff=np.array([tuple(z.vertices)for z in o.data.polygons]);same=np.array_equal(a,v)and np.array_equal(ff,f)
  cadchecks.append({'name':n,'matches_current_source_before_sync':same,'current_STL_sha256':sha(src)})
  if n not in names:assert same,('Unexpected non-target CAD difference',n)
  else:changed.append({'name':n,'change_kind':'actual_native_low_component_relocation'if n in realnames else'native_API_round_trip_micrometre_fraction_quantization','old_mesh_matrix_UV_material_sha256':before[n],'source_STL_sha256':sha(src),'old_bounds_mm':(a*1000).min(0).tolist()+ (a*1000).max(0).tolist(),'new_bounds_mm':(v*1000).min(0).tolist()+(v*1000).max(0).tolist(),'max_coordinate_change_mm':float(np.abs(a.astype(float)-v.astype(float)).max()*1000)if a.shape==v.shape else None,'source_report':rp})
assert {q['name']for q in changed}==names
history=E/'history-final-native-four-low-parts-before-sync';assert not history.exists();history.mkdir(parents=True)
archive=['delivery-manifest.json','artifact-manifest.json','README.md','evidence/H5-source-assembly.json','evidence/final-H5-readback.json','output/Jingjing_H5_closed_body_review_candidate.blend','output/Jingjing_H5_closed_body_review_candidate.glb',*[f'preview/H5_{n}.png'for n in ['front','rear','side','internal']]]
archived=[]
for rel in archive:
 src=R/rel;dst=history/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst);assert sha(src)==sha(dst);archived.append({'path':rel,'sha256':sha(src),'bytes':src.stat().st_size})
(history/'history-manifest.json').write_text(json.dumps({'reason':'Exact pre-final-four-low-component-sync artifacts; geometry retained for traceability, not current delivery.','files':archived},indent=2))
for n in sorted(names):
 o=bpy.data.objects[n];v,f=stlarrays(allpaths[n][0]);old=o.data;me=bpy.data.meshes.new(n+'_final_native_mesh');me.from_pydata(v.tolist(),[],f.tolist());me.update()
 for m in old.materials:me.materials.append(m)
 o.data=me;o['source_stl_sha256']=allpaths[n][1];o['native_interface_sha256']=nativehash
for n,h in protected.items():assert meshhash(bpy.data.objects[n])==h,n
for row in changed:row['new_mesh_matrix_UV_material_sha256']=meshhash(bpy.data.objects[row['name']])
chars=[o for o in s.objects if o.type=='MESH'and'source_object'in o];derived=[o for o in s.objects if o.type=='MESH'and'source_parent'in o];parts=[o for o in s.objects if o.type=='MESH'and('cad_source'in o or o.get('role')=='physical_print_part_candidate')];assert len(chars)==66 and len(parts)==oldreport['hardware_instances']
cover=bpy.data.objects['H5_curved_perforated_cover_with_duct'];cam=s.camera
def render(n,angle,inside=False):
 for o in chars+derived+[cover,bpy.data.objects['H5_skirt_shell_clearance'],bpy.data.objects['H5_torso_rear_clearance']]:o.hide_render=inside
 a=math.radians(angle);t=Vector((0,.018,.141));cam.data.ortho_scale=.365;cam.location=t+Vector((math.sin(a),-math.cos(a),.16))*.8;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(PRE/(n+'.png'));bpy.ops.render.render(write_still=True);print('SYNC_RENDER_READY '+s.render.filepath,flush=True)
for n,a,inside in [('H5_front',28,False),('H5_rear',155,False),('H5_side',90,False),('H5_internal',155,True)]:render(n,a,inside)
for o in chars+derived+parts:o.hide_render=False
a=math.radians(28);t=Vector((0,.018,.141));cam.location=t+Vector((math.sin(a),-math.cos(a),.16))*.8;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler()
for n,h in protected.items():assert meshhash(bpy.data.objects[n])==h,n
for p,h in expected.items():assert sha(D/p)==h
assert sha(nativepath)==nativehash
for n,(p,h)in allpaths.items():assert sha(p)==h,n
bpy.context.preferences.filepaths.save_version=0;bpy.ops.file.pack_all();bpy.ops.object.select_all(action='DESELECT')
for o in chars+derived+parts:o.hide_set(False);o.select_set(True)
bpy.context.view_layer.objects.active=cover;blend=O/'Jingjing_H5_closed_body_review_candidate.blend';glb=O/'Jingjing_H5_closed_body_review_candidate.glb';bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False);bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_apply=False,export_yup=True,export_animations=False)
report=oldreport;report['root_report_inputs']=reports;report['mechanical_interface_sha256']=nativehash;report['final_native_four_low_component_sync']={'changes':changed,'source_interface':str(nativepath.relative_to(R.parents[2])),'source_interface_sha256':nativehash,'scope':'Four moved low components plus four native API round-trip quantized envelope meshes replaced. Five shell STLs and all other saved scene meshes/UV/matrices/material assignments unchanged. No body generation or source skin clipping rerun.','history_directory':str(history.relative_to(R))};report['outputs']=[{'file':str(p.relative_to(R)),'bytes':p.stat().st_size,'sha256':sha(p)}for p in[blend,glb]];(E/'H5-source-assembly.json').write_text(json.dumps(report,indent=2))
sync={'status':'PASS_FOUR_COMPONENT_SCENE_REFRESH_PENDING_SAVED_FILE_READBACK','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'native_interface_sha256':nativehash,'root_report_inputs':reports,'changes':changed,'protected_scene_mesh_count':len(protected),'protected_scene_mesh_geometry_UV_matrix_material_hashes':protected,'shell_STL_hashes_unchanged':shells,'all_other_CAD_meshes_match_current_root_STLs':all(q['matches_current_source_before_sync']for q in cadchecks if q['name']not in names),'CAD_mesh_checks':cadchecks,'preview_hash_comparison':[{'file':f'preview/H5_{n}.png','old_sha256':sha(history/f'preview/H5_{n}.png'),'new_sha256':sha(PRE/f'H5_{n}.png'),'unchanged':sha(history/f'preview/H5_{n}.png')==sha(PRE/f'H5_{n}.png')}for n in ['front','rear','side','internal']],'files':report['outputs'],'history':str(history.relative_to(R))}
(E/'final-four-low-parts-scene-sync.json').write_text(json.dumps(sync,indent=2));print('FINAL_FOUR_LOW_PARTS_SYNC_SAVED',flush=True)
