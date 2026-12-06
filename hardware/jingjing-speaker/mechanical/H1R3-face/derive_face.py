"""H1R3 face candidate: real local mesh edits plus matte painted-face materials."""
import bpy,bmesh,json,math,numpy as np,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent
for name in ['evidence','preview-low','output']:(ROOT/name).mkdir(parents=True,exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
s=bpy.context.scene;o=next(o for o in s.objects if o.type=='MESH' and o.get('source_object')=='Head');m=o.data
baseline=np.array([tuple(v.co) for v in m.vertices])*1000
components=json.loads((ROOT/'evidence/head-components.json').read_text())['meshes'];ids={i:c['id'] for c in components for i in c['indices']}
def material(name,color,emission=.10):
 mat=bpy.data.materials.new(name);mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=1;bs.inputs['Specular IOR Level'].default_value=0;bs.inputs['Emission Color'].default_value=tuple(x*emission for x in color)+(1,);bs.inputs['Emission Strength'].default_value=1;mat['style']='Matte painted anime figure; no glass or metallic eye';m.materials.append(mat);return len(m.materials)-1,mat
skin,_=material('H1R3_Painted_Skin',(.76,.59,.52),.16)
sclera,_=material('H1R3_Soft_Sclera',(.87,.85,.81),.16)
lash,_=material('H1R3_Ink_Upper_Lash',(.025,.018,.045),.12)
brow,_=material('H1R3_Soft_Brow',(.075,.055,.075),.12)
mouth,_=material('H1R3_Neutral_Mouth_Ink',(.17,.07,.075),.12)
highlight,_=material('H1R3_Small_Painted_Eye_Dot',(.88,.87,.83),.25)
iris,iris_mat=material('H1R3_Painted_Blue_Iris',(.08,.16,.3),.08)
colors=m.color_attributes.new(name='H1R3_FACE_PAINT',type='FLOAT_COLOR',domain='CORNER')
node=iris_mat.node_tree.nodes.new('ShaderNodeVertexColor');node.layer_name=colors.name;iris_mat.node_tree.links.new(node.outputs['Color'],iris_mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
eye_planes={}
for cid in [2,3,11,12]:
 ix=components[cid]['indices'];p=baseline[ix];a=np.column_stack([p[:,0],p[:,2],np.ones(len(p))]);eye_planes[cid]=np.linalg.lstsq(a,p[:,1],rcond=None)[0]
for i,v in enumerate(m.vertices):
 p=baseline[i].copy();x,y,z=p;cid=ids[i]
 if cid==0:
  # Reduce the real nose projection, not a lighting trick; no movement outside local face.
  w=math.exp(-(x/3.4)**2-((z-200.1)/3.6)**2)
  if y<-11.5:p[1]+=max(0,-11.5-y)*.82*w
  # Modest cheek volume and blunt chin, leaving ears, hair, neck and body intact.
  if y<0 and abs(x)<16 and z<203:
   p[0]*=1+.045*math.exp(-((z-196)/5)**2)*(1-math.exp(-(x/3.5)**2))
   p[2]+=.75*math.exp(-(x/5)**2-((z-189.7)/2.5)**2)
  w=math.exp(-(x/4.8)**4-((z-196)/2.6)**4)
  if y<-5:
   p[0]*=1-.24*w;p[2]=p[2]+(196-p[2])*.60*w;p[1]+=max(0,-11.8-p[1])*.65*w
 if cid in [2,3,11,12]:
  a,b,c=eye_planes[cid];plane=a*x+b*z+c;factor=.55 if cid in [2,3] else .22;p[1]=plane+(y-plane)*factor
 if cid in [6,13,14]:
  p[0]*=.76;p[2]=196+(z-196)*.32;p[1]+=1.0
 if cid in [17,19]:
  center=baseline[components[cid]['indices']].mean(0);p=center+(p-center)*.38
  ec=11 if x<0 else 12;a,b,c=eye_planes[ec];p[1]=a*p[0]+b*p[2]+c-.045
 v.co=p/1000
for poly in m.polygons:
 cid=ids[poly.vertices[0]];center=np.mean([baseline[i] for i in poly.vertices],axis=0)
 if cid==0 and abs(center[0])<19 and center[1]<1 and poly.material_index==0:poly.material_index=skin
 if poly.material_index==4:poly.material_index=skin
 if poly.material_index==1:poly.material_index=mouth
 if cid in [2,3]:poly.material_index=sclera
 if cid in [9,10]:poly.material_index=lash
 if cid in [7,8]:poly.material_index=brow
 if cid in [17,19]:poly.material_index=highlight
 if cid in [11,12]:
  poly.material_index=iris
  cx=-7.78 if cid==11 else 7.75
  for li in poly.loop_indices:
   p=np.array(m.vertices[m.loops[li].vertex_index].co)*1000;t=max(0,min(1,(p[2]-201.5)/6.4));col=np.array([.12,.27,.48])*(1-t)+np.array([.018,.032,.092])*t
   ellipse=((p[0]-cx)/.95)**2+((p[2]-204.8)/1.9)**2;blend=max(0,min(1,(1.3-ellipse)/.45));col=col*(1-blend)+np.array([.008,.016,.042])*blend;colors.data[li].color=tuple(col)+(1,)
  
# Remove lower duplicate eye sparkles and the independent white nose highlight patch.
removed=[i for c in [18,20,21] for i in components[c]['indices']]
before_edit=np.array([tuple(v.co) for v in m.vertices])*1000
bm=bmesh.new();bm.from_mesh(m);bm.verts.ensure_lookup_table();bmesh.ops.delete(bm,geom=[bm.verts[i] for i in removed],context='VERTS');bm.to_mesh(m);bm.free();m.update()
o['face_revision']='Local nose/lip/cheek/chin geometry, shallow eye surfaces, painted blue vertex-color irises; 3 detached sparkle patches removed'
o['candidate_status']='FACE_APPEARANCE_PENDING_USER_REVIEW'
delta=np.abs(before_edit-baseline);changed=np.where(delta.max(1)>1e-7)[0]
report={'status':'FACE_APPEARANCE_CANDIDATE_NOT_USER_ACCEPTED','source_blend':'../H1R2/output/Jingjing_H1R2_A2_appearance_candidate.blend','source_blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'head_vertices_before':len(baseline),'head_vertices_after':len(m.vertices),'head_vertices_moved_before_deletion':len(changed),'max_abs_coordinate_change_mm':delta.max(0).tolist(),'removed_components':[18,20,21],'removed_vertex_count':len(removed),'retained_eye_dots_components':[17,19],'body_skirt_shoes_modified':False,'limitations':['Candidate subject to close-up visual review, no claim of removing uncanny-valley response.','Face surface is not a printable shell or manufactured part.','Body unchanged is a geometric fact, not user approval or mechanical stability.']}
(ROOT/'evidence/face-edit-record.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
for view,angle in [('front',0),('threequarter',25)]:
 target=Vector((0,-.002,.216));a=math.radians(angle);cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((math.sin(a),-math.cos(a),0))*.65;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=650;s.render.resolution_y=650;s.cycles.samples=16;s.render.filepath=str(ROOT/'preview-low'/('R3_face_'+view+'.png'));bpy.ops.render.render(write_still=True)
for t in bpy.data.texts:t.use_module=False
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H1R3_face_preview.blend'),check_existing=False)
print('H1R3_FACE_PREVIEW_COMPLETE',report,flush=True)
