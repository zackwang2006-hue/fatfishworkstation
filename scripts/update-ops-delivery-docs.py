from pathlib import Path
import json,re,hashlib
ROOT=Path(__file__).resolve().parent.parent;E=ROOT/'ops/evidence/0.8A'
load=lambda p:json.loads(p.read_text('utf-8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=load(E/'release.json');w=load(E/'win32.json');linux=load(E/'linux.json');systemd=load(E/'systemd.json')
assert r['passed'] and w['passed'] and linux['passed'] and systemd['passed'] and systemd['stopped']
assert r['windows_report_sha256']==sha(E/'win32.json') and r['linux_report_sha256']==sha(E/'linux.json')
for name,digest in systemd['sources'].items():assert sha(ROOT/'ops'/name)==digest
record=f'''# 0.8A 服务器部署与运维基础实施记录

日期2026-12-04。**部署层0.8.0-alpha.1已技术交付，真实云服务器尚未部署，首版未结项。** 业务核心仍0.7.0-alpha.1 / 协议4 / schema10；Windows0.7.0-alpha.3、Android0.7.0-alpha.2安装包不变。新实现位于ops，原业务运行源码未修改。

## 完成内容

HTTPS入口保留Host/Origin限制、原health/capabilities和业务协议；新增单次配对邀请、客户端先保存令牌再提交、同设备幂等续期、到期提示与撤销。配对与续期接口/CLI已实现，原生界面仍待0.8B1；手机不登录CLI、不存模型密钥。设备状态写入原metadata命名空间与devices，不增加业务schema。

主后台和可选QQ网关由独立启动器管理，含互斥锁、确认死亡PID后的锁恢复、脱敏日志轮换、入口存活与依赖状态区分、证书/Python依赖doctor。提供Linux systemd单元、每日备份模板和Windows启动脚本，但没有安装正式开机服务或开放公网端口。

停机统一快照包含业务库、附件、服务器模型/语音配置、secrets及QQ库/绑定；校验QQ快照身份一致，拒绝漏掉目录外秘密。空目录恢复更换epoch、撤销旧设备与邀请、保留业务/附件与已受理QQ历史；暂停旧收件、旧待发转未决、核对号作废、提醒关闭，并要求恢复检查后才能启动。备份含机密、未自动加密或删除旧备份。

## 最终验证

| 范围 | 结果与边界 |
| --- | --- |
| Windows运维 | {w['tests']['passed']}/{w['tests']['tests']}，实际HTTPS、配对/续期/撤销、旧协议兼容、日志/锁、子进程强杀、备份恢复与破坏场景；[TAP](../ops/evidence/0.8A/win32-ops.tap) |
| Ubuntu WSL运维 | {linux['tests']['passed']}/{linux['tests']['tests']}，同一套场景；不是额外31种独立用例，也不代替公网/S23；[TAP](../ops/evidence/0.8A/linux-ops.tap) |
| 受影响后台回归 | {w['related']['passed']}/{w['related']['tests']}，集成复核、附件/HTTP、记录恢复、日程；[TAP](../ops/evidence/0.8A/win32-foundation.tap)；未声称全量双端重新测试 |
| 依赖与TLS | 两平台Node24.21.0，固定Python包版本与证书/密钥/域名匹配通过；使用隔离自签测试CA，公网信任未验；[Windows报告](../ops/evidence/0.8A/win32.json)、[Linux报告](../ops/evidence/0.8A/linux.json) |
| systemd实运行 | 随机名Linux用户级临时服务，SIGKILL后MainPID变化、NRestarts从0到1，HTTPS重新可用；已停止并核对不再active；[证据](../ops/evidence/0.8A/systemd.json)。未安装正式系统单元或验证机器重启 |
| 发行包 | 逐文件SHA/允许列表、解压后独立init/doctor/HTTPS/配对/业务写读、停止与死锁清理、统一备份及新目录隔离恢复通过；[清单](../ops/evidence/0.8A/release.json) |

systemd短时空载RSS约{systemd['rss_bytes']/1048576:.1f}MiB，仅含空业务服务，未启用真实模型或QQ，不能当长期容量或每月费用承诺。本批没有付费模型生成，没有向实际QQ联系人发消息。所有运行数据、测试私钥和临时设备只在忽略跟踪的隔离目录；发行ZIP不含这些内容。

## 交付物

[服务器运行包](../ops/dist/jingjing-server-0.8.0-alpha.1.zip)，{r['bytes']}字节，SHA-256：`{r['sha256']}`。

包内包含部署入口、当前业务核心、QQ网关源码、固定解析依赖清单、运行说明与服务模板；不含Node/Python/Codex/QQ可执行程序、模型密钥或证书。按[运行说明](服务器部署与运维运行说明.md)在专用目录配置。实际QQ引擎仍须先核实来源/版本/许可。

## 问题、限制与待测

初次Host拒绝测试被TLS客户端按伪造Host执行的证书验证先拦下；改为在测试中固定合法SNI，才单独验证HTTP Host拒绝，并保留不信任证书的独立拒绝断言，没有关闭TLS验证。WSL无Node且缺ensurepip；使用官方HTTPS清单核对的Node归档、独立Python环境和项目固定wheel，不改系统Python。WSL自身访问nodejs下载超时，改由Windows下载公开归档并校验后使用。

发行门禁曾因systemd模板追加Python虚拟环境变量导致Linux报告指纹过期而拒绝打包，最终按同版重验后交付。/health保留原契约，运维入口存活另用/ops/health，避免旧客户端检查混淆。0.7D的HTTP偶发失败和更早候选证据问题仍在原D21记录中，没有用本批通过覆盖历史。

D18继续保留真实公网TLS/自动续证、正式开机服务与每日备份触发、备份加密/保留轮换、原生配对/续期界面。D16/E06真实QQ引擎与20轮、D17全渠道统一提醒抑制、E02/E03真实模型和Codex、E07/S23均未验。D20保留大历史/长期磁盘和队列增长、8小时/30天稳定性；备份要求所有写入者停写，并非跨仍在运行的两个进程自动原子备份。

恢复后仅在隔离目标重建QQ身份并默认关闭，不能据此声称恢复了QQ协议引擎的真实登录。Windows正式开机任务未注册；Linux本次是用户级临时服务，不是专用账户系统单元的上线验收。没有购买服务器或实测云账单，200元/月与模型约100美元/月预算继续按E01/MAN-OPS-06核对。

保留21个D、7个E、71项MAN；相关人工项未填通过。运行说明包括明确的安装、配对、停止、备份、恢复检查与兼容回滚步骤。

## 下一步

按[0.8B1界面基础与连接设置方案](0.8B1界面基础与连接设置执行方案.md)：先定玻璃按钮/主题/状态设计变量，Windows与Android壳及原生配对/到期设置分别推进，再统一首页/鲸鲸聊天与隔离背景加载。验收导航、配对/续期、身份切换队列隔离、背景能力隔离和受影响业务回归；S23、主观观感、真实公网和QQ仍留待条件具备。此批可继续在桌面和模拟器开发，无需用户现在连接手机或登录QQ。
'''
(ROOT/'docs/0.8A实施与验收记录.md').write_text(record,'utf-8')
summary='更新于2026-12-04。0.8A部署层0.8.0-alpha.1已技术交付，Windows与Ubuntu WSL隔离验收通过，真实云服务器尚未部署。Windows0.7.0-alpha.3、Android0.7.0-alpha.2和业务核心0.7.0-alpha.1不变。首版未结项；21个开发条目、7项外部条件、71项手测保留。见[本批交付](0.8A实施与验收记录.md)、[运维说明](服务器部署与运维运行说明.md)及[下一步0.8B1](0.8B1界面基础与连接设置执行方案.md)。'
for name in ['未完成事项.md','开发缺口台账.md','下一批执行方案.md','人工验收清单.md']:
    p=ROOT/'docs'/name;text=p.read_text('utf-8');text=re.sub(r'^更新于[^\n]*',summary,text,count=1,flags=re.M)
    if name=='未完成事项.md':
        text=text.replace('本批见[QQ交付记录](0.7D实施与验收记录.md)，下一步见[0.8A执行方案](0.8A服务器部署与运维执行方案.md)','本批见[运维交付记录](0.8A实施与验收记录.md)，下一步见[0.8B1执行方案](0.8B1界面基础与连接设置执行方案.md)')
        text=re.sub(r'^\| 服务器部署与登录 \|[^\n]*','| 服务器部署与登录 | 0.8A HTTPS、设备配对/续期/撤销、日志与统一恢复已技术交付；双平台隔离通过，真实云环境及原生配对界面待补 | 真实公网证书/外网连接、开机服务与定时备份；原生身份切换和到期体验；空服务器恢复完整数据并核查费用 |',text,flags=re.M)
    if name=='开发缺口台账.md':
        text=re.sub(r'^\| D18 \|[^\n]*','| D18 | 0.8A部署层已技术交付：HTTPS、配对/幂等续期/撤销、日志与停机统一恢复，Windows/WSL及临时systemd异常重启通过；真实云环境、证书续期、正式开机/备份定时、备份加密/保留及原生配对界面未完 | 0.8A基础；0.8B1界面；真实环境依赖E01 | 真实外网/S23配对与同身份续期、机器重启、定时备份和恢复后对账，未决操作不越过身份边界 |',text,flags=re.M)
        text=re.sub(r'^\| E01 \|[^\n]*','| E01 | 可用真实服务器、域名/网络与管理访问尚缺 | 0.8A运行ZIP、配置/依赖检查、Windows/WSL隔离测试及systemd用户临时服务异常重启已完成 | 真实公网部署、证书/开机/定时备份、两端外网与预算核算；不把本机测试当上线 |',text,flags=re.M)
        text=text.split('\n## 0.8A补充\n',1)[0]+'\n## 0.8A补充\n\n[运维交付](0.8A实施与验收记录.md)补齐D18的技术基础，D21新增服务器包/校验/恢复说明，但原有历史候选问题不关闭。D19下一步接[0.8B1](0.8B1界面基础与连接设置执行方案.md)，包含原生配对/到期界面。备份含秘密且未自动加密/删除；证书续期、正式定时触发、真实云环境及费用保持开放。\n'
    if name=='人工验收清单.md':
        for key,status in [('MAN-OPS-01','待真实环境实测'),('MAN-OPS-02','待原生界面与实测'),('MAN-OPS-03','待真实环境实测')]:
            text=re.sub(r'^(\| '+key+r' \|[^\n]*\|) [^|\n]+ \|$',lambda m:m.group(1)+' '+status+' |',text,flags=re.M)
        text=text.split('\n## 0.8A 后续手测补充（未计通过）\n',1)[0]+'''\n## 0.8A 后续手测补充（未计通过）

- MAN-OPS-01 / E01：真实域名证书、家庭网与手机移动网连接，实际服务器重启/开机服务、证书到期续期；不要把WSL用户级临时服务重启视为通过。
- MAN-OPS-02：两端原生配对与有效期内续期、旧令牌撤销、过期后重新配对；确认旧离线命令和旧草案未被新身份自动发送。接口与CLI已有模拟证据，原生设置页在0.8B1补。
- MAN-OPS-03：实际业务库+附件+模型配置+QQ网关统一快照；损坏/缺失文件明确拒绝；新目标更换epoch后核对账本和附件，QQ不重发旧未决消息。再验正式定时任务触发、加密/异地保管和保留周期；QQ引擎自己的会话恢复另验。
- MAN-OPS-05/06：启用真实模型与QQ后的内存、磁盘、日志、备份增长和费用；本批约70MiB空载短采样不能据此选择最终服务器或判预算达标。

见[0.8A记录](0.8A实施与验收记录.md)与[运行说明](服务器部署与运维运行说明.md)。全部71项原编号保留，以上没有标记通过。\n'''
    p.write_text(text,'utf-8')
p=ROOT/'README.md';text=p.read_text('utf-8');text=re.sub(r'^每次任务完成后[^\n]*','每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前 **0.8A服务器部署与运维基础已技术交付，真实云服务器尚未部署**：独立部署包0.8.0-alpha.1，Windows0.7.0-alpha.3、Android0.7.0-alpha.2及业务核心0.7.0-alpha.1不变。见[交付记录](docs/0.8A实施与验收记录.md)、[运行说明](docs/服务器部署与运维运行说明.md)。下一步按[0.8B1方案](docs/0.8B1界面基础与连接设置执行方案.md)推进正式界面基础与原生连接设置。',text,count=1,flags=re.M)
if '- `ops/`：' not in text:text=text.replace('- `channels/qq/`：','- `ops/`：HTTPS、设备生命周期、服务运维、统一恢复和服务器发行包。\n- `channels/qq/`：')
p.write_text(text,'utf-8')
print(json.dumps({'updated':True,'windows':w['tests']['tests'],'linux':linux['tests']['tests'],'foundation':w['related']['tests'],'artifact_sha256':r['sha256']},ensure_ascii=False))
