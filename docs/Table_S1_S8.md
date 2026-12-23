# Online Appendix Supplementary Tables (Table S1–S8)

For the manuscript *Representation Precedes Weighting: Boundaries and Implications of LLM Innovation Disclosure Scores for Digital Business Decisions*. This file collects all supplementary tables S1–S8 (independently numbered from the 10 numbered main-text tables); every panel has a machine-readable CSV counterpart (see `data/Table_S*` and the repository README index). In Panel titles, the legacy numbers in "Original main-text Table N (pre-compression archive)" are pre-compression numbers kept for provenance only; table numbers cited in notes and cells have been updated to current main-text tables 1–10 or appendix numbers S1–S8.

---

## Table S1. Selection Differences Between Documents With and Without MD&A Text, 4,213 Reconciliation, and Original Sample Frames

**Panel A. Selection differences between the with-text and without-text groups in the main-table frame (full SMD and Welch tests)**

| Variable | With-text N | Without-text N | Mean (with-text) | Mean (without-text) | Mean difference (with − without) | SMD | Welch p |
|---|---|---|---|---|---|---|---|
| Next-year revenue growth (%) | 21,255 | 4,213 | 8.99 | 20.10 | -11.11 | -0.333 | <0.001 |
| Next-year ROE (%) | 21,255 | 4,122 | 3.03 | 15.12 | -12.09 | -0.784 | <0.001 |
| Next-year gross margin (%) | 21,255 | 4,210 | 28.22 | 33.21 | -4.99 | -0.280 | <0.001 |
| Fin (financial composite, 6-item entropy-weight TOPSIS) | 21,255 | 4,213 | 0.43 | 0.44 | -0.02 | -0.141 | <0.001 |
| SIZE_w (log size) | 21,255 | 4,213 | 22.30 | 20.77 | +1.53 | +1.273 | <0.001 |
| LEVERAGE_w (leverage) | 21,255 | 4,213 | 0.40 | 0.40 | -0.00 | -0.004 | 0.792 |
| R&D intensity RDI | 21,255 | 4,213 | 0.06 | 0.07 | -0.01 | -0.093 | <0.001 |

Note: SMD is the standardized mean difference (positive = with-text group higher); except for leverage, Welch p < 0.001 for all variables.

**Panel B. Item-by-item reconciliation of the 4,213 without-text side branch and yearly missing distribution**

| Step | Firm-years or documents | Note |
|---|---|---|
| Annual-report PDFs downloaded (CNINFO) | 30613 | Raw downloads |
| MD&A txt files successfully extracted | 30052 | Covers catalog years 2019–2025 (fiscal years 2018–2024) |
| of which: extracted txt outside the estimation window (FY2018–2019) | 6809 | FY2018–2019 precedes the 2020 estimation start |
| of which: extracted txt in estimation fiscal years but not registered in mda_len.csv | 710 | Failed length/format registration or financial-firm filters |
| of which: full original texts in estimation fiscal years | 23306 | Downloaded full-report texts in the window (catalog year = fiscal year + 1) |
| Main-table regressable frame FULL(K): KR (in_K and next-year YSTZ and RDI non-missing) | 25468 | Window 2020–2024 |
| FULL(K) with MD&A text (has_doc=1) | 21255 | Key-matched to mda_len |
| FULL(K) without MD&A text (= 4,213 side branch) | 4213 | Bridge: = ① + ② + ③ |
|   ① Extracted txt exists but not in mda_len.csv | 92 | Text extracted, length table not recorded |
|   ② No extracted txt, but the original full-text directory has the report | 35 | Full text downloaded, MD&A section localization/splitting failed |
|   ③ No extracted txt and no report in the original full-text directory for that fiscal year | 4086 | Report not in the downloaded full-text library for that fiscal year (window coverage cap) |

Note: by fiscal year, the without-text missing rate within FULL(K) falls monotonically from 27.7% (1,368 / 4,931) in 2020 to 10.0% (522 / 5,215) in 2024; 2021–2023 are 19.7% (992 / 5,027), 14.3% (727 / 5,093), 11.6% (604 / 5,202). 4,213 = 92 + 35 + 4,086 (closure check 92 + 35 + 4,086 = 4,213; 21,255 + 92 + 35 = 21,382 is the count with original full text inside FULL(K); 21,382 + 4,086 = 25,468).

**Panel C. Archived original sample funnel and original estimation-frame map (for provenance)**

**Original main-text Table 2 (pre-compression archive): sample funnel and 4,213 without-text reconciliation (unit: firm-years or documents unless noted)**

| Stage | Firm-years or documents | Definition |
|---|---|---|
| Annual-report PDFs | 30,613 | CNINFO downloads; corpus base, not entering regressions directly |
| MD&A txt extracted | 30,052 | Successfully localized and extracted MD&A files, catalog years 2019–2025 (fiscal years 2018–2024) |
| of which: outside estimation window (FY2018–2019) | 6,809 | Before fiscal-year 2020 estimation start; not in the panel window |
| of which: extracted txt in estimation fiscal years | 23,243 | MD&A txt actually available in the FY2020–2024 window (= 30,052 − 6,809) |
| Regressable frame FULL(K) | 25,468 | `in_K` (`Fin` + 5 controls + industry code non-missing) and next-year `YSTZ_t1` and `RDI` non-missing, fiscal years 2020–2024 |
| With MD&A text (in length table `mda_len`) | 22,533 | Passed length and format checks and registered in `mda_len.csv` (FY2020–2024); 21,255 belong to FULL(K), another 1,278 fail FULL(K) financial/RDI conditions |
| Extracted txt in window but not in length table | 710 | Among the 23,243 window txt files; 92 belong to FULL(K), 618 outside FULL(K) |
| Original full-text library `cninfo/text` (window FY2020–2024) | 23,306 | Downloaded full annual-report texts (txt) in the estimation window (catalog year = fiscal year + 1) |
| **Semantic-layer modeling frame TEXT(K∩T)** | **21,255** | In FULL(K) and `has_doc=1` (text registered in length table); covers 4,800 firms |
| Qwen valid | 21,242 | 21,255 − 13 (12 missing key fields + 1 output-length exhaustion) |
| Gemma valid | 21,238 | 21,255 − 17 (all output-length exhaustion) |
| Both models valid | 21,225 | Comparable frame for cross-model consistency and human validity |
| L1 lexicon non-missing (fiscal-year aligned) | 21,347 | Fiscal-year-aligned `innov_dict_ln` non-missing inside FULL(K) (= 21,255 + 92 extracted txt not in length table) |
| **Same-sample main table (Innov composite non-missing)** | **25,245** | FULL(K) additionally requiring the entropy-weighted composite `Innov` non-missing (H1 compares `Innov` with `RDI`, not the L1 lexicon score) |
| Quintile frame | 25,775／25,653／25,769 | Per-outcome t+1 and R&D intensity non-missing, within-year quintiles |
| Structural-layer out-of-sample frame | 17,188／17,129／17,187 | Rolling out-of-sample (Figure 2B five-variable full model frame), by outcome |
| Semantic-layer out-of-sample frame | 17,680 | Different source from the structural layer; never put in the same table column |

Note: among the 25,468 FULL(K) firm-years, `ROE_t1` and `XSMLL_t1` are not all non-missing (in the matched without-text group the non-missing counts are 4,122 and 4,210); thus Table S1 outcome rows report per-outcome non-missing sample sizes.

**Original main-text Table 2 (pre-compression archive): conclusion–frame–table–N map (single source of frame definitions)**

| Conclusion | Frame used | Frame definition | N (by outcome) | Main-text location |
| --- | --- | --- | --- | --- |
| H1 construct collapse and H1 same-construct parallel check | Same-sample main table | FULL(K) ∩ `Innov` non-missing (three-outcome same frame as main-table common block) | 25,245 (H1 three-component supplementary check by outcome non-missing: 25,245／25,156／25,242) | §4.1 Table 5 |
| H2 retention rate (in-sample, 3 variables) | Parallel/weighted frame | Figure 2 three variables (CAPEX/revenue, CIP/total assets, ln R&D personnel) after per-column dropna, same frame | 21,048／20,979／21,047 | §4.1 Figure 2 |
| H2 same-3-variable OOS check | Same 3-variable OOS frame | Figure 2 original 3 variables parallel vs. train-window z equal-weighted composite (baseline Fin + 5 controls + RDI) | 17,299／17,239／17,298 | §4.1 |
| H2 OOS win rate and DM (Figure 2B full model) | Structural-layer rolling frame | Training cap 4 years ([t−4, t−1]); Figure 2B five-variable full parallel model | 17,188／17,129／17,187 | §4.1 Figure 2B |
| Economic-consequence quintiles | Quintile frame | t+1 and R&D intensity non-missing, within-year quintiles | 25,775／25,653／25,769 | §4.1 |
| **H3 semantic-layer tri-state (main, B1 baseline)** | **Qwen modeling frame** | TEXT(K∩T) ∩ Qwen valid (B1 = Fin + ln_chars + 5 controls + industry/year FE) | **21,242** | §4.2 Table S4 |
| H3 semantic-layer tri-state (consistency) | Two-model mean frame | TEXT(K∩T), available-model mean | 21,255 | §4.2 Table S4 |
| H3 relative bound, B2 and raw-Fin-component baselines | Same Qwen main estimation frame | Same N = 21,242 as B1 (B2 adds only the RDI column) | 21,242 | §4.2 Table 6, Table 7 |
| RQ1 semantic-layer out-of-sample | Semantic-layer rolling frame | L2-side rolling training window (cap 4 years, industry FE) | 17,680 | §4.3 |
| RQ2 credit boundary | ST warning frame | Yearly 2021–2024, Shenzhen 00/30, non-ST in year t; L2 subframe 4-year pooled n = 9,801 (99 positives) | 4 estimable years, 10–50 events/year | §4.3 |
| Firm fixed effects and interaction nonlinearity | Qwen main estimation frame (within-FE transform) | Firm + year two-way FE (N = 21,242) and pooled interaction tests | 21,242 | §4.4 Table 7 |
| RQ3 A1/A2 audit | Scoring output side | 21,255 distributed, firm-year denominator | 21,242／21,238 | §4.5 |
| RQ3 A3 cross-model | Both models valid frame | Intersection (F4 stage field 21,095) | 21,225 (F4 and *prog* axis 21,095) | §4.5 |
| RQ3 A4 vs human | Gold-standard scoring frame | L2 ∩ human | 765 (F5: 714) | §4.5 |
| Weighting and common-support truncation sensitivity | Propensity-weighted frame | TEXT(K∩T) + IPW (incl. common-support truncated subsamples) | 21,242 (untrimmed ESS 5,327); truncated 21,219／6,154／2,730 | §4.4 Table S7 |
| Size-stratification sensitivity | Within-year size tertile/quintile panels | Unweighted B1 baseline within-panel regressions | Tertiles 5,266／7,899／8,077; quintile extreme panels 2,362／4,806 | §4.4 Table S8 |

Note: replicate data files, scripts, and logs for all conclusions and tables are indexed in the repository README (see the Data Availability Statement). The main-text location column points to each conclusion's table/figure and section.

---

## Table S2. L0 19 Dimension Codes, L1 40-Word Lexicon, and Archived Variable Definitions and Descriptive Statistics

**Panel A. All 19 L0 non-RDI structured candidate dimensions and code columns**

| No. | Dimension name | Code column | System |
|---|---|---|---|
| 1 | R&D staff share | rd_staff_share_w | L0 structured candidate |
| 2 | R&D personnel (ln) | ln_RDPERSONNEL_w | L0 structured candidate |
| 3 | R&D spending per capita (ln) | rd_per_capita_ln_w | L0 structured candidate |
| 4 | Capitalized R&D share | cap_ratio_w | L0 structured candidate |
| 5 | Intangible assets / total assets | INTANG_TA_w | L0 structured candidate |
| 6 | Development expenditure / total assets | DEV_TA_w | L0 structured candidate |
| 7 | Goodwill / total assets | GOODWILL_TA_w | L0 structured candidate |
| 8 | Construction in progress / total assets | CIP_TA_w | L0 structured candidate |
| 9 | Capital expenditure / total assets | CAPEX_TA_w | L0 structured candidate |
| 10 | Capital expenditure / revenue | CAPEX_REV_w | L0 structured candidate |
| 11 | Fixed assets / total assets | FIXED_TA_w | L0 structured candidate |
| 12 | Revenue per capita (ln) | ln_avg_toi_w | L0 structured candidate |
| 13 | ROIC | ROIC_w | L0 structured candidate |
| 14 | Operating cash flow / fixed assets | NCO_FIXED_w | L0 structured candidate |
| 15 | Years listed | age_list_w | L0 structured candidate |
| 16 | Control-rights ratio | control_direct_ratio_w | L0 structured candidate |
| 17 | Invention-patent stock (ln) | ln_inv_cum | L0 structured candidate |
| 18 | New invention patents (ln) | ln_inv_new | L0 structured candidate |
| 19 | Total patent stock (ln) | ln_pat_cum | L0 structured candidate |

**Panel B. Full list of all 40 deduplicated words in the L1 lexicon**

| No. | Lexicon term (Chinese original) | English gloss | No. | Lexicon term (Chinese original) | English gloss |
|---|---|---|---|---|---|
| 1 | 研发 | R&D | 21 | 技术升级 | technology upgrade |
| 2 | 研究开发 | research and development | 22 | 技术进步 | technological progress |
| 3 | 技术创新 | technological innovation | 23 | 核心技术 | core technology |
| 4 | 自主创新 | indigenous innovation | 24 | 关键技术 | key technology |
| 5 | 原始创新 | original innovation | 25 | 科技 | science and technology |
| 6 | 新产品 | new product | 26 | 人工智能 | artificial intelligence |
| 7 | 新技术 | new technology | 27 | 数字化 | digitalization |
| 8 | 新工艺 | new process | 28 | 数字化转型 | digital transformation |
| 9 | 发明专利 | invention patent | 29 | 机器换人 | machine substitution |
| 10 | 实用新型 | utility model | 30 | 智能制造 | smart manufacturing |
| 11 | 外观设计 | design patent | 31 | 自主可控 | self-controllable technology |
| 12 | 专利 | patent | 32 | 技术壁垒 | technology barrier |
| 13 | 知识产权 | intellectual property | 33 | 自主研发 | in-house R&D |
| 14 | 研发团队 | R&D team | 34 | 技术攻关 | key technology breakthrough |
| 15 | 研发人员 | R&D personnel | 35 | 创新驱动 | innovation-driven |
| 16 | 研发投入 | R&D investment | 36 | 新业态 | new business model |
| 17 | 研发费用 | R&D expense | 37 | 新模式 | new model |
| 18 | 科研 | scientific research | 38 | 产学研 | industry–academia–research collaboration |
| 19 | 技术中心 | technology center | 39 | 专精特新 | specialized and sophisticated SME |
| 20 | 技术研发 | technology R&D | 40 | 工业互联网 | industrial internet |

Construction standard and notes: prior seed words were set manually around six semantic themes — R&D activities, innovation output and intellectual property, R&D organization and investment, core technology and technological progress, digitalization and smart manufacturing, and specialized/sophisticated SMEs and industry–academia–research collaboration — without screening by any outcome regression significance. In the original 41-item list "研发" appeared once as a duplicate; whole-word set membership matching is unaffected by duplicates, leaving 40 unique terms after deduplication. Note: the 19 L0 dimensions correspond, in order, to code columns `rd_staff_share_w`, `ln_RDPERSONNEL_w`, `rd_per_capita_ln_w`, `cap_ratio_w`, `INTANG_TA_w`, `DEV_TA_w`, `GOODWILL_TA_w`, `CIP_TA_w`, `CAPEX_TA_w`, `CAPEX_REV_w`, `FIXED_TA_w`, `ln_avg_toi_w`, `ROIC_w`, `NCO_FIXED_w`, `age_list_w`, `control_direct_ratio_w`, `ln_inv_cum`, `ln_inv_new`, `ln_pat_cum`. L1 lexicon construction standard: prior seed words were set manually around six semantic themes (R&D activities; innovation output and intellectual property; R&D organization and investment; core technology and technological progress; digitalization and smart manufacturing; specialized/sophisticated SMEs and industry–academia–research collaboration) without outcome-based screening; the original 41-item list duplicates "研发" once; after deduplication the **40 unique terms** are: 研发、研究开发、技术创新、自主创新、原始创新、新产品、新技术、新工艺、发明专利、实用新型、外观设计、专利、知识产权、研发团队、研发人员、研发投入、研发费用、科研、技术中心、技术研发、技术升级、技术进步、核心技术、关键技术、科技、人工智能、数字化、数字化转型、机器换人、智能制造、自主可控、技术壁垒、自主研发、技术攻关、创新驱动、新业态、新模式、产学研、专精特新、工业互联网. `Fin` is an existing financial-fundamentals composite indicator in the control block, not a new measure proposed or promoted by this paper; unlike `Innov`, its six component weights are dispersed (top four between 18% and 28%) and it does not collapse to a single variable.

**Panel C. Archived original variable definitions and measurement conventions**

**Original main-text Table 3 (pre-compression archive): variable definitions, components and measurement conventions**

| Category | Name and code column | Definition, components and computation | Unit and convention |
|---|---|---|---|
| Outcome (dependent variable) | Next-year revenue growth `YSTZ_t1` | t+1 fiscal-year revenue YoY growth | % (numeric columns in percent) |
| Outcome (dependent variable) | Next-year ROE `ROE_t1` | t+1 fiscal-year return on equity | % (numeric columns in percent) |
| Outcome (dependent variable) | Next-year gross margin `XSMLL_t1` | t+1 fiscal-year gross margin | % (numeric columns in percent) |
| Benchmark innovation indicator | R&D intensity `RDI` (= `RD_INTENSITY_w`) | R&D expense ÷ revenue (1% two-sided winsorized column) | ratio (main-frame mean 0.0612) |
| Legacy composite innovation index | `Innov` (entropy-weight TOPSIS) | 3 raw components: R&D expense `RESEARCH_EXPENSE_w` (log1p), R&D intensity `RD_INTENSITY_w`, YoY R&D expense growth `RESEARCH_YOY_w`; min–max standardized within the `year ≤ t` training set → entropy weights → TOPSIS closeness | 0–1 closeness; 2020–2024 mean entropy weights: R&D intensity 68.0%, YoY growth 22.4%, ln R&D expense 9.6% |
| Equal-weight composite control | `Innov_eq` (equal-weight TOPSIS) | Same 3 components and training standardization as `Innov`, weights fixed at 1/3 each, then TOPSIS closeness | 0–1 closeness (produced together by `score_rolling.py`) |
| Financial benchmark index (control block) | `Fin` (entropy-weight TOPSIS) | 6 financial indicators via entropy-weight TOPSIS within `year ≤ t` training set: gross margin `XSMLL_w` (+), revenue growth `YSTZ_w` (+), current ratio `CURRENT_RATIO_w` (+, log1p), debt ratio `DEBT_RATIO_w` (−), operating cash flow/revenue `CFO_OVER_REV_w` (+), ROE `ROE_w` (+) | 0–1 closeness (mean 0.43); mean weights 27.7%／22.9%／19.5%／18.5%／6.5%／5.0% |
| Control 1 | Firm size `SIZE_w` | ln total assets (winsorized) | log yuan |
| Control 2 | Leverage `LEVERAGE_w` | Total liabilities ÷ total assets (winsorized) | ratio |
| Controls 3–5 | `YSTZ_w`, `ROE_w`, `XSMLL_w` | t-year revenue growth, ROE, gross margin (lagged outcome controls, winsorized) | % (numeric columns in percent) |
| Text-length control | `ln_chars` | ln of MD&A segment length fed to scoring (cap 9,000 characters) | log |
| H2 same-group 3 variables | `CAPEX_REV_w`, `CIP_TA_w`, `ln_RDPERSONNEL_w` | CAPEX/revenue, CIP/total assets, ln R&D personnel; Figure 2 in-sample composite is the within-year z equal-weighted mean (1 column) | ratio / ratio / ln persons; rolling OOS composite uses train-window z equal weights |
| H2 Figure 2B full-model 5 variables | `CAPEX_REV_w`, `ln_avg_toi_w`, `age_list_w`, `ln_RDPERSONNEL_w`, `INTANG_TA_w` | CAPEX/revenue, ln revenue per capita, years listed, ln R&D personnel, intangibles/total assets (Figure 2B `Fin+RDI+全维` parallel block; baseline Fin + 5 controls + RDI) | Note: different variable set from Figure 2A's 3 variables (see §4.1) |
| L0 structured layer, 19 candidates | 19 non-RDI structured candidate dimensions (R&D intensity `RDI` as a separate external benchmark) | R&D staff share, ln R&D personnel, ln R&D spending per capita, capitalized R&D share, intangibles/total assets, development expenditure/total assets, goodwill/total assets, CIP/total assets, CAPEX/total assets, CAPEX/revenue, fixed assets/total assets, ln revenue per capita, ROIC, operating cash flow/fixed assets, years listed, control-rights ratio, ln invention-patent stock, ln new invention patents, ln total patent stock | From financial statements, dedicated R&D disclosures and patent data (winsorized); per-item code columns in table notes |
| L1 mechanical text layer | `innov_dict_ln` (also frequency share `innov_dict`) | jieba precise segmentation, whole-word match against the 40 deduplicated theme words, log1p(total hits); `innov_dict` = 100 × hits / total words | ln word count; fiscal year = CNINFO catalog year − 1; full lexicon in table notes |
| L2 semantic fields and axes | F1–F7; axes `info`/`risk`/`digital` (exploratory `prog`) | F1 R&D information, F2 specificity, F3 novelty, F4 R&D stage (exploratory), F5 commercialization distance (exploratory), F6 risk disclosure, F7 digital transformation; within-model within-year z: `info` = mean of z(F1,F2,F3), `risk` = z(F6), `digital` = z(F7); `prog` = mean of z(F4 ordinal/5) and z(1−F5) (exploratory only) | raw band 0–1 (percent ÷ 100); axes are within-year z |
| L2 three-axis composite score | `L2_all` (Qwen main / two-model) | Within-model equal-weighted composite of `info`, `risk`, `digital`; two cross-model averaging orders in §3.2 | within-year z scale (Qwen frame SD = 0.717) |

Note: the 19 L0 dimensions correspond, in order, to code columns `rd_staff_share_w`, `ln_RDPERSONNEL_w`, `rd_per_capita_ln_w`, `cap_ratio_w`, `INTANG_TA_w`, `DEV_TA_w`, `GOODWILL_TA_w`, `CIP_TA_w`, `CAPEX_TA_w`, `CAPEX_REV_w`, `FIXED_TA_w`, `ln_avg_toi_w`, `ROIC_w`, `NCO_FIXED_w`, `age_list_w`, `control_direct_ratio_w`, `ln_inv_cum`, `ln_inv_new`, `ln_pat_cum`. L1 lexicon construction standard: prior seed words were set manually around six semantic themes (R&D activities; innovation output and intellectual property; R&D organization and investment; core technology and technological progress; digitalization and smart manufacturing; specialized/sophisticated SMEs and industry–academia–research collaboration) without outcome-based screening; the original 41-item list duplicates "研发" once; after deduplication the **40 unique terms** are: 研发、研究开发、技术创新、自主创新、原始创新、新产品、新技术、新工艺、发明专利、实用新型、外观设计、专利、知识产权、研发团队、研发人员、研发投入、研发费用、科研、技术中心、技术研发、技术升级、技术进步、核心技术、关键技术、科技、人工智能、数字化、数字化转型、机器换人、智能制造、自主可控、技术壁垒、自主研发、技术攻关、创新驱动、新业态、新模式、产学研、专精特新、工业互联网. `Fin` is an existing financial-fundamentals composite in the control block, not a new measure proposed or promoted by this paper; unlike `Innov`, `Fin`'s six component weights are dispersed (top four between 18% and 28%) and do not collapse to a single variable.

**Panel D. Archived full descriptive statistics (N, SD, P25, median, P75 and Qwen-frame P25–P75)**

**Original main-text Table 3 (pre-compression archive): descriptive statistics of main variables by estimation frame (all non-missing N labeled)**

| Variable | Unit | Main-frame N | Main-frame mean | Main-frame SD | Main-frame median [P25, P75] | Qwen-frame mean | Qwen-frame SD | Qwen-frame P25–P75 |
|---|---|---|---|---|---|---|---|---|
| Next-year revenue growth YSTZ(t+1) | % | 25245 | 10.79 | 31.41 | 6.87 [-6.14, 21.78] | 8.99 | 30.21 | -7.15–19.88 |
| Next-year ROE(t+1) | % | 25155 | 5.02 | 16.5 | 6.51 [1.49, 12.37] | 3.03 | 16.12 | 0.82–10.32 |
| Next-year gross margin XSMLL(t+1) | % | 25242 | 29.08 | 18.22 | 25.71 [16.18, 38.2] | 28.22 | 18.27 | 15.26–37.23 |
| R&D intensity RDI (R&D expense/revenue) | ratio | 25245 | 0.0612 | 0.0696 | 0.0425 [0.0253, 0.0693] | 0.0597 | 0.0693 | 0.0218–0.0684 |
| Entropy-weight TOPSIS composite innovation index Innov | 0–1 closeness | 25245 | 0.1693 | 0.1278 | 0.1331 [0.1028, 0.1845] | 0.1675 | 0.1256 | 0.1015–0.1833 |
| Financial composite benchmark Fin (entropy-weight TOPSIS) | 0–1 closeness | 25245 | 0.43 | 0.131 | 0.4186 [0.334, 0.5178] | 0.4265 | 0.132 | 0.3291–0.5152 |
| Firm size SIZE (ln total assets) | log yuan | 25245 | 22.0425 | 1.3798 | 21.8418 [21.0816, 22.8015] | 22.3007 | 1.2854 | 21.3708–22.9971 |
| Leverage LEVERAGE (t-year) | ratio | 25245 | 0.3993 | 0.1987 | 0.3887 [0.2388, 0.542] | 0.3999 | 0.2 | 0.2374–0.5451 |
| Revenue growth YSTZ (t-year lagged control) | % | 25245 | 12.94 | 34.93 | 8.17 [-5.32, 23.8] | 10.56 | 33.06 | -6.61–21.40 |
| ROE (t-year lagged control) | % | 25245 | 6.91 | 17.12 | 7.77 [2.32, 14.29] | 4.94 | 15.38 | 1.70–11.83 |
| Gross margin XSMLL (t-year lagged control) | % | 25245 | 30.09 | 18.34 | 26.76 [17.06, 39.36] | 29.23 | 18.38 | 16.09–38.34 |
| ln(segment characters) | log | — | — | — | — | 7.8923 | 0.7793 | 7.4134–8.4705 |
| L1 lexicon hit-count ln(1+hits) | ln words | 21134 | 4.2413 | 0.7187 | 4.3175 [3.8501, 4.7185] | 4.2299 | 0.7293 | 3.8501–4.7095 |
| CAPEX/revenue (H2 variable 1) | ratio | 25239 | 0.1214 | 0.1615 | 0.0686 [0.0288, 0.1451] | 0.1209 | 0.1584 | 0.0289–0.1457 |
| CIP/total assets (H2 variable 2) | ratio | 22057 | 0.0438 | 0.0559 | 0.0227 [0.0057, 0.0594] | 0.0432 | 0.0544 | 0.0059–0.0588 |
| ln R&D personnel (H2 variable 3) | ln persons | 23851 | 5.4053 | 1.2308 | 5.323 [4.585, 6.1506] | 5.5146 | 1.2314 | 4.7185–6.2558 |
| L2 3-axis composite (Qwen, within-year z) | z composite | — | — | — | — | 0.0 | 0.7167 | -0.4056–0.4816 |
| Information axis info (Qwen) | z score | — | — | — | — | -0.0 | 0.9784 | -0.4039–0.6755 |
| Risk axis risk (Qwen) | z score | — | — | — | — | 0.0 | 1.0 | -0.8261–1.1901 |
| Digital axis digital (Qwen) | z score | — | — | — | — | -0.0 | 1.0 | -0.8276–0.8737 |
| F2 specificity raw band (0–1, Qwen) | 0–1 band | — | — | — | — | 0.7302 | 0.176 | 0.6800–0.8500 |

Note: the left five columns come from the H1 main-table common frame (`FULL(K) ∩ Innov` non-missing, overall N = 25,245); the right three columns come from the Qwen main estimation frame (overall N = 21,242; three outcomes 21,242／21,242／21,242 non-missing baseline frame). Each variable's N is its own non-missing count in the frame: e.g., next-year ROE non-missing 25,155 and gross margin non-missing 25,242 in the main frame; the three H2 CAPEX/personnel measures non-missing 25,239／22,057／23,851; after fiscal-year alignment (catalog year − 1) the L1 lexicon score is non-missing for 21,134 firm-years in the 25,245 main frame (21,347 in FULL(K) 25,468 = all 21,255 length-table texts + 92 extracted txt not in the length table). The L2 3-axis composite is an equal-weighted composite of three within-year z axes, so its mean is near 0 and its SD is 0.717 (reflecting the positive correlation across axes giving composite variance below 1).

---

## Table S3. Full Rules and Acceptance Record of the Three Human Gold-Standard Reliability Gates

| Gate | Criterion | Measured | Verdict |
|---|---|---|---|
| ① Two-annotator reliability pre-registration gate | F1, F2 α ≥ 0.67 with CI lower bound ≥ 0.50; other fields α ≥ 0.40; applicability κ ≥ 0.60 | α range 0.536–0.848 (F1 .848, F2 .797, CI lower bounds all > 0.76; per-field values and CIs in Table 4); applicability κ = 0.711 | **All seven pass** |
| ② Field usability tiers | α ≥ 0.80 usable; 0.67–0.80 single-probe robustness (retained in axes); **α < 0.67 exploratory and excluded from composite** | Usable F1, F3, F7; 0.67–0.80 F2, F6; exploratory F4 (.656), F5 (.536) | Composite excludes F4, F5; three axes retained |
| ③ Third-party arbitration qualification gate | Third annotator minimum α ≥ 0.67 on masked cells and |mean difference| ≤ 0.5 | F5 α rose only from .562 to .596 after re-adjudication (other pooled α .836) | **Gate ③ fails ⇒ F5 uses two-human consensus, not in main table** |

Supplementary note: Gate ① requires F1, F2 α ≥ 0.67 with CI lower bound ≥ 0.50, other fields α ≥ 0.40, applicability κ ≥ 0.60; Gate ② assigns the composite whitelist by α ≥ 0.80, 0.67–0.80, α < 0.67; Gate ③ requires the third annotator's minimum masked-cell α ≥ 0.67 and mean absolute deviation ≤ 0.5. After Gate ③ failed, F5 high-score cells were settled by non-blind consensus of the two original annotators re-reading the same passage (14 of the 32 F5 ≥ 3 high-score cells come from this layer; all 20 reconciled values account for 20 / 715 = 2.8% of valid F5 observations), so F5 uses two-human consensus but enters neither the main table nor the 3-axis composite. Disposition details in `../gold_standard/F5_disposition.csv` and `../docs/notes_tri_state_F5_L1_audit.md`.

---

## Table S4. Complete 95% CI, Upper Bounds and Flip Probabilities for the Qwen and Two-Model Nine Grids

**Panel A. Qwen main arm (N = 21,242; baseline B1 has 135 parameters; 1,000 bootstraps)**

| Outcome | Probe | k | ΔR² | 95% CI | Upper 95 | MDE₈₀ | P(Δ>δ_main) | Verdict |
|---|---|---|---|---|---|---|---|---|
| Revenue growth | 3-axis composite | 1 | 0.000093 | [0.000001, 0.000481] | 0.000481 | 0.000330 | 0.000 | T1 sufficient |
| Revenue growth | 3-axis parallel | 3 | 0.000671 | [0.000220, 0.001696] | 0.001696 | 0.001375 | 0.033 | T2 |
| Revenue growth | 4-axis parallel | 4 | 0.000712 | [0.000256, 0.001798] | 0.001798 | 0.002007 | 0.057 | T3 |
| ROE | 3-axis composite | 1 | 0.000057 | [0.000000, 0.000308] | 0.000308 | 0.000223 | 0.000 | T1 sufficient |
| ROE | 3-axis parallel | 3 | 0.001122 | [0.000529, 0.001937] | 0.001937 | 0.000929 | 0.115 | T2 |
| ROE | 4-axis parallel | 4 | 0.001128 | [0.000558, 0.001998] | 0.001998 | 0.001357 | 0.135 | T2 |
| Gross margin | 3-axis composite | 1 | 0.000058 | [0.000015, 0.000138] | 0.000138 | 0.000039 | 0.000 | T1 sufficient |
| Gross margin | 3-axis parallel | 3 | 0.000068 | [0.000025, 0.000167] | 0.000167 | 0.000164 | 0.000 | T1 sufficient |
| Gross margin | 4-axis parallel | 4 | 0.000068 | [0.000028, 0.000174] | 0.000174 | 0.000240 | 0.000 | T1 sufficient |

**Panel B. Two-model consistency arm (N = 21,255)**

| Outcome | Probe | k | ΔR² | 95% CI | Upper 95 | MDE₈₀ | P(Δ>δ_main) | Verdict |
|---|---|---|---|---|---|---|---|---|
| Revenue growth | 3-axis composite | 1 | 0.000105 | [0.000001, 0.000512] | 0.000512 | 0.000330 | 0.000 | T1 sufficient |
| Revenue growth | 3-axis parallel | 3 | 0.000514 | [0.000138, 0.001415] | 0.001415 | 0.001375 | 0.007 | T1 sufficient |
| Revenue growth | 4-axis parallel | 4 | 0.000565 | [0.000199, 0.001514] | 0.001514 | 0.002006 | 0.015 | T1 narrow |
| ROE | 3-axis composite | 1 | 0.000079 | [0.000001, 0.000356] | 0.000356 | 0.000224 | 0.000 | T1 sufficient |
| ROE | 3-axis parallel | 3 | 0.001140 | [0.000571, 0.001989] | 0.001989 | 0.000930 | 0.130 | T2 |
| ROE | 4-axis parallel | 4 | 0.001157 | [0.000605, 0.002112] | 0.002112 | 0.001357 | 0.165 | T2 |
| Gross margin | 3-axis composite | 1 | 0.000054 | [0.000013, 0.000131] | 0.000131 | 0.000039 | 0.000 | T1 sufficient |
| Gross margin | 3-axis parallel | 3 | 0.000063 | [0.000023, 0.000160] | 0.000160 | 0.000164 | 0.000 | T1 sufficient |
| Gross margin | 4-axis parallel | 4 | 0.000070 | [0.000028, 0.000174] | 0.000174 | 0.000240 | 0.000 | T1 sufficient |

Note: both 9-cell panels are joint-block results for 3-axis composite (1 column), 3-axis parallel (3 columns) and 4-axis parallel (4 columns, incl. exploratory prog) on the same common frame; upper 95 is the unrounded 97.5th-percentile decision value (displayed at 10⁻⁶), and P(Δ>δ_main) is the share of 1,000 resamples with ΔR² above 0.0016. Main-text Table 6 gives the same ΔR², upper bounds, MDE₈₀ and dual-bound tri-state; this table additionally keeps the complete 95% CI and P(Δ>δ_main). Single-column 12 cells (3 outcomes × 3-axis total and info/risk/digital single axes) are reported in main-text §4.2; full intermediate details are in `../data/l2_tost_progdrop_qwen.csv` and `../data/l2_tost_progdrop_ens.csv` (18 probe rows each).

---

## Table S5. Joint Wald Tests for 3-Axis and 4-Axis Parallel Blocks and 12-Test Family BH Correction

| Arm and frame | Outcome | 3-axis χ²(3) | p | BH q | 4-axis χ²(4) | p | BH q |
|---|---|---|---|---|---|---|---|
| Qwen (N=21,242) | Revenue growth | 14.43 | 0.0024 | 0.0045 | 15.69 | 0.0035 | 0.0051 |
| Qwen (N=21,242) | ROE | 36.42 | <10⁻⁵ | <0.001 | 36.47 | <10⁻⁵ | <0.001 |
| Qwen (N=21,242) | Gross margin | 15.22 | 0.0016 | 0.0039 | 15.25 | 0.0042 | 0.0051 |
| Two-model (N=21,255) | Revenue growth | 11.26 | 0.0104 | 0.0114 | 12.89 | 0.0118 | 0.0118 |
| Two-model (N=21,255) | ROE | 36.75 | <10⁻⁵ | <0.001 | 36.84 | <10⁻⁵ | <0.001 |
| Two-model (N=21,255) | Gross margin | 14.22 | 0.0026 | 0.0045 | 15.43 | 0.0039 | 0.0051 |

Note: p shown as <10⁻⁵ corresponds to unadjusted p < 10⁻⁵ (raw output 5-decimal 0.00000); BH q also < 0.001. All 12 BH q values are below 0.05 (max 0.0118).

---

## Table S6. Complete Results of the Three Input Perturbations

| Perturbation | Design | Result |
|---|---|---|
| Truncation length 9,000 → 12,000 characters | Re-scored the 1,135 texts that hit the cap (749 still hit the new cap) | Field-level ρs **0.848–0.976**; 15 ΔR² cells **all same sign**, max difference **3.5e-5**; only risk disclosure F6 moves ≥1 band for 30.5% |
| Prompt v1 → v2 | Re-run on the same gold standard | All fields' Δρ **positive** (+0.086 to +0.379) |
| **Segment start shifted 2,000 characters earlier** | 600 documents, window length strictly 9,000 characters, 78% overlap with original; 0 failures | F1 **0.942**／F2 0.923／F3 0.925／F5 0.904／F7 **0.945**, ≥1-band move 8.3–10.5%; only risk disclosure **0.770**, ≥1-band move **21.5%**, Δmean +0.0522 |

Mechanism note: F1 R&D intensity and F2 specificity concentrate in the front of MD&A, stable under truncation extension and 2,000-character start shift (ρs 0.904–0.945 under start perturbation); F6 risk-disclosure sentences are scattered throughout the text and most sensitive under truncation extension (≥1-band move 30.5%) and start shift (ρs = 0.770, ≥1-band move 21.5%, Δmean +0.0522), so using F6 for disclosure-review prompts requires a fixed segment window and start rule. Start perturbation uses 600 re-scored documents (length strictly 9,000 characters, 78% overlap); 1e-4-level ΔR² has no power in this subsample, so only field-level evidence is reported.

---

**Appendix: complete archived A1–A6 measured table before merging into main-text Table 8 (A1–A6 original values unchanged)**

**Original main-text Table 8 (pre-compression archive): A1–A6 measured values**

| Dimension | Measured | Convention and notes |
|---|---|---|
| A1 Verbatim evidence hit | Qwen **98.94%** (normalized upper bound 99.91%); Gemma **97.58%** (99.03%); mean evidence **6.88／4.96 sentences/doc** | Firm-year denominator; misses mainly from truncated evidence sentences |
| A2 Parse completeness | Qwen **21,242/21,255 = 99.939%**; Gemma **21,238/21,255 = 99.920%** | Failures by type: Qwen 13 = 12 missing key fields + 1 output-length exhaustion; Gemma 17 all output-length exhaustion |
| A3 Cross-model consistency | Fields **6/7** pass (criterion ρs ≥ 0.60; only F1 fails: ρs 0.455 [0.438, 0.471], ρp −0.025, ICC −0.005 [−0.007, −0.002]); axis level **5/5** pass | All seven fields in Table 4; 3-axis composite ρs **0.824 [0.816, 0.830]**, ICC **0.859 [0.853, 0.864]** (n = 21,225, firm-cluster bootstrap 1,000×) |
| A4 Human alignment | Five non-exploratory fields F1／F2／F3／F6／F7: ρ **0.822–0.863**, τb 0.711–0.747; F4／F5: ρ 0.449／0.454 | Qwen arm, frame 765 docs (F5 714); per-field two-human reliability in Table 4 |
| A5 Perturbation stability | Three perturbations complete (Table S6) | Start perturbation gives field-level evidence only |
| A6 Composition disclosure | Entropy-weight mean **68.0%** (range 65.4%–70.7%) on R&D intensity; same-frame variance share **92.2%**; four-axis VIF **1.2–2.4** | Entropy-weight training window and main-table regression frame logs |

---

## Table S7. Full Comparison of Untrimmed Full-Sample IPW and Common-Support Truncated IPW (incl. bootstrap CI and balance diagnostics)

**Panel A. Untrimmed propensity-score weighting (descriptive point estimates; no tri-state re-verdict)**

| Arm and frame | Outcome | Probe | Unweighted ΔR² (same frame) | IPW weighted ΔR² | Weighted baseline R² | Refit numerical bandwidth |
|---|---|---|---|---|---|---|
| Qwen (N=21,242, ESS=5,327) | Revenue growth | 3-axis parallel | 0.000671 | 0.000396 | 0.1297 | 1.1e-06 |
| Qwen (N=21,242, ESS=5,327) | Revenue growth | 4-axis parallel | 0.000712 | 0.000686 | 0.1297 | 1.5e-06 |
| Qwen (N=21,242, ESS=5,327) | ROE | 3-axis parallel | 0.001122 | 0.001425 | 0.3531 | 5.5e-06 |
| Qwen (N=21,242, ESS=5,327) | ROE | 4-axis parallel | 0.001128 | 0.001487 | 0.3531 | 3.3e-06 |
| Qwen (N=21,242, ESS=5,327) | Gross margin | 3-axis parallel | 0.000068 | 0.000124 | 0.8912 | 6.9e-07 |
| Qwen (N=21,242, ESS=5,327) | Gross margin | 4-axis parallel | 0.000068 | 0.000125 | 0.8912 | 6.6e-07 |
| Two-model (N=21,255, ESS=5,333) | Revenue growth | 3-axis parallel | 0.000514 | 0.000338 | 0.1298 | 1.7e-06 |
| Two-model (N=21,255, ESS=5,333) | Revenue growth | 4-axis parallel | 0.000565 | 0.000698 | 0.1298 | 4.5e-06 |
| Two-model (N=21,255, ESS=5,333) | ROE | 3-axis parallel | 0.001140 | 0.002036 | 0.3527 | 1.9e-07 |
| Two-model (N=21,255, ESS=5,333) | ROE | 4-axis parallel | 0.001157 | 0.002162 | 0.3527 | 3.8e-06 |
| Two-model (N=21,255, ESS=5,333) | Gross margin | 3-axis parallel | 0.000063 | 0.000151 | 0.8912 | 9.3e-07 |
| Two-model (N=21,255, ESS=5,333) | Gross margin | 4-axis parallel | 0.000070 | 0.000156 | 0.8912 | 8.9e-07 |

Note: weights come from the Logit propensity model for "has MD&A text" (pseudo-R² = 0.635, max weight after 1%/99% trimming 152.7). Refit/solver-induced numerical bandwidth of weighted ΔR² is at most 5.5×10⁻⁶, so weighted point shifts are not numerical optimization noise.

**Panel B. IPW weighted increments, cluster bootstrap CI and size balance under common-support truncation**

| Common-support region / outcome | N and ESS/N (1/p → 95th-percentile weight trimming) | SIZE SMD (before → after 1/p / after trimming) | 1/p weighted ΔR² [95% CI] | 95th-percentile trimmed ΔR² [95% CI] |
|---|---|---|---|---|
| Common-support overlap \| Revenue growth | N=21219; ESS/N 25.5%→98.5%; max w 152.68→1.51 | SIZE SMD: 0.180→-0.011／0.111 | 0.000199 [0.000001,0.000864] | 0.000105 [0.000000,0.000464] |
| Common-support overlap \| ROE | N=21219; ESS/N 25.5%→98.5%; max w 152.68→1.51 | SIZE SMD: 0.180→-0.011／0.111 | 0.000163 [0.000000,0.001059] | 0.000077 [0.000001,0.000366] |
| Common-support overlap \| Gross margin | N=21219; ESS/N 25.5%→98.5%; max w 152.68→1.51 | SIZE SMD: 0.180→-0.011／0.111 | 0.000103 [0.000027,0.000211] | 0.000065 [0.000015,0.000152] |
| PS[0.1,0.9] \| Revenue growth | N=6154; ESS/N 83.3%→96.2%; max w 9.44→2.13 | SIZE SMD: 0.309→0.177／0.238 | 0.000125 [0.000000,0.001293] | 0.000167 [0.000000,0.001321] |
| PS[0.1,0.9] \| ROE | N=6154; ESS/N 83.3%→96.2%; max w 9.44→2.13 | SIZE SMD: 0.309→0.177／0.238 | 0.000535 [0.000007,0.001773] | 0.000414 [0.000002,0.001435] |
| PS[0.1,0.9] \| Gross margin | N=6154; ESS/N 83.3%→96.2%; max w 9.44→2.13 | SIZE SMD: 0.309→0.177／0.238 | 0.000173 [0.000023,0.000506] | 0.000170 [0.000021,0.000448] |
| PS[0.2,0.8] \| Revenue growth | N=2730; ESS/N 90.0%→94.5%; max w 4.98→2.71 | SIZE SMD: 0.321→0.225／0.249 | 0.000331 [0.000001,0.002773] | 0.000347 [0.000002,0.002721] |
| PS[0.2,0.8] \| ROE | N=2730; ESS/N 90.0%→94.5%; max w 4.98→2.71 | SIZE SMD: 0.321→0.225／0.249 | 0.000489 [0.000003,0.002515] | 0.000453 [0.000002,0.002566] |
| PS[0.2,0.8] \| Gross margin | N=2730; ESS/N 90.0%→94.5%; max w 4.98→2.71 | SIZE SMD: 0.321→0.225／0.249 | 0.000195 [0.000007,0.000701] | 0.000182 [0.000004,0.000707] |

Note: the estimand is the average text-firm-year relationship within each common-support subpopulation; the propensity model is identical to Table S7 (Logit pseudo-R² = 0.635; support region [0.0065, 1.0000], etc.). The SMD reference distribution is the unweighted distribution of all K firm-years within each common-support interval [lo, hi] (mathematically the trimmed marginal population targeted by 1/p weights); SIZE SMD narrows under all three `1/p` schemes (0.180→−0.011, 0.309→0.177, 0.321→0.225), 95th-percentile weight trimming cuts max weight from 152.7 to about 1.5–2.8 and raises ESS/N to 94%–98%, but residual size SMD remains about 0.11–0.25. All ΔR² and CIs come from 500 firm-cluster bootstrap resamples: each resample draws whole firm clusters within the trimmed subsample and refits WLS with weights held fixed (propensity model not re-estimated), so intervals reflect sampling uncertainty given the weights (excluding propensity-estimation error); interpretation focuses on whether conclusions change sign.

Three-axis parallel weighted point estimates within the common support are also recorded in `../data/rev3_v2_ipw_common_support.csv` (incl. ROE parallel point estimates and CI); within-support balance SMD (for LEVERAGE and Fin) in `../data/rev3_v2_ipw_balance_vs_fullk.csv`.

---

## Table S8. Full Details for Size Stratification, Firm Fixed Effects, and Interactions/Nonlinearity

**Panel A. Size-stratified (tertiles and quintiles) unweighted L2 increment full table**

| Size stratum / outcome | N | Within-stratum RDI ΔR² | L2 3-axis total ΔR² [95% CI] | MDE₈₀ | Main-bound / within-stratum relative-bound verdict |
|---|---|---|---|---|---|
| Tertile small \| Revenue growth | 5266 | 0.020649 | 0.000044 [0.000000,0.001015] | 0.001389 | T1 sufficient／T1 sufficient (δ=0.002065) |
| Tertile small \| ROE | 5266 | 0.006210 | 0.000056 [0.000000,0.000629] | 0.000892 | T1 sufficient／T3 (δ=0.000621) |
| Tertile small \| Gross margin | 5266 | 0.001343 | 0.000247 [0.000060,0.000608] | 0.000192 | T1 sufficient／T3 (δ=0.000134) |
| Tertile mid \| Revenue growth | 7899 | 0.015752 | 0.000132 [0.000001,0.000919] | 0.000879 | T1 sufficient／T1 sufficient (δ=0.001575) |
| Tertile mid \| ROE | 7899 | 0.002844 | 0.000028 [0.000000,0.000409] | 0.000600 | T1 sufficient／T3 (δ=0.000284) |
| Tertile mid \| Gross margin | 7899 | 0.000127 | 0.000024 [0.000000,0.000129] | 0.000101 | T1 sufficient／T3 (δ=0.000013) |
| Tertile large \| Revenue growth | 8077 | 0.010932 | 0.000022 [0.000000,0.000623] | 0.000831 | T1 sufficient／T1 sufficient (δ=0.001093) |
| Tertile large \| ROE | 8077 | 0.000910 | 0.000118 [0.000001,0.000777] | 0.000599 | T1 sufficient／T3 (δ=0.000091) |
| Tertile large \| Gross margin | 8077 | 0.000144 | 0.000015 [0.000000,0.000123] | 0.000101 | T1 sufficient／T3 (δ=0.000014) |
| Quintile Q1 smallest \| Revenue growth | 2362 | 0.019758 | 0.000048 [0.000000,0.002238] | 0.003113 | T3／T3 (δ=0.001976) |
| Quintile Q1 smallest \| ROE | 2362 | 0.008067 | 0.000058 [0.000000,0.002086] | 0.002061 | T3／T3 (δ=0.000807) |
| Quintile Q1 smallest \| Gross margin | 2362 | 0.001602 | 0.000627 [0.000112,0.001505] | 0.000445 | T1 sufficient／T3 (δ=0.000160) |
| Quintile Q5 largest \| Revenue growth | 4806 | 0.005272 | 0.000026 [0.000000,0.001187] | 0.001405 | T1 sufficient／T3 (δ=0.000527) |
| Quintile Q5 largest \| ROE | 4806 | 0.001062 | 0.000240 [0.000001,0.001274] | 0.000938 | T1 sufficient／T3 (δ=0.000106) |
| Quintile Q5 largest \| Gross margin | 4806 | 0.000002 | 0.000007 [0.000000,0.000149] | 0.000178 | T1 sufficient／T3 (δ=0.000000) |

Note: within each year, observations are grouped by `SIZE_w` tertiles (small/mid/large) or quintiles (smallest Q1/largest Q5) and B1 baseline regressions run (Fin, ln_chars, 5 controls, industry and year FE); 500 firm-cluster bootstraps. The within-stratum relative bound δ = 0.1 × within-stratum RDI ΔR²; verdicts use unrounded values. In the smallest quintile sample size drops to about 2,360, raising YSTZ and ROE MDE₈₀ above δ_main and yielding T3.

**Panel B. Firm + year two-way fixed effects within ΔR², partial R² and joint Wald full detail (all specification rows)**

| Y | Baseline spec | Probe | N | Within R2_base | Within ΔR² (share of two-way TSS) | Partial R² (baseline residual SSR drop) | Wald_chi2 | p_Wald |
|---|---|---|---|---|---|---|---|---|
| YSTZ | Baseline excl. RDI (Fin+length+controls) | L2 3-axis composite (total) | 21242 | 0.076521 | 0.000013 | 0.000014 | 0.14 | 0.708388 |
| YSTZ | Baseline excl. RDI (Fin+length+controls) | L2 3-axis parallel | 21242 | 0.076521 | 0.000156 | 0.000169 | 1.79 | 0.617692 |
| YSTZ | Baseline excl. RDI (Fin+length+controls) | RDI single column | 21242 | 0.076521 | 0.032666 | 0.035372 | 139.95 | 0.000000 |
| YSTZ | Baseline incl. RDI (Fin+RDI+length+controls) | L2 3-axis composite (total) | 21242 | 0.109187 | 0.000003 | 0.000003 | 0.03 | 0.864512 |
| YSTZ | Baseline incl. RDI (Fin+RDI+length+controls) | L2 3-axis parallel | 21242 | 0.109187 | 0.000216 | 0.000243 | 2.6 | 0.456705 |
| ROE | Baseline excl. RDI (Fin+length+controls) | L2 3-axis composite (total) | 21242 | 0.050187 | 0.000017 | 0.000018 | 0.2 | 0.656701 |
| ROE | Baseline excl. RDI (Fin+length+controls) | L2 3-axis parallel | 21242 | 0.050187 | 0.000031 | 0.000033 | 0.35 | 0.950717 |
| ROE | Baseline excl. RDI (Fin+length+controls) | RDI single column | 21242 | 0.050187 | 0.000546 | 0.000575 | 4.75 | 0.029361 |
| ROE | Baseline incl. RDI (Fin+RDI+length+controls) | L2 3-axis composite (total) | 21242 | 0.050733 | 0.000015 | 0.000016 | 0.17 | 0.676727 |
| ROE | Baseline incl. RDI (Fin+RDI+length+controls) | L2 3-axis parallel | 21242 | 0.050733 | 0.000026 | 0.000028 | 0.29 | 0.961309 |
| XSMLL | Baseline excl. RDI (Fin+length+controls) | L2 3-axis composite (total) | 21242 | 0.131820 | 0.000073 | 0.000084 | 1.14 | 0.285424 |
| XSMLL | Baseline excl. RDI (Fin+length+controls) | L2 3-axis parallel | 21242 | 0.131820 | 0.000132 | 0.000152 | 2.03 | 0.566661 |
| XSMLL | Baseline excl. RDI (Fin+length+controls) | RDI single column | 21242 | 0.131820 | 0.000823 | 0.000948 | 3.71 | 0.053976 |
| XSMLL | Baseline incl. RDI (Fin+RDI+length+controls) | L2 3-axis composite (total) | 21242 | 0.132643 | 0.000078 | 0.000090 | 1.23 | 0.267879 |
| XSMLL | Baseline incl. RDI (Fin+RDI+length+controls) | L2 3-axis parallel | 21242 | 0.132643 | 0.000148 | 0.000170 | 2.27 | 0.518401 |
| YSTZ | Baseline excl. RDI (Fin+controls) | L0 3-variable parallel | 21086 | 0.070051 | 0.033107 | 0.035601 | 166.84 | 0.000000 |
| YSTZ | Baseline excl. RDI (Fin+controls) | L0 equal-weight z composite (1 column) | 21086 | 0.070051 | 0.008409 | 0.009042 | 52.23 | 0.000000 |
| YSTZ | Baseline excl. RDI (Fin+controls) | RDI single column | 21051 | 0.070051 | 0.029511 | 0.031734 | 99.93 | 0.000000 |
| ROE | Baseline excl. RDI (Fin+controls) | L0 3-variable parallel | 21017 | 0.086884 | 0.000152 | 0.000166 | 1.64 | 0.649736 |
| ROE | Baseline excl. RDI (Fin+controls) | L0 equal-weight z composite (1 column) | 21017 | 0.086884 | 0.000091 | 0.000100 | 0.71 | 0.398271 |
| ROE | Baseline excl. RDI (Fin+controls) | RDI single column | 20982 | 0.086884 | 0.004181 | 0.004579 | 3.81 | 0.050981 |
| XSMLL | Baseline excl. RDI (Fin+controls) | L0 3-variable parallel | 21085 | 0.168027 | 0.002784 | 0.003346 | 18.59 | 0.000332 |
| XSMLL | Baseline excl. RDI (Fin+controls) | L0 equal-weight z composite (1 column) | 21085 | 0.168027 | 0.001504 | 0.001807 | 11.01 | 0.000907 |
| XSMLL | Baseline excl. RDI (Fin+controls) | RDI single column | 21050 | 0.168027 | 0.006921 | 0.008319 | 9.23 | 0.002381 |
| YSTZ | Baseline incl. RDI (Fin+RDI+controls) | L0 3-variable parallel | 21051 | 0.097889 | 0.028340 | 0.031415 | 160.51 | 0.000000 |
| YSTZ | Baseline incl. RDI (Fin+RDI+controls) | L0 equal-weight z composite (1 column) | 21051 | 0.097889 | 0.005442 | 0.006032 | 36.24 | 0.000000 |
| ROE | Baseline incl. RDI (Fin+RDI+controls) | L0 3-variable parallel | 20982 | 0.087609 | 0.000156 | 0.000171 | 1.7 | 0.637062 |
| ROE | Baseline incl. RDI (Fin+RDI+controls) | L0 equal-weight z composite (1 column) | 20982 | 0.087609 | 0.000047 | 0.000052 | 0.37 | 0.540784 |
| XSMLL | Baseline incl. RDI (Fin+RDI+controls) | L0 3-variable parallel | 21050 | 0.170158 | 0.001904 | 0.002294 | 12.67 | 0.005416 |
| XSMLL | Baseline incl. RDI (Fin+RDI+controls) | L0 equal-weight z composite (1 column) | 21050 | 0.170158 | 0.001043 | 0.001257 | 7.83 | 0.005150 |

Note: exported in full from the reproducibility file `rev3_v2_firm_fe_exact.csv` (all 30 rows incl. the RDI-without-RDI baseline reference, the L0 controls under the baseline excluding RDI, and dual-row baselines not expanded in main-text Table 7 Panel B); the 3-axis parallel block p values under the RDI-inclusive baseline are 0.457／0.961／0.518; within estimation N = 21,242 (4,800 firms); firm-cluster SE and degrees of freedom are given natively by `PanelOLS`, two-way TSS is exactly absorbed by `pyhdfe`.

**Panel C. Interaction and quadratic nonlinearity: full coefficients, cluster SE and incremental ΔR²**

| Y | Test | Term | N | coef | SE_cluster | t | p | Incremental ΔR² |
|---|---|---|---|---|---|---|---|---|
| YSTZ | Synergy: RDI×F2 specificity | int_RDI_F2 | 21242 | -0.2315 | 0.294 | -0.79 | 0.431 | 3.1e-05 |
| YSTZ | Synergy: RDI×3-axis total | int_RDI_L2 | 21242 | -0.4463 | 0.2752 | -1.62 | 0.10481 | 0.000155 |
| YSTZ | Nonlinearity: RDI squared | z_RDI_sq | 21255 | -0.1188 | 0.1615 | -0.74 | 0.46202 | 4.1e-05 |
| ROE | Synergy: RDI×F2 specificity | int_RDI_F2 | 21242 | 0.0335 | 0.1131 | 0.3 | 0.76678 | 2e-06 |
| ROE | Synergy: RDI×3-axis total | int_RDI_L2 | 21242 | 0.0246 | 0.1134 | 0.22 | 0.82845 | 2e-06 |
| ROE | Nonlinearity: RDI squared | z_RDI_sq | 21255 | -0.0244 | 0.0622 | -0.39 | 0.69493 | 6e-06 |
| XSMLL | Synergy: RDI×F2 specificity | int_RDI_F2 | 21242 | 0.034 | 0.0715 | 0.48 | 0.63472 | 2e-06 |
| XSMLL | Synergy: RDI×3-axis total | int_RDI_L2 | 21242 | -0.0053 | 0.0634 | -0.08 | 0.93385 | 0.0 |
| XSMLL | Nonlinearity: RDI squared | z_RDI_sq | 21255 | -0.0572 | 0.0317 | -1.8 | 0.07118 | 2.6e-05 |

Note: interaction/nonlinearity tests use baseline B1 plus `RDI` (`Fin` + `ln_chars` + 5 controls + industry and year FE); RDI, F2 and the 3-axis total are first within-year z-scored before forming interaction and squared terms; firm-cluster SE; data file `rev3_interactions.csv`.
