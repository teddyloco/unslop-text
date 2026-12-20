# Builder plan — corpus-style-engine

BA audit: PASS

## Phase 1 — Architecture & Plan Lock

Agents: planner, advisor
Skills: planning, architecture-review, context-engineering

- [ ] Lock scope from docs/corpus-style-engine/srs/spec.md: 3 BR, 4 error codes
- [ ] Confirm 0 screen(s), 11 local CLI/MCP interface(s), 1 user story file(s) before coding

## Phase 2 — Frontend UX/UI

Agents: ui-ux-designer
Skills: ui-design, frontend-development


## Phase 3 — Backend API & DB

Agents: fullstack-developer
Skills: backend-development, mcp-builder, security-audit

- [ ] Implement local CLI/MCP interface: Surface: corpus-ingest; CLI: unslop corpus ingest; MCP: none; Input: label, sources (.jsonl: text, likes, comments, shares); Output: doc_count, top_count, shingle_count; Persistence: $UNSLOP_HOME/corpora/LABEL/profile.json, docs.jsonl, tệp băm 8-gram (shingles, nhị phân); Errors: E-corpus-style-engine-001
- [ ] Implement local CLI/MCP interface: Surface: corpus-calibrate; CLI: unslop corpus calibrate; MCP: none; Input: label, negatives (.jsonl), others (labels); Output: auc, p_ref, per-source metrics; Persistence: $UNSLOP_HOME/corpora/LABEL/profile.json (classifier); Errors: E-corpus-style-engine-001
- [ ] Implement local CLI/MCP interface: Surface: corpus-fit; CLI: unslop corpus fit; MCP: unslop_corpus_fit; Input: label, text; Output: fit_score, method, p_style, suggestions, copy_risk (MCP public-safe: chỉ khi nhãn có trong UNSLOP_PUBLIC_EXEMPLARS); Persistence: none (read-only); Errors: E-corpus-style-engine-002, E-corpus-style-engine-004
- [ ] Implement local CLI/MCP interface: Surface: corpus-exemplars; CLI: unslop corpus exemplars; MCP: unslop_corpus_exemplars; Input: label, query, k; Output: exemplars[text, score, engagement]; Persistence: none (read-only); Errors: E-corpus-style-engine-004
- [ ] Implement local CLI/MCP interface: Surface: corpus-copy-risk; CLI: unslop corpus copy-risk; MCP: none; Input: label, text; Output: share, matched_shingles, longest_copied_words, flagged; Persistence: none (read-only); Errors: E-corpus-style-engine-002
- [ ] Implement local CLI/MCP interface: Surface: corpus-card; CLI: unslop corpus card; MCP: unslop_corpus_list; Input: label; Output: style_card (không văn bản gốc); Persistence: none (read-only); Errors: E-corpus-style-engine-002
- [ ] Implement local CLI/MCP interface: Surface: corpus-list; CLI: unslop corpus list; MCP: unslop_corpus_list; Input: UNSLOP_HOME (thư mục corpora); Output: label, doc_count, top_count, style_card, stale; Persistence: none (read-only); Errors: E-corpus-style-engine-004
- [ ] Implement local CLI/MCP interface: Surface: corpus-remove; CLI: unslop corpus remove; MCP: none; Input: label; Output: removed; Persistence: xoá $UNSLOP_HOME/corpora/LABEL/ gồm profile.json, docs.jsonl; Errors: E-corpus-style-engine-001
- [ ] Implement local CLI/MCP interface: Surface: humanness-train; CLI: unslop corpus train-humanness; MCP: none; Input: human (.jsonl), ai (.jsonl), out; Output: threshold, auc, fpr, tpr, val_fpr; Persistence: $UNSLOP_HOME/models/humanness.json; Errors: E-corpus-style-engine-001
- [ ] Implement local CLI/MCP interface: Surface: humanness-score; CLI: unslop corpus score-humanness; MCP: unslop_humanness_score; Input: text, model; Output: p_human, threshold, passed; Persistence: none (read-only); Errors: E-corpus-style-engine-003
- [ ] Implement local CLI/MCP interface: Surface: gate-corpus; CLI: unslop gate --corpus LABEL --humanness; MCP: none; Input: target, genre, corpus label, humanness-model; Output: gates[1..6], passed, verdict; Persistence: none (read-only); Errors: E-corpus-style-engine-002
- [ ] Enforce business rules: BR-corpus-style-engine-001, BR-corpus-style-engine-002, BR-corpus-style-engine-003
- [ ] Return error codes: E-corpus-style-engine-001, E-corpus-style-engine-002, E-corpus-style-engine-003, E-corpus-style-engine-004

## Phase 4 — BDD Verification & Review

Agents: tester, code-reviewer, code-simplifier
Skills: unit-testing, verification, code-review, release-check

- [ ] Automate docs/corpus-style-engine/userstories/us-001.md: 21 Given/When/Then scenario(s) via E2E
- [ ] Run deterministic verification suite (`unslop doctor`, `unslop eval`, `unslop benchmark --suite all`, `unittest`) before independent review
- [ ] Review diff against srs/spec.md, api-map.md and the prototype before merge

## Generated from

- docs/corpus-style-engine/api/api-map.md
- docs/corpus-style-engine/srs/spec.md
- docs/corpus-style-engine/userstories/us-001.md
