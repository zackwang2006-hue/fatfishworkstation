# H10 当前交付入口 · 2026-12-07

先看 [本批验收报告](requirements/h10-batch-report.md)、[当前版本索引](requirements/h10-current-delivery-index.json) 和 [下一批执行方案](requirements/h10-next-batch-plan.md)。根目录旧 README 和 H1–H9 文件保留作历史，不能仅按文件修改时间选择模型或 CAM。

当前角色外观和认可尾巴没有改变。当前总装沿用 H9，C21 是新增试片；H10 热槽削尖 STL 只供审阅，不能替换正式 P04。H10 DNP/拼板 CAM 是独立制造候选，原 H1G 原生 PCB 保留。

- 固件工程与复现说明：`firmware/H10-board/README.md`。
- 实际编译产物和证据：`verification/h10/firmware/delivery-manifest.json`。
- R3 局部试片：`mechanical/H10-r3-coupon/README.md`。
- 制造候选：`requirements/h10-manufacturing-candidate.md`。
- 离线设备协议提案：`firmware/H10-protocol-host/README.md`。

本包包含旧硬件参考与本批工程结果，不含庞大的便携 SDK/工具缓存、工作台后端源码或整套高精度角色资产。13 个既有角色 STL 仍在工作区保留，并在封包前后逐个校验 SHA；新 C21 和热槽审阅候选包含在包中。官方工具和后端依赖由各清单绑定。没有实机/打印/厂家批准结果。归档完整性以包外 `verification/h10/package-validation.json` 最后发布标记为准。
