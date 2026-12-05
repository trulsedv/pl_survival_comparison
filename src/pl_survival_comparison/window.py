import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.transforms import Bbox

from .main import load_matches, mark_top_n, running_totals


def main() -> None:
    team_label = "Chelsea 2026-27"
    team_points = [3, 3, 0, 1, 0, 3, 3, 0, 3, 0, 0, 0, 3, 3]
    top_finish = 5
    window = 2  # compare with teams within ±2 pts after the same number of games

    output = f"{team_label} window comparison for top {top_finish} finishes after {len(team_points)} games.png"

    matches, _, _ = load_matches()

    df = running_totals(matches)
    df = mark_top_n(df, top_finish)
    groups = pick_window_groups(df, team_points, window)
    settings = {
        "team_label": team_label,
        "output": output,
    }
    plot(
        groups,
        team_points,
        settings,
        top_finish,
        window,
    )


def pick_window_groups(
    df: pd.DataFrame,
    team_points: list[int],
    window: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    m, points = len(team_points), sum(team_points)

    # Each team's points after game m, copied onto all its rows
    after_m = df[df.game == m][["season", "team", "cum_points"]]
    df = df.merge(after_m.rename(columns={"cum_points": "points_after_m"}), on=["season", "team"])

    in_window = df[df.points_after_m.between(points - window, points + window)]
    top_n_finishers = in_window[in_window.top_n_finish]
    not_top_n_finishers = in_window[~in_window.top_n_finish]
    return top_n_finishers, not_top_n_finishers


def plot(
    groups: tuple[pd.DataFrame, pd.DataFrame],
    team_points: list[int],
    settings: dict[str, str],
    top_finish: int,
    window: int,
) -> None:
    top_n_finishers, not_top_n_finishers = groups
    n, pts = len(team_points), sum(team_points)
    final_game_count = 38
    n_top = len(top_n_finishers[top_n_finishers.game == final_game_count])
    n_not_top = len(not_top_n_finishers[not_top_n_finishers.game == final_game_count])
    window_text = f"{pts - window} to {pts + window} pts after {n} games"
    fig, ax = plt.subplots(figsize=(12, 7))

    for group, color, text in [
        (top_n_finishers, "#2ca02c", f"The {n_top} teams that finished\nin the top {top_finish} with\n{window_text}"),
        (
            not_top_n_finishers,
            "#7f7f7f",
            f"The {n_not_top} teams that finished\noutside top {top_finish} with\n{window_text}",
        ),
    ]:
        band = group.groupby("game").cum_points.agg(["min", "max"])
        ax.fill_between(
            [0, *band.index],
            [0, *band["min"]],
            [0, *band["max"]],
            color=color,
            alpha=0.25,
            lw=0,
        )
        for _, t in group.groupby(["season", "team"]):
            ax.plot([0, *t.game], [0, *t.cum_points], color=color, lw=0.8, alpha=0.25)
        ax.text(
            38.5,
            (band["min"].iloc[-1] + band["max"].iloc[-1]) / 2,
            text,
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
    tbl = ax.table(
        cellText=[[str(n_top), str(n_not_top), str(n_top + n_not_top)]],
        rowLabels=[f"{pts - window} to {pts + window} pts"],
        colLabels=[f"Top {top_finish}", "Not", "Total"],
        bbox=Bbox.from_bounds(1.1, 0.02, 0.12, 0.06),  # x, y, width, height in axes coordinates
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
