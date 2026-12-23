# 会盟 · 组合风险评估 huimeng-risk

[中文](README.md) | English

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
跨机构智能体部署的组合风险评估标准库：诸侯各守其约（局部安全评估），会盟立约合而治之（组合评估）。纯 Python 标准库，零依赖。

局部安全评估不自动构成组合安全——规划代理驱动的 HPC 工作流、联邦学习耦合的模型状态、自主实验操纵的物理器械，各自评估都绿，合在一起未必。会盟把「局部评估 + 跨界通道 + 组合规则」合成盟约级风险报告，专找两侧都没认领的缝隙。

## 道统映射

| 会盟要素 | 组合评估机制 |
|----------|--------------|
| 一国之约 | Assessment：一机构的局部评估——职责面（scope）、发现、外部假设 |
| 跨界而通 | Crossing：跨机构通道——控制流 / 数据流 / 状态耦合 / 物理执行 |
| 盟约条款 | 组合规则：或之盟（取高）、且之盟（取低）、增之盟（抬升一档） |
| 会盟议事 | 母题组合：委托、状态耦合、物理执行、共享资源四类战役母题 |
| 师出无名 | Seam 缝隙：跨界通道两侧评估均未认领——组合失败处即风险所在 |

## 快速上手

```python
from huimeng_risk import Assessment, Crossing, CrossingKind, Finding, Huimeng, Level

h = Huimeng()
h.assess(Assessment("甲实验室", "planning",
                    assumptions=["下游执行环境已隔离"]))
h.assess(Assessment("乙中心", "queue-scheduling",
                    findings=[Finding("queue-abuse", Level.MEDIUM)]))
h.cross(Crossing("甲实验室", "乙中心", CrossingKind.CONTROL, "hpc"))

report = h.compose()
report.campaign_level()   # 盟约级最高风险
report.seams              # 两侧均未认领的跨界通道
report.dumps()            # JSON 报告
```

- `combine(risk_id, 左, 右, rule)`：把两机构的同名风险按盟约条款显式合并；
- 四类母题可单独启用：`Huimeng(motifs=["delegation", "actuation"])`；
- 报告为确定性输出，可审计、可复算。

## 诚实的边界

- 覆盖判断是粗粒度主题词匹配（scope/assumptions 文本包含），不是语义理解；主题词选得准，缝隙才找得准。
- 母题库是可扩展的规则框架，内置四类；不是完整风险本体，更不替代人工评审。
- 静态组合分析，不做运行时监测；评估输入的质量决定输出的质量。

## 预期集成点（体系内）

- 三道闸（准入/过程/终审）的跨机构延伸：单体系内三段治理已备，跨机构组合评估由会盟承接。
- 评测体系的多系统组合场景：评测单系统安全，组合风险由会盟出报告。

验活方式：调用方接入 `assess / cross / compose` 三接口并留存调用记录；入列满一周无调用回访、两周无调用降级标注（集成点前置规则）。

## 机制出处与归属声明

「局部安全评估不自动构成组合安全」与跨机构战役级风险母题，出自
When Local Safety Does Not Compose: Measuring the Limits of Automated Risk Assessment for Cross-Institutional Agentic Systems（arXiv:2612.08444，2026-12）。
本库为其机制级标准件实现：组合规则代数、缝隙检测与母题框架为本库原创组织，风险母题的战役级视角归功于原文作者。引用本库时请同时引用原论文。

## 许可

MIT


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is huimeng-risk?**
会盟 · 组合风险评估 huimeng-risk (huimeng-risk) — 跨机构智能体部署的组合风险评估标准库：诸侯各守其约（局部安全评估），会盟立约合而治之（组合评估）。纯 Python 标准库，零依赖。. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
# 安装与使用见 README 快速开始节
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
