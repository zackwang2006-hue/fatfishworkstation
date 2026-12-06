# H1R2 后台工具

复用已校验的官方便携 Blender 5.2.5 LTS，build `5f2fd03c4701`；不运行安装器或原生UI。

- 官方：https://download.blender.org/release/Blender5.2/blender-5.2.5-windows-x64.zip
- 官方SHA表：https://download.blender.org/release/Blender5.2/blender-5.2.5.sha256
- ZIP 405,726,688字节，SHA256 `1fad54a676c3bb08fdcb5a2ae1eaaf02f8c492af02bd5ca292bcdbb28b6bb29a`。此前批次已与官方校验一致；保留证据见 `../H1/TOOLING.md`。
- 无UI参数官方文档：https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
- 自动脚本安全说明：https://docs.blender.org/manual/en/3.0/advanced/scripting/security.html

本批实际所有模型处理均使用 `--background --factory-startup --disable-autoexec --threads 4 --python-exit-code 1`。脚本内断言 `bpy.app.background == True` 且 `use_scripts_auto_execute == False`，日志和最终审计保留实际值。仅运行本目录新写脚本，绝不启用下载模型内嵌脚本。

光照使用原角色贴图绑定到简化 Principled 材质，保留真实UV与网格。所有预览是实际3D渲染；标注排版使用 Pillow，没有用图像生成来替代CAD或角色网格。

工具目录 `../tools/blender/` 是大体积运行依赖，不属于角色交付文件。复现需要源模型、旧H1对照输入及本目录脚本；图像标注另需 Pillow，网格审计另需 NumPy。
