# Minimap Ressource — plan

Overlay de bureau (Windows, macOS) qui affiche les ressources récoltables par-dessus la minimap de
Dofus 3, avec filtres, suivi des récoltes et recalage automatique en continu.

## Principes
- Les cartes, icônes et ressources sont extraites du jeu une fois (développement), puis
  embarquées dans l'installeur : l'application installée ne touche jamais aux fichiers de Dofus.
- Pas de lecture de la mémoire du jeu, pas d'injection, pas d'envoi de clics ou de touches.
  L'overlay lit l'écran, la position de la souris et le nom du programme de la fenêtre.
- Données locales uniquement : pas de compte, pas de télémétrie, aucun accès réseau.

## Architecture
- `overlay/` : application Electron (overlay transparent, réglages, préparation, icône de
  notification, raccourcis). Interface en français et en anglais (`i18n.js`).
- `tools/engine.py` : moteur d'analyse, empaqueté en exécutable autonome (`engine.spec`).
  - `setup` : prépare le cache depuis le jeu (tuiles, catalogue, ressources, assemblage,
    icônes, points de repère SIFT).
  - `serve` : détecteur en continu (`detector.py`), une ligne JSON par analyse.
- `tools/osapi.py` : ce qui dépend du système (fenêtre du jeu, capture, souris).
- `overlay/data/harvest-maps.json` : ressources présentes par map, et en quelle quantité. Le
  client connaît la case des éléments récoltables, mais pas leur type.

## Fait
- Carte du monde reconstituée (16 mondes), projection vérifiée sur les maps du jeu.
- Détecteur : SIFT + RANSAC, cadre de la minimap, suivi par corrélation de phase sur image clé,
  suivi du curseur pendant un glissement, état mémorisé entre deux lancements.
- Banc de test `tools/lab.py` (détection à froid, séquences animées, rejeu de vidéos).
- Overlay : icônes, infobulle, marquage des récoltes, délais de repousse par métier,
  raccourcis configurables, direction artistique « carnet de métier ».
- Barre de titre intégrée, logo, interface FR/EN, données embarquées, installeur Windows
  (FR/EN), configuration de build macOS.

## Reste à faire
- macOS : construire et tester sur un Mac (le moteur doit être empaqueté sur macOS). À
  vérifier : nom de la fenêtre du jeu, autorisation « Enregistrement de l'écran », Retina.
- Signature de code (Windows et macOS), sinon avertissement au premier lancement.
- Assemblage des cartes aux zooms 0.2 et 0.4 (arrondi des tuiles de bord).
- Lissage temporel et regroupement en grappes à faible zoom.
