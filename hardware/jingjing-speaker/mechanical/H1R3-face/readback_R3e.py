"""Independent saved-final-file readback, including GLB binary vertex colors."""
import bpy,json,numpy as np,struct,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
final=Path(bpy.data.filepath);current={o['source_object']:np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices]) for o in bpy.context.scene.objects if o.type=='MESH' and 'source_object' in o}
src=ROOT.parent/'H1R2/output/Jingjing_H1R2_A2_appearance_candidate.blend'
with bpy.data.libraries.load(str(src),link=False) as (available,chosen):chosen.scenes=['R2_A2']
checks=[]
for o in chosen.scenes[0].objects:
 if o.type!='MESH' or 'source_object' not in o or o['source_object']=='Head':continue
 a=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices]);b=current[o['source_object']];same=np.array_equal(a,b);assert same;checks.append({'source':o['source_object'],'exact_coordinate_identity':same})
glb=ROOT/'output/Jingjing_H1R3e_face_candidate.glb';blob=glb.read_bytes();n=struct.unpack_from('<I',blob,12)[0];d=json.loads(blob[20:20+n]);start=20+n+8;colors=[]
for mesh in d['meshes']:
 for p in mesh['primitives']:
  name=d['materials'][p.get('material',0)]['name']
  if name not in ['H1R3_Painted_Skin','H1R3_Painted_Blue_Iris']:continue
  a=d['accessors'][p['attributes']['COLOR_0']];v=d['bufferViews'][a['bufferView']];nc=int(a['type'][-1]);typ={5126:'<f4',5121:'u1',5123:'<u2'}[a['componentType']];data=np.frombuffer(blob,dtype=typ,count=a['count']*nc,offset=start+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,nc);assert np.isfinite(data).all()
  if name=='H1R3_Painted_Blue_Iris':assert np.all(data==1), 'Fine texture must not be multiplied by rejected gradient colors'
  colors.append({'material':name,'COLOR_0_min':data.min(0).tolist(),'COLOR_0_max':data.max(0).tolist(),'all_finite':True})
report={'status':'SAVED_R3E_FILE_READBACK_PASS_VISUAL_REVIEW_PENDING','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'saved_blend_sha256':hashlib.sha256(final.read_bytes()).hexdigest(),'saved_glb_sha256':hashlib.sha256(blob).hexdigest(),'non_head_meshes_exactly_unchanged_count':len(checks),'checks':checks,'glb_binary_colors':colors,'notes':['Iris texture is multiplied by neutral white COLOR_0, not the failed R3d pupil gradient.','All non-Head character vertices exactly equal H1R2; no stability or appearance acceptance follows from this.']}
(ROOT/'evidence/R3e-saved-file-readback.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('R3E_SAVED_FILE_READBACK_PASS',len(checks),flush=True)
