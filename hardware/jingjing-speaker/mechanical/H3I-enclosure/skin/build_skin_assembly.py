"""Uniform-scale R3e, real rear window subtraction, transition skin and CAD assembly.
Open author meshes remain decorative assets, not qualified printable shells.
"""
import bpy,bmesh,numpy as np,json,math,struct,hashlib
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parent;CAD=ROOT.parent;OUT=ROOT/'output';PRE=ROOT/'preview';EVI=ROOT/'evidence'
for p in [OUT,PRE,EVI]:p.mkdir(exist_ok=True)
P=json.loads((CAD/'parameters.json').read_text());REPORT=json.loads((CAD/'cad-report.json').read_text());assert REPORT['parameter_sha256']==hashlib.sha256((CAD/'parameters.json').read_bytes()).hexdigest()
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
s=bpy.context.scene;s.name='H3I_I1_skin_assembly_candidate';sourcefile=Path(bpy.data.filepath)
source_sha=hashlib.sha256(sourcefile.read_bytes()).hexdigest();assert source_sha=='eb7f20659c340bf0b059ed95bae07159480ed54063d601883b2d9a61d977d413'
chars=[o for o in s.objects if o.type=='MESH' and 'source_object' in o];baselines={};scale=P['character_scale']
for o in chars:
 mat=o.matrix_world.copy()
 for v in o.data.vertices:v.co=(mat@v.co)*scale
 o.matrix_world=Matrix.Identity(4);o['character_uniform_scale']=scale;o['manufacturing_status']='DECORATIVE_SKIN_NOT_PRINT_QUALIFIED'
 baselines[o['source_object']]=np.array([tuple(v.co) for v in o.data.vertices])*1000
for ob in list(s.objects):
 if ob not in chars:bpy.data.objects.remove(ob,do_unlink=True)

def prism(z0,z1,h0,h1,y0,y1):
 slope=(h1-h0)/(z1-z0)
 return [(Vector((0,0,z0/1000)),Vector((0,0,-1))),(Vector((0,0,z1/1000)),Vector((0,0,1))),(Vector((0,y0/1000,0)),Vector((0,-1,0))),(Vector((0,y1/1000,0)),Vector((0,1,0))),(Vector((h0/1000,0,z0/1000)),Vector((1,0,-slope))),(Vector((-h0/1000,0,z0/1000)),Vector((-1,0,-slope)))]
windows=[prism(86,128,34,34,0,45),prism(128,140,34,22,0,45),prism(140,178,22,18,0,45)]
core=prism(80,164,24,24,-15,26)
def cut_inside(bm,planes):
 for co,no in planes:
  bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-8,plane_co=co,plane_no=no,clear_inner=False,clear_outer=False)
 doomed=[f for f in bm.faces if all((f.calc_center_median()-co).dot(no)<=1e-8 for co,no in planes)]
 n=len(doomed)
 if doomed:bmesh.ops.delete(bm,geom=doomed,context='FACES')
 return n
edits=[]
for o in chars:
 name=o['source_object'];v=baselines[name];mn=v.min(0);mx=v.max(0)
 if mx[2]<80 or mn[2]>178 or mx[0]<-35 or mn[0]>35 or mx[1]<0:continue
 if name=='Head':continue
 bm=bmesh.new();bm.from_mesh(o.data);start_v=len(bm.verts);start_f=len(bm.faces);removed=0
 for pl in windows:removed+=cut_inside(bm,pl)
 core_removed=cut_inside(bm,core) if name=='Body' else 0
 loose=[v for v in bm.verts if not v.link_faces]
 if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free();o.data.update()
 o['rear_window_cut']='Actual mesh faces removed in bounded rear service volume; UV interpolated by bmesh'
 if name in ['Spring_60_whale_tail','Spring_61_ribbon_left_loop','Spring_62_ribbon_right_loop','Spring_63_ribbon_left_tail','Spring_64_ribbon_right_tail']:o['decor_attachment']='Remaining outer decoration requires service-cover attachment engineering'
 edits.append({'source':name,'vertices_before':start_v,'faces_before':start_f,'vertices_after':len(o.data.vertices),'faces_after':len(o.data.polygons),'rear_window_removed_split_faces':removed,'hidden_core_removed_split_faces':core_removed})

def material(name,color,metallic=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;bs=m.node_tree.nodes['Principled BSDF'];bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=.72;bs.inputs['Metallic'].default_value=metallic;return m
navy=material('H3I_navy_transition_skin',(.025,.055,.15))
# Exterior rear skin rays at the window boundary form a real (unqualified) transition strip.
data=np.load(ROOT/'input/R3e_actual_meshes.npz');md=json.loads((ROOT/'input/R3e_actual_meshes.json').read_text());tri=[]
for name in ['Body','Spring_59_skirt']:
 r=next(x for x in md['meshes'] if x['source']==name);tri.append(data[r['key']+'_vertices'][data[r['key']+'_faces']]*scale)
tri=np.concatenate(tri);xz=tri[:,:,[0,2]];u=xz[:,1]-xz[:,0];w=xz[:,2]-xz[:,0];det=u[:,0]*w[:,1]-u[:,1]*w[:,0];valid=np.abs(det)>1e-9;den=np.where(valid,det,1)
def rear_y(x,z):
 q=np.array([x,z])-xz[:,0];b=(q[:,0]*w[:,1]-q[:,1]*w[:,0])/den;c=(u[:,0]*q[:,1]-u[:,1]*q[:,0])/den;hit=valid&(b>=-1e-7)&(c>=-1e-7)&(b+c<=1+1e-7)
 if not hit.any():return None
 y=tri[:,0,1]+b*(tri[:,1,1]-tri[:,0,1])+c*(tri[:,2,1]-tri[:,0,1]);return float(y[hit].max())
A=np.array([[-34,86],[34,86],[34,128],[22,140],[18,178],[-18,178],[-22,140],[-34,128]],float)
B=np.array([[-38,82],[38,82],[38,128],[28,140],[28,182],[-28,182],[-28,140],[-38,128]],float)
aa=[];bb=[];anchor_fallback=[]
for i in range(8):
 j=(i+1)%8;n=max(2,int(np.ceil(np.linalg.norm(A[j]-A[i])/.8)))
 for k in range(n):
  t=k/n;p=A[i]*(1-t)+A[j]*t;b=B[i]*(1-t)+B[j]*t;y=rear_y(*p);original=p.copy()
  if y is None:
   for shift in np.arange(.25,8.01,.25):
    xx=np.sign(p[0])*max(0,abs(p[0])-shift);y=rear_y(xx,p[1])
    if y is not None:p[0]=xx;break
   anchor_fallback.append({'original_XZ':original.tolist(),'used_XZ':p.tolist(),'no_surface':y is None})
  if y is None:y=0
  aa.append([p[0],y,p[1]]);bb.append([b[0],28,b[1]])
aa=np.array(aa);bb=np.array(bb);n=len(aa);vertices=np.vstack([aa,bb,aa-[0,1.2,0],bb-[0,1.2,0]])/1000;faces=[]
for i in range(n):
 j=(i+1)%n;faces.extend([(i,j,n+j,n+i),(2*n+j,2*n+i,3*n+i,3*n+j),(i,2*n+i,2*n+j,j),(n+j,3*n+j,3*n+i,n+i)])
mesh=bpy.data.meshes.new('transition_strip_mesh');mesh.from_pydata(vertices.tolist(),[],faces);mesh.update();ob=bpy.data.objects.new('SKIN_rear_transition_adapter_candidate',mesh);s.collection.objects.link(ob);mesh.materials.append(navy);ob['role']='1.2mm closed transition-skin strip; original decorative skin join is not print-qualified';adapter=ob
bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()

def import_binary_stl(path):
 raw=path.read_bytes();count=struct.unpack_from('<I',raw,80)[0];assert len(raw)==84+50*count
 dt=np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attr','<u2')]);arr=np.frombuffer(raw,dtype=dt,offset=84,count=count);vv,inv=np.unique(arr['vertices'].reshape(-1,3),axis=0,return_inverse=True);me=bpy.data.meshes.new(path.stem+'_mesh');me.from_pydata((vv/1000).tolist(),[],inv.reshape(-1,3).tolist());me.update();obj=bpy.data.objects.new(path.stem,me);s.collection.objects.link(obj);return obj
parts=[];helpers=[]
for row in REPORT['parts']:
 o=import_binary_stl(CAD/'output/stl'/(row['name']+'.stl'));o['cad_source']=row['name'];o['kind']=row['kind'];o['physical_scale']=1.0;o['notes']=row.get('note','');o.data.materials.append(material('CAD_'+row['name'],row['color'],.65 if (row.get('density_g_cm3') or 0)>2 else 0))
 if row['kind'] in ['keepout','reservation','clearance']:o.hide_render=True;o.hide_set(True);helpers.append(o)
 else:parts.append(o)
# Exterior occlusion checks use actual altered source meshes, independent of CAD solids.
chartri=[]
for o in chars:
 o.data.calc_loop_triangles();v=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices])*1000;f=np.array([tuple(t.vertices) for t in o.data.loop_triangles]);chartri.append((o['source_object'],v[f]))
def rayhits(x,z,y0=44.05,y1=130):
 hits=[]
 for name,t in chartri:
  p=t[:,:,[0,2]];u=p[:,1]-p[:,0];w=p[:,2]-p[:,0];dd=u[:,0]*w[:,1]-u[:,1]*w[:,0];ok=np.abs(dd)>1e-8;q=np.array([x,z])-p[:,0];dn=np.where(ok,dd,1);b=(q[:,0]*w[:,1]-q[:,1]*w[:,0])/dn;c=(u[:,0]*q[:,1]-u[:,1]*q[:,0])/dn;ok&=(b>=0)&(c>=0)&(b+c<=1);yy=t[:,0,1]+b*(t[:,1,1]-t[:,0,1])+c*(t[:,2,1]-t[:,0,1]);ys=yy[ok&(yy>y0)&(yy<y1)]
  if len(ys):hits.append({'mesh':name,'nearest_Y_mm':float(ys.min())})
 return hits
acoustic=REPORT['acoustic_geometry'];holehits=[];venthits=[]
for x,z in acoustic['grille_hole_centres_xz']:
 h=rayhits(x,z)
 if h:holehits.append({'X':x,'Z':z,'hits':h})
for v in acoustic['vents']:
 h=rayhits(v['x'],v['z'])
 if h:venthits.append({'X':v['x'],'Z':v['z'],'zone':v['zone'],'hits':h})
toolhits=[{'X':x,'Z':z,'hits':rayhits(x,z,56,106)} for x,z in P['support_interface']['centres_xz']]

def export_stl(o,path):
 o.data.calc_loop_triangles();ts=o.data.loop_triangles
 with path.open('wb') as f:
  f.write(b'H3I transition skin candidate, mm'.ljust(80,b' '));f.write(struct.pack('<I',len(ts)))
  for t in ts:
   v=[(o.matrix_world@o.data.vertices[i].co)*1000 for i in t.vertices];normal=(v[1]-v[0]).cross(v[2]-v[0]).normalized();f.write(struct.pack('<12fH',*normal,*v[0],*v[1],*v[2],0))
export_stl(adapter,OUT/'SKIN_rear_transition_adapter_candidate.stl')
report={'status':'REAL_REAR_WINDOW_AND_ASSEMBLY_CANDIDATE_NOT_PRINT_OR_FULL_FIT_RELEASE','source_R3e_sha256':source_sha,'CAD_parameter_sha256':REPORT['parameter_sha256'],'uniform_character_scale':scale,'physical_CAD_scale':1,'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'window_XZ':A.tolist(),'cut_Y_range_mm':[0,45],'hidden_body_core_trim':{'X':[-24,24],'Y':[-15,26],'Z':[80,164]},'mesh_edits':edits,'adapter':{'wall_Y_mm':1.2,'target_bezel_front_Y':28,'anchors':n,'anchor_fallbacks':anchor_fallback,'qualification':'Separate closed strip; weld/overlap to open decorative skin still requires engineering repair and DFM.'},'grille_exterior_center_rays_total':len(acoustic['grille_hole_centres_xz']),'grille_exterior_center_rays_occluded':holehits,'vent_exterior_center_rays_occluded':venthits,'M3_tool_center_rays':toolhits,'notes':['Head mesh shape and UV are only uniformly scaled. No new face iteration.','All PCB/speaker/standard holes and CAD hardware remain unscaled.','Remaining decorative hair or tail outside cover may occlude hole-center rays; explicitly listed.','Rays test centers only, not full open area or acoustic/thermal performance.','Current native PCB component layout remains incomplete; envelope fit is not full assembly clearance.','Decorative meshes remain nonwatertight and cannot be advertised as a final printable housing.']}
(EVI/'skin-integration-preview.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

# Studio is explicitly not product geometry.
floor=bpy.data.meshes.new('H3I_STUDIO_FLOOR');floor.from_pydata([(-1,-1,-.0155),(1,-1,-.0155),(1,1,-.0155),(-1,1,-.0155)],[],[(0,1,2,3)]);o=bpy.data.objects.new('H3I_STUDIO_NOT_PRODUCT',floor);s.collection.objects.link(o);floor.materials.append(material('H3I_studio_floor',(.85,.88,.92)))
for label,pos,power in [('Key',(-.35,-.5,.65),3.3),('Fill',(.4,-.25,.4),1.5),('Rim',(.15,.4,.6),2.2)]:
 light=bpy.data.lights.new(label,'AREA');light.energy=power;light.shape='DISK';light.size=.5;o=bpy.data.objects.new(label,light);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,.02,.15))-o.location).to_track_quat('-Z','Y').to_euler()
camera=bpy.data.objects.new('H3I_camera',bpy.data.cameras.new('H3I_camera'));s.collection.objects.link(camera);s.camera=camera;camera.data.type='ORTHO';camera.data.ortho_scale=.355
s.render.engine='CYCLES';s.cycles.samples=16;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=700;s.render.resolution_y=900;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
def render(label,angle,internal=False):
 for o in chars+[adapter]:o.hide_render=internal
 a=math.radians(angle);target=Vector((0,.018,.145));camera.location=target+Vector((math.sin(a),-math.cos(a),.16))*.8;camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(PRE/(label+'.png'));bpy.ops.render.render(write_still=True);print('H3I_PREVIEW_READY '+s.render.filepath,flush=True)
render('H3I_front_threequarter',28);render('H3I_rear_threequarter',155);render('H3I_internal_skin_removed',155,True)
for o in chars+[adapter]:o.hide_render=False
for t in bpy.data.texts:t.use_module=False
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'H3I_I1_skin_assembly_preview.blend'),check_existing=False)
print('H3I_REAL_SKIN_WINDOW_ASSEMBLY_READY',len(edits),'edited meshes',len(holehits),'grille ray occluders',len(venthits),'vent occluders',flush=True)
