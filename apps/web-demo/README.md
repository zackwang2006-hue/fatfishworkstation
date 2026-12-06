# 鲸鲸网页正式界面适配 alpha.7

当前入口直接复用 apps/windows/ui 与 DesktopController。新增 `JINGJING_DEMO_PUBLIC=1` 可免邀请码进入，默认私有模式仍检查邀请码；公开入口不取消数据隔离、调用次数和会话上限。HTTPS 地址固定设置 JINGJING_DEMO_ORIGIN。

`/video` 是固定视频展示页，无视频时明确显示制作中。管理员将真实 MP4 原子替换到 JINGJING_DEMO_DATA/media/demo.mp4 后，页面自动显示播放器；支持 HTTP Range 和 HEAD，没有公开上传接口。视频文件不进源码仓库。不自动播放、不生成虚假演示。

实际站点为 https://106.52.92.29:8443/，独立服务与数据目录；原有两个项目不变。部署更新保留额度和历史数据。以下保留 alpha.5 运维约束，旧轻量演示 UI 描述已由正式界面复用取代；最新结果见 docs/验收与参赛。

# 鲸鲸网页与虚拟音箱候选 alpha.5

Node.js 24。项目根目录手动运行 `node apps/web-demo/server.mjs`，用户主动访问 `http://127.0.0.1:4280`；不会打开浏览器。模型在服务器的foundation/data/providers.local.json或JINGJING_PROVIDERS_FILE，默认提供方deepseek-main。发行包不含凭据。

当前支持连续对话、刷新恢复同次体验、完整来源正文/SHA/定位信息、日程草案审阅/确认/取消/完成。虚拟音箱仅模拟按键与灯效，文字代替语音转写；无麦克风、ASR、TTS或实物电路仿真。来源正文通过textContent显示，不执行来源中的HTML或脚本。

本机无头Chromium已验收真实模型连续对话、来源展开、轮询状态保持、确认与完成、刷新恢复及390像素窄屏。实际S23/辅助技术/完整素材效果仍待人工验收。

## HTTPS部署准备

独立服务器上配置JINGJING_DEMO_ORIGIN=https://demo.example.com，并设置至少24字符随机JINGJING_DEMO_INVITE；邀请码不放URL、源码或浏览器存储。模型密钥独立保存在服务器。启动仍仅监听127.0.0.1:4280，TLS由同机反向代理终止。参照nginx.example.conf替换域名与证书路径；代理必须保留预期Host和原始Origin。后端不信任X-Forwarded-Host等头。配置HTTPS后Cookie启用Secure/HttpOnly/SameSite=Strict。

本机测试CA+Node代理完成TLS/邀请码/Cookie/来源及Host验证；不是实际Nginx配置验证，也不是公网已部署。Nginx模板依据https://nginx.org/en/docs/http/ngx_http_proxy_module.html，部署主机仍需nginx -t、受信证书、DNS及外网验收。

## 持久额度与会话维护

JINGJING_DEMO_DATA为固定的独立演示数据目录（部署建议/var/lib/jingjing-demo）；每次发布必须沿用，不要新建空目录绕过额度。demo-control.sqlite以WAL/FULL事务记录累计发送次数、实际模型调用次数和历史会话。默认累计40次发送、320次模型调用、100个历史会话；每会话10次发送，同时最多8个会话/2个模型运行。一轮Agent可能多次调用模型，每次独立先扣模型调用额度。额度是次数而非金额或token预算；失败/超时不退款，以避免崩溃重试绕过上限。现有Agent轮数和输出上限继续适用。

变量JINGJING_DEMO_MAX_SENDS、JINGJING_DEMO_MAX_MODEL_CALLS、JINGJING_DEMO_MAX_SESSIONS、JINGJING_DEMO_CONCURRENCY可由管理员设置正整数。增加上限是明确运维动作，重启本身不重置计数。模型服务余额/单价变化不由此额度自动控制。

会话1小时失效，30秒巡检；失效后立即拒绝请求，巡检取消其模型运行、关闭内部HTTP和SQLite、释放并发槽。正在提交的短请求结束后回收，不半途关闭数据库。历史目录和失败证据不删除。历史100会话上限限制保留数据累计数量，但不等于磁盘字节上限；部署需监控剩余磁盘，必要时停服备份并由管理员归档。

重启后旧Cookie全部失效，旧会话标记restart_revoked，用户需重新开始；不自动恢复旧认证/运行或重新请求模型。控制库损坏或目录锁异常时拒绝启动，不静默重建。demo.lock防止同一数据目录双进程；只在确认旧PID不存在时移除该锁，不能手工删锁再启动第二实例。数据库/lock/配置不进入发行包。

## 健康检查与运行

GET /health/live只证明HTTP进程存活。GET /health/ready检查本地控制库可读、额度、维护状态及提供方工具配置，失败返回503与白名单原因；没有探测真实上游，不保证余额、网络或模型理解质量。命令node apps/web-demo/healthcheck.mjs使用本机回环与配置Host，成功退出0，失败退出1，超时5秒，无浏览器且不打印密钥。

jingjing-demo.service为未安装模板：核对Linux Node路径/专用用户/固定数据目录/环境文件后再启用。Restart=on-failure不因健康检查503自动重启；额度耗尽应人工检查，不能靠重启解锁。示例由独立用户运行，写入只允许/var/lib/jingjing-demo。真实Linux服务、开机重启及磁盘满演练仍需部署环境验收。

环境文件仅由管理员及服务用户读取，例如：

    JINGJING_DEMO_DATA=/var/lib/jingjing-demo
    JINGJING_DEMO_PORT=4280
    JINGJING_DEMO_ORIGIN=https://demo.example.com
    JINGJING_DEMO_INVITE=<在服务器生成的至少24字符随机邀请码>
    JINGJING_PROVIDERS_FILE=/etc/jingjing-demo/providers.local.json

模型密钥另放受限文件；不要把上面占位符当真实邀请码，也不要将秘密发到聊天。仅同机Nginx对外443，4280及每会话内部端口保持回环。

HTTPS演示需要确定实际服务器/域名、配置模型和邀请码、安装受信证书、复核访问限制，然后才可对评委提供链接。不要公开个人工作台或开放后台原端口。现无公网链接。
