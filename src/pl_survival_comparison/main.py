import json
import pathlib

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
    ]  # Man Utd 2026-27, points per game
    team_label = "Man Utd 2026-27"
    first_season, last_season = "1995-96", "2025-26"
    output = "Man Utd survival comparison.png"

    matches = load_matches(first_season, last_season)
    if not matches:
        print("No matching Premier League match data found.")
        return
    df = running_totals(matches)
    df = mark_relegated(df)
    survived, went_down, at_or_below = pick_groups(df, team_points)
    settings = {
        "team_label": team_label,
        "first_season": first_season,
        "last_season": last_season,
        "output": output,
    }
    plot(
        survived,
        went_down,
        at_or_below,
        team_points,
        settings,
    )


type Match = tuple[str, str, str, str, int, int]


def load_matches(first_season: str, last_season: str) -> list[Match]:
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
    return matches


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
        rows.extend(
            (
                (season, pd.to_datetime(date), home, hg, ag),
                (season, pd.to_datetime(date), away, ag, hg),
            ),
        )
    df = pd.DataFrame(rows, columns=["season", "date", "team", "gf", "ga"])
    df["gf"] = pd.to_numeric(df["gf"], errors="raise")
    df["ga"] = pd.to_numeric(df["ga"], errors="raise")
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
) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    at_n = df[df.game == len(team_points)]
    survived = at_n[~at_n.relegated & (at_n.points <= sum(team_points))]
    went_down = at_n[at_n.relegated & (at_n.points > sum(team_points))]
    at_or_below = (at_n.points <= sum(team_points)).sum()
    print(len(survived), "of", at_or_below, "survived,", len(went_down), "relegated")

    keys = ["season", "team"]
    return (
        df.merge(survived[keys], on=keys),
        df.merge(went_down[keys], on=keys),
        at_or_below,
    )


def plot(
    survived: pd.DataFrame,
    went_down: pd.DataFrame,
    at_or_below: int,
    team_points: list[int],
    settings: dict[str, str],
) -> None:
    n, pts = len(team_points), sum(team_points)
    final_game_count = 38
    team_label = settings["team_label"]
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
        teams = len(group[group.game == final_game_count])
        middle = (band["min"].iloc[-1] + band["max"].iloc[-1]) / 2
        ax.text(
            38.5,
            middle,
            f"{teams} teams\n{text}",
            color=color,
            va="center",
            weight="bold",
        )

    ax.plot(range(n + 1), [0, *pd.Series(team_points).cumsum()], color="#DA291C", lw=3)
    ax.text(
        n + 0.5,
        pts - 2,
        f"{team_label}: {pts} pts after {n}",
        color="#DA291C",
        weight="bold",
    )
    n_survived = len(survived[survived.game == final_game_count])
    survival_percentage = n_survived / at_or_below if at_or_below else 0
    ax.text(
        n + 0.5,
        pts - 5,
        f"Of {at_or_below} teams with ≤{pts} pts after {n} games,\n"
        f"{n_survived} survived ({survival_percentage:.0%})",
        color="#333",
        va="top",
    )
    ax.axvline(n, color="#ccc", ls="--", lw=1)
    ax.set_xlim(0, 38)  # 38 games per season
    ax.set_xlabel("Games played")
    ax.set_ylabel("Points")
    ax.set_title(
        f"Man Utd vs. survivors and relegated teams "
        f"(PL {settings['first_season']} to {settings['last_season']})",
        loc="left",
    )
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#eee")
    ax.legend(loc="upper left", fontsize=9, frameon=False)
    fig.text(
        0.01,
        -0.03,
        f"Both groups are selected on points after game {n}, so they are narrow there by construction. "
        "The dip in the green band at game 13 is Everton's 10-point deduction (2023-24).",
        fontsize=8,
        color="#666",
    )
    fig.savefig(settings["output"], dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
