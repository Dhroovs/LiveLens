# Run the LiveLens workspace

Install Python 3.13 and Node 22. From the repo root, install the pinned Python environment with `python -m pip install -r requirements-phase4.txt` and install LiveLens with `python -m pip install --no-deps -e .`.

PowerShell from the root:

```powershell
Push-Location web
npm.cmd ci
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe scripts/phase5_serve.py
```

Bash from the root:

```bash
(cd web && npm ci && npm run build)
.venv/bin/python scripts/phase5_serve.py
```

Open **http://127.0.0.1:8085/** and select **Explore the demo**. The app uses local guest access on IPv4 loopback. It seeds 97 synthetic events across five topics. Overview and topic counts use distinct archived event IDs. The feed shows the most recent 20 events. Sentiment uses VADER on the first evidence chunk per event, and the topic rank is ordered by snapshot volume. Sources reflects coverage and does not change connector configuration.

Pass `--port 8088` when the default port is occupied. Use `--root PATH --existing-snapshot` to view an existing Phase 4 snapshot. The backend uses the configured local model when `LIVELENS_LOCAL_MODEL` or `LIVELENS_OLLAMA_MODEL` is present. The default response is extractive. Instructions for the CPU and MiniLM artifacts are in the [Phase 4 guide](phase-4.md).

## Demo walkthrough

1. Open the overview and switch themes. Compare the card totals and daily volume chart.
2. Select Clean energy and inspect the corresponding events. Open the event feed and sentiment pages.
3. Search for solar megawatts. Open Lens AI and ask about the solar facility. Read the cited titles and excerpts.
4. Generate the January 1–8, 2026 report. Open its JSON and trace its ID to the snapshot digest.
5. Check Sources and Pipeline. The green API health state applies to the request made by this workspace. The diagram describes processing stages.

Open two shells for browser tests. Keep the API running in the first shell. In `web`, run `npx playwright install chromium` and `npx playwright test`. On PowerShell use `npx.cmd`. Chromium screenshots are saved under `reports/phase5/`.

## Public recruiter replay

Set `VITE_STATIC_DEMO=1` for a separate production build, then export the synthetic fixture into its output folder. The static bundle uses the public fixture, local word matching, and a previously executed CPU response clearly marked as recorded. Arbitrary inference, backend writes and report generation require the engineering edition.

```powershell
Push-Location web
$env:VITE_STATIC_DEMO = '1'
npx.cmd vite build --outDir ../data/phase5-public --emptyOutDir
Remove-Item Env:VITE_STATIC_DEMO
Pop-Location
.\.venv\Scripts\python.exe scripts/phase5_export.py
```

```bash
(cd web && VITE_STATIC_DEMO=1 npx vite build --outDir ../data/phase5-public --emptyOutDir)
.venv/bin/python scripts/phase5_export.py
```

Cloudflare Pages Direct Upload can serve this folder as static assets. As of December 1, 2026, the free Pages plan supports 20,000 files per site and 25 MiB per asset. In an authorized Cloudflare account open **Workers & Pages → Create → Pages → Direct Upload**, select the static output, and verify the resulting HTTPS site on desktop and mobile. Publishing requires authorization for that account and destination. [Pages limits](https://developers.cloudflare.com/pages/platform/limits/)

The engineering services run independently of static hosting. Keep the local stack on loopback and use the prior phase guides for Kafka, Spark, PostgreSQL, Airflow and observability. Local guest access is intended for a single trusted workstation.
