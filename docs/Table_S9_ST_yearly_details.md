# Table S9 Year-by-Year ΔAUC Details for the Shenzhen ST Credit Sample (2021–2024)

Corresponds to the ST credit boundary in manuscript §4.3 (external prediction). The estimation population is Shenzhen Stock Exchange 00/30 firm-years that are not ST in year t; the outcome is newly ST in t+1 (`new_st_t1`). The logit model includes Fin + 5 financial controls, industry dummies, class-weight balancing, and standardized features. All values are taken directly from the `sub = L2` subframe of `l2_auc_sem.csv`; yearly ΔAUC and standard errors use DeLong paired covariance. The manuscript's pooled 3-axis parallel test (FE and RE both +0.0153, SE 0.0050, pooled MDE₈₀ = 0.0139, I² = 0) is obtained by pooling the four `L2p_vs_Fin` rows of this table.

| Arm (code column) | Test year | Firm-year n | Positive cases | ΔAUC | SE | 95% CI | MDE₈₀ |
|---|---|---|---|---|---|---|---|
| 3-axis composite vs Fin | 2021 | 2,252 | 16 | -0.0115 | 0.0107 | [-0.0325, +0.0094] | 0.0299 |
| 3-axis composite vs Fin | 2022 | 2,427 | 10 | -0.0104 | 0.0074 | [-0.0249, +0.0041] | 0.0207 |
| 3-axis composite vs Fin | 2023 | 2,554 | 30 | +0.0002 | 0.0019 | [-0.0035, +0.0039] | 0.0053 |
| 3-axis composite vs Fin | 2024 | 2,568 | 43 | +0.0042 | 0.0025 | [-0.0007, +0.0090] | 0.0069 |
| 3-axis composite vs RDI | 2021 | 2,252 | 16 | -0.0087 | 0.0115 | [-0.0312, +0.0139] | 0.0323 |
| 3-axis composite vs RDI | 2022 | 2,427 | 10 | -0.0172 | 0.0109 | [-0.0386, +0.0042] | 0.0306 |
| 3-axis composite vs RDI | 2023 | 2,554 | 30 | +0.0006 | 0.0014 | [-0.0022, +0.0034] | 0.0040 |
| 3-axis composite vs RDI | 2024 | 2,568 | 43 | +0.0037 | 0.0022 | [-0.0006, +0.0081] | 0.0063 |
| 3-axis parallel vs Fin | 2021 | 2,252 | 16 | -0.0004 | 0.0207 | [-0.0410, +0.0401] | 0.0580 |
| 3-axis parallel vs Fin | 2022 | 2,427 | 10 | +0.0359 | 0.0178 | [+0.0009, +0.0709] | 0.0500 |
| 3-axis parallel vs Fin | 2023 | 2,554 | 30 | +0.0060 | 0.0116 | [-0.0167, +0.0287] | 0.0325 |
| 3-axis parallel vs Fin | 2024 | 2,568 | 43 | +0.0167 | 0.0060 | [+0.0049, +0.0285] | 0.0168 |
| Legacy entropy-weighted index Innov vs Fin | 2021 | 2,252 | 16 | -0.0035 | 0.0018 | [-0.0071, +0.0001] | 0.0051 |
| Legacy entropy-weighted index Innov vs Fin | 2022 | 2,427 | 10 | +0.0081 | 0.0035 | [+0.0011, +0.0150] | 0.0099 |
| Legacy entropy-weighted index Innov vs Fin | 2023 | 2,554 | 30 | +0.0006 | 0.0051 | [-0.0095, +0.0107] | 0.0144 |
| Legacy entropy-weighted index Innov vs Fin | 2024 | 2,568 | 43 | -0.0117 | 0.0051 | [-0.0217, -0.0018] | 0.0142 |
| R&D intensity RDI vs Fin | 2021 | 2,252 | 16 | +0.0094 | 0.0055 | [-0.0014, +0.0203] | 0.0155 |
| R&D intensity RDI vs Fin | 2022 | 2,427 | 10 | +0.0127 | 0.0044 | [+0.0041, +0.0214] | 0.0123 |
| R&D intensity RDI vs Fin | 2023 | 2,554 | 30 | -0.0041 | 0.0103 | [-0.0244, +0.0161] | 0.0290 |
| R&D intensity RDI vs Fin | 2024 | 2,568 | 43 | -0.0121 | 0.0049 | [-0.0217, -0.0026] | 0.0136 |

Machine-readable file: `data/Table_S9_ST_yearly_auc.csv` (for the `arm` code-column mapping see `l2_auc_sem.csv`).
