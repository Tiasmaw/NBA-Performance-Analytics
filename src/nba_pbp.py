"""
nba_pbp.py
Extraction et analyse du Play-by-Play NBA : stats détaillées par match,
par adversaire, et par quart-temps.
"""

import time
import pandas as pd
import re
import os
from nba_api.stats.endpoints import playergamelog
from nba_api.stats.endpoints import playbyplayv3
from nba_api.stats.endpoints import leagueseasonmatchups
from nba_api.stats.endpoints import shotchartdetail



def get_game_log(player_id, season, season_type="Regular Season", max_retries=3):
    """
    Récupère la liste des matchs joués par un joueur sur une saison,
    avec l'adversaire, la date, et le résultat.
    """
    for attempt in range(max_retries):
        try:
            data = playergamelog.PlayerGameLog(
                player_id=player_id,
                season=season,
                season_type_all_star=season_type,
                timeout=60
            )
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction game log après {max_retries} tentatives")

def filter_by_opponent(game_log, opponent_abbr):
    """
    Filtre le game log sur un adversaire précis (ex: "BOS" pour Boston).
    """
    return game_log[game_log["MATCHUP"].str.contains(opponent_abbr)]


def extract_assists(pbp_df):
    """
    Extrait les passes décisives depuis la colonne description.
    Retourne un DataFrame avec une ligne par assist : qui a fait la passe, sur quel tir.
    """
    assists = []

    made_shots = pbp_df[pbp_df["actionType"] == "Made Shot"]

    for _, row in made_shots.iterrows():
        match = re.search(r"\(([\w\s.\'-]+?) (\d+) AST\)", row["description"])
        if match:
            assists.append({
                "gameId": row["gameId"],
                "period": row["period"],
                "scorer": row["playerName"],
                "assister_name": match.group(1).strip(),
                "description": row["description"]
            })

    return pd.DataFrame(assists)

def extract_steals(pbp_df):
    """
    Extrait les interceptions depuis la colonne description.
    """
    steals = []

    steal_rows = pbp_df[pbp_df["description"].str.contains("STEAL", na=False)]

    for _, row in steal_rows.iterrows():
        match = re.search(r"^([\w\s.\'-]+?) STEAL", row["description"])
        if match:
            steals.append({
                "gameId": row["gameId"],
                "period": row["period"],
                "stealer_name": match.group(1).strip(),
                "description": row["description"]
            })

    return pd.DataFrame(steals)

def extract_blocks(pbp_df):
    """
    Extrait les contres depuis la colonne description.
    """
    blocks = []

    block_rows = pbp_df[pbp_df["description"].str.contains("BLOCK", na=False)]

    for _, row in block_rows.iterrows():
        match = re.search(r"^([\w\s.\'-]+?) BLOCK", row["description"])
        if match:
            blocks.append({
                "gameId": row["gameId"],
                "period": row["period"],
                "blocker_name": match.group(1).strip(),
                "description": row["description"]
            })

    return pd.DataFrame(blocks)

def extract_rebounds(pbp_df):
    """
    Extrait les rebonds individuels (exclut les rebonds d'équipe).
    """
    rebounds = pbp_df[
        (pbp_df["actionType"] == "Rebound") & (pbp_df["playerName"].notna()) & (pbp_df["playerName"] != "")
    ][["gameId", "period", "personId", "playerName", "description"]].copy()

    rebounds = rebounds.rename(columns={"playerName": "rebounder_name"})
    return rebounds


def extract_turnovers(pbp_df):
    """
    Extrait les pertes de balle individuelles (exclut les turnovers d'équipe type shot clock).
    """
    turnovers = pbp_df[
        (pbp_df["actionType"] == "Turnover") & (pbp_df["playerName"].notna()) & (pbp_df["playerName"] != "")
    ][["gameId", "period", "personId", "playerName", "subType", "description"]].copy()

    turnovers = turnovers.rename(columns={"playerName": "turnover_player_name"})
    return turnovers

def build_quarter_boxscore(pbp_df):
    """
    Construit un box score complet (points, rebonds offensifs/défensifs, passes, 
    interceptions, contres, pertes) par joueur et par quart-temps.
    """
    assists = extract_assists(pbp_df)
    steals = extract_steals(pbp_df)
    blocks = extract_blocks(pbp_df)
    rebounds = extract_rebounds_detailed(pbp_df)
    turnovers = extract_turnovers(pbp_df)

    ast_counts = assists.groupby(["period", "assister_name"]).size().reset_index(name="AST")
    ast_counts = ast_counts.rename(columns={"assister_name": "PLAYER_NAME"})

    stl_counts = steals.groupby(["period", "stealer_name"]).size().reset_index(name="STL")
    stl_counts = stl_counts.rename(columns={"stealer_name": "PLAYER_NAME"})

    blk_counts = blocks.groupby(["period", "blocker_name"]).size().reset_index(name="BLK")
    blk_counts = blk_counts.rename(columns={"blocker_name": "PLAYER_NAME"})

    oreb_counts = rebounds[rebounds["rebound_type"] == "OREB"].groupby(["period", "rebounder_name"]).size().reset_index(name="OREB")
    oreb_counts = oreb_counts.rename(columns={"rebounder_name": "PLAYER_NAME"})

    dreb_counts = rebounds[rebounds["rebound_type"] == "DREB"].groupby(["period", "rebounder_name"]).size().reset_index(name="DREB")
    dreb_counts = dreb_counts.rename(columns={"rebounder_name": "PLAYER_NAME"})

    tov_counts = turnovers.groupby(["period", "turnover_player_name"]).size().reset_index(name="TOV")
    tov_counts = tov_counts.rename(columns={"turnover_player_name": "PLAYER_NAME"})

    pts_counts = extract_points(pbp_df)

    boxscore = ast_counts.merge(stl_counts, on=["period", "PLAYER_NAME"], how="outer")
    boxscore = boxscore.merge(blk_counts, on=["period", "PLAYER_NAME"], how="outer")
    boxscore = boxscore.merge(oreb_counts, on=["period", "PLAYER_NAME"], how="outer")
    boxscore = boxscore.merge(dreb_counts, on=["period", "PLAYER_NAME"], how="outer")
    boxscore = boxscore.merge(tov_counts, on=["period", "PLAYER_NAME"], how="outer")
    boxscore = boxscore.merge(pts_counts, on=["period", "PLAYER_NAME"], how="outer")

    boxscore = boxscore.fillna(0)
    for col in ["AST", "STL", "BLK", "OREB", "DREB", "TOV", "PTS"]:
        boxscore[col] = boxscore[col].astype(int)

    boxscore["REB"] = boxscore["OREB"] + boxscore["DREB"]

    return boxscore.sort_values(["period", "PLAYER_NAME"])


def _fetch_pbp_single(game_id, max_retries=3):
    """Extrait les passes décisives depuis la colonne description (format texte parsé)."""
    for attempt in range(max_retries):
        try:
            data = playbyplayv3.PlayByPlayV3(game_id=game_id, timeout=60)
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée (match {game_id}) : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction PBP après {max_retries} tentatives pour le match {game_id}")


def get_pbp_multi_games(game_ids, save_dir="../data/raw/pbp", max_retries=3):
    """
    Récupère le Play-by-Play de plusieurs matchs, avec sauvegarde locale.
    Si un match a déjà été extrait, le recharge depuis le disque plutôt que de refaire l'appel API.
    """
    os.makedirs(save_dir, exist_ok=True)
    all_pbp = {}

    for game_id in game_ids:
        filepath = os.path.join(save_dir, f"{game_id}.csv")

        if os.path.exists(filepath):
            print(f"Match {game_id} déjà en local, chargement...")
            df_game = pd.read_csv(filepath)
        else:
            print(f"Extraction match {game_id}...")
            df_game = _fetch_pbp_single(game_id, max_retries)
            df_game.to_csv(filepath, index=False)
            time.sleep(2)

        all_pbp[game_id] = df_game

    return all_pbp

def build_multi_game_boxscore(game_ids, game_log, save_dir="../data/raw/pbp"):
    """
    Construit un box score par quart-temps pour plusieurs matchs, avec l'adversaire attaché.
    """
    all_pbp = get_pbp_multi_games(game_ids, save_dir)

    all_boxscores = []
    for game_id, df_game in all_pbp.items():
        box = build_quarter_boxscore(df_game)
        box["gameId"] = game_id
        all_boxscores.append(box)

    combined = pd.concat(all_boxscores, ignore_index=True)

    game_log_lookup = game_log[["Game_ID", "MATCHUP", "GAME_DATE"]].rename(columns={"Game_ID": "gameId"})
    combined["gameId"] = combined["gameId"].astype(str)
    game_log_lookup["gameId"] = game_log_lookup["gameId"].astype(str)

    combined = combined.merge(game_log_lookup, on="gameId", how="left")

    return combined

def extract_rebounds_detailed(pbp_df):
    """
    Extrait les rebonds individuels en distinguant offensifs (OREB) et défensifs (DREB),
    en comparant les compteurs cumulés d'un rebond au suivant pour chaque joueur.
    """
    rebounds = pbp_df[
        (pbp_df["actionType"] == "Rebound") & (pbp_df["playerName"].notna()) & (pbp_df["playerName"] != "")
    ].copy()

    parsed = rebounds["description"].str.extract(r"Off:(\d+) Def:(\d+)")
    rebounds["off_cum"] = parsed[0].astype(int)
    rebounds["def_cum"] = parsed[1].astype(int)

    rebounds = rebounds.sort_values(["personId", "actionNumber"])

    rebounds["prev_off"] = rebounds.groupby("personId")["off_cum"].shift(1).fillna(0)

    rebounds["rebound_type"] = rebounds.apply(
        lambda row: "OREB" if row["off_cum"] > row["prev_off"] else "DREB", axis=1
    )

    rebounds = rebounds.rename(columns={"playerName": "rebounder_name"})
    return rebounds[["gameId", "period", "personId", "rebounder_name", "rebound_type", "description"]].sort_values(["gameId", "period"])

from nba_api.stats.endpoints import leagueseasonmatchups


def _fetch_matchups_single(off_player_id, season, season_type, max_retries=3):
    for attempt in range(max_retries):
        try:
            data = leagueseasonmatchups.LeagueSeasonMatchups(
                season=season,
                season_type_playoffs=season_type,
                off_player_id_nullable=off_player_id,
                timeout=60
            )
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction matchups après {max_retries} tentatives")


def get_matchups(off_player_id, season, season_type="Both", def_team_id=None, max_retries=3):
    """
    Récupère les matchups d'un joueur (en attaque) contre les défenseurs affrontés.
    season_type: "Regular Season", "Playoffs", ou "Both"
    def_team_id: optionnel, restreint aux défenseurs d'une équipe précise

    LIMITE CONNUE : l'endpoint LeagueSeasonMatchups ne retourne aucune donnée en Playoffs
    (vérifié sur la saison 2025-26, sans filtre joueur/équipe : 0 lignes). Si season_type="Both"
    ou "Playoffs" est demandé, la partie Playoffs sera systématiquement vide sans lever d'erreur.
    Ne pas interpréter une absence de résultat en Playoffs comme "le joueur n'a pas affronté 
    cet adversaire" — vérifier d'abord via get_game_log() si le match a réellement eu lieu.

    Donnée basée sur le tracking optique NBA — à utiliser avec prudence même en saison régulière, 
    en croisant toujours avec MATCHUP_MIN avant d'interpréter un chiffre (volumes souvent faibles).
    """
    types_to_fetch = ["Regular Season", "Playoffs"] if season_type == "Both" else [season_type]

    all_dfs = []
    for st in types_to_fetch:
        for attempt in range(max_retries):
            try:
                data = leagueseasonmatchups.LeagueSeasonMatchups(
                    season=season,
                    season_type_playoffs=st,
                    off_player_id_nullable=off_player_id,
                    def_team_id_nullable=def_team_id,
                    timeout=60
                )
                df_temp = data.get_data_frames()[0]
                df_temp["SEASON_TYPE"] = st
                all_dfs.append(df_temp)
                break
            except Exception as e:
                print(f"  Tentative {attempt + 1} échouée ({st}) : {e}")
                time.sleep(3)
        time.sleep(2)

    return pd.concat(all_dfs, ignore_index=True)


def get_matchup_vs_defender(off_player_id, def_player_id=None, def_player_name=None, 
                             season="2025-26", season_type="Both", def_team_id=None):
    """
    Retourne les stats d'un attaquant face à un défenseur précis (ou une équipe entière).
    Préférer def_player_id (sans ambiguïté) à def_player_name (recherche texte).

    LIMITE CONNUE : aucune donnée disponible en Playoffs (voir get_matchups()). 
    Pour une analyse de matchup en Playoffs, utiliser le Play-by-Play (extract_*, 
    build_quarter_boxscore) sur les game_id concernés à la place.
    """
    df = get_matchups(off_player_id, season, season_type, def_team_id)

    if def_player_id is not None:
        return df[df["DEF_PLAYER_ID"] == def_player_id]
    elif def_player_name is not None:
        return df[df["DEF_PLAYER_NAME"].str.contains(def_player_name, na=False)]
    else:
        return df

def extract_points(pbp_df):
    """
    Extrait les points marqués par joueur et par quart-temps, à partir des tirs 
    réussis (2/3 points) et lancers-francs réussis du Play-by-Play.
    """
    made_shots = pbp_df[pbp_df["actionType"] == "Made Shot"][["gameId", "period", "personId", "playerName", "shotValue"]].copy()
    made_shots = made_shots.rename(columns={"shotValue": "points", "playerName": "PLAYER_NAME"})

    made_fts = pbp_df[
        (pbp_df["actionType"] == "Free Throw") & (~pbp_df["description"].str.contains("MISS", na=False))
    ][["gameId", "period", "personId", "playerName"]].copy()
    made_fts["points"] = 1
    made_fts = made_fts.rename(columns={"playerName": "PLAYER_NAME"})

    all_points = pd.concat([made_shots, made_fts], ignore_index=True)

    points_by_quarter = all_points.groupby(["period", "PLAYER_NAME"])["points"].sum().reset_index(name="PTS")

    return points_by_quarter

def add_home_away(game_log):
    """
    Ajoute une colonne HOME_AWAY ("Home"/"Away") au game log, déduite de MATCHUP.
    """
    game_log = game_log.copy()
    game_log["HOME_AWAY"] = game_log["MATCHUP"].apply(lambda x: "Home" if "vs." in x else "Away")
    return game_log

def add_rest_days(game_log):
    """
    Ajoute une colonne DAYS_REST (nombre de jours depuis le match précédent) 
    et IS_BACK_TO_BACK (True si 0-1 jour de repos).
    """
    game_log = game_log.copy()
    game_log["GAME_DATE"] = pd.to_datetime(game_log["GAME_DATE"])
    game_log = game_log.sort_values("GAME_DATE")

    game_log["DAYS_REST"] = game_log["GAME_DATE"].diff().dt.days
    game_log["IS_BACK_TO_BACK"] = game_log["DAYS_REST"] <= 1

    return game_log.sort_values("GAME_DATE", ascending=False)

def get_opponent_shots(team_id, season, season_type="Regular Season", max_retries=3):
    """
    Récupère tous les tirs subis par une équipe (tirs de tous ses adversaires 
    lors des matchs contre elle).
    """
    for attempt in range(max_retries):
        try:
            data = shotchartdetail.ShotChartDetail(
                team_id=0,
                player_id=0,
                season_nullable=season,
                season_type_all_star=season_type,
                context_measure_simple="FGA",
                opponent_team_id=team_id,
                timeout=60
            )
            return data.get_data_frames()[0]
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction tirs subis après {max_retries} tentatives")


def get_league_avg_by_zone(season, season_type="Regular Season", max_retries=3):
    """
    Récupère les moyennes de FG% par zone pour toute la ligue (référence de comparaison).
    """
    for attempt in range(max_retries):
        try:
            data = shotchartdetail.ShotChartDetail(
                team_id=0,
                player_id=0,
                season_nullable=season,
                season_type_all_star=season_type,
                context_measure_simple="FGA",
                timeout=60
            )
            df_league = data.get_data_frames()[1]
            league_zone = df_league.groupby("SHOT_ZONE_BASIC").agg(
                league_fga=("FGA", "sum"),
                league_fgm=("FGM", "sum")
            )
            league_zone["LEAGUE_FG_PCT"] = (league_zone["league_fgm"] / league_zone["league_fga"] * 100).round(1)
            return league_zone
        except Exception as e:
            print(f"  Tentative {attempt + 1} échouée : {e}")
            time.sleep(3)
    raise Exception(f"Échec extraction moyennes ligue après {max_retries} tentatives")


def get_defense_by_zone(team_id, season, season_type="Regular Season"):
    """
    Compare le FG% subi par une équipe, zone par zone, à la moyenne de la ligue.
    Un DIFF_VS_LEAGUE négatif signifie que l'équipe défend mieux que la moyenne 
    dans cette zone (elle concède moins de %tir que les autres équipes de la ligue).
    """
    df_opponent = get_opponent_shots(team_id, season, season_type)

    defense_zone = df_opponent.groupby("SHOT_ZONE_BASIC").agg(
        attempts=("SHOT_MADE_FLAG", "count"),
        made=("SHOT_MADE_FLAG", "sum")
    )
    defense_zone["FG_PCT_ALLOWED"] = (defense_zone["made"] / defense_zone["attempts"] * 100).round(1)

    league_zone = get_league_avg_by_zone(season, season_type)

    comparison = defense_zone.join(league_zone[["LEAGUE_FG_PCT"]])
    comparison["DIFF_VS_LEAGUE"] = (comparison["FG_PCT_ALLOWED"] - comparison["LEAGUE_FG_PCT"]).round(1)

    return comparison.sort_values("DIFF_VS_LEAGUE")