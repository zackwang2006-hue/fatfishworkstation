from pathlib import Path
import json,re,hashlib
ROOT=Path(__file__).resolve().parent.parent
release=json.loads((ROOT/'channels/qq/evidence/0.7D/release.json').read_text('utf-8'))
verify=json.loads((ROOT/'channels/qq/evidence/0.7D/verification.json').read_text('utf-8'))
assert release['passed'] and verify['passed']
assert release['verification_sha256']==hashlib.sha256((ROOT/'channels/qq/evidence/0.7D/verification.json').read_bytes()).hexdigest()
record=f'''# 0.7D QQ 本人私聊与服务器提醒实施记录

日期：2026-12-04。独立网关 `0.7.0-alpha.1` 已完成代码、模拟验收和运行包；真实 QQ 引擎及账号尚未接入，0.7D 真实服务验收仍开放，首版未结项。Windows `0.7.0-alpha.3`、Android `0.7.0-alpha.2`、主后台 `0.7.0-alpha.1` 不变，未重建客户端包。

## 本批实现

- `channels/qq` 独立 Node 24/SQLite 网关，通过原 HTTP 接口访问主后台，不直接写业务库。OneBot 11 HTTP 签名、本人私聊白名单、登录号核验、事件 ID 去重、新鲜度、大小/频率/队列限制、回环地址和单实例锁。
- 持久化会话、原请求、分段发件与状态；普通聊天和链接进入原 Agent。草案显示完整字段/前后值/文字来源，顺序翻页，最后一页渠道受理后才能使用一次性版本绑定编号。确认/取消/72 小时撤销复用原服务端决策；失去回执以原请求重试。
- 默认关闭、本人命令启用的日程/节点提醒；开启时间过滤、5分钟补发窗口、旧快照取消、最终发送前重新核验、明确拒绝最多3次、每秒最多1次发送。崩溃或发送结果不明保留 uncertain，禁止自动重发；accepted 不表示已读。
- 独立配置、状态查询、凭据轮换、一致性备份、校验恢复和人工回执核对命令。恢复不自动重放：旧收件暂停、旧核对编号作废、提醒关闭、待发转未决。

## 验收证据

| 范围 | 最终结果与边界 |
| --- | --- |
| 网关自动验证 | {verify['gateway']['passed']}/{verify['gateway']['tests']} 通过；[TAP](../channels/qq/evidence/0.7D/gateway.tap) |
| 相关后台回归 | {verify['foundation']['passed']}/{verify['foundation']['tests']} 通过：Agent、来源、聊天、日程、任务；[TAP](../channels/qq/evidence/0.7D/foundation-affected.tap)；不是全量后台/双端重新验收 |
| 100 条独立入站 | 100个不同事件ID，打乱到达顺序、重复投递、数据库重开和旧事件重放；检查仅100次模型消息提交。使用模拟后台，签名另有实际回环HTTP测试；不写成100次真实QQ会话或100次强杀 |
| 10 组决策闭环 | 10个独立主后台SQLite实例，实际HTTP聊天→草案→取消→新对话→确认→重新核对→撤销；合成模型和模拟QQ；另有旧版本/过期/漏页/丢回执/大草案拒绝 |
| 核心活动场景 | 实际主后台HTTP：链接原文来源→活动+报名截止草案→逐页核对→确认→日程数据落库；网页内容与模型输出均为固定合成夹具，非真实模型理解评分 |
| 提醒 | 30个虚拟时钟场景，覆盖启停、关键节点/重复ID、快照变化、失联/重试/过期/重启；真实主后台另测创建与完成后的计划取消。QQ与本地仍独立，不声称全渠道去重完成 |
| 实际进程故障 | 启动独立网关进程与模拟OneBot HTTP，发送开始但回执未到时强杀；停止后核对本进程锁再移除，重开状态为uncertain，不自动重发 |
| 运维与交付 | 独立子进程测试初始化不覆盖、锁、备份哈希、空目录恢复隔离、凭据轮换；ZIP白名单/逐文件校验及解压后help/init通过 |

总报告与源代码指纹见[verification.json](../channels/qq/evidence/0.7D/verification.json)。未使用真实QQ、外部模型或S23；没有向实际联系人发送消息，未启动收费模型运行。

## 安装包

[QQ网关运行ZIP](../channels/qq/dist/jingjing-qq-gateway-0.7.0-alpha.1.zip)，{release['bytes']} 字节。

SHA-256：`{release['sha256']}`。

[发布清单](../channels/qq/evidence/0.7D/release.json)逐文件列哈希；ZIP只含自编运行源码与说明，不含凭据、Node、主后台或QQ引擎。按[运行说明](QQ与服务器提醒运行说明.md)配置，当前未具备真实QQ引擎条件，不能解压后就宣称QQ可用。完整仓库复验：在 `channels/qq` 执行 `node verify.mjs`，再执行 `python scripts/package-qq.py`。

## 问题与剩余缺口

调研发现[NapCat原仓库](https://github.com/NapNeko/NapCatQQ)已显示结束说明，[官方发布页](https://github.com/NapNeko/NapCatQQ/releases)没有安装版本；未下载未核实镜像。自有网关/协议版本已固定，实际QQ引擎的来源、版本、许可、兼容性与小号登录仍属D16/E06。详情见[调研](../research/qq-onebot-2026-12-04.md)。

开发期暴露并处理：4190被Node HTTP客户端视为受限端口，改4192后实际进程发送测试通过；早期测试把纯文本数组中的CQ字样与原始CQ字符串混淆，改为测试真实原始消息类型；日程夹具误用content字段，修正为原event契约；成功链接夹具最初遗漏source_id，完整来源断言失败，补齐合成提供方来源引用后通过，保留[失败TAP](../channels/qq/evidence/0.7D/link-fixture-failed.tap)。这些初始失败未计作最终通过。

D17：仅QQ内幂等和明确的多渠道独立策略，尚未做QQ/Windows/Android统一抑制；发送前检查与外部投递不是原子事务，修改日程时仍可能有一条已开始发送的旧提醒。D16：不含任意远程桌面控制。D18：正式自启/HTTPS/设备续期/跨系统恢复重绑定未完成。D20：历史扫描、队列/磁盘长期增长、真实QQ限流风控、30天稳定性未验。全部账单导入及超80页草案回客户端审核，QQ首版暂收文字/链接，不收文件/图片/语音。

一次相关后台重跑为129/130，原日程HTTP测试出现fetch failed；[失败记录](../channels/qq/evidence/0.7D/foundation-http-transient-failed.tap)保留，随后独立10项及最终相关130项重测通过，根因尚未定位，继续记D21，不用后续通过删除历史。另修正验证流程：开始复验即作废旧通过报告，打包校验源码，文档生成还须匹配发布清单的验证报告哈希，避免失败后沿用旧报告。此前本地暂生成的84项摘要已被最终85项报告覆盖，未作为最终交付依据。

保留21个D、7个E、71项MAN编号。实际QQ测试对应MAN-AI-08/09（原方案泛称QQ项，不新增MAN-QQ编号）；S23、真实模型、公开网络、真流水、Live2D观感与功耗继续待测。留档不等于豁免或结项。

## 下一步

按[0.8A服务器部署与运维基础方案](0.8A服务器部署与运维执行方案.md)：先完成部署/凭据边界、设备配对与续期、进程/日志、两库与附件的统一恢复演练。部署脚本和设备接口在契约确定后可独立推进，最后集成验证。不依赖用户现在连接S23或登录QQ；真实QQ条件具备后补20轮专项。之后推进正式玻璃UI与双端体验。
'''
(ROOT/'docs/0.7D实施与验收记录.md').write_text(record,'utf-8')
summary='更新于2026-12-04。0.7D独立QQ网关0.7.0-alpha.1已完成协议实现、模拟联调与运行ZIP，真实QQ引擎及小号登录仍未完成。Windows 0.7.0-alpha.3、Android 0.7.0-alpha.2、主后台0.7.0-alpha.1不变。首版未结项；21个开发条目、7项外部条件、71项手测保留。见[本批交付](0.7D实施与验收记录.md)、[QQ运行说明](QQ与服务器提醒运行说明.md)及[下一步0.8A方案](0.8A服务器部署与运维执行方案.md)。'
for name in ['未完成事项.md','开发缺口台账.md','下一批执行方案.md']:
    p=ROOT/'docs'/name;text=p.read_text('utf-8');text=re.sub(r'^更新于[^\n]*',summary,text,count=1,flags=re.M)
    if name=='未完成事项.md':
        text=text.replace('本批见[语音输入交付记录](0.7A实施与验收记录.md)，下一步见[0.7B执行方案](0.7B语音唤醒执行方案.md)','本批见[QQ交付记录](0.7D实施与验收记录.md)，下一步见[0.8A执行方案](0.8A服务器部署与运维执行方案.md)')
        text=text.replace('仍需服务器/QQ提醒与跨渠道去重、S23锁屏/省电/离线场景；完全退出后的渠道交由后续服务端能力','QQ服务器提醒已有模拟技术验收；真实QQ、全渠道统一抑制、S23锁屏/省电/离线仍待验，不能把模拟替代实际投递')
        text=text.replace('只有协议/模拟验证，没有真实登录联调','0.7D网关协议与模拟闭环已交付；NapCat原仓库已结束，真实引擎版本/许可/来源与小号登录仍未验证')
    if name=='开发缺口台账.md':
        text=text.split('\n## 0.7D补充\n',1)[0]
        replacements={
          'D16':'| D16 | 0.7D独立OneBot 11网关已技术交付：本人文字/链接、完整分页面审、确认/取消/撤销与回执；真实引擎来源/版本/许可未定，未登录QQ；任意远程桌面仍未做 | 0.7D/E06；远程环境另列 | 核实引擎并真实20轮联调；本人绑定、旧预览拒绝、断线恢复有证据；不能把协议模拟当QQ接通 |',
          'D17':'| D17 | 0.7D服务器QQ提醒已有规则开关、持久发件、旧快照取消、重试/未决/过期；30场景通过；QQ与双端本地仍独立 | 0.7D技术基础；后续统一渠道策略 | 真实QQ投递、全渠道统一抑制与S23验收；已受理不等于已读，修改/投递竞态需实测说明 |',
          'E06':'| E06 | 实际QQ引擎来源/版本/许可核实、小号登录与本人绑定；原NapCat官方发布不可用 | 独立网关、100事件/10组决策/30提醒场景、运行ZIP及文档已交付 | 核实引擎后用户完成登录，真实20轮联调；不采用未核实镜像，不自行删除QQ范围 |'}
        for key,line in replacements.items():text=re.sub(r'^\| '+key+r' \|[^\n]*',lambda _:line,text,flags=re.M)
        text+='\n## 0.7D补充\n\n独立网关及模拟结果见[交付记录](0.7D实施与验收记录.md)。D16/D17保留真实QQ和跨渠道缺口，D18承接设备到期/续期、同设备轮换和两库一致恢复；D20保留网关历史扫描和磁盘增长。D21新增一次原日程HTTP回归fetch failed，后续重测通过但根因未定，失败证据保留。现有71项手测未标为通过。下一步按[0.8A方案](0.8A服务器部署与运维执行方案.md)推进。\n'
    p.write_text(text,'utf-8')
p=ROOT/'README.md';text=p.read_text('utf-8');text=re.sub(r'^每次任务完成后[^\n]*','每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前 **0.7D独立QQ网关与服务器提醒已技术交付，真实QQ尚未接通**：网关0.7.0-alpha.1；Windows0.7.0-alpha.3、Android0.7.0-alpha.2和主后台0.7.0-alpha.1保持不变。见[交付记录](docs/0.7D实施与验收记录.md)、[运行说明](docs/QQ与服务器提醒运行说明.md)。下一步按[0.8A方案](docs/0.8A服务器部署与运维执行方案.md)推进服务器部署与运维基础。',text,count=1,flags=re.M)
if '- `channels/qq/`：' not in text:text=text.replace('- `foundation/`：','- `channels/qq/`：独立QQ协议网关、持久化发件、提醒与隔离测试；真实引擎/账号待接入。\n- `foundation/`：')
p.write_text(text,'utf-8')
p=ROOT/'docs/人工验收清单.md';text=p.read_text('utf-8').split('\n## 0.7D 后续手测补充（未计通过）\n',1)[0];text+='''
## 0.7D 后续手测补充（未计通过）

- MAN-AI-08 / E06：先核实真实QQ引擎版本、来源和许可，再由用户登录小号；完成原20轮。重点验证引擎是否发送标准HMAC签名、friend/private事件和同步受理回执。需要扫码/验证码时由用户本人完成，不绕过。
- MAN-AI-08：逐页阅读较长活动草案，故意跳页/不等最后页受理就确认，必须拒绝；另一端改草案后旧编号拒绝；发送中断后查原回执，不能换ID重复写入。整批账单/超80页草案只回客户端核对，QQ文件/图片/语音明确不支持。
- MAN-AI-09：开启/关闭日程及节点规则，真实测试锁屏QQ提醒、改期/完成/删除、掉线后5分钟补发/过期跳过；QQ和本地目前可能分别弹出，全渠道统一抑制尚未实现，此项仍待功能与实测。
- MAN-OPS-02/03：验证专用owner设备到期、轮换与重绑定；主后台恢复更换epoch时旧网关必须拒绝；空目录恢复旧网关快照后未决发送不自动重投。实际QQ会话目录也纳入备份清单，不把自有SQLite备份说成恢复了QQ登录。
- MAN-OPS-05 / MAN-RUN-02：关注网关全历史扫描、日志/数据库增长、真实QQ风控/限流、8小时及30天稳定性；本批回环短测不能抵扣。

本批证据见[0.7D交付](0.7D实施与验收记录.md)，操作见[QQ运行说明](QQ与服务器提醒运行说明.md)。保留全部71项原编号；原方案泛称“MAN-QQ项”实际对应MAN-AI-08/09，没有新增或删除验收项。
''';p.write_text(text,'utf-8')
print(json.dumps({'updated':True,'gateway_tests':verify['gateway']['tests'],'foundation_tests':verify['foundation']['tests'],'artifact_sha256':release['sha256']},ensure_ascii=False))
