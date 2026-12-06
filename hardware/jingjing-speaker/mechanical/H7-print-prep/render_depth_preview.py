"""Software depth-buffer orthographic render of actual delivered STL triangles."""
from pathlib import Path
import json, math
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parent
parts=json.loads((R/'coupon-manifest.json').read_text(encoding='utf-8'))['parts']+json.loads((R/'coupon-addendum-manifest.json').read_text(encoding='utf-8'))['parts']
parts.sort(key=lambda x:x['id'])
def font(n):return ImageFont.truetype('C:/Windows/Fonts/arial.ttf',n)
def render(m,W=780,H=310):
 cam=np.array([.48,-.72,.70]);cam/=np.linalg.norm(cam)
 right=np.cross([0,0,1],cam);right/=np.linalg.norm(right);up=np.cross(cam,right)
 mat=np.array([right,up,cam]).T
 p=m.vertices@mat;lo=p[:,:2].min(axis=0);hi=p[:,:2].max(axis=0);c=(lo+hi)/2
 scale=min((W-50)/(hi[0]-lo[0]),(H-40)/(hi[1]-lo[1]))
 p[:,:2]=(p[:,:2]-c)*scale;p[:,0]+=W/2;p[:,1]=H/2-p[:,1]
 zbuf=np.full((H,W),-np.inf);rgb=np.empty((H,W,3),np.uint8);rgb[:]=[246,248,251]
 light=np.array([-.2,-.5,.84]);light/=np.linalg.norm(light)
 for fi,face in enumerate(m.faces):
  n=m.face_normals[fi]
  if n@cam<=1e-9:continue
  q=p[face];x0=max(0,int(math.floor(q[:,0].min())));x1=min(W-1,int(math.ceil(q[:,0].max())));y0=max(0,int(math.floor(q[:,1].min())));y1=min(H-1,int(math.ceil(q[:,1].max())))
  if x0>x1 or y0>y1:continue
  xx,yy=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5)
  a,b,cq=q;den=(b[1]-cq[1])*(a[0]-cq[0])+(cq[0]-b[0])*(a[1]-cq[1])
  if abs(den)<1e-10:continue
  w0=((b[1]-cq[1])*(xx-cq[0])+(cq[0]-b[0])*(yy-cq[1]))/den
  w1=((cq[1]-a[1])*(xx-cq[0])+(a[0]-cq[0])*(yy-cq[1]))/den;w2=1-w0-w1
  zz=w0*a[2]+w1*b[2]+w2*cq[2];z=zbuf[y0:y1+1,x0:x1+1]
  ok=(w0>=-1e-8)&(w1>=-1e-8)&(w2>=-1e-8)&(zz>z)
  z[ok]=zz[ok];col=np.array([60,135,183])*(.46+.54*max(0,float(n@light)))
  rgb[y0:y1+1,x0:x1+1][ok]=col.astype(np.uint8)
 return Image.fromarray(rgb)
cw,ch=800,380;im=Image.new('RGB',(cw*3,130+ch*5+80),'#f6f8fb');d=ImageDraw.Draw(im)
d.text((45,20),'H7  |  15 ACTUAL CAD CALIBRATION COUPONS',font=font(34),fill='#17344b')
d.text((45,70),'Not printed / not fit-approved. STEP + one connected closed STL per numbered coupon.',font=font(23),fill='#425568')
for i,p in enumerate(parts):
 x=(i%3)*cw;y=130+(i//3)*ch
 d.text((x+25,y),p['id']+'  '+p['name'].replace('_',' '),font=font(24),fill='#17344b')
 m=trimesh.load_mesh(R/p['stl']['path'],process=True)
 im.paste(render(m),(x+10,y+35))
 d.text((x+25,y+348),f"{len(p['features'])} feature group(s) | actual dimensions in coupon manifest",font=font(17),fill='#536b7a')
d.text((45,im.height-65),'Radial/per-side c = 0.15 / 0.20 / 0.25 / 0.30 / 0.40 mm. C10 is total slit width, not radial clearance.',font=font(23),fill='#17344b')
(R/'preview').mkdir(exist_ok=True);im.save(R/'preview/H7_coupon_overview_current.png')
print('Depth-buffer actual STL preview complete')
