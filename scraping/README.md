# Scraping

Scraping is **optional** — the required data files (`data/2526_*.json`) are already included in the repo.

If you want to re-scrape from [SkatingScores.com](https://skatingscores.com), you'll need a [Firecrawl](https://firecrawl.dev) API key. Copy `.env.example` to `.env` and fill in your key.

Scripts run in order:

1. `01_fetch_season_events.py` — discover all ice dance events for a season
2. `02_fetch_scores.py` — fetch per-judge composite scores
3. `03_fetch_detailed_scores.py` — fetch full scoring breakdown (elements, GOE, PCS components)

`01_fetch_by_judge.py` is a one-off utility for fetching a specific judge's event history.
