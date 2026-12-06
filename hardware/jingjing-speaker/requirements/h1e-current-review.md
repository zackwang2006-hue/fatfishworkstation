# H1E 制造文件修订入口

本版由冻结的 H1D 派生，保留四板电路、布线、铜皮、过孔、板框、安装孔、器件位置和外部机械变换。只修正钢网定义及表面焊盘阻焊开窗，并提供可追溯的 CAM 规范化副本。它是供板厂/贴装厂审核的制造候选，未下单、未实物验证。

## 当前文件

- 原生工程：`ecad/Jingjing-Speaker-H1E/Jingjing-Speaker-H1E.eprj3`。
- 真实原生导出：`verification/h1e/cam/native-final-v4/`；这是软件直接输出，保留其 NPTH 中心 1µm 闪点及区域重复顶点。
- 规范化制造候选：`verification/h1e/cam/normalized-final-v4/`；不要与上面的原始输出混称。
- 逐行差异：该目录 `normalization-manifest.json`。原始 ZIP、所有原钻孔文件和历史失败均保留。
- 完整交付入口：`verification/h1e/H1E-delivery-manifest.json`。独立几何/网络审核由 `verification/h6/manufacturing/` 报告控制。

## 本批实际验收

最终独立检查确认：164个原生实例、541个逻辑针脚一致；529个实际钢网窗口均未越出自身焊盘；4个测试点及2个焊线端子没有膏窗；8个阻焊面均没有小于0.10mm的正桥。规范化CAM四板功能网全连、无跨网短接或缺铜种子，过孔孔边到异网铜不小于0.20mm，阻焊开窗到异网铜不小于0.09mm。134项规范化白名单检查全部通过。

Main地多边形存在1×10^-5mm坐标量化级差异，因此没有宣称与H1D的全部Gerber几何或字节完全相同；实际333个Main铜焊盘形状一致，最终功能铜网络检查通过。详细证据见`verification/h1e/release-gates.json`及其绑定的独立报告。

## 已实施的限定改动

六类封装的 60 个库钢网窗口以“原窗口与自身铜焊盘内缩区域的交集”重建，保留原缺口和 QFN 中心 EP 窗，不增加铜或借邻近走线掩盖越界。R0603/C0805/L0805 内缩每侧 0.010mm；ES8311、ES7210 外圈及 Mic C1206 每侧 0.005mm。0.10mm 钢网厚度仅用于面积比敏感性计算，未替厂家确定最终钢网工艺。

所有表面焊盘改为 1:1 阻焊开窗，真实通孔、非金属孔和过孔原设置保留。USB 库的零直径 `ROUND` 对象实际是表面焊盘，已单独识别；真实定位孔和壳脚槽不因此改变。依据为 JLC 当前 LDI 能力：1:1 开窗、绿色 1oz 阻焊桥不小于 0.10mm、开窗到相邻走线不小于 0.09mm；这些数值仍以最终实际 CAM 独立复核为准。

LCEDA 4.1.71 会把零铜 NPTH 夹成 1µm 铜闪点。规范化副本只将实际 NPTH 钻孔中心内的 60 个闪点改成同坐标无图形移动，保持坐标状态、孔径和钻孔文件不变。另删除 560 个已严格确认在 G36/G37 区域内的零长度直线段；Ucamco 2026.05 §4.10.3 p98 禁止这种区域轮廓段。区域外合法的零长度绘制不删除，圆弧、极性、宏、真实导线和铜盘不作此类改动。

## 制造约束和待验项

Main/Audio 采用 1.6mm 六层 JLC06161H-3313 候选；两块 Mic 为 1.0mm 双层。SMD 阻焊选择绿色 1oz 工艺口径，未以黑/白油的较大桥宽要求验收。主板和音频板的 via-in-pad 必须采用树脂填孔、整平、电镀铜盖孔；普通阻焊塞孔不足以替代，元件插脚 PTH 和 NPTH 不得填堵。精确过孔名单见 `h1e-via-manufacturing-map.json`。

`Drill_PTH_Through.DRL` 已含全部 PTH 和 via；`Drill_PTH_Through_Via.DRL` 只是其坐标子集，用于填孔工艺参考，不能作为第二次钻孔。提交板厂时须按工艺说明区分这两类文件。NPTH 文件独立保留。

仍需厂家确认：受控阻抗及叠层补偿/测试券、填盖孔清单、双面贴装顺序、钢网厚度与焊膏转移、拼板/工艺边/定位点、贴装角度与实际零件中心。BOM 和坐标由实际原生库存及设计意图派生，未冒充贴装厂批准的文件。C13/R19 默认不装；4 个铜测试点及2个焊线端子不重复采购。

三条既有 `ATTRMATCHCODE` 原理图警告（J1/MIC101/MIC102）保留：项目封装修订仍保留真实料号，不以删警告或改假料号处理。PCB DRC、CAM 连通、孔铜间距与钢网/阻焊几何合格均不等于 EMC、热、声学、焊接良率或整机实测通过。

## 来源

- JLC 当前制造能力：<https://jlcpcb.com/capabilities/pcb-capabilities>，本地缓存及 SHA 见 `verification/h1e/native-soldermask-repair-derivation.json`。
- Ucamco 2026.05 Gerber 规范：<https://www.ucamco.com/files/downloads/file_en/554/gerber-layer-format-specification-revision-2026-05_en.pdf>，本地 `verification/h1e/sources/Ucamco-Gerber-2026-05.pdf`。

下一步按最终独立报告处理真正剩余的几何缺口；已闭合后由板厂确认上述工艺参数，再准备拼板和小批实物验证。
