# H14 当前交付

先读 [完成报告](requirements/h14-batch-report.md)，再按 [当前索引](requirements/h14-current-delivery-index.json) 取文件。

- [制造与采购审查资料](requirements/h14-manufacturing.md)：6套夹具、8图、168项首件空表；公差选配与供方条件尚待实测。
- [ESP32固件](firmware/H14-network/README.md)：真实AFE、有界网络发送器及成功构建产物，默认网络关闭，尚未上板。
- [认证和协议](firmware/H14-auth-boundary/README.md)：39项真实回环mTLS测试通过，连续换证和连接回收，含C二进制夹具。
- [验收记录](requirements/h14-batch-acceptance.json)与[下一批方案](requirements/h14-next-batch-plan.md)。

外观、大尾巴、PCB、现有打印分件与H13夹具CAD均保持。原34项+8项MAN编号、历史失败不删除。实物制造、工具配合、打印、功耗/温升/音质/站稳没有新测量结果。

最终归档仅在 [package-validation.json](verification/h14/package-validation.json) 存在且通过时算发布完成；它最后写入并绑定ZIP与清单SHA。历史测试证书有时效，只用于隔离复测，不能部署。原高精度角色网格与SDK缓存为工作区哈希引用，审查ZIP不包含完整离线运行环境。
