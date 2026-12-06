"""Write a source-locked process proposal. Read-only with respect to H6/H6T."""
from pathlib import Path
import json, hashlib, math, datetime
import numpy as np
ROOT=Path(__file__).resolve().parent
PROJ=ROOT.parents[1]
MECH=ROOT.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def dump(name,d): (ROOT/name).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def binding(p):return {'path_from_project_root':str(Path(p).relative_to(PROJ)).replace('\\','/'),'sha256':sha(p)}
idx=load(MECH/'H6-body/skin/current-print-parts.json')
reg=load(MECH/'H6-body/fabrication-part-register.json')
rows=[
('P01','裙电子壳',[-40,15,0],'支点优先裙内非密封壁和被手遮挡区；不触金边、手槽、腿孔或后窗承压边。','分件敞口清洗；旋转冲洗腿孔/静音及USB槽。不得用新钻孔破坏音腔隔离。','遮蔽腿孔、手槽、拼缝/内框承压面、USB/静音活动通道。','薄裙褶/后腰修边；大曲壳翘曲及后窗尺寸必须整件量测。',['C01','C02','C08','C09','C10','C11','C12']),
('P02','固定前躯壳',[-35,0,0],'外胸衣向上，支点在隐藏内壁；避开肩饰尖端、麦口、Mic压座/密封足和颈锁。','从后开口冲洗；Ø2麦通道单独通液/吹干检查，不能以外孔有光代替内部清洁。','麦声口/靴座、M2袋/承压面、肩键、颈销/锁柱全部禁漆；脸衣分界另遮。','小衣饰边及一体Mic前座；旧几何清障中零新增余量不能当量产裕量。',['C01','C03','C05','C07','C10','C12']),
('P03','中央后躯检修片',[35,0,0],'外背面朝上，支点沿内壁非承压带；不占肩部后撤分缝和工具口。','开面向下排液，清掉肩内缝与背部螺孔残液；干燥后装配。','两M2孔/头座、与前壳接缝不喷漆。','右肩隐藏释放槽为实际减材，无额外打印补偿；局部小厚度待测。',['C05','C07','C08','C09','C10']),
('P04','曲背盖与已认可大鲸尾',[35,-10,0],'曲盖外背面向上，尾鳍内背面独立细支点；不在81孔、热槽、短导气出口或尾鳍可见边打支点。','整件分离后从内面冲洗孔列和上下热槽，检查浅侧向导气缝无液膜；不得擅自再中空尾部。','81出声孔、16热槽、浅侧通道、胶垫/密封环、4M2承压座、后下裙分缝禁漆。','H6T尾部已放大但未证明全薄尖可打印；两上热槽约1.10mm侧通道及收尖边不能靠整体加厚封死。',['C05','C07','C10','C11','C12']),
('P05','可拆承压边框',[35,0,0],'用隐藏背侧分布支点保平，不在四承压台阶/内窗和拆卸滑移边。','环件无封闭大腔；逐台阶冲洗并检查细回边。','承压台阶、孔、内窗滑移面全遮蔽。','边框正常厚度不代表回边；既有小弦长风险与整环平面度需供应商评审。',['C05','C07','C10','C12']),
('P06','左臂袖/手',[-30,20,0],'袖外面和手指向上，支点在袖根隐藏面；不夹碎肩花边，不触手指外形。','根部腔与双盲孔冲洗排液；无封闭尾腔假设，不新增外部排液孔。','双定位孔、M2袋/内承压面及贴裙配合面禁漆；手套颜色用独立遮蔽。','完整花边与手指细端；肩片已真实随臂，不得当支撑随手剪除。',['C03','C04','C05','C07','C11','C12']),
('P07','右臂袖/手',[-30,-20,0],'与左臂镜像候选；只在隐藏袖内放支点，手和结饰不作受力剥离点。','根部腔/双孔可直接冲洗；记录左右同批但不同朝向差异。','同左臂，不能因右片体积小而喷满定位孔。','左右侧退已名义检验，打印收缩后需双侧实际复核。',['C03','C04','C05','C07','C11','C12']),
('P08','左腿鞋',[-25,10,0],'优先鞋底隐藏接触区支撑，避免腿外皮和鞋面；鞋底平整度另测。','两顶部盲孔朝开口冲洗；不假定固化灯可穿透8mm深孔。','双孔/顶部0.2胶缝端面禁漆；鞋色与腿色分别遮蔽。','Ø3/Ø3.3名义径向.15不能保证装配；胶种及实际胶缝未定。',['C01','C02','C05','C11']),
('P09','右腿鞋',[-25,-10,0],'同左腿镜像，支持鞋底而非细踝；记录鞋底倾斜/支点压痕。','两顶部盲孔分别冲洗、量深；前短/后长不能互换。','同左腿，胶接面保持裸树脂且按胶说明处理。','左右腿孔距5mm与整桥匹配需同批定位试装，单孔试片不足。',['C01','C02','C11']),
('P10','脸颈主芯',[-25,0,0],'脸朝上，支撑只在后脑隐藏面与允许内桥；不触鼻口眼和颈锁承压面。','后侧开放结构/颈孔冲洗；颈M2长沉孔必须贯通无残液；不额外中空面部。','脸按现UV涂装，禁以实体眼球替代；颈销孔、M2孔与磁体袋/承压面遮蔽。','已建立内桥但薄边和头孔长通道仍需试制；不能沿用渲染纹理当表面粗糙度。',['C01','C02','C05','C06','C07','C11','C12']),
('P11','前刘海与左前束',[-30,15,0],'支点在发根内面，发尖加轻支撑且从粗端逐段修剪；不拉拽整束。','磁体袋、定位开口及发束内凹依次冲洗，悬垂尖端不得存液。','磁体胶面/定位键/承压点禁漆，外发遵循原蓝色分区。','局部.9mm设计值不等于全局最薄；尖端试片仅筛材料，实际发束还需样件。',['C06','C10','C11','C12']),
('P12','右前发束',[-30,-15,0],'同前束，隐藏内表面支撑；不得打断窄发根与磁体承压边。','Ø2磁袋清洁后完全干燥，安装前查极性。','磁体袋和定位键遮蔽；不以漆填充部分背座。','右前磁体约78%圆面支撑为既有待验条件，磁吸/胶接保持力不合格则另做隐藏座修订。',['C06','C11','C12']),
('P13','可拆后长发',[35,10,0],'后发外面向上，支撑隐藏内侧/粗发根；多层发尖分别轻支撑。','拆开后冲洗内部键孔及后M2沉孔，勿将后发强制并为封闭大腔。','后发双键孔、M2口和磁体/发根拼面禁漆；黑色凹入螺头保持真实。','后发+Y退出依赖隐藏开槽；不得用腻子/底漆填回服务通道。',['C01','C05','C07','C10','C11','C12']),
('E01','内承载框/声杯/腿销',[35,15,0],'开杯口斜向上并减小大截面；支点只在非密封内框侧，双腿销与主板柱禁止支点。','杯口开放冲洗，硅胶线孔/窄螺母袋定向冲洗；杯体不能新增排液孔或与散热槽连通。','音腔密封面、扬声器径向座、所有PCB柱、腿销和螺母袋保持裸件。','长期螺钉预紧/腿销蠕变及温升未验证；一般韧性树脂不自动满足耐热/阻燃。',['C01','C02','C05','C07','C12']),
('E02','可拆音板/支架托盘',[40,0,0],'非定位下侧放均匀支点，不在PCB柱、M3孔/接面和部件让位槽。','敞开托架冲洗后量柱高/对角；避免夹具治形压坏小耳。','全部电子板定位及承压面禁漆。','较低净空和局部减材必须按实件测，不通过统一缩放改善。',['C05','C07','C08','C09']),
('E03','左Mic后压片',[20,0,0],'背面螺头之外支撑，端部薄舌不作为支撑剥离杠杆。','小片单独网篮洗/数件，勿丢失；按材料要求干燥。','全片保持裸件，尤其PCB压边和螺孔。','压板/PCB+元件高度叠加、薄舌疲劳需试片后实际小总成。',['C05','C07','C12']),
('E04','右Mic后压片',[20,0,0],'与左片相同工艺方向，保留左右件编号。','同左片；清洁残留不能进入MEMS开口。','全片裸件；不开未定义孔。','左右一致并非声学一致证明，压紧量需实测。',['C05','C07','C12']),
('E05','底座上壳',[35,15,0],'大平面倾斜并布均匀隐藏内侧支撑；不在三脚座/金属承压台阶。','上壳敞口排液，筋角/柱根刷洗；供应商确认大件洗固化均匀性。','金属接面、脚套座、紧固孔、上下壳接缝禁漆，外表蓝黑色。','160×150大尺寸翘曲/与钢配重配合；禁止用塑料壳替代已定义金属载荷路径。',['C05','C07','C08','C09','C10','C11']),
('E06','底座下盖',[35,-15,0],'大薄板倾斜+均匀支撑，接面留平，不靠烘热强掰。','开放板件清洗；实测对角、翘曲及孔距再装钢件。','上下盖接缝、沉孔和胶脚接面遮蔽。','大平板必须全件尺寸复核；小试片不能覆盖150mm级翘曲。',['C05','C07','C10','C11'])]

parts=[]
eng=[p for p in reg['parts'] if p['route']=='engineering_polymer_print_candidate']
for i,row in enumerate(rows):
    id,title,angles,sup,wash,mask,risk,coupons=row
    if id.startswith('P'):
        src=next(p for p in idx['print_parts'] if p['id']==id)
        p=MECH/'H6-body/skin'/src['path']; expected=src['sha256']
        if id=='P04': p=MECH/'H6T-tail/output/H6T_P04_tail_enlarged_R4.stl'; expected='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7'
    else:
        src=eng[int(id[1:])-1]; p=MECH/'H6-body'/src['stl']['path']; expected=src['stl']['sha256']
    assert sha(p)==expected,(id,'baseline drift')
    a,b,c=np.radians(angles)
    rx=np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]])
    ry=np.array([[np.cos(b),0,np.sin(b)],[0,1,0],[-np.sin(b),0,np.cos(b)]])
    rz=np.array([[np.cos(c),-np.sin(c),0],[np.sin(c),np.cos(c),0],[0,0,1]])
    if id in ['P08','P09']:coupons=coupons+['C13','C14']
    if id=='P10':coupons=coupons+['C15']
    if id in ['E05','E06']:risk+=' 底座实际含M2.5/M3金属件，M2试片不能替代其真实孔/头/袋验收。'
    parts.append({'id':id,'name_zh':title,'baseline':binding(p),'source_geometry_modified':False,'process_candidate':'韧性SLA；具体供应商树脂/机台/层厚未选','orientation_candidate':{'assembled_world_to_build_rotation_deg_extrinsic_XYZ':angles,'rotation_matrix':(rz@ry@rx).tolist(),'translation':None,'meaning':'Rz*Ry*Rx applies to frozen world coordinates, then slicer lifts above platform. Proposal only; no supports generated, no slicer collision/peel simulation.'},'supports':sup,'wash_drain':wash,'paint_mask':mask,'risk':risk,'coupon_ids':coupons,'supplier_acceptance':None,'actual_print_result':None})

sources=[
{'id':'JLC-DG','url':'https://jlc3dp.com/help/article/3d-printing-design-guideline','cache_manifest':binding(PROJ/'verification/h7/sources/jlc-process-source-manifest.json'),'scope':'JLC generic SLA design guidance; not actual order approval. Hole tolerance is separate from overall dimension tolerance.'},
{'id':'JLC-SLA','url':'https://jlc3dp.com/3d-printing/stereolithography','scope':'Service-level generic size/clearance/engraving/drain guidance; area-dependent thickness and actual material review still required.'},
{'id':'JLC-CN','url':'https://www.jlc-3dp.cn/processParam?type=1','scope':'CN SLA process reference; minimum printable threads do not authorize printed M2/M3. Acoustic holes are no-paint features.'},
{'id':'FORM-TOUGH','url':'https://formlabs.com/global/products/tough-1500-resin/','scope':'Tough 1500 Resin V2 is a PP-like resilient Form 4 generation candidate. It is NOT claimed available on JLC or compatible with JLC equipment.'},
{'id':'FORM-WASH','url':'https://formlabs.com/support/Form-Wash-Time-Settings/','scope':'Wash settings depend on material/version and solution. Do not transplant Formlabs times to unknown JLC resin.'},
{'id':'FORM-CURE','url':'https://formlabs.com/support/Form-Cure-2nd-Generation-time-and-temperature-settings/','scope':'Cure schedules depend on resin revision and cure equipment; actual job must use its current TDS/SDS and vendor process.'},
{'id':'MAG3','url':'https://www.supermagnete.de/data_sheet_S-03-01-N.pdf','scope':'3x1 N48 axial magnet, dimensional tolerance +/-0.1 mm. Catalog pull force is not bonded cosmetic-module test.'},
{'id':'MAG2','url':'https://www.supermagnete.de/data_sheet_S-02-01-N.pdf','scope':'2x1 N48 magnet candidate; measure procured batch before bonding.'}]
dump('process-sources.json',{'access_date':'2026-12-06','sources':sources})
dump('process-plan-19-parts.json',{'status':'PROCESS_PROPOSAL_NOT_FACTORY_RELEASE','part_count':19,'baseline_rule':'H6 current 13, replace only P04 with user-accepted H6T tail R4, plus six engineering polymer parts. No file modified.','parts':parts,'common_rules':{'resin_SKU':None,'machine':None,'layer_mm':None,'wash_solution':None,'wash_time':None,'cure_temperature':None,'cure_time':None,'support_contact_diameter':None,'global_scale_compensation':None,'new_drains_or_hollowing':False,'no_printed_M2_M3_threads':True,'final_orientation_and_supports_supplier_review_required':True},'limits':['Only planning; no production parts printed, no slicer supports generated.','Wall-ray minima in old reports are warnings, not certified global wall thickness.','Do not add drains to sealed speaker cup or silently hollow existing solids.','Paint is excluded from general dimensional tolerance; mating/air/seal surfaces must be masked.','All 19 baseline file hashes checked before this report.']})

interfaces=[
{'id':'I01','name':'腿/颈双定位销','source':binding(PROJ/'requirements/h6-leg-mount-interface.json'),'nominal_male_diameter_mm':3,'nominal_female_diameter_mm':3.3,'clearance_type':'radial','nominal_clearance_mm':.15,'coupon_ids':['C01','C02','C13','C14'],'limitations':'C13/C14补真实5mm孔距、短4/长8及.2端面/底隙；大档.40的孔间web仅1.2mm。胶层及整件变形另验；腿胶接、颈可拆干配不同。'},
{'id':'I02','name':'肩根双定位销','source':binding(PROJ/'requirements/h6-arm-mount-interface.json'),'nominal_male_diameter_mm':2.4,'nominal_female_diameter_mm':2.7,'clearance_type':'radial','nominal_clearance_mm':.15,'coupon_ids':['C03','C04'],'limitations':'试片3.7mm复制有效啮合长度；整臂9mm孔距与隐藏舌面需原位实测。'},
{'id':'I03','name':'M2金属螺母袋','nominal_metal_AF_mm':4,'nominal_metal_thickness_mm':1.6,'current_arm_pocket_AF_mm':4.3,'current_arm_pocket_depth_mm':1.9,'coupon_ids':['C05'],'limitations':'AF每侧增量定义，不是直径。AF4螺母外接径4.619mm；c=.40时袋AF4.8可整圈空转，c=.30仅极小咬角。大档仅观察装入/防转取舍，不能选最大档统一应用。采购螺母误差单列；没有打印螺纹。'},
{'id':'I04','name':'M2螺头/通孔','nominal_head_OD_mm':3.8,'nominal_head_height_mm':2,'current_neck_through_mm':2.2,'current_neck_counterbore_mm':4.3,'current_cover_through_mm':2.4,'current_cover_counterbore_mm':4.4,'coupon_ids':['C07','C15'],'limitations':'C15复制当前Ø2.2/Ø4.3组合，C07为五档候选。真实颈长工具路径和曲面承压另验，不擅改冻结原件。'},
{'id':'I05','name':'前发磁体袋/胶层','nominal_sizes_mm':[[3,1],[2,1]],'procurement_dim_tolerance_mm':.1,'coupon_candidate_depth_mm':1.2,'coupon_ids':['C06'],'limitations':'袋深是统一试片候选，不等同各曲面原袋；实际胶种/背座/0.4mm磁面距保持力另测。'},
{'id':'I06','name':'隐藏舌槽/曲面分缝','coupon_ids':['C08','C09','C10'],'clearance_definitions':{'C08':'per side in X/Y, total width grows 2c','C10':'total gap between two faces = g, not 2g'},'limitations':'C08为通用长方配合；C10为可喷涂静态狭缝挑战；均不代表完整曲面盖抗翘曲。'},
{'id':'I07','name':'涂装','coupon_ids':['C11','C10'],'limitations':'实际涂层厚度留空；功能接面禁漆。眼/面部为原贴图涂装目标，不新增实体眼球。'},
{'id':'I08','name':'发梢/蕾丝/薄回边','coupon_ids':['C12'],'limitations':'0.3..1.5mm为材料/后处理挑战档，不将打印成功的短直壁等同任意长发尖。'},
{'id':'I09','name':'底座/支架其他金属紧固件','source':binding(MECH/'H6-body/support/cad-report.json'),'sizes':['M2.5x6 cover screw','M3x18 root screw','M3x12 upper screw and M3 level hardware'],'coupon_ids':[],'limitations':'本批限定15试片，不另扩M2.5/M3族；必须在实际底座首件按采购实物检孔/头座/承压，不用M2袋结果冒称全紧固件已验。'}]
dump('interface-map.json',{'status':'NOMINAL_INTERFACE_TO_COUPON_MAPPING','interfaces':interfaces,'compensation_applied_to_role_parts':False,'clearance_levels_radial_or_per_side_mm':[.15,.20,.25,.30,.40],'observed_dimensions':None})

risks=[
{'id':'R01','risk':'名义孔销间隙不足以覆盖一般工艺误差','scope':'Ø3/Ø3.3与Ø2.4/Ø2.7','basis':'JLC总尺寸±.2与孔径±.3的保守筛；径向合并扣.25，原.15可到−.10。不是该机台统计能力。','next':'同SKU同批次打印孔销、记录1/3/7天，按实测拟合隐藏配合面；不扩大脸/裙轮廓。','implemented':False},
{'id':'R02','risk':'旧服务负模常为精确实体差集，未分配可证明的生产裕量','scope':'后肩/边框/裙内静音通道/前发销口/后发服务槽','next':'冻结件保持；实测后仅隐藏配合面局部补偿并重新核移动路径、壁厚、承压面积。','implemented':False},
{'id':'R03','risk':'发尖/饰片/热槽收尖边可能过薄','source':binding(MECH/'H6-body/skin/evidence/actual-print-feature-screen.json'),'method_limit':'旧面积随机法向弦长筛不是最小壁厚认证；H6T放大尾部也不等于排除了所有薄尖。','next':'C12 + 实际小模块首件 + 切片逐层检查；不足处仅内侧增厚或小修尖，先记录外形差再审批候选。','implemented':False},
{'id':'R04','risk':'两上热槽侧导气通道局部薄边','next':'供应商评审实际切片和清洗可达性，不用漆/腻子封孔；低风险修补必须保持声热通道。','implemented':False},
{'id':'R05','risk':'承载树脂长期蠕变/温升/预紧与磁吸保持未实测','next':'采购SKU确认后做实际内架和Mic小总成；金属承重路径与磁体/胶实测，不能靠C12弯折替代。','implemented':False},
{'id':'R06','risk':'大底座/曲壳翘曲与全孔距不能由小试片外推','next':'供应商先审摆放/支撑/固化治具，再大件首件尺寸复核，不统一比例补偿整机。','implemented':False}]
dump('known-risks-and-compensation-plan.json',{'status':'PLAN_ONLY_NO_ROLE_PART_COMPENSATION_APPLIED','risks':risks})

lines=['# H7：19 塑件打印与涂装准备（未打印）','','本批只新增校准试片和工艺方案。角色 13 件采用冻结 H6，唯一替换为用户已认可的 H6T R4 大尾 P04；另有 6 个工程塑件。19 个来源 SHA 已核对，未缩放、未补偿、未改脸/衣裙/尾形。','',
'优先让供应商选择其实际可用的韧性 SLA 料号，再用同机台、同批、同后处理打印试片。Formlabs Tough 1500 V2 仅是有公开资料的韧性材料参照，适配 Form 4 系列；不声称嘉立创销售或使用它。洗液、时长、固化温度、层厚和支撑触点全部待实际 SKU/设备说明确认。',[f"[材料资料]({sources[3]['url']})；[清洗设置]({sources[4]['url']})；[固化设置]({sources[5]['url']})。"][0],'',
'嘉立创公开指引把整体尺寸与孔径容差分开：一般 SLA 尺寸 ±0.2 mm 或 ±0.3%，孔径可为 ±0.3 mm。其最小装配间隙不是本机保证值；面积越大的壳壁与平面越需要单独评审。小声孔和接面必须遮蔽，M2/M3 使用金属紧固件。详见 [设计指引](https://jlc3dp.com/help/article/3d-printing-design-guideline)、[SLA 服务页](https://jlc3dp.com/3d-printing/stereolithography)、[国内工艺页](https://www.jlc-3dp.cn/processParam?type=1)。','',
'下表角度是组装世界坐标绕 X/Y/Z 的初始候选，按 Rz·Ry·Rx 旋转后由切片软件抬离平台；不是已完成的支撑/切片任务。最终朝向需同时看吸附截面、支撑剥离、清洗和外观。JSON 提供明确旋转矩阵。','',
'| 件号/零件 | 起始 X/Y/Z°；支撑 | 清洗/排液 | 涂装遮蔽与限制 |','|---|---|---|---|']
for p in parts:
    a=p['orientation_candidate']['assembled_world_to_build_rotation_deg_extrinsic_XYZ']
    lines.append(f"| {p['id']} {p['name_zh']} | {a}；{p['supports']} | {p['wash_drain']} | {p['paint_mask']} {p['risk']} |")
lines += ['', '## 试片与测量', '', '15 个 STL 各为一个连通闭体，同时有可编辑 STEP。C01–C09 的五档 c 为径向或每侧 0.15 / 0.20 / 0.25 / 0.30 / 0.40 mm，圆孔直径或方槽每个方向总尺寸增加 2c。C10 的五档是总拼缝 g，不能再乘二。C11 是同点前后涂层测量片，C12 是刻意含脆弱小尺寸的挑战片。C13/C14 是真实5mm孔距长短双销，C15是当前颈部Ø2.2/Ø4.3组合。', '', '编号由实体 1 mm 宽、0.8 mm 深的七段刻线组成；左下倒角确定方向，同一排特征从小 X 到大 X 对应 F01…F05。每个特征的世界轴、中心、尺寸在 coupon-manifest.json 与 coupon-addendum-manifest.json，实测记录在两份 measurement*-template.json。建议每档至少 3 个副本，记录固化后第 1、3、7 天和涂装前后；空值不是合格。', '', 'C05不能一律选最大袋：AF4螺母外接径约4.619mm，c=.40的AF4.8袋会失去几何防转；c=.30也只有很小名义咬角。大档用于观察装入与防转的取舍。C13最大档两孔间壁仅1.2mm，也只是试验档。', '', '先测采购金属件和打印销，再分别配打印孔。无损试装，不用强压掩盖误差；深孔、螺母袋、磁胶保持、整孔距、曲壳翘曲各自记录。胶和磁体未做保持力实测，供应商标称贴钢吸力不等于当前磁对磁+胶缝结果。', '', '## 未实施补偿', '', '本批没有改动任何角色或工程成品。旧名义零碰撞、闭体和运动检查不代表打印公差合格。需要试片/供应商结论后，才对隐藏孔袋/配合面做小范围补偿；尖端的内侧加厚/修尖须记录外观差异，不进行整机统一缩放。详见 known-risks-and-compensation-plan.json。', '', '实际切片、支撑生成、供应商审单、试打印、清洗后验收、涂装、密封/声学/温升和结构耐久均未完成。']
(ROOT/'process-plan.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('19 baseline SHA checked; process plan and interface map complete')
