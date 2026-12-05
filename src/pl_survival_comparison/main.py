import json
import pathlib

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.transforms import Bbox


def main() -> None:
    # team_label = "Man Utd 2026-27"
    # team_points = [0, 3, 1, 0, 1, 1, 1, 0, 0, 1, 0, 0, 0]
    team_label = "Chelsea 2026-27"
    team_points = [3, 3, 0, 1, 0, 3, 3, 0, 3, 0, 0, 0, 3, 3]
    top_finish = 5

    output = f"{team_label} comparison for top {top_finish} finishes after {len(team_points)} games.png"

    matches, first_season, last_season = load_matches()

    df = running_totals(matches)
    df = mark_top_n(df, top_finish)
    groups = pick_groups(df, team_points)
    settings = {
        "team_label": team_label,
        "first_season": first_season,
        "last_season": last_season,
        "output": output,
    }
    plot(
        groups,
        team_points,
        settings,
        top_finish,
    )


type Match = tuple[str, str, str, str, int, int]


def load_matches() -> tuple[list[Match], str, str]:
    first_season, last_season = "1995-96", "2025-26"
    matches: list[Match] = []

    # footballcsv: used up to 2009-10
    for f in pathlib.Path("england").glob("*/*/eng.1.csv"):
        season = f.parent.name
        if first_season <= season <= min(last_season, "2009-10"):
            for _, r in pd.read_csv(f).iterrows():
                hg, ag = r["FT"].split("-")
                matches.append((season, r["Date"], r["Team 1"], r["Team 2"], int(hg), int(ag)))

    # football.json: used from 2010-11
    for f in pathlib.Path("football.json").glob("*/en.1.json"):
        season = f.parent.name
        if max(first_season, "2010-11") <= season <= last_season:
            with pathlib.Path(f).open(encoding="utf-8") as json_file:
                season_matches = json.load(json_file)["matches"]
            for m in season_matches:
                score = m["score"]
                hg, ag = score["ft"] if isinstance(score, dict) else score  # some 0-0 games are stored as a bare [0, 0]
                matches.append((season, m["date"], m["team1"], m["team2"], int(hg), int(ag)))

    return matches, first_season, last_season


def running_totals(matches: list[Match]) -> pd.DataFrame:
    # Points deductions: (season, team, date imposed, points)
    deductions = [
        (
            "1996-97",
            "Middlesbrough FC",
            "1997-01-31",
            3,
        ),  # imposed January 1997, exact day not checked
        ("2009-10", "Portsmouth FC", "2010-03-17", 9),
        ("2023-24", "Everton FC", "2023-11-17", 10),
        ("2023-24", "Everton FC", "2024-02-26", -4),  # reduced to 6 on appeal
        ("2023-24", "Everton FC", "2024-04-08", 2),
        ("2023-24", "Nottingham Forest FC", "2024-03-18", 4),
    ]

    # Convert matches into list (then dataframe) of results for each team (home and away)
    rows: list[tuple[str, object, str, int, int]] = []
    for season, date, home, away, hg, ag in matches:
        match_date = pd.to_datetime(date)
        rows.extend(
            (
                (season, match_date, home, hg, ag),
                (season, match_date, away, ag, hg),
            ),
        )
    df = pd.DataFrame(rows, columns=["season", "date", "team", "gf", "ga"])

    df["points"] = 3 * (df.gf > df.ga) + 1 * (df.gf == df.ga)

    df = df.sort_values("date")
    g = df.groupby(["season", "team"])
    df["game"] = g.cumcount() + 1
    df["cum_points"] = g.points.cumsum()
    df["cum_gd"] = g.gf.cumsum() - g.ga.cumsum()
    df["cum_gf"] = g.gf.cumsum()
    for season, team, date, pts in deductions:
        df.loc[(df.season == season) & (df.team == team) & (df.date >= date), "cum_points"] -= pts
    return df


def mark_top_n(df: pd.DataFrame, n: int) -> pd.DataFrame:
    final_game_count = 38
    final = df[df.game == final_game_count].sort_values(["cum_points", "cum_gd", "cum_gf"])

    top_n_finish = final.groupby("season").tail(n)[["season", "team"]]
    df = df.merge(top_n_finish, on=["season", "team"], how="left", indicator=True)
    df["top_n_finish"] = df["_merge"] == "both"
    return df.drop(columns="_merge")


def pick_groups(
    df: pd.DataFrame,
    team_points: list[int],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    m, points = len(team_points), sum(team_points)

    # Each team's points after game m, copied onto all its rows
    after_m = df[df.game == m][["season", "team", "cum_points"]]
    df = df.merge(after_m.rename(columns={"cum_points": "points_after_m"}), on=["season", "team"])

    top_n_finishers = df[df.top_n_finish & (df.points_after_m <= points)]
    not_top_n_finishers = df[~df.top_n_finish & (df.points_after_m > points)]

    at_m = df[df.game == m]
    table = pd.crosstab(
        at_m.points_after_m <= points,
        at_m.top_n_finish,
        margins=True,
        margins_name="Total",
    )
    return top_n_finishers, not_top_n_finishers, table


def plot(
    groups: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame],
    team_points: list[int],
    settings: dict[str, str],
    top_finish: int,
) -> None:
    top_n_finishers, not_top_n_finishers, table = groups
    n, pts = len(team_points), sum(team_points)
    final_game_count = 38
    fig, ax = plt.subplots(figsize=(12, 7))

    for group, color, name, text in [
        (
            top_n_finishers,
            "#2ca02c",
            f"Top {top_finish} finishers",
            (
                f"The {len(top_n_finishers[top_n_finishers.game == final_game_count])} teams that finished"
                f"\nin the top {top_finish} with ≤{pts} pts\nafter {n} games"
            ),
        ),
        (
            not_top_n_finishers,
            "#7f7f7f",
            f"Outside top {top_finish} finishers",
            (
                f"The {len(not_top_n_finishers[not_top_n_finishers.game == final_game_count])} teams that finished"
                f"\noutside top {top_finish} with >{pts} pts\nafter {n} games"
            ),
        ),
    ]:
        band = group.groupby("game").cum_points.agg(["min", "max"])
        if band.empty:
            continue
        ax.fill_between(
            [0, *band.index],
            [0, *band["min"]],
            [0, *band["max"]],
            color=color,
            alpha=0.25,
            lw=0,
            label=f"{name}: shaded area spans the lowest to highest points after each game",
        )
        for i, (_, t) in enumerate(group.groupby(["season", "team"])):
            label = f"{name}: each thin line is one team's season" if i == 0 else None  # legend entry once per group
            ax.plot(
                [0, *t.game],
                [0, *t.cum_points],
                color=color,
                lw=0.8,
                alpha=0.25,
                label=label,
            )
        ax.text(
            38.5,
            (band["min"].iloc[-1] + band["max"].iloc[-1]) / 2,
            f"{text}",
            color=color,
            va="center",
            weight="bold",
        )

    ax.plot(range(n + 1), [0, *pd.Series(team_points).cumsum()], color="#DA291C", lw=3)
    ax.text(
        n + 0.5,
        pts - 2,
        f"{settings['team_label']}: {pts} pts after {n}",
        color="#DA291C",
        weight="bold",
    )
    table = table[[True, False, "Total"]]
    tbl = ax.table(
        cellText=table.astype(str).to_numpy().tolist(),
        rowLabels=[f">{pts} pts after {n}", f"≤{pts} pts after {n}", "Total"],
        colLabels=[f"Top {top_finish}", "Not", "Total"],
        bbox=Bbox.from_bounds(1.1, 0.02, 0.12, 0.12),  # narrower: 0.22 → 0.12
    )
    tbl.auto_set_font_size(value=False)
    tbl.set_fontsize(7)
    tbl.auto_set_column_width(-1)  # fit the row-label column to its text
    ax.set_xlim(0, 38)  # 38 games per season
    ax.set_xlabel("Games played")
    ax.set_ylabel("Points")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eee")
    fig.savefig(settings["output"], dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
