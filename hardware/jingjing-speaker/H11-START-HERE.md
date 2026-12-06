# H11 当前入口 · 2026-12-07

先阅读 [本批验收报告](requirements/h11-batch-report.md)、[当前版本索引](requirements/h11-current-delivery-index.json) 与 [下一批执行方案](requirements/h11-next-batch-plan.md)。旧 H1–H10 文件保留作历史，不按修改时间挑选模型或固件。

- AFE 工程：`firmware/H11-afe/README.md`；最终产物/构建证据：`verification/h11/firmware/delivery-manifest.json`。
- 离线捕获转 WAV：`firmware/H11-audio-host/README.md`。
- C22 热槽工艺试片：`mechanical/H11-thermal-coupon/delivery-manifest.json`。
- 拼板装夹：以本批当前索引所指的最终夹具清单为准；早期长细刀颈假设已拒绝。
- 网关与配对边界：`requirements/h11-device-gateway-design.md`，是未部署设计。

现有13件角色、认可尾巴、H9工程总装及H1G原板均保持。C22是工艺试片，不能装入音箱替代P04；H10可见变化的削尖候选继续排除。夹具是加工审查候选，不是已批准的机器程序。

本包不含SDK、便携编译器、Python环境、整套高精度角色源或约412MiB的完整多目标ESP-SR依赖缓存。缓存完整保留在工作区；交付精确版本、官方来源、组件/逐文件hash、许可证及准备入口，不能把此包称为完全离线依赖包。最终归档完整性看包外 `verification/h11/package-validation.json`。

旧夹具trial01/candidate02/candidate03的大型STEP/STL完整留在工作区，逐文件核验后以`mechanical/H11-panel-fixtures/history-heavy-artifact-index.json`引用；失败报告和历史源码仍在包内，current04全套CAD进入交付包。
