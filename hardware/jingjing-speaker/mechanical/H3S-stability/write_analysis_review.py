"""Render the current read-only analysis results to a compact review."""
import json, hashlib, math
from pathlib import Path
P=Path(__file__).resolve().parent
read=lambda n:json.loads((P/n).read_text(encoding='utf-8'))
cad=read('cad-stand-stability.json');shoe=read('shoe-contact-analysis.json');budget=read('mass-budget.json')
source=Path(cad['source_cad_report'])
assert hashlib.sha256(source.read_bytes()).hexdigest()==cad['source_cad_report_sha256'],'CAD source changed: rerun analysis first'
actual=json.loads(source.read_text(encoding='utf-8'))
plate=next(p for p in actual['parts'] if p['kind']=='steel_plate')
rows=cad['footprint_cases'];pick=lambda case,r:next(q for q in rows if q['density_case']==case and q['effective_contact_radius_mm']==r)
n=pick('nominal',0);m=pick('mixed',0);w=pick('all20',0)
height=str(cad['force_height_above_ground_mm']);head=str(cad['head_force_height_above_ground_mm'])
lines=[
'# H3S S2 站立稳定性：工程计算，未实测放行',
'',
'当前角色姿态不能直接认定能独立站稳；建议继续推进与内部骨架连接的隐藏背撑及低位支架。支架仅承力，40 mm 喇叭仍留在角色身体内。下列结果是声明质量区间、固定姿态、刚性连接与指定接触的静态计算，不能代替壳化、装配和样机验证。',
'',
'## 本轮计算边界',
'',
'- 坐标 X 向右、Y 向后、Z 向上，单位 mm。无支架地面取实际鞋最低点；S2 支架名义地面 world Z=−13，角色 world Z 不变。world Z=200 处水平力的实际力臂为 213 mm，头顶约 world Z=250 时为 263 mm。',
'- 自定目标是“10° 静态倾斜”和“world Z=200 处 1 N 水平力”两个独立工况，不是同时加载，也不是任何标准认证。',
'- 每个质量端点组合穷举；每个支撑边选质心盒最不利角点。质量加权坐标/倾角比值在端点取极值。不是仅用 Monte Carlo 抽样。各坐标范围、最小裕量、最小倾角、最小力可能由不同组合取得。',
'- A1 Body 网格实裁切为接触依据；A2 Body/裙/头与 A1 顶点一致的适用性证据来自 H1R2。开放或重叠网格没有用于实体积分估重。',
'',
'## 实际鞋底潜在接触',
'',
f"左右鞋最低点差 {shoe['shoe_height_mismatch_mm']:.5f} mm。以下仅是原始三角面裁切后投影的潜在接触区凸包，阈值不表示鞋已压平；凸包中的空白也不代表真实接触面积。两鞋可共用支撑域还要求它们确实同时接地且有连续刚性承力路径。",
'',
'| 最低点上方阈值 | 有点集的鞋 | 支撑凸包面积 mm² | 后侧最大 Y mm | 中值预算质心最小有符号裕量 mm |',
'|---|---|---:|---:|---:|',
]
for c in shoe['contacts']:
    count=sum(bool(f['vertices_xy_mm']) for f in c['feet'].values())
    lines.append(f"| {c['threshold_above_global_min_mm']:.2f} mm | {count} | {c['support_hull']['area_mm2']:.3f} | {c['support_hull']['bounds_mm'][1][1]:.3f} | {c['budget_stability']['nominal']['minimum_signed_margin_mm']:.3f} |")
lines += ['',
'0.5 mm 阈值时支撑后沿约 Y=−4.919，而声明质量预算的质心 Y 下界约 −4.275；因此在这一姿态与接触模型下，全部预算组合都已位于后侧支撑界外。中值预算越后边约 11.78 mm。没有求解后仰后二次鞋跟接地或软鞋底形变，故结论是“此姿态不能放行直立”，而非证明所有实物都必定倒。整理真实平底、鞋内加强或支架均可工程探索，本轮选择支架。',
'',
'## 透明质量预算',
'',
'| 分组 | 质量 g | 假定质心 X / Y / Z 区间 mm（角色世界坐标） |',
'|---|---:|---|']
for q in budget['components']:
    lines.append(f"| {q['id']} | {q['mass_g'][0]}–{q['mass_g'][1]} | "+' / '.join(f"[{v[0]}, {v[1]}]" for v in q['com_mm'])+' |')
lines += ['',
'角色结构自重预算 140–358 g，装配硬件预算 53–110 g，合计 193–468 g。中值总质量 330.5 g、COM≈(0.070, 6.424, 141.320) mm。上述范围是待设计分配，不是已测质量范围，也没有证明覆盖未知的最终实体；壳厚、发束实心/空心、填充率、零件重与安装位置改变后必须替换。',
'',
'## 当前真实支架 CAD 质量模型',
'',
f"读取 `{source.name}`，SHA256 `{cad['source_cad_report_sha256']}`。{cad['stand_part_count']} 件 CAD 体积乘假定材料密度，总质量 {cad['stand_mass_g_nominal']:.3f} g，支架世界 COM≈({cad['stand_com_world_mm'][0]:.3f}, {cad['stand_com_world_mm'][1]:.3f}, {cad['stand_com_world_mm'][2]:.3f}) mm；其中钢配重 {plate['mass_g_estimate']:.3f} g。M3 调平螺柱和螺母已计入，其余连接螺丝、扎带、胶及角色连接件未纳入。这是模型质量，不是称重结果。",
'',
'130×120 mm 圆角底座，四个物理 R5 mm 脚垫中心 (−55,−40)、(55,−40)、(−55,60)、(55,60)。计算同时给出仅使用四中心点 R0、有效加载半径 R4（预留 1 mm）及全 R5；不把整个底面当支撑面。R4 不是已测接触面积。**本轮只以 R0 四中心模型评价 1 N 目标**；R4/R5 仅供敏感性比较。S2 配重厚3.2 mm、背撑16×3×112 mm，底盖另设独立M2.5固定柱/孔，避免调平脚兼任底盖紧固；实际螺丝/啮合仍待选型。四M3调平脚参考行程±0.5 mm；名义调平姿态用于计算，未选定真实SKU或验证四脚同时加载。',
'',
'| CAD 材质质量敏感性 | 有效脚垫半径 | 总质量范围 g | 最小倾倒角 ° | world Z200 最小倾倒力 N |',
'|---|---:|---:|---:|---:|']
for q in rows:
    label={'nominal':'名义密度','mixed':'金属 ±5%；塑胶/橡胶 ±20%','all20':'所有材质组 ±20%'}[q['density_case']]
    lines.append(f"| {label} | {q['effective_contact_radius_mm']} mm | {q['mass_g_range'][0]:.2f}–{q['mass_g_range'][1]:.2f} | {q['critical_tilt_min_deg']:.3f} | {q['worst_horizontal_force_N_by_height_mm'][height]:.6f} |")
lines += ['',
'同材质零件共用密度倍率：钢板、背撑、调平螺柱和螺母一起变化，塑料壳/盖/线环一起变化；金属 ±5% 和全组 ±20% 是人为敏感性，不是采购公差保证。当前最小恢复力矩方向为后方 +Y。只加宽从 130 到 140 mm 不改善由前后方向主导的力阈值；初始足迹比较保留于 `stability-analysis.json`，不可代替本节真实 CAD 质量。',
'',
f"高度敏感性：名义密度 R0 在 world Z200 的 {n['worst_horizontal_force_N_by_height_mm'][height]:.3f} N，到了头顶 world Z250 仅 {n['worst_horizontal_force_N_by_height_mm'][head]:.3f} N；全 ±20% R0 在头顶为 {w['worst_horizontal_force_N_by_height_mm'][head]:.3f} N。因此不得推广成“随便推头部 1 N 也稳”。低位 USB 线环能缩短拉力臂，但线环、扎带和外壳安装强度尚未验证。",
'',
f"R0 保守评价：名义/混合/全±20% 的world Z200倾倒力分别为 {n['worst_horizontal_force_N_by_height_mm'][height]:.6f} / {m['worst_horizontal_force_N_by_height_mm'][height]:.6f} / {w['worst_horizontal_force_N_by_height_mm'][height]:.6f} N；全±20%的计算余量约 {(w['worst_horizontal_force_N_by_height_mm'][height]-1)*100:.2f}%，这是有条件的模型结果，不是成品安全系数或验收通过。",
'',
'## 三脚摇晃与滑移',
'',
'去掉任意一个加载脚垫、保持当前姿态时，剩下三点的对角边靠近质心；声明区间中均出现负裕量。R0 中值 COM 在缺后角时亦可越三角边约0.42–0.48 mm；R4 中值裕量约3.51–4.48 mm，仍不代表覆盖区间。下面列全组 ±20% 的最坏值；这也是摇晃敏感性，不是已求解的三脚落地新姿态。',
'',
'| 未加载脚垫中心 X,Y mm | 有效半径 | 最小有符号裕量 mm |',
'|---|---:|---:|']
for q in cad['three_pad_sensitivity']:
    if q['density_case']=='all20':lines.append(f"| {q['missing_pad_center_xy_mm']} | {q['effective_contact_radius_mm']} mm | {q['minimum_signed_margin_mm']:.3f} |")
lines += ['',
'S2 已给四个可调脚的几何参考，但螺纹/螺母实际规格、防转防松、塑料承压与±0.5 mm调节后共面性仍待工程落实。2 mm胶垫的材料、压缩和实际载荷分配未证明。可调脚和配重不能自动等于调平验证通过。',
'',
f"摩擦系数 μ 未测。10° 不下滑要求 μ≥tan10°≈0.1763；1 N 水平力在最轻名义装配下要求 μ≥{n['minimum_mu_for_1N_level']:.4f}，全组 ±20% 最轻装配要求 μ≥{w['minimum_mu_for_1N_level']:.4f}。若 μ=0.2，名义最轻装配滑移阈值为 {n['sliding_force_at_lowest_mass_N']['0.2']:.3f} N，全±20%最轻装配为 {w['sliding_force_at_lowest_mass_N']['0.2']:.3f} N，后者仍不足1 N。倾倒通过不等于不滑移，需用实际桌面与脚垫实测。",
'',
'## 腿、鞋与承力路径',
'',
'实际 Body 在 Z=20 mm 的左右外轮廓约 5.69×8.05 / 5.66×8.02 mm；Z=15 mm 约 6.88×11.32 / 6.86×11.22 mm。Z=8/10 mm 的截线还有非二度端点。它们只是网格外轮廓，不能当作材料截面积、抗弯惯性矩或接头强度。壳厚、内芯、打印方向、层间强度、鞋腿接头和偏载单腿弯曲均未定义。',
'',
'1 N 在 world Z200 产生相对地面约 213 N·mm 外矩。需要“内部角色框架→背撑上连接→金属背撑→角座→配重/底座→四脚垫”的连续路径；不能只把钢片粘在角色表皮，亦不能仅因钢材强度高就判定螺纹、薄壳或打印接头通过。上连接、螺纹啮合、紧固扭矩、防松与局部承压尚未完成。',
'',
'## 方程、证据与后续门槛',
'',
'对单位外法线 n 的支撑边 n·r=b：d=b−n·COMxy；d>0 时 θ=atan(d/zCOM)，Ftip=mg·d/h。斜面与水平力同时作用需要另算 mg(d cosθ−zCOM sinθ)，本轮两个独立工况的通过不表示组合工况通过。质量 g 转 kg，距离比统一 mm。脚本内用 1 kg、半宽 10 mm、COM 高 100 mm 的解析样例核验 θ=atan0.1 与 F213=g×10/213。',
'',
'- 静力矩平衡依据：[OpenStax University Physics 12.1](https://openstax.org/books/university-physics-volume-1/pages/12-1-conditions-for-static-equilibrium)。',
'- 滑移上限依据：[OpenStax University Physics 6.2](https://openstax.org/books/university-physics-volume-1/pages/6-2-friction)。',
'- 参考材料来源与读取状态见 `sources.json`；未用材料手册替代实际样机。',
'- 下一步：确定可制造的内部骨架/背撑连接及调平方案，壳化后以切片/真实零件替换质量预算；测量整机质量/COM、脚垫同时加载与实际 μ；再做 10°、world Z200 1 N、头部触碰与线缆牵拉的分项静态/动态试验。尚未完成的强度、振动、抗疲劳与桌面实测保留待测。',
'',
'S1 180 g配重/2 mm背撑的分析源快照与结果保留于history/S1-180g-CAD，S1旧CAD本体由root保留于design/history/S1-180g-2mm-spine；未覆盖历史。当前S2替代其作为本轮推荐候选。本目录保留脚本、完整 JSON、图表及初始假设历史。没有修改 A2、旧外壳或 PCB，也没有启动 GUI。',
]
(P/'stability-review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('review written',len(lines),'lines')
