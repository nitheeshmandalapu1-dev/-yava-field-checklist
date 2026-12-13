# Rip
Risk Intelligence platform

## Field checklist screens (Stint 1)

> Team-repo port still pending: this copy's engine is older than
> `Ranadeep0802/Rip` current main (106 tests there, approved fixes,
> confidence, and its own `score_payload` signature to confirm). Bringing
> these screens into the team repo as a PR on current main needs repo
> access; until then the corrected all-3s golden here is TRS 40.0,
> Moderate, ELV 984,305.39, driver Physical — not the team repo's
> ELV 1,228,703.18 / driver "Tie".

Phone-first screens an assessor uses on site: asset list, asset setup,
domains, one check per screen, and summary. Built with FastAPI, Jinja and
HTMX; every check comes from `config/checklist_v1.yaml` (107 checks,
3 domains, 18 parameters) — nothing is hard-coded in the templates.

### Run it

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Then open <http://localhost:8000/field> (in Codespaces, open the forwarded
port 8000 preview and add `/field`). `POST /score` and `/docs` work as before.

### App UI + Backend API showcase (v2)

The screens are a phone app: sticky YAVA RIP app bar, bottom navigation
(Assets · Domains · Check · Summary · API), cards, domain colours
(physical/cyber/operational), progress bars/rings, a TRS/grade hero card,
0–5 rating pills and evidence-tag chips. Inline CSS only, system fonts,
no external images; every page is well under 200 KB.

**Backend API tab (`GET /field/api`)** — for showing Prashanth the API
behind the screens: live status, `POST /score` / `GET /health` /
`GET /docs` / `GET /openapi.json` endpoints, the v1.2 contract summary,
evidence tag rule, Facility Alpha example request, the all-3s golden
response in corrected mode (TRS 40.0, Moderate, ELV 984,305.39 in this
copy), 422 error format, and — for the current
assessment — live completeness, TRS/grade and a copyable curl payload.
API status cards also link from the asset list and summary screens.

### Demo to Prashanth in 2 minutes

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

1. Open `/field`, create **Facility Alpha** (setup defaults match the
   workbook), open a check.
2. Rate it 3, pick an evidence tag, add a note — show **Saved + live TRS**
   updating without a reload.
3. Tap the **API** tab: live status, this asset's completeness/TRS, and
   the copyable curl payload.
4. Open `/docs`, expand `POST /score`, **Try it out** with
   `config/example_request_alpha.json` — TRS 40.0, Moderate.
5. Back in the app, Summary shows the same score the API returns.

### Test it

```bash
python -m pytest -q
```

### How it works

- **Save on every change.** Rating, evidence tag, client claim and note save
  via HTMX as they change, showing Saved + live TRS/grade. Without
  JavaScript/HTMX the same forms submit normally (progressive enhancement).
- **Resume.** Assessments are stored server-side as JSON under `data/`
  (gitignored; set `FIELD_DATA_DIR` to move it). The assessment id is in the
  URL and a cookie, so closing and reopening the browser resumes at the
  last check. Photos live under `data/photos/<assessment>/<check>/`.
- **Live score.** The screens call `app.scoring_service.score_payload()`
  with `mode="corrected"` — the same code path as `POST /score` — and read
  its nested `summary`/`domains`/`financials`/`guidance`/`completeness`/
  `evidence` result, rather than calling `rip_engine` directly or
  HTTP-looping into this app. Only complete evidence answers are sent
  (Missing-tag answers included); incomplete saved answers are flagged and
  treated as unrated. In this copy corrected mode's default fixes are
  B1/B2/B4 and unrated checks still count as 0 until rated (the screens
  warn about this). An untouched assessment (0 rated) shows **Not started**
  instead of TRS 100 · Critical. The summary prominently shows ELV and
  required conditions, plus confidence when `score_payload()` provides it
  (this copy's engine does not build confidence yet, so none is shown).
- **Photos** are shrunk on the phone before upload (canvas, max 1280px,
  JPEG ~0.8); thumbnails and delete are on the check screen. Serving and
  deleting only accept plain filenames (no `/`, `\` or `..`) and the
  resolved path must stay inside the photo directory.
- Pages are mobile-first with ≥44px tap targets and small inline CSS, and
  each HTML page is well under 200 KB. HTMX loads from a CDN with `defer`.

### Structure

```
app/main.py            FastAPI app (/, /health, /score, /field)
app/scoring_service.py score_payload() — shared by POST /score and screens
app/score.py           POST /score wrapper around score_payload()
app/field.py           field screens + JSON store
app/templates/field/   Jinja templates (incl. api.html Backend API showcase)
rip_engine/            scoring engine (unchanged)
config/                checklist, facility, example requests, datasets
docs/                  score_api.md, workbook_map.md, field_report.md
tests/                 engine/API tests + test_field.py
data/                  runtime assessments/photos (gitignored, not in git)
```

### TODO: login / database (Ranadeep)

There is no login or database yet, and the `/field` routes (including
photo serving) are open for the demo — they must go behind Ranadeep's
access control before real data is entered. Replace the JSON store functions in
`app/field.py` (`create/load/save/list_assessment`, photo paths) with the
real database and tie assessments to the logged-in user; the screens and
scoring do not need to change. `docker-compose.yml` reads
`DATABASE_URL` / `POSTGRES_PASSWORD` from the environment — never commit
real values; if a compose file with real credentials was shared anywhere,
rotate that password.

### Slow-3G phone test

1. Run the app and open `/field` on the phone (same Wi-Fi or Codespaces
   forwarded port).
2. In Chrome DevTools (or the phone browser's network tools) set throttling
   to **Slow 3G**, or test on a genuinely weak signal.
3. Create an asset, open a check, change the rating/tag/note and confirm
   Saved + TRS update; add a photo and confirm the upload is small.
4. Close the browser, reopen `/field`, and confirm you resume at the
   same check with answers intact.
5. Repeat on a second phone/browser.

### Screen recording

See the checklist in `docs/field_report.md` (a recording has not been made
yet). That file also holds a short Friday report draft: done / not done /
help needed / AI use.

### GitHub: push carefully (confidentiality)

This project brief is **internal/confidential**. Do **not** push it to a
public repository (including a personal public repo) without explicit
approval from the team. Push only to the team's private repo / PR branch
(`Ranadeep0802/Rip`, PR #7), copying selectively so teammates' newer work
is not reverted: `app/field.py`, `app/templates/field/` (8 templates),
`app/main.py`, `tests/test_field.py`, `docs/field_report.md`, `README.md`,
`requirements.txt`, `.gitignore`, and `docker-compose.yml` only if you want
the env-placeholder version. Suggested branch: the existing PR #7 branch;
commit: `feat(field): beautiful phone app UI + Backend API showcase at /field/api`.
Never commit `data/`, `.env`, photos, or real credentials.
