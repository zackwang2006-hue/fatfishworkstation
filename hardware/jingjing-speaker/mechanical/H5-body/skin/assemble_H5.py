"""Healthy source -> actual rear openings and compact full assembly, headless only."""
import bpy,bmesh,numpy as np,json,math,struct,hashlib
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
ROOT=Path(__file__).resolve().parent;CAD=ROOT.parent;OUT=ROOT/'output';PRE=ROOT/'preview';EVI=ROOT/'evidence'
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
assert hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()=='eb7f20659c340bf0b059ed95bae07159480ed54063d601883b2d9a61d977d413'
s=bpy.context.scene;s.name='H5_closed_body_review_candidate';chars=[o for o in s.objects if o.type=='MESH' and 'source_object' in o];baselines={};uv_sources=[];baseline_hashes={}
def mesh_hash(o):
 m=o.data;payload=np.array([tuple(v.co) for v in m.vertices],dtype='<f8').tobytes()+np.array([l.vertex_index for l in m.loops],dtype='<i4').tobytes()+np.array([(p.loop_start,p.loop_total,p.material_index) for p in m.polygons],dtype='<i4').tobytes()
 if m.uv_layers.active:payload+=np.array([tuple(u.uv) for u in m.uv_layers.active.data],dtype='<f4').tobytes()
 return hashlib.sha256(payload).hexdigest()
for o in chars:
 mat=o.matrix_world.copy()
 for v in o.data.vertices:v.co=(mat@v.co)*1.2
 o.matrix_world=Matrix.Identity(4);o['character_uniform_scale']=1.2;baselines[o['source_object']]=np.array([tuple(v.co) for v in o.data.vertices])*1000;baseline_hashes[o['source_object']]=mesh_hash(o)
 if o['source_object'] in ['Body','Spring_59_skirt']:
  m=o.data;m.calc_loop_triangles();v=[p.co.copy() for p in m.vertices];f=[tuple(t.vertices) for t in m.loop_triangles];trees=BVHTree.FromPolygons(v,f,all_triangles=True)
  uv=m.uv_layers.active;rows=[{'vertices':[v[i] for i in tri.vertices],'uv':[Vector((*uv.data[i].uv,0)) for i in tri.loops],'material':m.materials[m.polygons[tri.polygon_index].material_index]} for tri in m.loop_triangles]
  uv_sources.append({'source':o['source_object'],'tree':trees,'triangles':rows})
for o in list(s.objects):
 if o not in chars:bpy.data.objects.remove(o,do_unlink=True)
def prism(z0,z1,h0,h1,y0,y1):
 slope=(h1-h0)/(z1-z0)
 return [(Vector((0,0,z0/1000)),Vector((0,0,-1))),(Vector((0,0,z1/1000)),Vector((0,0,1))),(Vector((0,y0/1000,0)),Vector((0,-1,0))),(Vector((0,y1/1000,0)),Vector((0,1,0))),(Vector((h0/1000,0,z0/1000)),Vector((1,0,-slope))),(Vector((-h0/1000,0,z0/1000)),Vector((-1,0,-slope)))]
def abox(lo,hi):
 return [(Vector([lo[j]/1000 if j==i else 0 for j in range(3)]),Vector([-1 if j==i else 0 for j in range(3)])) for i in range(3)]+[(Vector([hi[j]/1000 if j==i else 0 for j in range(3)]),Vector([1 if j==i else 0 for j in range(3)])) for i in range(3)]
def source_hit(x,z):
 hits=[]
 for source in uv_sources:
  loc,normal,index,distance=source['tree'].ray_cast(Vector((x,.2,z)),Vector((0,-1,0)),.4)
  if loc is not None:hits.append((loc.y,loc,source,index))
 return max(hits,key=lambda r:r[0]) if hits else None
def hidden_skirt_face(face):
 p=face.calc_center_median();source=next(v for v in uv_sources if v['source']=='Spring_59_skirt');back=source['tree'].ray_cast(Vector((p.x,.2,p.z)),Vector((0,-1,0)),.4)[0];front=source['tree'].ray_cast(Vector((p.x,-.2,p.z)),Vector((0,1,0)),.4)[0]
 return back is not None and front is not None and front.y+.0008<p.y<back.y-.0008
def cut(bm,planes,guard=None):
 for co,no in planes:bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-8,plane_co=co,plane_no=no,clear_inner=False,clear_outer=False)
 faces=[f for f in bm.faces if all((f.calc_center_median()-co).dot(no)<=1e-8 for co,no in planes) and (guard is None or guard(f))]
 area=sum(f.calc_area() for f in faces)*1e6
 if faces:bmesh.ops.delete(bm,geom=faces,context='FACES')
 return {'removed_split_faces':len(faces),'removed_surface_area_mm2':area}
profile=[(87.8,32.6),(102,32.6),(106,31.8),(110.4,31.8),(113,28.6),(132,24),(146,20),(151,17),(154,13),(158,11.5),(161.2,9.9)];windows=[prism(a[0],b[0],a[1],b[1],0,80) for a,b in zip(profile,profile[1:])]
mic=json.loads((EVI/'H5-microphone-interface-tight.json').read_text());edits=[]
for o in chars:
 name=o['source_object']
 if name not in ['Body','Spring_59_skirt']:continue
 bm=bmesh.new();bm.from_mesh(o.data);entry={'source':name,'before_vertices':len(bm.verts),'operations':[]}
 for p in windows:entry['operations'].append({'rear_window':cut(bm,p)})
 if name=='Body':
  entry['operations'].append({'hidden_above_hem_body_core':cut(bm,abox([-25.3,-13.5,80],[25.3,26,162]))})
  for m in mic['placements']:
   p=Vector(m['port_world_mm'])/1000;axis=Vector(m['outward_axis']);M=np.array(m['board_local_to_world']);u=Vector(M[:3,0]);vv=axis.cross(u).normalized();planes=[(p-axis*.006, -axis),(p+axis*.001,axis)]
   for t in np.linspace(0,2*np.pi,32,endpoint=False):
    no=u*math.cos(t)+vv*math.sin(t);planes.append((p+no*.001,no))
   entry['operations'].append({'microphone_actual_bore':m['side'],'cut':cut(bm,planes)})

 else:
  for label,lo,hi in [('Main_hidden_folds',[-25.3,-15.3,85.3],[25.3,25.3,97.3]),('Audio_hidden_folds',[-16.3,-12.3,102.5],[16.3,13.3,109.]),('speaker_hidden_folds',[-22.3,-14.3,108.7],[22.3,11.5,153.3])]:entry['operations'].append({label:cut(bm,abox(lo,hi),hidden_skirt_face)})
  entry['operations'].append({'USB_real_downward_access':cut(bm,abox([3.38,17.3,45],[21.98,27.9,88]))})
  entry['operations'].append({'mute_real_downward_access_candidate':cut(bm,abox([-19,19.25,45],[-6,24.95,88]))})
 loose=[v for v in bm.verts if not v.link_faces]
 if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free();o.data.update();entry['after_vertices']=len(o.data.vertices);edits.append(entry)
# Separate the actual central rear Body decoration as an editable removable reference;
# this preserves its original UV and does not label its thin artist surface printable.
derived_decor=[];body=next(o for o in chars if o['source_object']=='Body');bm=bmesh.new();bm.from_mesh(body.data)
for z in [180.,211.]:
 p=Vector((0,0,z/1000));planes=[(Vector((0,0,0)),Vector((0,-1,0))),(Vector((0,.06,0)),Vector((0,1,0)))]
 for a in np.linspace(0,2*np.pi,48,endpoint=False):
  n=Vector((math.cos(a),0,math.sin(a)));planes.append((p+n*.0022,n))
 cut(bm,planes)
for co,no in [(Vector((0,0,.164)),Vector((0,0,1))),(Vector((0,0,.22)),Vector((0,0,1))),(Vector((0,.00525,0)),Vector((0,1,0)))]:bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-8,plane_co=co,plane_no=no)
profiledata=np.load(ROOT/'input/torso_radial_profile.npz');rr=profiledata['radius'];zz=profiledata['z']
def rear_piece(f):
 p=f.calc_center_median()*1000
 if p.z<164 or p.z>220 or p.y<5.25:return False
 az=math.atan2(p.y-5,p.x)%(2*math.pi)*180/math.pi;i=int(az);q=(p.z-164)/.5;k=min(len(rr)-2,max(0,int(q)));t=q-k;rad=(rr[k,i]*(1-t)+rr[k+1,i]*t)*(1-(az-i))+(rr[k,(i+1)%360]*(1-t)+rr[k+1,(i+1)%360]*t)*(az-i)
 return math.hypot(p.x,p.y-5)<=rad+.85
back=bm.copy();bmesh.ops.delete(back,geom=[f for f in back.faces if not rear_piece(f)],context='FACES');bmesh.ops.delete(bm,geom=[f for f in bm.faces if rear_piece(f)],context='FACES')
for bb in [bm,back]:
 loose=[v for v in bb.verts if not v.link_faces]
 if loose:bmesh.ops.delete(bb,geom=loose,context='VERTS')
bm.to_mesh(body.data);bm.free();me=bpy.data.meshes.new('H5_rear_Body_original_UV');back.to_mesh(me);back.free()
for mat in body.data.materials:me.materials.append(mat)
o=bpy.data.objects.new('H5_Body_rear_decorative_layer',me);s.collection.objects.link(o);o['source_parent']='Body';o['role']='decorative_unclosed_reference';o['note']='Actual source mesh separated to follow rear service part; artwork print thickness/attachment pending.';derived_decor.append(o)

def material(name,color):
 m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(*color[:3],1);b.inputs['Roughness'].default_value=.75;return m
navy=material('H4_internal_navy',(.012,.025,.075))
def stl(path,name=None):
 raw=path.read_bytes();count=struct.unpack_from('<I',raw,80)[0];assert len(raw)==84+50*count;dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]);arr=np.frombuffer(raw,dtype=dt,offset=84,count=count);v,indices=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True);me=bpy.data.meshes.new(path.stem+'_mesh');me.from_pydata((v/1000).tolist(),[],indices.reshape(-1,3).tolist());me.update();o=bpy.data.objects.new(name or path.stem,me);s.collection.objects.link(o);return o
parts=[];reports=[]
for report_rel,folder in [('internals-report.json','internals'),('support/cad-report.json','support/output'),('harness-report.json','harness'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]:
 path=CAD/report_rel;folderbase=CAD
 if not path.exists():path=CAD.parent/'H4-slim'/report_rel;folderbase=CAD.parent/'H4-slim'
 report=json.loads(path.read_text());reports.append({'path':report_rel,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'count':len(report['parts'])})
 for row in report['parts']:
  if row['name'].endswith('_MIC_front_cradle'):continue
  o=stl(folderbase/folder/(row['name']+'.stl')); o['cad_source']=row['name'];o['role']=row.get('role','physical');o['physical_scale']=1.;o.data.materials.append(material('mat_'+row['name'],row.get('color',[.12,.2,.3])));parts.append(o)
ownrows=json.loads((ROOT/'input/final_physical_shell_meshes.json').read_text());owndata=np.load(ROOT/'input/final_physical_shell_meshes.npz');shells=[]
for row in ownrows:
 me=bpy.data.meshes.new(row['name']);me.from_pydata((owndata[row['key']+'_v']/1000).tolist(),[],owndata[row['key']+'_f'].tolist());me.update();o=bpy.data.objects.new(row['name'],me);s.collection.objects.link(o);o['role']=row['role'];o['physical_scale']=1.;o['source_stl_sha256']=row['sha256'];o.data.materials.append(navy);parts.append(o);shells.append(o)
cover=bpy.data.objects['H5_curved_perforated_cover_with_duct'];layer=cover.data.uv_layers.new(name='Original_author_rear_skin_projection');mapped=0
for polygon in cover.data.polygons:
 c=polygon.center;h=source_hit(c.x,c.z)
 if not h or c.y<h[0]-.0004 or polygon.normal.y<.08:continue
 _,loc,source,index=h;row=source['triangles'][index];mat=row['material'];names=[m.name for m in cover.data.materials]
 if mat.name not in names:cover.data.materials.append(mat);names.append(mat.name)
 polygon.material_index=names.index(mat.name)
 for loop_index in polygon.loop_indices:
  q=cover.data.vertices[cover.data.loops[loop_index].vertex_index].co;hh=source_hit(q.x,q.z)
  if hh:
   _,hit,ss,ii=hh;rr=ss['triangles'][ii];uv=barycentric_transform(hit,*rr['vertices'],*rr['uv']);layer.data[loop_index].uv=uv.xy
 mapped+=1
for t in bpy.data.texts:t.use_module=False
# Original visible lower legs and Head remain coordinate-identical apart from scale.
body=next(o for o in chars if o['source_object']=='Body');remaining=np.array([tuple(v.co) for v in body.data.vertices])*1000;original=baselines['Body'];low=original[original[:,2]<80];qset={tuple(np.round(p,5)) for p in remaining};kept=sum(tuple(np.round(p,5)) in qset for p in low)
head=next(o for o in chars if o['source_object']=='Head');head_unchanged=bool(np.array_equal(np.array([tuple(v.co) for v in head.data.vertices])*1000,baselines['Head']))
report={'status':'H5_CLOSED_STRUCTURAL_SUBSET_ASSEMBLY_REVIEW_NOT_MANUFACTURE_RELEASE','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'character_meshes':len(chars),'hardware_instances':len(parts),'character_uniform_scale':1.2,'physical_scale':1.,'source_Head_geometry_unchanged_after_scale':head_unchanged,'visible_Body_vertices_below80mm':len(low),'original_lower_vertices_retained':kept,'lower_original_vertex_retention_pass':kept==len(low),'edits':edits,'root_report_inputs':reports,'cover_original_material_UV_projected_faces':mapped,'limits':['Author skins remain open/multilayer and are not a complete printable housing.','Five structural shell parts are independently closed candidates; artist face/hair/arms/legs remain unclosed decoration references, not watertight by association.','Mic front cradles are integrated into the structural front torso; actual screw retention, material/tolerance, acoustic/thermal/RF/strength testing still pending.','Native components use explicit actual/allocated envelopes; PCB routing not complete.']}
(EVI/'H5-source-assembly.json').write_text(json.dumps(report,indent=2),encoding='utf-8');assert head_unchanged and kept==len(low)
report['source_mesh_identity']=[{'source':o['source_object'],'vertices':len(o.data.vertices),'baseline_geometry_topology_UV_sha256':baseline_hashes[o['source_object']],'current_geometry_topology_UV_sha256':mesh_hash(o),'unchanged_after_uniform_scale':baseline_hashes[o['source_object']]==mesh_hash(o)} for o in chars]
assert all(row['unchanged_after_uniform_scale'] for row in report['source_mesh_identity'] if row['source'] not in ['Body','Spring_59_skirt'])
report['derived_decoration_parts']=[{'name':o.name,'source':'Body','role':'decorative_unclosed_reference','vertices':len(o.data.vertices),'faces':len(o.data.polygons)}for o in derived_decor]
report['physical_shell_parts']=ownrows
report['mic_pose_input_sha256']=hashlib.sha256((EVI/'H5-microphone-interface-tight.json').read_bytes()).hexdigest()
# Studio is not part of the product.
me=bpy.data.meshes.new('studio');me.from_pydata([(-1,-1,-.0195),(1,-1,-.0195),(1,1,-.0195),(-1,1,-.0195)],[],[(0,1,2,3)]);o=bpy.data.objects.new('STUDIO_NOT_PRODUCT',me);s.collection.objects.link(o);me.materials.append(material('studio',(.85,.88,.92)))
for label,pos,power in [('Key',(-.35,-.5,.65),3.3),('Fill',(.4,-.25,.4),1.5),('Rim',(.15,.4,.6),2.2)]:
 l=bpy.data.lights.new(label,'AREA');l.energy=power;l.shape='DISK';l.size=.5;o=bpy.data.objects.new(label,l);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,.02,.15))-o.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('H4_camera',bpy.data.cameras.new('H4_camera'));s.collection.objects.link(cam);s.camera=cam;cam.data.type='ORTHO'
s.render.engine='CYCLES';s.cycles.samples=16;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=750;s.render.resolution_y=1050;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
def render(name,angle,inside=False):
 for o in chars+derived_decor+[cover,bpy.data.objects['H5_skirt_shell_clearance'],bpy.data.objects['H5_torso_rear_clearance']]:o.hide_render=inside
 a=math.radians(angle);target=Vector((0,.018,.141));cam.data.ortho_scale=.365;cam.location=target+Vector((math.sin(a),-math.cos(a),.16))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(PRE/(name+'.png'));bpy.ops.render.render(write_still=True);print('H5_RENDER_READY '+s.render.filepath,flush=True)
render('H5_front',28);render('H5_rear',155);render('H5_side',90);render('H5_internal',155,True)
for o in chars+derived_decor+shells:o.hide_render=False
a=math.radians(28);target=Vector((0,.018,.141));cam.location=target+Vector((math.sin(a),-math.cos(a),.16))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.file.pack_all();bpy.ops.object.select_all(action='DESELECT')
for o in chars+derived_decor+parts:o.hide_set(False);o.select_set(True)
bpy.context.view_layer.objects.active=cover
blend=OUT/'Jingjing_H5_closed_body_review_candidate.blend';glb=OUT/'Jingjing_H5_closed_body_review_candidate.glb';bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False);bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_apply=False,export_yup=True,export_animations=False)
report['outputs']=[{'file':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [blend,glb]];(EVI/'H5-source-assembly.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('H5_BODY_ASSEMBLY_READY',flush=True)
