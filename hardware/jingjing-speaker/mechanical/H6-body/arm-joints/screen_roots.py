from pathlib import Path
import json,hashlib,numpy as np,trimesh
from shapely.geometry import Polygon,Point
from shapely import make_valid
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parent; H=R.parents[2]
front=R.parent/'joints/output/H6_torso_front_with_neck_lock.stl'
sources={s:R.parent/f'skin/output/parts/H6_{s}_sleeve_arm_connected_candidate.stl' for s in ['Left','Right']}
sources['front']=front
meshes={k:trimesh.load_mesh(v,process=True) for k,v in sources.items()}
def sec(mesh,x):
    p=mesh.section(plane_origin=[x,0,0],plane_normal=[1,0,0]);g=Polygon(); rings=[]
    if p:
        for c in p.discrete:
            a=Polygon(c[:,1:]);rings.append(c[:,1:].tolist())
            if not a.is_valid:a=make_valid(a)
            g=g.symmetric_difference(a)
    return g,rings
out={'sources':{k:{'path':str(p.relative_to(H)).replace('\\','/'),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bbox':meshes[k].bounds.tolist(),'volume_mm3':float(meshes[k].volume)} for k,p in sources.items()},'sections':[],'candidates':[]}
fig,axs=plt.subplots(2,3,figsize=(13,8),sharex=True,sharey=True)
for i,side in enumerate(['Left','Right']):
    sign=-1 if side=='Left' else 1
    for j,x0 in enumerate([24.01,25.5,28]):
        g,loops=sec(meshes[side],sign*x0);f,fl=sec(meshes['front'],sign*x0)
        out['sections'].append({'side':side,'x':sign*x0,'arm_contours_yz':loops,'front_contours_yz':fl})
        for poly,col in [(g,'#3768a9'),(f,'#db9235')]:
            for z in getattr(poly,'geoms',[poly]):
                if z.geom_type=='Polygon':
                    a=np.asarray(z.exterior.coords);axs[i,j].fill(a[:,0],a[:,1],color=col,alpha=.4)
                    for q in z.interiors:
                        a=np.asarray(q.coords);axs[i,j].fill(a[:,0],a[:,1],color='white')
        for y,z in [(0,191),(0,202)]:
            p=Point(y,z);out['candidates'].append({'side':side,'x':sign*x0,'y':y,'z':z,'arm_signed_material_margin_mm':g.boundary.distance(p) if g.contains(p) else -g.distance(p),'front_signed_material_margin_mm':f.boundary.distance(p) if f.contains(p) else -f.distance(p)})
            axs[i,j].plot(y,z,'ro');axs[i,j].text(y+.2,z,f'{z}',fontsize=8)
        axs[i,j].set_title(f'{side} x={sign*x0}');axs[i,j].set_xlim(-15,18);axs[i,j].set_ylim(178,218);axs[i,j].set_aspect('equal');axs[i,j].grid()
fig.tight_layout();fig.savefig(R/'evidence/root-sections.png',dpi=150)
(R/'evidence/root-sections.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out['candidates']))
