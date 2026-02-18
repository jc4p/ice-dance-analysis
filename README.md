# Ice Dancing Judge Bias Analysis

Bayesian analysis of national bias in ISU ice dancing judging for the 2025-26 season, including the 2026 Milan Olympics.

Uses hierarchical Bayesian models in PyMC to estimate per-country home-bias in PCS scoring across 13 senior international events.

An experimental MFRM with latent skater ability is included but did not converge adequately due to the skater ability facet — the primary models use z-scoring to remove skater ability rather than estimating it as a latent facet.

## Key Finding

Removing country-level bias from PCS scores does not change the 2026 Olympic podium. See the [full report](output/REPORT.md) for details.

## Setup

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
```

## Running the Pipeline

The analysis lives in `judges/` as numbered scripts. Run them in order:

```bash
# Data preparation
uv run judges/01_prepare_data.py

# Descriptive (model-free) analysis
uv run judges/02_descriptive_analysis.py

# Bayesian models
uv run judges/03_model_baseline.py
uv run judges/04_model_simple_bias.py
uv run judges/05_model_hierarchical_bias.py
uv run judges/06_model_mfrm.py

# Model comparison and downstream analysis
uv run judges/07_model_comparison.py
uv run judges/08_sensitivity.py
uv run judges/09_bias_adjusted_scores.py
uv run judges/10_validation.py
uv run judges/11_report.py

# Supplementary analyses
uv run judges/12_bias_visualization.py
uv run judges/13_counterfactual_mce_vs_fbg.py
uv run judges/14_rd_team_vs_individual.py
uv run judges/15_fbg_twizzle_counterfactual.py
```

Scripts 03-06 fit MCMC models and take a few minutes each (uses [nutpie](https://github.com/pymc-devs/nutpie) for faster sampling).

## Project Structure

```
judges/              # Numbered analysis pipeline (01-15)
data/                # Raw scraped JSON (included) + generated parquet (gitignored)
scraping/            # Optional: re-scrape from SkatingScores.com
docs/                # Methodology and design notes
explorations/        # One-off debug and exploration scripts
output/              # Generated plots, reports, JSON results, model files
```

## Methodology

See [docs/METHODOLOGY.md](docs/METHODOLOGY.md) for the full statistical approach, including model specifications, prior choices, and sampling configuration.

## Data

All data is scraped from [SkatingScores.com](https://skatingscores.com). The `data/` directory includes pre-scraped JSON for the 2025-26 season. See [scraping/README.md](scraping/README.md) if you want to re-scrape.

## Further Exploration

The MFRM model (`06_model_mfrm.py`) didn't converge with latent skater ability estimated from this dataset alone. Some directions that could help:

- **Better skater ability priors** — use previous seasons' results, ISU world standings, or years on the senior circuit as informative priors on θ instead of estimating from scratch
- **Multi-season data** — pooling 3-4 seasons would give more observations per skater and better separate ability from bias
- **Element-level GOE modeling** — currently only PCS is modeled; GOE scores could reveal whether bias extends to technical marks
- **Judge-level (not country-level) bias** — the 14 repeat judges have enough data for individual estimates; could reveal within-federation variation
- **Ordinal MFRM** — PCS scores are discrete (0.25 increments); an ordered logistic model might be more appropriate than Gaussian
- **Panel composition effects** — does bias change depending on how many same-country judges are on a panel?

## License

MIT
