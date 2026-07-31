# Bridgewater PAT Investment Research｜桥水 PAT 投研

简体中文 · [English](README.md)

![CI](https://github.com/noahnan-max/bridgewater-pat-research/actions/workflows/ci.yml/badge.svg)
![License](https://img.shields.io/badge/license-MIT-244A64)
![Status](https://img.shields.io/badge/status-PAT_SKILL_VALIDATED-2E7D6B)

一个面向投资调查的编译器式 AI Skill：权限先行、DataFrame 类型化、DAG 可编译、结果可诊断、过程可追溯、反馈可回归。

它把模糊的研究问题转换成版本化请求、类型化分析计划、任务级代码生成、确定性验证、增量重算、可审计研究包和 Teach 回归闭环。

> **独立、非官方实现。** 本项目受到 LangChain 公开发布的 Bridgewater Pocket Analyst Tool 演讲启发，与 Bridgewater Associates、LangChain 及其私有系统不存在隶属、授权、背书或等价关系。项目仅用于研究调查，不构成投资建议，不负责组合构建、Broker 接入、下单或交易。

## 为什么需要这个 Skill

通用 Agent 可以快速写出看似合理的研究，但可能在过程中悄悄改变问题、扩大数据权限、混淆单位和频率、跳过验证或掩盖证据缺口。

这个 Skill 把这些关键判断从模型上下文中抽出来，变成普通程序可以验证的正式契约。

它的核心思想是：

> **计划本身就是分析；研究工作流必须先编译，再执行。**

## 总体架构

```mermaid
flowchart LR
    U["投资研究问题"] --> C["Chat Agent<br/>澄清研究意图"]
    C --> R["research-request.v1<br/>绑定能力与权限"]
    R --> P["analysis-plan.v1<br/>类型化 DataFrame DAG"]
    P --> D["确定性 Compiler<br/>检查权限与依赖"]
    D --> G["Coding Agent<br/>一次执行一个任务"]
    G --> E["普通执行层<br/>运行 Python/Pandas"]
    E --> V["确定性验证"]
    V -->|"失败"| F["REPAIR_REQUIRED"]
    F --> G
    V -->|"通过"| O["research-package.v1"]
    O --> T["teach-case.v1<br/>基准 → 修复 → 回归 → PR 待审"]
```

Chat Agent 只负责研究意图和交付表达；Coding Agent 只接收一个已经编译的转换任务，不能重新解释问题、扩大权限或直接面向用户。验证在模型之外强制执行，生成代码不能自行跳过。

详细机制见[架构说明](docs/ARCHITECTURE.zh-CN.md)。

## 五套版本化接口

| 接口 | 责任 |
| --- | --- |
| `research-request.v1` | 研究问题、用户/角色、只读能力清单、资源版本、`as_of` 和输出意图 |
| `analysis-plan.v1` | 自然语言 Python 项目、DataFrame Schema、依赖、验证器和缓存绑定 |
| `task-result.v1` | 代码、输入回执、物化数据、诊断、验证回执、哈希和血缘 |
| `research-package.v1` | 结论、DataFrame、图表、来源、诊断、执行轨迹和决策边界 |
| `teach-case.v1` | 最小失败基准、复现、最小修复、定向/完整回归和人工审阅 PR |

每个计划字段都必须声明 `name`、`dtype`、`unit`、`frequency`、`currency`、`semantic` 和 `nullable`。每个任务还必须声明粒度、主键、上游依赖、转换语义，以及 Schema、缺失率、合理区间、频率、币种、量纲和先验一致性七类验证。

## 核心亮点

- **权限先于计划**：没有列入能力清单的数据集、文档、工具和字段不能进入计划、代码上下文、血缘或缓存。
- **计划就是分析**：只有待办事项、没有 DataFrame Schema 的计划会被拒绝。
- **Compiler 与 DAG**：循环、孤立节点、未知依赖、未声明字段、版本错配和模糊口径全部 fail closed。
- **窄任务代码生成**：Coding Agent 一次只接收一个编译任务和最小权限切片。
- **确定性验证**：任何必需验证失败，都不能进入 `RESEARCH_READY`。
- **内容寻址增量重算**：复用同时绑定任务计划、`as_of`、数据版本、代码、权限、上游实际输出和缓存输出。
- **可追溯交付**：每个重要结论必须解析到表格、图表、诊断、血缘或来源。
- **Teach 学习闭环**：反馈转成可复现 benchmark、最小修复、完整回归和人工审阅 PR。
- **研究边界明确**：拒绝交易、组合、Broker、账户、凭证和自动合并语义。

## 快速开始

克隆仓库：

```bash
git clone https://github.com/noahnan-max/bridgewater-pat-research.git
cd bridgewater-pat-research
```

运行确定性回归：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/self_test.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/verify_sources.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_purity.py .
```

验证五套 Draft 2020-12 JSON Schema：

```bash
uv run --with jsonschema python3 scripts/validate_schemas.py
```

运行完整公开包验证：

```bash
uv run --with jsonschema python3 scripts/validate_public_release.py
```

安装、设计模式、执行模式和排错方式见[使用指南](docs/USAGE.zh-CN.md)。

## 已验证示例

`examples/validated-oil-investigation/` 提供一个虚构、可公开分发的历史石油供应冲击研究示例，展示：

- 结构化时间序列和非结构化文档能力；
- 并行来源任务；
- 类型化历史类比节点；
- 下游图表准备；
- task-result 与研究包回执；
- 增量影响分析；
- Teach 回归案例。

这个目录只是契约验证样例，不包含真实市场数据或投资结论。

## 一手来源与版权边界

架构只采用：

- [LangChain：How Bridgewater Built an AI Analyst That Does Hours of Expert Research in Minutes](https://www.youtube.com/watch?v=lXZb21CfeIY)
- [Bridgewater：Risks Associated with Use of AI Tools](https://www.bridgewater.com/risks-associated-with-use-of-ai-tools)

原始本地版本验证过英文字幕并记录了来源哈希，但本公开仓库**不重新分发**完整字幕、完整逐字稿、完整中文译稿、抓取网页或原始抓取元数据。详见[公开来源边界](references/source-boundary.md)、[来源清单](references/source-manifest.json)和[时间戳—机制映射](references/pat-architecture-trace.md)。

## 当前验证状态应如何理解

`PAT_SKILL_VALIDATED` 表示契约、确定性验证器、故障注入、公开来源引用和 Skill 级盲测已经通过。

它不证明：

- 已接入真实投资数据或分析结论正确；
- 模型生成内容天然可靠；
- 已部署生产级沙箱或常驻编排服务；
- 已完成真实持久缓存重放；
- 已接入真实 PR 工作流；
- 等同 Bridgewater 私有实现；
- 具备投资、组合、Broker、下单或交易权限。

## 文档

- [架构说明](docs/ARCHITECTURE.zh-CN.md)
- [使用指南](docs/USAGE.zh-CN.md)
- [接口契约](references/contracts.md)
- [投资研究模式](references/investment-research-patterns.md)
- [来源边界](references/source-boundary.md)
- [贡献指南](CONTRIBUTING.md)
- [安全策略](SECURITY.md)
- [声明与署名](NOTICE.md)

## 许可证

项目原创代码和文档采用 [MIT License](LICENSE)。第三方名称、视频、网页、字幕和其他引用材料仍归其权利人所有，本仓库不会通过 MIT 许可证对其重新授权。
