# Supplementary Notes: Tri-State Decidability Rule and F5 Reliability Gate ③ Disposition

## 1. Tri-State Decidability Rule and Substantive-Bound Calibration

- Main substantive bound δ_main = 0.0016: calibrated from the Qwen main estimation frame (N = 21,242) as the same-frame ΔR² = 0.016001 of R&D intensity over the starting baseline B1 (`Fin` + `ln_chars` + 5 financial controls + industry and year fixed effects, 135 parameters including the constant, **excluding RDI itself**, baseline R² = 0.11213); take 10% (0.0016001) truncated down to 10⁻⁴. L2 and R&D intensity start from the same B1 so increments are comparable; the B2 baseline (additionally controlling RDI) contrast is in `data/rev3_v2_b1_b2_tri_state.csv`.
- ~~Literature-level bound δ_lit = 0.00013~~ (**errata 2026-12-23: withdrawn**): the audit found that the `year` field of `innov_dict.csv` is the CNINFO catalog year (disclosure year = fiscal year + 1) and an early merge did not subtract 1, shifting the lexicon score one year forward. The originally stated N = 19,625 was a typo; the misaligned release `l2_frame_v2_l0.csv` actually has N = 19,636 and ΔR² = 0.000138. After correcting to fiscal year (catalog year − 1), on the same 21,255 TEXT + length firm-years the ΔR² of `innov_dict_ln` is only **0.000003 / 0.000058 / 0.000004** (three outcomes), below the corresponding MDE₈₀, so it cannot serve as a resolvable tight-bound anchor; the manuscript therefore withdraws δ_lit and all "exclude δ_lit" statements. Historical CSVs such as `l2_frame_v2_l0.csv` are kept as-is for provenance only; their old L1 dictionary rows should always be replaced by the corrected audit file `data/audit_l1_year_alignment.csv`. The corrected data and all new δ_main / δ_rel readings can be checked by running `scripts/verify_rev3_csv_tables.py`.
- Decision rule (identical to main-text Table 1; δ is δ_main or the relative bound δ_rel): T1 (excluded) = upper 95% bound < δ; T2 (indeterminate) = upper 95% bound ≥ δ and MDE₈₀ < δ; T3 (undecidable) = upper 95% bound ≥ δ and MDE₈₀ ≥ δ. Strong-exclusion claims in the manuscript are additionally constrained by dual-bound agreement: T1 sufficient under both the absolute main bound δ_main and the outcome-specific relative bound δ_rel (see `data/l2_delta_relative_sens.csv`).
- Simulation parameter grid in `data/l2_tri_state_sim.csv` (200,000 replications per row; at N = 21,242 and δ_true = 0.0032, the misclassification rate into T1 is 0.002665, about 0.27%).

## 2. Reliability Gate ③ and F5 Field Disposition

F5 (commercialization distance) has a two-human α of 0.536: it passes Gate ①'s entry line (0.40) but is below Gate ②'s composite-admission line of 0.67. Gate ③ (third-annotator arbitration rescue: minimum α ≥ 0.67 on masked cells and mean absolute annotator difference ≤ 0.5) was invoked to test whether third-party arbitration could rescue it: the third annotator's pooled α was 0.836, but F5's single-field α rose only from 0.562 to 0.596 after re-adjudication, so Gate ③ fails.

Because Gate ③ failed, F5 high-score disagreement cells were settled by the two original annotators reaching non-blind consensus by re-reading the same source passage in the same round: among the 32 F5 ≥ 3 high-score cells, 14 cells (44%) come from this non-blind consensus layer; all 20 reconciled values account for 2.8% of valid F5 observations (20 / 715). In exploratory regressions with the early prompt version, these 20 cells alone moved the F5 marginal t-statistic from +3.27 to +1.10.

It was therefore pre-specified that human F5 does not enter the main table or incremental-validity decisions; automated F5 supports only the exploratory *prog* axis and does not enter the three-axis composite score.

Related raw data files (all within this folder):

- Cell-level F5 disposition after Gate ③: `gold_standard/F5_disposition.csv`
- F5 reconciliation backfill details: `gold_standard/F5_conciliation.csv`
- Gold-standard document-level final values: `gold_standard/gold_final_doc.csv`
- Gold-standard cell-level final values: `gold_standard/gold_final_cell.csv`
- Two-human reliability report: `gold_standard/qc_report.csv`
