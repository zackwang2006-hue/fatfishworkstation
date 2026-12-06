# H9 制造审查规格（未下单、未生产放行）

本包只补齐冻结 H1G 的加工与装配要求；不改原生板、CAM、电路或外观。436 项文件/尺寸/位号一致性检查通过，但板厂尚未对本单的叠层、阻抗、钢网和双面拼板批准。

当前数据：Main 50×40 / Audio 32×25，6层1.6mm；两Mic 6×8，2层1.0mm。Main/Audio使用H1G规范化CAM，Mic按SHA继承H1E。156实装件、2DNP、4铜测试点、2非采购焊线端子；3条原理图属性警告保留。

可复算：在项目根运行 `.venv/Scripts/python.exe verification/h9/manufacturing/check_consistency.py --output recheck-新时间.json`；脚本拒绝覆盖已有证据。它核40原生所在冻结468文件、真实DRL/槽/边框、374个via与实际坐标、164BOM/CPL位号以及USB实际共同间距，不重跑H8全板DRC/网络图。

## 工程指示与厂家回签

### H9-MFG-01 受控文件与加工入口

按冻结 H1G 清单加工；主/音板使用 H1G normalized-final，麦板使用明确继承 H1E ZIP。未经版本升级不得修改电路、单板形、安装孔、器件身份/位置。原始导出与规范化派生都保留。

厂家需确认：收件清单/版本/4板用量与所有代料先书面确认；工厂 CAM 工程补偿后返回差异及校验和。

### H9-MFG-02 材料、层叠、板厚、表面

Main/Audio：6层，JLC06161H-3313 候选，成品1.6mm，外1oz/内0.5oz；L2/L5连续GND，L3/L4为信号且彼此无地隔。Mic：2层、1.0mm、外1oz。四板指定绿色阻焊/ENIG候选；不可擅换黑白油、2oz或HASL。

厂家需确认：确认实际材料牌号/Tg/Dk/Df、成品铜厚和板厚公差、ENIG厚度及环保等级。原生11层铜/介质字段和1.5384mm，不把它替代成品1.6mm控制；原生阻焊Er/厚度模板不是材料证书。

### H9-MFG-03 USB差分阻抗与测试券

Main USB_DP/DM_CONN及USB_DP/DM至U1：目标90Ω±10%。共同D1→R段Bottom 0.127mm宽/0.15494mm边距，L5参考；保留原Top支路及其L2参考。要求与实板同压合/铜/阻焊的外层差分测试券，记录TDR曲线、实测值、范围、批次和coupon对应层。

厂家需确认：厂家按真实叠层评估现W/S，明确蚀刻补偿及测试券W/S；任何需改成品几何/线间距的建议先回工程审。端口分叉/ESD焊盘/局部扇出非均匀，测试券通过不能替代整通道SI测试。

### H9-MFG-04 过孔填孔盖铜与分类

Main198孔和Audio172孔按 actual-via-process-list.csv：非导电树脂填孔、磨平、电镀盖铜。不是绿油塞孔/仅盖油。Mic各2普通via另议盖油；J201/J301手焊PTH及所有器件PTH/NPTH绝不填塞。

厂家需确认：逐孔核对钻径、盖铜平整/凹陷、孔壁镀铜最低/平均值和验收截面；页面18µm为平均孔铜，不能作为最小保证。确认POFV、普通PTH/NPTH三类独立处理并返图。

### H9-MFG-05 孔、槽、边框和分板

以实际GKO和DRL加工。Main50×40且后两角2×2倒角；Audio32×25；Mic6×8。J1四1.2×0.6mm plated slots与两Ø0.71NPTH保留；SW4两2×1mm plated slots保留；不能删定位孔解决加工。

厂家需确认：声明Excellon孔径是设计成孔要求，确认钻头补偿/成品公差；若Ø.71定位孔或小麦焊孔需收紧公差，先核接插件实体/线股径再报价。总PTH文件已包含via，via-only是工艺参考子集，禁止再钻一次。

### H9-MFG-06 铜线、阻焊和数值边界

一般信号4mil/4mil工程规则；不以此降低USB公共间距或已定功率线宽。真实Main/Audio外铜按1oz；不将内0.5oz当等载流。SMD阻焊1:1，绿色1oz桥≥0.10mm、开窗至异网铜≥0.09mm。

厂家需确认：接受真实量化坐标和制造公差后再审最紧处；当前CAM名义间距合格不是蚀刻/对位保证。不得自动删窄桥、放大mask或缩细功率颈部而不回传差异。

### H9-MFG-07 钢网、EP和焊膏转印

以当前GTP/GBP为几何基线；U101.33单窗面积5.0175104mm²约64%铜land，U102.21单窗1.8496544mm²约64%；U1.41为九分铜land/九窗，不误算每窗仅11%覆盖。麦每铜盘.60×.54、开口.55×.49，无穿板声孔。

厂家需确认：按U101 0.4mm脚距及所有双面器件提供钢网厚度/阶梯/切割/电抛光、开口面积比、EP是否分窗、合金粒度、SPI目标、空洞标准与MSL/回流温度/次数方案；任何EP/窗变更返图审核。

### H9-MFG-08 DNP与禁止打膏位置

默认C13/R19不装；本批建议首样也不打膏，须厂家从原钢网候选显式生成去除这四个窗的派生并返图/SHA，当前冻结CAM仍含四窗，未声称已去除。4铜TP和J201/J301焊线PTH无膏，禁止自动补窗。

厂家需确认：确认DNP stencil overlay、首件目检和实装BOM；若需预留锡量采用别的方案须明确批准，不把空位误当漏装。

### H9-MFG-09 双面位置、极性与机器角度

提供164原生实例表、156实装件位置及pin1复核表；坐标单位mm、板本地基准和面别保留。不要对Bottom盲套镜像或180减角。当前是native origin/rotation，不承诺均为真吸取中心或机库零角。

厂家需确认：厂家逐位号将MPN/封装/吸取中心、0°/底面规则及pin1/二极管/LED极性与装配图对齐，返上下视图。J1、SW4、MIC101/102与所有IC必须人工交叉确认；不可只凭DRC或C号。

### H9-MFG-10 拼板、轨道、Fiducial及夹具

四板均有双面件；要求Standard PCBA或等效双面能力。单板尺寸保持，Main/Audio各自拼板，左右Mic可同一已区分位置的专用面板。工程初值≥70×70mm、≤250×250mm，约5mm工艺边、Ø2工具孔、Ø1基准点；具体拼板图未生成。

厂家需确认：厂家出面板/支撑/桥位/分板方式、数量和面板CPL转换。避ESP天线边、FFC/USB开口、Mic顶声口与4线焊接区，不得改变单板铜或安装尺寸。禁止把板上安装孔当唯一传送定位、或默认6×8小板可散板机贴。

### H9-MFG-11 双面焊接顺序与麦小板工装

Main Top28/Bottom58；Audio Top12/Bottom54；每Mic上MIC/下C0G各1件。供评审的顺序为底面小件→顶面，重/通孔接插件末序补焊或受支撑回流；这是候选不是已验证工艺。

厂家需确认：确认托盘支点不压背面C0G/天线模块；麦声口不能吸取、进清洗液/胶/锡屑。Mic四PTH手焊后做线束卸力、显微镜/声口检查；激光/铣分板防粉尘。锁定实际线股与焊点凸起，不用板厚名义值证明夹具适配。

### H9-MFG-12 检验、返图与放行

要求净表电测、AOI、细间距/EP X-ray或可接受替代、SPI和首件极性确认；返工不可磨去Mic声口或天线净空。保留Main J1及两Mic共3条原理图ATTRMATCHCODE警告，不能压掉当消除。

厂家需确认：先返DFM+阻抗/填孔/钢网/拼板/位置图确认，再制造首件；实际通电与语音验收沿原34+8编号，不由本表代签。

## 官方依据与使用边界

能力网页均于本批读取并缓存原文、时间和SHA，索引见 `verification/h9/manufacturing/sources/source-index.json`。数值以完整规格JSON及当前加工文件为准；网页能力不是报价批准。

- [JLC-rigid-capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)
- [JLC-stackup](https://jlcpcb.com/impedance)
- [JLC-assembly-capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)
- [JLC-pick-place](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly)
- [JLC-process-edges](https://jlcpcb.com/help/article/specifications-for-adding-process-edges-and-positioning-holes)
- [JLC-impedance-testing](https://jlcpcb.com/blog/pcb-impedance-testing)
- [TI-QFN-SON-SLUA271C](https://www.ti.com/lit/an/slua271c/slua271c.pdf)

下一批：先拿厂家DFM/叠层与测试券、POFV、钢网去DNP四窗、拼板/位置图的逐项回签；需要改变铜或器件时另开PCB版本。拿到首件后按原验收编号做通电/USB/语音/热测试，不把此次资料核对写成样机通过。
