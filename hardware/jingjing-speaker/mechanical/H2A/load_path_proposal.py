"""Draw the explicitly unbuilt H2B ground-load path against actual lower-body mesh."""
from pathlib import Path
import json,numpy as np,trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT=Path(__file__).resolve().parent;(ROOT/'preview').mkdir(exist_ok=True)
data=np.load(ROOT/'input/H1_character_meshes.npz');info=json.loads((ROOT/'input/H1_character_meshes.json').read_text(encoding='utf-8'))
row=next(r for r in info['meshes'] if r['source']=='Body');vertices=data[row['key']+'_vertices'];faces=data[row['key']+'_faces'];mesh=trimesh.Trimesh(vertices,faces,process=False)
plt.rcParams['font.sans-serif']=['Microsoft YaHei'];plt.rcParams['axes.unicode_minus']=False
fig,axes=plt.subplots(1,2,figsize=(13,6),dpi=170,facecolor='#f1f4f8')
ax=axes[0];low=vertices[vertices[:,2]<31];ax.scatter(low[:,0],low[:,2],s=1,color='#74829b',alpha=.25,label='真实 H1 腿/鞋网格投影')
ax.add_patch(Rectangle((-45,28),90,3,color='#5288a8',alpha=.8));ax.text(0,32,'H2A 内框底板 z28–31（已建）',ha='center',fontsize=10)
for x0,x1 in [(-12,-11.2),(12,11.8)]:
    ax.plot([x0,x1,x1],[28,11,4],'--',color='#bf6520',linewidth=2)
    ax.annotate('',xy=(x0,27),xytext=(x0,36),arrowprops=dict(arrowstyle='->',color='#ab3446',lw=2))
    ax.add_patch(Rectangle((x1-3,2),6,3,fill=False,edgecolor='#bf6520',linestyle='--',linewidth=2))
ax.axhline(0,color='#25324b');ax.text(0,-3,'地面；尚无已建的内框→鞋底连续连接',ha='center',color='#ab3446',fontsize=10)
ax.set_xlim(-48,48);ax.set_ylim(-5,40);ax.set_aspect('equal');ax.set_xlabel('X / mm');ax.set_ylabel('Z / mm');ax.set_title('H2B 承力方案示意：虚线全部未建',fontsize=13)
ax=axes[1]
for z,col,label in [(2,'#536988','鞋体 z=2 mm 实际截面'),(.5,'#a33045','近底面 z=0.5 mm 截面')]:
    seg=trimesh.intersections.mesh_plane(mesh,[0,0,1],[0,0,z])
    for i,line in enumerate(seg):ax.plot(line[:,0],line[:,1],color=col,linewidth=1,label=label if i==0 else None)
for x in [-11.2,11.8]:ax.add_patch(Rectangle((x-3,-9),6,19,fill=False,edgecolor='#bf6520',linestyle='--',linewidth=2))
ax.text(0,18,'鞋内 6×19 mm 连接/配重占位（未建、未定质量）',ha='center',fontsize=10,color='#a35f1e')
ax.set_aspect('equal');ax.set_xlim(-22,22);ax.set_ylim(-18,22);ax.set_xlabel('X / mm');ax.set_ylabel('Y / mm');ax.set_title('保持鞋外轮廓；不增加独立音箱底座',fontsize=13);ax.legend(loc='lower right',fontsize=8)
fig.suptitle('承重尚未闭环：有效 CAD 实体 ≠ 整机已能稳定落地',fontsize=16,color='#9c293b')
fig.text(.04,.02,'下一批：腿内加强件+鞋内承力座/可选配重；再核材料、重心、接触面、倾倒与 USB 拉线力。当前不宣称承重或稳定性通过。',fontsize=10)
fig.tight_layout(rect=[0,.06,1,.94]);fig.savefig(ROOT/'preview/H2B_load_path_proposal_NOT_BUILT.png');plt.close(fig)
proposal={'status':'H2B_PROPOSAL_ONLY_NOT_MODELED_OR_VALIDATED','gap':'H2A frame starts at Z28. No structural connection from frame to shoe soles has been built.','candidate_paths_mm':[[[-12,7,28],[-11.2,6,11],[-11.2,6,4]],[[12,7,28],[11.8,6,11],[11.8,6,4]]],'candidate_reinforcement':'2.0mm rod or equivalent printed core is geometric study only; actual wall thickness and attachments must be designed','candidate_in_shoe_plate_xy_mm':[6,19],'ground_contact_warning':'Animated surface sections at z0.5 and z2 are not verified manufactured support/contact polygons. Heel levelling and sole continuity remain unresolved.','not_done':['Continuous load path','Connection strength','Centre of gravity','Tipping resistance','Cable-pull load','Actual ballast mass'],'constraint':'Preserve approved character outline; no separate speaker base'}
(ROOT/'evidence/H2B-load-path-proposal.json').write_text(json.dumps(proposal,ensure_ascii=False,indent=2),encoding='utf-8')
print('Created explicitly unbuilt H2B load-path diagram')
