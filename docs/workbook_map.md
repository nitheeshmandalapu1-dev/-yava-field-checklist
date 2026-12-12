# YAVA Risk Scoring Engine: workbook formula map

Source: `YAVA_Risk_Scoring_Engine.xlsx` (12 sheets) and `checklist_v1.yaml` (107 items).
Purpose: the reference for building `rip_engine` in **workbook mode**, with bugs reproduced as they are.

---

## 1. Chain of calculation

```
Checklist rating (0–5)
  → item score       = rating / 5 × 100                        (Checklist!F)
  → weighted points  = item score × item_weight                (Checklist!G)
  → parameter score  = Σ weighted points / Σ item_weight       (Checklist!H)
  → final input      = Manual override if Mode="Manual" else parameter score   (Input!F)
  → control score    = Σ final input × parameter_weight        (Input!B12)
  → risk score       = 100 − control score                     (Input!B13)
  → TRS              = 0.35·phys + 0.35·cyber + 0.30·ops        (Calculations!B10)
  → grade, likelihood, exposure, downtime cost, impact, ELV, driver, guidance
```

## 2. Checklist sheets (Physical, Cyber, Operational)

| Column | Formula | Meaning |
|---|---|---|
| D | input | item weight |
| E | input (blue cell) | rating 0–5 |
| F | `=IF(E="","",E/5*100)` | item score 0–100 |
| G | `=IF(F="","",F*D)` | weighted points |
| H (one per parameter) | `=IFERROR(SUM(G)/SUM(D),"")` | parameter score |

Parameter score rows: H10, H17, H24, H31, H38, H45. **Cyber's last parameter is H44** because External Risk Rating has only 5 items (rows 39–43).

Note: a blank rating is excluded from the numerator, but **its weight stays in the denominator** (SUM(D) covers the whole range). A blank item therefore drags the parameter down as if it were rated 0. Reproduce this in workbook mode and raise it with Harry or Sumit.

## 3. Input sheets (`Physica lnput`, `Cyber Input`, `Operational Input`)

The physical sheet's name really is misspelt `Physica lnput` (lowercase L). Formulas reference it that way.

| Cell | Formula |
|---|---|
| C4:C9 | link to the checklist parameter score |
| D4:D9 | Mode: `Checklist` or `Manual` |
| E4:E9 | Manual override value (blank by default) |
| F4:F9 | `=IF(D="Manual",E,C)` |
| G4:G9 | parameter weight |
| H4:H9 | `=F*G` |
| B12 | `=SUM(H4:H9)` control score |
| B13 | `=100-B12` risk score |

Parameter weights (they match the YAML exactly):

| Physical | w | Cyber | w | Operational | w |
|---|---|---|---|---|---|
| Perimeter Security | 0.20 | Vulnerability Severity | 0.25 | Incident Response Time | 0.20 |
| Surveillance Coverage | 0.20 | Patch Compliance | 0.15 | SOP Compliance | 0.20 |
| Access Control | 0.15 | Attack Surface Exposure | 0.20 | Maintenance Discipline | 0.15 |
| Infrastructure Condition | 0.15 | Identity & Access | 0.15 | Workforce Readiness | 0.15 |
| Guarding & Monitoring | 0.15 | Cloud Security | 0.15 | Vendor Dependency | 0.15 |
| Environmental / Geo Risk | 0.15 | External Risk Rating | 0.10 | Business Continuity | 0.15 |

Edge case: if Mode is "Manual" and E is blank, F becomes `""`, and H then becomes `#VALUE!`.

## 4. Control Center (inputs for Facility Alpha)

| Cell | Input | Alpha value |
|---|---|---|
| B4 | Asset name | Facility Alpha |
| B5 | Asset type | Critical Infrastructure |
| B6 | Region | Kenya |
| B7 | Asset value at risk ($) | 50,000,000 |
| B8 | Daily revenue at risk ($) | 120,000 |
| B9 | Downtime days | 5 |
| B10 | Criticality factor (1.0–2.0) | 1.4 |
| B11 | Historical incident factor (0.8–1.3) | 1.0 |
| B12 | Threat environment (0–100) | 65 |
| B13 | External accessibility (0–100) | 60 |
| B14 | Connectivity / digital exposure (0–100) | 70 |
| B17–B19 | Domain weights phys / cyber / ops | 0.35 / 0.35 / 0.30 |
| B20 | `=SUM(B17:B19)` | display only, never enforced |

## 5. Calculations sheet

| Cell | KPI | Formula (cell refs translated) |
|---|---|---|
| B4–B6 | Control scores | Input!B12 for each domain |
| B7–B9 | Risk scores | Input!B13 for each domain |
| B10 | TRS | `w_phys·phys + w_cyber·cyber + w_ops·ops` |
| B11 | Grade | ≥75 Critical, ≥50 High, ≥25 Moderate, else Low |
| B12 | Likelihood | `MIN(1, (0.4·cyber + 0.35·ops + 0.15·hist_incident + 0.10·threat) / 100 × criticality)` |
| B13 | Exposure | `(0.4·connectivity + 0.35·accessibility + 0.25·threat) / 100` |
| B14 | Downtime cost | `daily_revenue × downtime_days` |
| B15 | Impact | `(asset_value × 0.03 + exposure) × criticality` |
| B16 | ELV | `likelihood × downtime_cost × exposure` |
| B17 | Dominant driver | the domain with the highest risk; a tie goes to the first in order Physical, Cyber, Operational |
| B18 | Premium guidance | the same 75/50/25 bands on TRS |
| B19 | Deductible guidance | the same 75/50/25 bands on TRS |
| B20 | Required conditions | `IF(B15="Physical",…,IF(B15="Cyber",…,"IR drills…"))` |

## 6. Golden case: Facility Alpha, all 107 checks = 3

| Step | Working | Result |
|---|---|---|
| Item score | 3/5 × 100 | 60 |
| Every parameter | weighted average of 60s | 60 |
| Every control score | Σ 60 × w (weights sum to 1) | 60 |
| Every risk score | 100 − 60 | 40 |
| TRS | 0.35·40 + 0.35·40 + 0.30·40 | **40.0** |
| Grade | 25 ≤ 40 < 50 | **Moderate** |
| Likelihood | (16 + 14 + 0.15 + 6.5) / 100 × 1.4 | 0.5131 |
| Exposure | (28 + 21 + 16.25) / 100 | 0.6525 |
| Downtime cost | 120,000 × 5 | 600,000 |
| Impact | (1,500,000 + 0.6525) × 1.4 | 2,100,000.9135 |
| ELV | 0.5131 × 600,000 × 0.6525 | **200,878.65** |
| Driver | three-way tie at 40, so the first wins | Physical |
| Premium / deductible | Moderate band | Standard pricing with targeted conditions / Standard deductible |
| Conditions | B15 is a number, not "Physical" or "Cyber" | IR drills, SOP compliance and BCP testing |

All of these match the workbook's cached values. **The golden ELV of 200,878.65 only comes out right with bugs B1 and B2 below left in.** That's why the brief says to reproduce the bugs first.

## 7. Suspected bugs (log only; corrected mode follows Vinay's fixes log)

| # | Cell | What it does | What it probably should do | Effect on Alpha |
|---|---|---|---|---|
| B1 | Calculations!B16 ELV | `likelihood × downtime_cost × exposure` | `likelihood × exposure × impact` (B12×B13×B15), as its own description says | the main reason ELV is understated |
| B2 | Calculations!B15 Impact | adds **exposure (B13)**, so it adds about $0.65 | add **downtime cost (B14)**, as its description says | impact 2.10M → 2.94M |
| B3 | Calculations!B12 Likelihood | uses **historical incident factor (B11, 0.8–1.3)** as if it were a 0–100 score, plus threat (B12) | probably threat (B12) and accessibility (B13), as the description says ("environment/access"); the historical factor may have been meant as a multiplier | needs a methodology call |
| B4 | Calculations!B20 Conditions | tests **B15 (impact)** for "Physical"/"Cyber" | should test **B17 (dominant driver)** | always returns the operational text |
| B5 | Checklist H | blank ratings keep their weight in the denominator | probably exclude blank items' weights | only matters with partial data |
| B6 | Control Center B20 | weight sum is shown but not enforced | engine should validate it sums to 1 | none |
| B7 | Calculations!B17 | ties resolve silently to Physical | decide and document a tie rule | Alpha is a three-way tie |
| B8 | Likelihood | physical risk has no influence on likelihood | confirm this is intended | methodology |

For reference only, not targets: fixing B1 and B2 gives Alpha an ELV of about **984,305.39**. Adding the B3 reading above as well gives about **1,228,703.17**. The real corrected targets come from the fixes log.

Non-engine notes: Report_Template uses `_xludf.CONCAT`, which may show `#NAME?` in some Excel versions. On the Dashboard, the "Ideal" for each risk score is 100, though lower risk is better, and "Risk Exposure Index" = 100 − TRS is really a resilience index.

## 8. YAML vs workbook check

- 107 items in both, in the same order; text, domain and item weights **match exactly**.
- Item weights sum to 1.00 in every parameter; parameter weights sum to 1.00 in every domain.
- Parameter weights in the YAML match the Input sheets.
- **Not in the YAML:** the domain weights (0.35/0.35/0.30), Control Center asset inputs, grade bands, and the likelihood, exposure and impact coefficients. The brief says weights must come from `checklist.yaml`, so ask Vinay whether domain weights will be added to the YAML (for example a top-level `domains:` block) or whether they live in a separate config file.
- The YAML is a bare list; a top-level `version:` field would let `/score` report which checklist version it used.
