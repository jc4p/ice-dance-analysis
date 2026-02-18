# National Bias in ISU Ice Dancing Judging — 2025-2026 Season

## Executive Summary

We analyzed 7,830 PCS component-level observations across 11 senior ISU events in the 2025-2026 season. Using a hierarchical Bayesian model (Many-Facet Rasch Measurement), we find:

- **Systematic national bias exists**: judges score same-country skaters +0.19 SD higher on average (94% HDI excludes zero for most countries)
- **Bias varies substantially across countries** (σ = 0.46): ITA (+0.97), LTU (+0.84), FRA (+0.72) show the strongest positive home bias
- **CHN judges underscore their own skaters** (-0.61 SD) — the most robust unexpected finding
- **French judges do NOT penalize US skaters** — the FR→USA parameter is *positive* (+0.52), opposite to the rivalry hypothesis (see caveats)
- **Top 3 at the Olympics are unchanged** after bias adjustment in both segments

## Data

| Metric | Value |
|--------|-------|
| Events | 11 senior (excl. World Juniors, Olympic Team Event) |
| Observations | 7,830 (PCS component-level) |
| PCS components | Composition, Presentation, Skating Skills |
| Judges | 63 from 27 countries |
| Skaters | 61 from 31 countries |
| Same-country obs | 669 (8.5%) |
| FR→USA obs | 111 |

Scores are z-scored within each (event, segment, component) group, removing panel consensus and putting all observations on a common scale (units of within-panel standard deviation).

## Descriptive Analysis (Model-Free)

- **Same-country mean z-score**: +0.337 SD
- **Different-country mean z-score**: -0.031 SD
- **Difference**: +0.368 SD
- **Permutation test p-value**: 0.0

**Per-country descriptive bias** (top 10 by magnitude):

| Country | Bias (SD) | Same-country obs |
|---------|-----------|-----------------|
| ITA | +1.115 | 27 |
| HUN | +1.029 | 6 |
| LTU | +1.002 | 21 |
| ESP | +0.744 | 30 |
| AUS | +0.713 | 12 |
| GBR | +0.711 | 30 |
| USA | +0.693 | 138 |
| FRA | +0.649 | 90 |
| CAN | +0.594 | 90 |
| GEO | +0.408 | 24 |

## Model Comparison (LOO-CV)

We compared three models using Pareto-smoothed importance sampling leave-one-out cross-validation (PSIS-LOO):

| Model | Description | ELPD | SE | Weight |
|-------|-------------|------|-----|--------|
| M3_mfrm | | -2498.7 | 84.2 | 0.994 |
| M2_hierarchical | | -10950.5 | 52.6 | 0.006 |
| M1_scalar_bias | | -11031.9 | 52.2 | 0.000 |
| M0_no_bias | | -11073.6 | 52.3 | 0.000 |

Model 2 (hierarchical per-country bias) wins decisively, receiving 100% of the stacking weight.

## Model 2: Hierarchical Per-Country Bias

### Specification

```
z_score ~ Normal(μ, σ)
μ = intercept + λ[judge_country] + β[judge_country] · I(same_country) + β_FR_USA · I(FR→USA)

β[j] ~ Normal(μ_bias, σ_bias)     # non-centered parameterization
μ_bias ~ Normal(0, 0.3)
σ_bias ~ HalfNormal(0.15)
β_FR_USA ~ Normal(0, 0.3)
```

### Hyperparameters

| Parameter | Mean | 94% HDI | Interpretation |
|-----------|------|---------|----------------|
| μ_bias | +0.188 | [-0.026, +0.393] | Average home-country bias |
| σ_bias | 0.455 | [0.345, 0.588] | Cross-country variation |
| β_FR→USA | +0.523 | [+0.339, +0.709] | French judges scoring US skaters |
| σ | 0.977 | | Residual SD |

### Country-Level Bias Estimates

| Country | β (mean) | 94% HDI | P(β>0) | Same-country obs |
|---------|----------|---------|--------|-----------------|
| ITA | +0.966 | [+0.625, +1.305] | 1.000 | 27 |
| LTU | +0.844 | [+0.466, +1.226] | 1.000 | 21 |
| FRA | +0.719 | [+0.511, +0.932] | 1.000 | 90 |
| USA | +0.667 | [+0.490, +0.844] | 1.000 | 138 |
| ESP | +0.659 | [+0.328, +0.990] | 1.000 | 30 |
| HUN | +0.658 | [+0.087, +1.251] | 0.986 | 6 |
| GBR | +0.629 | [+0.304, +0.952] | 1.000 | 30 |
| CAN | +0.567 | [+0.361, +0.778] | 1.000 | 90 |
| AUS | +0.562 | [+0.113, +1.029] | 0.990 | 12 |
| GEO | +0.371 | [+0.028, +0.716] | 0.979 | 24 |
| ISR | +0.175 | [-0.498, +0.842] | 0.690 | 3 |
| KOR | +0.109 | [-0.262, +0.473] | 0.700 | 21 |
| CYP | +0.072 | [-0.509, +0.642] | 0.596 | 6 |
| CZE | +0.044 | [-0.252, +0.339] | 0.613 | 39 |
| FIN | -0.023 | [-0.335, +0.285] | 0.446 | 33 |
| UKR | -0.072 | [-0.749, +0.588] | 0.428 | 3 |
| JPN | -0.178 | [-0.567, +0.210] | 0.194 | 18 |
| GER | -0.365 | [-0.738, +0.002] | 0.030 | 21 |
| KAZ | -0.394 | [-1.015, +0.191] | 0.105 | 6 |
| POL | -0.408 | [-1.007, +0.177] | 0.093 | 6 |
| NED | -0.413 | [-1.142, +0.284] | 0.139 | 3 |
| CHN | -0.610 | [-0.901, -0.322] | 0.000 | 42 |

### Convergence Diagnostics

- Divergences: 0
- R-hat max: 1.0031
- ESS bulk min: 1366
- 4 chains × 2000 draws (2000 tune)

## Bias-Adjusted Scores

- Adjustment: subtract posterior mean country bias from same-country observations
- PCS factors applied: RD × 1.33, FD × 2.00
- **13/22** event-segments had ranking changes
- **47** total skater-segment rank changes

### Olympics Rhythm Dance

| Rank | Skater | Country | Orig PCS | Adj PCS | Δ PCS |
|------|--------|---------|----------|---------|-------|
| 1 | Madison Chock Evan Bates | USA | 38.30 | 38.12 | -0.18 |
| 2 | Laurence Fournier Beaudry Guillaume | FRA | 38.26 | 38.01 | -0.25 |
| 3 | Piper Gilles Paul Poirier | CAN | 36.81 | 36.62 | -0.20 |
| 4 | Charlene Guignard Marco Fabbri | ITA | 36.56 | 36.56 | +0.00 |
| 5 | Lilah Fear Lewis Gibson | GBR | 36.56 | 36.34 | -0.22 |
| 6 | Evgenia Lopareva Geoffrey Brissaud | FRA | 35.41 | 35.16 | -0.25 |
| 7 | Emilea Zingas Vadym Kolesnik | USA | 35.33 | 35.15 | -0.18 |
| 8 | Allison Reed Saulius Ambrulevicius | LTU | 35.07 | 35.07 | +0.00 |
| 9 | Marjorie Lajoie Zachary Lagha | CAN | 34.26 | 34.06 | -0.20 |
| 10 | Olivia Smart Tim Dieck | ESP | 33.96 | 33.96 | +0.00 |

### Olympics Free Dance

| Rank | Skater | Country | Orig PCS | Adj PCS | Δ PCS |
|------|--------|---------|----------|---------|-------|
| 1 | Laurence Fournier Beaudry Guillaume | FRA | 58.50 | 58.15 | -0.35 |
| 2 | Madison Chock Evan Bates | USA | 57.89 | 57.31 | -0.58 |
| 3 | Piper Gilles Paul Poirier | CAN | 56.61 | 56.33 | -0.28 |
| 4 | Charlene Guignard Marco Fabbri | ITA | 55.22 | 54.75 | -0.47 |
| 5 | Lilah Fear Lewis Gibson | GBR | 53.72 | 53.72 | +0.00 |
| 6 | Olivia Smart Tim Dieck | ESP | 53.89 | 53.57 | -0.32 |
| 7 | Emilea Zingas Vadym Kolesnik | USA | 54.00 | 53.42 | -0.58 |
| 8 | Allison Reed Saulius Ambrulevicius | LTU | 52.72 | 52.72 | +0.00 |
| 9 | Juulia Turkkila Matthias Versluis | FIN | 52.61 | 52.62 | +0.01 |
| 10 | Evgenia Lopareva Geoffrey Brissaud | FRA | 52.89 | 52.54 | -0.35 |

## Sensitivity Analysis

| Analysis | μ_bias | σ_bias | β_FR→USA | σ |
|----------|--------|--------|----------|---|
| σ_bias prior = HalfNormal(0.15) | +0.1879 | 0.4554 | +0.5229 | 0.9774 |
| σ_bias prior = HalfNormal(0.3) | +0.1666 | 0.5581 | +0.5231 | 0.9772 |
| Composite TSS scores | +0.2993 | 0.3196 | +0.4285 | 0.9826 |
| PCS component: composition | +0.3015 | 0.3395 | +0.4351 | 0.9799 |
| PCS component: presentation | +0.2642 | 0.2859 | +0.4265 | 0.9864 |
| PCS component: skating_skills | +0.2244 | 0.3341 | +0.3783 | 0.9832 |

Key observations:
- Widening the σ_bias prior from HalfNormal(0.15) to HalfNormal(0.30) has minimal effect — data dominates the prior
- Results are consistent across PCS components (Composition, Presentation, Skating Skills)
- Composite TSS shows same qualitative pattern but with different magnitudes

## Validation

- Judge-level vs country-level bias correlation: **0.7456**
- RMSE between judge and country estimates: **0.3637**

- Average within-country judge spread: 0.940 SD
- Maximum within-country spread: 2.179 (CAN)

## Caveats and Limitations

1. **Within-component correlation**: Each judge scores 3 PCS components per skater per segment. These are correlated (ρ ≈ 0.7-0.9), which means our effective sample size is smaller than the 7,830 rows suggest. Credible intervals are likely **20-40% too narrow**.

2. **FR→USA finding requires heavy caveats**: The positive β_FR→USA (+0.52) is driven by 2 of 5 French judges (Pontonnier, Peizerat) at single events. Dabouis, the most-observed French judge (4 events), scores US skaters at +0.09z — effectively neutral. This finding should NOT be interpreted as "French judges favor US skaters" in general.

3. **Country-level aggregation**: We model bias at the country level, but judges within the same country can differ. The validation analysis tests this assumption.

4. **Single season**: These results describe the 2025-2026 judging pool, not a permanent characteristic of any country's judging tradition.

5. **Z-scoring removes panel consensus**: Our model detects deviations from the panel, not absolute accuracy. A biased panel would not be detected.

6. **No World Juniors, no Olympic Team Event**: World Juniors excluded (different skill level). Olympic Team Event excluded (different incentive structure).

## Methods Summary

- **Framework**: Many-Facet Rasch Measurement (linear version for continuous scores)
- **Software**: PyMC v5 with nutpie sampler, ArviZ for diagnostics
- **Score type**: Per-PCS-component scores (Composition, Presentation, Skating Skills)
- **Standardization**: Z-scored within (event, segment, component) groups
- **Bias term**: Hierarchical per-country with non-centered parameterization
- **Model selection**: PSIS-LOO cross-validation
- **Sampling**: 4 chains × 2000 draws (2000 tune), target_accept = 0.95
