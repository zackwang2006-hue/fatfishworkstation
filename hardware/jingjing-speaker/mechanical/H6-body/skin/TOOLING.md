# 后台复现工具

复用此前校验的官方便携 Blender 5.2.5 LTS，build `5f2fd03c4701`。官方 ZIP 地址为 https://download.blender.org/release/Blender5.2/blender-5.2.5-windows-x64.zip ，SHA-256 为 `1fad54a676c3bb08fdcb5a2ae1eaaf02f8c492af02bd5ca292bcdbb28b6bb29a`。原下载核验记录保留在 `mechanical/H1/TOOLING.md`，大体积 Blender 二进制不装入交付包。

实际处理采用 `--background --factory-startup --disable-autoexec --threads 4`；最终构建和回读另加 `--python-exit-code 1`，保证脚本异常反映到进程退出状态。所有自写 Blender 脚本断言后台模式且禁止自动执行脚本。不运行模型内嵌脚本、安装器、GUI 或弹窗。

Python 几何处理依赖项目 `.venv` 的 NumPy、Trimesh、Manifold3D、SciPy、Shapely 和 Rtree。少量精确相切面采用面扇分离处理，保存移动顶点及局部损失；没有通过整体体素重塑掩盖角色细节。ASCII STL 用于避免极近但拓扑分离的接触点在二进制浮点写出时合并，最终仍须从磁盘重新加载检查。

预览由真实实体网格在 Blender 中渲染，原 UV/涂装投影保留来源；Pillow 仅用于尺寸和分件编号标注。最终 `.blend` 打包可用贴图，GLB 嵌入贴图，脸部涂装 PNG 单独交付。精确输入绑定见 `current-print-parts.json` 和最终回读报告。
