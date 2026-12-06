"""Install verified adapter, render inspectable final candidate, export editable assembly."""
import bpy,numpy as np,json,struct,math,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output-final';PRE=ROOT/'preview-final';EVI=ROOT/'evidence-final'
for p in [OUT,PRE,EVI]:p.mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
s=bpy.context.scene;adapter=bpy.data.objects['SKIN_rear_transition_adapter_candidate'];path=OUT/'SKIN_rear_transition_adapter_USB_open.stl';raw=path.read_bytes();count=struct.unpack_from('<I',raw,80)[0];assert len(raw)==84+50*count and count>1000
dt=np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attr','<u2')]);arr=np.frombuffer(raw,dtype=dt,offset=84,count=count);v,inv=np.unique(arr['vertices'].reshape(-1,3),axis=0,return_inverse=True);mesh=bpy.data.meshes.new('verified_USB_open_adapter');mesh.from_pydata((v/1000).tolist(),[],inv.reshape(-1,3).tolist());mesh.update();oldmat=adapter.data.materials[0];adapter.data=mesh;mesh.materials.append(oldmat);adapter['USB_channel']='Verified nonempty mm-space CSG subtraction; source gap/weld/DFM remains pending'
assert len(adapter.data.polygons)>1000
chars=[o for o in s.objects if o.type=='MESH' and 'source_object' in o];physical=[o for o in s.objects if o.type=='MESH' and o.get('kind') not in ['keepout','reservation','clearance'] and 'cad_source' in o]
assert len([o for o in s.objects if 'cad_source' in o])==62
def render(label,angle,target=(0,.018,.145),field=.355,internal=False,elevation=.16,res=(800,1050)):
 for o in chars+[adapter]:o.hide_render=internal
 a=math.radians(angle);t=Vector(target);cam=s.camera;cam.data.ortho_scale=field;cam.location=t+Vector((math.sin(a),-math.cos(a),elevation))*.8;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=res[0];s.render.resolution_y=res[1];s.cycles.samples=20;s.render.filepath=str(PRE/(label+'.png'));bpy.ops.render.render(write_still=True);print('FINAL_SKIN_RENDER '+s.render.filepath,flush=True)
render('H3I_rear_threequarter',155)
render('H3I_front_threequarter',28)
render('H3I_side',90)
render('H3I_internal_front',-28,internal=True,elevation=.4)
render('H3I_rear_service_detail',180,target=(0,.035,.133),field=.145,elevation=0,res=(900,1100))
render('H3I_USB_access_from_below',160,target=(.01,.025,.08),field=.115,elevation=-.38,res=(900,750))
for o in chars+[adapter]:o.hide_render=False
for t in bpy.data.texts:t.use_module=False
s['status']='H3I_I2_INTEGRATED_RESEARCH_CANDIDATE_NOT_PRINTABLE_OR_AESTHETIC_RELEASE'
s['pending']='Thick rear volume; incomplete native placement; nonwatertight decorative skin; transition seam DFM; unverified acoustic/thermal/RF/stand tests.'
# The final saved scene opens at an overall 3/4 camera, not a misleading hidden-skin view.
t=Vector((0,.018,.145));a=math.radians(28);s.camera.data.ortho_scale=.355;s.camera.location=t+Vector((math.sin(a),-math.cos(a),.16))*.8;s.camera.rotation_euler=(t-s.camera.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.file.pack_all();bpy.ops.object.select_all(action='DESELECT')
for o in chars+[adapter]+physical:o.hide_set(False);o.select_set(True)
bpy.context.view_layer.objects.active=adapter
blend=OUT/'Jingjing_H3I_I2_integrated_candidate.blend';glb=OUT/'Jingjing_H3I_I2_integrated_candidate.glb';bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False)
bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_apply=False,export_yup=True,export_animations=False)
# Quantify cut surface area for the undeformed Body/Skirt meshes only.
npz=np.load(ROOT/'input/R3e_actual_meshes.npz');meta=json.loads((ROOT/'input/R3e_actual_meshes.json').read_text());areas=[]
def area(v,f):return float(np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1).sum()*.5)
for name in ['Body','Spring_59_skirt']:
 r=next(r for r in meta['meshes'] if r['source']==name);old=area(npz[r['key']+'_vertices']*1.2,npz[r['key']+'_faces']);o=next(o for o in chars if o['source_object']==name);o.data.calc_loop_triangles();v=np.array([tuple(o.matrix_world@x.co) for x in o.data.vertices])*1000;f=np.array([tuple(t.vertices) for t in o.data.loop_triangles]);new=area(v,f);areas.append({'source':name,'uniform_scaled_original_surface_area_mm2':old,'remaining_surface_area_mm2':new,'removed_surface_area_mm2':old-new,'meaning':'Surface area removed, not material volume; not a printed shell wall calculation.'})
report={'status':'DELIVERY_CANDIDATE_GEOMETRY_AND_EXPORT_PENDING_INDEPENDENT_READBACK','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'CAD_report_sha256':hashlib.sha256((ROOT.parent/'cad-report.json').read_bytes()).hexdigest(),'CAD_instances':62,'physical_CAD_instances_exported':len(physical),'character_meshes':len(chars),'character_uniform_scale':1.2,'physical_CAD_scale':1,'adapter_faces':len(mesh.polygons),'cut_surface_areas':areas,'outputs':[{'file':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [blend,glb]],'limits':['Rear cover remains thick and visually backpack-like; compact PCB/FFC next revision needed.','The closed transition adapter is not welded to the open original cloth/body skin; not a final printable housing.','All native PCB component layout, connector choice, acoustic/thermal/RF and structural tests remain separately gated.','Face and body aesthetics remain user-review pending.']}
(EVI/'delivery-export.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('FINAL_SKIN_FILES_READY',flush=True)
