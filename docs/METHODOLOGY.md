# MFRM Judge Bias Analysis — Attack Plan

## Goal

Detect national bias in ISU ice dancing judging (2025-2026 season) using Many-Facet Rasch Measurement (MFRM) in PyMC, then produce bias-adjusted scores.

## Data Summary

- **13 senior events** (excluding World Juniors): OQE, 6× GP, GP Final, Europeans, 4CC, Olympic Team, Olympics, Worlds
- **~2,500+ observations** at composite level; **~7,500+ at PCS component level** (3 components × observations)
- **63 judges** from **27 countries**, **61 skaters** from **31 countries**
- **2 segment types**: rhythm_dance (mean 70.6, range 39-95), free_dance (mean 109.3, range 67-140)
- **~230 same-country observations** (8.4%) — USA: 46, CAN: 32, FRA: 30, CHN: 15, CZE: 13, then sparse
- **14 repeat judges** (3+ events) available for validation
- **~600/837** (72%) judge_country × skater_country pairs observed
- **Data sources**: composite TSS + per-PCS-component scores + per-element GOE (detailed scrape)

## Key Design Decisions

### Standardization: z-score within event-segment
RD and FD are on different scales (40-point gap in means). Z-score each score within its event-segment group. This:
- Puts all observations on a common scale (units of SD)
- Eliminates need for segment difficulty facet
- Removes panel consensus (dominated by skater ability), leaving judge-level deviations
- Makes prior specification straightforward

### Bias term: hierarchical per-country home-bias (not full interaction matrix)
The full 27×31 = 837 cell interaction matrix is infeasible with 2,745 obs. Instead:
- Each judge-country gets one bias parameter β_j, activated only for same-country scoring
- Hierarchical prior: β_j ~ Normal(μ_bias, σ_bias) — partial pooling
- μ_bias = overall national bias; σ_bias = cross-country variation
- Well-identified countries (USA/CAN/FRA with 30-46 same-country obs) can deviate from group mean
- Sparse countries (ISR/UKR/NED with 1 obs) shrink to μ_bias automatically

### PCS component-level modeling (primary) vs composite (fallback)
Both experts flagged that bias hides in subjective PCS, not technical GOE. We now have per-PCS-component data (Composition, Presentation, Skating Skills). **Primary analysis uses PCS component scores** — this gives ~3x more observations AND a cleaner bias signal. Composite TSS analysis as sensitivity check.

### Skater ability: omit initially with z-scored data
Z-scoring within event-segment already removes the panel consensus (which is ~95% skater ability). Including θ_s in the z-scored model adds 61 parameters that mainly capture residual variance patterns. Start without it; add in sensitivity analysis.

### Olympic Team Event: exclude from primary analysis
Structurally different incentive structure. Include in sensitivity analysis.

### World Juniors: excluded
Different skater pool and skill level. Senior events only.

### FR→USA rivalry: core analysis
The Chock/Bates underscoring hypothesis (French judges penalizing US skaters) is a core question, not just sensitivity. Include a targeted `β_FR_US · I(judge=FRA & skater=USA)` indicator in Model 2.

### Final deliverable: JSON data + publication-ready plots + markdown report

---

## Pipeline: Numbered Scripts

### `01_prepare_data.py`
Transform raw JSON into analysis-ready long-format DataFrames.

**Input**: `data/2526_detailed_scores.json`
**Output**: `data/pcs_observations.parquet` (primary), `data/tss_observations.parquet` (secondary)

**PCS observations** (primary — one row per judge × skater × segment × component):
Columns: `event, segment, judge_slug, judge_country, skater_slug, skater_country, component, raw_score, z_score, same_country, fr_judging_usa, judge_country_idx, skater_country_idx, skater_idx`

**TSS observations** (secondary — one row per judge × skater × segment):
Same columns minus `component`, using composite scores.

Steps:
1. Flatten nested JSON → long-format (one row per judge × skater × segment × component for PCS)
2. Exclude World Juniors and Olympic Team Event from primary dataset (flag, don't delete)
3. Compute z-scores within each (event, segment, component) group for PCS
4. Compute z-scores within each (event, segment) group for TSS
5. Create integer index columns for PyMC
6. Create `same_country` boolean indicator
7. Create `fr_judging_usa` indicator (judge_country=FRA & skater_country=USA)
8. Save coordinate mappings (country codes ↔ indices) alongside data

**Sanity checks**:
- z-scores should have mean ≈ 0, SD ≈ 1 within each group
- No missing values
- Verify judge-country assignments match between segments of same event
- Verify PCS component names are consistent across events

### `02_descriptive_analysis.py`
Non-model baseline analysis — mandatory before any Bayesian modeling.

**Output**: `output/descriptive_bias.json`, console summary, plots

Steps:
1. **Panel deviation analysis**: For each observation, compute `deviation = z_score - 0` (already centered). Group by same_country and compute mean deviation for same-country vs different-country. Permutation test for significance.
2. **Per-country panel deviations**: For each judge-country, compute mean deviation when scoring same-country vs different-country skaters. The difference is the crude bias estimate.
3. **Judge-country × skater-country crosstab**: Observation counts per cell. Verify no isolated subgraphs.
4. **Score distribution plots**: Histograms of z-scores overall, by segment, by event.

This gives us a transparent, model-free bias estimate to compare against the Bayesian results. If this shows nothing, the Bayesian model won't find anything either (with composite scores).

### `03_model_baseline.py`
**Model 0: No-bias baseline**

```
z_score ~ Normal(μ, σ)
μ = intercept + λ[judge_country]
```

- `intercept ~ Normal(0, 0.5)`
- `λ ~ ZeroSumNormal(σ=0.3, shape=n_judge_countries)`
- `σ ~ HalfStudentT(ν=4, σ=0.5)`

Purpose: establish baseline LOO-CV, verify convergence, confirm judge severity estimates are sensible.

**Sanity checks**:
- R-hat < 1.01 for all parameters
- ESS > 400 for all parameters
- No divergences
- λ estimates: check if known harsh/lenient judging countries match expectations
- Posterior predictive check: simulated z-scores should match observed distribution

### `04_model_simple_bias.py`
**Model 1: Same-country indicator (1 bias parameter)**

```
z_score ~ Normal(μ, σ)
μ = intercept + λ[judge_country] + γ · I(same_country)
```

- `γ ~ Normal(0, 0.3)` — the single national bias parameter

Purpose: maximum-power test of "does national bias exist at all?" Uses all 230 same-country obs.

**Key output**: posterior of γ with 94% HDI. If HDI excludes zero → evidence of systematic national bias.

**Power**: with 230 same-country obs and expected σ ≈ 0.8, detectable effect ≈ 0.1 SD (roughly 0.7-1.1 raw points).

### `05_model_hierarchical_bias.py`
**Model 2: Hierarchical per-country home-bias**

```
z_score ~ Normal(μ, σ)
μ = intercept + λ[judge_country] + β[judge_country] · I(same_country)

β_j ~ Normal(μ_bias, σ_bias)        (non-centered parameterization)
μ_bias ~ Normal(0, 0.3)
σ_bias ~ HalfNormal(0.15)
```

Non-centered implementation with FR→USA rivalry term:
```python
mu_bias = pm.Normal("mu_bias", 0, 0.3)
sigma_bias = pm.HalfNormal("sigma_bias", 0.15)
beta_raw = pm.Normal("beta_raw", 0, 1, shape=n_judge_countries)
beta = pm.Deterministic("country_bias", mu_bias + sigma_bias * beta_raw)

# FR→USA rivalry: do French judges penalize US skaters?
beta_fr_usa = pm.Normal("fr_underscoring_usa", 0, 0.3)
```

```
μ = intercept + λ[judge_country] + β[judge_country] · I(same_country) + β_FR_USA · I(judge=FRA & skater=USA)
```

Purpose: country-level bias estimates with partial pooling + specific FR→USA rivalry test. Answers "which countries' judges are most biased?" and "do French judges penalize US skaters?"

**Expected behavior**:
- USA, CAN, FRA: meaningful country-specific estimates (30-46 same-country obs)
- CHN, CZE: moderate shrinkage toward μ_bias (13-15 obs)
- HUN, KAZ, CYP, POL, ISR, UKR, NED: β_j ≈ μ_bias (1-2 obs, fully shrunk)

### `05b_model_full_interaction.py` (optional/exploratory)
**Model 3: Full interaction matrix (exploratory only)**

```
z_score ~ Normal(μ, σ)
μ = intercept + λ[judge_country] + β[judge_country, skater_country]

β ~ Normal(0, σ_β)       (non-centered, hierarchical shrinkage)
σ_β ~ HalfNormal(0.2)    (tighter than Model 2 — stronger regularization needed)
```

Purpose: explore cross-country patterns (e.g., do French judges systematically penalize US skaters?). **Present as exploratory, not confirmatory** — with ~4.5 obs per cell on average, individual cell estimates will have wide posteriors.

Sampling: `tune=3000, target_accept=0.97, nuts_sampler="nutpie"` (more demanding than Models 0-2).

### `06_model_comparison.py`
Compare Models 0, 1, 2 (and optionally 3) using LOO-CV.

```python
df_comp = az.compare({
    "no_bias": idata_m0,
    "scalar_bias": idata_m1,
    "hierarchical_bias": idata_m2,
    "full_interaction": idata_m3,  # exploratory
})
```

Model 0→1: Does national bias exist at all?
Model 1→2: Does bias vary across countries?
Model 2→3: Are there cross-country patterns beyond home-bias?

### `07_sensitivity.py`
Run Model 2 variations:
1. **Include Olympic Team Event** — does it change results?
2. **Include θ_s (skater ability)** — does controlling for residual ability patterns matter?
3. **Composite TSS scores instead of PCS components** — does the signal survive aggregation?
4. **Per-component models** — run Model 2 separately for Composition, Presentation, Skating Skills to see which component carries the bias signal

### `08_bias_adjusted_scores.py`
Produce bias-adjusted scores from Model 2 posterior.

```python
# Posterior mean bias for each observation
bias_adj = beta_mean[judge_country_idx] * same_country
adjusted_z = z_scores - bias_adj
adjusted_scores = adjusted_z * segment_std + segment_mean
```

**Output**: `output/adjusted_scores.json` — per-competition adjusted rankings and scores.

Also compute:
- Which competitions had rankings change after bias adjustment?
- How many rank swaps occurred?
- Uncertainty in adjusted scores (using full posterior, not just point estimates)

### `09_validation.py`
Model validation using the 14 repeat judges.

**Approach A: Residual consistency**
- Fit country-level model, compute per-judge residuals for same-country scoring
- Within each country, check if different judges have similar residual patterns
- If French Judge A has residuals 3× larger than other French judges, the country-level model masks important judge-level variation

**Approach B: Judge-level subset model**
- Fit judge-level (not country-level) model on segments judged by the 14 repeat judges
- Compare judge-level bias estimates with country-level estimates
- If consistent → country-level aggregation is justified

### `10_report.py`
Generate final analysis report with:
- Descriptive bias findings (model-free)
- Model comparison results
- Posterior bias estimates (forest plots, heatmaps)
- Bias-adjusted scores and rank changes
- Sensitivity analysis summary
- Caveats and limitations

---

## Sampling Configuration

```python
pm.sample(
    draws=2000,
    tune=2000,
    chains=4,
    target_accept=0.95,
    random_seed=42,
    nuts_sampler="nutpie",  # ~2x faster, pip install nutpie
    idata_kwargs={"log_likelihood": True},
)
```

If divergences > 1%: increase target_accept to 0.99. If still diverging: switch to non-centered parameterization (already used for Model 2).

## Convergence Diagnostics (every model)

- R-hat < 1.01 for all parameters
- ESS (bulk + tail) > 400
- Zero (or near-zero) divergences
- Traceplots: stationary, no multimodality
- Posterior predictive checks: simulated data matches observed distribution

## Priors Summary (all on z-scored scale)

| Parameter | Distribution | Rationale |
|-----------|-------------|-----------|
| intercept | Normal(0, 0.5) | Grand mean of z-scores ≈ 0 |
| λ (judge severity) | ZeroSumNormal(σ=0.3) | Severity effects ~0.1-0.3 SD in literature |
| γ (global bias, M1) | Normal(0, 0.3) | Literature: ~0.1-0.2 SD for composite scores |
| μ_bias (hierarchical mean, M2) | Normal(0, 0.3) | Same as γ |
| σ_bias (hierarchical SD, M2) | HalfNormal(0.15) | Most countries within ~0.3 SD of mean bias |
| σ (residual) | HalfStudentT(ν=4, σ=0.5) | Expect ~0.7-0.9 after model explains variance |

## PyMC Implementation Reference

### Coordinate setup
```python
judge_countries = sorted(df["judge_country"].unique())   # 27
skater_countries = sorted(df["skater_country"].unique())  # 31
skaters = sorted(df["skater_slug"].unique())              # 61

coords = {
    "judge_country": judge_countries,
    "skater_country": skater_countries,
    "skater": skaters,
    "obs": np.arange(len(df)),
}

judge_country_idx = df["judge_country"].map({c: i for i, c in enumerate(judge_countries)}).values
skater_country_idx = df["skater_country"].map({c: i for i, c in enumerate(skater_countries)}).values
skater_idx = df["skater_slug"].map({s: i for i, s in enumerate(skaters)}).values
same_country_arr = (df["judge_country"] == df["skater_country"]).astype(float).values
```

### Back-transformation for adjusted scores
Store segment stats during z-scoring for converting back:
```python
seg_stats = df.groupby(["event", "segment"])["raw_score"].agg(["mean", "std"])
# Use these to convert z-scores back: raw = z * std + mean
```

### Key PyMC notes
- Use `pm.ZeroSumNormal` for θ and λ (identifiability)
- Use non-centered parameterization for hierarchical β (sparse same-country obs cause funnels)
- Use `pm.Data` for index arrays (enables `pm.set_data()` for predictions)
- Include `idata_kwargs={"log_likelihood": True}` for LOO-CV
- Use `nuts_sampler="nutpie"` for ~2x speedup on larger models

---

## Open Questions / Risks

1. **Composite scores dilute bias signal.** PCS component-level data would give 5× more observations AND a cleaner signal (bias hides in subjective PCS, not technical GOE). If we can scrape per-component data, we should.
2. **Country-level aggregation assumes judges from same country behave similarly.** The 14 repeat judges let us check this.
3. **Single-season data.** We can't distinguish "France is systematically biased" from "the specific French judges this season happened to be biased." The country-level finding is about this season's judging pool.
4. **The same-country indicator captures home-bias but not rival-bias** (e.g., French judges potentially underscoring US skaters). The full interaction matrix would capture this but isn't feasible. Targeted rivalry indicators (FR→US) are the workaround.
