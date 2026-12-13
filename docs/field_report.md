# Field checklist — Friday report (draft)

## Done
- Five phone-first screens at `/field`: asset list, asset setup (Control Center
  fields), domains, one-check-per-screen, and summary.
- Every check is built from `config/checklist_v1.yaml` (107 checks, 3 domains,
  18 parameters); nothing is hard-coded in the templates.
- Rating 0–5 with large tap targets, evidence tag, client claim where the tag
  needs it, note, and photo upload shrunk on the phone before upload.
- Save on every change (HTMX), with a Saved indicator and live TRS/grade.
  Close and reopen the browser and the assessment resumes at the last check.
- Live score goes through `app.scoring_service.score_payload()` in
  corrected mode — the same code path as `POST /score` — and the screens
  read its nested summary/domains/financials/guidance/completeness/
  evidence result. Only complete answers are sent (Missing included);
  incomplete/unrated checks count as 0 until rated in this copy (default
  corrected fixes B1/B2/B4) and the screens say so. Untouched assessments
  show "Not started" instead of TRS 100 · Critical; the summary shows ELV
  and required conditions prominently, and confidence when
  `score_payload()` provides it (not built in this copy's engine).
- Photo serving/deleting only accepts plain filenames (no `/`, `\`, `..`)
  and the resolved path must stay inside the photo directory.
- Tests: 95 pass (see README for the command), including a test that the
  field score exactly matches `POST /score` corrected for Facility Alpha
  all-3s (TRS 40.0, Moderate, ELV 984,305.39, driver Physical in this
  copy).
- **v2 app UI:** sticky YAVA RIP app bar, bottom navigation
  (Assets/Domains/Check/Summary/API), cards, domain colours, progress
  bars/rings, TRS/grade hero, rating pills, evidence chips. Inline CSS,
  system fonts, pages well under 200 KB, forms work without JS.
- **Backend API showcase** at `/field/api` (Prashanth's ask): live status,
  `POST /score` / `GET /health` / `/docs` / `/openapi.json`, contract,
  evidence tag rule, Facility Alpha example, corrected-mode golden
  response (TRS 40.0, Moderate, ELV 984,305.39 in this copy), 422 format,
  and for the current assessment its
  live completeness/TRS plus a copyable curl payload. Demo script (2 min)
  is in the README.

## Not done
- Not yet ported into the team repo: `Ranadeep0802/Rip` is inaccessible
  from here and its current main is newer (106 tests, approved fixes,
  confidence, its own `score_payload` signature to confirm). The screens
  need to land there as a PR on current main once access is granted; the
  team-repo corrected golden (ELV 1,228,703.18, driver "Tie") will then
  replace this copy's older-engine values. Confidence display is wired
  but only appears when the team `score_payload()` returns it.
- No login or database yet, and `/field` routes are open for the demo
  until Ranadeep's access control lands: assessments are JSON files under `data/` and
  photos under `data/photos/` on the server running the app. This is the
  stand-in until Ranadeep's repo/login/database setup is ready to plug in.
- No screen recording yet (checklist below).
- Not yet tested by a person on two real phones at slow 3G (steps in README).

## Help needed
- Ranadeep: team-repo access (to port the screens onto current main),
  database + login/access control for `/field`, and where
  assessments/photos should live in production; then replace the JSON
  store in `app/field.py`.
- Prashanth: confirm the team repo's `score_payload` signature/result
  shape (incl. confidence) when porting; this copy assumes
  `score_payload(payload: dict) -> dict`.
- Vinay / Prashanth: confirm the checklist and `/score` contract stay as in
  `config/checklist_v1.yaml` and `docs/score_api.md`.

## AI use
- The field screens and Backend API page were completed by me, with AI
  assistance. I directed the work from the brief, Vinay's checklist and
  Prashanth's API docs, reviewed and merged the result, ran all 77 tests,
  and tested the app and API on my phone. Prashanth's scoring logic and
  Vinay's checklist are unchanged.

## Screen-recording checklist (not yet recorded)
1. Open `/field`, create an asset, fill the setup form.
2. Domains screen: show progress and the incomplete-score warning.
3. Open a check, rate it, pick an evidence tag, add a note and a photo;
   show Saved + TRS updating without a page reload.
4. Close the browser tab, reopen `/field`, resume at the same check.
5. Summary screen: TRS, grade, domain/parameter scores, unrated list.
6. API tab: live status, current asset payload/curl, then `/docs` →
   `POST /score` golden case (TRS 40.0, Moderate).
