# Premier League top-N comparison

Plots a teams points against past Premier League teams (1995-96 to 2025-26) after the same number of games:

- **Green:** teams with the same or fewer points that finished in the top N.
- **Grey:** teams with more points that finished outside the top N.

The chart also reports the percentage of top-N finishers with the same or fewer points, and the percentage of
outside-top-N finishers with more points, after the same number of games.
Final standings are ranked by points, goal difference, and goals scored.

## Run

```sh
uv sync
git clone https://github.com/footballcsv/england            # 1995-96 to 2009-10
git clone https://github.com/openfootball/football.json     # 2010-11 onwards
uv run pl-survival-comparison
```

To update it, edit `team_points`, `team_label`, and `top_finish` in `main()`.
Output: `<team label> comparison for top <N> finishes after <games> games.png`.

## Window comparison

`uv run pl-window-comparison` plots only the teams within ±`window` points of the team after the same number
of games: green if they finished in the top N, grey if not. Settings are in `main()` in `window.py`.
