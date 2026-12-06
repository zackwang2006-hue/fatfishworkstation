from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent;PRE=ROOT/'preview';FONT='C:/Windows/Fonts/msyh.ttc'
def text(draw,xy,s,size=28,colour='#23334d'):draw.text(xy,s,font=ImageFont.truetype(FONT,size),fill=colour)
sheet=Image.new('RGB',(2000,1430),'#eef2f7');d=ImageDraw.Draw(sheet)
text(d,(30,15),'MECH-H2A · 保持认可外观，新增实际内部结构',36)
text(d,(30,64),'左：真实角色透明叠放　　右：X=0 实体剖面；角色表面仍未挖壳与打印化',26)
for i,name in enumerate(['H2A_assembly_under_approved_skin.png','H2A_section_X0.png']):
    im=Image.open(PRE/name).convert('RGB');im.thumbnail((1000,1200));sheet.paste(im,(i*1000+(1000-im.width)//2,110))
text(d,(30,1320),'蓝：独立后腔　灰蓝：承力框/安装柱　绿/蓝：PCB 包络　黄：两侧 9.5 mm 内衬声道',26)
text(d,(30,1368),'承力至鞋底尚未闭环；未验证稳定性、排线路由、打印、散热或声学。',27,'#a22e42')
sheet.save(PRE/'H2A_engineering_review.png')
parts=Image.new('RGB',(2000,1370),'#eef2f7');d=ImageDraw.Draw(parts)
text(d,(30,18),'H2A 内部构件 · 前侧 / 后盖检修',34)
for i,name in enumerate(['H2A_internal_front.png','H2A_internal_rear_service.png']):
    im=Image.open(PRE/name).convert('RGB');im.thumbnail((1000,1200));parts.paste(im,(i*1000+(1000-im.width)//2,85))
text(d,(30,1308),'全部来自实际 CAD；器件为明确标识的包络。后盖、声孔和格栅尚须接续装饰壳分件。',26)
parts.save(PRE/'H2A_internal_service_review.png')
print('H2A labelled reviews composed from actual final renders')
