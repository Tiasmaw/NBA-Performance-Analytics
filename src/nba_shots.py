"""
nba_shots.py
Fonctions réutilisables pour extraire et analyser les données de tir NBA.
"""

import time
import pandas as pd
from nba_api.stats.static import players, teams
from nba_api.stats.endpoints import shotchartdetail


# ---------- RÉSOLUTION D'IDS ----------

def get_player_id(full_name):
    result = players.find_players_by_full_name(full_name)
    if not result:
        raise ValueError(f"Joueur introuvable : {full_name}")
    return result[0]["id"]


def get_team_id(full_name):
    result = teams.find_teams_by_full_name(full_name)
    if not result:
        raise ValueError(f"Équipe introuvable : {full_name}")
    return result[0]["id"]


# ---------- EXTRACTION ----------

def _fetch_single(player_id, team_id, season, season_type, max_retries=3):
    for attempt in range(max_retries):
        try:
            data = shotchartdetail.ShotChartDetail(
                team_id=team_id,
                player_id=player_id,
                season_nullable=season,
                season_type_all_star=season_type,
                context_measure_simple="FGA",
                timeout=60
            )
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée ({season_type}) : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction après {max_retries} tentatives : {season_type}")


def get_shots(player_id, team_id, season, season_type="Both", max_retries=3):
    """
    Récupère les tirs d'un joueur.
    season_type: "Regular Season", "Playoffs", ou "Both"
    Retourne un DataFrame avec une colonne SEASON_TYPE et SHOT_CATEGORY déjà ajoutées.
    """
    types_to_fetch = ["Regular Season", "Playoffs"] if season_type == "Both" else [season_type]

    all_dfs = []
    for st in types_to_fetch:
        print(f"Extraction {st}...")
        df_temp = _fetch_single(player_id, team_id, season, st, max_retries)
        df_temp["SEASON_TYPE"] = st
        all_dfs.append(df_temp)
        time.sleep(2)

    df = pd.concat(all_dfs, ignore_index=True)
    df["SHOT_CATEGORY"] = df["ACTION_TYPE"].apply(categorize_shot)
    df["IS_CLUTCH"] = (df["PERIOD"] >= 4) & (df["MINUTES_REMAINING"] < 5)

    return df


# ---------- CATÉGORISATION ----------

def categorize_shot(action_type):
    """
    Catégorise tous les différents types de tirs au sein de 6 grandes catégories pour faciliter l'analyse.
    """
    action_type = action_type.lower()

    if "pullup" in action_type or "pull-up" in action_type:
        return "Pull-up"
    elif "step back" in action_type:
        return "Step-back"
    elif "floating" in action_type:
        return "Floater"
    elif "fadeaway" in action_type or "turnaround" in action_type:
        return "Fadeaway/Turnaround"
    elif "layup" in action_type or "hook" in action_type:
        return "Drive/Layup"
    elif "jump shot" in action_type:
        return "Catch-and-shoot"
    else:
        return "Other"


# ---------- ANALYSES (toutes filtrables par season_type) ----------

def _filter_season(df, season_type):
    """Crée un filtre pour séparer saison régulière et playoff."""
    if season_type == "Both":
        return df
    return df[df["SEASON_TYPE"] == season_type]


def stats_by_zone(df, season_type="Both"):
    """Calcule le FG% par zone de tir, filtrable par type de saison."""
    df = _filter_season(df, season_type)
    group_cols = ["SEASON_TYPE", "SHOT_ZONE_BASIC"] if season_type == "Both" else ["SHOT_ZONE_BASIC"]

    result = df.groupby(group_cols).agg(
        attempts=("SHOT_MADE_FLAG", "count"),
        made=("SHOT_MADE_FLAG", "sum")
    )
    result["FG_PCT"] = (result["made"] / result["attempts"] * 100).round(1)

    if season_type == "Both":
        zone_order = result.groupby("SHOT_ZONE_BASIC")["attempts"].sum().sort_values(ascending=False).index
        result = result.reindex(zone_order, level="SHOT_ZONE_BASIC")
    else:
        result = result.sort_values("attempts", ascending=False)

    return result


def stats_by_category(df, season_type="Both"):
    """Associe chaque statistique qux catégories crées précedemment."""
    df = _filter_season(df, season_type)
    group_cols = ["SEASON_TYPE", "SHOT_CATEGORY"] if season_type == "Both" else ["SHOT_CATEGORY"]

    result = df.groupby(group_cols).agg(
        attempts=("SHOT_MADE_FLAG", "count"),
        made=("SHOT_MADE_FLAG", "sum")
    )
    result["FG_PCT"] = (result["made"] / result["attempts"] * 100).round(1)
    return result.sort_values("attempts", ascending=False)


def stats_clutch(df, season_type="Both"):
    """Calcule le %FG du joueur dans les moments clutch."""
    df = _filter_season(df, season_type)
    group_cols = ["SEASON_TYPE", "IS_CLUTCH"] if season_type == "Both" else ["IS_CLUTCH"]

    result = df.groupby(group_cols).agg(
        attempts=("SHOT_MADE_FLAG", "count"),
        made=("SHOT_MADE_FLAG", "sum")
    )
    result["FG_PCT"] = (result["made"] / result["attempts"] * 100).round(1)
    return result


def stats_by_quarter(df, season_type="Both"):
    """Calcule le %FG du joueur par quart-temps."""
    df = _filter_season(df, season_type)
    group_cols = ["SEASON_TYPE", "PERIOD"] if season_type == "Both" else ["PERIOD"]

    result = df.groupby(group_cols).agg(
        attempts=("SHOT_MADE_FLAG", "count"),
        made=("SHOT_MADE_FLAG", "sum")
    )
    result["FG_PCT"] = (result["made"] / result["attempts"] * 100).round(1)
    return result


def stats_vs_league(df, league_avg_df, season_type="Regular Season"):
    """
    league_avg_df = le DataFrame [1] retourné par shotchartdetail (LeagueAverages),
    récupéré séparément car il n'existe qu'en Regular Season côté API NBA.
    """
    zone_player = stats_by_zone(df, season_type=season_type)

    league_zone = league_avg_df.groupby("SHOT_ZONE_BASIC").agg(
        league_fga=("FGA", "sum"),
        league_fgm=("FGM", "sum")
    )
    league_zone["LEAGUE_FG_PCT"] = (league_zone["league_fgm"] / league_zone["league_fga"] * 100).round(1)

    comparison = zone_player.join(league_zone[["LEAGUE_FG_PCT"]])
    comparison["DIFF_VS_LEAGUE"] = (comparison["FG_PCT"] - comparison["LEAGUE_FG_PCT"]).round(1)

    return comparison.sort_values("DIFF_VS_LEAGUE", ascending=False)

def compare_players(df, dimension, value, min_attempts=50, season_type="Both"):
    """
    Compare tous les joueurs d'un DataFrame multi-joueurs sur une valeur précise
    d'une dimension donnée (ex: dimension="SHOT_ZONE_BASIC", value="Mid-Range").

    dimension: nom de la colonne à filtrer (ex: "SHOT_ZONE_BASIC", "SHOT_CATEGORY", "PERIOD")
    value: la valeur précise à isoler dans cette colonne (ex: "Mid-Range", "Pull-up", 4)
    min_attempts: nombre minimum de tirs pour qu'un joueur soit inclus (fiabilité statistique)
    season_type: "Regular Season", "Playoffs", ou "Both"
    """
    data = _filter_season(df, season_type)
    data = data[data[dimension] == value]

    result = data.groupby("PLAYER_NAME").agg(
        attempts=("SHOT_MADE_FLAG", "count"),
        made=("SHOT_MADE_FLAG", "sum")
    )
    result["FG_PCT"] = (result["made"] / result["attempts"] * 100).round(1)

    result = result[result["attempts"] >= min_attempts]

    return result.sort_values("FG_PCT", ascending=False)

from nba_api.stats.endpoints import leaguedashplayerstats, leaguedashlineups


def _fetch_player_stats_single(team_id, season, season_type, measure_type, max_retries=3):
    for attempt in range(max_retries):
        try:
            data = leaguedashplayerstats.LeagueDashPlayerStats(
                season=season,
                season_type_all_star=season_type,
                team_id_nullable=team_id,
                measure_type_detailed_defense=measure_type,
                timeout=60
            )
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée ({season_type}, {measure_type}) : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction stats joueurs après {max_retries} tentatives")


def get_player_stats(team_id, season, season_type="Both", measure_type="Base"):
    """
    Récupère les stats agrégées par joueur (Base ou Advanced).
    season_type: "Regular Season", "Playoffs", ou "Both"
    measure_type: "Base" (AST, TOV, PTS...) ou "Advanced" (USG_PCT, NET_RATING...)
    """
    types_to_fetch = ["Regular Season", "Playoffs"] if season_type == "Both" else [season_type]

    all_dfs = []
    for st in types_to_fetch:
        print(f"Extraction stats joueurs {st} ({measure_type})...")
        df_temp = _fetch_player_stats_single(team_id, season, st, measure_type)
        df_temp["SEASON_TYPE"] = st
        all_dfs.append(df_temp)
        time.sleep(2)

    return pd.concat(all_dfs, ignore_index=True)

def _fetch_lineups_single(team_id, season, season_type, max_retries=3):
    for attempt in range(max_retries):
        try:
            data = leaguedashlineups.LeagueDashLineups(
                season=season,
                season_type_all_star=season_type,
                team_id_nullable=team_id,
                group_quantity=5,
                measure_type_detailed_defense="Advanced",
                timeout=60
            )
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée ({season_type}) : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction lineups après {max_retries} tentatives")


def get_lineups(team_id, season, season_type="Both", min_minutes=20, min_games=8):
    """
    Récupère les combinaisons de 5 joueurs et leurs stats (NET_RATING, OFF/DEF_RATING, minutes jouées ensemble).
    season_type: "Regular Season", "Playoffs", ou "Both"
    min_minutes: seuil minimum de minutes jouées ensemble pour garder une combinaison (fiabilité)
    min_games: seuil minimum de matchs joués ensemble pour garder une combinaison (fiabilité)
    """
    types_to_fetch = ["Regular Season", "Playoffs"] if season_type == "Both" else [season_type]

    all_dfs = []
    for st in types_to_fetch:
        print(f"Extraction lineups {st}...")
        df_temp = _fetch_lineups_single(team_id, season, st)
        df_temp["SEASON_TYPE"] = st
        all_dfs.append(df_temp)
        time.sleep(2)

    df = pd.concat(all_dfs, ignore_index=True)
    df = df[(df["MIN"] >= min_minutes) & (df["GP"] >= min_games)]

    return df.sort_values("NET_RATING", ascending=False)

from nba_api.stats.endpoints import teamplayeronoffdetails


def _fetch_onoff_single(team_id, season, season_type, max_retries=3):
    for attempt in range(max_retries):
        try:
            data = teamplayeronoffdetails.TeamPlayerOnOffDetails(
                team_id=team_id,
                season=season,
                season_type_all_star=season_type,
                measure_type_detailed_defense="Advanced",
                timeout=60
            )
            df_on = data.get_data_frames()[1]
            df_off = data.get_data_frames()[2]
            return df_on, df_off
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée ({season_type}) : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction on/off après {max_retries} tentatives")


def get_onoff(team_id, season, season_type="Regular Season", min_minutes=100):
    """
    Compare le NET_RATING de l'équipe quand chaque joueur est ON vs OFF le terrain.
    season_type: "Regular Season" ou "Playoffs" (pas de "Both" ici, comparaison sur une saison à la fois)
    min_minutes: seuil minimum de minutes jouées par le joueur (fiabilité)
    """
    df_on, df_off = _fetch_onoff_single(team_id, season, season_type)

    on = df_on[["VS_PLAYER_NAME", "MIN", "NET_RATING"]].rename(
        columns={"VS_PLAYER_NAME": "PLAYER_NAME", "MIN": "MIN_ON", "NET_RATING": "NET_RATING_ON"}
    )
    off = df_off[["VS_PLAYER_NAME", "MIN", "NET_RATING"]].rename(
        columns={"VS_PLAYER_NAME": "PLAYER_NAME", "MIN": "MIN_OFF", "NET_RATING": "NET_RATING_OFF"}
    )

    comparison = on.merge(off, on="PLAYER_NAME")
    comparison["NET_RATING_DIFF"] = (comparison["NET_RATING_ON"] - comparison["NET_RATING_OFF"]).round(1)

    comparison = comparison[comparison["MIN_ON"] >= min_minutes]

    return comparison.sort_values("NET_RATING_DIFF", ascending=False)

def player_efficiency_ratio(player_stats_df, min_minutes=100):
    """Calcule le ratio AST/TOV par joueur, filtré par volume minimum de minutes."""
    df = player_stats_df.copy()
    df["AST_TOV_RATIO"] = (df["AST"] / df["TOV"].replace(0, 1)).round(2)

    df = df[df["MIN"] >= min_minutes]

    return df[["SEASON_TYPE", "PLAYER_NAME", "MIN", "AST", "TOV", "AST_TOV_RATIO", "PLUS_MINUS"]].sort_values("AST_TOV_RATIO", ascending=False)