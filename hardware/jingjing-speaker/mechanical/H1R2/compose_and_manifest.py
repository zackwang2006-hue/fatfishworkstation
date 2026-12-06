"""Label actual renders without changing geometry, then checksum artifacts."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib
ROOT=Path(__file__).resolve().parent;PRE=ROOT/'preview-final'
FONT=Path('C:/Windows/Fonts/msyh.ttc')
def font(size):return ImageFont.truetype(str(FONT),size)
def board(path,panels,title,footer):
 w=450;h=600;g=14;top=112;bottom=98;canvas=Image.new('RGB',(len(panels)*w+(len(panels)+1)*g,top+h+bottom),'#eef1f6');d=ImageDraw.Draw(canvas)
 d.text((g,14),title,font=font(27),fill='#18253c');d.text((g,53),'外观候选待用户核对  ·  真实 3D 渲染  ·  未打印 / 未制造验证',font=font(19),fill='#8a3b26')
 for i,(image,label) in enumerate(panels):
  x=g+i*(w+g);d.text((x,83),label,font=font(19),fill='#213754');im=Image.open(PRE/image).convert('RGB');im=im.resize((w,h),Image.Resampling.LANCZOS);canvas.paste(im,(x,top))
 for j,line in enumerate(footer):d.text((g,top+h+12+j*25),line,font=font(17),fill='#31435b')
 canvas.save(PRE/path)
board('H1R2_review_comparison.png',[
 ('OLD_H1_front.png','旧 H1 · 约220mm · 已否决比例'),('H1R2_A2_front.png','新 A2 · 约250mm · 正面'),('H1R2_A2_threequarter.png','新 A2 · 约250mm · 3/4'),('H1R2_A2_side.png','新 A2 · 约250mm · 侧面')],
 'H1R2 外观比例复核：从原作者模型重新派生',[
 '全部使用同一 300mm 正交视场与图像尺度；新旧均保留原作者网格与贴图。',
 '新 A2：恢复肩胸腰高度、收裙摆并露小腿、头部统一缩放；前发局部缩短外拨，腰带与围裙清晰。',
 '原角色：上善无形 · 女仆设计：ZipZipPipe · 3D：ニケ / tegnike · CC BY-NC-SA 4.0；非可打印壳体。'])
board('H1R2_three_views.png',[
 ('H1R2_A2_front.png','新 A2 · 正面'),('H1R2_A2_side.png','新 A2 · 侧面'),('H1R2_A2_rear.png','新 A2 · 背面')],
 'H1R2 A2 角色三视图',[
 '外包络约104.6 × 103.9 × 250.0mm（含发梢与鲸尾），不是内部可用空间。',
 '原角色：上善无形 · 女仆设计：ZipZipPipe · 3D：ニケ / tegnike · CC BY-NC-SA 4.0。',
 '角色皮肤尚未挖壳，未验证壁厚、装配、稳定性和声学；不叠放硬件，不表示可制造。'])
rows=[]
for p in sorted(ROOT.rglob('*')):
 if p.is_file() and p.name!='artifact-manifest.json' and '__pycache__' not in str(p):
  rows.append({'file':str(p.relative_to(ROOT)).replace('\\','/'),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
manifest={'status':'APPEARANCE_CANDIDATE_PENDING_USER_REVIEW','all_files':rows,'final_primary_files':['output/Jingjing_H1R2_A2_appearance_candidate.blend','output/Jingjing_H1R2_A2_appearance_candidate.glb','preview-final/H1R2_review_comparison.png','preview-final/H1R2_three_views.png'],'retained_intermediate_blends_do_not_repackage_as_final':['output/H1R2_low_preview_candidates.blend','output/H1R2_A2_preview.blend'],'not_claimed':['printability','hardware installation fit','acoustic validation','user acceptance']}
(ROOT/'artifact-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('BOARDS_AND_MANIFEST_COMPLETE',len(rows))
