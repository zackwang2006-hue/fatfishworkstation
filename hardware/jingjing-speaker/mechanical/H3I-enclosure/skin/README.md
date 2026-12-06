# H3I I3 外壳与支架配合审阅候选

**本目录最新交付是 I3_review_candidate，仍不是可打印完整外壳。** 已处理真实后窗、关键参考件占用区、USB下向通道和后孔附近装饰干涉；背罩仍偏厚、具有背包感，底沿及原角色皮层接口未闭合。脸部和身材也没有新增用户认可。

## 唯一当前交付入口

- `output-delivery/Jingjing_H3I_I3_review_candidate.blend`
- `output-delivery/Jingjing_H3I_I3_review_candidate.glb`
- `output-delivery/SKIN_transition_I3_main_component.stl`：差集后仅保留的最大过渡片，闭合单体；不能据此推断整个人物外壳闭合。
- `preview-delivery/H3I_I3_front.png`、`H3I_I3_rear.png`、`H3I_I3_internal.png`：真实装配前、背及去皮内部视图。
- `evidence-delivery/`：差集、碎片、最新读回与导出记录。`artifact-manifest.json` 单列当前主文件及SHA。

`output/`、`output-I2/`、`output-final/`、对应旧预览均为历史过程或失败证据；不要将名字带final的旧I2文件当本批交付。I2曾发生连接圈布尔为空，随后又发现与载体等相交；这些文件和日志完整保留。

最终保存文件已另起无界面进程读回：`evidence-delivery/I3-native-readback.json` 的10项文件/几何子检查通过。66个角色网格相对最终避让前逐顶点、逐三角形一致；Head相对R3e统一1.20倍的最大浮点差为0.00002384mm；CAD仍为62项，GLB仅包含其中56个物理/参考件，过渡片4616面确实进入GLB。原皮与关键参考件的表面BVH没有检出交叉，这个范围不包含完整布局、壁厚及封壳结论。独立实体检查见根工程 `verification/h3i/skin-adapter-CAD-intersections.json`：56件中最大交集数值残值为0.0000031043mm³，无超过0.01mm³项。

## 本批实际改变

角色从 H1R3e **统一XYZ放大1.20倍**，本体约300mm高；脸部没有继续迭代，网格UV和原比例保留。PCB、40mm扬声器、连接器、螺钉、孔径与CAD实体均保持物理原尺寸，不随角色缩放。CAD只取根目录 `cad-report.json` 最终62项清单，构造用01/10/16不重复装入；最终载体是00_integrated_load_carrier。

原后裙/被罩覆盖的后体、里腿及部分装饰网格进行了真实裁切。按同尺度三角面面积差计算，Body移除约 **11,955.64mm²**，裙网格移除约 **10,493.79mm²**；这是包含内部和重叠表层的表面积，不是实体材料体积。主板/静音的后续裁切仅限净空盒内、在原Y向前后外层之间至少0.8mm的内部褶层；保留了覆盖它们的外裙层，没有靠隐藏PCB渲染来掩盖穿出。前脸、前裙整体轮廓没有为腾空间而横向撑宽。

USB按暂定插头包络，实际切开 `X[8.5,26.5]、Y[20,30]、Z[45,90]mm` 的下向通道；原裙皮和过渡片都处理了孔道。该18×10mm插头外包络未采购锁定，现有USB原生封装制造问题仍在，不能称插拔、线缆弯折或量产接口通过。

原物理后盖包含109个φ2.4mm出声孔，以及独立的下进气/上排气槽；孔来自真实CAD切除，不是贴图。近邻后发束及一段尾部仅做小范围后移。孔面Y44之后，声孔中心射线仍有13条碰到远处发束，但最近间距约 **6.26mm**；散热槽有8条视线命中，最近尾饰约 **4.04mm**。两类中心线的 `<2mm` 近贴风险计数均为0。**远处视线遮挡不等于孔口封死**；这些中心线检查也不等于全孔面积、声学或热流场已验证。

支架承力孔、螺栓、间隔套、载体块与盖上穿越区采用统一世界坐标，见根 `parameters.json`。装饰皮不作为已验证承力件；真实强度、抗倾倒、滑移、螺纹保持及装拆验证仍按工程检查项执行。

## 已发现并保留的失败与当前限制

1. I2的米制Blender布尔曾把过渡片变成空网格；独立读回检出了这一点。改用毫米空间Manifold CSG恢复闭合片并开USB通道，保留原空网格和失败日志。
2. 独立检查又发现过渡片与载体约476.29mm³、线孔塞约2.108mm³、后盖约0.0178mm³相交。实际差集消除了这三个交叠，而不是把它们写成可忽略的贴合。
3. 差集结果分为15块。本批仅保留 **1449.149mm³、4616面** 的最大闭合主块；另外14块、合计 **67.2546mm³** 无可靠固定方式，全部移出装配并保存在 `evidence-delivery/unsecured-fragments/`。因此**底沿/源皮接口仍未闭合**，不能提供“完整可打印外壳已完成”的结论。
4. 原角色裙、发、身体本来就是开放且重叠的展示网格。过渡片是Y方向差分厚度的候选，法向最小壁厚、上腰26处向内取锚点、焊边、缝隙和打印拆件仍需重做。单个STL闭合并不解决整机皮层连接。
5. 当前背盖仍显厚重。下一批应遵循根工程的紧凑PCB/FFC路线，缩减背部体积后重做过渡壳，不能为了冻结旧大板继续破坏角色外观。
6. 主板/音频板仍有未完成布局的器件；本批可核的是现有板形与关键包络。表面BVH未检出交叉、名义实体无交叠，都不能替代完整PCB装配、容差、拆装路径和实际功能验收。麦孔及短导声结构也没有在本批冒称完成。

## 复现与来源

当前角色源：`../../H1R3-face/output/Jingjing_H1R3e_face_candidate.blend`，SHA256 `eb7f20659c340bf0b059ed95bae07159480ed54063d601883b2d9a61d977d413`。冻结CAD报告SHA256 `1276f1df867b2cb2372fb2f803aade4fa1bdb9067774b67e23248a13651e5900`。

原角色“溟月”：上善无形；女仆设计：ZipZipPipe；3D：ニケ（tegnike），源仓库 https://github.com/tegnike/deepseek-chan-vrm ，commit `3aceb037df7a8b8126efea89d3a75664d1af868d`。角色派生继续使用CC BY-NC-SA4.0，完整许可在 `../../source/`。

所有Blender调用使用 `--background --factory-startup --disable-autoexec`；没有弹窗或运行来源文件脚本。先运行 extract/analyze/probe，再 build_skin_assembly、build_skin_revision2；USB布尔修复及载体避让由 repair_adapter、clear_adapter_to_CAD、retain_main_adapter完成；最终用 finalize_I3_review，独立读回另起后台进程。Manifold3.5.5仅安装于现有工作区 `.venv`，没有运行UI安装器。旧失败不删除。
