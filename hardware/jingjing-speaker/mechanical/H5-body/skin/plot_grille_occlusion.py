from pathlib import Path
import json,numpy as np,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from matplotlib.colors import BoundaryNorm,ListedColormap
R=Path(__file__).resolve().parent;d=json.loads((R/'evidence/speaker-grille-source-occlusion.json').read_text());fig,axes=plt.subplots(1,2,figsize=(11,6.3));cmap=ListedColormap(['#b4272c','#f18737','#e3c34d','#82bdcf','#345e9a']);norm=BoundaryNorm([0,2,5,10,20,101],5)
for h in d['holes']:
 x,z=h['center_XZ'];dist=h['nearest_surface_distance_mm'];f=h['blocked_sample_counts_within_mm']['5']/h['sample_count'];axes[0].add_patch(Circle((x,z),1.2,fc=cmap(norm(100 if dist is None else min(dist,100))),ec='#28313a',lw=.35));axes[1].add_patch(Circle((x,z),1.2,fc=plt.cm.Reds(f),ec='#28313a',lw=.35))
 if h['center']['distance_mm']is not None and h['center']['distance_mm']<2:axes[0].text(x,z,str(h['index']),ha='center',va='center',fontsize=6,color='white')
for ax in axes:
 ax.set(xlim=(-21,21),ylim=(110,152),aspect='equal',xlabel='World X (mm)',ylabel='World Z (mm)');ax.add_patch(Circle((0,131),18.4,fill=False,ls='--',ec='#789',lw=.8));ax.grid(alpha=.15)
axes[0].set_title('Nearest decoration along +Y\n(red: <=2 mm; orange: 2-5 mm)');axes[1].set_title('Projected aperture occluded within 5 mm\n192 equal-area samples per hole')
fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=axes[0],fraction=.047,pad=.03,ticks=[1,3.5,7.5,15,60],label='Distance bin (mm)');fig.colorbar(plt.cm.ScalarMappable(norm=plt.Normalize(0,1),cmap='Reds'),ax=axes[1],fraction=.047,pad=.03,label='Blocked sample fraction')
fig.suptitle('H5: 109 physical grille holes; near-field source geometry screen',fontsize=14);fig.text(.5,.055,'Projected clear area: 450.89 / 491.70 mm² at 2 mm; 417.57 mm² at 5 mm; 333.70 mm² at 20 mm.\nRay-clear area is not acoustic effective area. Whale tail and ribbon remain unchanged.',ha='center',fontsize=10);fig.subplots_adjust(top=.84,bottom=.18,wspace=.3);fig.savefig(R/'preview/H5_grille_occlusion_review.png',dpi=180);plt.close(fig)
print('whole_holes_clear_5mm',sum(h['blocked_sample_counts_within_mm']['5']==0 for h in d['holes']))
