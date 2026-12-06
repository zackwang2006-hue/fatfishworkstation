"""Actual STL orthographic engineering preview, no UI and no synthetic image."""
from pathlib import Path
import json
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
ROOT=Path(__file__).resolve().parent
d=json.loads((ROOT/'coupon-manifest.json').read_text(encoding='utf-8'))
fig=plt.figure(figsize=(16,12),facecolor='#f6f8fb')
for i,p in enumerate(d['parts']):
    m=trimesh.load_mesh(ROOT/p['stl']['path'],process=True)
    ax=fig.add_subplot(4,3,i+1,projection='3d',proj_type='ortho')
    normals=m.face_normals; light=np.array([-.2,-.35,.92]); intensity=np.clip(normals@light,.12,1)
    colors=np.array([.18,.47,.69])[None,:]*(.45+.55*intensity[:,None])
    coll=Poly3DCollection(m.triangles,facecolors=colors,edgecolor='none',linewidth=0)
    ax.add_collection3d(coll); lo,hi=m.bounds; c=(lo+hi)/2; span=max(hi-lo)*.54
    ax.set_xlim(c[0]-span,c[0]+span);ax.set_ylim(c[1]-span,c[1]+span);ax.set_zlim(c[2]-span*.4,c[2]+span*.4)
    ax.set_box_aspect([1,1,.8]);ax.view_init(elev=42,azim=-70);ax.set_axis_off()
    ax.set_title(p['id']+'  '+p['name'].replace('_',' '),fontsize=10,pad=-1)
fig.suptitle('H7 CALIBRATION COUPONS | Actual STL geometry | Not printed / not fit-approved',fontsize=15,y=.98)
fig.text(.5,.015,'Five clearance candidates: radial / per-side 0.15 / 0.20 / 0.25 / 0.30 / 0.40 mm. C10 uses total slit width. Each STL is one connected body.',ha='center',fontsize=10)
fig.subplots_adjust(left=.01,right=.99,bottom=.04,top=.93,wspace=.0,hspace=.08)
(ROOT/'preview').mkdir(exist_ok=True)
fig.savefig(ROOT/'preview/H7_coupon_overview.png',dpi=180,facecolor=fig.get_facecolor());plt.close(fig)
print('Actual STL overview complete')
