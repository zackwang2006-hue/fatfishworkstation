from pathlib import Path
import json,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
R=Path(__file__).resolve().parent;old=json.loads((R/'evidence/speaker-grille-source-occlusion.json').read_text());new=json.loads((R/'evidence/speaker-grille-source-occlusion-new.json').read_text());fig,axes=plt.subplots(1,2,figsize=(10,6))
for ax,d,title in zip(axes,[old,new],['Previous 109 holes: near-field obstructions','Revised 81 holes: clear within 5 mm']):
 for h in d['holes']:
  frac=h['blocked_sample_counts_within_mm']['5']/h['sample_count'];ax.add_patch(Circle(h['center_XZ'],1.2,facecolor=plt.cm.Reds(.3+.7*frac)if frac>0 else'#2f8790',edgecolor='#203743',linewidth=.35))
 ax.add_patch(Circle((0,131),18.4,fill=False,linestyle='--',color='#789'));ax.set(xlim=(-21,21),ylim=(110,152),aspect='equal',xlabel='World X (mm)',ylabel='World Z (mm)',title=title);ax.grid(alpha=.15)
fig.suptitle('Curved service cover: real aperture relocation; ornament unchanged',fontsize=14);fig.text(.5,.05,'81 x diameter 2.4 mm | minimum nominal web 0.8 mm | projected area 365.39 mm² (-25.69%)\n15,552 aperture samples clear within 5 mm along +Y. Acoustic response remains untested.',ha='center',fontsize=10);fig.subplots_adjust(top=.85,bottom=.18,wspace=.25);fig.savefig(R/'preview/H5_grille_revision_review.png',dpi=180);plt.close(fig)
