"""Read-only Blender/GLB embedded-resource audit, run only with Blender background."""
import bpy,json,struct,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent;p=R/'skin/output/Jingjing_H4_slim_review_candidate.blend';q=p.with_suffix('.glb')
before=hashlib.sha256(p.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
images=[]
for im in bpy.data.images:
 if im.source in ['FILE','TILED','MOVIE','SEQUENCE'] and im.users:
  images.append(dict(name=im.name,source=im.source,users=im.users,packed=bool(im.packed_file) or bool(len(im.packed_files)),path=im.filepath))
assert hashlib.sha256(p.read_bytes()).hexdigest()==before
data=q.read_bytes();magic,ver,n=struct.unpack_from('<III',data);assert magic==0x46546c67 and ver==2 and n==len(data)
jn,jt=struct.unpack_from('<II',data,12);assert jt==0x4e4f534a;d=json.loads(data[20:20+jn])
external=[x.get('uri') for x in d.get('images',[])+d.get('buffers',[]) if x.get('uri') and not x['uri'].startswith('data:')]
rep=dict(status='EMBEDDED_ASSET_PORTABILITY_SUBSET',background=bpy.app.background,autoexec=bpy.context.preferences.filepaths.use_scripts_auto_execute,blend_sha256=before,glb_sha256=hashlib.sha256(data).hexdigest(),blender_images=images,all_used_file_images_packed=all(x['packed'] for x in images),external_glb_uris=external,glb_images=len(d.get('images',[])),glb_buffers=len(d.get('buffers',[])),limits=['This audit verifies embedded media resources and unchanged source files, not complete factory CAD or physical performance.'])
(R/'asset-portability-review.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2),encoding='utf-8');assert rep['all_used_file_images_packed'] and not external
print('H4_ASSET_PORTABILITY_PASS',len(images),rep['glb_images'])
