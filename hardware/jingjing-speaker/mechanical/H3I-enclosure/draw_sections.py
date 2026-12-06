"""Static engineering views from exported physical CAD triangles, not an illustration."""
from pathlib import Path
import json, numpy as np, trimesh
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
R=Path(__file__).resolve().parent;O=R/'preview';O.mkdir(exist_ok=True)
font=FontProperties(fname='C:/Windows/Fonts/msyh.ttc')
plt.rcParams['font.family']=font.get_name();plt.rcParams['axes.unicode_minus']=False
D=json.loads((R/'cad-report.json').read_text());P=json.loads((R/'parameters.json').read_text())
fig,axs=plt.subplots(1,2,figsize=(15,10),gridspec_kw={'width_ratios':[1.1,1]})
ax=axs[0]; cols={'structure':'#234e7b','seal':'#887034','fastener':'#686e75','reference':'#269369','stand':'#6c7788'}
for p in D['parts']:
 if p['kind'] not in cols:continue
 m=trimesh.load_mesh(R/'output/stl'/f"{p['name']}.stl",process=False)
 seg=trimesh.intersections.mesh_plane(m,[1,0,0],[0,0,0])
 for a,b in seg:ax.plot([a[1],b[1]],[a[2],b[2]],color=cols[p['kind']],lw=1)
ax.set_xlim(-34,73);ax.set_ylim(65,191);ax.set_aspect('equal');ax.grid(alpha=.15)
ax.set_xlabel('Y / mm（右侧为角色背后）');ax.set_ylabel('Z / mm')
ax.set_title('实际 CAD 的 X=0 中剖面')
for text,xy,xytext in [('主板，65×55 mm',(10,89.2),(-30,72)),('音频板，60×25 mm',(4,115.2),(-30,108)),('密封后腔\n净容积保守估算 32.1 mL',(12,150),(-29,177)),('后向出声\n109 个 Ø2.4 mm 孔',(43,150),(49,157)),('M3×12 配对螺栓\n内框—垫套—钢背撑',(51,106),(51,122))]:
 ax.annotate(text,xy,xytext=xytext,fontsize=9,arrowprops={'arrowstyle':'-','color':'#718091'},bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
ax.text(-30,83,'绿色：已建模板件/关键器件\n未含139个待布局器件及完整线束',fontsize=8,color='#36594c',bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
ax=axs[1]
# Draw real rear cover boundary and hole centres/diameters.
v=P['rear_cover']['levels_z_width'];xy=[(-w/2,z) for z,w in v]+[(w/2,z) for z,w in reversed(v)];xy.append(xy[0]);a=np.array(xy)
ax.fill(a[:,0],a[:,1],color='#edf2fa');ax.plot(a[:,0],a[:,1],color='#234e7b',lw=2)
for x,z in D['acoustic_geometry']['grille_hole_centres_xz']:ax.add_patch(plt.Circle((x,z),1.2,color='#234e7b'))
for h in D['acoustic_geometry']['vents']:
 x,z,w,t=h['x'],h['z'],h['width'],h['height'];ax.plot([x-(w-t)/2,x+(w-t)/2],[z,z],lw=t*1.8,solid_capstyle='round',color='#e3913c')
ax.add_patch(plt.Rectangle((-10,85),20,30,color='white',ec='#63768b'))
for x,z in P['support_interface']['centres_xz']:ax.add_patch(plt.Circle((x,z),1.7,fc='none',ec='#234e7b',lw=2))
for x,z in P['rear_cover']['fasteners_xz']:ax.add_patch(plt.Circle((x,z),1.4,fc='none',ec='#234e7b',lw=1.5))
ax.set_xlim(-43,70);ax.set_ylim(75,190);ax.set_aspect('equal');ax.grid(alpha=.15);ax.set_xlabel('X / mm');ax.set_title('可拆背盖：出声孔 / 电子仓通风')
for text,xy,xytext in [('独立电子仓排气孔\n几何面积 118.5 mm²',(0,178),(35,178)),('出声孔开孔率 43.5%\n相对 Ø38 mm 出口',(12,148),(35,151)),('进气孔 172.2 mm²\n不通密封音腔',(26,107),(39,111)),('承力块穿过盖板\n盖板不承受支架载荷',(0,100),(7,77))]:
 ax.annotate(text,xy,xytext=xytext,fontsize=9,arrowprops={'arrowstyle':'-','color':'#718091'},bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
fig.suptitle('鲸鲸 H3I-I1｜真实结构剖面与背盖开孔',fontsize=18,y=.98)
fig.text(.5,.018,'工程候选：仅已建模部件静态检查；未完成全器件布局、线束、麦克风声路、装拆路径及实物声热验证。',ha='center',fontsize=10,color='#9b5b23')
fig.tight_layout(rect=[0,.085,1,.95]);fig.savefig(O/'H3I_CAD_section_and_ports.png',dpi=170);fig.savefig(O/'H3I_CAD_section_and_ports.svg')
print(str(O/'H3I_CAD_section_and_ports.png'))
