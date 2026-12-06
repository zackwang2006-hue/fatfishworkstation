"""Write blank inspection records and a source-locked, small H8 delivery index.

Does not edit any baseline model or coupon geometry.
"""
from pathlib import Path
import json,hashlib,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
plan=read(ROOT/'part-inspection-plan.json')
# Re-render only two section diagrams from the unchanged exact line arrays after correcting
# male/female terminology. This is annotation repair, never source remeshing.
for part in plan['parts']:
    if part['id'] not in ['P06','P07']:continue
    part['sections'][0]['purpose']='male arm keys cross-section'
    fig,axes=plt.subplots(1,len(part['sections']),figsize=(5.1*len(part['sections']),5),squeeze=False)
    for j,s in enumerate(part['sections']):
        axis='XYZ'.index(s['axis']);dims=[i for i in range(3) if i!=axis]
        seg=np.load(ROOT/s['file'])['world_segments_mm'];a=axes[0,j]
        a.add_collection(LineCollection(seg[:,:,dims],colors='#156086',linewidths=.65));a.autoscale();a.set_aspect('equal');a.grid(alpha=.2)
        a.set_xlabel('XYZ'[dims[0]]+' mm');a.set_ylabel('XYZ'[dims[1]]+' mm')
        a.set_title(f"{part['id']}: {s['purpose']}\n{s['axis']}={s['coordinate_mm']:.3f} mm",fontsize=9)
    fig.suptitle('H8 actual frozen geometry sections | unprinted / process not qualified',fontsize=11);fig.tight_layout()
    fig.savefig(ROOT/part['section_image']['path'],dpi=150);plt.close(fig)
    part['section_image']['sha256']=sha(ROOT/part['section_image']['path'])
    write(ROOT/'inspection'/f"{part['id']}_inspection.json",part)
write(ROOT/'part-inspection-plan.json',plan)
clean=read(ROOT/'cleaning-access-review.json');clean['source_plan_sha256']=sha(ROOT/'part-inspection-plan.json');write(ROOT/'cleaning-access-review.json',clean)
thin=read(ROOT/'directed-thin-feature-review.json')
records=[]
for part in plan['parts']:
    rows=[]
    for f in part['features']:
        rows.append({
            'feature_id':f['id'],'name':f['name'],'design_coordinates_mm':f['design_reference_coordinates_mm'],
            'actual_source_witnesses':f['actual_local_surface_witnesses'],
            'CAD_variant_clearance_mm':None,'CAD_variant_source_coupon_id':None,
            'measured_trial_clearance_mm':None,'required_min_operating_gap_mm':None,'allowed_max_operating_gap_mm':None,
            'female_measured_min_diameter_or_AF_mm':None,'male_measured_max_diameter_or_AF_mm':None,
            'measured_centre_pattern_world_mm':None,'measured_axis_vectors':None,'measured_engagement_depth_mm':None,
            'residual_axis_offset_after_best_permitted_alignment_mm':None,'coating_consumption_mm':None,
            'paired_insertion_result':None,'insertion_force_N':None,'retention_force_N':None,'anti_rotation_result':None,
            'remaining_wall_mm':None,'bearing_contact_mm2':None,'seal_or_adhesive_test_result':None,
            'inspection_photo_paths':None,'numeric_limit_approval_by_supplier_and_test':None,'acceptance_result':None,
            'rule':'Nominal CAD coupon clearance is not a required measured production gap. Establish operating minimum AND maximum from the actual process/paired test, with centre/axis/form/paint budgets.'})
    records.append({'part_id':part['id'],'part_name':part['name_zh'],'baseline':part['source'],
        'registration_datum_witnesses':part['datum_scheme'],'selected_resin_SKU':None,'machine_and_build_id':None,
        'supplier_process_revision':None,'layer_thickness_mm':None,'actual_build_orientation_matrix':None,
        'support_layout_and_slice_files':None,'wash_chemistry_and_schedule':None,'cure_schedule':None,
        'measurement_instrument_and_calibration':None,'operator':None,'temperature_C':None,'humidity_percent':None,
        'post_cure_days_1_3_7':{'day1':None,'day3':None,'day7':None},'before_and_after_paint':{'before':None,'after':None},
        'feature_records':rows,'cleaning_floor_and_dryness_observations':None,'slice_islands_cups_support_approval':None,
        'thin_feature_removal_and_handling_trial':None,'production_release':None})
write(ROOT/'inspection-measurement-template.json',{'status':'EMPTY_MEASUREMENT_TEMPLATE_NO_ACTUAL_PRINT_RESULTS','units':'mm unless explicitly stated','records':records,'source_plan_sha256':sha(ROOT/'part-inspection-plan.json')})
action=[]
for x in thin['regions']:
    detail=read(ROOT/'thin-feature-review'/f"{x['id']}.json")
    first=min(detail['probes'],key=lambda p:p.get('normal_chord_mm',float('inf')))
    action.append({'region':x['id'],'part_id':x['part_id'],'source':x['source'],'worst_sample':first,
        'review_trigger_sample_count_below0p8':x['below_0p8_count'],
        'disposition':'KEEP_GEOMETRY_UNCHANGED_PENDING_SUPPLIER_FEATURE_AND_COUPON_REVIEW',
        'possible_future_action_not_applied':('Only after inspecting local section and chosen process: consider hidden-side thickening or limited terminal rounding, preserving visible silhouette and all service/air paths. Any changed actual part requires a new candidate and local audit.' if x['below_0p8_count'] else 'No sampled value below generic0.8mm trigger; this does not prove unprobed minimum thickness, toughness or handling strength.'),
        'qualification':'A short normal chord on a curved terminal edge is a risk flag, not the minimum structural wall of the entire part.'})
write(ROOT/'thin-feature-action-plan.json',{'source_geometry_modified':False,'regions':action,'production_release':False})
paths=[q for p in clean['parts'] for q in p['probes']];clear=sum(not q['blocked_sample_rays'] for q in paths)
lines=['# H8 打印检查与底座试片（未打印）','',
'本批保持 H6/H6T 角色外形及所有工程源不变。当前尾部采用用户认可的 H6T R4；这里只新增 C16–20 试片、19 件检查记录和有限的真实几何检查。既有 H7 C01–15、历史失败及 34/8 验收编号保持，不因本批文件齐全而关闭未完成项。','',
'## 本批文件','',
'- `coupon-manifest.json`：5 个可编辑 STEP + 5 个单闭体 STL，22 组特征；`measurement-template.json` 保持空白。',
'- `preview/H8_base_coupon_overview.png`：直接用这 5 个 STL 的三角面深度缓冲绘制，无概念替代图。',
'- `part-inspection-plan.json`：19 件、57 个实际源表面见证点、28 组接口测点及 56 个真实切面；每件都有源 SHA、候选朝向/支撑/涂装遮蔽。',
'- `inspection-measurement-template.json`：19 件空实测表，记录孔/销/中心距/轴线、涂装前后及固化后 1/3/7 天；没有预填实测合格值。',
'- `directed-thin-feature-review.json`、`thin-feature-action-plan.json`：8 个定向薄区的实际三角面、射线出口与局部风险；未自动修型。',
'- `cleaning-access-review.json`：逐件入口/盲袋/通气限制、源网格局部通路探针；不等于切片或洗净认证。','',
'## 试片的使用边界','',
'C16/C17/C20 分别验证塑料螺母袋、真实锥形沉孔及钢套开口。C18/C19 只是金属通道/螺母槽截面的非承载量规，不能以树脂替代钢件受力。C16 的大间隙 AF5.8 档可能失去防转，保留为挑战观察；不能统一选最大档。M2.5/M3 使用真实采购紧固件，不打印小螺纹。','',
'名义 CAD 档、实测试片间隙、所需最小运行间隙、允许最大间隙分开记录。选中 0.20 mm 名义档，不代表成品实测必须至少 0.20 mm。圆配合可先计算 `(实测最小孔径−实测最大销径)/2`，再扣除允许刚体对准后各深度残余中心/轴线误差及未被实测包含的涂装等预算。双圆销还必须量孔距、销距、平行度并做同时插入；胶接、防转、密封和承压还约束最大间隙。','',
'## 19 件测量与清洗索引','',
'实际表面点只作扫描/夹持复现的见证点，不虚构完整 ISO 基准夹具。孔轴坐标与材料表面点明确分列。','',
'|件号|零件|接口检查|真实截面|清洗记录|','|---|---|---|---|---|']
for p in plan['parts']:
    names='；'.join(f['name'] for f in p['features'])
    lines.append(f"|{p['id']}|{p['name_zh']}|{names}|[{len(p['sections'])} 个切面](inspection/{p['id']}_actual_sections.png)|[入口与限制](cleaning-access/{p['id']}_cleaning.json)|")
lines+=['','## 已知薄区与工艺限制','',
'以下是确定区域内的法向弦长采样，既不是随机抽查结论，也不是全壳最小壁厚证书。曲面尖端、斜交或临近切口会产生很短弦；样本以原始面号/坐标保留，必须交供应商与实际试片判断。','',
'|区域|本轮射线数|最短法向弦 mm|低于 0.8 mm 样本|','|---|---:|---:|---:|']
for x in thin['regions']:lines.append(f"|{x['id']}|{x['probes_with_exit']}|{x['normal_chord_min_mm']:.4f}|{x['below_0p8_count']}|")
lines+=['',
'发梢、上热槽收尖、上连接柱侧袋边缘存在薄区警示，本批没有把它们修粗或截短。尾鳍本轮最短约 0.929 mm；杯沿约 1.492 mm；底座顶面已测点为 2 mm，均不能扩展成整体打印资格或强度通过。','',
'## 清洗、排液与切片','',
f'本批 {len(paths)} 条有限直线路径各取中心加 8 个小环样本，{clear} 条未见所列源件挡住样本。它只证明这些线段，不能证明完整管径、盲孔底洗净、空气流量或任意朝向排液。单一闭合边界也不能代替打印逐层的吸盘/孤岛分析。',
'盲定位孔、磁体袋及螺母袋使用同一开口冲洗与排气，不能假称已有两独立排液孔。分别打印、装硬件/胶接/涂装前清洗，反复改变朝向排液；化学品、时间、压力和后固化按最终树脂 SKU 的官方流程确定，当前均未指定。前躯壳 Mic 小孔、声孔、热槽和全部配合面禁漆、禁支撑接触。',
'声杯以未装扬声器时的大口及既有线孔清洗；禁止为了排液另钻穿声腔或将热槽连入密闭后腔。薄热槽的侧向导气仍未做流量/温升验证。',
'本批没有可靠的无界面生产切片结果；逐层孤岛/吸盘、具体支撑树、刮刀/剥离风险、清洗干燥检查、实际材料收缩及手工拆支撑均保留待测，不自动启动 GUI。','',
'## 公差依据与本批纠正','',
'[嘉立创设计规范](https://jlc3dp.com/help/article/3d-printing-design-guideline) 与 [SLA 工艺页](https://jlc3dp.com/3d-printing/stereolithography) 给出一般尺寸和孔径的不同误差口径；孔径 ±0.3 mm、普通小尺寸 ±0.2 mm 不能当作该树脂/机台已证能力。孔和销均为打印件时，最差直径误差组合会吃掉 0.25 mm 径向间隙。官方网页快照与 SHA 沿用 `verification/h7/sources/jlc-process-source-manifest.json`。',
'首次 E01/E02 剖面落在切面边界、首次臂定位件公母归属及“名义档直接当实测生产限”的错误均保留历史并纠正；未修改任何角色源。双臂实际是 Ø2.4 公销，P02 是 Ø2.7 母孔。',
'C1 局部候选检查在 `evidence/C1-candidate-mechanical-screen.json`，只支持当时锁定的占位盒与所查实体关系。最新原生读回/STEP 包络在独立 `mechanical/H8-pcb-placement` 批次；不能据本文件宣称旧整个 Blender 装配已同步。','',
'下一步：先由供应商确认树脂/朝向并打印 H7/H8 试片，实测后选择工艺补偿；必要局部修薄边/隐蔽配合面须另存候选、复核接口和外观，再提交正式角色切片。']
(ROOT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
# Verify every baseline stayed byte-identical. No baseline geometry is copied into this small batch.
baseline=[]
for p in plan['parts']:
    q=PROJ/p['source']['path_from_project_root'];assert sha(q)==p['source']['sha256'];baseline.append({'id':p['id'],**p['source']})
baseline.append({'id':'H7_existing_15_coupons','path_from_project_root':'mechanical/H7-print-prep/delivery-manifest.json','sha256':sha(ROOT.parent/'H7-print-prep/delivery-manifest.json')})
current=[];history=[]
for q in sorted(ROOT.rglob('*')):
    if not q.is_file() or q.name=='delivery-manifest.json' or '__pycache__' in q.parts:continue
    rec={'path':q.relative_to(ROOT).as_posix(),'sha256':sha(q),'bytes':q.stat().st_size}
    if 'history' in q.parts:history.append(rec)
    else:current.append(rec)
manifest={'revision':'H8-print-prep-local-01','status':'GEOMETRY_SOURCE_UNCHANGED_NEW_CALIBRATION_AND_INSPECTION_EVIDENCE_NOT_MANUFACTURING_RELEASE',
    'current_files':current,'readonly_baseline':baseline,'history_evidence':history,
    'new_coupon_count':5,'existing_H7_coupon_count_unchanged':15,'part_inspection_count':19,'functional_measurement_groups':28,'actual_section_count':56,
    'measurement_templates_contain_actual_results':False,'role_or_engineering_source_geometry_modified':False,
    'manufacturing_release':False,'slicer_and_material_and_sample_approval':'pending','existing_34_8_acceptance_IDs':'preserved, not marked complete by this batch'}
write(ROOT/'delivery-manifest.json',manifest)
print(json.dumps({'current_files':len(current),'current_bytes':sum(x['bytes'] for x in current),'history_files':len(history),'cleaning_probe_routes':len(paths),'sampled_routes_clear':clear,'delivery_manifest_sha256':sha(ROOT/'delivery-manifest.json'),'inspection_plan_sha256':sha(ROOT/'part-inspection-plan.json')},indent=2))
