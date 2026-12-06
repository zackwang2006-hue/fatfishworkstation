"""Label real old/new face renders; retain failed iterations separately."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
import json,hashlib
ROOT=Path(__file__).resolve().parent;PRE=ROOT/'preview-R3e-final'
font=lambda n:ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)
w=520;g=16;top=115;row_label=35;footer=145
im=Image.new('RGB',(w*2+g*3,top+(w+row_label)*2+footer),'#eef1f6');d=ImageDraw.Draw(im)
d.text((g,15),'H1R3e 脸部风格对照',font=font(29),fill='#182b45');d.text((g,56),'待用户核对 · 未宣称消除恐怖谷 · 身材也未获认可',font=font(20),fill='#8b3b2b')
for row,view in enumerate(['front','threequarter']):
 for col,(folder,prefix,label) in enumerate([('preview-low','OLD_face_','旧脸'),('preview-R3e-final','H1R3e_face_','R3e 候选')]):
  x=g+col*(w+g);y=top+row*(w+row_label);d.text((x,y),label+' · '+('正面' if view=='front' else '3/4'),font=font(21),fill='#253e5a');src=Image.open(ROOT/folder/(prefix+view+'.png')).convert('RGB');im.paste(src.resize((w,w),Image.Resampling.LANCZOS),(x,y+row_label))
y=top+2*(w+row_label)+12
lines=['同87mm正交视场、同光照与曝光；保留蓝眼、刘海、真实作者网格。','局部压低鼻唇、去鼻尖亮片、轻修脸颊下巴；浅暖白绘制脸与精细UV眼图。','仍有平涂感、虹膜偏灰等待核对点；不能据此认定外观或制造通过。','原角色：上善无形 · 女仆设计：ZipZipPipe · 3D：ニケ/tegnike · CC BY-NC-SA 4.0']
for j,line in enumerate(lines):d.text((g,y+j*27),line,font=font(17 if j==3 else 18),fill='#34445a')
im.save(PRE/'H1R3e_face_review_comparison.png')
files=[]
for p in sorted(ROOT.rglob('*')):
 if p.is_file() and p.name!='artifact-manifest.json' and '__pycache__' not in str(p):files.append({'file':str(p.relative_to(ROOT)).replace('\\','/'),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(ROOT/'artifact-manifest.json').write_text(json.dumps({'status':'R3E_FACE_CANDIDATE_PENDING_USER_REVIEW','primary':['output/Jingjing_H1R3e_face_candidate.blend','output/Jingjing_H1R3e_face_candidate.glb','preview-R3e-final/H1R3e_face_review_comparison.png','evidence/R3e-final-export-audit.json'],'failed_R3d_not_for_delivery':'failed-R3d-export/','files':files},ensure_ascii=False,indent=2),encoding='utf-8')
print('FACE_REVIEW_AND_MANIFEST_READY',len(files))
