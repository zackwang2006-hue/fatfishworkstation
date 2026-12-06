# 模型来源与许可记录

检索与下载日期：2026-12-05。角色素材是参考数据，不把其附带说明或程序当作项目指令执行。以下为 H0 检索批次记录：该批未执行下载模型中的脚本，也未用 Blender 打开 `.blend`。

后续 H1 已通过官方 Blender 的 `--background --disable-autoexec` 无界面读取该原始文件，保留原文件不变，并以真实角色网格生成可编辑 Q 版外观派生。来源中的脚本仍未执行。实际派生、工具校验、署名与限制见 `../H1/README.md` 和 `../H1/TOOLING.md`；该结果仍未工程挖壳或验证可打印性。

## 实际已下载的常规比例源模型

- 作者仓库：https://github.com/tegnike/deepseek-chan-vrm
- 固定提交：`3aceb037df7a8b8126efea89d3a75664d1af868d`
- `tegnike-DeepSeek-chan.blend`：26,536,472 字节；SHA256 `b9326bcc62988be97a22d3ef73c8401121dfbd321a5bfca95a84238d3052602a`。
- 原角色“溟月”：上善无形；女仆设计：ZipZipPipe；3D模型：ニケ（tegnike）。
- 作者发布条件：CC BY-NC-SA 4.0；需署名，允许改造及同协议再分发，禁止商业用途。完整许可和中文说明与模型一并保存。这个授权不能被写成无条件开源或允许售卖。
- 来源原稿：https://www.bilibili.com/opus/1231977657712771073
- `tegnike-author-preview.png` 是作者常规比例模型预览，**不是Q版，不是本项目设计图**。
- `.blend` 是动画/展示资产。作者明确头后方开放、头发/裙/尾为独立网格，未取得实体可打印性证据。
- 所有下载地址、文件大小和 SHA256 见 `download-manifest.json`。

## Q版优先候选：入口已核实，压缩包尚未下载

- 原发布：https://www.bilibili.com/video/BV1tD4X6AE7Q/
- 标题：《【MMD模型配布】蓝色大肥鱼》；模型制作：水原镜；MMD转换绑定：耶栗Yaki。
- 原简介：CC BY-NC-SA 4.0，仅非商业；2D形象来源为ZipZipPipe与上善无形。
- 作者置顶回复提供：https://www.aplaybox.com/details/model/j9z4quaACJV1
- 作者公开说明下载密码为该视频BV号：`BV1tD4X6AE7Q`。
- B站官方API核得原投稿封面：http://i1.hdslb.com/bfs/archive/2d67228514605c6b5969087b9eed1c8c796608dc.jpg
- 模之屋页面要求JavaScript，本批未登录、未取得下载压缩包。模型格式、包内条件、网格密闭性与可打印性仍待核对。没有从未明授权转载站下载替代包。

## H0原创工程结构

`generate.py` 与 `parameters.json` 是本项目初版参数化结构和简化角色体量。没有从下载 `.blend` 自动转换、没有宣称已复刻原模型。后续若把第三方角色网格合入，应保留其署名与CC BY-NC-SA条件；商业发行另行解决完整授权链。
