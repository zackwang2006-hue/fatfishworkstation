"""Layout the real CAD renders without altering model appearance."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parent;P=R/'preview'
font=Path('C:/Windows/Fonts/msyh.ttc')
def f(n):return ImageFont.truetype(str(font),n)
canvas=Image.new('RGB',(1410,795),(238,242,247));d=ImageDraw.Draw(canvas)
d.text((18,12),'S2 配套支架：力学分析与实际 CAD 候选',font=f(28),fill=(26,43,67))
d.text((18,52),'内部骨架接头、调平及防滑尚未验收；脸部和身材仍待用户核对',font=f(20),fill=(163,61,32))
cols=[('S2_character_threequarter.png','正前侧：130×120 mm 低矮底座'),('S2_character_rear.png','后侧：背撑上孔的内框接头待做'),('S2_support_only.png','支架单独视图：配重在底座内')]
for i,(name,title) in enumerate(cols):
    x=15+i*465;d.text((x,84),title,font=f(19),fill=(26,43,67));im=Image.open(P/name).convert('RGB').resize((450,600),Image.Resampling.LANCZOS);canvas.paste(im,(x,112))
d.text((18,725),'四只可调脚须有效接地；计算依赖刚性内框连接，不能据渲染图认定站稳。',font=f(19),fill=(35,50,75))
d.text((18,755),'角色：上善无形 / ZipZipPipe / ニケ・tegnike · CC BY-NC-SA 4.0；支架为独立工程候选。',font=f(17),fill=(35,50,75))
canvas.save(P/'S2_support_review.png')
print(P/'S2_support_review.png')
