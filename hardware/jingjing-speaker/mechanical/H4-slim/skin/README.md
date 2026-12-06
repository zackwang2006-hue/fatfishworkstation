# H4 贴合裙身的曲面后盖与紧凑装配候选

这批从健康 H1R3e 源模型重新等比放大 1.20，角色约 300 mm 高；PCB、喇叭、螺钉和连接器保持真实尺寸。没有继承 H3I 大背盒或其裁窗，也没有重新拉宽裙子、改脸或压缩身材。外观等待用户核对，整机尚未达到打印、生产或声学验收条件。

当前主要入口是 `output/Jingjing_H4_slim_review_candidate.blend` 和同名 `.glb`。`preview/H4_front.png`、`H4_rear.png`、`H4_side.png` 为真实不透明装配渲染，`H4_internal.png` 是明确去皮的内部检查图。历史灰色麦夹外露候选连同旧模型、图像保留在 `evidence/history-exposed-microphone/`；不能将其当作当前方案。

曲面后盖 Z90..162 mm 直接跟随原身体/裙后表面，后向局部增加约 0.5..2.5 mm，内表面单独构造。后盖是带短封闭前声道的单个闭合实体；实际切出 109 个 Ø2.4 mm 声孔，以及独立下部 90 mm²、上部 45 mm² 通风窗口。原 Body/裙后面真实裁窗，USB-C 和物理静音拨杆位置的后下裙也真实开口，保留可见小腿原顶点。不能仅凭这些开口断言声音、散热或手指操作通过。

当前两个结构件是：

- `output/SKIN_H4_curved_perforated_cover_with_duct.stl`：带声道、声孔、通风孔和四个台阶螺钉座的曲面后盖。
- `output/SKIN_H4_fixed_curved_lip_with_seats.stl`：文件名保留开发沿革，当前定义为**可拆承压边框**，由四颗盖螺钉夹持，不永久粘接。它已经对最新真实载架做差集，边框清隙孔为 Ø2.5 mm；盖/载架孔仍 Ø2.4 mm。螺钉头 R1.9、盖头座 R2.0，提供 0.1 mm 名义径向间隙。材料、公差和实际配合仍待验证。

拆装顺序为拆四颗 M2 盖螺钉、取曲盖、沿后向取承压边框，再按独立拆装报告处理支架、音频托盘和主板。旧“边框永久固定”方案对主板、托盘和螺母的拆装失败已保留，不能用局部板框通过代替完整维护通过。`../../../verification/h4-slim/removable-bezel-service-review.json` 与本目录 `evidence/removable-frame-clearance-repair.json` 分别记录独立路径检查和实际几何修复；检查结论只适用于其绑定的文件哈希及已建实体集合。

两块 10×12 mm 麦克风小板与完整夹具移到连续胸衣内部，外声口中心为 X±20、Z186 mm，朝前外侧，前后比例不改变。健康未裁衣面和完整夹具的真实预览见 `preview/mic_inboard_front.png`、`mic_inboard_side.png`。名义麦声学中心距约 33.810 mm，计入 0.15 mm 安装上浮约 33.982 mm，低于 40–65 mm 推荐范围；必须实测方向性与 AEC。直道名义 5.4 mm，按包含焊接余量的麦顶口实际为 5.25 mm，内径 3.0 mm。端靴、夹具弹性、内壳连接和模拟线束尚待工艺与声学验证。没有使用隐藏硬件的渲染标志消除外露。

最终真实源皮射线检查还发现：声孔轴线向外约 5.076/5.079 mm 再次遇到邻近 Body 衣袖/体表，约 21 mm 遇发束。孔口没有贴堵，但不能称自由场或无声学遮挡；这项与缩小麦距一起保留为需要实测/优化的限制。

Main 50×40 mm / Audio 32×25 mm、全部原生器件包络、两颗麦及其插头、50 mm FFC、S4 支架和盖紧固件按根目录四份报告逐件导入，共 258 个工程实例，另有 66 个作者派生源网格。`evidence/H4-source-assembly.json` 记录源报告哈希、真实裁切面积、64 个非 Body/裙网格的坐标/拓扑/UV 一致性；`evidence/final-H4-readback.json` 独立回读保存的 Blender、GLB 和可见性。器件外包络不是焊接、走线或热设计的实测结果。

动画角色皮层仍有开边、重叠内层和待处理接口。闭合曲盖与可拆边框不能代表整机已是水密、可直接打印的壳体；前壳厚化、与承力架的连接、腿部承力、完整线束和装配工具路径还需要后续设计。麦夹支撑、音腔密封与扬声器压边、材料耐温、稳定性实测、RF、功耗、温升和语音性能均未据此放行。

复现顺序：健康源截面 `probe_compact.py` → 曲面/闭壳脚本 → `finish_cover_parts.py` → `clean_exported_parts.py` → `repair_removable_lip.py` → 根 CAD 报告就绪后 `assemble_H4.py` → 对保存文件运行 `readback_final.py`。所有 Blender 调用均为 `--background --factory-startup --disable-autoexec --threads 4 --python-exit-code 1`；没有弹窗、没有执行来源文件脚本。`repair_removable_lip.py` 从归档的修复前实体重做，避免在当前件上重复累积操作。

源为 `../../H1R3-face/output/Jingjing_H1R3e_face_candidate.blend`，SHA256 `eb7f20659c340bf0b059ed95bae07159480ed54063d601883b2d9a61d977d413`。原角色“溟月”：上善无形；女仆设计：ZipZipPipe；3D：ニケ（tegnike），源仓库 `tegnike/deepseek-chan-vrm`，固定 commit `3aceb037df7a8b8126efea89d3a75664d1af868d`。角色派生遵循 CC BY-NC-SA 4.0，非商业使用及署名/相同方式共享限制延续，完整授权与出处在 `../../source/`。原作者动画网格的开放获取不意味着成品可商用。
