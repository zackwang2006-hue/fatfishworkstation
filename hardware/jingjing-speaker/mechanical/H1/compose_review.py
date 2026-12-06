"""Label/contact-sheet genuine Blender renders; never synthesize character pixels."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json
ROOT=Path(__file__).resolve().parent; PRE=ROOT/'preview'
FONT='C:/Windows/Fonts/msyh.ttc'
def fit(im,size):
    im=im.convert('RGB');im.thumbnail(size,Image.Resampling.LANCZOS);return im
def text(draw,xy,s,size=28,fill='#20314b'):draw.text(xy,s,font=ImageFont.truetype(FONT,size),fill=fill)
canvas=Image.new('RGB',(2400,1280),'#eef1f5');d=ImageDraw.Draw(canvas)
text(d,(36,22),'H1 · 基于原始角色网格的 Q 版派生',36)
text(d,(36,74),'脸、长蓝发、鳍耳、女仆服与围裙均来自作者模型；外观待确认，尚未工程挖壳。',25)
for i,(name,title) in enumerate([('front','前视图'),('side','侧视图'),('back','背视图')]):
    im=fit(Image.open(PRE/('H1_'+name+'.png')),(780,1040));x=i*800+(800-im.width)//2;canvas.paste(im,(x,155));text(d,(i*800+30,118),title,27)
text(d,(36,1218),'原角色：上善无形｜女仆设计：ZipZipPipe｜源 3D：ニケ / tegnike｜CC BY-NC-SA 4.0',22)
canvas.save(PRE/'H1_review_three_views.png')
compare=Image.new('RGB',(1600,1320),'#eef1f5');d=ImageDraw.Draw(compare)
text(d,(36,22),'同一角色网格 · 原模型与 H1 对照',34)
for i,(file,label) in enumerate([('SOURCE_front.png','原模型 / T 姿态 / 常规比例'),('H1_front.png','H1 / 收臂 / Q 版 / 高约 220 mm')]):
    im=fit(Image.open(PRE/file),(770,1090));compare.paste(im,(i*800+(800-im.width)//2,130));text(d,(i*800+35,82),label,25)
text(d,(35,1230),'保留 66 个来源网格、54,068 顶点及原 UV / 贴图；比例和姿态调整可由脚本重建。',23)
text(d,(35,1270),'H1 是真实三维网格派生。不是 AI 效果图，也不是已完成可打印外壳。',23)
compare.save(PRE/'H1_source_comparison.png')
overlay=Image.open(PRE/'H1_ENGINEERING_overlay.png').convert('RGB')
sheet=Image.new('RGB',(overlay.width,overlay.height+200),'#eef1f5');sheet.paste(overlay,(0,115));d=ImageDraw.Draw(sheet)
text(d,(25,14),'H1 × 旧工程包络 · 仅位置叠放参考',27)
text(d,(25,57),'未挖壳 / 未做无干涉判定 / 不可据此直接生产',23,fill='#9c283b')
text(d,(25,overlay.height+132),'绿：主板 65×55　黄：音频板 60×25　红：声腔 62×48×78 mm',20)
text(d,(25,overlay.height+166),'原身体内部网格尚未去除，壁厚、分件、密封与装配需后续重建。',20)
sheet.save(PRE/'H1_engineering_overlay_labeled.png')
print('Review sheets created from actual Blender renders.')
