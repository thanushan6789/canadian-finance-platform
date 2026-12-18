# Tax engine rules
- Rules are keyed by (tax_year, jurisdiction, rule_id) with version, formula, effective date, official https source URL and verification date.
- Missing year/jurisdiction raises MissingTaxRule; no fallback to another year.
- The registry ships with NO real thresholds. Federal and Ontario values for each year must be entered from CRA / Ontario sources and verified (next tax checkpoint). Tests use synthetic jurisdiction "TEST" only.
- Uncertain cases (superficial loss, business-vs-capital, ROC over ACB) are flagged for review. Nothing is filed automatically.

## Loaded data (2026 only), read 2026-12-17 from canada.ca
Federal brackets, federal basic personal amount (phase-down), Ontario brackets, Ontario basic personal amount, Ontario surtax, Ontario Health Premium bands above $48,000. See backend/app/engines/tax_data_2026.py for per-rule URLs.
UNVERIFIED / NOT IMPLEMENTED: see `UNVERIFIED` list in that file. Estimates return `limitations`; the Ontario total is withheld in the unverified health-premium band.
TFSA limit seen on CRA page: 2026 $7,000. YMPE 2026 $74,600. FHSA $8,000/yr, $40,000 lifetime (CRA page wording). RRSP limit: confirm on CRA before use.

## 2025 (partial, checkpoint 6)
Loaded from official canada.ca pages (read 2026-12-17): federal brackets (lowest rate is the CRA blended 14.5%), federal basic personal amount ($16,129 max, $14,538 min, phase-down $177,882-$253,414), Ontario brackets. NOT loaded: Ontario BPA, surtax, health premium for 2025, so a full 2025 estimate is refused (MissingTaxRule) instead of guessed. See tax_data_2025.py UNVERIFIED.
Capital gains inclusion rate is never hard-coded: it is a required input per calculation. A Jan 2025 CRA page described a planned rise to two-thirds from 2026; later press reports say it was cancelled; confirm on canada.ca.

## 2026 completed in checkpoint 8 (read 2026-12-17 from canada.ca)
Added to the verified 2026 rules: Ontario Health Premium (all bands, T4032-ON formulas), Ontario tax reduction ($300 basic, $575 per dependant under 18; applied before surtax, confirm vs ON428), Canada employment amount ($1,501), employee CPP/CPP2/EI contribution amounts (informational; their tax treatment is NOT applied), registered plan dollar limits (RRSP $33,810, TFSA $7,000, FHSA $8,000/$40,000 lifetime), and capital gains inclusion rate one-half (CRA wording; Government of Canada cancelled the proposed increase on 2025-03-21; confirm). 2025 also has the one-half rule (CRA: gains realized before 2026).
Still NOT built for 2026: other federal/Ontario credits, CPP/EI credits and enhanced-CPP deduction, dividend gross-up/credits. See tax_data_2026.UNVERIFIED.

## Dividends (checkpoint 9)
engines/dividends.py: gross-up 138% eligible / 115% other (CRA line 12000 page), federal DTC 15.0198% / 9.0301% (CRA 2020 archived guide), Ontario DTC 10% / 2.9863% (Ontario table 2020-2025). Not in the year registry because the credit rates are unverified for 2025/2026; the API requires confirmation (confirmed=true) and flags otherwise. Not yet wired into proposed T1/estimate.

## 2025 completed (checkpoint 10)
Added from the CRA T4032-ON July 2025 payroll guide: Ontario BPA $12,747, surtax $5,710/$7,307, tax reduction $294 + $544 per dependant, health premium bands, Canada employment amount $1,471 (14.5% credit rate, max $213.30), plus registered limits (RRSP $32,490, TFSA $7,000, FHSA $8,000/$40,000). A full 2025 estimate is now available. 2025 CPP/EI amounts are not loaded. Ontario values should be confirmed against the 2025 ON428 form (P-53).
Proposed T1 now includes grossed-up dividends when the user enters eligible/other amounts (credits are reported separately and not applied; rates need confirmation).
