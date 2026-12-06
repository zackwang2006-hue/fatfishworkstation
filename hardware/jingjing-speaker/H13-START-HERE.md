# H13 当前入口 · 2026-12-07

先读 [验收报告](requirements/h13-batch-report.md)、[当前文件索引](requirements/h13-current-delivery-index.json) 和 [下一批方案](requirements/h13-next-batch-plan.md)。

- 六套夹具修正版：`mechanical/H13-fixtures/release-index.json`；制造和实物资格仍以未决项为准，不按历史文件修改时间选零件。
- ESP32实际可编译分帧工程：`firmware/H13-framing/README.md`，产物/依赖/来源见`verification/h13/firmware/delivery-manifest.json`。
- 本地双向TLS及C二进制互通：`firmware/H13-auth-boundary/README.md`，使用隔离测试证书、回环网关、内存工作台和合成语音。
- 独立夹具读回：`verification/h13/fixture-independent/`。原36孔道/就位失败与新工具表示冲突是不同记录，不能混淆。

现有角色外观、大尾巴、H9总装、H1G PCB及H10制造数据均保留。H11旧夹具和H12失败记录继续作历史；当前夹具更换不改变音箱角色外观。H12工艺目录与C22原尖薄端保持，未打印、未补假限值。

本包是继承H12的工程审阅包。SDK、构建和完整供应商缓存、整套高精度角色仍在工作区，来源/依赖锁与SHA按清单引用；foundation源码也是工作区绑定依赖，不是独立离线运行包。测试叶私钥仅为公开、短期的测试夹具，不是生产凭据；CA私钥未保存，系统信任库未改。

最终封包完整性以包外`verification/h13/package-validation.json`为准。文件和模拟通过不等于设备联网、声学性能或工厂生产放行。
