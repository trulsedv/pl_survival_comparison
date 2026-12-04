import json
import pathlib

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def main() -> None:
    team_points = [
        0,
        3,
        1,
        0,
        1,
        1,
        1,
        0,
        0,
        1,
        0,
        0,
        0,
    ]  # points per game
    team_label = "Man Utd 2026-27"
    output = f"{team_label} survival comparison after {len(team_points)} games.png"

    matches, first_season, last_season = load_matches()
    df = running_totals(matches)
    df = mark_relegated(df)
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
    )


type Match = tuple[str, str, str, str, int, int]


def load_matches() -> tuple[list[Match], str, str]:
    first_season, last_season = "1995-96", "2025-26"
    matches: list[Match] = []
    for f in pathlib.Path("england").glob("*/*/eng.1.csv"):  # footballcsv: used up to 2009-10
        season = f.parent.name
        if first_season <= season <= min(last_season, "2009-10"):
            for _, r in pd.read_csv(f).iterrows():
                hg, ag = r["FT"].split("-")
                matches.append((season, r["Date"], r["Team 1"], r["Team 2"], int(hg), int(ag)))
    for f in pathlib.Path("football.json").glob("*/en.1.json"):  # football.json: used from 2010-11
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
    df["won"] = 3 * (df.gf > df.ga) + 1 * (df.gf == df.ga)

    df = df.sort_values("date")
    g = df.groupby(["season", "team"])
    df["game"] = g.cumcount() + 1
    df["points"] = g.won.cumsum()
    df["gd"] = g.gf.cumsum() - g.ga.cumsum()
    for season, team, date, pts in deductions:
        df.loc[(df.season == season) & (df.team == team) & (df.date >= date), "points"] -= pts
    return df


def mark_relegated(df: pd.DataFrame) -> pd.DataFrame:
    final_game_count = 38
    final = df[df.game == final_game_count].sort_values(["points", "gd"])  # 38 games per season
    relegated = final.groupby("season").head(3)[["season", "team"]]
    df = df.merge(relegated, on=["season", "team"], how="left", indicator=True)
    df["relegated"] = df["_merge"] == "both"
    return df.drop(columns="_merge")


def pick_groups(
    df: pd.DataFrame,
    team_points: list[int],
) -> tuple[pd.DataFrame, pd.DataFrame, int, int]:
    at_n = df[df.game == len(team_points)]
    points = sum(team_points)
    survived = at_n[~at_n.relegated & (at_n.points <= points)]
    went_down = at_n[at_n.relegated & (at_n.points > points)]
    at_or_below = (at_n.points <= points).sum()
    above = (at_n.points > points).sum()

    keys = ["season", "team"]
    return (
        df.merge(survived[keys], on=keys),
        df.merge(went_down[keys], on=keys),
        at_or_below,
        above,
    )


def plot(
    groups: tuple[pd.DataFrame, pd.DataFrame, int, int],
    team_points: list[int],
    settings: dict[str, str],
) -> None:
    survived, went_down, at_or_below, above = groups
    n, pts = len(team_points), sum(team_points)
    final_game_count = 38
    fig, ax = plt.subplots(figsize=(12, 7))

    for group, color, name, text in [
        (survived, "#2ca02c", "Survived", f"Survived with ≤{pts} pts\nafter {n} games"),
        (
            went_down,
            "#7f7f7f",
            "Relegated",
            f"Relegated with >{pts} pts\nafter {n} games",
        ),
    ]:
        band = group.groupby("game").points.agg(["min", "max"])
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
                [0, *t.points],
                color=color,
                lw=0.8,
                alpha=0.25,
                label=label,
            )
        ax.text(
            38.5,
            (band["min"].iloc[-1] + band["max"].iloc[-1]) / 2,
            f"{len(group[group.game == final_game_count])} teams\n{text}",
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
    n_survived = len(survived[survived.game == final_game_count])
    n_went_down = len(went_down[went_down.game == final_game_count])
    survived_percentage = f"{n_survived / at_or_below:.0%}" if at_or_below else "- %"
    went_down_percentage = f"{n_went_down / above:.0%}" if above else "- %"
    ax.text(
        0.98,
        0.02,
        f"{n_survived} of {at_or_below} teams with ≤{pts} pts after {n} games survived "
        f"({survived_percentage})\n"
        f"{n_went_down} of {above} teams with "
        f">{pts} pts after {n} games went down "
        f"({went_down_percentage})",
        transform=ax.transAxes,
        color="#333",
        ha="right",
        va="bottom",
        fontsize=9,
    )
    ax.set_xlim(0, 38)  # 38 games per season
    ax.set_xlabel("Games played")
    ax.set_ylabel("Points")
    ax.set_title(
        f"{settings['team_label']} vs. survivors and relegated teams (PL {settings['first_season']} to {settings['last_season']})",
        loc="left",
    )
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eee")
    ax.legend(loc="upper left", fontsize=9, frameon=False)
    fig.savefig(settings["output"], dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
