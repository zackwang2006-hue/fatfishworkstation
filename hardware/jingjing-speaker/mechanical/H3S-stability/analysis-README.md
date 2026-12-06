# H3S 站立分析文件

当前结果入口是 `stability-review.md`。这是工程假设下的刚体静态分析，**不是结构、装配、制造或样机验收通过**。

当前候选为 **S2**：3.2 mm 钢配重、16×3×112 mm 背撑、四个 M3 可调脚及独立 M2.5 底盖固定孔/柱。主评价使用四个脚垫中心的 R0 支撑多边形；R4/R5 为接触面积敏感性。地面 world Z=−13，world Z200/250 的力臂分别为213/263 mm。S1 与底盖紧固修改前的 S2 结果均保留历史。

| 文件 | 用途 |
|---|---|
| `shoe-contact-analysis.json` | 真实 Body 三角网格最低 0.05/0.2/0.5 mm 裁切、潜在接触凸包、腿截线 |
| `mass-budget.json` | 未壳化角色结构与装配硬件的质量/质心区间假设 |
| `stability-analysis.json` | 早期足迹和配重参数比较；底座质量为假定，不能替代实际 CAD 结果 |
| `cad-stand-stability.json` | 实际支架 CAD 质量/质心与角色质量预算组合；四垫/三垫及密度敏感性 |
| `stability-overview.png` | 原始鞋底与足迹参数比较图 |
| `cad-stand-overview.png` | 当前真实支架脚垫与质量敏感性图 |
| `sources.json` | 原始模型和权威公式/材料来源，包含访问失败状态 |
| `input-snapshots/` | 当前计算实际读取的 CAD 报告，按 SHA256 保存，避免后续输入变更丢失依据 |
| `history/` | 保留的旧地面高度假设、180 g 配重 CAD 源快照与计算结果 |
| `design/` | root 负责的支架 CAD；分析脚本只读取，不修改 |

后台复算顺序（从项目工作区根目录）：

```powershell
& 'hardware/jingjing-speaker/.venv/Scripts/python.exe' -X utf8 'hardware/jingjing-speaker/mechanical/H3S-stability/analyze_stability.py'
& 'hardware/jingjing-speaker/.venv/Scripts/python.exe' -X utf8 'hardware/jingjing-speaker/mechanical/H3S-stability/analyze_cad_stand.py'
& 'hardware/jingjing-speaker/.venv/Scripts/python.exe' -X utf8 'hardware/jingjing-speaker/mechanical/H3S-stability/write_analysis_review.py'
```

依赖项目已有 NumPy/SciPy/Shapely/Trimesh/Matplotlib，绘图固定 Agg，无 GUI。脚本输出会更新本目录当前结果；要比较新 CAD，先将旧输入和结果留在新建历史子目录。生成正文前会核对 CAD 源 SHA 是否仍匹配分析。

矩形质心解析算例已在 `analyze_cad_stand.py` 中检查。另由 integration 直接按多边形边法向独立复算，记录位于项目 `verification/h1r3/stability-independent-review.json`；该审核只验证数学及假设表述，不覆盖接触、结构或样机。若 CAD/预算改变需重新绑定输入并复核。
