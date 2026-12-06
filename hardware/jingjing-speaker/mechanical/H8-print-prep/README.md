# H8 打印检查与底座试片（未打印）

本批保持 H6/H6T 角色外形及所有工程源不变。当前尾部采用用户认可的 H6T R4；这里只新增 C16–20 试片、19 件检查记录和有限的真实几何检查。既有 H7 C01–15、历史失败及 34/8 验收编号保持，不因本批文件齐全而关闭未完成项。

## 本批文件

- `coupon-manifest.json`：5 个可编辑 STEP + 5 个单闭体 STL，22 组特征；`measurement-template.json` 保持空白。
- `preview/H8_base_coupon_overview.png`：直接用这 5 个 STL 的三角面深度缓冲绘制，无概念替代图。
- `part-inspection-plan.json`：19 件、57 个实际源表面见证点、28 组接口测点及 56 个真实切面；每件都有源 SHA、候选朝向/支撑/涂装遮蔽。
- `inspection-measurement-template.json`：19 件空实测表，记录孔/销/中心距/轴线、涂装前后及固化后 1/3/7 天；没有预填实测合格值。
- `directed-thin-feature-review.json`、`thin-feature-action-plan.json`：8 个定向薄区的实际三角面、射线出口与局部风险；未自动修型。
- `cleaning-access-review.json`：逐件入口/盲袋/通气限制、源网格局部通路探针；不等于切片或洗净认证。

## 试片的使用边界

C16/C17/C20 分别验证塑料螺母袋、真实锥形沉孔及钢套开口。C18/C19 只是金属通道/螺母槽截面的非承载量规，不能以树脂替代钢件受力。C16 的大间隙 AF5.8 档可能失去防转，保留为挑战观察；不能统一选最大档。M2.5/M3 使用真实采购紧固件，不打印小螺纹。

名义 CAD 档、实测试片间隙、所需最小运行间隙、允许最大间隙分开记录。选中 0.20 mm 名义档，不代表成品实测必须至少 0.20 mm。圆配合可先计算 `(实测最小孔径−实测最大销径)/2`，再扣除允许刚体对准后各深度残余中心/轴线误差及未被实测包含的涂装等预算。双圆销还必须量孔距、销距、平行度并做同时插入；胶接、防转、密封和承压还约束最大间隙。

## 19 件测量与清洗索引

实际表面点只作扫描/夹持复现的见证点，不虚构完整 ISO 基准夹具。孔轴坐标与材料表面点明确分列。

|件号|零件|接口检查|真实截面|清洗记录|
|---|---|---|---|---|
|P01|裙电子壳|rear service window lower corners；USB access axis|[3 个切面](inspection/P01_actual_sections.png)|[入口与限制](cleaning-access/P01_cleaning.json)|
|P02|固定前躯壳|neck two pins；female arm locating sockets|[3 个切面](inspection/P02_actual_sections.png)|[入口与限制](cleaning-access/P02_cleaning.json)|
|P03|中央后躯检修片|rear screw axes|[3 个切面](inspection/P03_actual_sections.png)|[入口与限制](cleaning-access/P03_cleaning.json)|
|P04|曲背盖与已认可大鲸尾|four cover M2 axes；speaker outlet ROI|[5 个切面](inspection/P04_actual_sections.png)|[入口与限制](cleaning-access/P04_cleaning.json)|
|P05|可拆承压边框|four pressure seats|[2 个切面](inspection/P05_actual_sections.png)|[入口与限制](cleaning-access/P05_cleaning.json)|
|P06|左臂袖/手|double arm male keys|[3 个切面](inspection/P06_actual_sections.png)|[入口与限制](cleaning-access/P06_cleaning.json)|
|P07|右臂袖/手|double arm male keys|[3 个切面](inspection/P07_actual_sections.png)|[入口与限制](cleaning-access/P07_cleaning.json)|
|P08|左腿鞋|two leg sockets|[3 个切面](inspection/P08_actual_sections.png)|[入口与限制](cleaning-access/P08_cleaning.json)|
|P09|右腿鞋|two leg sockets|[3 个切面](inspection/P09_actual_sections.png)|[入口与限制](cleaning-access/P09_cleaning.json)|
|P10|脸颈主芯|neck blind sockets；rear hair male keys|[3 个切面](inspection/P10_actual_sections.png)|[入口与限制](cleaning-access/P10_cleaning.json)|
|P11|前刘海与左前束|front magnet seat|[3 个切面](inspection/P11_actual_sections.png)|[入口与限制](cleaning-access/P11_cleaning.json)|
|P12|右前发束|right front magnet seat|[3 个切面](inspection/P12_actual_sections.png)|[入口与限制](cleaning-access/P12_cleaning.json)|
|P13|可拆后长发|rear hair sockets；rear M2 tool line|[4 个切面](inspection/P13_actual_sections.png)|[入口与限制](cleaning-access/P13_cleaning.json)|
|E01|内承载框/声杯/腿销|leg key reference；speaker pocket radial section|[3 个切面](inspection/E01_actual_sections.png)|[入口与限制](cleaning-access/E01_cleaning.json)|
|E02|可拆音板/支架托盘|Audio board mount axes|[3 个切面](inspection/E02_actual_sections.png)|[入口与限制](cleaning-access/E02_cleaning.json)|
|E03|左Mic后压片|Mic rear M2 axis|[2 个切面](inspection/E03_actual_sections.png)|[入口与限制](cleaning-access/E03_cleaning.json)|
|E04|右Mic后压片|Mic rear M2 axis|[2 个切面](inspection/E04_actual_sections.png)|[入口与限制](cleaning-access/E04_cleaning.json)|
|E05|底座上壳|cover four-pocket pattern；metal ballast envelope interface|[2 个切面](inspection/E05_actual_sections.png)|[入口与限制](cleaning-access/E05_cleaning.json)|
|E06|底座下盖|four cover countersinks；three steel spacer clearance holes；four root tool access|[3 个切面](inspection/E06_actual_sections.png)|[入口与限制](cleaning-access/E06_cleaning.json)|

## 已知薄区与工艺限制

以下是确定区域内的法向弦长采样，既不是随机抽查结论，也不是全壳最小壁厚证书。曲面尖端、斜交或临近切口会产生很短弦；样本以原始面号/坐标保留，必须交供应商与实际试片判断。

|区域|本轮射线数|最短法向弦 mm|低于 0.8 mm 样本|
|---|---:|---:|---:|
|left_front_hair_tip|256|0.0266|142|
|right_front_hair_tip|256|0.0103|137|
|rear_hair_low_tips|256|0.0125|81|
|accepted_enlarged_tail_distal|256|0.9285|0|
|upper_thermal_relief_edges|256|0.0086|68|
|speaker_rim_outer_wall|87|1.4918|0|
|upper_torso_load_post|256|0.0538|6|
|base_roof_top|17|2.0000|0|

发梢、上热槽收尖、上连接柱侧袋边缘存在薄区警示，本批没有把它们修粗或截短。尾鳍本轮最短约 0.929 mm；杯沿约 1.492 mm；底座顶面已测点为 2 mm，均不能扩展成整体打印资格或强度通过。

## 清洗、排液与切片

本批 38 条有限直线路径各取中心加 8 个小环样本，38 条未见所列源件挡住样本。它只证明这些线段，不能证明完整管径、盲孔底洗净、空气流量或任意朝向排液。单一闭合边界也不能代替打印逐层的吸盘/孤岛分析。
盲定位孔、磁体袋及螺母袋使用同一开口冲洗与排气，不能假称已有两独立排液孔。分别打印、装硬件/胶接/涂装前清洗，反复改变朝向排液；化学品、时间、压力和后固化按最终树脂 SKU 的官方流程确定，当前均未指定。前躯壳 Mic 小孔、声孔、热槽和全部配合面禁漆、禁支撑接触。
声杯以未装扬声器时的大口及既有线孔清洗；禁止为了排液另钻穿声腔或将热槽连入密闭后腔。薄热槽的侧向导气仍未做流量/温升验证。
本批没有可靠的无界面生产切片结果；逐层孤岛/吸盘、具体支撑树、刮刀/剥离风险、清洗干燥检查、实际材料收缩及手工拆支撑均保留待测，不自动启动 GUI。

## 公差依据与本批纠正

[嘉立创设计规范](https://jlc3dp.com/help/article/3d-printing-design-guideline) 与 [SLA 工艺页](https://jlc3dp.com/3d-printing/stereolithography) 给出一般尺寸和孔径的不同误差口径；孔径 ±0.3 mm、普通小尺寸 ±0.2 mm 不能当作该树脂/机台已证能力。孔和销均为打印件时，最差直径误差组合会吃掉 0.25 mm 径向间隙。官方网页快照与 SHA 沿用 `verification/h7/sources/jlc-process-source-manifest.json`。
首次 E01/E02 剖面落在切面边界、首次臂定位件公母归属及“名义档直接当实测生产限”的错误均保留历史并纠正；未修改任何角色源。双臂实际是 Ø2.4 公销，P02 是 Ø2.7 母孔。
C1 局部候选检查在 `evidence/C1-candidate-mechanical-screen.json`，只支持当时锁定的占位盒与所查实体关系。最新原生读回/STEP 包络在独立 `mechanical/H8-pcb-placement` 批次；不能据本文件宣称旧整个 Blender 装配已同步。

下一步：先由供应商确认树脂/朝向并打印 H7/H8 试片，实测后选择工艺补偿；必要局部修薄边/隐蔽配合面须另存候选、复核接口和外观，再提交正式角色切片。
