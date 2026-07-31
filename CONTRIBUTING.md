# Contributing / 贡献指南

Thank you for helping improve this Skill. Contributions should strengthen contract clarity, deterministic validation, source fidelity, or research safety.

感谢你参与改进。本项目优先接受能够提升契约清晰度、确定性验证、来源忠实度或研究安全性的贡献。

## Development principles / 开发原则

1. Keep the project limited to investment investigation. Do not add portfolio construction, broker access, orders, or trading.
2. Preserve the Chat Agent / Coding Agent separation.
3. Put fragile rules in deterministic validators, not prose alone.
4. Treat missing or unknown data as missing or unknown; never coerce it to zero.
5. Keep source claims tied to the public source boundary and timestamp trace.
6. Do not add full third-party transcripts, translations, captured pages, or private source materials.
7. Never commit credentials, private identifiers, local absolute paths, or confidential data.

1. 项目只覆盖投资调查，不增加组合构建、Broker 接入、下单或交易。
2. 保持 Chat Agent 与 Coding Agent 分工。
3. 易出错的规则必须进入确定性验证器，不能只写在说明文字里。
4. 缺失和未知必须保持缺失和未知，不能转换为零。
5. 来源主张必须符合公开来源边界和时间戳映射。
6. 不提交完整第三方逐字稿、译稿、抓取网页或私有材料。
7. 不提交凭证、私有标识、本机绝对路径或机密数据。

## Pull request checklist / PR 检查清单

- [ ] The change is research-only and respects the decision boundary.
- [ ] `SKILL.md` and `agents/openai.yaml` remain aligned.
- [ ] New behavior has a positive and a negative regression case.
- [ ] All bundled JSON parses.
- [ ] Public source verification passes.
- [ ] No excluded third-party or sensitive material was added.
- [ ] English and Chinese user-facing documentation remain materially consistent.
- [ ] Full validation passes:

```bash
uv run --with jsonschema python3 scripts/validate_public_release.py
```

## Teach-style fixes / Teach 式修复

For a behavioral defect:

1. create the smallest failing benchmark;
2. reproduce the failure;
3. classify it as business context, behavior, plan, or execution harness;
4. repair the smallest responsible layer;
5. run focused tests and the complete regression suite;
6. submit an unmerged PR for human review.

行为缺陷应先形成最小失败 benchmark，再复现、分类、最小修复、运行定向和完整回归，最后提交待人工审阅的 PR。
