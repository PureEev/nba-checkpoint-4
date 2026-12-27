"""Team form from completed regular-season games on strictly earlier NBA dates."""

from bisect import bisect_left
from datetime import date

import pandas as pd

FORM_GAMES = 5
FEATURES = (
    "win_rate_diff",
    "mean_score_margin_diff",
    "days_since_game_diff",
    "history_games_diff",
)


class MatchHistory:
    def __init__(self, matches: pd.DataFrame):
        ordered = matches.sort_values(["game_date", "game_id"])
        home_margin = ordered.home_points - ordered.away_points
        home = (
            ordered[["season", "game_date", "home_team_id"]]
            .rename(columns={"home_team_id": "team_id"})
            .assign(margin=home_margin)
        )
        away = (
            ordered[["season", "game_date", "away_team_id"]]
            .rename(columns={"away_team_id": "team_id"})
            .assign(margin=-home_margin)
        )
        team_games = pd.concat([home, away]).sort_values("game_date", kind="stable")
        self.team_games = {
            key: (tuple(rows.game_date), tuple(rows.margin))
            for key, rows in team_games.groupby(["season", "team_id"])
        }
        self.season_dates = {
            season: tuple(rows.game_date.unique()) for season, rows in ordered.groupby("season")
        }

    def _team_form(self, season: int, team_id: str, game_date: date) -> tuple:
        dates, margins = self.team_games.get((season, team_id), ((), ()))
        end = bisect_left(dates, game_date)
        recent = margins[max(0, end - FORM_GAMES) : end]
        if not recent:
            return 0.5, 0.0, 3, 0
        return (
            sum(margin > 0 for margin in recent) / len(recent),
            sum(recent) / len(recent),
            min((game_date - dates[end - 1]).days, 14),
            len(recent),
        )

    def features(self, season: int, home_team_id: str, away_team_id: str, game_date: date) -> tuple:
        home = self._team_form(season, home_team_id, game_date)
        away = self._team_form(season, away_team_id, game_date)
        return tuple(home_value - away_value for home_value, away_value in zip(home, away))

    def frame(self, matches: pd.DataFrame) -> pd.DataFrame:
        keys = matches[["season", "home_team_id", "away_team_id", "game_date"]]
        rows = [self.features(*match) for match in keys.itertuples(index=False, name=None)]
        return pd.DataFrame(rows, columns=list(FEATURES), index=matches.index)

    def stats_through(self, season: int, game_date: date) -> date | None:
        dates = self.season_dates[season]
        end = bisect_left(dates, game_date)
        return dates[end - 1] if end else None
