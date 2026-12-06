# H1：从作者真实网格派生的 Q 版外观候选

状态：**外观待用户确认；未工程挖壳、未打印、未定型。** 本轮响应用户对 H0R1 外观的否决，实际处理作者角色网格。H0 文件与失败证据均保留。

## 可直接检查的结果

- `output/Jingjing_H1_source_derived_Q.blend`：可编辑网格、已打包原纹理、摄影机与灯光，含 H1 外观、原模型对照、工程包络叠放三个场景。
- `output/Jingjing_H1_source_derived_Q.glb`：仅 H1 角色，原纹理内嵌；米制、glTF Y 向上。没有摄影棚地面或音箱底座。
- `preview/H1_perspective.png`：实际模型透视观察方向的正交渲染。
- `preview/H1_review_three_views.png`：正、侧、后三视图。
- `preview/H1_source_comparison.png`：原作者常规比例模型与 H1 的实际渲染对照。
- `preview/H1_engineering_overlay_labeled.png`：透明角色与旧主板、音频板、声腔包络叠放，**仅供发现问题，不能视作无干涉验证**。

所有角色图均为 Blender 对真实三维网格的渲染。没有使用生成式图片、球体或基本几何体替代脸型、发束或服装。构图中的灰色地面只是摄影棚背景；角色身体是后续音箱壳体的外观边界，不另设独立音箱底座。

## 真实来源与改动

源模型：tegnike/deepseek-chan-vrm，固定提交 `3aceb037df7a8b8126efea89d3a75664d1af868d`。原始文件在 `../source/tegnike-DeepSeek-chan.blend`，SHA256 `b9326bcc62988be97a22d3ef73c8401121dfbd321a5bfca95a84238d3052602a`，26,536,472 字节。本轮不修改该文件。

保留 66 个来源网格、54,068 顶点，以及原网格的面连接、UV 和贴图。包括 `Head` 的真实脸/眼/嘴、`Hair` 与分束长发、`Body` 的女仆上衣和金色纽扣、`Spring_59_skirt` 的裙摆/围裙及鲸鱼图案、鳍耳/头饰、`Spring_60_whale_tail` 和蝴蝶结。原作者 4K 贴图继续用于渲染和 GLB；MToon 着色器转换为标准 Principled 材质，以便在无插件环境复现。原材质的描边与专用 toon 明暗响应未完整复刻。

通过原骨架把左右上臂分别收下约 68°，再烘焙为可编辑网格。对源模型施加连续的比例映射，缩短腿部与躯干、加宽裙身、放大头部，并压缩远离头部的长发前后伸出量、缩小鲸尾。每个派生对象保留来源名称属性。**派生文件中姿态已烘焙；要重新做骨骼姿态请从保留的原始 `.blend` 和脚本重建。** 原比例模型以独立对照场景保留。

来源—派生的对象、顶点数及参数记录于 `evidence/derivation-report.json`；保存文件重新加载后的拓扑/UV 指纹、贴图、GLB 内嵌图像、实际尺寸检查见 `evidence/audit-derived.json`。这些检查验证来源派生和文件完整性，不替代用户形象确认。

## 实际尺寸与工程差距

单位为毫米，X 左右、Y 前后、Z 向上，角色朝 -Y；Blender 数据以米存储，界面显示毫米。

| 测量对象 | 宽 X | 深 Y | 高 Z |
|---|---:|---:|---:|
| H1 整体含长发、尾巴 | 142.223 | 149.193 | 219.952 |
| 原裙摆/围裙派生网格 | 130.077 | 112.529 | 86.756 |
| 真实头部网格，不含头发饰物 | 104.454 | 46.741 | 65.390 |

整体高度约 220 mm，裙身外观比 H0 默认 120×95 mm 更宽、更深。该改动提高原角色服装的保留程度，但意味着 H0 外壳分件和内支撑不能直接当作 H1 成品使用。裙摆的网格外边界并不等于可用内腔。

旧工程包络按 H0 坐标叠放：主板 65×55×1.6 mm，中心 (0,27.8,62.5)；音频板 60×25×1.6 mm，中心 (0,-23.2,112.5)；独立喇叭后腔 62×48×78 mm，中心 (0,-8,58)。叠放图中绿色为主板、黄色为音频板、红色为后腔。PCB 是矩形厚板占位，未包含元器件高度、线束、连接器、螺钉/胶柱、天线净空或装配手部空间。本轮没有变更 ECAD 板框/孔位。

**H1 仍为动画来源的多网格表面：未去掉内部皮肤与重叠衣物，未构造统一壁厚或可打印闭合实体；没有完成声腔密封、麦克风通道、扬声器格栅、USB-C 开口、分件、柱位和装配路径。** 不能把眼睛、围裙图案等贴图直接当作实体几何，也没有证实旧包络处处位于外形内。此次不交付伪装成可制造壳体的 STL/STEP。

外观确认后的下一批：保留可见角色面/发/衣饰，重建内壳与裙身骨架，分别建立独立后腔与电子仓；以实际 PCB、喇叭、连接器的 3D 包络复核壁厚/间隙与安装顺序；再增加麦孔、出音格栅、后部服务盖和 USB-C 开口，最后形成参数 CAD、可打印分件与干涉检查结果。

## 署名与许可

原角色：上善无形；女仆服设计：ZipZipPipe；3D 模型：ニケ（tegnike）；本次比例/姿态派生：鲸鲸工作台。角色源模型与本目录 H1 角色派生资产按 **CC BY-NC-SA 4.0** 使用：保留署名、注明修改、非商业、相同方式共享。此许可不允许据此直接商业销售。独立工程脚本和 PCB 的许可不因放在同一项目目录而被本文件代替。原授权全文在 `../source/tegnike-LICENSE-CC-BY-NC-SA-4.0.txt`。

来源链接：https://github.com/tegnike/deepseek-chan-vrm/tree/3aceb037df7a8b8126efea89d3a75664d1af868d

## 复现与保留证据

工具和官方下载/校验记录见 `TOOLING.md`。全部使用官方 Blender 5.2.5 LTS 的 `--background --factory-startup --disable-autoexec`，不启动界面、不执行来源文件自带脚本。`derive_character.py` 是本次编写的确定性处理脚本，`compose_review.py` 仅拼接标注真实渲染。

```powershell
& './tools/blender/blender-5.2.5-windows-x64/blender.exe' --background --factory-startup --disable-autoexec 'source/tegnike-DeepSeek-chan.blend' --threads 4 --python-exit-code 1 --python 'H1/derive_character.py'
& './tools/blender/blender-5.2.5-windows-x64/blender.exe' --background --factory-startup --disable-autoexec 'H1/output/Jingjing_H1_source_derived_Q.blend' --threads 4 --python-exit-code 1 --python 'H1/audit_derived.py'
& '../.venv/Scripts/python.exe' 'H1/compose_review.py'
```

从 `mechanical/` 目录执行。便携 Blender 的大体积程序与压缩包位于 `mechanical/tools/`，不属于交付工程打包内容。

`evidence/first-pass/` 保留曝光/构图及大尾巴问题；`evidence/depth-overrun-pass/` 保留长发导致深度 211.622 mm 的中间结果。最终候选日志 `evidence/derive-character-H1R1.log`。用户形象验收仍为 pending，制造性检查仍为待做。
