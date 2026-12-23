# Model Card and Inference Environment (weight-package hashes included)

## 1. Actually Loaded Weight Packages and Hashes (locally measured and re-verified SHA-256)

### Primary model: Qwen4-35B-A3B (port 8080)
- Architecture: Qwen4-35B-A3B (MoE).
- Loaded file: `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated.basalt` (Basalt proprietary weight-package format).
- Upstream source: `raghualgt/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-Basalt` (GSQ-RCO IQ3_XXS quantization, an abliterated community-packed variant).
- File size in bytes: `29,993,277,821` (matches local measurement).
- SHA-256 (locally measured): `99aab867907b4c5de44379e5889889e05c422881235f152a55afebac7f2c737e` (matches the value recorded in the config comment).
- Scoring launch config: `basalt_config.json` (launched via `start-basalt.bat` → `launch-basalt.ps1`); local config snapshot at `config_snapshot/basalt_config.json`: max-context 262,144, kv = int8, max-running = 1, listening on 127.0.0.1:8080.
- Config file SHA-256: `d58eff9c31ff39c4ab9ba78d09b73cb4f2dac8ef628ccd2b22d93a0006526555` (1,312 bytes).
- Note: the `model` field in scoring logs is recorded as the label `Qwen4-35B-A3B`; the actual weights are pinned by this card's `.basalt` package and SHA-256.

### Control model: Gemma-4-26B-A4B (port 8081)
- Architecture: Gemma-4-26B-A4B-it (MoE instruction-tuned).
- Loaded file: `Gemma-4-26B-A4B-it-NVFP4-F8.basalt`.
- Upstream source: `Gemma-4-26B-A4B-it-NVFP4-F8.basalt` in the `jesdga/Gemma-4-Basalt` repository (NVFP4-F8 precision).
- File size in bytes: `18,425,226,881` (matches local measurement).
- SHA-256 (locally measured): `47b5c5a4fcabee663544a4a6b1f7551bfe780b4925b02b6f1cd0ff5ae8e2db9d` (matches the value recorded in the config comment).
- Scoring launch config: `basalt_config_gemma.json`, snapshot at `config_snapshot/basalt_config_gemma.json`: max-context 16,384, kv = fp8, max-running = 4, vision disabled (text scoring), listening on 127.0.0.1:8081.
- Config file SHA-256: `8d56848069b4c5d455e2fbecc771526f256e9afd2162686edbdf463c03f8e47e` (940 bytes).

## 2. Inference Engine and Hardware Verification

- Inference engine: Basalt **v0.7.3** (Windows x64), executable `bin/basalt.exe`.
  - `basalt.exe` size: `207,666,688` bytes; SHA-256: `b9ce4f2bd8db5d112fc70c30b2b3d4a351313f7f55e7624bebd6684b991738c9`.
- Version lock evidence: paths in the full-scoring scripts `l2_qwen4.py` and `l2_gemma.py` and the launcher `start-basalt.bat` all point to the `v0.7.3` installation; the v0.10.0 directory later unpacked on the same machine was used only for early Inkling control tests, never changed the scripts' default path, and did not participate in the full Qwen and Gemma scoring for this paper.
- Hardware: a local server equipped with 8 NVIDIA RTX 5060 Ti (16 GB each) GPUs; the two models listen on separate ports (8080 / 8081) as independent instances; no cloud API was used.

## 3. Generation Parameters

- temperature = 0; max_tokens = 1,500; reasoning_effort = "none"; input segment cap 9,000 characters.
- Prompt: v2 (see `../prompts/PROMPT_v2_relative_bands.txt` and the `PROMPT_V2` constant in `../scripts/l2_common.py`).

## 4. Reproduction Script and Intermediate-Data Index by Manuscript Module

To keep the manuscript readable, file names and hash strings are not embedded in the main-text paragraphs; this section collects the exact script, data columns, and intermediate result tables for each module (all under this repository's `scripts/` and `data/` unless noted otherwise).

| Manuscript module (15-heading skeleton) | Reproduction scripts (`scripts/`) | Intermediate data and outputs (`data/`) |
|---|---|---|
| §3.2 L1 mechanical text lexicon construction and fiscal-year alignment | `l2_frame_l0.py`, `rev3_sample_bridge_audit.py` | `audit_l1_year_alignment.csv`; L1 raw file `innov_dict.csv` (catalog year = fiscal year + 1), length table `mda_len.csv` (fiscal-year key) |
| §3.2 L0 entropy weights and rolling training window (`year ≤ t`) | `score_rolling.py` | entropy-weight and rolling-score intermediates see README Table 3 row |
| §3.4 two-model averaging order and field reliability | `l2_divergence_ci.py`, `l2_common.py` | `l2_v2_divergence_ci.csv`, F4 cross-model consistency table |
| §4.1 H1 same-construct parallel vs. entropy/equal weighting (incl. OOS) | `summarize_rev3_partA_v2.py` | `rev3_v2_h1_same_construct_insample.csv`, `rev3_v2_h1_same_construct_oos.csv` |
| §4.1 H2 Figure 2A in-sample parallel vs. composite (CI and k/n) | `compute_h2_panelA_ci.py` | `parallel_vs_weighted.csv`, `h2_parallel_composite_ci.csv` |
| §4.1 H2 same-3-variable OOS and Figure 2B five-variable OOS DM | `oos_new.py`, `summarize_rev3_partA_v2.py` | `rev3_v2_h2_same3_oos.csv`, `bh_dm.csv`, `oos_by_year.csv` |
| §4.2 H3 main tri-state and relative bound, BH family | `l2_tost_dr2.py`, `delta_relative_sens.py`, `l2_tost_progdrop.py`, `l2_v2_reg.py` | `l2_tost_progdrop_qwen.csv`, `l2_delta_relative_sens.csv`, `l2_v2_reg_table_qwen.csv` |
| §4.3 RQ1 semantic-layer rolling out-of-sample DM | `l2_v2_reg.py`, `l2_post_qwen.py` | `l2_v2_oos_dm_qwen.csv`, `l2_oos_zleak_qwen.csv` |
| §4.3 RQ2 ST credit ΔAUC (Shenzhen 00/30 filter) | `l2_auc_sem.py` (the local structural-layer pre-filter script `h3_auc_ci.py` is not shipped; the filter rule is frozen in this script and the README) | `l2_auc_sem_pooled.csv`, `l2_auc_sem.csv`, `l2_auc_arms_pooled.csv`; historical name-change table `szse_changename.csv` (official SZSE rename records) |

## 5. L1 Lexicon Year-Alignment Audit Record (for reviewer provenance; the manuscript uses the aligned values directly)

After correcting the year alignment (catalog year − 1 = fiscal year), on the same set of 21,255 firm-years under the TEXT + length frame (same-frame R&D-intensity ΔR² = 0.016006 / 0.002761 / 0.000280), the ΔR² of L1 `innov_dict_ln` on revenue growth, ROE and gross margin is only **0.000003 / 0.000058 / 0.000004**. The earlier misaligned merge (no −1; N = 19,636 subframe) gave ΔR² = 0.000138 and was once used as the anchor for the literature-level bound δ_lit = 0.00013; that anchor is retired and the manuscript keeps only the book R&D-intensity-calibrated δ_main and δ_rel. The full before/after comparison and the 19,625→19,636 typo correction record are in [`notes_tri_state_F5_L1_audit.md`](notes_tri_state_F5_L1_audit.md) and `audit_l1_year_alignment.csv`.
