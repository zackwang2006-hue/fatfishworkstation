# H1 后台工具记录

Blender 官方文档确认 `--background` 为无界面渲染模式；`--disable-autoexec` 禁止Python驱动与启动脚本自动执行。

- 文档：https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
- 安全说明：https://docs.blender.org/manual/en/3.0/advanced/scripting/security.html
- 官方便携版：https://download.blender.org/release/Blender5.2/blender-5.2.5-windows-x64.zip
- 官方校验：https://download.blender.org/release/Blender5.2/blender-5.2.5.sha256
- 实际ZIP：405,726,688字节，SHA256 `1fad54a676c3bb08fdcb5a2ae1eaaf02f8c492af02bd5ca292bcdbb28b6bb29a`，与官方下载校验表一致。
- 实际程序：Blender 5.2.5 LTS，build hash `5f2fd03c4701`；检查结果 `background=true`、`autoexec=false`，见 `evidence/inspect-source.log` 与 `source-inventory.json`。

便携程序放在 `mechanical/tools/blender/`，没有运行安装程序。使用前比对官方SHA256。所有调用均使用 `--background --factory-startup --disable-autoexec`，不启用来源 `.blend` 内的脚本，不载入其工作区界面，不自动启动UI或渲染窗口。只运行本项目新写的脚本。完整参数与实际执行状态记录在日志与source-inventory.json。

原作者源文件与H0全部保留。H1属于基于原模型网格的外观派生，仍不是已完成的可打印壳体。
