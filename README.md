# NBA Performance Analytics — Jalen Brunson

Projet d'analyse de performance basketball utilisant l'API stats NBA.
Objectif : démontrer une capacité à manipuler de la donnée spatiale/semi-structurée 
et à en extraire des insights exploitables par un staff technique.

## Contenu

- `notebooks/01_brunson_shotchart.ipynb` — analyse complète : shot charts, 
  performance par zone vs ligue, profil de tir, clutch time, saison régulière vs playoffs
- `src/nba_shots.py` — module réutilisable d'extraction et d'analyse

## Stack

Python, `nba_api`, pandas, matplotlib, seaborn

## Setup

\`\`\`bash
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
\`\`\`

## Résultats clés

- Brunson surperforme la moyenne de la ligue de +8.5 points en Mid-Range (50.2% vs 41.7%)
- Performance stable entre saison régulière et playoffs (46.7% vs 46.5%)
- Léger mieux en clutch time (49.4% vs 46.4% en situation normale, sur 166 tirs)
- Analyse d'impact (Lineups + On/Off) : Jose Alvarado et Jeremy Sochan montrent les meilleurs différentiels de performance individuelle (+7.9 et +11.4 Net Rating), suggérant un possible sous-usage offensif
- Karl-Anthony Towns a un impact individuel positif (+2.0), nuançant la sous-performance apparente de certains lineups où il apparaît — signal d'alchimie collective plutôt que de performance individuelle