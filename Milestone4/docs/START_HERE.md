# FreightQuote AI — start here (Mac)

This is a separate integrated release. Keep the old project and its data. If you taught answers in the old app, export them from Admin → Teach Copilot before stopping it. The new release uses its own named volumes; it does not silently copy the old database.

1. With Docker Desktop open, stop the old project (no volume deletion):
   ```bash
   cd ~/Downloads/FreightQuote_Milestone4_Docker
   docker compose down
   ```
2. Extract the new ZIP into Downloads. Open Terminal:
   ```bash
   cd ~/Downloads/FreightQuote_Integrated_Docker
   AI_MODE=OFF docker compose up -d --build
   ```
   OFF is intentional for the first Mac smoke test: no large language-model downloads, no CUDA errors. SQL, app guidance, taught answers and lexical RAG remain available. The initial build downloads Python dependencies.
3. Check the server:
   ```bash
   docker compose ps
   curl -fsS http://localhost:8000/api/health
   ```
   Open http://localhost:8000 in your browser. Local demonstration admin: `admin@infosys.com` / `Admin@123`. These are public demo credentials, not production credentials. The health check verifies the server and database, not all agents or optional models.
4. Open My Profile. Add, change, remove a photo; refresh and verify it persists. Test Mira with `What does Route AI do?`, `Explain that in easy words`, and `How many shipments are delivered?`. For an optional model, see README.md. Do not count OFF-mode responses as proof of GPU performance.
5. Stop safely with `docker compose down` (without `-v`). Restart with `AI_MODE=OFF docker compose up -d`. The named volumes preserve data.

If startup fails, run `docker compose logs --tail=80 freightquote`. Remove credentials and private data before sharing logs. Do not delete caches or volumes to troubleshoot.
