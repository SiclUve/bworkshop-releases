# Minimap Ressource

Affiche les ressources récoltables de Dofus 3 par-dessus la minimap du jeu : elles suivent le
zoom, le déplacement et la taille de la minimap. Filtres par métier, ressource et niveau, suivi
des récoltes avec délai de repousse, raccourcis configurables. Interface en français et en
anglais.

Outil communautaire non officiel. Aucun accès réseau, aucun compte.

## Installation (utilisateurs)

- **Windows** : lancer `MinimapRessource-<version>-Setup.exe`, choisir la langue, suivre
  l'installeur.
- **macOS** : ouvrir `MinimapRessource-<version>-<arch>.dmg` et glisser l'application dans
  Applications. Au premier lancement, autoriser « Enregistrement de l'écran » dans
  Réglages système > Confidentialité et sécurité.

Tout est fourni avec l'application (cartes, icônes, ressources) : elle fonctionne dès
l'installation. Dofus doit être en mode fenêtré ou plein écran fenêtré.

## Utilisation

- Icône près de l'horloge (barre des menus sur macOS) : clic pour les réglages, clic droit pour
  le menu.
- Raccourcis par défaut (modifiables dans l'onglet Raccourcis) :
  - `Ctrl+Alt+X` : marquer / démarquer la map sous la souris comme récoltée ;
  - `Ctrl+Alt+M` : afficher / masquer l'overlay ;
  - `Ctrl+Alt+R` : mode clic (chaque clic sur une map la marque).
  Sur macOS, `⌘` remplace `Ctrl`.
- Le délai de repousse se règle par métier : le jeu ne le donne pas, c'est une estimation.

## Développement

Prérequis : Python 3.12 et Node.js.

```powershell
pip install --user UnityPy opencv-python-headless pillow mss dxcam   # macOS : pyobjc-framework-Quartz à la place de dxcam
cd overlay
npm install
npm start          # ou double-clic sur « Minimap Ressource.bat » (Windows)
```

En développement, les données sont lues dans `~/.minimap-ressource/cache` (variable
`MR_CACHE`). Pour les construire depuis une installation de Dofus 3 (variable `DOFUS_DIR`
si elle n'est pas à l'emplacement habituel) :

```powershell
python tools/engine.py setup      # tuiles, catalogue, ressources, assemblage, icônes, points de repère
```

Ces étapes existent aussi en scripts séparés dans `tools/`, dans cet ordre :
`extract_worldmap_tiles`, `worldmap_catalog`, `build_resources`, `assemble_worldmap`,
`extract_icons`, puis `detector.py --build`. À refaire après une mise à jour du jeu qui change
les cartes, puis reconstruire l'installeur.

Tests :
- `python tools/test_detector.py 40` : détection sur captures synthétiques ;
- `python tools/lab.py all` : banc complet (détection à froid, séquences animées). Pour rejouer
  des vidéos de jeu : variable `MR_LAB_VIDEOS` (motif de fichiers, ex. `D:\captures\*.mp4`) ;
- `npm run demo -- <capture.png>` : pose l'overlay sur une capture, sans le jeu.

Visionneuse de la carte (outil de mise au point) : `python tools/serve.py`, puis ouvrir
l'adresse locale affichée.

## Construire les installeurs

Windows (sur Windows) :

```powershell
cd tools
python pack_data.py       # données embarquées -> bundle-data\ (~120 Mo)
python -m PyInstaller engine.spec --noconfirm --distpath ..\engine-dist\win
cd ..\overlay
npm run dist:win          # -> dist\MinimapRessource-<version>-Setup.exe
```

macOS (sur un Mac, Apple Silicon ou Intel) :

```sh
pip3 install opencv-python-headless mss pyobjc-framework-Quartz pyinstaller
# copier le dossier bundle-data/ construit sur Windows (ou le refaire avec pack_data.py)
cd tools && python3 -m PyInstaller engine.spec --noconfirm --distpath ../engine-dist/mac
cd ../overlay && npm install && npm run dist:mac      # -> dist/MinimapRessource-<version>-<arch>.dmg
```

Puis générer les empreintes à publier avec l'installeur :

```powershell
.\tools\checksums.ps1      # -> dist\SHA256SUMS.txt
```

Les installeurs ne sont pas signés numériquement (un certificat coûte plusieurs centaines
d'euros par an). Windows SmartScreen et macOS Gatekeeper affichent donc un avertissement au
premier lancement (« Informations complémentaires > Exécuter quand même » ; sur macOS, clic
droit > Ouvrir). Pour vérifier que le fichier n'a pas été modifié, comparer son empreinte avec
`SHA256SUMS.txt` : `Get-FileHash MinimapRessource-<version>-Setup.exe -Algorithm SHA256`.

Les mises à jour passent par le launcher Bworkshop : l'application elle-même ne se connecte
jamais à Internet. Après une mise à jour de Dofus qui change les cartes, refaire
`engine.py setup`, `pack_data.py` puis l'installeur, et publier une nouvelle version.

## Licence

Code source sous licence **MIT** (`LICENSE`), © 2026 Bworkshop. Les images, icônes, noms et
données du jeu Dofus restent la propriété d'Ankama. Polices Lacquer et Nunito Sans sous
licence SIL OFL 1.1 ; composants tiers : `overlay/licenses/THIRD_PARTY_NOTICES.txt`.

## Données

- **Cartes du monde, icônes, noms (FR/EN), métiers, niveaux** : extraits du jeu par
  `engine.py setup`, puis embarqués dans l'installeur par `pack_data.py` (`bundle-data/`).
- **Ressources présentes par map** : `overlay/data/harvest-maps.json` (source de
  `build_resources.py`).
- **Projection** : coin haut-gauche de la map `(x, y)` = `(origineX + largeur·x,
  origineY + hauteur·y)` px sur la carte du monde au zoom 1.0 (table des cartes du monde du jeu).

## Structure

- `overlay/` : application Electron (overlay, réglages, traductions `i18n.js`, `licenses/`).
- `tools/engine.py` : moteur d'analyse (détecteur ; préparation des données en développement),
  empaqueté par `engine.spec`.
- `tools/detector.py` : reconnaissance et suivi de la minimap ; `tools/osapi.py` : fenêtre,
  capture et souris selon le système.
- `app/` : visionneuse de mise au point.
- `PLAN.md` : avancement.
