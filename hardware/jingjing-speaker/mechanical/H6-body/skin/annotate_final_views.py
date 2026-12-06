from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,shutil
R=Path(__file__).resolve().parent;P=R/'preview';hist=R/'construction/render-without-annotation';hist.mkdir(parents=True,exist_ok=True);font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',24);small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
titles={'H6_hero':'H6 实体分件与涂装候选 · 透视','H6_front':'H6 实体分件与涂装候选 · 正面','H6_rear':'H6 实体分件与涂装候选 · 背面','H6_side':'H6 实体分件与涂装候选 · 侧面','H6_internal':'H6 内部观察 · 移开外观件显示工程组件','H6_exploded':'H6 角色实体分件展开 · P01–P13'}
names={'P01':'裙电子壳','P02':'前躯壳','P03':'后躯壳／上腰饰','P04':'曲盖／尾饰','P05':'可拆边框','P06':'左袖臂','P07':'右袖臂','P08':'左腿鞋','P09':'右腿鞋','P10':'脸颈核心','P11':'刘海／左前束','P12':'右前束','P13':'后发'}
for name,title in titles.items():
 p=P/(name+'.png');assert p.exists();shutil.copy2(p,hist/p.name);im=Image.open(p).convert('RGB');w,h=im.size;extra=160 if name=='H6_exploded' else 70;out=Image.new('RGB',(w,h+64+extra),(242,244,247));out.paste(im,(0,64));d=ImageDraw.Draw(out);d.text((24,18),title,font=font,fill=(20,35,60))
 if name=='H6_exploded':
  for a in json.loads((R/'evidence/exploded-parts-labels.json').read_text()):
   x,y=a['pixel'];y+=64;d.ellipse((x-23,y-17,x+23,y+17),fill=(18,40,70),outline=(220,230,245),width=2);d.text((x-19,y-12),a['id'],font=small,fill='white')
  for i,(key,text)in enumerate(names.items()):d.text((24+(i%4)*(w//4),h+78+(i//4)*24),key+' '+text,font=small,fill=(20,35,60))
 else:d.text((24,h+78),'真实实体＋涂装效果；未打印，外观及制造条件待核对。',font=small,fill=(40,55,75))
 out.save(p)
