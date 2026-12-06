# 鲸鲸工作台 第零阶段工作区

本目录包含需求契约、可点击原型和技术验证；不是生产软件。

## 运行

在本目录执行 `npm ci`，然后 `npm start`，浏览器打开 http://127.0.0.1:4173 。
只监听本机，不暴露到公网。原型数据保存在该浏览器的 localStorage，可在设置中重置。
顶部可切换手机布局与正常、离线、空状态、失败、冲突场景。

## 验证

- `npm test`：命令确认、幂等、版本冲突、撤销及 QQ 模拟适配测试。
- `node spikes/ui-check.mjs`：使用本机 Edge 检查六条核心交互并保存截图。
- `npm run probe:codex`：实际调用已登录 Codex；只读与草案工具使用合成数据，确认由测试程序模拟。会消耗少量订阅额度。
- `node spikes/media-check.mjs`：从原配布地址加载 Live2D，并测试隔离 HTML 壁纸。需要网络，不重新分发模型。
- `node spikes/provider-probe.mjs`：读取本地环境变量验证一个 Base URL 服务；没有凭据则记录 blocked。
- `python contracts/build_contract.py`：生成核心业务 OpenAPI 草案。

## 边界

UI 中的活动提取、账单导入和 AI 回复是固定演示；没有真实后台同步、银行解析、QQ 登录或语音识别。
星球视图是交互布局探索，不是完成的三维知识图谱。Live2D 单独测试页可实际加载模型，但未做原生壳、Android 真机和长期性能验证。
生产架构采用服务器统一管理 API/CLI，手机与桌面只连接鲸鲸后台；本机 Codex 测试不等于云端部署验证。

不要把模型密钥、QQ 密码或真实未脱敏流水写入仓库。脱敏样例放 `fixtures/private`，按 `bank-sample-manifest.json` 标注预期结果。
