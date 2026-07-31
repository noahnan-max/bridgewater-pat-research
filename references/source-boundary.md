# Public source boundary

## Authoritative public inputs

1. LangChain's YouTube publication, “How Bridgewater Built an AI Analyst That Does Hours of Expert Research in Minutes,” video ID `lXZb21CfeIY`.
2. The English subtitle track exposed on that publication page as a subtitle rather than an automatic-caption language.
3. Bridgewater's public “Risks Associated with Use of AI Tools” page.

The original local build verified a frozen subtitle artifact and recorded its SHA-256 in `source-manifest.json`. This public repository intentionally does not redistribute the full subtitles, a full transcript, a full translation, captured HTML, or raw acquisition metadata. Users should obtain source materials from the original publishers and respect their terms.

## Evidence labels

- `explicit_talk`: directly supported by the public talk at the cited timestamp.
- `talk_inference`: a bounded design inference needed to turn the talk into an executable workflow.
- `local_implementation_guard`: a deterministic control added by this project; it is not represented as a Bridgewater internal name or exact implementation.
- `risk_disclosure`: a constraint derived from Bridgewater's public AI-risk notice.

Architectural instructions must carry one of these labels in `pat-architecture-trace.md`. Commentary articles, translations, and unrelated local investment frameworks cannot create a PAT architectural fact.

## Claim limits

- PAT is represented only as an investigation component, not a complete investor, portfolio, or trading system.
- Reported retrieval improvements in the talk are not a general accuracy promise or this project's acceptance target.
- Reproducibility does not establish analytical correctness.
- The public talk does not disclose Bridgewater's private schemas, prompts, data, code, security controls, production topology, or exact state names.
- This repository is an independent, unofficial implementation and is not affiliated with or endorsed by Bridgewater or LangChain.

## Public verification

Run:

```bash
python3 scripts/verify_sources.py
```

The command verifies the public reference manifest, expected source identity, timestamp trace coverage, and absence of excluded third-party artifacts. It does not redownload or authenticate third-party content.
