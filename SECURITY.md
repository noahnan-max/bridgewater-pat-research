# Security Policy / 安全策略

## Supported release / 支持版本

Security fixes are applied to the latest published release.

安全修复默认进入最新发布版本。

## Report a vulnerability / 报告漏洞

Do not disclose a vulnerability in a public issue before a fix is available. Use GitHub's private vulnerability reporting for this repository.

在修复可用前，请不要通过公开 Issue 披露漏洞；请使用本仓库的 GitHub 私密漏洞报告功能。

Include:

- affected version and file;
- minimal reproduction;
- expected versus observed behavior;
- whether the issue may expose credentials, denied capability metadata, private data, or unsafe execution;
- a suggested mitigation if known.

请提供受影响版本和文件、最小复现、预期与实际行为、是否可能泄露凭证/被拒绝能力/私有数据或导致不安全执行，以及已知的缓解方案。

## Security model / 安全模型

The Skill provides:

- fail-closed capability and field validation;
- generated-code static controls for file, network, process, dynamic dependency, and write access;
- sensitive and trading semantic rejection;
- source, plan, result, cache, lineage, and package hash checks;
- human-review-only Teach proposals.

The Skill does not provide:

- a production sandbox;
- operating-system isolation;
- secret storage;
- identity-provider integration;
- market-data licensing enforcement;
- broker or trading controls.

Integrators must run generated code in a properly isolated environment and supply capabilities through a trusted permission harness. Static analysis is defense in depth, not a sandbox.

本 Skill 提供 fail-closed 权限验证、生成代码静态控制、敏感/交易语义拒绝和多类哈希回执，但不提供生产沙箱、操作系统隔离、密钥托管、身份系统、数据授权管理或交易控制。集成方必须在隔离环境中运行生成代码，并通过可信权限执行层注入能力。

## Secrets / 凭证

Never place passwords, tokens, private keys, cookies, account numbers, raw personal identifiers, or private capability metadata in requests, plans, results, diagnostics, caches, examples, issues, or pull requests.

不得在请求、计划、结果、诊断、缓存、样例、Issue 或 PR 中放入密码、Token、私钥、Cookie、账户号码、原始个人标识或私有能力元数据。
