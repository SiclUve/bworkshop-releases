# Audit — Minimap Ressource 1.0.0

## Audit final avant sortie (10/12/2026)

- Aucune information personnelle ni lien externe dans le projet, hors mentions de copyright
  obligatoires des polices (`overlay/licenses/OFL-1.1.txt`).
- Syntaxe vérifiée : tous les fichiers JavaScript et Python.
- Contenu du paquet : uniquement l'application, le moteur, les données, les licences.
- Installeur final (SHA-256 `838bf959…5ce9`, inscription lue par le launcher vérifiée) : installation silencieuse, lancement depuis le
  dossier installé (minimap reconnue sur la capture de test), raccourcis bureau et menu
  Démarrer créés, désinstallation complète.
- Non vérifié : l'écran de choix de langue de l'installeur, SmartScreen sur une autre machine,
  macOS.

## Suivi des corrections (10/12/2026)

| Constat | État | Résultat mesuré |
|---|---|---|
| 1. Charge processeur | Corrigé | ~280 % → 46 à 57 % d'un cœur en jeu (minimap visible ou non) ; précision inchangée au banc (95 % des images à moins de 6 px) |
| 3. Licences | Corrigé en partie | `licenses/OFL-1.1.txt` et `THIRD_PARTY_NOTICES.txt` livrés dans l'installeur ; licence du projet lui-même : à choisir |
| 5. Double lancement | Corrigé | Second lancement : se ferme aussitôt, un seul moteur |
| 6. Navigation des fenêtres | Corrigé | Nouvelles fenêtres et navigation refusées |
| 9. Taille | Corrigé | Installeur 261 → 245 Mo, installé 599 → 531 Mo |
| 10. Fichier des récoltes | Corrigé | Les maps repoussées sont oubliées au démarrage |
| 11. Messages d'erreur | Corrigé | Traduits FR/EN |
| 13. Anciens raccourcis | Corrigé | `Control+…` converti en `CommandOrControl+…` |
| 2. Données du jeu | Aligné sur Bworkshop | Même pratique que les autres outils : crédit « propriété d'Ankama » dans la licence et les notices |
| 3. Licence du projet | Corrigé | MIT, © 2026 Bworkshop (`LICENSE`, livrée dans l'installeur) |
| 4. Signature | Aligné sur Bworkshop | Non signé, comme les autres outils ; `dist/SHA256SUMS.txt` à publier avec l'installeur, explication SmartScreen dans le README |
| 7. Raccourcis globaux | Aligné sur Bworkshop | Gardés globaux et modifiables, comme les autres overlays |
| 8. Mises à jour | Aligné sur Bworkshop | Distribuées par le launcher ; l'application reste hors ligne |
| 12. Mondes faibles | Ouvert | Mappemondes et Galeries d'Ereboria mal reconnues |

Détail de la charge processeur : une recherche complète n'est relancée que si quelque chose a
changé, à un rythme qui ralentit tant que rien ne bouge (jusqu'à toutes les 2 s) ; OpenCV est
limité à 2 cœurs ; quand la minimap est absente, les nouvelles tentatives s'espacent (0,5 s à
3 s) et ne parcourent tous les mondes qu'une fois sur quatre. Revers : quand la minimap
réapparaît après une longue absence, elle peut mettre jusqu'à ~3 s à être retrouvée. Mémoire du
moteur : ~700 Mo une fois tous les mondes chargés (210 Mo tant que seul le Monde des Douze sert).

---

Date : 10/12/2026. Périmètre : application Electron (`overlay/`), moteur d'analyse
(`tools/engine.py`, `detector.py`, `osapi.py`), données embarquées (`bundle-data/`), installeur
Windows (`dist/MinimapRessource-1.0.0-Setup.exe`), configuration macOS.

## Synthèse

| Domaine | État | Point principal |
|---|---|---|
| Performance | **À corriger** | ~2,8 cœurs de processeur occupés en jeu |
| Sécurité de l'application | Bon | Isolation Electron par défaut ; manque un verrou de navigation |
| Vie privée | Bon | Aucun réseau, aucune donnée personnelle écrite |
| Fiabilité | Correct | Double lancement à sécuriser ; fichier des récoltes jamais purgé |
| Détection | Correct | 87 % sur le test synthétique ; 2 mondes faibles |
| Paquet / installeur | Correct | Installe et désinstalle proprement ; 260 Mo, réductible |
| Licences | **À compléter** | Licences des polices et notices tierces absentes |
| Conformité / juridique | **Risque** | Images du jeu redistribuées ; données de ressources d'origine communautaire |
| macOS | Non vérifié | Jamais construit ni lancé |

## Ce qui a été vérifié

- **Test synthétique du détecteur** (30 cas) : 26 réussis, médiane 489 ms. Les échecs
  concernent les mondes 19 (Mappemondes) et 31 (Galeries d'Ereboria), déjà connus. Pas de
  régression après la séparation du code propre à Windows (`osapi.py`).
- **Moteur seul, sans Python** : il reconnaît la minimap sur une capture, et en direct sur le
  jeu ouvert.
- **Application empaquetée** (mode démo) : interface en français, données embarquées lues,
  ressources dessinées au bon endroit.
- **Installeur** : installation silencieuse réussie (59 s, 599 Mo installés), puis
  désinstallation complète, raccourci du bureau compris.
- **Relecture du code** : sécurité Electron, échanges entre fenêtres, injection HTML, gestion
  des fichiers, traductions.

Non vérifié : l'écran de choix de langue de l'installeur (installation faite en mode silencieux),
l'avertissement SmartScreen, un vrai premier lancement par un utilisateur, macOS.

## Mesures

| Mesure | Valeur |
|---|---|
| Processeur du moteur, jeu au premier plan | **~280 % d'un cœur** (sur 16), en continu |
| Démarrage du moteur | ~10 s de processeur, 1,6 s avant la première détection |
| Mémoire du moteur | 210 Mo |
| Mémoire de l'application (5 processus Electron) | 435 Mo |
| Installeur | 261 Mo |
| Installé : Electron + appli / moteur / données | 327 / 152 / 121 Mo |

Pendant la mesure en jeu, une détection complète (~200 ms, SIFT sur plusieurs cœurs) a eu
lieu environ toutes les deux analyses. C'est la principale source de charge.

## Constats

### Importants

**1. Charge processeur élevée en jeu.** Environ 2,8 cœurs en continu, ce qui peut coûter des
images par seconde au jeu sur une machine plus modeste. Causes probables :
- une détection complète est relancée dès que la minimap paraît immobile 0,25 s, ce qui arrive
  très souvent en jeu (personnage, animations) ;
- OpenCV utilise tous les cœurs disponibles ;
- la capture lit chaque nouvelle image de l'écran.

Pistes : limiter OpenCV à 1 ou 2 cœurs (`cv2.setNumThreads`), ne pas relancer de détection
complète quand la position confirmée n'a pas changé, plafonner les détections complètes
(par ex. 2 par seconde), et analyser moins souvent quand rien ne bouge. Objectif raisonnable :
moins de 30 % d'un cœur au repos, moins d'un cœur pendant un glissement. À valider avec
`tools/lab.py` pour ne pas perdre en précision.

**2. Images et icônes du jeu redistribuées dans l'installeur.** Choix assumé, mais c'est le
principal risque juridique : l'éditeur du jeu peut demander le retrait. La liste des
ressources par map (`overlay/data/harvest-maps.json`) provient d'une base communautaire dont
la mention a été retirée ; ses conditions de réutilisation ne sont pas vérifiées.

**3. Licences manquantes.** Les polices Lacquer et Nunito (licence SIL OFL) sont distribuées
sans leur texte de licence, ce que l'OFL exige. Les notices des bibliothèques du moteur
(OpenCV, NumPy, mss, dxcam, comtypes) ne sont pas regroupées. Le projet lui-même n'a pas de
licence. À ajouter : un fichier `LICENSES/` ou `THIRD_PARTY_NOTICES.txt` inclus dans
l'installeur.

**4. Exécutables non signés.** Windows SmartScreen affichera un écran d'avertissement, et les
exécutables PyInstaller (comme `mr-engine.exe`) déclenchent régulièrement de faux positifs
d'antivirus. Un certificat de signature de code réglerait les deux, au prix d'un abonnement
annuel. À défaut : publier l'empreinte SHA-256 de l'installeur et le soumettre aux éditeurs
d'antivirus en cas de faux positif.

### Moyens

**5. Double lancement.** Le verrou « une seule instance » est posé après l'enregistrement du
démarrage. Lancer l'application une seconde fois peut donc brièvement démarrer un second
moteur et un second overlay avant de quitter. Correctif : vérifier le verrou avant tout le
reste.

**6. Pas de verrou de navigation dans les fenêtres.** Aucune page externe n'est chargée,
donc le risque est faible, mais rien n'empêche une fenêtre de naviguer ou d'en ouvrir une
autre. Correctif standard : refuser `window.open` et toute navigation.

**7. Les raccourcis sont actifs partout.** `Ctrl+Alt+X`, `M` et `R` sont capturés même quand
Dofus n'est pas au premier plan, et privent les autres logiciels de ces combinaisons. Option :
ne les activer que lorsque Dofus est au premier plan.

**8. Mise à jour du jeu.** Après une mise à jour de Dofus qui change les cartes, les données
embarquées deviennent fausses, sans qu'on le sache. Il n'y a ni contrôle de version des
données ni mise à jour automatique de l'application. Suggestion : enregistrer la version du
jeu dans les données, et prévoir un canal de mise à jour.

**9. Taille de l'installeur.** Environ 70 Mo récupérables : les 55 langues de Chromium
(44 Mo, deux suffisent) et le module vidéo d'OpenCV (25 Mo, inutile ici).

### Mineurs

**10. Fichier des récoltes jamais purgé.** Les maps marquées restent dans `harvested.json`
après leur repousse. Croissance lente, mais sans limite.

**11. Traductions incomplètes.** Les boîtes d'erreur de démarrage du processus principal sont
en français uniquement.

**12. Couverture de la détection.** Les Mappemondes (monde 19) ne sont presque jamais
reconnues, et les Galeries d'Ereboria (monde 31) une fois sur deux.

**13. Raccourcis personnalisés d'avant la version 1.0.** Les anciens réglages utilisaient
`Control+…` et les nouveaux défauts `CommandOrControl+…`. Même touche, mais le contrôle des
doublons ne les reconnaît pas comme identiques.

## Points positifs

- **Isolation Electron** : isolation du contexte, bac à sable et pas de Node dans les pages
  (valeurs par défaut d'Electron 39), avec une politique de sécurité du contenu sur chaque page.
- **Injection** : tous les textes insérés dans les pages sont échappés.
- **Lecture seule** : rien n'est envoyé au jeu, ni lu dans sa mémoire. La lecture du système se
  limite à la position et à la taille de la fenêtre, au nom du programme, à l'image de l'écran
  et à la souris.
- **Vie privée** : aucun accès réseau, aucune télémétrie. Le titre de la fenêtre (nom du
  personnage) n'est ni enregistré ni transmis.
- **Données en lecture seule** : les données installées ne sont jamais modifiées. L'état
  modifiable (réglages, récoltes, dernière position) est dans le dossier utilisateur.
- **Résilience** : réglages corrompus remplacés par les valeurs par défaut, relance automatique
  du moteur limitée à 3 échecs rapides, overlay qui ne clignote pas sur une analyse ratée isolée.

## Recommandations par priorité

1. Réduire la charge processeur (constat 1), puis remesurer en jeu et avec `tools/lab.py`.
2. Ajouter les licences et les notices tierces (constat 3).
3. Sécuriser le double lancement et la navigation (constats 5 et 6) : quelques lignes.
4. Alléger l'installeur (constat 9) et purger les récoltes expirées (constat 10).
5. Avant une diffusion large : décider de la question juridique (constat 2) et de la signature
   (constat 4).
6. Construire et tester la version macOS sur un Mac.
