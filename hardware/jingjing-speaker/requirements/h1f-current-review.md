# H1F：六个 USB 回流地孔增量

H1F 是 H1E 的独立副本，只在 MainPower 增加 6 个 GND 通孔，铜径 0.508 mm、孔径 0.2032 mm。现有 1546 条走线、196 个旧过孔、元件焊盘、位置、板框、安装孔、地铜及叠层均保持。已保存、关闭、重开核对：Main PCB DRC 为 0；原 Main J1 的 SCH ATTRMATCHCODE 警告保留。Audio/Mic 原生文件与 H1E 逐字节相同，继承既有验证，不重复导出冒充新验证。

实际孔位（板局部 mm）：(9.066, 7.095)、(11.115, 2.755)、(15.142, 2.291)、(15.811, 5.485)、(17.433, 17.052)、(15.384, 14.828)。这些孔提供更近的 L2/L5 地连接；不宣称每个信号换层都已具备对称的一对回流孔，也不以孔数量替代回流/SI 评估。

## 本批保留的电气缺口

- USB D1 至 R1/R2 的非成对段未修改；两种连接器插向至 MCU 的几何路径差约为 5.48/5.33 mm。它不是 USB Full-Speed 已实测故障，但不满足当前成对、等长布线目标。27 组固定其他铜的共同通道候选全部未通过，碰撞对象/参数保留在 `verification/h1f/usb-bounded-pair-candidates.json`。这是有限搜索失败，不是无解证明。下一次应联合调整该区域的 PA 输出铜及局部低件逃线，而非单端蛇形补总长度。
- Audio MCLK 的 15.319 mm L3 支路及与 MIC2_OUT 的同层近走仍存在。L3/L4 之间没有地隔层。无 rip 外层局部搜索失败已保留，本批没有开展整板重布。
- 90 Ω ±10% 是 USB 受控阻抗要求；不能把局部 5 mil/6 mil 均匀线估算套到当前整条非成对路由。厂家叠层、补偿、测试券和实测 SI/EMI 仍待确认。
- H7 功率模型没有发现必须立即改料的确定直流缺陷，不代表热、Wi-Fi 并发、电源跌落、音频削顶或负载瞬态已通过。见 `requirements/h7-power-review.md`。

## 文件与制造口径

当前 Main CAM 是 `verification/h1f/cam/normalized/MainPower-H1F-normalized-Gerber.zip`。原生导出也保留在 `verification/h1f/cam/native/`。规范化仍只按白名单移除 NPTH 孔内 1 µm 铜闪点及无效零长度轮廓命令；没有宣称原生导出器已经修复。其余三板使用 H1E `normalized-final-v4` 的对应 ZIP，精确路径/SHA 列于交付清单，不使用旧 Main CAM 代替本版。

原始网表字符串比较曾为 false：唯一差异为顶层 `projectId`，新项目身份变化；原始失败报告保留。v2 仅排除此明确元数据，全部剩余 JSON 递归严格相等，没有忽略组件、针脚或网络。

制造要求见 `h1f-manufacturing-process.json` 和 378 个真实过孔的 `h1f-via-manufacturing-map.json`。Component PTH/NPTH 不可作为填孔过孔；总钻孔文件已含 via-only 子集，不能重复下钻。POFV/填孔盖铜、彩色 1 oz 阻焊规则、钢网厚度及 DNP 打膏、双面贴装方向、拼板/载具仍需工厂确认。本版是审查增量，**不是生产放行包**。

下一步是联动解决 USB 局部成对通道及 Audio MCLK 邻走，再做受影响项实际原生/CAM复核与样机测试；不得用本批 DRC 0 取代这两项。
