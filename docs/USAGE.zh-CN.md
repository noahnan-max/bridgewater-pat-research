# 使用指南

## 安装

把仓库克隆到 Agent 的 Skill 目录：

```bash
git clone https://github.com/noahnan-max/bridgewater-pat-research.git \
  ~/.codex/skills/bridgewater-pat-research
```

然后重启或刷新 Skill 发现。必需入口是 `SKILL.md`。

## 调用

示例：

```text
使用 bridgewater-pat-research，把下面的问题编译成权限绑定、
类型明确的分析计划。先返回验证通过的 request 和 DAG，
不要生成交易指令。

问题：当前供应扰动与历史石油供应冲击相比有什么异同，
哪些传导机制可以被量化？
```

## 设计模式

真实数据或能力尚不可用时使用。

必须输出：

1. 有效的 `research-request.v1`；
2. 有效的 `analysis-plan.v1`；
3. 编译回执；
4. 明确的执行和证据缺口。

不能伪造 `task-result.v1`，也不能宣称已经 `RESEARCH_READY`。

## 执行模式

外部权限执行层和普通运行时必须提供声明输入，并执行生成的转换代码。

必须输出：

1. 请求；
2. 编译计划；
3. 每个编译任务对应一个验证结果；
4. 最终研究包；
5. 只有出现可复现失败或用户纠正时才生成 Teach case。

## CLI 参考

使用已经验证的虚构样例：

```bash
EX=examples/validated-oil-investigation

python3 scripts/validate_research_request.py "$EX/request.json"
python3 scripts/validate_analysis_plan.py "$EX/plan.json" "$EX/request.json"
python3 scripts/compile_dag.py "$EX/plan.json" "$EX/request.json"
python3 scripts/validate_task_result.py \
  "$EX/result.json" "$EX/plan.json" "$EX/request.json"
python3 scripts/validate_research_package.py \
  "$EX/package.json" "$EX/plan.json" "$EX/request.json"
python3 scripts/validate_teach_case.py "$EX/teach_case.json"
python3 scripts/analyze_cache_impact.py \
  "$EX/plan.json" "$EX/later_plan.json" \
  "$EX/request.json" "$EX/later_request.json"
```

所有命令返回 JSON；接受时退出码为 `0`，契约拒绝时退出码为 `2`。

## 如何定位失败

- `request.*`：身份、能力、敏感字段或研究边界；
- `plan.tasks.*`：依赖、权限、Schema、语义或验证器；
- `result.*`：代码、输入回执、物化输出、验证、缓存或血缘；
- `package.*`：缺少任务结果、引用断裂、上下游哈希不一致或决策边界越权；
- `teach_case.*`：缺少复现/回归证据或出现自动合并语义。

修复最小责任层后，重新运行所有受影响下游节点。

## 公开来源校验

```bash
python3 scripts/verify_sources.py
```

该命令验证来源引用元数据、时间戳映射覆盖和第三方排除工件未被重新分发。它不会下载或分发原始内容。

## 开发验证

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/self_test.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_purity.py .
uv run --with jsonschema python3 scripts/validate_schemas.py
uv run --with jsonschema python3 scripts/validate_public_release.py
```

## 运行边界

本仓库不提供生产沙箱、数据连接器、常驻调度器、缓存存储、PR 机器人或交易系统。集成方必须自行实现这些组件，同时保留契约和 fail-closed 行为。
