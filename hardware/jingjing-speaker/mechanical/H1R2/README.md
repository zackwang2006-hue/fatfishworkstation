# H1R2 A2：外观优先的角色比例候选

状态：**外观候选，待用户核对；不是可打印音箱壳体，未获装配/制造放行。** 本批从作者原始模型重新派生，保留旧 H1、H2A 和本批 A/B 第一轮低清。没有把旧 H1 再次压缩或把基础几何体替换成角色。

## 推荐文件

- `output/Jingjing_H1R2_A2_appearance_candidate.blend`：可编辑真实角色网格、贴图和中性灯光场景；唯一最终 Blender 候选。
- `output/Jingjing_H1R2_A2_appearance_candidate.glb`：仅角色模型，米制，glTF Y-up；不含摄影地面和灯光。
- `preview-final/H1R2_A2_front.png`、`H1R2_A2_side.png`、`H1R2_A2_rear.png`、`H1R2_A2_threequarter.png`：900×1200、24 samples 的真实 Blender 渲染。角色不透明，不叠放硬件，不是 AI 效果图。
- `preview-final/H1R2_review_comparison.png`：旧 H1 正面 / 新 A2 正面 / 新 A2 3/4 / 新 A2 侧面，同一 300mm 正交视场、同一光照响应、同图像尺度。旧约220mm，新约250mm。
- `preview-final/H1R2_three_views.png`：新 A2 正、侧、背；仅供外观核对。

`preview-low/` 是 A/B 及旧 H1 第一轮低清，`preview-A2/` 是前发修正低清。`output/H1R2_low_preview_candidates.blend` 和 `H1R2_A2_preview.blend` 属生成过程中保留的中间证据，不是多个最终版本，也不需重复对外大包。

## 改动与尺寸

头部采用统一 XYZ 缩放，保持原脸部轮廓、UV、眼鼻嘴拓扑。身体恢复肩—胸—腰的连续高度，裙摆改为适度 A 字并露出小腿。下段头发与躯干采用独立变换，避免旧 H1 纵向压扁后形成水平发圈。前臂以原骨架收臂，女仆服装、鲸鱼围裙、鳍耳、头饰和鲸尾保留，未改变服装遮盖意图。

推荐 A2 完整外包络为 **104.638×103.893×249.962mm**（X宽、Y深、Z高，包含全部发梢/鲸尾）。裙网格包络 **92.770×69.595×80.000mm**，Z=57..137mm。头网格包络 **76.505×34.234×51.831mm**。这些是外表面顶点范围，不能当内部可用空间。

A 的“3.8 头单位”参数实际使用原模型颈部至发顶区间作为可复现代理，不是标准解剖头高测量。外观协调性优先于固定头身比。原骨架的膝、踝 Z 映射约70.46、16.07mm；裙最低57mm，属于整体可见腿部的辅助解释，不能替代实际轮廓目检或精确解剖尺寸。B 约260mm，仅作本轮较常规少女比例的低清对照。

A2 相比 A1 只局部改变六束前发：已映射 Z<175mm 的部分按 `Z'=175+0.55×(Z−175)` 缩短，并在140..175mm区间平滑向左右外拨最多10mm；Y不变。刘海、脸和其余网格不动。腰带、围裙及鲸鱼图案因此更清晰。`evidence/final-independent-readback.json` 逐顶点证明 Body、Head、Spring_59_skirt 与 A1 筛查输入完全相同；不能把前发形变扩大解释为装配已通过。

## 来源与验证

源仓库：https://github.com/tegnike/deepseek-chan-vrm ，固定提交 `3aceb037df7a8b8126efea89d3a75664d1af868d`。

原角色“溟月”：**上善无形**；女仆设计：**ZipZipPipe**；3D：**ニケ（tegnike）**。派生沿用 **CC BY-NC-SA 4.0**：署名、非商业、同协议分享。免费可下载不等于无条件商业开源。完整许可、中文说明、下载记录位于 `../source/`；本批没有改变这些授权条件。

原始 `../source/tegnike-DeepSeek-chan.blend` SHA256：`b9326bcc62988be97a22d3ef73c8401121dfbd321a5bfca95a84238d3052602a`，保留不变。旧 H1 SHA256：`db5d6d8a8aab07e0cf27c5662f43fef9441f88d4ac0ac1276d21c29c2b25bf7b`，保留不变。最终候选沿用66个作者网格、54,068个顶点；生成时逐网格验证面拓扑与UV不变，最终另进程重新读回核对。

审计入口：`evidence/candidate-comparison.json`（A/B参数）、`candidate_A2.json`（A2真实变换）、`A_iteration1_meshes.npz/json`（必要空间筛查快照）、`final-render-export.json`（导出/贴图/文件SHA）、`final-independent-readback.json`（独立读回）。审计只证明对应范围，没有证明水密、壁厚或制造性。

## 与硬件的边界

硬件初步筛查见项目 `requirements/h1r2-A-hardware-space-screen.json`。它绑定 A1 NPZ SHA256 `244475c3c95e3ebc46b991be983f0d53efea2ca204b74d4a4dc4c53f8905d3fd`。A2 的 Body/Head/裙逐点不变，因此这些表面的必要外包络筛查可追溯；结果仅表示部分 Ø40.2×6.5mm 单元位置尚未被必要条件排除，**不表示可装入**。模型有开放/重叠表面，还没有内部壁厚、喇叭夹圈、密闭后腔、维修盖、支撑路径与导声孔。

原65×55mm主板、60×25mm音频板、旧腔体及 H2A 支架不得直接认定适配本外形。后续允许电路板形、布局和整机摆放反向配合外观；30×50mm只是空板空间探针，不是已实现电路。保留 USB-C 常电、实际双麦、密闭扬声器后腔和角色身体本身即音箱的目标，不增加独立音箱底座。本批停止于外观和必要空间证据，下一批再按用户反馈做工程挖壳、承力与PCB协同。

## 无界面复现

使用 `TOOLING.md` 指定的官方 Blender，工作目录为 `mechanical`。每一步均带 `--background --factory-startup --disable-autoexec --threads 4 --python-exit-code 1`；不启用原模型脚本、不启动UI。源文件输入是原始 `source/tegnike-DeepSeek-chan.blend`。

1. 运行 `H1R2/derive_candidates.py`，生成第一轮 A/B 和同尺度旧 H1 对照；需要保留的旧 H1 `.blend`。
2. 对原始源文件运行 `H1R2/refine_A_front_hair.py`，重新派生 A2，不在压缩旧 H1 上二次形变。
3. 输入 `H1R2/output/H1R2_A2_preview.blend`，运行 `H1R2/finalize_A2.py`，生成最终渲染及单份 GLB/blend。
4. 输入最终 `.blend`，运行 `H1R2/verify_final.py`；普通 Python 运行 `H1R2/compose_and_manifest.py` 生成标注板和清单。

此目录为参数脚本和可编辑网格交付，不宣称已经完成可直接打印的实体外壳。
