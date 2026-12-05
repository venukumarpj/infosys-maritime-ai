# Mira V4 — start here
Run all cells with a T4 GPU. Open the generated app, start a new chat, choose Auto and test the assistant. The 192-entry built-in manual is automatically available; do not import it as taught questions unless separately reviewed as genuine gaps. Chat memory stores up to 120 turns per authenticated chat and supplies relevant recent/older context to the local transformer. Older V3 chats have no V4 memory records. Export existing taught answers before restarting; allow Drive persistence for saved database and memory.

# Mira Conversation V3 — installation and verification

This release builds on Runtime Repair V2. The working GPU/NLLB implementation and dependency setup remain unchanged. Changes are confined to the Copilot dialogue layer, its server endpoint, a mode selector and chat controls, and a regression test. Do not install an older runtime repair over this notebook.

## Recommended: update existing running V2 session
1. Export your taught questions and back up important data first. Keep the Colab runtime connected. Do not delete model caches or `/content/app_data`.
2. Download `Mira_V3_Update_Existing.ipynb` and use its single update cell **in the existing Colab notebook/session** (copy the cell into the current notebook). The cell checks source hashes, backs up current source and replaces only the five listed files. If the originals differ, it stops before making changes; use the full notebook or merge manually with the team. It does not write to the database, restart the server or alter credentials.
3. Rerun the original notebook's **Start the app** launcher cell, followed by **Open the app** if needed. This restarts the server process and reloads cached models; it does not require a new Colab VM. The existing launcher uses a force-kill on the previous server; ensure your current work and data are backed up. If a previous worker remains alive, check your process list before proceeding. Do not expose logs containing credentials.
4. Hard refresh the browser. Select **Auto (recommended)** beside Answer language. General assistant is useful for open-domain tasks; actual freight/data questions still use the business pipeline. Choose Malayalam or Hindi in Answer language for those outputs.

## Alternative: complete standalone notebook
Use `FreightQuote_AI_M4_Mira_Conversation_V3.ipynb` on a T4 runtime. Before starting, back up your current application data and export taught answers; retain cached models when possible. Run cells in order. Wait for the model readiness checks to succeed before testing model-dependent tasks. The standalone notebook contains the entire professor-derived application, previous question/evaluation utilities and V2 loader.

## Actual changes
- Greeting, capability, emotional acknowledgement, clarification and source handling precede the freight intent engine.
- A session-scoped topic remembers capabilities, general discussion, or previous business answer. Follow-up prompts such as "in detail" use the active topic; failed turns no longer erase it. The general model gets up to five bounded general exchanges, never automatically supplied database records. Memory is in process and expires; a server restart does not restore general history.
- Explicit Auto, General assistant and Freight/data modes. Genuine app-specific/live-data questions retain native SQL, RAG, taught-answer and agent routing. General mode uses the existing local Qwen, not a paid API. Basic arithmetic uses a bounded AST evaluator, not arbitrary code execution. Common capabilities have native Malayalam and Hindi wording; other translated replies depend on NLLB.
- The application retains existing data, auth, agent and simulator code. No new GPU library changes. The mode selector is the only intentional visible Copilot feature change, aside from revised wording, response route labels and chat interaction fixes.

## Verification
From the app source directory, run separately (each creates an isolated test database):
```
python m4_mira_tests.py
python m4_conversation_regression.py
python m4_regression.py
python m4_tool_tests.py
python m4_capacity_test.py
```
See `validation/`. 49 distinct authenticated endpoint test cases passed (34 original plus 15 new; 18 shared tests rerun in both suites), 16 source tests and 12 utility tests. The capacity test imported, stored, exported and returned all 220 draft records. The new transcript regression runs the user's English, Malayalam and Hindi input variants. General model generation and translated output checks use test doubles where required; they do not prove Qwen or NLLB generation quality. Native capability wording is built in. No live Colab GPU or browser interaction test was performed here. No factual 90% accuracy claim is made; review the final question cohort and measure before/after in the deployed app. General answers do not have live internet access, and Qwen 1.5B/3B cannot match ChatGPT across all tasks.


# Earlier evaluation and project instructions
# FreightQuote AI | Milestone 4 — Member 3 Mira complete edition

**Start with `FreightQuote_AI_M4_Mira_Complete.ipynb`.** This is the professor's final notebook with targeted Member 3 improvements, not a new app. Open it in Google Colab, choose a T4 GPU if available, and run the normal cells. The final optional evaluation cell is disabled by default. Do not automatically teach draft candidates before capturing the original baseline.

## What is included

- `FreightQuote_AI_M4_Mira_Complete.ipynb`: complete standalone modified notebook, including evaluation utilities and candidate CSVs written to `/content/app`.
- `patch/`: five replacement professor Python modules (`copilot_pro.py`, `qa.py`, `rag.py`, `server.py`, `views_misc.py`) plus new `m4_policy.py` and `m4_dialogue.py`. GPU, Docker, authentication source, original frontend and core agents remain outside our patch. An additive `m4_taught_sources` table stores optional citation URLs; the original application database schema and existing taught data are retained.
- `member3_changes.diff`: exact unified diff from the mentor notebook's extracted source. If another member has changed a touched file, merge the changes instead of overwriting their work.
- `data/member3_55_review.csv`: our 55 draft questions, answers and keywords, with source-review fields. `data/team_reserve_165.csv`: optional unassigned reserve pool, NOT the other members' contributions. `data/candidate_bank_220.csv`: full draft pool matching all eleven topic quotas. `data/REFERENCE_REVIEW.md`: primary-source review pointers. Drafts are never marked approved automatically.
- `data/spot_checks_20.csv`: required mode/demo checklist; `data/quality_holdout.csv`: additional quality, typo, chart, follow-up, source and refusal cases (not extra taught questions). `data/FreightQuote_project_KB.txt`: a project-specific knowledge document based on the mentor explanation, not legal guidance.
- `tools/`: consolidation, resumable SSE evaluator, approved import/export, safe transfer, regression and authenticated endpoint tests. Copy these into the app folder for CLI usage. `m4_policy.py` must be beside the evaluation tool even when testing the professor's original app.
- `validation/`: actual local test logs, capacity report, code integrity manifest and draft-pool audit. These are not claimed as the live mentor evaluation.
- `MEMBER3_HANDOFF.md`: evidence checklist and concise README content for Member 4.

## The shortest safe sequence

1. Back up the team's database and KB; use a separate test snapshot for evaluation. Keep the same starting snapshot, knowledge corpus and mode in both runs. Preserve the professor's original Milestone 3 taught answers. Do not publish database files, credentials or private documents.
2. Collect each member's 55 questions using `data/team_questions_template.csv`. Replace any reserve questions with the team's actual contributions. Consolidate the actual four CSVs and review potential paraphrases. The topic minimums sum to 220; exact normalization alone cannot prove semantic distinctness.
3. Run the **unmodified professor's notebook first**. On a separate runtime with the same data, capture the original responses before teaching. Original API may omit a route; the evaluator conservatively infers it, and manual review of the full response determines pass/fail. Capture Admin → Copilot insights and original taught count.
4. Review baseline responses: already correct items are not genuine gaps; replace them with reserve/new questions and rerun baseline for the frozen final set. Review answers with reliable references. A correct unsupported-query refusal is a pass only when that is the expected behavior. Mark `approved=yes` only for stable, validated answers whose baseline response failed.
5. Start the Mira complete notebook. Import reviewed stable answers (not live numbers); use SQL intents/synonyms for dynamic gaps. Add the reviewed project KB after baseline. The app must preserve existing taught answers; if an incoming question is equivalent to an existing entry, update deliberately rather than count it twice.
6. Retest the identical frozen set; inspect every answer, citation and SQL result. Mark `review` pass/fail and use `review_notes` for evidence. Compare the results; at least 198 correct out of 220 is required for 90%. Do not call the target met if the cohort or accuracy review is incomplete.
7. Export actual `taught_questions.csv` through the Admin API/UI; verify actual count ≥200 (if stable entries are fewer, find additional genuine stable gaps). Run the same 20 questions in FULL/LITE/OFF after the other members integrate their changes. Gather screenshots of real outputs and send the evidence to Member 4.

## Commands (Colab or extracted application)

The notebook writes the tools and CSVs to `/content/app/`. The ZIP places them in `tools/` and `data/`; copy the required tools into the application directory or set `PYTHONPATH` appropriately. The baseline evaluator only needs `m4_evaluate.py`, `m4_policy.py`, `requests` and the CSV. All commands below assume the app listens on `http://127.0.0.1:8000` and your working directory is the app folder. In Colab prefix shell commands with `!`, or use the optional workflow cell (run only after the app starts). Passwords are entered interactively; never put them in the notebook or repository. For interrupted independent-question runs use `--resume` with exactly the same cohort, server and mode. Restart an interrupted conversation/spot-check run so context is preserved.

```bash
# Merge actual contributions and inspect duplicate-review report
python m4_merge_questions.py member1.csv member2.csv member3_55_review.csv member4.csv --output questions.csv --report merge_audit.json

# Before: run this against the professor's original app, then review before.csv
python m4_evaluate.py run --questions questions.csv --output before.csv --mode FULL --snapshot M4-baseline-A

# Option A: create an import CSV for Admin → Teach Copilot → Import CSV
python m4_evaluate.py prepare-import --questions questions.csv --baseline before.csv --output approved_teaching.csv

# Option B: dry-run then import reviewed answers directly via admin API
python m4_evaluate.py import-approved --questions questions.csv --baseline before.csv
python m4_evaluate.py import-approved --questions questions.csv --baseline before.csv --apply

# After: same questions, same declared mode and initial data snapshot, now with tuning
python m4_evaluate.py run --questions questions.csv --output after.csv --mode FULL --snapshot M4-baseline-A
# Review all rows in before.csv and after.csv before compare
python m4_evaluate.py compare --before before.csv --after after.csv --output metrics.json --tuning tuning_table.csv

# Actual taught export (removes admin email identity columns)
python m4_evaluate.py export-actual --output taught_questions.csv

# Run spot checks separately in each actual deployment mode
python m4_evaluate.py run --questions spot_checks_20.csv --output spots_full.csv --mode FULL --snapshot M4-mode-A
python m4_evaluate.py run --questions quality_holdout.csv --output holdout_full.csv --mode FULL --snapshot M4-mode-A
```

The evaluator writes an adjacent `.meta.json` with frozen cohort checksum, declared mode, initial snapshot label and actual model-state summary. It waits/retries on HTTP rate limits, saves atomically after each response and records routes, sources, SQL, timing and chart presence. `route_match` and `auto_status` are **heuristics**, not correctness. `compare` refuses mismatched question cohorts and, when available, differing mode/snapshot metadata; actual snapshot equivalence is your responsibility. The comparison produces topic breakdowns, verified accuracy when all rows are reviewed, changed failures, regressions and latency summaries. If a source citation or SQL value is wrong, mark fail even if the route looks correct. Keep `review_notes` and fill `change` in the tuning table with actual fixes. Runtime errors cannot be counted as correct.

### Knowledge transfer and Docker handoff

Use the actual taught export to restore stable answers in the integrated app via the existing Admin import. To move the reviewed **shared** project knowledge without shipping the complete database or private documents, use the optional local utility. Run these commands from the app directory with the intended `APP_KIND=Freight` and `APP_DATA_DIR` (or existing deployment data configuration). Stop the server/worker first or use an isolated copied snapshot. Restart afterward so the in-memory RAG caches reload. Review the content before transferring.

```bash
# Preview; --apply explicitly writes shared reviewed project KB
python m4_transfer.py project-kb --input FreightQuote_project_KB.txt
python m4_transfer.py project-kb --input FreightQuote_project_KB.txt --apply
# Export taught answers and only explicitly selected shared custom document(s)
python m4_transfer.py export --output member3_knowledge.json --include-title 'FreightQuote AI – mentor project overview'
# In the target environment, first preview; conflicts are skipped unless deliberately replaced
python m4_transfer.py import --input member3_knowledge.json
python m4_transfer.py import --input member3_knowledge.json --apply
```

The portable bundle excludes user identities, credentials, chat history, private owner documents and stored vectors. It uses a checksum to detect accidental changes, not an authentication signature. Do not import bundles from unknown or untrusted sources. Legacy taught entries containing live data must be reviewed before portable import; use SQL for those. Private knowledge can be exported/imported through the original owner-specific KB UI if authorized. Never share another user's private KB. Keep SQLite data in the named Docker data volume; do not use `docker compose down --volumes` when preserving training data.

## Verification and limitations

Executed on a local CPU in this environment: 16 source regression tests, 18 authenticated FastAPI endpoint tests, 12 additional tooling/safety tests; all passed. A separate isolated 220-draft capacity test stored, exported and returned all 220 exact taught replies through the real API. These tests initialize real SQLite tables and real authentication, but skip full startup, background agent cycles, GPU model downloads and external weather/Drive services. The 220 draft answers were intentionally tested for transport/storage, not verified as factual answers; no simulated database or taught export is included as real project evidence. Test logs show some Python resource warnings from inherited application database connections; the functional checks completed. No hosted Colab browser launch, FULL/LITE GPU generation, actual team baseline, 90% verified accuracy, or final Docker run is claimed. The earlier app includes legacy demo credentials and a launcher that prints an ingest key; use demo-only credentials, secure environment settings for deployment and clear notebook outputs before GitHub. No new actual tokens or passwords are packaged.

## Run isolated tests yourself

```bash
python m4_regression.py
python m4_http_tests.py
python m4_tool_tests.py
python m4_capacity_test.py
```

The test scripts use temporary directories and synthetic records, not your production database. Run them in the extracted app folder where `candidate_bank_220.csv` and `member3_55_candidates.csv` are available, or set `M4_BANK` and `M4_CANDIDATES` to the data paths. FastAPI TestClient needs httpx; this is a test dependency, not a change to Member 2's runtime. The full notebook contains all original app code and bundled frontend libraries; do not run test scripts by importing the server into the active production process.


## Mira conversation upgrade (M3-inspired)
The original authenticated Copilot endpoint now supports Mira identity, natural capability questions, general explanations with explicit local-knowledge labels, local-model draft assistance, short session-scoped general history, source follow-ups and context reset. Project facts use the mentor guide or the native taught/SQL/RAG pipeline. General model calls receive no automatic database or RAG records and use the existing GPU interface; no external API key or web access is introduced. In OFF mode common definitions still work; other general answers require a working model. Verified follow-up restatement preserves previous facts rather than freely rewriting them. User/role/scope-specific dialogue memory is temporary. Run `python m4_mira_tests.py` in the app directory after installing dependencies (isolated DB). Model-generation test doubles verify control flow, not Qwen answer quality. Existing baseline and question-review requirements remain unchanged.
