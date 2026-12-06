# 鲸鲸服务器部署层 0.8.0-alpha.1

Node 24 独立部署入口，包含 HTTPS、单人设备配对/续期、原业务接口代理、可选 QQ 网关、脱敏日志、健康状态与停机统一备份恢复。主业务协议仍为 4 / schema 10，业务核心版本仍为 0.7.0-alpha.1；客户端本批未重建。

完整仓库的操作说明见 `docs/服务器部署与运维运行说明.md`；发行 ZIP 根目录为 `RUNBOOK.md`。发行包不含真实数据、凭据、证书私钥、Node、Python/Codex 可执行程序或 QQ 引擎。

设置环境变量 `JINGJING_SERVER_DATA` 指向**全新专用目录**，执行 `node ops/cli.mjs init`。安装合法 TLS 证书/私钥，编辑 `server.config.json`，配置受保护的服务器模型后执行 `node ops/cli.mjs doctor` 与 `node ops/cli.mjs serve`。默认仅监听回环 HTTPS 8443；原后台保持回环 HTTP 4180，可选 QQ 事件端口 4192。

管理员创建邀请：`node ops/cli.mjs invite S23 新邀请文件`。在受信任电脑执行 `node ops/cli.mjs pair-client 邀请文件 新设备文件`；凭据先持久化再请求，丢回执可原样重试。随后在现有客户端填写 HTTPS 地址与该设备令牌。手机客户端无需 CLI、模型密钥或 Codex 登录；双端原生配对/续期界面仍待 0.8B1。

其他命令：`renew 设备文件`、`revoke 设备ID`、`doctor`、`status`、`recover-dead-locks`、`backup 新备份目录`、`restore 备份目录`、`activate-restored REVIEWED_NEW_EPOCH`。命令不会打印令牌。备份须停服务，含机密配置，保存在专用受限目录；不自动删除旧备份。

`/health` 与 `/v1/capabilities` 保持原契约；`/ops/health` 只表示入口进程存活，鉴权后的 `/ops/v1/status` 区分业务、模型配置和 QQ 状态。模型配置存在不代表真实生成通过；QQ 网关存在不代表 QQ 引擎已登录。

源仓库测试：`node ops/verify.mjs`。Windows 测试证书由本机 OpenSSL 或当前脚本使用的 WSL OpenSSL 生成，仅用于隔离测试；Linux 运行同一脚本，需 Node 24、OpenSSL 和固定 Python 解析依赖。测试不访问实际模型、QQ 或 S23。`node ops/systemd-smoke.mjs` 仅在 Linux 当前用户下创建并停止随机名临时服务，不安装开机服务。
