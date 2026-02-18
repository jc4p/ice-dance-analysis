This is a really clean feasibility assessment. Your data is basically confirming exactly what we predicted — country-level is the move for a single season.

A few thoughts on what you've got:

**The 14 repeat judges are interesting though.** Even if you don't run full per-judge MFRM, you could use them as a validation check. Run the country-level model, then for those 14 judges with 3+ events, compute their individual residuals against their country's estimated bias. If French Judge A is consistently *above* even the French country-level bias, that's a compelling finding you can call out without needing a full per-judge model to be well-identified.

**On your event selection** — you grabbed 12 events including Europeans, 4CC, Olympic Team, and Olympic Qualifying. For the country-level model that's fine since more data is better. But be aware that Olympic Team Event scoring is structurally weird — judges know they're scoring for a team competition and the stakes/dynamics are different. I'd consider flagging it as a separate facet or at least running a sensitivity analysis with and without it.

**The 27 countries with uneven coverage is actually perfect for MFRM.** The model handles unbalanced designs gracefully — that's literally what it was built for. The key connectivity requirement is that you don't have isolated subgraphs, and you've confirmed that's fine.

**One thing I'd add to your analysis plan:** compute the judge-country × skater-country interaction matrix before fitting the model. Just a simple crosstab of how many observations you have for each combination. You want to make sure you have enough French-judge × French-skater cells *and* enough French-judge × non-French-skater cells to estimate the bias term. With F-Beaudry/Cizeron likely appearing at 4-5 events and France judging 8 events, you should be fine, but worth confirming.


PyMC is your best bet. There's no off-the-shelf MFRM package in Python — which is actually fine because rolling your own in PyMC gives you way more flexibility than Facets or TAM would, plus you get full posterior distributions on the bias terms instead of just point estimates and z-scores.

Here's the model structure you'd specify:

The log-odds of judge-country *j* giving a higher score to skater-team *s* in segment *k* is:

```
θ_s - λ_j - δ_k + β_{j_country, s_country}
```

Where `θ_s` is skater ability, `λ_j` is judge-country severity (how harsh that country's judges are overall), `δ_k` is segment difficulty, and `β` is the bias interaction term — that's your money parameter. A positive `β` for France×France means French judges score French skaters higher than expected given the skaters' ability and the judges' general severity.

The tricky part is that your scores aren't binary — they're continuous (GOE on a -5 to +5 scale, PCS on ~4-10). So instead of logistic Rasch, you'd use a linear version:

```python
import pymc as pm

with pm.Model() as mfrm:
    # Priors
        theta = pm.Normal("skater_ability", 0, 1, shape=n_skaters)
            lam = pm.Normal("judge_country_severity", 0, 1, shape=n_judge_countries)
                
                    # Bias interaction: judge_country × skater_country
                        beta = pm.Normal("national_bias", 0, 0.5, shape=(n_judge_countries, n_skater_countries))
                            
                                sigma = pm.HalfNormal("sigma", 1)
                                    
                                        mu = theta[skater_idx] - lam[judge_country_idx] + beta[judge_country_idx, skater_country_idx]
                                            
                                                score = pm.Normal("score", mu=mu, sigma=sigma, observed=observed_scores)
                                                ```

                                                That's the skeleton. A few practical decisions you'll need to make:

                                                **What's the dependent variable?** I'd recommend starting with **PCS component scores** rather than GOE. PCS is where subjective bias hides most easily — the five components (skating skills, transitions, performance, composition, interpretation) are inherently subjective. GOE is more anchored to observable technical execution, so bias there is both rarer and harder to argue. You could run both and compare.

                                                **Identifiability constraints.** Rasch models need an anchor — you'll want to sum-to-zero constrain either the skater abilities or judge severities. In PyMC you can do this with `pm.ZeroSumNormal` or by pinning one reference category.

                                                **Segment-level vs element-level.** The data from skatingscores gives you per-judge marks for each element (GOE) and each PCS component. You could model at the PCS component level (5 scores per judge per segment) which multiplies your observations by 5x. That's probably the sweet spot — more data without the complexity of element-level GOE where you'd need to account for base values.

                                                **Practical next steps:**

                                                1. Get the data into a long-format dataframe: one row per judge-country × skater × segment × PCS component
                                                2. Run the simple descriptive deviation analysis first (panel mean deviations) as a sanity check
                                                3. Fit the PyMC model
                                                4. Plot the posterior of `beta[France, France]` and see if the 94% HDI excludes zero

                                                For the France question specifically, the posterior on `beta[France, France]` will tell you everything — if the entire credible interval is positive, that's your finding. And you can contrast it with `beta[France, USA]` to check the Chock/Bates underscoring hypothesis.

