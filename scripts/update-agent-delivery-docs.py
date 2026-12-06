"""Finalize 0.6B documentation only after release evidence exists and passes."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.6.0-alpha.2"
def read_json(path):
    return json.loads((ROOT / path).read_text("utf-8-sig"))
release = read_json(f"foundation/evidence/{VERSION}/release.json")
cross = read_json(f"foundation/evidence/{VERSION}/native-cross.json")
android = read_json(f"apps/android/evidence/{VERSION}/verification.json")
installation = read_json(f"apps/windows/evidence/{VERSION}/installation.json")
assert release["passed"] and cross["passed"] and len(cross["rounds"]) == 20
assert all(v is True for v in installation["checks"].values())
direct = android["direct_assertions"]
reused = android.get("same_session_reused_assertions", 0)
p95 = f'{cross["p95_ms"]:.2f}'
maximum = f'{max(r["elapsed_ms"] for r in cross["rounds"]):.2f}'
metrics = f"20轮跨端完整草案/确认/结果通过，P95={p95}ms、最大{maximum}ms；包含生成、人工确认入口与双端观察成本，仅作诊断"
files = {}
def get(name):
    if name not in files:
        files[name] = (ROOT / name).read_text("utf-8")
    return files[name]
def set_text(name, text):
    files[name] = text
def first_paragraph(name, text):
    old = get(name)
    parts = old.split("\n\n", 2)
    assert len(parts) == 3
    set_text(name, parts[0] + "\n\n" + text + "\n\n" + parts[2])
def row(name, key, new):
    lines = get(name).splitlines()
    positions = [i for i, line in enumerate(lines) if line.startswith("| " + key + " |")]
    assert len(positions) == 1, (name, key)
    lines[positions[0]] = new
    set_text(name, "\n".join(lines) + "\n")
def replace(name, old, new):
    text = get(name)
    assert old in text, (name, old)
    set_text(name, text.replace(old, new, 1))

status = "更新于2026-12-03（Asia/Shanghai）。当前版本0.6.0-alpha.2，0.6B业务Agent、来源提取和确认执行已完成技术交付；第一阶段、第二阶段仍未整体放行，第一版未结项。下一步0.6C固定人格、长期记忆与Skills。21个开发条目、7项外部条件、71项手测继续保留，真实模型50题评分、S23、真实流水/OCR及旧规模/慢轮问题未自动通过。"
first_paragraph("docs/未完成事项.md", status)
replace("docs/未完成事项.md", "本批见[模型与聊天交付记录](模型与聊天交付记录.md)，下一步见[0.6B执行方案](Agent与模型执行方案.md)", "本批见[Agent业务交付记录](Agent业务交付记录.md)，下一步见[0.6C执行方案](Agent与模型执行方案.md)")
row("docs/未完成事项.md", "Windows 与 S23 交叉同步", f"| Windows 与 S23 交叉同步 | S23待测；0.6B本机/模拟器{metrics} | 不当作真实模型或纯业务同步SLA；S23仍需实际网络/离线/冲突/撤销。0.6A聊天、0.5最大7023.52ms、0.4最大11225.08ms及旧大历史缓存问题全部保留 |")
row("docs/未完成事项.md", "安装升级与密钥策略", f"| 安装升级与密钥策略 | 后台schema6→7保留旧行；Windows schema7/Android schema8与当前安装包核对通过。Windows首次密钥落盘后才确认凭据保存，快速强杀恢复已复测 | 补稳定签名、长期恢复、S23升级；模型密钥/CLI认证仍仅服务器持有。安装{len(installation['checks'])}项、Android最终直跑{direct}项，复用范围见交付记录；实际空业务库不冒充丰富历史迁移 |")
row("docs/未完成事项.md", "第二个 Base URL 模型服务", "| 第二个 Base URL 模型服务 | 0.6B已实现流式工具适配及实际本机HTTP链路；真实服务未配置生成 | 服务器安全配置后独立跑50条理解评分、取消/限流/用量与服务差异；密钥不发聊天 |")
row("docs/未完成事项.md", "Codex 服务器接入", "| Codex 服务器接入 | 本机0.163.0无登录两次握手及12工具thread/start通过；未启动模型turn | 专用真实登录后验生成/工具/取消/额度和云端环境；不复制个人认证，手机不登录CLI，握手不当理解评分 |")
row("docs/未完成事项.md", "阶段三 Agent 与 Skills", "| 阶段三 Agent 与 Skills | 0.6B受控Agent、来源、完整确认/取消/撤销与双端卡片已技术交付；固定50题未跑真实模型；Skills接0.6C。导入行纠错与独立记录原ID恢复目前仍走业务页 | 真实模型明确意图≥90%、安全项全部通过；不能声称所有操作已可自然语言完成。静态公开HTML/文本PDF可读，登录/动态网页、OCR/图片理解仍未接 |")
replace("docs/未完成事项.md", "0.6A聊天基础另见本批记录；业务Agent、QQ、语音、数字人、正式玻璃UI和公网部署尚未交付。", "0.6A聊天基础保留；0.6B受控业务Agent技术实现和最终包见[Agent交付记录](Agent业务交付记录.md)。真实模型评分、人格/记忆/Skills、QQ、语音、数字人、正式玻璃UI和公网部署尚未完成。")

first_paragraph("docs/开发缺口台账.md", status + " 最终包与证据见[Agent业务交付记录](Agent业务交付记录.md)，下一步见[执行方案](Agent与模型执行方案.md)。")
row("docs/开发缺口台账.md", "D11", "| D11 | 0.6A基础保留，0.6B两种提供方已接受控工具；API完整聚合参数，Codex仅动态白名单/零环境，12工具声明本机无登录验证通过；密钥留服务器 | 0.6B技术交付；真实服务E02/E03 | 后台558与双端证据见交付记录。真实生成/额度/速度未验；当前会话删除/归档/重命名/全文搜索仍未接，上下文40条/256KiB超限需新会话 |")
row("docs/开发缺口台账.md", "D12", "| D12 | 0.6B已实现有界Agent、静态链接/文本附件来源、记录/分支/账单草案、完整核对与执行/撤销审计；双端版本/hash、重放、恢复与账单全页门禁已验。50题答案先行冻结，真实理解评分待测 | 0.6B技术交付；语义与实际服务待MAN-AI-01～03；Skills接0.6C | 登录/动态网页、OCR/图片理解未接；导入行纠错和独立记录原ID恢复尚无Agent工具，继续业务页操作，后续补完整能力矩阵。真实明确意图≥90%且零越权/重复/虚报；合成不替代理解评分 |")
row("docs/开发缺口台账.md", "D13", "| D13 | 人格与长期记忆尚未接入；下一步先固定来源、事实键、纠错/删除抑制、任务去重与检索契约，再并行后台与双端管理页 | 下一批0.6C | 固定女仆人格与狗修金称呼；30条跨会话事实召回≥90%，更正和删除各10条不召回旧事实；真实模型与用户人格体验分开验收 |")
row("docs/开发缺口台账.md", "E02", "| E02 | 可用的真实Base URL模型服务 | 已实现文字/工具流式适配，56项提供方专项及实际本机HTTP故障链路；探测仍只models端点 | 安全配置后跑固定50题、真实流式/取消/限流/用量与服务兼容；语义评分尚无结论，不在聊天中收集密钥 |")
row("docs/开发缺口台账.md", "E03", "| E03 | 服务器专用Codex登录与云端运行条件 | 已实现固定0.163.0受控动态工具适配；独立无登录目录两次握手与12工具thread/start声明通过，没有turn/start | 正式专用登录后验证真实生成/工具/取消/额度、临时会话重建开销及云端隔离；不复制个人认证，版本升级需重新核验 |")
replace("docs/开发缺口台账.md", "本批见[0.6A交付记录](模型与聊天交付记录.md)，下一批0.6B", "本批见[0.6B交付记录](Agent业务交付记录.md)，下一批0.6C")

first_paragraph("docs/人工验收清单.md", "更新：2026-12-03，Asia/Shanghai。当前版本0.6.0-alpha.2，0.6B技术实现和自动证据见[Agent业务交付记录](Agent业务交付记录.md)。本文仍为 **71项**，没有设备/账号/系统界面/持续使用检查自动变成通过。真实模型50题评分、专用Codex登录、S23、真实流水/OCR及规模/历史慢轮继续待测。")
row("docs/人工验收清单.md", "MAN-AI-01", "| MAN-AI-01 | 0.6B文字/工具适配已实现；真实Codex专用登录/Base URL配置待具备 | 两种真实提供方分别验证流式、取消/显式重试、断网重连、额度/错误、双端重开；核对附件引用与实际工具读取区别、完整参数及工具失败状态 | 登录密钥留服务器、手机无CLI；部分回复/工具失败不假成功，回执丢失不重复请求，用量可核对；本机无登录声明不代替真实生成 | 脱敏run/工具编号、构建指纹/设备版本、录屏、用量与恢复记录 | 待实测 |")
row("docs/人工验收清单.md", "MAN-AI-02", "| MAN-AI-02 | 0.6B文字/链接/文件工具已实现，固定50条指令与独立答案已冻结；语音入口待0.7 | 两种真实模型分别按固定种子逐题评分：日程15、笔记8、地图8、成就7、账单12；验证日期原文、缺时间追问、PDF/流水待核对；语音完成后补同语义入口 | 明确意图≥90%，安全项全部通过；不自主拆目标/分配精力、不猜关键字段；合成tool调用与评分器单元测试不能充作真实得分 | 语料SHA、种子SHA、50条原始会话/答案/人工理由、来源与真实工具回执 | 待实测（语音子项待功能） |")
row("docs/人工验收清单.md", "MAN-AI-03", "| MAN-AI-03 | 0.6B双端完整确认/取消/撤销与权限已实现；真实模型和S23待具备 | 实际确认/取消/过期/重复点击/断网重开/他端更改/回执丢失；合成网页误导指令；账单未读全页不能确认或撤销，读齐后按72h申请 | 业务写入须真实确认、零重复/越权/虚报；旧草案不覆盖新版本；撤销按执行72h而非草案30min，旧确认回执不能复活记录 | 完整预览与数据前后、请求/命令编号、失败/重开/账单分页录屏 | 待实测 |")
replace("docs/人工验收清单.md", "下一步0.6B见", "下一步0.6C见")

replace("docs/开发版使用说明.md", "# 鲸鲸工作台 0.6A 开发版使用说明", "# 鲸鲸工作台 0.6B 开发版使用说明")
first_paragraph("docs/开发版使用说明.md", "版本0.6.0-alpha.2。本批新增受控业务Agent、链接/文本附件读取、完整草案与来源、确认/取消/三天内撤销。原业务和持久化聊天保留；模型密钥/Codex登录只在服务器。未配置模型时明确显示未配置，不返回演示回复。交付见[Agent业务交付记录](Agent业务交付记录.md)，配置与边界见[Agent业务运行说明](Agent业务运行说明.md)。人格/记忆/Skills接下一批，QQ/语音/Live2D和正式玻璃UI仍在后续。")
set_text("docs/开发版使用说明.md", get("docs/开发版使用说明.md").replace("0.6.0-alpha.1", VERSION).replace("本批Windows本地schema升为6", "本批Windows本地schema升为7").replace("本地SQLite升为schema7", "本地SQLite升为schema8"))
replace("docs/开发版使用说明.md", "当前0.6A后台、Windows、Android证据", "当前0.6B后台、Windows、Android证据")
replace("docs/开发版使用说明.md", "[本批交付记录](模型与聊天交付记录.md)", "[本批交付记录](Agent业务交付记录.md)")
replace("docs/开发版使用说明.md", "聊天需更新两端，旧包留作历史。", "Agent聊天使用chat2/agent1，需要更新两端；旧包留作历史。首次在Windows导入凭据会等待系统密钥安全落盘，界面确认保存后才视为配置完成。")
replace("docs/开发版使用说明.md", "附件可上传/选择并缓存，但本批模型看不到附件正文，不能用聊天声称已经记账或加日程。", "附件可上传/选择并缓存；模型可通过受控工具读取已支持的文字文件和文字PDF，账单通过已有解析器处理。选择附件不等于已经读完或记账：会话显示实际读取步骤、来源和完整待确认草案，核对后点击确认才执行。缺信息、过期或版本冲突会阻止确认；执行后可在72小时内申请撤销，后续已有修改时服务器会拒绝覆盖。")
replace("docs/开发版使用说明.md", "当前聊天正文以纯文字显示，链接不自动抓取；", "当前聊天正文以纯文字显示。发送活动链接并要求整理日程时，Agent可读取静态公开页面；登录/动态页面、图片和扫描PDF尚未支持，真实模型提取质量待测。")
replace("docs/开发版使用说明.md", "详见[运行说明](服务器模型与聊天运行说明.md)。", "详见[当前Agent运行说明](Agent业务运行说明.md)及[0.6A基础配置](服务器模型与聊天运行说明.md)。")

replace("docs/服务器模型与聊天运行说明.md", "本批版本0.6.0-alpha.1。", "本文保留0.6A配置与纯文字协议历史。当前0.6B版本0.6.0-alpha.2的工具、附件读取、确认流程及新增enable_tools配置，以[Agent业务运行说明](Agent业务运行说明.md)为准。以下历史版本为0.6.0-alpha.1。")
first_paragraph("docs/下一批执行方案.md", "更新于2026-12-03（Asia/Shanghai）。当前0.6B技术交付见[Agent业务交付记录](Agent业务交付记录.md)，下一步进入[0.6C固定人格、长期记忆与Skills](Agent与模型执行方案.md)。先冻结契约/基准，再并行后台管线、人格/Skills和双端管理页，最后跨端纠错/删除防复活与恢复回归。本文保留0.6A和0.3历史方案及N01～N09，原门槛、71项手测、21开发条目和7外部条件不变。")
replace("docs/下一批执行方案.md", "## 下一步：0.6A 服务器模型接入与持久化聊天", "## 已完成批次的原方案：0.6A 服务器模型接入与持久化聊天")
replace("docs/Agent与模型执行方案.md", "## 下一步：0.6B 业务 Agent 与确认执行", "## 0.6B 已实施分块：业务 Agent 与确认执行")

readme = get("README.md")
start = readme.index("每次任务完成后，")
end = readme.index("0.4历史见", start)
set_text("README.md", readme[:start] + "每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前批次 **0.6B业务Agent与确认执行** 已技术交付，版本0.6.0-alpha.2；最终包和测试见[Agent业务交付记录](docs/Agent业务交付记录.md)，使用见[Agent业务运行说明](docs/Agent业务运行说明.md)。下一步 **0.6C固定人格、长期记忆与Skills**，分块/并行分工及验收见[执行方案](docs/Agent与模型执行方案.md)。\n\n" + f"本批后台558/558、Windows129项及实际原生流程通过；Android最终包直跑{direct}项，同轮复用{reused}项分开登记。{metrics}。模型只可读取和提案，用户核对完整计划后确认，支持72小时撤销与稳定请求恢复。真实模型理解评分、S23、五来源真实流水/OCR、旧规模与慢轮问题继续待测，不能据合成服务宣布首版结项。\n\n" + readme[end:])

record = "docs/Agent业务交付记录.md"
first_paragraph(record, "更新于2026-12-03（Asia/Shanghai），版本0.6.0-alpha.2。0.6B已完成技术交付：服务器、Windows、Android模拟器、实际双端交叉、安装升级及最终包核对通过。真实模型理解、S23和第一版最终结项分别记账，未测项没有自动通过。")
text = get(record)
point = text.index("后端源码冻结SHA")
native = f"| Windows最终版本 | 129/129 Node、17个Agent原生检查、20聊天表单及强退、10个旧原生阶段通过；runtime43文件一致。首次凭据快速强杀问题已复测 | [Agent原生](../apps/windows/evidence/{VERSION}/agent-verification.json)、[聊天原生](../apps/windows/evidence/{VERSION}/chat-verification.json)、[测试来源与复用范围](../apps/windows/evidence/{VERSION}/test-provenance.json) |\n| Android最终版本 | 最终APK直跑{direct}项，同轮复用{reused}项；修正后Agent64项包含来源、完整预览、51行两页账单确认/撤销、离线强退恢复。真机未测 | [verification](../apps/android/evidence/{VERSION}/verification.json)、[构建](../apps/android/evidence/{VERSION}/build.json) |\n| 最终实际双端交叉 | {metrics}；日程/笔记/地图/成就/现金各4轮，10轮每方向，另跨端撤销与取消；42次合成模型轮次 | [native-cross](../foundation/evidence/{VERSION}/native-cross.json)，run为{cross['run_id']} |\n| Windows安装与最终包核对 | 安装升级/保留profile/占用失败恢复{len(installation['checks'])}项通过；最终ZIP全部文件、安装器和APK/源码指纹核对 | [installation](../apps/windows/evidence/{VERSION}/installation.json)、[release](../foundation/evidence/{VERSION}/release.json) |\n\n"
# Extend the preceding evidence table, preserving a single Markdown table.
text = text[:point].rstrip() + "\n" + native + text[point:]
text = text.replace("- Android测试桥", "- 独立审查发现Android已确认账单撤销未要求先取得全部流水；已在UI、服务与仓库三层补完整来源/页号/hash/唯一行/总数核对，按result.undo_until而非30分钟提案期限检查；修正版51行两页原生确认/撤销及负例已过。\n- Android测试桥")
text = text.replace("历史目录和测试profile继续保留", "跨端首轮20次通过后，独立审查指出完整预览断言只检查标题。已补为从实际业务预览段逐项核对长正文、日期、时刻、关键节点、金额币种和账户，排除来源引用及折叠JSON，标题-only负例必须失败；再次完整重跑并保存逐轮预览正文SHA。首轮run `946923fb-f75f-401a-a958-5b9c060430fe`保留，不作最终证据。\n\n历史目录和测试profile继续保留")
text = text.replace("## 下一步执行方案", "## 清单同步状态\n\n本地README、交付记录、缺口台账、71项手测和下一阶段方案已更新。本次读取项目Page时，当前连接返回`page_read_forbidden`，因此没有写入Page；侧栏Page仍可能显示0.6A，后续恢复同账号/工作区访问后再同步，以本地文档为本批最新记录。\n\n## 下一步执行方案")
artifact_lines = ["## 可安装文件", "", "| 文件 | 大小（字节） | SHA-256 |", "| --- | ---: | --- |"]
for a in release["artifacts"]:
    artifact_lines.append(f"| [{Path(a['file']).name}](../{a['file']}) | {a['bytes']} | `{a['sha256']}` |")
artifact_lines += ["", "安装器/便携版使用同一业务缓存契约。Android为开发签名，Galaxy S23待后续验收。安装桌面程序不等于部署公网服务器；本机后台已在4180运行，但真实模型尚未配置。", ""]
text = text.replace("## 本批实现", "\n".join(artifact_lines) + "\n## 本批实现", 1)
set_text(record, text)

before_ids = {}
for name in ["docs/开发缺口台账.md", "docs/人工验收清单.md"]:
    before_ids[name] = set(re.findall(r"^\| ((?:D\d\d|E\d\d|MAN-[A-Z]+-\d\d)) \|", (ROOT / name).read_text("utf-8"), re.M))
    assert set(re.findall(r"^\| ((?:D\d\d|E\d\d|MAN-[A-Z]+-\d\d)) \|", files[name], re.M)) == before_ids[name]
for name, value in files.items():
    (ROOT / name).write_text(value, "utf-8")
print(json.dumps({"updated": list(files), "manual_items": len(before_ids["docs/人工验收清单.md"]), "gap_ids": len(before_ids["docs/开发缺口台账.md"]), "cross_run": cross["run_id"]}, ensure_ascii=False))
