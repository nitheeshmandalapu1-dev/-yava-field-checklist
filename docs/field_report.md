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
- Live score reuses `rip_engine` and the evidence tag rule — the same logic as
  `POST /score`, workbook mode by default. Unrated/incomplete checks count
  as 0 and the screens say so.
- Tests: 77 pass (66 existing + 11 field tests; see README for the command).
- **v2 app UI:** sticky YAVA RIP app bar, bottom navigation
  (Assets/Domains/Check/Summary/API), cards, domain colours, progress
  bars/rings, TRS/grade hero, rating pills, evidence chips. Inline CSS,
  system fonts, pages well under 200 KB, forms work without JS.
- **Backend API showcase** at `/field/api` (Prashanth's ask): live status,
  `POST /score` / `GET /health` / `/docs` / `/openapi.json`, contract,
  evidence tag rule, Facility Alpha example, golden response
  (TRS 40.0, Moderate), 422 format, and for the current assessment its
  live completeness/TRS plus a copyable curl payload. Demo script (2 min)
  is in the README.

## Not done
- No login or database yet: assessments are JSON files under `data/` and
  photos under `data/photos/` on the server running the app. This is the
  stand-in until Ranadeep's repo/login/database setup is ready to plug in.
- No screen recording yet (checklist below).
- Not yet tested by a person on two real phones at slow 3G (steps in README).

## Help needed
- Ranadeep: database + login, and where assessments/photos should live in
  production; then replace the JSON store in `app/field.py`.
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
