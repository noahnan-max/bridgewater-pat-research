# Bridgewater AI-risk constraint

Source: <https://www.bridgewater.com/risks-associated-with-use-of-ai-tools>

Bridgewater's public notice says AI tools are increasingly used across investment-management applications and warns that their outputs inevitably contain some inaccuracy or error, potentially materially so. It also notes that newer AI tools may contain undetected errors, defects, or security vulnerabilities, some of which may be found only after use and may lead to significant losses or liabilities.

Implementation implications for this Skill:

- research output is fallible and must preserve diagnostics, sources, and uncertainty;
- model output cannot be the validator of last resort;
- validation and permission checks must be deterministic and fail closed;
- successful local tests do not establish production correctness or safety;
- the research package must carry a material AI-risk notice.

This is a concise paraphrase for workflow design, not legal advice and not a copy of the full page. The locally verified HTML hash is recorded in `source-manifest.json`; the captured page itself is not redistributed.
