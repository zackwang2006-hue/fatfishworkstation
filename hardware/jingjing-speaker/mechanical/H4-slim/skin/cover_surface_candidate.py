"""Fit a rear service-panel candidate to measured original rear skin, no source cut."""
from pathlib import Path
import importlib.util,json,numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.ndimage import gaussian_filter
ROOT=Path(__file__).resolve().parent
# Import probe definitions only, without rerunning output work.
scope={'__file__':str(ROOT/'probe_compact.py')};text=(ROOT/'probe_compact.py').read_text();exec(compile(text.split('boards=[]')[0],str(ROOT/'probe_compact.py'),'exec'),scope)
cross=scope['cross'];section=scope['section']
z=np.linspace(78,162,85);t=np.linspace(-1,1,61)
width=np.interp(z,[78,82,90,102,110,132,146,151,154,158,162],[25,29,33,33,30,25,21,18,14,12.5,10.5])
X=t[None,:]*width[:,None];Z=np.broadcast_to(z[:,None],X.shape);Y=np.array([[cross(float(zz),float(xx))['rear'] for xx in xs] for zz,xs in zip(z,X)],float);assert np.isfinite(Y).all()
# Smooth sampling noise but always remain 0.5..2.5mm rear of measured skin.
outer=np.clip(gaussian_filter(Y,sigma=(1.1,1.0))+.9,Y+.5,Y+2.5)
verts=np.stack([X,outer,Z],axis=-1).reshape(-1,3)
faces=[]
for i in range(len(z)-1):
 for j in range(len(t)-1):
  a=i*len(t)+j;b=a+1;c=a+len(t);d=c+1;faces.extend([[a,c,b],[b,c,d]])
boundary=np.vstack([np.stack([X[0],outer[0],Z[0]],axis=1),np.stack([X[1:,-1],outer[1:,-1],Z[1:,-1]],axis=1),np.stack([X[-1,-2::-1],outer[-1,-2::-1],Z[-1,-2::-1]],axis=1),np.stack([X[-2:0:-1,0],outer[-2:0:-1,0],Z[-2:0:-1,0]],axis=1)])
report={'status':'CURVED_REAR_SERVICE_PANEL_SURFACE_CANDIDATE_NOT_CUT_OR_APPROVED','coordinates':'world mm X right/Y rear/Z up','source_character_uniform_scale':1.2,'source_geometry_unchanged':True,'domain_Z':[78,154],'halfwidth_profile':[[float(a),float(b)] for a,b in zip(z,width)],'method':'At each XZ use actual rear-most Body/skirt triangle crossing (hair/tail excluded), smooth with constrained rear allowance. This preserves original rear folds rather than a planar cuboid.','rear_allowance_Y_mm':[float((outer-Y).min()),float((outer-Y).max())],'Y_surface_range_mm':[float(outer.min()),float(outer.max())],'vertices_mm':verts.tolist(),'triangles':faces,'boundary_xyz_mm':boundary.tolist(),'source_rear_grid_Y_mm':Y.tolist(),'grid_shape':list(X.shape),'suggested_shell_Y_thickness_mm':1.6,'limits':['This is a surface/layout candidate only. No source mesh has been cut.','1.6mm Y thickness is a starting value, not verified normal wall thickness.','Original internal skin layers need exact removal only after closed engineering shell validation.','Speaker rear duct, grille, vents, screws and full service removal path remain coordinated engineering work.']}
report['domain_Z']=[float(z.min()),float(z.max())]
(ROOT/'evidence/curved-cover-surface-candidate.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
np.savez_compressed(ROOT/'evidence/curved-cover-surface-candidate.npz',vertices=verts,faces=np.array(faces,dtype=np.int32),boundary=boundary,source_rear_Y=Y)
fig=plt.figure(figsize=(13,6));ax=fig.add_subplot(121,projection='3d');ax.plot_surface(X,outer,Z,color='#183f79',alpha=.9,linewidth=0,rstride=2,cstride=2);ax.plot(*boundary.T,color='#ffaf3d',lw=2);ax.set(xlabel='X mm',ylabel='Y rear mm',zlabel='Z mm',title='Curved cover on actual rear skin +0.5..2.5 mm');ax.view_init(elev=14,azim=55);ax.set_box_aspect((60,35,76))
ax2=fig.add_subplot(122)
for x in [0,15,25]:
 vals=[]
 for zz in z:
  c=cross(float(zz),x)
  vals.append(c['rear'])
 ax2.plot(vals,z,label=f'Actual rear X={x} mm',lw=1.3)
ax2.plot(outer[:,len(t)//2],z,'--',label='Cover center outer',color='#0a244d');ax2.set(xlabel='Y rear mm',ylabel='Z mm',title='Source contour retained; no flat rear box');ax2.legend();ax2.grid(alpha=.2);ax2.set_aspect('equal')
fig.tight_layout();fig.savefig(ROOT/'preview/curved-cover-boundary-candidate.png',dpi=145)
print('CURVED_PANEL',json.dumps({k:report[k] for k in ['domain_Z','rear_allowance_Y_mm','Y_surface_range_mm','grid_shape']}))
