# H12 当前入口 · 2026-12-07

先看 [本批验收报告](requirements/h12-batch-report.md)、[当前文件索引](requirements/h12-current-delivery-index.json) 和 [下一批方案](requirements/h12-next-batch-plan.md)。不要按文件修改时间从历史候选中选当前零件。

- 本地模拟语音链路：`firmware/H12-local-voice/`；模拟AFE块到临时回环网关，再到隔离内存工作台，使用真实任务合同及替身语音提供器。它不是板上联网固件，也没有生产TLS/配对或真实ASR。
- 离线捕获分析：`firmware/H12-capture-analysis/README.md`，仅显式文件导入；名义采样窗口不等于采集或网络实测时间。
- 试片工艺：`requirements/h12-process-plan.md`及`mechanical/H12-process-plan/`，原20类/60样件保留，C21/C22专项记录独立。
- 夹具装配：`requirements/h12-fixture-assembly.md`及`mechanical/H12-fixture-assembly/`。H12发现了真实孔道/紧固/定位保持缺口，旧6套CAD只作为候选，不能直接作为已批准工装。

本批不改变现有角色外观、放大尾巴、H9总装、H1G PCB和H10制造数据。C22保留原薄端用于工艺试验，不替代正式P04。

审阅包继承H11已发布文件，新增H12源码、资料和证据。SDK、构建缓存、完整多目标组件缓存、整套高精度角色仍保留在工作区；包内提供已有来源/依赖锁及SHA引用，不能称为完整离线依赖包。旧夹具重型CAD仍按H11历史索引保留在工作区，失败记录与当前候选CAD包含在继承内容中。

最终归档完整性以包外`verification/h12/package-validation.json`为准。所有物理结果、真实网络认证、声音质量和生产放行按各自待验项判断，不能从源码测试结果推断。
