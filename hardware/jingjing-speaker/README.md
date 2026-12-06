# 鲸鲸智能语音音箱

<!-- H6-CURRENT-START -->
**当前工程入口：H6 角色分件、S6 三点配重底座与 H1E 四板原生 PCB 审阅候选。** 本批制造文件修正、闭体分件和声明的名义拆装路径已有实际文件与检查；以下 H5、H4 等“当前”措辞均为历史。

- [H6 结构说明](mechanical/H6-body/README.md)、[独立验收](verification/h6/README.md)、[本批条件与未验项](requirements/h6-acceptance-matrix.json)、[下一批执行与验收](requirements/h6-next-batch-plan.md)。
- [H1E 原生工程](ecad/Jingjing-Speaker-H1E/Jingjing-Speaker-H1E.eprj3)、[制造修正说明](requirements/h1e-current-review.md)。需保留整个原生目录；原始导出与规范化 CAM 分开保存，厂家工艺确认尚未完成。
- [可编辑 Blender](mechanical/H6-body/skin/output/Jingjing_H6_print_parts_review_candidate.blend)、[GLB](mechanical/H6-body/skin/output/Jingjing_H6_print_parts_review_candidate.glb)、[工程装配 STEP](mechanical/H6-body/H6_engineering_assembly.step)。复杂角色曲面以13个实际STL为准，工程STEP不冒充完整角色曲面。
- [唯一角色分件清单](mechanical/H6-body/skin/delivery-manifest.json)、[全部加工类别](mechanical/H6-body/fabrication-part-register.json)：13个角色件和6个内部／底座塑件，合计19个刚性塑料打印候选；金属、磁体、密封垫、PCB和器件包络各自列明。不要批量打印construction、history或未列为当前的output。
- 电子件留在身体和裙内：主板50×40mm、音频板32×25mm、双麦板各6×8mm。后下裙沿原曲面并入可拆后盖，兼顾装好时的外观与支架退出通道；不另设背部大盒子。三点配重底座为160×150×19mm。
- 实际模型预览：[整体](mechanical/H6-body/skin/preview/H6_hero.png)、[正面](mechanical/H6-body/skin/preview/H6_front.png)、[背面](mechanical/H6-body/skin/preview/H6_rear.png)、[内部](mechanical/H6-body/skin/preview/H6_internal.png)、[分件](mechanical/H6-body/skin/preview/H6_exploded.png)。

本批是工程文件审阅交付。闭体和有限姿态几何通过，不等于已经验证最小壁厚、打印收缩、胶粘／磁吸保持力、手部及柔线维护。实物打印、厂家DFM、功耗、温升、音质、语音响应、射频、摩擦与强度仍未实测；外观由用户核对，本版没有新增审美认可。原34项、8个MAN编号、旧否决、失败证据和旧ZIP保持。
<!-- H6-CURRENT-END -->

---

<!-- H5-CURRENT-START -->
**当前入口：H5 贴合角色的闭壳装配与 H1D 四板原生 PCB 审阅候选。** 以 [H5 结构说明](mechanical/H5-body/README.md)、[H5 独立检查](verification/h5/README.md)和 [24 项增量验收](requirements/h5-acceptance-matrix.json)为准。以下 H4、H3、H1 的“当前”、未连接数量及通过结论均为原批次历史记录，保留供追溯。

- [嘉立创原生工程入口](ecad/Jingjing-Speaker-H1D/Jingjing-Speaker-H1D.eprj3)：需保留同目录完整工程；实际电气完成状态、制造输出及未关闭项见 [H1D 冻结清单](verification/h1d/H1D-delivery-manifest.json)。
- [完整角色 Blender](mechanical/H5-body/skin/output/Jingjing_H5_closed_body_review_candidate.blend)、[GLB](mechanical/H5-body/skin/output/Jingjing_H5_closed_body_review_candidate.glb)、[工程装配 STEP](mechanical/H5-body/H5_engineering_assembly.step)。五个工程壳体已闭合；头发、四肢等装饰的可制造分件仍须继续完成。
- 真实场景预览：[正面](mechanical/H5-body/skin/preview/H5_front.png)、[侧面](mechanical/H5-body/skin/preview/H5_side.png)、[背面](mechanical/H5-body/skin/preview/H5_rear.png)、[内部](mechanical/H5-body/skin/preview/H5_internal.png)。外观仍由用户核对，不自行认定已获认可。

主板为 50×40 mm，音频板为 32×25 mm，麦克风小板为 6×8 mm；电子结构和排线进入身体、裙子的曲面轮廓。最终原生器件位置已同步到装配。310 个声明实体／包络的静态及选定拆装路径通过各自几何子检查，功耗、音质、语音、温升、射频与实物稳定性尚未实测。本批交付工程文件，不宣称整机制造或性能放行。

下一批的具体执行顺序和验收条件见 [H5 后续计划](mechanical/H5-body/README.md#后续执行顺序)。原 34 项、8 个 MAN 编号、旧模型、失败及旧 ZIP 均保留。
<!-- H5-CURRENT-END -->

---

<!-- H4S-CURRENT-START -->
**当前：H1C 紧凑四板和贴身薄背壳已有真实工程候选，整机尚未放行。** 旧大背盒已被否决并作为历史保留；新脸部、身材和整体外观没有新增认可。双麦、ADC/DAC、AEC 与物理静音保持。

原生四板已回读核对 **164 个实例、545 个逻辑引脚、31 个 NC**；558 个物理焊盘记录中包含 2 个无电气连接的 USB 定位孔。158 个默认装配器件都有独立包络，另有 2 个 DNP 和 4 个铜测试点。[58种器件尺寸登记](requirements/h1c-component-height-register.json)中，5 个 JST 实例仍缺厂家最大公差；PCB 尚未布线，USB 钻孔制造输出尚未验证。

曲面后盖已有实际声孔、通风孔、导声管和螺钉接口。人物源仍**不是完整闭合、可打印的外壳**。已保留固定边框的失败，并实际验证卸盖→取边框→拆支架/音频托盘→抬起并后移主板的有限几何路径。258个声明实体静态检查未发现超过0.01mm³的非预期交叠，6处接头插合包络另列。源皮、全部线束、手部和实际工具仍未完成装拆验证。

双麦名义间距33.81mm低于40–65mm建议；两孔外向轴线分别在约5.076/5.079mm遇到邻近Body，声学未通过。查看[最终侧视](mechanical/H4-slim/skin/preview/H4_side.png)、[背视](mechanical/H4-slim/skin/preview/H4_rear.png)、[内部](mechanical/H4-slim/skin/preview/H4_internal.png)与[可编辑Blender](mechanical/H4-slim/skin/output/Jingjing_H4_slim_review_candidate.blend)。

新稳定性门槛为世界 Z300mm 头顶施力，保守四脚倾倒阈值至少 **1.2N**。当前质量情景计算约 **1.31N**；角色及器件质量尚未称重，缺一脚和摩擦条件未通过实样验证，不能据此宣称已经站稳。

见[本轮独立审核](verification/h4-slim/README.md)、[24项当前清单](verification/h4-slim/pending-checks.json)、[原34项验收矩阵](requirements/acceptance-matrix.json)。原 MAN 编号、旧批准与否决、失败证据和 ZIP 保留；以下旧批次的“当前”均为历史。
<!-- H4S-CURRENT-END -->

---

<!-- H3I-CURRENT-START -->
**当前：H3I 配套结构候选已实作，整机尚不能制造或认定装配通过。** 角色候选等比例放大至约300mm，PCB与五金保持真实尺寸；已建支架配对螺丝孔、内部承力框、可拆后盖、109个后向声孔及25个电子仓通风孔。人物源仍是动画网格，**不是完整闭合、可打印的外壳**；H1R3e脸部和身材没有新的用户认可。

当前外观集成候选：查看[I3背视图](mechanical/H3I-enclosure/skin/preview-delivery/H3I_I3_rear.png)、[内部视图](mechanical/H3I-enclosure/skin/preview-delivery/H3I_I3_internal.png)、[可编辑Blender](mechanical/H3I-enclosure/skin/output-delivery/Jingjing_H3I_I3_review_candidate.blend)、[GLB](mechanical/H3I-enclosure/skin/output-delivery/Jingjing_H3I_I3_review_candidate.glb)及[候选限制](mechanical/H3I-enclosure/skin/README.md)。旧目录名称带final的I2文件属于历史，不能替代I3。

查看[本批结构与真实CAD](mechanical/H3I-enclosure/README.md)、[剖面及孔位](mechanical/H3I-enclosure/preview/H3I_CAD_section_and_ports.png)、[独立复核](verification/h3i/H3I-independent-review.md)与[当前验收矩阵](requirements/acceptance-matrix.json)。62个声明对象的STEP读回、孔位、螺母侧插和已建结构静态检查通过；这不等于160位号全部装入。139个位号仍暂存，134个默认装配器件缺精确高度，PCB尚未布线。

**当前排线候选确实穿过载体，麦克风外部短密封声路也未完成。** 下一批先收紧PCB/连接器与线束路线，再完成角色闭壳分件、接口开口和整体装拆顺序。旧J1制造违规及MIC焊膏问题继续保留。

S3计算在声明质量情景、四脚有效接触下，世界200mm高度的保守倾倒阈值约1.30N，300mm头顶约0.89N；少一脚接触仍可能失稳。功耗/温升、漏气/音质、语音响应、摩擦及接头强度均待实测。音频0.712W名义输出与未实现−3dB限幅后的0.357W分别记录，不能当实测或硬件热上限。

局部过渡壳现用I3主连通块，已与56个已建物理/关键器件参考复核，无超过0.01mm³阈值的实体交叠；另外14个无固定碎片只保留为失败证据。底沿与人物源皮仍未闭合，不能当完整可打印外壳。见[连接圈复核与碎片记录](verification/h3i/skin-I3-fragmentation-review.json)。

本批用户原文、允许轻微放大和外观待审状态见[反馈记录](requirements/h3i-enclosure-feedback.json)。原电气网表通过结果保持其版本有效，原34项及MAN编号、旧失败和旧ZIP均保留。

以下为此前批次的历史记录，其“当前”或通过表述不代表H3I已获认可。
<!-- H3I-CURRENT-END -->

---

**当前状态：H1R3e 脸部候选待审，S2 支架静力分析与实际 CAD 已完成本批。** 用户明确指出脸部有恐怖谷观感，并要求分析能否站稳；此前 H1R2/A2 身材和整体外观也未新增认可。当前双脚姿态不能作为独立稳站的交付依据，推荐继续配套支架；这不是实物站稳或制造验收通过。

脸部已做鼻唇局部改模、去鼻尖亮片及绘制感眼材质，查看[旧/新脸近景](mechanical/H1R3-face/preview-R3e-final/H1R3e_face_review_comparison.png)、[脸部可编辑模型](mechanical/H1R3-face/output/Jingjing_H1R3e_face_candidate.blend)与[候选及失败记录](mechanical/H1R3-face/README.md)。R3e仍有平涂感和虹膜偏灰意见，不能自行认定恐怖谷已经消除。

支架采用130×120 mm底座、低位配重、16×3 mm裙后背撑和四个可调脚；角色端内框接头仍待落实。查看[支架预览](mechanical/H3S-stability/design/preview/S2_support_review.png)、[支架STEP](mechanical/H3S-stability/design/output/S2_support_assembly.step)、[组合Blender](mechanical/H3S-stability/design/output/S2_character_support_concept.blend)、[分析报告](mechanical/H3S-stability/stability-review.md)和[结构说明](mechanical/H3S-stability/design/README.md)。四脚中心的保守模型在世界Z200 mm处得到约1.036 N阈值；头顶降至约0.839 N，少一脚有效接触仍可能失稳，实际摩擦、质量、连接和调平必须后续检查。

本轮已获允许根据稳定性需要评估配套机械支架，扬声器及语音电子仍放在角色身体内；历史“无独立音箱底座”不应被解释为禁止机械支架。见[本轮原文与评估范围](requirements/h1r3-face-stability-feedback.json)、[当前验收矩阵](requirements/acceptance-matrix.json)和[状态保留验证](verification/H1R3-feedback-state-validation.json)。电气网表通过结果保持其原版本有效。

以下 H1R2 候选、此前反馈和交付入口保留供追溯，不代表脸部、身材、站稳或制造已获通过。

---

**当前状态更新：H1R2 外观重做，尚未认可。** 用户明确指出 H1/H2A 身材比例有问题，并强调在满足功能的同时兼顾外观。旧 H2A 结构与板位不再冻结；此前外观认可仅保留为历史。工程侧已生成推荐候选 A2，仍需用户核对，不能预先视为通过。

H1R2 A2 从作者原始网格重新调整肩腰、裙摆和腿部比例，整体约 250 mm 高、裙最大宽约 92.8 mm，并局部整理前发束以露出腰带和围裙。查看[正面](mechanical/H1R2/preview-final/H1R2_A2_front.png)、[侧面](mechanical/H1R2/preview-final/H1R2_A2_side.png)、[四分之三视角](mechanical/H1R2/preview-final/H1R2_A2_threequarter.png)；源文件为 [Blender](mechanical/H1R2/output/Jingjing_H1R2_A2_appearance_candidate.blend) 与 [GLB](mechanical/H1R2/output/Jingjing_H1R2_A2_appearance_candidate.glb)。它们是外观候选，不是可打印外壳；A/B 首轮低清及旧版对照保留在 H1R2 目录。

优先看[新旧同尺度对照](mechanical/H1R2/preview-final/H1R2_review_comparison.png)与[正侧背三视图](mechanical/H1R2/preview-final/H1R2_three_views.png)。[独立模型读回](mechanical/H1R2/evidence/final-independent-readback.json)确认源拓扑/UV及未调整部位保持一致；[A2筛查适用范围](requirements/h1r2-A2-screen-applicability.json)仅覆盖未改变的表面，不能替代装配检查。

[实际网格空间初筛](requirements/h1r2-A-hardware-space-screen.md)提供可继续研究的喇叭位置；旧主板外框需重新设计，30×50 mm 的比较仅是空板包络。新造型尚未完成声腔、元件布局、承力与散热验证；不得将初筛视为完整装配通过。

已通过的 H1 电气网表检查保持有效；几何安装将在新外观确认后重验。见[本轮原文反馈](requirements/h1r2-appearance-feedback.json)、[H1R2视觉检查](requirements/h1r2-visual-review-criteria.json)、[当前验收矩阵](requirements/acceptance-matrix.json)和[重开验证](verification/H1R2-appearance-validation.json)。

以下保留 **H1/H2A 历史交付记录**，其中“已认可”等表述描述当时状态，不代表 H1R2 或当前机械方案已通过。

---

更新：2026-12-05。当前为 **H1 原理图 / H2A 初步布局与内部结构设计包**，已生成可编辑嘉立创原生工程。**PCB 尚未布线，不能投板或生产。** 12 月 7 日目标为可编辑 PCB 工程与配套设计文件；实机功耗、温升、语音和装配验收属于后续阶段。

设备 USB-C 常供电、允许联网推理，角色身体容纳扬声器和电子结构，没有独立音箱底座。用户已认可 H1 角色外观方向，工程侧继续完成封装、布线及结构；实质改变外观时再提交形象核对。

## 交付入口

- [嘉立创原生工程](ecad/Jingjing-Speaker-H1/Jingjing-Speaker-H1.eprj3)：须保留同目录全部 sch、pcb 等文件，不能只复制入口文件。
- [27 页原生原理图 PDF](exports/Jingjing-H1-schematic-review.pdf)：主板 16 页、音频板 11 页，全部无界面渲染检查；阅读副本不替代可编辑源或制造文件。
- [H1/H2A 阶段报告](verification/H1-H2A-report.md)、[34 项验收矩阵](requirements/acceptance-matrix.json)、[本批文档验证](verification/H1-H2A-validation.json)。原 MAN 人工编号与历史失败保留。
- [当前电气/BOM基线](requirements/h1-current-baseline.md)、[逐项 BOM](requirements/h1-bom.json)、[分批计划](requirements/implementation-plan.md)、[固件接口](requirements/firmware-interface.md)。现有服务未因接口设计而被改写或宣称接通。
- [H2A内部结构说明](mechanical/H2A/README.md)、[装配 STEP](mechanical/H2A/output/H2A_internal_engineering_assembly.step)、[Blender 装配工程](mechanical/H2A/output/H2A_approved_skin_internal_assembly.blend)、[剖面对照预览](mechanical/H2A/preview/H2A_engineering_review.png)。

## 已验证的范围

两板原理图合计 **160 实例、520 逻辑引脚、31 真 NC**，独立逐脚网表检查通过，原生 SCH DRC 为零。**528 个物理焊盘网络**一致；逻辑引脚与重复物理焊盘不能混计。两板四层板框及孔位已建立，**21 个关键器件已定位、139 个仍在暂存区**。

完整原生目录实际复制并两次后台复开，最后 **21/21 项往返检查通过**；两板再次独立网表核验均零错误。复开中曾出现 Main PCB 元数据网表错误及 Audio CLI Unicode 传输差异，已修复并保留失败证据。参见[往返报告](verification/h1/native-roundtrip-report.json)、[最终独立网表](verification/h1/final-reopened-native-netlist-comparison.json)、[物理焊盘复核](verification/h1/final-pcb-pad-comparison.json)。通过范围是数据/网络/坐标持久性，未覆盖制造放行。

关键器件为 ESP32-S3、ES7210、ES8311 和 PAM8302A；两麦、DAC 前级 AEC 参考、物理断麦供电/模拟隔离均已进入原理图。USB-C 只在 CC 宣告 **3 A** 时启动主系统；数字/音频从同一 Buck 派生。功放默认每臂 150 kΩ，约 0.71 W/4 Ω 是名义估算；固件、真实声学、动态电源和时序仍待验证。

H2A 已独立重读 **23 个有效单实体 STEP**（含明确标识的参考包络）；保守净腔容下界 **65.09 mL**，两侧导音内衬各 **9.5 mm**。这些证明 CAD 数据有效，不代表完整角色可打印、能稳定承重或声学合格。

## 当前阻断与下一批

1. **PCB 未布线**：Main 280、Audio 215 项未连接；Main 另有现用 J1 的 2 项同封装间距错误。真实定位柱不能删孔掩盖。[H1B USB 替代候选](requirements/h1b-usb-replacement-review.md)尚未实施。
2. **完整 ERC 未放行**：库电气引脚类型存在 Undefined，SCH DRC 零加逐脚网表一致不能替代完整有类型电气规则。
3. **MIC DFM 未放行**：系统库实际焊盘及 A 面 180°方向已核；钢网开窗、铜趾和贴装公差须进一步收口，没有冒称已完成定制封装。
4. **结构未闭环**：角色装饰网格未封闭、加壁厚和分件；内框到鞋底承力链、重心、肩部短声孔及密封未完成。
5. **宽排线未扫掠**：原 ≤50 mm 假设已被空间距离推翻，现为 200 mm 首样候选；27×1.2 mm 排线全路线、跨品牌插接及弯曲/信号完整性未验。

下一批先 H1B 收口 USB 封装、MIC 钢网和有类型电气检查，再 H2B 完成全部布局布线及机械承力、宽排线、外壳分件。最终版本未连接为零、关键制造错误为零且机械接口闭环后，才能导出同版制造文件并进入 H4。每批保留失败并汇报下一步；本次没有采购、下单、打样或实机测试。

[H0-A 报告](verification/H0-A-report.md)、[H0 原生工程](ecad/Jingjing-Speaker-H0/Jingjing-Speaker-H0.eprj3)及各轮失败均保留，旧 9 器件/133 浮空脚不是当前 H1 状态。角色使用真实社区模型的可编辑派生，署名及 **CC BY-NC-SA 4.0** 见[来源记录](mechanical/source/PROVENANCE.md)与[H1说明](mechanical/H1/README.md)，不承诺商用授权。全部采用确认可后台执行的工具路径，没有弹出应用或原生 UI 回归。
