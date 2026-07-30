# NBA Performance Analytics — Jalen Brunson & New York Knicks (2025-26)

Basketball performance analytics project — shot charts, lineup efficiency, and player 
impact analysis built with Python and the NBA stats API.

Analyse de performance basketball combinant plusieurs niveaux de lecture : une étude 
approfondie du profil de tir de Jalen Brunson (zones, types de tir, clutch time, saison 
régulière vs playoffs), une analyse d'équipe élargie à l'ensemble du roster (gestion du 
ballon, meilleures combinaisons de joueurs, impact individuel de chacun), et une 
reconstruction détaillée de box scores par quart-temps et par adversaire à partir du 
Play-by-Play brut.

Objectif : démontrer une capacité à extraire des insights exploitables par un staff 
technique, à partir de données spatiales et statistiques brutes.

## Contenu

- `notebooks/Knicks_performance_analysis.ipynb` — shot charts, performance par zone vs 
  ligue, profil de tir, clutch time, saison régulière vs playoffs, stats avancées d'équipe 
  (AST/TOV, Usage%, Net Rating), meilleures combinaisons de 5 (lineups), impact individuel 
  (On/Off)
- `notebooks/02_pbp_matchup_analysis.ipynb` — extraction et validation du Play-by-Play, 
  box score détaillé par quart-temps et par adversaire, matchups directs attaquant/défenseur
- `src/nba_shots.py` — module réutilisable d'extraction et d'analyse (shots, stats joueurs, 
  lineups, on/off)
- `src/nba_pbp.py` — module réutilisable pour le Play-by-Play (game log, extraction 
  assists/steals/blocks/rebonds/turnovers, box score par quart-temps, matchups)
- `data/raw/pbp/` — cache local du Play-by-Play brut par match (non versionné)
- `outputs/figures/` — visualisations exportées

## Stack

Python, `nba_api`, pandas, matplotlib, seaborn

## Setup

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Résultats clés

**Profil de tir (Brunson)**
- Surperforme la moyenne de la ligue de +8.5 points en Mid-Range (50.2% vs 41.7%)
- Performance stable entre saison régulière et playoffs (46.7% vs 46.5%)
- Léger mieux en clutch time (49.4% vs 46.4% en situation normale, sur 166 tirs)

**Analyse d'équipe (Lineups + On/Off)**
- Jose Alvarado et Jeremy Sochan montrent les meilleurs différentiels de performance 
  individuelle (+7.9 et +11.4 Net Rating), suggérant un possible sous-usage offensif
- Karl-Anthony Towns a un impact individuel positif (+2.0), nuançant la sous-performance 
  apparente de certains lineups où il apparaît — signal d'alchimie collective plutôt que 
  de performance individuelle

**Play-by-Play et matchups**
- Reconstruction validée d'un box score complet (assists, steals, blocks, rebonds 
  offensifs/défensifs, turnovers) par quart-temps, à partir des événements bruts du match — 
  chaque extraction vérifiée contre le box score officiel
- Analyse de matchups directs attaquant/défenseur (ex : Brunson vs Derrick White) via 
  tracking optique NBA

## Limites connues

- `LeagueSeasonMatchups` (matchups directs attaquant/défenseur) ne retourne aucune donnée 
  en Playoffs — vérifié sur la saison 2025-26, sans filtre joueur/équipe. Utilisable en 
  saison régulière uniquement ; pour du Playoffs, passer par le Play-by-Play directement.
- Les analyses filtrées sur un faible volume (peu de tirs, peu de minutes, peu de matchs) 
  sont signalées comme peu fiables statistiquement plutôt qu'exclues silencieusement — 
  toujours croiser un chiffre marquant avec son volume d'échantillon avant de le retenir.
- Le Play-by-Play est extrait match par match (pas par saison entière comme les autres 
  endpoints), avec mise en cache locale (`data/raw/pbp/`) pour éviter de re-télécharger 
  les matchs déjà traités.