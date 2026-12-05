# V4 integration addendum
New mira_v4.py, mira_app_knowledge.csv and mira_v4_tests.py. Updated server.py, static/app.js, static/index.html, views_misc.py, privacy.py, gpu.py. Existing loader/model selection unchanged; token budgeting in gpu.py adjusted. Keep the new files beside the existing Python source. The manual is separate from the 220 candidate teaching questions. For deployment, preserve SQLite database volume; no external model API. Chat identity is stable; user/role/scope-isolated memory is additive and deletion/export are supported. Run mira_v4_tests.py on an isolated test database. Existing M4 evaluation utilities still apply.

# Member 3 — integration and evaluation handoff

## Implemented scope

- SQL-first routing for recognized operational questions, dynamic-data teaching guard, eight explicit freight intents retained from the prior patch; unsupported or weak queries do not silently become unrelated tables.
- Duplicate normalization, contrast-aware paraphrase matching, source URL support, atomic taught-answer/RAG synchronization, source-preserving export and explicit deletion; 200 goal counter and status reporting.
- RAG bounded chunks, versioned owner-scoped retrieval cache, safe cache copies, model/reranking fallback and synchronized corpus changes.
- Conservative prompt-injection checks, validated citations, no unvalidated knowledge-generation tokens streamed, graceful final SSE error response. These are safeguards, not a security audit or guarantee of model truthfulness.
- Repeatable evaluation with full final replies, route, sources, SQL, latency, topic metrics, before/after review and resume. Portable knowledge transfer and optional shared project KB.

## What to give Member 1 and Member 2

Apply `member3_changes.diff` to the common extracted professor source, or use `patch/` if the relevant files are unchanged. Do not replace Member 2's `gpu.py` or their configuration, nor Member 1's Docker files. The Copilot uses the original GPU APIs (`gpu.llm_ready`, `gpu.translate`, `gpu.llm_stream`, `gpu.S`, `gpu.embed`, `gpu.rerank`); preserve those contracts across FULL/LITE/OFF. Include `m4_policy.py` in the image and keep the database volume persistent. Import the reviewed taught answers and shared KB after integration if the team did not transfer the original database snapshot. No secrets should enter GitHub.

## Evidence to capture for Member 4 (real run)

| Evidence | File / screenshot name suggestion | Status |
|---|---|---|
| Baseline response set | before.csv + before.csv.meta.json | Pending real run |
| Baseline Copilot Insights | 01_copilot_insights_before.png | Pending |
| Question topic counts and team contributions | merge_audit.json / questions.csv | Pending real contributions |
| Actual final taught questions | taught_questions.csv | Pending actual admin export |
| Teach Copilot counter | 02_teach_copilot_200.png | Pending |
| Final responses and review | after.csv + after.csv.meta.json | Pending |
| Final Copilot Insights | 03_copilot_insights_after.png | Pending |
| Measured before/after accuracy | metrics.json | Pending |
| Tuning table with actual changes | tuning_table.csv | Pending review |
| SQL answer + chart | 04_sql_chart.png | Pending |
| RAG answer with sources | 05_rag_sources.png | Pending |
| Taught answer | 06_taught_answer.png | Pending |
| Unknown question / no hallucination | 07_unknown.png | Pending |
| Hindi/translated question (supported mode) | 08_translation.png | Pending |
| Knowledge-base documents/chunks | 09_knowledge_base.png | Pending |
| Same 20 questions in all modes | spots_full.csv, spots_lite.csv, spots_off.csv | Pending integration |
| Offline and API test logs | validation/ | Completed in isolated CPU fixture |

For README: state **46 automated test cases passed** and **220/220 exact taught-reply transport checks passed** in local isolated testing. Do not report these as live accuracy or latency benchmarks. Replace the placeholders below only with measured evidence.

| Metric | Before | After |
|---|---|---|
| Same unique reviewed questions | — | — |
| Verified correct | — | — |
| Verified answer accuracy | — | — |
| Weak matches | — | — |
| Actual taught count | — | — |
| Median response latency | — | — |

Keep the original and updated notebooks as separate files. Clear outputs; do not commit `.db`, `.env`, tokens or passwords. The milestone's 200+ taught requirement and 90% reviewed accuracy must be shown on the running integrated application.


## Mira conversation upgrade (M3-inspired)
The original authenticated Copilot endpoint now supports Mira identity, natural capability questions, general explanations with explicit local-knowledge labels, local-model draft assistance, short session-scoped general history, source follow-ups and context reset. Project facts use the mentor guide or the native taught/SQL/RAG pipeline. General model calls receive no automatic database or RAG records and use the existing GPU interface; no external API key or web access is introduced. In OFF mode common definitions still work; other general answers require a working model. Verified follow-up restatement preserves previous facts rather than freely rewriting them. User/role/scope-specific dialogue memory is temporary. Run `python m4_mira_tests.py` in the app directory after installing dependencies (isolated DB). Model-generation test doubles verify control flow, not Qwen answer quality. Existing baseline and question-review requirements remain unchanged.
