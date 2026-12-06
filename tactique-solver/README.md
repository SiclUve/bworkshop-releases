# Tactique Solver

Assistant pour 9 combats tactiques de Dofus 3, au choix : **Bolgrot, Minogolem, Rainikrone, Grougalorasalar, Ocre d'ambre,
Wukin et Wukang, Malédiction de Crâ, Invocation d'Osamodas (Vulbis), Furye (Turquoise)**.
Il lit l'écran, calcule, puis montre **par-dessus le jeu** la case à viser.

Il ne joue jamais à ta place : aucun clic ni touche envoyés, pas de lecture mémoire, pas de réseau. Il lit une capture
d'écran, la position de la souris au moment d'un clic gauche, et ses raccourcis clavier.

## Lancer

`dist\TactiqueSolver.exe`, ou `lancer.bat` avec Python. Le jeu doit être en fenêtré ou fenêtré plein écran.
Choisis le combat en haut du panneau.

**Mac (bêta, jamais essayé sur un vrai Mac)** : dans le dossier, `bash build_mac.sh` construit `dist/TactiqueSolver.app`
(Python 3.10+ et `xcode-select --install` nécessaires). Au premier lancement, autorise l'appli dans Réglages Système →
Confidentialité et sécurité → *Enregistrement de l'écran* et *Accessibilité*. Joue en fenêtré (pas en plein écran macOS :
l'overlay ne peut pas s'afficher dans un autre espace). Les touches F6… demandent `fn` si les touches F sont réglées
sur les fonctions spéciales ; sinon change-les dans Options → Raccourcis.

| Touche | Effet |
|---|---|
| F6 | lire l'écran et calculer |
| F7 / F5 | étape suivante / précédente |
| F8 | afficher / cacher l'overlay |
| F9 | comparer l'écran à la prévision |
| F10 | corriger la case sous la souris |
| F11 | basculer le mode minimal du panneau |

Tous les raccourcis sont modifiables directement dans **Options ▾ → Raccourcis…** (et la fenêtre du panneau est redimensionnable depuis les 4 angles ; bouton **?** en haut pour la légende).

Le petit plateau du panneau se corrige au clic. Les cases « ? » sont à contrôler avant de jouer.

**Calibration** (une fois par combat et par résolution) : 2 clics, puis flèches et + / - si besoin, Entrée pour valider.
Rainikrone trouve son plateau tout seul.

**Recalculer** et **Chercher plus** repartent de l'étape affichée (Grougalorasalar : du début du tour). **Recommencer** remet le combat au début.

## Ce qui s'affiche sur le jeu

- **Cases** : losange cyan « 1 » = à viser maintenant ; losanges clairs « 2 », « 3 » = ensuite ; blanc pointillé = toi ; rose =
  arrivée ; vert = but ; hachures rouges = à éviter. Seules les cases utiles sont dessinées, sans toucher leur bordure.
- **Bande du tour** : icônes des gestes dans l'ordre, celui du moment en grand, puis « Passer ». Elle se range d'elle-même
  où elle gêne le moins.
- **Affichage simple ou détaillé** : le détaillé ajoute les chiffres du combat, les hachures et le « Pourquoi ».
- **Placer la bande** (facultatif) : un clic choisit l'endroit ; Espace remet le placement automatique.

Rien n'est dessiné sur les barres de sorts ni les fenêtres du jeu : seulement la carte et la bande du tour.
Les icônes des sorts et des actions sont les vraies icônes du jeu (© Ankama), issues des données publiques du jeu
(`assets/ui/app/sort_*.png` et `ui_*.png`). Le trophée « Gagné », les emblèmes des combats et l'icône de l'application sont peints pour l'application.

## Les combats

**Bolgrot.** Règle tes PV (ils dépendent du personnage). Calibre en cliquant la case orange sous le dragon, puis ta case.
Au début de **chaque tour**, dès le tour 1 : F6, vérifie les feux et les 6 nouveaux glyphes, suis les étapes, passe ton
tour. Écarte la frise des tours et les fenêtres du plateau : une icône peut passer pour un glyphe. S'il n'y a pas
6 glyphes, rien n'est calculé tant que tu n'as pas corrigé ou confirmé avec « Recalculer ».

**Rainikrone.** Au tour 1, sans bouger, souris hors du plateau : F6. Règle tes PA par tour. Le sort à lancer est
« Pirouette majestueuse » (1 PA, une case).

**Grougalorasalar.** Calibre sur le centre de la carte, règle tes lancers et tes PA, puis F6 à chaque tour. Vérifie les
piliers, le motif et ta position.

**Minogolem.** Au placement, reste sur la case la plus basse du labyrinthe (ou bascule sur « Départ : haut-gauche » dans
le panneau si tu t'es placé sur la case juste à côté). Pas de lecture d'écran : passe le 1er tour et saisis les états
annoncés (les 2 premiers de chaque bloc).
Quand deux lignes ont la même durée, celle sans sablier est l'état déjà joué.

**Ocre d'ambre** (*Le serment de l'ambre*, Memory de 32 Malters). Calibre depuis ta case de départ, puis F6. La bande dit
quoi lancer ; après chaque sort, réponds :
- *Prescience* : F6 lit les glyphes verts, F10 corrige la case sous la souris, puis **Valider** (ou F7).
- *Intuition* et *Perception* : clique le type (Malbois, Malépik, Maltrio, Malzerb, Vide) de la case « 1 », puis « 2 »…
- *Malter rouge* : tous les 2 tours, F10 sur sa nouvelle case.

La carte garde tout en mémoire : point = Malter repéré, B / É / T / Z = son type. « ⌫ » revient avant la dernière réponse.
Option « Repérer en survolant » : Perception sélectionnée sans être lancée, la prévisualisation de ton personnage
annonce +1 PV sur un Malter caché (confirmé par des retours joueurs sur Dofus 3).

**Wukin et Wukang** (*En ce jardin qui nous unit*, Dofus Tacheté). Calibre depuis ta case de départ. Quand les 20 souffles
sont là, F6 : contrôle les couleurs (F10 ou clic : noir, blanc, rien), puis suis la bande jusqu'à ce que tous soient de la
même couleur. Pastille N / B sur la carte : la couleur que prendra ce souffle. F6 à chaque tour relit tout et recalcule.

**Malédiction de Crâ** (*Le destin de Kalisthe*). Le placement de départ est connu : calibre sur l'élémentaire le plus à
gauche puis le plus à droite, et F6. La bande dit où te placer et quoi cibler (cyan = cible, rose = l'élémentaire avec
lequel elle échange). Quand elle demande où est la Malédiction, choisis dans le panneau les 4 chiffres romains affichés
au-dessus d'elle (ils donnent ses 8 prochaines cases), ou F10 sur sa case. F10 sur ta bande de cases corrige ta position, sur un élémentaire son élément ; « ⌫ » revient en arrière.

**Invocation d'Osamodas** (*Le temps des secrets*, Dofus Vulbis). Pas de calibration. F6, lance les 4 sorts de la bande dans
l'ordre et dans le même tour (8 PA), puis clique le nombre de ronds blancs et de ronds noirs du boss. N'utilise aucun autre
sort sur lui avant d'avoir trouvé le code : d'après les données du jeu, il compterait comme un coup. Un autre sort lancé
par erreur : clique-le dans « Essai » pour le changer. « ⌫ » efface le dernier essai. La suite du combat n'est pas guidée.

**Furye** (*Une âme en colère*, Dofus Turquoise). Calibre sur le globe le plus à gauche puis la case rouge la plus à droite.
Au début de **chacun de tes tours**, quand les monstres ont fini de jouer : F6. L'appli lit les monstres, déduit le reste
(PV, esprits perdus) parmi 3000 suites simulées, et la bande donne les sorts. Sur la carte, chaque monstre porte son initiale
et ses PV (V = Ventrue, D = Dévorante, P = Piquante, O = Osseuse, F = Furye). Case fausse : F10 dessus (« Auto » ajoute ou
retire un monstre ; sinon choisis dans la liste ce qu'il y a vraiment, « Rien » pour un esprit perdu). Clic droit sur le
petit plateau : choisir une case pour corriger ses PV. « ⌫ » annule. Furye elle-même n'est pas lue à l'écran (tours 31 à 36).

## Points de mouvement (PM)

| Combat | PM | Pris en compte |
|---|---|---|
| Minogolem | 1, plus Déplacement rapide | oui, cases et relance |
| Ocre d'ambre | 20 (et 20 PA, vu en vidéo) | oui : cases atteignables, abri, PM restants ; les tacles et pertes de PM éventuels non |
| Wukin et Wukang | 1 par tour | oui, à n'importe quel moment du tour ; réglable si tu en gagnes |
| Malédiction de Crâ | 10 (vu en vidéo) | oui : l'appli fait passer le tour quand il manque des PM ou des PA (sans conséquence) |
| Invocation d'Osamodas | les tiens | non : l'appli ne s'occupe que du code |
| Furye | 0 (c'est toi) | ceux des monstres : oui, avec les pertes de PM de Goémus |
| Bolgrot, Grougalorasalar | 0 (guide communautaire) | sans objet |
| Rainikrone | aucun selon les guides : on avance par la Pirouette majestueuse | sans objet |

## Ce qui est vérifié

| | Solveur | Lecture d'écran |
|---|---|---|
| Bolgrot | combats complets simulés, vagues inconnues : 100/100 à 40 PV sur des tirages jamais vus, 100/100 à 25 PV ; 1,2 s de calcul au plus. Vu sur un combat entier en vidéo : 10 PA, vagues jusqu'au tour 6, −1 PV en fin de tour à partir du tour 6 seulement | deux vidéos Dofus 3 (janv. et déc. 2025) : aucun feu ni glyphe manqué ; les faux (interface au bord) sont tous marqués « ? » |
| Rainikrone | une solution sur chaque plateau testé (49 à 57 bonds au hasard, 47 sur une capture de guide) ; enchaînements de deux vidéos Dofus 3 reproduits (le dernier : 8 bonds sans un écart). 20 PA par tour vus sur les deux | deux vidéos Dofus 3 (2025) : plateau trouvé seul, couleurs justes ; pas pendant une animation de sort |
| Grougalorasalar | un bon tour à la fois, pas de mesure sur combat entier | deux vidéos Dofus 3 (juin et nov. 2026) : motif exact sur 7 images (4 n'ont pas servi au réglage), 27 piliers sur 28 ; un pilier pris dans un rayon de lumière ou à moitié caché par un muret peut manquer |
| Minogolem | 38/40 combats simulés gagnés (carte corrigée) ; débuts de deux combats en vidéo (déc. 2024 et mai 2025, 10 états) rejoués tour par tour : mêmes murs aux mêmes cases. Carte comparée case par case à deux autres vidéos (2025 et 2026) : aucun écart dans le labyrinthe | aucune |
| Ocre d'ambre | combats entiers simulés (20 PA, 20 PM) : 100/100 en repérant aux glyphes (16 à 18 tours sur 30) et 100/100 au survol | vidéos Dofus 3 (mai et juillet 2025) : carte identique case par case, 26 glyphes sur 26, aucun faux, à 4 tailles d'image |
| Wukin et Wukang | départ d'une vidéo : 5 tours, 37 PV restants ; 13 tirages sur 13 résolus sur la carte corrigée | vidéos Dofus 3 (nov. 2025 et oct. 2026) : 5 images à 4 tailles, aucun écart avec le relevé à l'œil. 1 ou 2 souffles sur 20 peuvent être cachés par l'interface du jeu |
| Malédiction de Crâ | combats entiers simulés : 24/25 gagnés en lisant les chiffres romains, 24/25 sans. Cycles, PV et ordre des chiffres vérifiés sur une vidéo Dofus 3 (mai 2026, 3 cycles) | aucune : placement de départ connu (conforme à la vidéo), le reste est saisi |
| Invocation d'Osamodas | les 256 codes sous 3 lectures des ronds noirs : 3,6 essais en moyenne, 5 au plus. Les 9 réponses d'une vidéo Dofus 3 (mars 2025) correspondent toutes à la lecture principale | aucune : ronds saisis |
| Furye | combats entiers simulés : 320/320 gagnés (5 façons de bouger des monstres, état du plateau connu exactement), moins de 1 s de calcul par tour | vidéo Dofus 3 (août 2025) : 14 images, 45 monstres sur 46 retrouvés, aucun en trop ; 6 de ces images n'ont pas servi au réglage. Agrandies à la taille d'un
vrai écran, avec des clics de calibration imprécis : 3 à 4 % des monstres manqués (deux monstres collés surtout), 1 en trop sur 50 images. Positions lues : le type est faux 1 tour sur 20, un de nos esprits ou des PV 1 tour sur 13 à 16 (en simulation) |

## Limites

- Furye : sorts, PV et vagues tirés des données du jeu (version 3.7.14) et recoupés sur quatre vidéos ; confirmés sur
  vidéo Dofus 3 (juin 2026) : l'ordre de jeu des monstres (ordre d'apparition après Furye) et les −40 PV que l'Osseuse
  s'inflige en lançant Toxicité. **Les déplacements des
  monstres restent supposés** (vers l'unité la plus proche, attaque s'ils l'atteignent). Combats simulés quand la supposition
  est fausse : Verak ne bloque pas 63/64, Norie jamais visée 58/64, 1 PM de plus 60/64, PV des monstres x 1,5 33/64, tout à la fois 0/64. Contrôle donc les positions à chaque tour. Vagues vues en vidéo jusqu'au tour 25 (en partie après le 15), ensuite
  d'après les données. Après le tour 31, la puissance des monstres est comptée +100 par tour. Le « % gagné » affiché est
  calculé avec ces mêmes suppositions. Lecture d'écran testée sur deux vidéos Dofus 3 ; écarte la souris et les infobulles du plateau.

- Invocation d'Osamodas : réponses rejouées depuis les données du jeu (version 3.7.14), 9 vues en vidéo. D'après
  elles les ronds blancs sont toujours justes, mais un rond noir s'affiche ou manque parfois à tort (8 % des réponses, selon
  la lecture la plus plausible) ; l'appli garde 3 lectures possibles et, si tout se contredit, ne croit plus que les blancs.

- Malédiction de Crâ : règles et déplacements tirés des données du jeu (version 3.7.14), interprétés par nous,
  confirmés sur deux vidéos (règles et placement ; les cycles sur une seule). Cycles de 8 : 4 colonnes d'une moitié dans un ordre tiré au sort, puis les 4 autres dans le même ordre. Si la
  Malédiction fait autre chose, l'appli le signale et la suppose au hasard : 35 combats simulés gagnés sur 48 dans ce cas.
  Elle ne bouge pas après une Flèche (vu en vidéo ; un guide dit le contraire) : si elle bouge, F10 sur sa case.

- Wukin et Wukang : carte relevée sur deux vidéos Dofus 3 ; 3 cases de bord incertaines ont été laissées de côté.
  Guide communautaire de 2021. Confirmé par les données du jeu (sorts 16902 et 16903) : le changement de couleur traverse
  obstacles et souffles, et un souffle qui ne peut pas bouger change quand même. Supposé : la case du Reflet bloque
  (mode « Reflet / obstacle » pour la corriger) ; les souffles ne bougent pas seuls. Non proposés : Latence (+3 PM pour
  5 PV, inutile ici) et les deux Influences (+2 PV pour 5 PA, mais elles invoquent un nouveau souffle noir ou blanc
  dont on ne sait pas s'il compte pour la victoire). La lecture d'écran
  attend l'anneau orange des adversaires : si tes couleurs sont différentes, saisis les souffles à la main.

- Ocre d'ambre : le guide communautaire date de 2023. Coûts d'après les données du jeu : 1 PA chacun ; Bouclier 3 PV (relance 4, lançable dès le tour 3), Prescience 2 PV,
Perception 1 PV remboursé sur un Malter, Intuition 0 PV. 2 Malters de chaque type par îlot d'après un guide communautaire : abandonné dès qu'une réponse le
  contredit. Place du Malter rouge aux tours 11, 12, 21 et 22 : le perchoir, d'après un guide communautaire (mode « Malter démoniaque »
  pour corriger). 4 cases sont invisibles selon un guide et visibles selon le calcul : jamais notées vides d'office.
- Bolgrot : les hachures rouges ne couvrent que les bonds voisins, et comprennent des cas seulement suspects.
- Minogolem : depuis mai 2025 au moins (vidéos de mai 2025 et mars 2026), les états s'affichent au tour 2 et le premier se joue au
  tour 3 : c'est ce que suit l'appli. Dans une vidéo de décembre 2024 tout arrivait un tour plus tôt : si les états sont déjà
  affichés au tour 1, ne passe pas et joue tout de suite (les PV affichés seront alors trop bas de 1 ou 2).
- Minogolem : « au mieux N tours » ne compte pas les murs à venir.
- **Rien n'a été joué en vrai dans Dofus 3** : seulement des vidéos, des captures et des simulations.
- « Optimisé » ne veut pas dire prouvé optimal : ce sont des recherches heuristiques.
- Bolgrot : les situations seulement suspectes sont interdites par prudence. Les vagues simulées tombent au hasard.
  Le coût de 1 PV en fin de tour à partir du tour 6 a été vu sur trois vidéos.
- Grougalorasalar : Rejet recule de 3 cases en ligne et de 2 en diagonale (règle officielle de la MÀJ 2.32, vue aussi
  dans une vidéo Dofus 3) ; Rejet et Attrait s'arrêtent devant un obstacle. Recharge maximale de 4 confirmée en vidéo
  Dofus 3 (nov. 2026 : jauges de 4 cases au sol). Supposé : 2 piliers du même sort touchés = +2. La symétrie du motif, utilisée pour les cases cachées ou pâles, s'est vérifiée sur 3 motifs. Lance F6 sans sort
  sélectionné : les cases de portée couvrent le motif. Des icônes d'interface peuvent passer pour des piliers.
- Rainikrone : 20 PA par tour vus dans deux vidéos, 12 selon un guide ; d'où le réglage.

## Remarques

Toutes les règles, moteurs C et solveurs Python de ce projet sont implémentés localement et vérifiés sur Dofus 3.7.14 à partir de captures d'écran et de simulations, sans jamais toucher aux fichiers ni à la mémoire du jeu.
Les captures de `tests/` servent uniquement aux tests locaux : **ne pas les redistribuer**.

## Développement

```
build_engine.bat          compile engines\*.dll (gcc)
build_exe.bat             construit dist\TactiqueSolver.exe
python tests\test_app.py  (aussi test_engine, test_detect, test_bolgrot, test_calib)
python tests\sim_bolgrot.py 100 40 50000
python tests\sim_ambre.py 300 0 1 1
python tests\sim_jardin.py 30 4
python tests\sim_furye.py 64 16 16 3
python tests\sim_cra.py 20 1.5 (ou : 20 1.5 hasard)
python tests\sim_vulbis.py
```
