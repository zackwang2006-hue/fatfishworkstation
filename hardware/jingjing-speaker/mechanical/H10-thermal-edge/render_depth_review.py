from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
d=np.load(ROOT/'evidence/R1_depth_rear20up.npz');a=d['source_depth_mm'].reshape(64,64);b=d['candidate_depth_mm'].reshape(64,64);delta=b-a
baseline=float(np.nanmin(a[np.isfinite(a)]));fig,axs=plt.subplots(1,3,figsize=(13,4.5))
for ax,arr,title in zip(axs,[a-baseline,b-baseline,delta],['Frozen P04 first surface','Candidate first surface','Actual depth difference']):
 im=ax.imshow(arr,origin='lower',cmap='viridis' if ax!=axs[2] else 'magma');fig.colorbar(im,ax=ax,label='mm');ax.set_title(title);ax.set_xlabel('64 samples across ~1.16mm ROI');ax.set_ylabel('64 samples across ~0.83mm ROI')
fig.suptitle('Rear +20deg | actual ray-cast geometry | 452/4096 changes | REVIEW ONLY, NOT CURRENT',fontsize=12);fig.tight_layout();fig.savefig(ROOT/'evidence/rear20up_depth_comparison.png',dpi=160);plt.close(fig)
