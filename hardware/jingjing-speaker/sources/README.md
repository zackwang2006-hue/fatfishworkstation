# H0 电气来源归档

`pdf/` 保存下载的原始文档，`extracted/` 保存逐页提取文本，`previews/` 保存图纸渲染图。
`source-manifest.json` 是来源 URL、作者/托管者、页数、SHA256 与抓取状态的权威索引。
`validation-report.json` 只核验来源完整性与结构化引脚数据，不等于 ERC/DRC。

来源页码对应 PDF 1 起始页码。已目检的图像包括 Korvo 音频 sheet4、ES7210 供电及封装、ES8311 封装、ZTS6216 首页、PAM8302A 引脚与规格表。Korvo 大页文本抽取不能代替图形检查，AEC 的跨差分电容/电阻已按图形辨认。

记录的限制：ES7210/ES8311 手册为 Waveshare 托管的原厂编写文档；ZTS/NS 手册为立创托管。公共可读不等于开源硬件许可。原始文档版权/Confidential 标识原样保留。
先前 NS4150B 旧链接返回 HTML 而非 PDF，抓取器拒绝存为 PDF；后改从立创当前数据手册链接成功下载。部分 Poppler 渲染报告 Symbol/ArialUnicode 字体缺失，实际检查的连线、数值和脚号可读；未用 OCR 猜测不可读处。

`fetch_sources.py` 可重复下载缺失 PDF，已有文件不覆盖；`write_pin_audit.py` 是当前引脚审计 JSON 的生成器，重新执行会覆盖 `requirements/component-pin-audit.json`，后续人工修改须同步更新生成器。
`validate_source_audit.py` 读取并核验已归档数据，写入验证报告。

`electrical-baseline.md` 与 `component-pin-audit.json` 均为 H0/H1 设计输入，不是完整 EDA 工程。
