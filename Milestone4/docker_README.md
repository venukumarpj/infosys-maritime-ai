# FreightQuote AI — integrated Docker release

Milestone 3 notebook and Milestone 4 Docker package integration. See [START_HERE.md](START_HERE.md) for first launch and [INTEGRATION_NOTES.md](INTEGRATION_NOTES.md) for the scope and validation boundaries.

## Running the application

Docker Desktop with Compose v2 or later; Linux containers. The main image is CPU-compatible, non-root, with persistent SQLite and model-cache named volumes. The web port is bound to localhost. The app is a demonstration with synthetic operational data, not a live production shipping platform.

| Mode | Purpose | Launch (Mac/Linux shell) |
|---|---|---|
| OFF | Reliable first smoke test without model downloads | `AI_MODE=OFF docker compose up -d --build` |
| AUTO | Select according to visible NVIDIA VRAM, RAM and installed backend | `docker compose up -d --build` |
| CPU LITE | Optional 4-bit GGUF model; requires around 16 GiB visible RAM and sufficient disk | `AI_MODE=LITE docker compose -f docker-compose.yml -f docker-compose.cpu-lite.yml up -d --build` |
| GPU LITE | NVIDIA CUDA Linux/WSL2 with compatible GPU, 4 GiB or more | `AI_MODE=LITE docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build` |
| GPU FULL | NVIDIA CUDA Linux/WSL2, 12 GiB or more | `AI_MODE=FULL docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build` |

Use the matching Compose file combination for status, restart and shutdown. Do not run two releases with the same container name/port. On Windows PowerShell, set `$env:AI_MODE="OFF"` (or LITE/FULL) before the corresponding `docker compose` command; Bash-style variable prefixes do not work in PowerShell. NVIDIA GPU deployments require compatible drivers and container GPU support. Docker on Apple Silicon does not expose CUDA. AUTO uses OFF on a CPU-only base image without a configured CPU backend. CPU LITE's optional GGUF build compiles llama.cpp; its real build and inference still need verification on your hardware. CPU LITE uses [Qwen2.5-3B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/main/qwen2.5-3b-instruct-q4_k_m.gguf). Model downloads require internet access. CPU_BACKEND=torch is an optional small FP32 fallback, not equivalent to Q4. GPU LITE uses NF4; FULL attempts 16-bit loading; fallbacks and actual state are displayed. ENABLE_NLLB=1 can enable translation in LITE but increases memory use. OFF disables optional models; built-in language handling is limited.

For private local demonstration only, default seeded admin is admin@infosys.com / Admin@123. For non-demo setup use DEMO_MODE=0 and a private ADMIN_PASSWORD via local environment or `.env` (see `.env.example`); never commit `.env`, credentials, SQLite databases or model caches. This is not a production security audit. Do not expose the demo to public networks.

## Validation and diagnostics

`docker compose ps`, `docker compose logs --tail=80 freightquote`, `docker stats --no-stream`. To check hardware from inside the container:

```bash
docker compose exec freightquote python -c "import torch; print('CUDA:',torch.cuda.is_available()); print('GPU:',torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
docker compose exec freightquote python -m pip check
```

In the Docker container, run isolated test scripts separately:

```bash
docker compose exec freightquote python integration_tests.py
docker compose exec freightquote python mira_v4_tests.py
docker compose exec freightquote python m4_regression.py
docker compose exec freightquote python m4_tool_tests.py
docker compose exec freightquote python m4_capacity_test.py
```

Local test logs are in `validation/`: 46 Mira API cases, 16 source regression cases, 12 utilities, 9 integration cases; 220/220 draft import/export and exact-answer transport checks. These ran with local Python 3.13 and CPU fixture, not the Docker target Python 3.11 or real CUDA/GGUF inference. Model-dependent responses are mocked in regression tests. The Docker image has not been built here; full dependency and hardware compatibility must be checked on actual deployment. Most direct dependencies are pinned; resolved transitive packages and torch version can vary. Record `python -m pip freeze` from a verified deployment for reproducibility.

## Knowledge and evaluation

Mira V4 is the active assistant. Built-in app manual (192 entries), SQL, lexical retrieval, user-scoped context, admin teaching and source citations work independently of the LLM. `candidate_bank_220.csv` and `knowledge/customer_faq_REVIEW_BEFORE_IMPORT.csv` (457 entries) are candidate material, not validated taught exports. Do not import both blindly or claim factual accuracy from an exact retrieval test. Consolidate the four members' reviewed questions, measure baseline before teaching, import approved static answers, retest the same cohort and record manual correctness. Use `m4_merge_questions.py --help`, `m4_evaluate.py --help`, `m4_transfer.py --help` for actual command syntax. Never teach static answers for live database quantities. Export actual taught answers via Admin. Optional additional RAG corpus exports may be placed under `knowledge/rag_import/`; the separate M3 external corpus export was not supplied. See `REFERENCE_REVIEW.md` for source review guidance. Use the same 20 questions for the mode comparisons. No genuine 90% accuracy or 200+ taught deployment claim is made by this package.

## Screenshot checklist (capture on the actual running deployment)

1. Docker and Compose versions; new successful build; container health; docker stats.
2. White login page, dashboard, My Profile before/after photo upload (use a non-private demo image), profile update after refresh.
3. Route/quote simulator showing uncertainty intervals, Digital Twin.
4. System Check with actual hardware, mode and model status; CPU and NVIDIA test results from appropriate machines.
5. Mira live SQL/chart, citations, conversational follow-up, taught answer, per-answer CSV, feedback, safe unknown response and translation when supported.
6. Baseline and after-review evaluation metrics, real taught count and export. Keep secrets and personal details out of screenshots and GitHub.

### Personal workspace appearance
Open **My Profile → Appearance** to upload a still JPEG, PNG or WebP (up to 5 MB) or reset to the default maritime wallpaper. The same wallpaper is used throughout signed-in content pages. Login artwork and profile cover are independent. The background and cover are stored by account in the persistent SQLite database; they are not global settings. Images are validated and normalized to JPEG on upload. Content panels stay white for readability. Keep the Docker project name and named volumes when updating.
