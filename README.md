# Man Utd survival comparison

Plots Man Utd's points against past Premier League teams (1995-96 to 2025-26) after the same number of games:

- **Green:** teams with the same or fewer points that survived.
- **Grey:** teams with more points that were relegated.

## Run

```sh
uv sync
git clone https://github.com/footballcsv/england            # 1995-96 to 2009-10
git clone https://github.com/openfootball/football.json     # 2010-11 onwards
uv run pl-survival-comparison
```

Output: `Man Utd survival comparison.png`. To update it, edit `team_points` in `main()`.
