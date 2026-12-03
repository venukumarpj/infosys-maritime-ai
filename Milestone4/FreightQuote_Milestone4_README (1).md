# Milestone 4 — Docker, Question Feeding, Copilot Tuning and Release

This folder documents the Milestone 4 release requirements for FreightQuote AI. The Docker configuration and application source are maintained in the repository root; run all commands below from that root directory.

## Files and release checklist

Expected handover items:

- `Dockerfile`
- `docker-compose.yml`
- `docker-compose.gpu.yml`
- `docker-compose.cpu-lite.yml` (optional CPU GGUF build included in this release)
- `entrypoint.sh`
- `.env.example`
- `requirements.txt`
- `Milestone4/README.md` (this file)
- `Milestone4/taught_questions.csv` (export actual reviewed/approved answers here; not yet present)
- `Milestone4/screenshots/` (capture the real running application; checklist below)
- Final presentation `.pptx` and `.pdf` (not included in the supplied ZIP; add after team approval)

## Run commands

### OFF — recommended first run

**PowerShell:**

```powershell
$env:AI_MODE = "OFF"
docker compose up -d --build
docker compose ps
docker compose logs -f freightquote
```

**macOS/Linux:**

```bash
AI_MODE=OFF docker compose up -d --build
docker compose ps
docker compose logs -f freightquote
```

Open http://localhost:8000 and check Admin → System Check. OFF disables optional language/translation models; SQL, built-in app guidance, lexical retrieval and taught answers remain available.

### AUTO

```bash
docker compose up -d --build
```

AUTO selects according to the hardware/backend visible inside the container. Confirm the actual selected mode in System Check.

### GPU LITE (NVIDIA, supported Linux/WSL2)

```bash
AI_MODE=LITE docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

### GPU FULL (NVIDIA, approximately 12 GB+ VRAM)

```bash
AI_MODE=FULL docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

### CPU LITE (optional GGUF backend)

```bash
AI_MODE=LITE docker compose -f docker-compose.yml -f docker-compose.cpu-lite.yml up -d --build
```

CPU LITE may compile llama.cpp and requires adequate RAM, disk and build time. Verify the actual model load and inference before presenting it as working.

### Diagnostics and shutdown

```bash
docker compose ps
docker compose logs --tail=100 freightquote
docker stats --no-stream
docker compose exec freightquote python -m pip check
docker compose down
```

`docker compose down` preserves named volumes. `docker compose down --volumes` deletes persistent app data and the model cache.

## Model performance measurements

No real Docker model benchmark was included in the ZIP. Fill this table only after measuring on the actual demo computer. Record model load time separately from container startup; use `docker stats` for memory and the Copilot answer trace for response time/tokens per second.

| Mode | Hardware | Model load time (s) | Peak memory (GB) | Seconds per answer | Tokens/s | Evidence screenshot/log |
|---|---|---:|---:|---:|---:|---|
| FULL | To be recorded | Not measured | Not measured | Not measured | Not measured | To capture |
| LITE | To be recorded | Not measured | Not measured | Not measured | Not measured | To capture |
| OFF | CPU / models disabled | N/A | Not measured | Not measured | N/A | To capture |

## 220-question topic bank

`candidate_bank_220.csv` contains 220 draft question/answer candidates. The capacity test log reports 220 rows stored, exported and returned exactly in an isolated transport test. It does not mean those rows have passed factual review, were found unanswered in the live app, or are currently in the deployed Copilot. No final `taught_questions.csv` is included yet.

| Topic | Candidate questions | Required minimum |
|---|---:|---:|
| Incoterms | 25 | 25 |
| Customs and HS codes | 25 | 25 |
| Shipping documents | 20 | 20 |
| Container and cargo types | 20 | 20 |
| Freight rates and surcharges | 25 | 25 |
| Demurrage and detention | 15 | 15 |
| Ports and congestion | 20 | 20 |
| Weather and route risk | 20 | 20 |
| Marine insurance | 15 | 15 |
| Trade finance | 15 | 15 |
| App and KPI definitions | 20 | 20 |
| **Total** | **220** | **220** |

### Required teaching workflow

1. Run the candidate questions against the original/live app and save the baseline result.
2. Review each answer for correctness and provenance. `reference_to_review` is a starting resource, not proof of each answer.
3. Approve only stable, verified answers. Live rates, current congestion and changing shipment counts must remain SQL/live-data questions.
4. Import approved questions through Admin → Teach Copilot or the validated CLI workflow.
5. Retest the same cohort and export the actual deployed set to `Milestone4/taught_questions.csv`.
6. Confirm the UI counter and retain the export and evaluation reports as evidence.

Useful command help:

```bash
python m4_evaluate.py --help
python m4_evaluate.py run --help
python m4_evaluate.py compare --help
python m4_evaluate.py prepare-import --help
python m4_evaluate.py import-approved --help
python m4_evaluate.py export-actual --help
python m4_merge_questions.py --help
```

## Answer rate before and after tuning

The checked-in app guide contains 192 Q&A rows; the review-marked FAQ file contains 457 rows; and `candidate_bank_220.csv` contains 220 draft question candidates. A legacy 60-row M3 taught-question file is stored under `reference/m3/` but is not auto-imported. These row counts are not an indexed chunk count or proof of currently active taught answers. The supplied release does not contain valid baseline/after answer-rate results. Do not replace these fields with the 220-row capacity-test result.

| Run | Questions | Answer rate | Weak matches | Status |
|---|---:|---:|---:|---|
| Before tuning | 220 target cohort | Not measured | Not measured | Run against baseline app |
| After tuning | Same cohort | Not measured | Not measured | Run after approved teaching and fixes |
| Assignment target | 200+ | At least 90% | Report actual count | Must be demonstrated in Copilot Insights |

## Tuning record

| Question / topic | What went wrong | Change made | Result |
|---|---|---|---|
| Add actual failed question | Record observed failure | Record code/intent/keyword/source/teaching change | Record retest result |

The current source contains SQL/live-data routing safeguards, knowledge/taught-answer paths, import/export validation, citation checks and unknown-answer handling. Populate this table with specific failures observed in the live baseline; do not invent sample failures or claim an unmeasured improvement.

## Screenshot placeholders and captions

Save the actual screenshots in `Milestone4/screenshots/` (PNG or JPG). The entries below are **image placeholders**: add the matching image file at the listed path and the image will appear in this README. Capture the real application; do not use mockups. Remove passwords, tokens, personal data and other secrets before saving.

| Screenshot placeholder | Caption / evidence to capture |
|---|---|
| ![Login](screenshots/01-login.png) | `01-login.png` — Login page |
| ![Register](screenshots/02-register.png) | `02-register.png` — Registration page |
| ![Profile](screenshots/03-profile.png) | `03-profile.png` — User profile page |
| ![403 refused action](screenshots/04-forbidden-403.png) | `04-forbidden-403.png` — Restricted action refused with HTTP 403 |
| ![Home dashboard](screenshots/05-home-dashboard.png) | `05-home-dashboard.png` — Home dashboard |
| ![Quote desk](screenshots/06-quote-desk.png) | `06-quote-desk.png` — Quote desk page |
| ![Route](screenshots/07-route.png) | `07-route.png` — Route page |
| ![Pricing](screenshots/08-pricing.png) | `08-pricing.png` — Pricing page |
| ![Weather](screenshots/09-weather.png) | `09-weather.png` — Weather page |
| ![Customs](screenshots/10-customs.png) | `10-customs.png` — Customs page |
| ![Carriers](screenshots/11-carriers.png) | `11-carriers.png` — Carriers page |
| ![Live track](screenshots/12-live-track.png) | `12-live-track.png` — Live track page |
| ![Data feeder](screenshots/13-data-feeder.png) | `13-data-feeder.png` — Data Feeder page |
| ![Route agent run](screenshots/14-route-agent-run.png) | `14-route-agent-run.png` — Route agent execution and result |
| ![Route simulator](screenshots/15-route-simulator.png) | `15-route-simulator.png` — Route agent Simulator tab |
| ![Weather agent run](screenshots/16-weather-agent-run.png) | `16-weather-agent-run.png` — Weather agent execution and result |
| ![Weather simulator](screenshots/17-weather-simulator.png) | `17-weather-simulator.png` — Weather agent Simulator tab |
| ![Pricing agent run](screenshots/18-pricing-agent-run.png) | `18-pricing-agent-run.png` — Pricing agent execution and result |
| ![Pricing simulator](screenshots/19-pricing-simulator.png) | `19-pricing-simulator.png` — Pricing agent Simulator tab |
| ![Customs agent run](screenshots/20-customs-agent-run.png) | `20-customs-agent-run.png` — Customs agent execution and result |
| ![Customs simulator](screenshots/21-customs-simulator.png) | `21-customs-simulator.png` — Customs agent Simulator tab |
| ![Margin agent run](screenshots/22-margin-agent-run.png) | `22-margin-agent-run.png` — Margin agent execution and result |
| ![Margin simulator](screenshots/23-margin-simulator.png) | `23-margin-simulator.png` — Margin agent Simulator tab |
| ![Document agent run](screenshots/24-document-agent-run.png) | `24-document-agent-run.png` — Document agent execution and result |
| ![Document simulator](screenshots/25-document-simulator.png) | `25-document-simulator.png` — Document agent Simulator tab |
| ![Alert agent run](screenshots/26-alert-agent-run.png) | `26-alert-agent-run.png` — Alert agent execution and result |
| ![Alert simulator](screenshots/27-alert-simulator.png) | `27-alert-simulator.png` — Alert agent Simulator tab |
| ![Actions](screenshots/28-actions.png) | `28-actions.png` — Actions page / executed actions |
| ![Approvals](screenshots/29-approvals.png) | `29-approvals.png` — Approval queue and decision workflow |
| ![Audit log](screenshots/30-audit-log.png) | `30-audit-log.png` — Audit log |
| ![Admin dashboard](screenshots/31-admin-dashboard.png) | `31-admin-dashboard.png` — Admin dashboard |
| ![System check](screenshots/32-system-check.png) | `32-system-check.png` — System Check showing selected mode, device and model status |
| ![Roles and access](screenshots/33-roles-access.png) | `33-roles-access.png` — Roles, permissions and access controls |
| ![Teach Copilot](screenshots/34-teach-copilot-200.png) | `34-teach-copilot-200.png` — Teach Copilot showing the verified 200 / 200 (or higher) count |
| ![Copilot insights](screenshots/35-copilot-insights.png) | `35-copilot-insights.png` — Copilot Insights with measured before/after answer rate and weak matches |
| ![Copilot SQL chart](screenshots/36-copilot-sql-chart.png) | `36-copilot-sql-chart.png` — SQL-grounded answer with chart |
| ![Copilot sources](screenshots/37-copilot-sources.png) | `37-copilot-sources.png` — Knowledge/RAG answer with its sources |
| ![Copilot taught answer](screenshots/38-copilot-taught-answer.png) | `38-copilot-taught-answer.png` — Answer returned from an approved taught question |
| ![Copilot unknown](screenshots/39-copilot-unknown.png) | `39-copilot-unknown.png` — “I do not know” response when evidence is insufficient |
| ![Copilot translation](screenshots/40-copilot-translated-question.png) | `40-copilot-translated-question.png` — Translated question and response in a supported mode |
| ![Knowledge base](screenshots/41-knowledge-base.png) | `41-knowledge-base.png` — Knowledge base documents and indexed chunks |
| ![Docker compose ps](screenshots/42-docker-compose-ps.png) | `42-docker-compose-ps.png` — `docker compose ps` showing service state |
| ![Docker images](screenshots/43-docker-images.png) | `43-docker-images.png` — `docker images` showing built project images |
| ![Docker stats](screenshots/44-docker-stats.png) | `44-docker-stats.png` — `docker stats` showing CPU and memory use |
| ![Docker FULL](screenshots/45-docker-full.png) | `45-docker-full.png` — FULL mode System Check and active model/device |
| ![Docker LITE](screenshots/46-docker-lite.png) | `46-docker-lite.png` — LITE mode System Check and active model/device |
| ![Docker OFF](screenshots/47-docker-off.png) | `47-docker-off.png` — OFF mode System Check confirming models are disabled and SQL/RAG/taught answers remain available |
| ![GitHub repository](screenshots/48-github-repository.png) | `48-github-repository.png` — GitHub repository showing final folder structure and committed files |
| ![Final slides](screenshots/49-final-slides.png) | `49-final-slides.png` — Final 8-slide presentation (PPTX/PDF) |

### What each screenshot demonstrates (README / viva explanation)

Use this section as the caption explanation when presenting the evidence. The **What to capture** column tells the team what must be visible; the **How to explain it** column provides a short, presentation-ready explanation. Describe only behaviour that is actually implemented and visible in the submitted build.

| Screenshot | What to capture | How to explain it during evaluation |
|---|---|---|
| **01 – Login** | Show the login form and a successful sign-in flow without exposing the password. | This screen demonstrates the authentication entry point. A registered user enters credentials and is granted access after they are validated. |
| **02 – Register** | Show the registration fields and, if possible, the successful account-created confirmation. | This screen demonstrates how a new user account is created and entered into the application. |
| **03 – Profile** | Show the signed-in profile page; hide email addresses or other personal details where necessary. | This screen confirms that the application provides a profile view for the currently authenticated user. |
| **04 – Forbidden (403)** | Show a real restricted action attempted by an account without the required permission and the resulting 403 response. | This demonstrates authorization enforcement: the server refuses an operation when the current user does not have the required role or permission. |
| **05 – Home dashboard** | Show the main dashboard, navigation and visible summary cards or status information. | This is the application's landing page and provides a central starting point for accessing FreightQuote AI modules. |
| **06 – Quote desk** | Show the quote form or quote list with sample, non-sensitive shipment details. | The Quote Desk is the workspace for entering or reviewing freight quotation information and related shipment details. |
| **07 – Route** | Show the route page with origin, destination and any displayed route result or map. | The Route module presents route-related information that can support shipment planning and comparison. |
| **08 – Pricing** | Show the pricing interface and a sample result or pricing breakdown. | The Pricing module displays freight-cost information used to review or estimate shipment pricing. |
| **09 – Weather** | Show the weather page with the location and weather information displayed by the application. | The Weather module surfaces weather conditions that may need to be considered when reviewing shipping routes and schedules. |
| **10 – Customs** | Show the customs page, search or form and a representative customs result. | The Customs module provides access to customs-related information used during freight and international trade workflows. |
| **11 – Carriers** | Show the carrier list or carrier details. | The Carriers module lets users view carrier-related information relevant to arranging freight movement. |
| **12 – Live track** | Show a shipment identifier with its current tracking status, masking private identifiers. | The Live Track module presents shipment progress or tracking information available to the application. |
| **13 – Data Feeder** | Show the data input/import interface and its status or validation result. | The Data Feeder provides the application's data-ingestion workflow for supplying or refreshing operational information. |
| **14 – Route agent run** | Show the route agent input, run action and generated output. | This demonstrates the Route Agent processing route-related input and returning its result. Explain the input used and point out the actual output shown. |
| **15 – Route simulator** | Show the Route Agent Simulator tab, its scenario inputs and any simulation output. | The Simulator tab allows a user to test a route scenario and inspect the resulting simulation. Describe only controls and outputs that are visible. |
| **16 – Weather agent run** | Show the weather agent input, execution and returned result. | This demonstrates the Weather Agent handling weather-related input and returning the information or analysis supported by the application. |
| **17 – Weather simulator** | Show the Weather Simulator tab and a completed sample scenario, if available. | This demonstrates how a weather scenario can be tested in the simulator and how its displayed result can be reviewed. |
| **18 – Pricing agent run** | Show the pricing agent input and the returned price-related result. | This demonstrates the Pricing Agent processing freight pricing inputs and producing the pricing output shown on screen. |
| **19 – Pricing simulator** | Show the Pricing Simulator tab, input fields and simulation result. | This shows the simulator workflow for testing pricing scenarios and reviewing the resulting estimate or analysis. |
| **20 – Customs agent run** | Show the customs agent query/input and its response. | This demonstrates the Customs Agent responding to a customs-related request using the information available to the application. |
| **21 – Customs simulator** | Show the Customs Simulator tab and the scenario or test result. | This shows how a customs-related scenario can be entered and tested through the simulator. |
| **22 – Margin agent run** | Show the margin agent input and the margin or profitability output. | This demonstrates the Margin Agent processing the available cost and revenue inputs and presenting the margin-related result. |
| **23 – Margin simulator** | Show the Margin Simulator tab and its scenario controls/results. | This demonstrates scenario testing for margin-related values. Explain the inputs and the result actually displayed. |
| **24 – Document agent run** | Show a document-related request and the agent's output or status. | This demonstrates the Document Agent supporting a shipping-document workflow, such as reviewing or preparing document-related information as implemented. |
| **25 – Document simulator** | Show the Document Simulator tab and any sample document scenario. | This shows the simulator interface for testing a document-related workflow. |
| **26 – Alert agent run** | Show the alert input/event and the generated alert or response. | This demonstrates the Alert Agent processing an event or condition and displaying the alert result supported by the application. |
| **27 – Alert simulator** | Show the Alert Simulator tab and a sample alert scenario. | This demonstrates how an alert scenario can be tested and how its resulting status is displayed. |
| **28 – Actions** | Show the actions list and an executed action with its status, avoiding sensitive data. | This page records or exposes operational actions available in the application. Point out the action selected and its displayed outcome. |
| **29 – Approvals** | Show an approval request, its pending/approved/rejected state and the decision controls where appropriate. | This demonstrates the approval workflow for operations that require review or authorization before completion. |
| **30 – Audit log** | Show timestamped activity records and relevant actor/action/status fields, with personal data masked. | The audit log provides traceability by recording application activities so that users can review what happened and its recorded status. |
| **31 – Admin dashboard** | Show the administrative overview and available management sections. | This is the administrative workspace for monitoring and managing the application features available to an administrator. |
| **32 – System Check** | Show selected AI mode, detected device/hardware, model state and service checks. | System Check helps verify the runtime configuration and whether the expected services, hardware and model components are available. |
| **33 – Roles and access** | Show role names and permission/access settings without exposing user secrets. | This demonstrates role-based access management and how permissions determine which application operations users can access. |
| **34 – Teach Copilot** | Show the actual teaching interface and verified imported/approved question count. | This demonstrates how reviewed question-and-answer pairs are added to the Copilot's taught knowledge. Display 200/200 only when the live application confirms that count; otherwise show the actual count. |
| **35 – Copilot insights** | Show the available answer-rate, unknown/weak-match or usage metrics and their date/filter context. | Copilot Insights helps evaluate the assistant's responses and identify topics or questions that need further tuning. Quote only measured values visible in the dashboard. |
| **36 – Copilot SQL answer with chart** | Ask a database-backed question and show the answer, chart and relevant labels. | This demonstrates the Copilot interpreting a live-data question, retrieving the relevant database information and presenting the result as a chart. Use a question supported by the current database. |
| **37 – Copilot answer with sources** | Ask a knowledge-base question and show the answer with its source references. | This demonstrates retrieval-grounded answering: the Copilot responds using relevant knowledge-base content and displays the supporting sources. |
| **38 – Copilot taught answer** | Ask a question that exactly or clearly matches an approved taught entry and show the response. | This demonstrates the taught-answer path, where the Copilot uses a reviewed question-and-answer entry that has been added to its teaching data. |
| **39 – Copilot “I do not know”** | Ask a question outside the available knowledge and show the uncertainty/unknown response. | This demonstrates safe fallback behaviour: when supporting information is insufficient, the Copilot indicates that it cannot provide a reliable answer instead of inventing one. |
| **40 – Copilot translated question** | Show the original question, supported translation or translated response, and the selected language if visible. | This demonstrates the application's language-processing or translation capability for the supported language and mode shown in the screenshot. |
| **41 – Knowledge base** | Show document names/status and the associated indexed chunks or chunk count, if the interface provides them. | The Knowledge Base organizes source documents and their processed text chunks so relevant passages can be retrieved when the Copilot answers a question. |
| **42 – docker compose ps** | Show the terminal command and complete output with service names, state and health status. | This command verifies which Compose services are running and whether their containers report a healthy or expected state. |
| **43 – docker images** | Show the command and the project image names, tags and sizes. | This output confirms which Docker images have been built or are available locally for the project. |
| **44 – docker stats** | Show the command and live CPU, memory, network and block-I/O statistics for project containers. | Docker Stats provides a runtime view of container resource consumption. Explain the values visible at the moment of capture; they may change while the application runs. |
| **45 – FULL mode System Check** | Start the application in FULL mode and show the actual selected mode, model/device status and checks. | This demonstrates the FULL configuration on the tested machine. State which model and hardware are actually detected; do not claim GPU/model availability unless the screen confirms it. |
| **46 – LITE mode System Check** | Start the application in LITE mode and show the actual selected mode, model/device status and checks. | This demonstrates the LITE configuration and its observed resource/model selection. Compare it with FULL only using measured evidence. |
| **47 – OFF mode System Check** | Start the application in OFF mode and show that optional model components are disabled and remaining services are reported accurately. | This demonstrates the OFF configuration. Explain which AI model components are disabled and which non-model application features remain available according to the actual System Check. |
| **48 – GitHub repository** | Show the repository name, branch, project folder structure and committed README/Docker files. Do not show tokens or private settings. | This provides evidence that the source code and project documentation are organized in the GitHub repository and ready for review. |
| **49 – Final slides** | Show the final presentation title slide or slide overview, with the PPTX/PDF files present in the repository or submission folder. | This provides evidence of the final project presentation. Briefly connect the slides to the problem, solution, architecture, implementation, testing and team contributions. |

**Presentation tip:** For every screenshot, explain (1) the feature purpose, (2) the input or action performed, (3) the visible output, and (4) why the feature is useful in the FreightQuote workflow. Screenshots are evidence of the state captured; they do not by themselves prove performance, accuracy or successful deployment beyond what is visible.

**Capture checklist:** include one screenshot for every listed item. For each agent, capture both its run/result and its Simulator tab. For Docker, capture the commands and System Check for all three modes. Keep original full-resolution captures; crop only irrelevant desktop areas, not evidence or status details.

## Problems and fixes

- **Model resource constraints:** OFF/LITE/FULL mode paths and optional model loading are provided; test each mode on the actual hardware.
- **Different CPU/GPU runtimes:** Separate NVIDIA and CPU GGUF Compose overrides are included; compatibility is not yet proven by a Docker build in this packaging environment.
- **Persistent state:** named volumes preserve SQLite application data and model downloads across container recreation.
- **Live data vs static answers:** live operational questions are routed to SQL; static teaching should be restricted to stable, reviewed definitions.
- **Question quality:** the candidate bank is separated from the actual taught export until baseline and source review are complete.
- **Evaluation evidence gaps:** benchmark, answer-rate and screenshot placeholders remain explicit until captured from the deployed app.

## Package and release notes

See the root [`requirements.txt`](../requirements.txt) for the dependency list and the root [README](../README.md) for package purposes, architecture, roles, team and mentor placeholders, future work, security and licence notes.

**Before pushing:** verify no `.env`, credentials, tokens, passwords, `.db`/`.db-*` files, model caches or private notebook outputs are staged. Add the final presentation and real screenshot evidence when available. Docker build/runtime and actual model performance must be checked before evaluation.

## Team members and Milestone 4 task distribution

The following member-to-role mapping follows the order confirmed by the team:

| Member | Assigned responsibility | Milestone 4 contribution |
|---|---|---|
| **Gudavalli Baby Sadguru Bhavana** | **Member 1 — Docker & Application Deployment** | Convert the final application into a Docker-compatible project; create the Dockerfile, Docker Compose files and `.dockerignore`; prepare `requirements.txt` and `.env.example`; configure database persistence, volumes, ports and health checks; resolve dependency and deployment errors; test the application in Docker; and collect deployment screenshots. |
| **Tirth Tusharkumar Thakkar** | **Member 2 — CPU/GPU Optimization & AI Modes** | Implement hardware detection and FULL, LITE and OFF modes; configure CPU/GPU quantization; optimize Qwen and NLLB model loading; implement mode fallback; resolve memory/model compatibility issues; benchmark load time, memory and response speed; and collect performance evidence. |
| **Aparna Pulimoottil Jaykumar** | **Member 3 — AI Copilot Tuning & Knowledge Base** | Consolidate member question contributions; measure baseline answer rate and identify weak responses; import questions and expand the knowledge base; improve intents, synonyms and answer accuracy; ground live-data answers in the database; improve citations and response formatting; retest the question set; target at least 90% answer accuracy; and export `taught_questions.csv` with before/after results. |
| **Venu Kumar P J** | **Member 4 — Presentation, README & Submission** | Create the 8-slide PowerPoint and PDF; prepare this Milestone 4 README and update the Overall README; collect and organize screenshots; document team contributions and technical details; coordinate the backup demo video; and verify the GitHub folder structure and final submission. |

### Shared responsibilities of all four members

- Each member contributes **55 unique unanswered questions**, with suitable answers and keywords, for a team target of **220 questions**. Rephrased duplicates should not be counted as unique questions.
- Participate in Docker setup, deployment and testing.
- Test the application and AI Copilot functionality.
- Provide screenshots and technical details of individual contributions.
- Participate in final integration, debugging and the demonstration.
- Understand the complete project and be prepared to explain it during evaluation.

The role allocation records responsibility, not proof that a task has passed testing. Actual completion, benchmark values, question-import counts and answer-rate results must be supported by the corresponding project evidence and evaluation outputs.
