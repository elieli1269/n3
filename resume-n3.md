# Résumé N3 — compression sans perte

## Objectif
Découvrir une méthode de compression réellement nouvelle et utile, en Python, sur un ordinateur ordinaire, sans perdre la moindre information. Inspiration : Colibri.

## Règles
- Une technique à la fois, comprendre pourquoi ça marche.
- Taille totale mesurée, dictionnaire et en-têtes compris.
- Temps de compression et décompression mesurés.
- Comparaison avec gzip, lzma, bz2 sur plusieurs fichiers.
- Tests d'ablation : désactiver chaque mode séparément.
- À chaque boucle, regarder soi-même ce qui peut être amélioré ensuite.
- Recherche en arrière-plan toutes les 6 heures.
- Aucune publication GitHub avant validation expérimentale et avant qu'Eri dise que c'est terminé. Pas YouTube.

## v0.1
Prototype Python, modes stocké / BWT / grammaire-mots / grammaire-octets, roundtrip exact. Bat gzip et lzma sur texte français et logs.

## v0.2
Adaptation rapide du modèle, stride+BWT (binaire structuré 6 546 contre lzma 10 508), skipgrammes marginaux, vitesse ×10–20.

## v0.3
Dictionnaire de grammaire compressé : texte mots+skip 25 641 → 17 562 (-31,5 %). Ablation : BWT porte texte/code/logs, stride porte le binaire, stocké porte l'aléatoire. La grammaire perd encore car 51 % des mots du livre sont uniques.

## v0.4 — dictionnaire sélectif (plan d'Eri)
GRAMMAR_SELECTIVE (mode 7) : seuls les mots au gain marginal positif entrent au dictionnaire, les autres vont dans un flux littéral compressé séparé. Texte grammaire 17 586 → **17 372** (53 mots retenus sur 1 750), code 15 641 → **15 418**, binaire 13 807 → **13 398**, petit texte 121 → **111**. L'auto reste inchangé (BWT gagne encore sur le texte : 14 521).

## v0.5 — élagage des fusions (protocole d'Eri)
Chaque fusion candidate est mesurée : remplacements réels, delta exact du coût entropique de la séquence, coût d'entrée au dictionnaire (16 bits), bonus de raccourcissement (0 ou 1 bit par symbole supprimé). Les candidates au gain nul ou négatif sont éliminées, les gains recalculés après chaque fusion acceptée.

- **Élaguer sans reclasser échoue** : garder l'ordre par fréquence et s'arrêter au premier gain négatif donne 0 fusion sur code et binaire (la paire la plus fréquente, espace+espace, a un gain myope négatif mais habilite les fusions suivantes).
- **Choisir la fusion au meilleur gain net améliore la grammaire sur 6 corpus sur 7** : texte 17 586 → **17 432**, logs 7 042 → **6 510 (-7,6 %)**, répétitif **130 → 115** (l'auto global passe aussi à 115), aléatoire et petit texte meilleurs, code meilleur dans le même run. Seule dégradation : binaire structuré 13 398 → 13 448 (+0,4 %).
- **Le binaire a révélé la limite du modèle** : sans bonus de raccourcissement, les fusions de zéros groupés sont refusées (16 561) ; avec 1 bit par symbole supprimé, retour à 13 448, mais le texte perd ~120 octets. Aucune valeur ne domine : les deux sont essayées, le plus petit total réel gagne.
- **Découverte de la boucle** : appliquer les fusions au gain au dictionnaire sélectif v0.4 donne la meilleure grammaire sur le texte (**16 453** contre 17 372 et 17 432), le code et le petit texte (**100**). Pas encore intégré à l'auto : c'est la prochaine expérience.
- Temps : mode 8 forcé lent en compression (21 s texte, 30 s code, 4 constructions essayées), décompression 0,06–0,28 s. Roundtrip exact partout, fixtures v0.2/v0.3/v0.4 OK, CLI vérifiée par `cmp`. Rien publié.

## v0.6 — combiné sélectif+gain intégré (plan d'Eri)
Aucune technique nouvelle : le meilleur résultat v0.5 devient le **mode 9 combiné** (mots/octets × bonus 0/1 + sélectif+gain grille K, plus petit total réel). Référence texte **16 453 reproduite exactement**. Le mode 9 entre dans la sélection automatique sous la sonde (grammaire seulement si très répétitif ou petit fichier) ; `effort="max"` compare tous les modes pour valider la sonde.

- **Meilleure grammaire, jamais pire que le mode 8** : texte 16 453 (selective) contre 17 432, code 17 946 contre 18 005, petit texte 100 contre 118, markdown 8 050 contre 8 562 ; égalités logs/répétitif/binaire/aléatoire.
- **Auto inchangé** sur les 7 corpus d'origine ; auto max ne bat la sonde sur aucun des 8 corpus, mais coûte 12,6 s contre 0,36 s sur le texte : comparer exhaustivement la grammaire partout n'achète rien ici, la sonde reste.
- **Vitesse** : fusions incrémentales exactes (mêmes fusions que le rescanning v0.5, assertion sur 8 corpus × mots/octets). Mode 8 forcé texte 21,3 → **3,1 s**, code 29,3 → **3,6 s** ; mode 9 forcé texte 5,6 s. Petits cas légèrement plus lents (coût fixe de l'index).
- **Corpus gelés** : code figé à 60 436 octets (run v0.5 : 60 418, comparaison code à corpus très légèrement différent), nouveau corpus markdown français gelé (19 154, auto 7 059, bat bz2 7 071). Canterbury/Silesia absents en local : non testés, support prêt dans le benchmark (plafond 1 Mio/fichier).
- Roundtrip exact partout (tests, benchmark, ablation, CLI par `cmp`), fixtures v0.2/v0.3/v0.4/v0.5 OK. Rien publié.

## Résultats v1.0 (auto inchangé vs v0.9 sur ces 8 corpus) (octets, total, dictionnaire et en-têtes compris)
| Corpus | Original | gzip | lzma | bz2 | N3 auto | N3 combiné (9) | N3 colonnes (11) | N3 auto v0.8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Texte français | 46 747 | 17 217 | 16 200 | 14 506 | **14 521** (BWT) | 16 453 (selective) | 22 464 | 14 521 |
| Code Python gelé | 60 436 | 16 212 | 15 168 | 15 053 | **15 116** (BWT) | 17 946 (selective) | 23 740 | 15 116 |
| Logs JSON | 101 886 | 9 275 | 7 864 | 5 674 | **5 782** (BWT) | 6 510 (words) | 6 761 | 5 782 |
| Binaire structuré | 64 000 | 17 366 | 10 508 | 11 973 | **5 224** (colonnes) | 13 448 (bytes) | 5 224 | 6 546 |
| Répétitif | 50 400 | 235 | 192 | 187 | **109** (relations) | 115 (words) | 360 | 109 |
| Aléatoire | 32 768 | 32 796 | 32 828 | 33 264 | **32 775** (stocké) | 34 151 (bytes) | 34 150 | 32 775 |
| Petit texte | 224 | 75 | 63 | 124 | **76** (BWT) | 100 (selective) | 87 | 76 |
| Markdown français | 19 154 | 7 838 | 7 504 | 7 071 | **7 059** (BWT) | 8 050 (selective) | 10 229 | 7 059 |

Corpus gelés identiques entre v0.7 et v0.8.

## Honnêtement
Aucune invention démontrée pour l'instant. La grammaire sélectif+gain reste derrière BWT sur texte/code/logs/markdown ; les relations v0.7/v0.8 gagnent là où les classiques sont aveugles (zones et colonnes reliées mathématiquement, corpus construits ; binaire structuré et série arithmétique améliorés aussi). On avance par la mesure, pas par l'affirmation.

## v0.7 — N3 Original : découverte de relations (direction d'Eri)
Nouvelle architecture : chaque bloc (16/32/64 octets) est prédit depuis un bloc antérieur, y compris éloigné, par une relation mathématique découverte (identité, +constante, XOR constante, affine a*x+b mod 256) ou une règle interne (suite arithmétique, delta). Les zones semblables non identiques sont trouvées par signatures normalisées (x-x0, x^x0, différences normalisées pour l'affine). Seul le résidu est stocké (BWT) + descripteurs. Sonde de signatures pour l'auto.

- **Relations éloignées découvertes** : copie affine/additive/XOR d'une zone aléatoire de 8 000 octets : 16 000 → **8 451 / 8 448 / 8 448**, là où gzip/lzma/bz2 restent ~16 000-16 500. Avec bruit faible : **9 976**. Ablation : sans éloigné ou sans affine → ~16 700.
- **Seuil d'acceptation indispensable** : sans lui, texte 42 335 / logs 26 125 (transformations destructrices) ; avec, texte **14 535**, logs **5 797**, markdown **7 073**, quasi neutre là où ça ne gagne pas.
- **Auto répétitif 115 → 109**, inchangé ailleurs sur les corpus habituels.
- Limites : série arithmétique 4 270 contre stride 1 955 ; binaire 15 115 contre 6 546 ; code 18 029.
- **Nouveauté non démontrée** : prédictif/delta sont des familles connues ; l'assemblage signatures+score+seuil+sonde est l'expérience. Détails : `relation_results.md`.

## v0.8 — relations entre colonnes (mode 11)
Une seule technique, le trou mesuré en v0.7 : le fichier est vu comme des enregistrements de stride S, chaque colonne est prédite par une autre colonne (+constante, XOR, affine a*x+b) ou par sa propre progression verticale (delta constant, affine). Prédicteur choisi sur échantillon, seuil d'acceptation 0,7, résidus + descripteurs en BWT, sonde de signatures de colonnes pour l'auto.

- **Colonnes affine** (12 colonnes dérivées de 4 aléatoires, 64 000) : auto **16 785**, gzip/lzma/bz2 ~64 000, sans mode 11 : 64 007. Ablation : sans croisé 55 159, sans affine 41 719.
- **Colonnes arithmétiques** (48 000) : auto **112** contre lzma 2 876, sans mode 11 : 5 617. Honnêtement, sans croisé / sans affine font 91 : le score local peut dégrader la structure globale.
- **Colonnes bruitées 5 %** (32 000) : auto **17 402** contre ~32 000 pour les classiques.
- **Corpus habituels** : binaire structuré auto 6 546 → **5 224** ; série arithmétique auto 1 955 → **1 280** ; texte/code/logs/markdown inchangés en auto.
- **Limites** : colonne somme de deux autres non découverte (32 007) ; la sonde rate les gabarits (forcé 2 324 < auto 2 426). Nouveauté non démontrée : filtres prédictifs et delta de colonnes sont connus.

## v0.9 — relations à deux sources (mode 11, types 6-9)
Une seule technique, le trou mesuré en v0.8 : une colonne peut être prédite par **deux** colonnes antérieures — somme, différence, XOR (+constante) ou combinaison linéaire p*y+q*z+c à petits coefficients. Criblage sur 24 positions, évaluation sur échantillon, et sécurité : le résultat est le minimum avec la construction sans deux-sources (`no_two` = v0.8 exact), donc jamais pire que v0.8.

- **Somme** (32 000) : auto 32 007 → **16 765**, classiques ~32 000 ; `no_two`/`no_sum` forcés 33 349 = chiffre v0.8 exact.
- **Différence 16 770, XOR deux colonnes 16 772, combinaison linéaire 16 767** ; chaque famille retirée retombe à ~33 300 (différence : 25 061, partiellement réexprimable en une source).
- **Somme bruitée 5 % : 17 869** ; **mixte une+deux sources** (64 000) : **16 779** contre 41 729 sans deux-sources.
- **Limite assumée** : somme de **trois** colonnes non découverte (auto 32 007).
- **Corpus habituels** : auto inchangé partout ; la sécurité sert (deux-sources brut sur répétitif : 422 contre 360). Temps auto ~1,7 s / décompression ~0,16 s sur les corpus deux-sources ; mode 11 forcé un peu plus lent (criblage des paires). Roundtrip exact partout, CLI vérifiée par `cmp` sur col_somme8 (32 000 → 16 765). Nouveauté non démontrée : prédiction multi-sources connue, assemblage = expérience.

## v1.0 — relations à trois sources (proposition d'Eri, expérience n°1)
Une seule technique : une colonne peut être prédite par **trois** colonnes antérieures — somme signée type **C=A+B-D**, XOR de trois colonnes, ou combinaison linéaire p*y+q*z+r*w+c à petits coefficients (stride ≤ 16 pour la linéaire, limite assumée). Découverte par signatures de paires de colonnes (recherche de la signature manquante, pas d'énumération des triplets), criblage sur 24 positions, au plus 256 candidats évalués par colonne. Sécurité : le résultat est le minimum avec les constructions sans trois sources (= v0.9 exact) et sans deux sources (= v0.8 exact), donc jamais pire que v0.9 en taille. Sonde étendue aux relations trois-sources pures (~85 ms sur corpus sans relation, contre ~37 ms en v0.9, aucun faux déclenchement sur les corpus habituels).

- **Somme de trois** (32 000) : auto 32 007 → **16 754**, classiques ~32 000 ; ablation `no_three` 33 355 = chiffre v0.9 exact, `no_sum3` 20 919.
- **C=A+B-D : 16 762** (`no_mix3` 29 217) ; **XOR trois : 16 759** (`no_xor3` 33 344) ; **linéaire trois : 16 756** (`no_lin3` 33 335) ; **somme trois bruitée 5 % : 17 874** ; **mixte une+deux+trois sources** (64 000) : **16 788** (`no_three` 29 267).
- **Limite assumée** : quatre sources non découvertes (auto 32 007 stocké).
- **Corpus habituels** : auto inchangé partout ; `no_three` retombe exactement sur les chiffres v0.9 sur tous les anciens corpus. Temps auto trois-sources ~1,8 s / décompression ~0,16 s. Roundtrip exact partout (benchmark relations 36 corpus × 28 méthodes, benchmark principal, CLI par `cmp`). Nouveauté non démontrée : gains sur corpus construits de relations, pas encore sur données indépendantes.

## Prochaine boucle (proposition d'Eri)
1. Expérience n°2 : alignement libre (copie décalée ou inversée, encore invisibles).
2. Expérience n°3 : score global plutôt que local (col_arith8 : 91 sans croisé bat 112 complet).
3. Expérience n°4 : contexte grammatical. Expérience n°5 : Canterbury/Silesia.
4. Quatre sources ; linéaire trois-sources pour stride > 16 ; sonde qui rate les gabarits.

## v1.1 — moteur rapide adaptatif (demande d'Eri : adaptation + vitesse)
Nouvelle architecture d'exécution : sonde/classification automatique
(image BMP/PNM, audio WAV, texte/code, enregistrements, déjà-compressé)
→ transformée réversible spécialisée (image planaire + filtre, audio
planaire + delta, transposé + delta) calculée en SWAR sur grands entiers
→ noyau entropique C (zlib, bibliothèque standard) choisi sur échantillon
réparti → blocs parallèles pour les gros fichiers. `effort="fast"`,
défaut sur MoodSync /N3 et en CLI ; l'effort maximum garde la recherche
par relations. Détail et ablation : `fast_results.md`.

Mesuré contre zip-6 (conteneur inclus, médianes) : image -31,8 % de
taille, audio -26,3 %, records -99 %, déjà-compressé stocké immédiat,
texte/code ~zip en taille et temps du même ordre (même famille deflate,
honnête), gros code en parallèle plus rapide que zip. Limites : la
décompression image/audio est plus lente que zip (inverse delta), et le
noyau entropique reste zlib — aucune invention revendiquée.

## v1.2 — nuit du 23 décembre : contourner l'impossible
Littérature relue (Corra relations colonnes, BtrBlocks cascade échantillonnée, shuffle, dictionnaires, FSST, PAQ/cmix). Zappés : PAQ/contexte bit à bit en Python (impossible en rapide), brotli-11/lzma-9e en rapide, réécrire LZ en Python.
Contournement : le serveur a Python 3.14, donc `compression.zstd` en bibliothèque standard. Moteur rapide = découverte de relations/transformées (image/audio/records) + choix de noyau C sur échantillon (zstd-1/3, zlib, lzma-0 si gain net), blocs 4 Mio (fenêtre longue préservée), repli zlib sans zstd. Déployé https://moodsync.alwaysdata.net/N3/ en Python 3.14.
Mesuré serveur : code répété 606 332 → **43 647** (sans zstd 152 417, zlib6 152 053) ; image BMP 786 486 → **438 480** (sans transformée 744 825, zip ~705 912) ; audio 352 844 → **248 073** ; records 256 000 → **383** (sans transformée 32 026) ; texte répété 168 000 → **110**. Ablation no_zstd/no_transform faite, roundtrip exact, tests complets OK, roundtrip web vérifié par cmp.
Honnête : zstd est un noyau connu ; l'architecture relations+transformées+choix est l'expérience, aucune invention revendiquée. Décompression image/audio reste plus lente (inverse delta SWAR).

## v1.2 (suite) — alignement libre, nuit du 23 au 24 décembre
Expérience n°2, une technique, sur le moteur rapide zstd ci-dessus : le mode 10 découvre les copies décalées et inversées (index glissant de signatures normalisées de fenêtres de 8 octets, +constante/XOR/affine, fenêtres inversées, ≤6 candidats/bloc, garde-fou = minimum avec sans-alignement, donc jamais de régression de taille). Mesuré (`align_results.md`, total, roundtrip exact, ablation noalign/noshift/norev, corpus rel_* construits) : copie affine décalée auto 16 019 → **8 491** (gzip 16 036), copie inversée 16 006 → **8 639**, décalée/inversée bruitées 5 % **9 249 / 9 796**, copies bruitées alignées améliorées (add bruit5 11 784 → **9 143**), répétitif 109 → **105** ; auto inchangé sur les corpus habituels (texte 14 521, code 15 116, logs 5 782, binaire 5 224). Limites : gabarits forcé 1 298 mais auto 2 426 (garde de sonde), auto relations ~2,3–3,0 s, effort maximum web lent (33 s mesurées le 24 décembre au matin sur 16 003 octets décalés, décompression 0,08 s). Tests complets relancés et verts le 24 décembre au matin, candidat vérifié en staging serveur (Python 3.14/zstd), puis **déployé sur https://moodsync.alwaysdata.net/N3/** (backup `~/private-backups/n3-v12-alignement-20261224-0706/`) et vérifié par la page : décalé 16 003 → 8 478 effort maximum, retour `cmp` exact ; texte rapide 20 400 → 91, retour exact. Nouveauté non démontrée, rien sur GitHub (seulement quand Eri dira terminé). Prochaine boucle : expérience n°3 score global de prédicteur.

## v1.4 — reconnaissance de structure : texte encodé (24 décembre 2026)
Nouvelle direction d'Eri : ne plus seulement découvrir des relations, mais reconnaître vite les structures compressibles que les autres moteurs exploitent mal. Lecture ciblée (cascades BtrBlocks, prétraitement) → structure retenue : le texte encodé hex/base64/PEM. Zip/gzip voient des caractères et ne récupèrent jamais le contenu réel ; N3 reconnaît l'alphabet sur échantillon, décode, puis re-compresse le décodé par le moteur rapide complet (cascade, double encodage compris). Accepté seulement si le ré-encodage canonique reproduit l'original octet pour octet.
- PEM d'image BMP construite 1 062 446 → **7 213** (zip-6 280 666, ablation no_unwrap 155 086)
- Hex d'enregistrements construits 512 001 → **629** (zip-6 80 893, no_unwrap 17 930)
- Base64 du code gelé 326 570 → **63 570** (zip-6 106 237 ; bz2-9 63 742, lzma-6 62 060 restent proches/devant)
- Double base64 texte 69 004 → **8 127** (zip-6 30 391)
- Honnête : base64 d'aléatoire 81 053 → 60 038 ≈ zip (entropie déjà récupérée) ; texte/code normaux inchangés, aucun faux déclenchement ; CRLF non reconnu. Familles connues (décodage + cascade), nouveauté non démontrée. Détail : unwrap_results.md.

## v1.5 — reconnaisseur spécialisé (priorité d'Eri, 24 décembre 2026)
Priorité fixée par Eri : un compresseur spécialisé extrêmement rapide, qui reconnaît automatiquement les structures intéressantes, plutôt qu'un moteur qui essaie des dizaines de transformations coûteuses. Avant : jusqu'à 9 transformées + plusieurs noyaux compressés sur 64 Kio du début du fichier. Découverte : sur un binaire système réel (500 000 o), ce tournoi choisissait transposé+delta et donnait 424 474, contre 238 020 sans transformée — le début trompait la sonde.
Maintenant : empreinte de 8 Kio en 4 fenêtres réparties (entropie, résidus petits à décalage 1..32, sondes de répétition longue, lignes-gabarits) → une seule voie, une transformée, un noyau par règle. Ancien tournoi gardé en variante `trial` pour l'ablation. Inverse delta par blocs (même format).
Mesuré local (recognizer_results.md, médianes, roundtrip exact) : records 765/13,0 ms → **413/4,5 ms** ; aléatoire 24,9 → **1,1 ms** stocké ; image même taille 439 014 en 30,4 → **15,5 ms** ; audio même taille en 13,9 → **5,7 ms** ; float64 même taille en 34,4 → **8,3 ms** ; code répété 63 554/20,2 ms → **17 290/6,0 ms** ; exe réel 424 474 → **238 020** (zip-6 238 104) ; logs même taille 3 821 plus vite. Limite : libc réelle 236 294 contre 213 162 au tournoi, mais 90,6 → 47,2 ms. Serveur zstd en staging : texte/code répétés mêmes tailles en 0,5–0,9 ms, image même taille en 5,6 ms. Familles connues, nouveauté non démontrée, rien sur GitHub.
Déployé le 24 décembre sur https://moodsync.alwaysdata.net/N3/ (backup serveur ~/private-backups/n3-v15-recognizer-20261224-1142/, hash identique au local) ; vérification par la page : records 256 000 → 413 (zip 79 338), image BMP 786 486 → 438 480 (zip 705 912), logs 179 689 → 3 821 (zip 12 599), décompressions par la page, `cmp` exact partout. Suite de tests complète verte, CLI vérifiée par `cmp`.

## v1.6 — surf intuitif par segments (24 décembre 2026)
Demande d'Eri : continuer articles/projets GitHub, sélectionner l'intéressant, zapper le reste, contourner les problèmes, système qui surfe intuitivement sur les structures. Lecture : BtrBlocks (cascade choisie par bloc échantillonné) retenu ; ALP/pseudodécimal flottants décimaux retenu comme piste suivante ; FSST zappé (noyau C couvre le texte, FSST Python lent) ; PAQ/cmix zappés (impossibles en rapide).
Technique unique : segments de 128 Kio classés par empreinte (texte/zéros/entropie/colonnes/binaire), surf seulement si au moins deux classes coexistent, chaque segment compressé par le reconnaisseur v1.5. Garde-fou score global : surf comparé au total réel v1.5, plus petit gardé (segmenter peut détruire les répétitions longues : logs+records surf seul 78 833 contre 49 411 sans, mesuré). Ablation `no_surf` = v1.5 exacte. Corpus mixtes construits sauf code gelé, roundtrip exact.
- Gradient+logs 461 264 → **6 970** (no_surf 17 222, zip-6 17 207)
- Records+floats+logs 551 120 → **104 010** (no_surf 108 813, zip-6 108 798)
- Logs+records et texte+aléatoire : garde-fou garde v1.5 (49 411 / 135 235), jamais pire en taille, prix = temps des deux voies (~40-60 ms)
- Homogènes (logs/records/code répété) : surf non déclenché, tailles inchangées
Limites : corpus mixtes construits, frontière à l'intérieur d'un segment mal exploitée, dictionnaire perdu entre segments, familles connues (sélection par bloc), nouveauté non démontrée. Détail : surf_results.md. Rien sur GitHub.
Déployé le 24 décembre sur https://moodsync.alwaysdata.net/N3/ (backup serveur ~/private-backups/n3-v16-surf-20261224-1200/, hash identique au local, suite de tests complète verte) ; vérification par la page : mixte gradient+logs 461 264 → 5 649 (zstd serveur), décompression par la page, `cmp` exact.

## v1.7 — flottants décimaux ALP (24 décembre 2026)
Piste retenue en v1.6, une seule technique : un flottant binaire qui
représente un décimal court (prix 12,34, mesure 100,123, coordonnée
48,12345) cache un entier exact valeur x 10^e. Les moteurs généraux
compressent la mantisse quasi aléatoire ; N3 reconnaît l'exposant
décimal sur échantillon réparti (128 valeurs, préfiltre C sur l'octet
d'exposant, rejet rapide du non-décimal, exposant -12..12 choisi au
coût estimé couverture + bits), convertit en entiers, compresse les
entiers en plans d'octets (bruts ou delta zigzag, entropie des plans
sur échantillon) par le noyau C par règle (zlib-6 si largeur >= 4,
zstd-3 serveur sinon, mesuré en staging). Exceptions (NaN, inf, -0.0,
non décimal, hors largeur) stockées position + octets d'origine,
reconstruction vérifiée valeur par valeur, > 15 % d'exceptions =
repli v1.6. Ablation `no_alp` = v1.6. Corpus flottants construits,
roundtrip exact partout, médianes locales Python 3.12 sans zstd.
- Prix float64 aléatoires 160 000 → **44 188** / 10,6 ms (no_alp 64 185, zip-6 64 269)
- Mesures 3 décimales 160 000 → **41 311** (no_alp 130 877, zip-6 65 390)
- Coordonnées 5 décimales 160 000 → **55 198** (no_alp 102 632, zip-6 102 716)
- Marche prix 160 000 → **16 968** (no_alp 44 280) ; série prix → **172** (no_alp 567)
- Float32 prix 80 000 → **44 160** (no_alp 62 770) ; exceptions 5 % → **49 813** (no_alp 68 925)
- Sinus non décimal, records, code gelé, aléatoire, exe réel : inchangés, aucun faux déclenchement
Limites : corpus construits, little-endian seulement, |valeur| <= 4e18,
longueur multiple de 4, CSV décimal non couvert, encodage Python
~10 ms/160 Kio (plus lent que zip sur coordonnées/float32 malgré la
taille). Familles connues (ALP Afroozeh & Boncz 2023, pseudodécimal
BtrBlocks), nouveauté non démontrée. Détail : alp_results.md.
Déployé le 24 décembre sur https://moodsync.alwaysdata.net/N3/
(backup serveur ~/private-backups/n3-v17-alp-20261224-1231/, hash
identique au local, suite de tests complète verte) ; vérification par
la page : prix 160 000 → 44 188 (zip 64 269), décompression par la
page, `cmp` exact, ancien fichier v1.6 décompressé, invalide rejeté.
Rien sur GitHub. Prochaine piste : flottants décimaux en texte CSV.

## v1.8 — CSV décimal (24 décembre 2026)
Piste retenue en v1.7, une seule technique : la structure ALP en
texte. Un champ `12,34` ou `48.12345` cache un entier exact
valeur x 10^e et la colonne partage séparateur et décimales ; zip
compresse les chiffres ASCII sans voir l'entier. N3 reconnaît le
délimiteur (; tab | , ou colonne unique, départagé au score
numérique d'échantillon : la virgule décimale française imite un
délimiteur), le format majoritaire par colonne (>= 80 %), remplace
chaque champ canonique par un placeholder dans un squelette
littéral (en-tête, texte, exceptions, vides, lignes irrégulières
octet pour octet) et compresse les entiers par colonne en plans
d'octets (bruts ou delta zigzag, entropie des plans) sous le noyau
par règle (lzma-0, mesuré devant zstd-3 en staging serveur). Déclenché seulement si
les champs décimaux pèsent >= 20 % et le payload gagne nettement ;
ablation `no_csv` = v1.7. Corpus CSV construits, roundtrip exact
partout, médianes locales Python 3.12 sans zstd.
- Mixte nom;prix;mesure 483 745 → **85 990** / 144 ms (no_csv 161 624, zip-6 161 708)
- Coordonnées 5 décimales 346 683 → **107 322** (no_csv 162 470, zip-6 154 797)
- Prix FR 2 colonnes 255 745 → **79 210** (no_csv 117 938, zip-6 111 516)
- Dot-comma id,price,lat 413 427 → **105 230** (no_csv 187 062, zip-6 189 954)
- Exceptions 5 % (vide/n/a/zéro initial/-0,00/décimales autres) 481 654 → **83 834** (no_csv 159 376)
- Marche de prix 1 colonne 140 000 → **205** (no_csv 9 849, zip-6 41 081)
- Contrôles JSON nombres, guillemets, texte/code gelés, logs : inchangés, aucun faux déclenchement
Limites : corpus CSV construits, pas de champs entre guillemets,
décimales fixes par colonne (autres formats littéraux dans le
squelette), <= 64 colonnes, parse Python par champ ~3x plus lent
que zip en compression, décompression ~50-64 ms sur ces corpus.
Familles connues (pseudodécimal/ALP en texte, formats colonnaires,
squelette + flux de valeurs), nouveauté non démontrée. Détail :
csv_results.md. Rien sur GitHub. Déployé le 24 décembre sur https://moodsync.alwaysdata.net/N3/
(backup serveur ~/private-backups/n3-v18-csv-20261224-1351/, hash
identique au local, suite de tests complète verte) ; vérification
par la page : CSV mixte construit 483 745 → 85 990 (zip 161 708,
transformée CSV décimal affichée), décompression par la page,
`cmp` exact, ancien fichier v1.7 décompressé, invalide rejeté.
Prochaine piste : contexte
grammatical, Canterbury/Silesia, vitesse du parse CSV.

## v1.9 — nombres décimaux JSON (24 décembre 2026)
Prolongement mesuré de v1.8, une seule technique : le contrôle
json_nombres restait à 100 006. Scan regex en C consommant d'abord
les chaînes (échappements compris, chiffres dans les chaînes jamais
touchés), nombres canoniques hors chaînes regroupés par décimales,
placeholder par groupe dans un squelette littéral octet pour octet,
entiers x10^-e en plans (bruts/delta zigzag à l'entropie), noyau
lzma-0 par règle. Exceptions littérales : exponentielle, -0/-0.00,
zéros de tête, +1/.5/1., > 12 décimales, très grands entiers.
Déclenché seulement si JSON plausible ({ ou [, hors chaînes
structure/true/false/null seulement), échantillon de tête concluant
(part >= 12 %, pas entiers-seuls < 27 % : logs ts/ms 23 % rejetés
sans parse complet), plein fichier >= 15 % numérique et estimation
échantillon <= 90 % (garde-fou comme CSV). Ablation `no_json` =
v1.8 exacte. Corpus JSON construits, roundtrip exact partout,
médianes locales Python 3.12 sans zstd.
- ts/prix/mesure 483 984 → **43 134** / 113 ms (no_json 100 006, zip-6 105 218)
- Mixte nom/prix/mesure 601 916 → **43 326** (no_json 98 906)
- Coordonnées 5 décimales 470 003 → **82 850** (no_json 136 714)
- Tableau prix 206 730 → **66 546** ; marche prix 140 001 → **209**
- Entiers id/compte 407 209 → **52 334** ; décimales variées 400 746 → **48 822**
- Exceptions 5 % + chaînes 664 396 → **42 322** ; document pretty 403 844 → **43 218**
- Contrôles chaînes numériques, logs, CSV, texte/code gelés : inchangés
Limites : corpus construits, regroupement par décimales seulement
(pas par clé), échantillon de tête, parse Python par jeton ~4x plus
lent que no_json en compression. Familles connues (pseudodécimal,
squelette + flux, colonnaire), nouveauté non démontrée. Détail :
json_results.md. Rien sur GitHub, aucun déploiement cette passe.
Prochaine piste : regroupement par clé/position, contexte
grammatical, Canterbury/Silesia, vitesse du parse texte.

## v2.0 — regroupement JSON par clé/position (24 décembre 2026)
Limite mesurée de v1.9, une seule technique : les entiers de
mêmes décimales mais de rôles différents se mélangeaient (id
séquentiel + compte aléatoire, lat + lon, temp + pression) et
le delta zigzag du groupe mélangé détruisait la régularité de
chaque rôle. Le groupe devient (contexte, décimales), le
contexte étant le suffixe du segment de squelette qui précède
le nombre, après la dernière virgule ou accolade ouvrante :
`"lat":` contre `"lon":`, `[` contre `` pour les positions
d'un tableau de tuples, `` pour un tableau plat. Le décodeur
redérive le contexte depuis le squelette, sans parseur JSON
complet. Garde-fous : contexte tronqué à 48 octets, groupe
propre seulement si >= 16 valeurs et au plus 80 contextes (les
plus fréquents), le reste fusionne dans le débordement ; si
aucun e n'a deux groupes, format v1.9 sans contexte (+4 à
+8 octets mesurés sinon) : jamais pire que v1.9 sur le
benchmark. Ablation `no_jsonkey` = v1.9 exacte, vérifiée
octet pour octet contre le code v1.9 sauvegardé ; anciens
fichiers v1.9 toujours décompressibles. Corpus JSON
construits, roundtrip exact partout, médianes locales
Python 3.12 sans zstd, classiques zip-6/gzip-9/bz2-9/lzma-9e.
- id séquentiel/compte aléatoire 407 203 → **33 494** / 142 ms (v1.9 52 290, zip-6 85 038, lzma-9e 52 832)
- ts/id/compte entiers 527 517 → **31 618** (v1.9 51 542, lzma-9e 59 644)
- Marche + aléatoire, mêmes 2 décimales 358 276 → **33 490** (v1.9 51 914)
- Tuples [lat,lon] 289 987 → **83 328** (v1.9 ne déclenchait même pas la voie JSON : 120 733, estimation rejetée sur groupe mélangé)
- Capteurs temp/pression/humidité 609 654 → **56 490** (v1.9 58 534) ; lat/lon 469 998 → **80 686** (v1.9 82 814)
- Clés uniques (plafond) 253 154 → **34 098** (v1.9 34 702), pas d'explosion d'en-têtes
- Corpus v1.9 où les décimales séparaient déjà les rôles : égalité exacte ; contrôles chaînes/logs/CSV/texte/code inchangés
Limites : corpus construits (pas d'export réel d'API), contexte
local seulement (pas de chemin complet de clés, positions de
tuple au-delà de la première fusionnées), compression ~+25 %
contre v1.9 et décompression plus lente, échantillon de tête
inchangé. Familles connues (colonnaire par champ, squelette +
flux par rôle, pseudodécimal), nouveauté non démontrée.
Détail : jsonkey_results.md. Rien sur GitHub, aucun
déploiement cette passe (local seulement).
Prochaine piste : contexte grammatical, Canterbury/Silesia,
vitesse du parse texte CSV/JSON.

## v2.1 — exposant flottant séparé (24 décembre 2026, nuit)
Littérature ZipNN/DFloat11/AdaCode : exposant BF16/FP16/FP32
concentré (~2,6 bits), mantisse quasi aléatoire. Reconnaissance
par entropie d'exposant, Huffman seul. BF16 200 000 → **133 470**
(no_exp 158 912, zip-6 158 897, bz2-9 139 531), FP32 400 000 →
**335 812** (no_exp 371 075) ; BF16 sparse 50 % 91 582, bz2-9
85 581 devant (limite reprise en v2.2). Ablation no_exp = v2.0
exacte. Détail : exp_results.md. Rien sur GitHub, aucun
déploiement cette passe.

## v2.2 — tableau creux bitmap + valeurs (24 décembre 2026, nuit)
Littérature SpInfer (EuroSys 2025) / Roaring BtrBlocks retenue ;
paires d'exposants NeuralZip, FSST, Gorilla/Elf et codecs appris
écartés (lents ou impossibles en Python rapide). Largeur
d'élément 2/4/8 reconnue à la fraction d'éléments nuls
(>= 25 %, échantillon réparti), bitmap packé en bits + seules
valeurs non nulles (BF16 exposant séparé, sinon plans), deux
flux Huffman séparés. Ablation `no_sparse` = v2.1 exacte, octet
pour octet sur 17 corpus. Corpus construits, roundtrip exact :
- BF16 creux 50 % 200 000 → **79 321** (v2.1 91 639, bz2-9 85 427, zip-6 106 196)
- BF16 creux 90 % → **21 249** (v2.1 31 050, bz2-9 22 114) ; blocs creux → **69 233** (bz2-9 70 251)
- FP32 creux 50 % 400 000 → **180 307** (v2.1 221 665, bz2-9 207 209)
- int64 creux 60 % → **166 178** (v2.1 187 530) ; contrôles dense/aléatoire/records/texte/code inchangés
Limites : corpus construits (aucun vrai modèle élagué), alignement
offset 0, sparsité < 25 % non reconnue, compression ~2x v2.1 sur
creux et décompression lente (dispersion Python). Familles
connues, nouveauté non démontrée. Détail : sparse_results.md.
Rien sur GitHub, aucun déploiement cette passe.
Prochaine piste : flux latéraux typés UUID + horodatages ISO
(LogLite/CLP), contexte grammatical, Canterbury/Silesia.

## v2.3 — flux latéraux typés logs (25 décembre 2026, nuit)
Littérature CLP (OSDI 2021) / LogLite (VLDB 2025) / LogGrep / DeLog
retenue pour le principe variables typées, minage complet de
gabarits écarté (coûteux, classique) ; image apprise CVPR 2025 et
EP-SLZW écartés (impossible rapide / patinage classique). Trois
types canoniques reconnus par regex en C, après JSON/CSV : UUID
-> 16 octets en plans, horodatage ISO -> entier échelle delta
zigzag par format, IPv4 -> 4 plans d'octets ; squelette littéral,
placeholder par groupe, exceptions littérales, garde-fou tranche
contiguë 32 Kio (échantillon réparti du payload mesuré trompeur).
Ablation `no_typed` = v2.2 exacte octet pour octet. Corpus logs
construits, roundtrip exact :
- Log ts+UUID+IP 812 054 → **139 203** (v2.2 240 743, bz2-9 179 560, zip-6 240 089)
- JSONL ts+UUID+IP 809 663 → **103 591** (v2.2 207 707) ; horodatage seul 540 930 → **23 423** (v2.2 45 767)
- UUID seul 559 052 → **142 071** ; UUIDv7+ts 486 000 → **58 355** ; session répétée 568 374 → **538**
- Exceptions (majuscules, fuseau, dates invalides, casse mixte) 718 240 → **170 887**
- IP seule 350 324 → **69 459**, mais bz2-9 61 128 devant ; contrôles Apache/CSV/JSON/texte/code inchangés
Limites : corpus construits (aucun log réel), compression ~2x
v2.2 sur logs typés et décompression plus lente (parse/reformatage
Python par jeton), pas d'Apache/syslog/IPv6/hexadécimal nu, part
de jetons >= 8 % exigée. Familles connues, nouveauté non
démontrée. Détail : typed_results.md. Rien sur GitHub, aucun
déploiement cette passe.
Prochaine piste : identifiants hexadécimaux nus / IPv6 typés,
contexte grammatical, Canterbury/Silesia.

## v2.4 — identifiants hexadécimaux nus (25 décembre 2026, matin)
Littérature OpenTelemetry (traceId 32 hex = 16 octets, spanId
16 = 8, l'hex double la taille) / CLP / LogLite / OpenZL
retenue ; zxc (LZ classique), GN (état externe), FFT-dict
écartés. Longueurs canoniques 16/24/32/40/64, casse uniforme,
frontières strictes, groupe par (casse, longueur) -> octets
en plans dans le squelette v2.3 ; casse mixte/autres
longueurs littérales. Ablation `no_hex` = v2.3 exacte octet
pour octet (14 corpus contre code sauvegardé). Corpus
construits, roundtrip exact :
- Log ts+trace+span 761 318 → **158 595** (v2.3 214 603, bz2-9 195 749)
- Trace seul 527 033 → **146 243** (191 483) ; span seul 295 020 → **81 659** (110 263)
- SHA-256 662 890 → **258 983** (328 391) ; ObjectId 493 452 → **119 487** (162 531) ; majuscules 478 890 → **131 107** (179 443)
- Git SHA-40 611 597 → 153 719, bz2-9 152 623 et lzma-9e 151 704 devant ; trace répétée 518 contre 502 ; exceptions rejetées par le garde-fou ; contrôles inchangés
Limites : corpus construits, aucun log réel, pas d'IPv6,
compression ~1,3-2x v2.3 sur hex, part >= 8 %. Familles
connues, nouveauté non démontrée. Détail : hex_results.md.
Rien sur GitHub, aucun déploiement cette passe.
Prochaine piste : IPv6 typé, contexte grammatical,
Canterbury/Silesia.

## v2.5 — IPv6 canonique en flux typés (25 décembre 2026, après-midi)
RFC 5952 / LogLite retenus ; LogPrism et GPT-2 préprocesseur
écartés. Écriture canonique stricte validée par reformatage
exact (majuscules uniformes, mappé ::ffff:a.b.c.d, embarqué
générique NAT64) -> 16 octets en plans dans le squelette
v2.3, frontières strictes, rescan IPv4 des candidats
rejetés, garde-fou global contre le payload sans IPv6.
Ablation no_ipv6 = v2.4 exacte. Corpus construits + 1
fichier réel, roundtrip exact : log ts+IPv6 608 362 ->
70 815 (no_ipv6 107 827, bz2-9 104 033), global aléatoire
139 971 (199 627), link-local 65 111 (99 187), dilué
34 623 (68 131) ; égalités mappé/boucle/NAT64 (garde-fou,
aucun gain) ; classiques devant sur exceptions/texte/code
gelés. Compression ~2-7x plus lente que no_ipv6 sur IPv6.
Détail : ipv6_results.md. Rien publié, aucun déploiement.

## v2.6 — probe réparti de noyau (nuit 25→26 décembre 2026)
Piste d'Eri : probe 16 Ko, perte 1,3 % vs meilleur choix
(Anwar AJIUE 2026, DOI 10.63841/iue34667 ; 4 blocs de
4 Kio répartis = 0,09 % d'excès vs oracle dans la version
révisée ; BtrBlocks même famille ; OpenZL Transformer et
MLcomp écartés, modèle externe/entraînement). La règle de
noyau v1.5 choisit sans essai et perd mesuré sur binaires
réels, texte répété, zéros épars. Une technique : 4
fenêtres de 4 Kio réparties sur le flux transformé,
concaténées, candidats rapides (zlib-6, Huffman seul,
lzma-0, zstd-1/3 si présent ; bz2-9 exclu du rapide,
décompression lente), marges asymétriques mesurées
(adopter >= 2 % ; quitter lzma/zstd-3 >= 15 % et tid 0
seulement), seuil 64 Kio, probe ~3,7 ms. Ablation
no_probe = v2.5 exacte octet pour octet (16 corpus contre
code sauvegardé), fichiers v2.6 relus par le décodeur
v2.5. Corpus réels locaux + construits, roundtrip exact :
- Binaire réel python 2 000 000 -> 920 326 (no_probe
  995 655, -7,6 % ; lzma-9e 835 080 devant)
- libc réelle -> 825 694 (917 520, -10 % ; lzma-9e
  742 260 devant)
- Texte répété construit -> 47 429 (61 082, -22 % ;
  bz2-9 32 174 devant)
- Zéros épars -> 59 996 (69 764, -14 %, et plus rapide :
  Huffman seul) ; CSV construit -2,3 % ; hétérogène
  surf -2,5 % ; aucun recul en taille sur 16 corpus
Résultats négatifs gardés : marge symétrique 2 %
catastrophique sur code gelé x4 (63 547 contre 17 283,
répétitions longues invisibles à l'échantillon) et
records transformés (+4,8 %) ; fenêtres séparées
choisissent mal (+8 à +11 % binaires réels) ; adopter
lzma paie en temps (compression binaire réel 566 contre
390 ms, décompression 91 ms). Chemin zstd du probe non
mesuré localement (pas de zstd intégré en Python 3.12
local), Canterbury/Silesia absents. Familles connues
(sélection par échantillon), nouveauté non démontrée.
Détail : probe_results.md. Rien publié, aucun déploiement.
Prochaine piste : probe de transformée (pas seulement de
noyau), contexte grammatical, Canterbury/Silesia.

## v2.7 — filtre BCJ x86 ELF, probe décidé (nuit 25→26 décembre 2026)
xz --x86 (0-15 % annoncés) + probe v2.6 comme
reconnaissance. ELF strict (magic, little-endian,
e_machine 3/62, >= 64 Kio), probe réparti 8x8 Kio BCJ
contre brut en lzma-0 accepté si gain >= 0,3 %,
transformée tid 16 réversible exactement. Ablation
no_bcj = v2.6 exacte octet pour octet. Binaires système
réels, roundtrip exact : python 864 350 (no_bcj 920 326,
-6,1 %), bash 611 198 (641 998, -4,8 %), openssl
313 070 (332 278, -5,8 %), xz -4,8 %, gzip -2,0 %,
libc -1,6 %, zstd -0,9 % ; contrôles records/float/
aléatoire/texte/ELF ARM64 synthétique/tronqué
inchangés. Négatifs gardés : probe 4x4 Kio ratait
libc/zstd, BCJ hors ELF perd (records +11 %), coût
Python ~65 ms/Mio encodage+décodage, lzma-9e/zstd-19
devant en taille, décodeur v2.6 ne lit pas tid 16.
Famille connue, nouveauté non démontrée. Détail :
bcj_results.md. Rien publié, aucun déploiement.
Prochaine piste : horodatages Apache/syslog typés,
contexte grammatical, Canterbury/Silesia.

## v2.8 — horodatages Apache/syslog typés (nuit 25→26 décembre 2026)
Limite v2.3 : Apache/syslog non reconnus (syslog construit
61 639 contre bz2-9 40 880). Kinds 13/14 dans le squelette
v2.3 : DD/Mon/YYYY:HH:MM:SS [tz] et Mon␣␣D HH:MM:SS ->
secondes en delta, validation calendaire exacte (29
février syslog via année 2000, Dec 05 rejeté), garde-fou
global. Ablation no_apache = v2.7 exacte octet pour
octet. Corpus construits, roundtrip exact : Apache
combiné 861 734 -> 78 190 (no_apache 90 506, bz2-9
70 126 devant), Apache sans tz 22 250 (33 070), syslog
611 569 -> 40 426 (71 538, bz2-9 42 854 derrière),
syslog 29 fév. 20 530 (28 870) ; exceptions et contrôles
inchangés. Compression plus lente (parse + garde-fou,
syslog 255 contre 35 ms). Détail : apache_results.md.
Familles connues, nouveauté non démontrée. Rien publié,
aucun déploiement. Prochaine piste : contexte
grammatical, Canterbury/Silesia, MAC/JWT typés.

## v2.9 — adresses MAC typées (nuit 25→26 décembre 2026)
MAC EUI-48 (17 caractères, 6 octets, OUI constant en
plans), kinds 15-18 colon/tiret casse uniforme, avant
IPv6 dans la regex (candidat IPv6 invalide sinon),
garde-fou global. Ablation no_mac = v2.8 exacte octet
pour octet. Corpus construits, roundtrip exact : DHCP
syslog+MAC 715 921 -> 60 962 (no_mac 83 426, bz2-9
75 804), MAC tirets 40 870 (64 402), MAC aléatoire
65 726 (100 478) ; MAC majuscules 92 014 (113 898) mais
bz2-9 80 939 devant (autres nombres non typés) ;
exceptions/contrôles inchangés. Détail : mac_results.md.
Familles connues, nouveauté non démontrée. Rien publié,
aucun déploiement. Prochaine piste : JWT/base64url
typés, contexte grammatical, Canterbury/Silesia.

## v3.0 — JWT compacts typés (nuit 25→26 décembre 2026)
RFC 7519/7515, base64 +33 %. Kind 19 : segments
base64url décodés (varint longueur + octets) dans le
flux latéral, validation canonique exacte (ré-encodage
identique, en-tête JSON avec alg, payload JSON),
garde-fous (tranche relâchée 0,98 pour kind 19,
global contre payload sans JWT et contre générique).
Ablation no_jwt = v2.9 exacte octet pour octet. Corpus
construits (jetons synthétiques), roundtrip exact :
log auth HS256 975 705 -> 164 486 (no_jwt 197 958,
bz2-9 180 275, lzma-9e 174 228), RS256 537 850
(586 858) ; JWT répétés rejetés par garde-fou générique
(égalité, bz2-9 devant) ; contrôles inchangés.
Détail : jwt_results.md. Familles connues, nouveauté
non démontrée. Rien publié, aucun déploiement.
Prochaine piste : contexte grammatical, Canterbury/
Silesia, dédup blocs répétés.

## v3.1 — probe de filtre image (nuit 25→26 décembre 2026)
Règle v1.5 (taux de résidus, 16 lignes de tête) fausse
sur image réelle. Probe : 4 blocs de lignes consécutives
répartis, échantillon <= 64 Kio, filtres aucun/sub/up x
noyaux rapides, renverse si gain >= 2 %, indice noyau
forcé si marge >= 10 % (probe plans épars rate lzma).
Delta 2D mesuré pire, Paeth Python trop lent : écartés.
Ablation no_imgprobe = v3.0 exacte octet pour octet.
Images réelles converties BMP + P6 construits, roundtrip
exact : icône réelle 558 054 -> 1 088 (no_imgprobe
6 261), logo réel 665 (1 246), dégradé construit 309
(2 626), capture construite 1 333 (8 041) ; couverture
réelle inchangée 707 922 (échantillon dit sub, plein
fichier up -1,9 % manqué ; bz2-9 612 207 devant), photo
construite inchangée mais probe coûte ~70 ms. Détail :
image_results.md. Familles connues, nouveauté non
démontrée. Rien publié, aucun déploiement.

## v3.2 — probe d'ordre audio (nuit 25→26 décembre 2026)
Prédicteur fixe type FLAC : delta ordre 2 par plan
d'octets (SWAR), probe 4 blocs de trames, ordre 2 si
gain >= 2 %, params[3]=2. Ablation no_audioprobe =
v3.1 exacte octet pour octet. WAV construits, roundtrip
exact : musique stéréo 352 844 -> 250 014 (no_audioprobe
252 106, -0,8 % ; Huffman ordre 2 plein fichier 246 567
non choisi, marge échantillon < 10 %) ; voix/bruit/
silence inchangés. Aucun audio réel, pas de LPC.
Détail : audio_results.md. Familles connues, nouveauté
non démontrée. Rien publié, aucun déploiement.

## Contrôle indépendant v3.2 (nuit 25→26 décembre 2026)
Fichiers réels système jamais utilisés pour concevoir
N3, aucun réglage après : total 6 402 495 -> N3
2 205 326, devant gzip-9 2 450 433, bz2-9 2 290 951,
zstd-3 2 548 461 ; derrière lzma-9e 2 008 100 (+9,8 %)
et zstd-19 2 137 454 (+3,2 %). Code Python système
418 140 contre bz2-9 345 863 : le probe 16 Kio ne voit
pas le BWT 900 Kio (échantillon bz2 -1 % seulement),
bz2 reste exclu du rapide. Détail :
independent_results.md. Canterbury/Silesia toujours
absents en local, non testés.

## v3.3 à v4.2 — voies colonnaires par champ (nuit 25→26 décembre 2026)

Même famille à chaque fois (colonnaire par champ,
dictionnaire CLP/LogFold/logpack, squelette littéral +
dictionnaire exact par contexte + codes, nombres en
plans ALP/delta), une technique à la fois, ablation
exacte octet pour octet contre la version précédente,
roundtrip exact, corpus construits étiquetés sauf
mention contraire, totaux en-têtes compris :

- v3.3 chaînes JSON par clé (tid 17) : enum 42 886
  (no_jsonstr 62 830, -31,7 %), logs niveau 7 837
  (29 038). Détail jsonstr_results.md.
- v3.4 JSON chaînes+nombres un squelette (tid 18) :
  enum 20 510 (42 886, -52,2 %, bz2-9 36 021
  derrière), logs 5 661. jsonboth_results.md.
- v3.5 CSV colonnaire (tid 19, sans guillemets) :
  enum 24 158 (62 492, -61,3 %), point-virgule
  19 114. csvboth_results.md.
- v3.6 clé=valeur par clé (tid 20) : KV logs 22 446
  (68 450, -67,2 %), HTML 27 118 (bz2-9 devant).
  Refactor import 13,8 s -> 0,29 s. kvboth_results.md.
- v3.7 valeurs YAML/XML par clé/tag (tid 21) : YAML
  11 829 (34 522, -65,7 %), XML 11 845 (36 398).
  ctxval_results.md.
- v3.8 booléens/null JSON par clé : bool 19 554
  (58 434, -66,5 %). jsonbool_results.md.
- v3.9 espaces TOML autour de = : TOML 7 965
  (21 458, -62,9 %). kvspace_results.md.
- v4.0/v4.1 arbitrage JSON/CSV par proxy zlib-1
  quand deux voies qualifient : enum contrôle
  16 446 (19 302, -14,8 %), CSV mixte 40 222
  (58 794, -31,6 %). arbitrate*_results.md.
- v4.2 tableaux pipe Markdown : table 18 602
  (53 610, -65,3 %), CSV espaces 16 406 (24 694).
  csvpipe_results.md.

Limite honnête centrale : gains démontrés sur corpus
construits énumérés ; sur 31 fichiers structurés
réels système (JSON cmake, XML xkb/dbus, total
767 027) aucune voie colonnaire ne déclenche et N3
89 289 reste derrière bz2-9 85 580 et lzma-9e
84 272. Contrôle indépendant réel inchangé en v4.2 :
total 2 205 326, derrière lzma-9e (+9,8 %) et
zstd-19 (+3,2 %), devant gzip-9/bz2-9/zstd-3.
Canterbury/Silesia toujours absents, non testés.
Familles connues, nouveauté non démontrée. Rien
publié, aucun déploiement, v1.8 reste en ligne.

## v4.4 — front-coding de lignes (26 décembre 2026)

Listes groupées/triées (chemins, URL, dictionnaires) :
suffixes + longueurs de préfixe commun en flux
séparés (tid 22, lzma-0), LCP par XOR de grands
entiers, reconnaissance échantillon réparti,
garde-fous globaux, arbitrage au noyau réel contre
les voies structurées, UTF-8 accentué accepté.
Ablation no_front = v4.3 exacte octet pour octet.
Chemins système générés 1 790 231 -> 102 652
(no_front 174 947, bz2-9 141 243, lzma-9e 121 876),
URL 57 908, mots dérivés triés 10 466, dates
séquentielles 658 (typé 2 209), accentuée 1 038 ;
égalités code/changelogs/prose ; 10/23 victoires
contre le meilleur classique, aucune régression
contre no_front. Domaine borné aux listes
groupées (mélangé : bz2-9 deux fois meilleur).
Critique indépendante corrigée et re-mesurée
(arbitrage proxy inversé +36 % CSV trié, garde-fou
échantillon, préfixe 255, UTF-8). Détail :
front_results.md. Familles connues, nouveauté non
démontrée. Rien publié, aucun déploiement, v1.8
reste en ligne. Prochaine piste : contexte
grammatical, Canterbury/Silesia.

## v4.5 — auto rapide d'abord (26 décembre 2026)

Priorité d'Eri : ultra rapide. Profilage : l'auto par
défaut ne calculait jamais le mode 12 rapide et payait
le tournoi BWT/relations/colonnes en Python pur
(6,7 s chemins triés, 18,7 s code Python, parfois plus
gros que le rapide). v4.5 : mode 12 d'abord dès 16 Kio,
sonde bz2-9 médiane 3 fenêtres de 256 Kio si ratio
rapide > 0,08, tournoi seulement si gain estimé > 5 %,
sondes relations/colonnes gardent le retour anticipé
si ratio > 0,30 (critique : copie affine x1,92 sinon,
corrigé 41 703). Ablation fast_first=False = v4.4
exacte octet pour octet (vérifié par la critique).
Mesuré 14 corpus : 10/14 en chemin rapide, 14-171 ms
contre 0,8-21,5 s en ablation (x7 à x960), taille
meilleure ou égale sauf doublons 170 contre 75
(95 octets) ; chemins triés 102 652 en 117 ms contre
140 350 en 6,7 s, décompression 20 ms contre 2,9 s.
Limites : 4/14 déclenchent encore le tournoi
(1,6-18,3 s, taille préservée : code, chemins mélangés,
prose, n3.py) ; zstd-3 reste 4-41x plus rapide en
compression pure ; sélecteur par échantillon, famille
connue (OpenZL), nouveauté non démontrée ;
Canterbury/Silesia absents. Détail : speed_results.md.
Rien publié, aucun déploiement, v1.8 reste en ligne.
Prochaine piste : budget temps du tournoi / BWT en C
(bz2) comme candidat, contexte grammatical.

## v4.6 — noyau BWT rapide (26 décembre 2026)

Piste v4.5 : les 4/14 corpus du tournoi lent (mode 1
BWT). Profilage : SA lexsort numpy + double encodage
arithmétique Python dominaient. v4.6 : SA par clé
combinée + argsort stable (même SA, x2 à x6,6 sur les
gros corpus), arithmétique inlinée (mêmes octets,
fuzz critique 752 cas), choix plain/contexte par
sonde distribuée bornée, élargie si marge < 2 %,
un seul encodage complet. Blocs parallèles type
bzip2 rejetés (taille bien pire). Ablation
fast_bwt=False = v4.5 exacte octet pour octet
(vérifié critique, 9 corpus). Mesuré 14 corpus,
taille égale partout : code Python 339 438 en
7,9 s contre 17,9 s ablation ; chemins mélangés
167 409 en 6,3 contre 8,5 s ; prose 22 780 en
1,37 contre 1,68 s ; n3.py plus lent en v4.6
(3,4 contre 3,2 s, sonde élargie, fichier courant
changé). Critique corrigée : sonde bornée petits
appels, drapeau thread-local, décompression
ablation honnête. Test périmé gabarits mis à jour
(échec préexistant v4.5). Suite complète verte,
CLI cmp OK. Limites : tournoi et décompression
mode 1 encore en secondes, zstd-3/bz2-9 bien plus
rapides en pur, lzma-9e devant sur code/changelogs,
erreur de sonde adverse non bornée en théorie,
Canterbury/Silesia absents, nouveauté non
démontrée. Détail : bwtfast_results.md. Rien
publié, aucun déploiement, v1.8 reste en ligne.
Prochaine piste : budget temps du tournoi / candidat
bz2 C, décompression mode 1, contexte grammatical.

## v4.7 — candidat bz2-9 en C + garde ELF (26 décembre 2026)

Littérature d'abord : sélecteur OpenZL (arXiv
2510.03203) et format-aware NYX retenus pour le
principe sélecteur ; PerLIC/FMT appris (GPU/images)
et misa77 (LZ classique) écartés. Une technique :
quand le tournoi Python serait payé, bz2-9 entier
(BWT en C) est calculé une fois, remplace la sonde
échantillon v4.5 ; rendu sans tournoi si gain
>= 5 % sur le rapide et sondes
relations/colonnes/stride négatives, sinon candidat
du tournoi. Garde ELF découverte sur indépendants :
sonde colonnes positive sur ELF réel, tournoi
161 s (openssl) pour mode 12 final ; estimation
colonnes répartie 2x4 Kio rejetant le mode 11 ->
rendu sans tournoi. Ablation bz2_candidate=False
= v4.6 exacte octet pour octet. Mesuré 22 corpus
(réels système + construits étiquetés + familles
gardées relation/colonnes/stride + indépendants
système, roundtrip exact, totaux en-têtes compris,
détail bz2cand_results.md) : code Python système
345 678 en 411 ms contre ablation 339 438 en
7,9 s (+1,8 % taille) ; chemins mélangés 188 823
en 545 ms contre 167 409 en 6,8 s (+12,8 %) ;
prose construite 24 348 en 193 ms contre 22 780
en 1,4 s (+6,9 %) ; n3.py 78 647 en 201 ms,
plus petit que l'ablation 79 051 ; ELF
indépendants bash/openssl/libc taille du rapide
en 1,0/1,0/2,8 s (ablation mesurée 33,5/161 s,
libc non relancée) ; relation affine et stride24
construits : tournoi gardé, mode 10/11 gagnent
(16 767 ; 30 607 en 10,6 s). Critique indépendante
corrigée et re-mesurée : estimation colonnes
4x16 Kio (3,3 s gawk) -> 2x4 Kio seuil 75 %
(ELF held-out ~1 s), disabled_modes respecté,
effort max contient rapide+bz2, benchmark complété
(colonne rapide, familles gardées, régressions
dites). Limites honnêtes : compromis taille/
vitesse assumé en auto (max garde la championne),
lzma-9e plus petit et plus rapide sur les ELF,
zstd-3 bien plus rapide en pur partout, tournoi
encore en secondes quand les gardes acceptent
(stride24 10,6 s), relation diluée dans texte et
mélanges texte+colonnes peuvent encore perdre ou
coûter (critique), Canterbury/Silesia toujours
absents en local, non testés. Familles connues
(BWT bzip2, sélecteur), nouveauté non démontrée.
Rien publié, aucun déploiement, v1.8 reste en
ligne. Prochaine piste : budget temps du tournoi
accepté, contexte grammatical, Canterbury/Silesia.

## v4.8 — candidat noyau lzma-6 sondé (26 décembre 2026)

Littérature : OpenZL sélecteur et GPX gating MDL
retenus ; NYX déjà exploité, Pixelated/appris
écartés. Une technique : en auto/max, le corps
transformé du rapide (front, BCJ, typés, brut) est
sondé 8x8 Kio, noyau actuel contre lzma-6 même
corps ; gain échantillon >= 2 % + estimation
pouvant battre le meilleur connu (bz2 avant, marge
20 %) -> plein lzma-6 codec 9, gain final >= 1 %
exigé. Ablation = v4.7 exacte. Critique corrigée
et re-mesurée : gardes sur payload rapide v4.7
(régression stride+texte +167 % avant correction),
plafond bz2, tid 7/8 exclus, codec inconnu erreur
propre. 26 corpus (réels + construits + Silesia
xml/reymont entiers, MD5 vérifié ; Canterbury 503
non testé) : 13/26 plus petits, 0 régression,
total -4,8 % ; chemins triés 91 056 (-11,3 %),
changelogs 52 210 (-14,2 %), ELF -9 à -10 % (bat
lzma-9e), CSV trié -25,5 %, code 335 026 (lzma-9e
334 460 devant) ; Silesia xml/reymont égalité
(bz2 gagne), ooffice 137 s tournoi + surf exclu.
Temps auto x2-3 là où ça paie, gain nul 13/26
+981 ms. Suite verte, CLI cmp OK. Familles
connues, nouveauté non démontrée. Rien publié,
aucun déploiement. Détail lzma6_results.md.
Prochaine piste : budget tournoi, surf, contexte
grammatical, Canterbury.

## v4.9 — candidat lzma-6 brut sondé sur surf (27 décembre 2026)

Littérature : OpenZL sélecteur à budget de vitesse
retenu ; context-mixing CRUSH/Gleipnir, appris
EDPC/StateSMix, SplitZip GPU écartés (impossibles en
Python rapide). Une technique : le surf (tid 8),
exclu de l'upgrade v4.8, perd les répétitions longues
entre segments ; sonde 4x32 Kio lzma-6 contre bz2-9
même échantillon, plein lzma-6 brut si gain >= 5 %
et estimation < 3x meilleur connu, gain final
>= 1 % exigé, sortie sans tournoi gardée
(compromis taille/temps). Ablation = v4.8 exacte.
Critique indépendante corrigée et re-mesurée (sonde
comparative contre extrapolation biaisée, garde ELF,
estimations durcies, faux positif temps seul dit).
32 corpus, 3 surfants en gain : ooffice Silesia
entier 2 426 841 en 6,8 s contre tournoi 137 s
v4.8 (autre run), bat bz2-9 2 862 526 et de peu
lzma-9e 2 427 224 ; gradient+logs construit 2 553
(ablation 2 903) ; alterné construit 27 962
(ablation 140 299) ; lzma-9e devant sur les deux
construits, classiques devant 16/32, zstd-3 plus
rapide en pur, Canterbury non testé, nouveauté non
démontrée. Rien publié, aucun déploiement. Détail
surf49_results.md. Prochaine piste : budget tournoi
accepté, contexte grammatical, Canterbury.

- 2026-12-27 v5.0 : candidat delta+lzma-6 sondé (filtre delta XZ,
  distance = période d'enregistrement/canal, jamais essayé par les
  presets ; OpenZL sélecteur retenu, grammaire contexte/neural
  écartés). Résidus petits SWAR 4 fenêtres, distances 1..64,
  porte 0,70, échantillon 32 Kio lzma-6 gain >= 10 %, estimation
  < 2x plafond, plein rendu si < 99 % du meilleur connu, codec 10.
  42 corpus : 7 gains, 0 régression de taille, total -0,4 % ;
  logs+records construit 27 798 -> 2 525 (oracle delta brut 2 504,
  lzma-9e 23 076), alterné 27 962 -> 2 669, records+floats+logs
  24 654 -> 3 253, stride24+texte 8 760 -> 5 501 (bat lzma-9e
  6 364), périodes 7/13/36 ~200. Critique corrigée : garde ELF
  (records purs 469 -> 70), distances complètes, plafonds,
  branches. Silesia entiers dickens/x-ray held-out, mr/sao/osdb
  calibration : égalités, classiques devant 15/42, zstd-3 plus
  rapide en pur, Canterbury toujours non testé, nouveauté non
  démontrée. Détail delta50_results.md. Rien publié, aucun
  déploiement. Prochaine piste : budget tournoi (mr 974 s !),
  contexte grammatical, Canterbury.

- 2026-12-27 v5.1 : budget tournoi (OpenZL budgété retenu ;
  SA-IS/partDNA/neural écartés). Auto >= 1 Mio + candidat C fort
  (bz2-9/lzma-6/delta) : tournoi Python BWT/grammaire/stride sauté,
  relations/colonnes sous portes réparties, max inchangé, ablation
  = v5.0 exacte. 42 corpus : mr 974 s -> 11,9 s (+3,4 % taille),
  x-ray 279 s -> 10,1 s (+0,9 %), seules régressions ; held-out
  mozilla/nci/samba/webster première lecture, tailles niveau
  bz2/lzma-6 (lzma-6 brut devant nci/webster). Critique corrigée :
  veto d'estimation de tête +63,9 %/+33,4 % sur constructions,
  portes réparties autorisent, mr reste veto ; borne non garantie,
  temps non borné. Classiques devant 24/42, Canterbury non testé,
  nouveauté non démontrée. Détail budget51_results.md. Rien publié,
  aucun déploiement. Prochaine piste : pile C mozilla/samba,
  lzma-6 brut sondé, contexte grammatical, Canterbury.

- 2026-12-27 v5.2 : répétitions longues exactes (sonde
  sélection 2026, OpenZL, zstd --long retenus ; neural/
  FFT-dict écartés). Sonde échantillon aveugle sur
  nci/webster (plein lzma-6 refusé : 12-43 s pour
  -0,2 à -1,9 %) ; 31 aiguilles bytes.find à >= 1 Mio,
  >= 2 hits, plafond > 8 %, plein lzma-6 brut dict
  64 Mio si > 8 Mio, rendu si < 99 % du plafond,
  ablation = v5.1 exacte. 46 corpus : affine géante
  2 597 160 -> 2 097 989 (-19,2 %), décalée -19,2 %,
  aléatoire dup -33,3 %, libc+bash+libc -4,0 %,
  0 régression, classiques devant 28/46. Critique
  corrigée (budget +6,25 % hors défaut, double plein
  supprimé). Aucun gain réel Silesia, Canterbury 503,
  nouveauté non démontrée. Détail long52_results.md.
  Rien publié, aucun déploiement. Prochaine piste :
  pile C mozilla/samba, contexte grammatical.

- 2026-12-27 v5.3 : arbitrage surf/plain par estimation
  stratifiée >= 4 Mio (plain d'abord, 6 segments/classe
  pondérés, surf sauf estimation >= 1,02 plain, garde
  picks <= nseg/3, max sans sonde). 22 corpus, tailles
  identiques à l'ablation, rapide mozilla 9,84 -> 3,75 s,
  samba 4,32 -> 1,82 s, auto mozilla 50,0 -> 45,1 s ;
  surf-gagnants plus lents. Critique corrigée (alterne
  4 Mio +9,9 % avant garde, bande < 2 %, cascade hex,
  delta/plafond). Classiques devant en taille sur la
  plupart des Silesia, Canterbury non testé, nouveauté
  non démontrée. Détail surf53_results.md. Rien publié,
  aucun déploiement. Prochaine piste : pile C restante,
  contexte grammatical, Canterbury.

- 2026-12-28 v5.4 : arbitrage bz2/lzma-6 par
  échantillon stratifié 8x16 Kio (seuil 0,93,
  >= 4 Mio, tid 0/8, auto seul ; OpenZL retenu,
  context-mixing/dict élargi/lc-lp-pb écartés
  mesurés). 18 corpus : tailles = ablation 17/18,
  skip réel 6/18, total auto 160,1 -> 146,0 s,
  mozilla 45,5 -> 39,3 s, samba 17,8 -> 15,3 s,
  alterne 8,3 -> 4,7 s. Critique corrigée (garde
  relations/colonnes sous skip, repli marge 5 %,
  adverse réel) : adverse mr patché +11,4 %
  assumé non borné. Classiques devant en taille
  sur la plupart des Silesia, Canterbury 503,
  nouveauté non démontrée. Détail
  bz2probe54_results.md. Rien publié, aucun
  déploiement. Prochaine piste : seuil hors
  Silesia, pile C lzma-6 plein, contexte
  grammatical, Canterbury.

- 2026-12-28 v5.5 : distances delta larges 65..256
  (OpenZL sélecteur + filtre delta XZ dist 1-256
  retenus ; NYX génomique et sélecteur neuronal écartés,
  Canterbury 503). Sonde deux temps 8 Kio puis re-score
  32 Kio des 4 meilleures, porte 0,70 ou pic relatif
  (score >= 0,55, ratio meilleur/médiane >= 2), meilleure
  large toujours échantillonnée, diviseurs en chaîne,
  ablation wide_delta_candidate=False = v5.4 exacte.
  21 corpus : 10 gains, 0 régression ; larges construits
  72-256 : 36 458..127 107 contre ablation
  211 267..765 393 (oracle même filtre +22/23 octets ;
  auto v5.4 déjà 2,6x lzma-6 brut, contexte critique),
  mixte large128+logs 35 123, dérive 0..28 320 483
  contre stocké 512 007. Contrôles/Silesia tailles =
  ablation, classiques devant partout ; large300 hors
  plage 450 851 contre lzma-6 brut 167 480, fraction
  25 % ratée (oracle 19 276). Pré-sonde 11-21 ms
  toujours payée, compression gagnante 3,6-6,1x
  l'ablation. Critique corrigée et re-mesurée (top-2,
  diviseurs, plafond minuscule, seuil pic). Aucun corpus
  large réel, nouveauté non démontrée. Détail
  wide55_results.md. Rien publié, aucun déploiement.
  Prochaine piste : trou auto vs lzma-6 brut, fraction
  minoritaire, contexte grammatical, Canterbury.
  minoritaire, contexte grammatical, Canterbury.

- 2026-12-28 v5.6 : distances delta 257..1024
  (OpenZL sélecteur retenu ; LMCompress/delta de
  paramètres écartés, impossibles en Python rapide ;
  Canterbury archive non récupérée). Delta maison
  SWAR tid 5 + lzma-6 (aucun nouveau format, ancien
  décodeur vérifié), sonde 768 distances 2x2 Kio,
  re-score 32 Kio, repli quand <= 256 rejeté après
  porte, ablation xwide=False = v5.5 exacte.
  25 corpus : 14 gains, 0 régression ; strides
  257..1024 construits 64 363..102 551 (oracle même
  transformée +23 octets ; stride 300 : 75 123
  contre lzma-6 brut 167 480, zstd-19 339 369),
  fraction 25 % 21 799, dérive 40 412 415, bruit
  30 % 419 507. Silesia 12/12 inchangés (critique),
  aucun gain réel ; stride 1500 hors plage 679 816
  contre lzma-6 brut 248 348. Critique corrigée et
  re-mesurée (repli, lags re-scorés, seuils,
  fenêtres, budget tournoi) ; test v5.6 ciblé vert,
  CLI cmp OK, suite complète tuée non re-vérifiée.
  Nouveauté non démontrée. Détail xwide56_results.md.
  Rien publié, aucun déploiement. Prochaine piste :
  falaise > 1024 / trou lzma-6 brut, contexte
  grammatical, Canterbury.

- 2026-12-28 v5.7 : conteneur ZIP/gzip deballe
  (FOT arXiv 2602.22958 essaye puis ecarte mesure :
  auto-appris perd partout sur Silesia, le gain du
  papier exige un vocabulaire BPE pre-entraine
  gratuit ; SemanticZip lossy ecarte ; Canterbury
  archive toujours non recuperee). Squelette verbatim
  + contenus bruts des flux deflate que zlib reproduit
  a l'octet pres (recherche niveau/memLevel, abandon a
  la divergence, CRC verifie), solide lzma-6 tid 23 ;
  flux non reproductible litteral, porte reproductible
  >= 40 %, expansion cumulee bornee avant deballage,
  sortie anticipee < 90 % si part litterale <= 10 %,
  ablation container_candidate=False = v5.6 exacte,
  rapide inchange. 23 corpus : 11 gains, 0 regression ;
  reels stdlib400.zip 1 993 090 -> 1 247 410,
  NEWS.gz 602 305 -> 407 282, nex-store.zip
  2 983 088 -> 2 485 413 (classiques ~taille du
  fichier) ; clash/changelog non reproductibles =
  egalite, mixte stocke/gzip-9 construit classiques
  devant nommes. Critique independante corrigee et
  re-mesuree (corruption niveau 0 chunke, adverse
  sortie anticipee +9 a +20 % avant garde litterale,
  zip-bomb RSS 412 Mio avant plafond cumule, faux
  EOCD, litteral par entree, decodeur durci) ; test
  v5.7 cible vert, CLI cmp OK, suite complete tuee
  600 s non re-verifiee. Famille connue (precomp),
  nouveaute non demontree. Detail
  container57_results.md. Rien publie, aucun
  deploiement. Prochaine piste : flux non
  reproductibles (diff), PNG IDAT, contexte
  grammatical, Canterbury.

- 2026-12-28 v5.8 : PNG deballe (precomp/preflate/
  precomp2 retenus ; ENEC/ZipServ/FMT GPU/appris
  ecartes, Canterbury archive non recuperee).
  Squelette verbatim + flux IDAT decoupe en morceaux
  de chunks et zTXt/iCCP >= 4 Kio reproductibles par
  zlib (Z_FILTERED libpng codes 14-16, PNG seulement),
  solide lzma-6/bz2-9 plus petit, tid 24 ; sortie
  anticipee auto si < 95 %, litteral <= 10 % et bat
  bz2-9 plein (garde scanlines periodiques mesuree :
  candidat 11 021 contre tournoi 3 153) ; ablation
  png_candidate=False = v5.7 exacte, rapide inchange.
  24 corpus : 12 gains, 12 egalites, 0 regression de
  taille ; reels artifact 461 569 -> 240 470, avatars
  1 815 196 -> 1 219 374, crons 345 826 -> 162 675,
  goals 323 645 -> 150 055, icone LibreOffice filtree
  42 203 -> 17 846 ; 7/12 reels non reproductibles =
  egalite + cout recherche, classiques devant nommes,
  periodique +54 % contre zstd-19, adverse litteral
  71,5 s. Compression gagnante 2-12x ablation sur
  reels, plus rapide non demontre. Critique
  independante corrigee et re-mesuree (crash segments,
  ablation hint gzip filtre, zTXt/iCCP >= 4 Kio,
  bz2 jete en max, decodeur crafté) ; test v5.8
  cible vert, CLI cmp OK, suite complete tuee
  ~10 min non re-verifiee. Famille precomp connue,
  nouveaute non demontree. Detail png58_results.md.
  Rien publie, aucun deploiement. Prochaine piste :
  flux non reproductibles (diff preflate), iTXt/fdAT,
  contexte grammatical, Canterbury.

- 2026-12-28 v5.9 : PDF deballe (precomp/preflate
  retenus ; corrections preflate, FOT et codecs
  appris ecartes, Canterbury dossier local vide).
  Squelette verbatim + flux FlateDecode et
  ASCII85+Flate/DCT exactement reproductibles
  (re-encode ASCII85 cadre compris + deflate zlib
  retrouve), solide lzma-6/bz2-9 (bz2 corps
  <= 8 Mio), tid 25 ; sortie anticipee comme PNG,
  pdf_pending garde par bz2 plein (litteral PDF
  > 10 % ecrasait le candidat : _new_pages 34 k
  contre auto 46 851 avant correctif), ablation
  pdf_candidate=False = v5.8 exacte verifiee octet
  pour octet (texte/code/ZIP/PNG/PDF), rapide
  inchange. 20 corpus : 11 gains, 9 egalites,
  0 regression contre ablation ; reels spec
  147 924 -> 119 538 (zstd-19 143 271),
  _new_pages 52 104 -> 34 078, livre v17 ASCII85
  41 271 040 -> 32 932 809 (-1,5 % bz2-9/zstd-3
  mesures, gzip-9/lzma-9e/zstd-19 non mesures,
  41,1 s contre 13,0 s ablation) ; DCT nu =
  egalite, classiques devant nommes. Critique
  independante corrigee et re-mesuree (adverses
  dans les portes, repli endstream apres /Length
  faux, pdf_pending garde, decodeur durci) ; test
  v5.9 cible vert, CLI auto cmp exact, suite
  complete non re-verifiee. Famille precomp connue,
  nouveaute non demontree. Detail
  pdf59_results.md. Rien publie, aucun
  deploiement. Prochaine piste : corrections
  preflate, ASCIIHex, contexte grammatical,
  Canterbury.
- 2026-12-29 v6.0 : en-tetes deflate seuls
  (preflate/precomp retenus ; corrections completes
  mesurees perdantes en oracle, ENEC/FMT/SplitZip/
  appris ecartes, ASCIIHex sans corpus reel 0/41 PDF,
  Canterbury 503). Constat : clash-war.zip reel et
  changelog.gz systeme, non reproductibles a l'octet
  pres, ont les memes tokens qu'une recompression
  zlib 6/9 ; seuls les en-tetes Huffman different.
  Stocke texte clair + en-tetes originaux dans les
  conteneurs v5.7-v5.9 (codes segment 101+), re-emis
  sous en-tetes originaux, verification exacte a la
  compression, budget tokens, ablation
  header_candidate=False = v5.9 exacte verifiee octet
  pour octet, rapide inchange. 23 corpus : 10 gains,
  13 egalites, 0 regression de taille ; reels clash
  313 092 -> 260 806 (classiques ~313 k, 3,27 s
  contre 0,55 s, decompression 0,98 s contre ~0 s),
  changelog 20 256 -> 19 034 ; deps/logo2 tokens
  d'autre implementation = egalite + cout parse,
  gzip-9/zstd-19 devant nommes ; construits gzip/
  Z_FIXED/PDF/PNG/ZIP gains, RLE/Huffman-only
  egalites bornees. Critique independante corrigee
  et re-mesuree (budget tokens, temps decompression
  publies, portes, padding, codes incomplets,
  decodeurs) ; test v6.0 cible vert, CLI cmp exact,
  suite complete non re-verifiee. Famille preflate
  connue, nouveaute non demontree. Detail
  header60_results.md. Rien publie, aucun
  deploiement. Prochaine piste : corrections de
  tokens bornees, ASCIIHex, contexte grammatical,
  Canterbury.
- 2026-12-29 v6.1 : JPEG baseline deballe
  (Lepton/JPEG XL retenus en principe ; modele de
  contexte coefficients, cmx, neuronaux, GIF/WebP
  ecartes, Canterbury absent). Oracle hero reel :
  symboles/amplitudes separes -4,2 %, regroupement
  (composante, position zigzag k) -11,1 %. Squelette
  verbatim + symboles par (composante, k) + amplitudes
  packees, solide lzma-6/bz2-9, tid 26, verification
  exacte ; progressif/arithmetique/12 bits/multi-scan
  rejetes, porte 8 Kio..32 Mio, ablation
  jpeg_candidate=False = v6.0 exacte, rapide inchange.
  20 corpus : reels hero 4 031 592 -> 3 571 821
  (-11,4 %, 17,18 s, decompression 4,62 s, classiques
  ~4,03 Mio), 2 722 751 -> 2 476 033, 378 030 ->
  362 038, 54 086 -> 47 682 ; progressif reel stocke
  789 819 en 0,14 s, gzip-9/zstd-19 devant nommes ;
  construits -3,1 a -11,8 %, optimise -5,7 %, uni 462
  = ablation ; held-out reel 10 JPEG -19,7 %.
  Critique independante corrigee et re-mesuree (fills
  craftes 2 Gio bornes, discriminant periodique uni
  567 -> 462, sortie anticipee bande 0,95-0,99
  hero_378k 8,63 -> 1,37 s, garde JPEG rejete
  progressif 21,6 -> 0,14 s) ; test v6.1 cible vert,
  CLI cmp exact, suite complete non re-verifiee.
  Famille Lepton/precomp connue, nouveaute non
  demontree. Detail jpeg61_results.md. Rien publie,
  aucun deploiement. Prochaine piste : corrections
  tokens bornees, JPEG progressif, contexte
  grammatical, Canterbury.
- 2026-12-29 v6.2 : JPEG progressif deballe
  (Lepton/JPEG XL et T.81 annexe G/jdphuff retenus ;
  VP8L deballe mesure perdant contre bz2-9 sur avatar
  reel, GLB plans perdants, GIF/appris ecartes,
  Canterbury absent). Oracle reels mozjpeg : symboles
  (composante, k) + bits supplementaires separes
  -0,66 a -2,6 %, une perte ; tables par scan deja
  optimisees, gain faible contre baseline -11 %.
  Squelette verbatim + symboles + bits supplementaires
  (amplitudes/signes/corrections/EOBRUN/DC raffinement),
  etat coefficients suivi, solide lzma-6/bz2-9, tid 27,
  verification exacte ; porte 8 Kio..32 Mio, 800 000
  blocs, 64 scans, rendu des gain strict, auto compare
  bz2-9 et zlib-9 pleins, ablation
  jpeg_prog_candidate=False = v6.1 exacte verifiee
  octet pour octet (15 corpus), rapide inchange.
  15 corpus : reels 789 812 -> 784 634 (-0,66 %,
  8,55 s, decompression 3,24 s, bat gzip-9/zstd-19),
  528 164 -> 514 230 (-2,64 %), 487 569 -> 484 952
  par option zlib-9 (candidat 487 231 perdait contre
  gzip-9 nomme), pepperoni/four candidat rejete auto
  zlib-9 ; construits Pillow rejetes sauf restart
  155 176 -> 142 078 (-8,44 %, artefact RST/paddings
  nomme) ; held-out reel 5 progressifs -2,55 % agrege,
  gzip-9 devant 3/5. Critique independante corrigee et
  re-mesuree (amplification EOBRUN craftee ~200 s ->
  etat coefficients creux + budget visites, parametres
  baseline/progressif decouples, option zlib-9 garde,
  inspect tid 27, expansion solide bornee) ; test v6.2
  cible vert, CLI cmp exact, suite complete non
  re-verifiee. Famille Lepton/precomp connue,
  nouveaute non demontree. Detail jpeg62_results.md.
  Rien publie, aucun deploiement. Prochaine piste :
  corrections tokens bornees, contexte grammatical,
  Canterbury.
- 2026-12-29 v6.3 : index de lignes repetees, indexation
  demandee par Eri (FM-index/r-index/suffixient explores
  puis ecartes, trop lents en Python pur ; preflate piste
  suivante). Dictionnaire trie des lignes repetees >= 2
  fois et >= 9 octets + lignes uniques en ordre + flux de
  jetons varint (0 = litterale, sinon id+1), solide bz2-9
  puis lzma-6 si gain net/dictionnaire gros/repetitions
  dominantes, tid 28 ; portes 64 Kio..64 Mio, >= 1000
  lignes, <= 2 M lignes, saved >= 1 %, rendu seulement
  s'il bat le meilleur candidat, ablation
  index_candidate=False = v6.2 exacte octet pour octet
  (16 corpus), rapide inchange. 16 corpus : 7 gains, 9
  egalites, 0 regression de taille ; Silesia entiers
  dickens 10 192 446 -> 2 769 776 (ablation 2 799 545,
  bat bz2-9/zstd-19/lzma-6/gzip-9 mesures, lzma-9e
  2 831 212 derriere), reymont -> 1 240 216 (ablation
  1 246 254), nci 33 553 445 -> 1 470 044 (ablation
  1 812 758, -18,9 %, zstd-19 1 688 914) ; xml/mr
  egalites, bz2-9 devant de 24/25 octets nommes ;
  construits logs/code/texte/CRLF/sans-nl gains, lignes
  courtes auto 694 contre zstd-19 54 (preeexistant).
  Temps auto > ablation (nci 22,88 s contre 9,63) : plus
  petit, pas plus rapide, zstd-3 beaucoup plus rapide en
  pur. Critique independante corrigee et re-mesuree
  (branche incompressible sans index, borne solide
  contournable, millions de lignes courtes 13,41 s/~1 Gio
  -> borne 2 M lignes) ; samba/webster/stdlib hors
  benchmark : egalites, temps paye-rejete (+72 % samba),
  aucun gain held-out reel, calibration en echantillon
  nommee. Test v6.3 cible vert, CLI cmp exact, suite
  complete non re-verifiee. Famille dedup/dictionnaire
  connue, nouveaute non demontree. Detail
  index63_results.md. Aucun deploiement MoodSync.
  Prochaine piste : corrections tokens bornees
  (preflate-lite), contexte grammatical, Canterbury.
- 2026-12-30 v6.4 : lignes courtes repetees 2-8 octets
  dans l'index tid 28, repli mesure apres oracle
  corrections de tokens bornees (preflate-lite) negatif
  sur les seuls payloads deflate parsables <= budget
  tokens contre prediction zlib niveaux 1-9 memLevel
  8/9 strategie 0 (+FILTERED PNG), un flush final :
  tokens deja identiques (diffs=0, couverts v6.0) ou
  comptes differents (deps ecart min 28, logo2 1023,
  ubuntu-logo 9/56), aucun cas a compte egal ; gros
  payloads reels parse-none/budget NON mesures (silesia
  dickens/mr/nci/reymont/mozilla/webster...), pas
  negatifs. Courtes freq >= 8, selection au delta exact
  de corps a l'id reel >= 32 octets (decalage des
  longues aux seuils varint inclus, somme = economie
  exacte ; corrige apres critique independante : ancien
  varint maximal rejetait b' \n' x8 307 de nci, et
  \r\n x34 612 de dickens n'etait PAS exclu, net
  +34 610 admis, protege par la comparaison des
  variantes), variante courte construite seulement si
  economie exacte >= 2 048 octets, corps v6.3 toujours
  compare, plus petit solide gagne, jamais pire en
  taille ; petit dictionnaire admis si courtes >= 30 %
  economises ; ablation short_index_candidate=False =
  v6.3 exacte octet pour octet (22 corpus), rapide
  inchange. 22 corpus : 2 gains reels en echantillon
  (nci, reymont) + 4 gains construits perdant contre
  bz2-9 (zstd-19 devant sur 3/4), 16 egalites dont sao
  held-out, 0 regression ; Silesia nci -> 1 458 496
  (ablation 1 470 044, -11 548, 2 120 recuperes apres
  critique ; bat bz2-9/lzma-6/zstd-19/gzip-9 mesures,
  lzma-9e non mesure), reymont -> 1 238 765 (ablation
  1 240 216, lzma-9e mesure 1 315 592 derriere) ;
  dickens egalite 2 769 776, xml/mr/n3.py/changelog
  egalites bz2-9 devant de 22-25 octets, sao held-out
  egalite 4 415 097 (lzma-6 devant de 25, aucun gain
  held-out reel) ; construits courtes 330 000 -> 92
  (ablation 694, bz2-9 74 et zstd-19 54 devant), mixte
  17 066 -> 11 066 (bz2-9 10 908 devant), CRLF court
  402 -> 84, 2 octets 204 -> 83. Temps plus lent (nci
  33,08 s contre 23,08, dickens/xml paye-rejete ; bruit
  +-5 %, borne adverse critique +86 % candidat/+49 %
  auto sur construits adverses, limite assumee) : plus
  petit, pas plus rapide, zstd-3 beaucoup plus rapide
  en pur. Calibration en echantillon nommee, lignes
  1 octet exclues, malleabilite decodeur residuelle
  nommee, checkpoint benchmark avec hash de code, test
  v6.4 cible vert, CLI cmp exact sur reymont, suite
  complete non re-verifiee. Famille dedup/dictionnaire
  connue, nouveaute non demontree. Detail
  short64_results.md. Aucun deploiement MoodSync, rien
  publie. Prochaine piste : contexte grammatical,
  corrections preflate a alignement, Canterbury.
- 2026-12-30 v6.5 : contexte sur le flux de jetons de
  l'index tid 28, ordre du dictionnaire par paliers de
  frequence (bit_length//2 decroissant, trie dans
  chaque palier ; frequency-ordered tokenization/MTF
  retenus, PAQ/cmix/neuronal trop lents, Re-Pair/
  Sequitur et preflate a alignement ecartes comme
  chantiers distincts, Canterbury 503 verifie absent).
  Oracles avant implementation (ctx65_oracle.txt,
  ctx65_oracle2.txt, Silesia entiers + construits) :
  delta zigzag perd partout sur reels, MTF exact mixte
  a negatif et 84,2 s de construction sur nci, cache
  recence 16 mixte, frequence pure derriere paliers ;
  paliers gagnent nci (lzma-6 corps long+court
  1 458 472 -> 1 451 536), dickens/reymont en bz2-9,
  perdent xml/mr (bases oracle melangees : dickens
  long seul, autres long+court ; cache-16 dickens
  -162/+717 corrige). Variante de corps supplementaire
  (plus grand dictionnaire seulement) si economie
  exacte de jetons varint >= 8 192 octets
  (declenchent en auto : nci 649 945, xml 16 943,
  reymont 8 637, samba 181 036 paye-rejete egalite
  + construit biaise ; mr 18 577 oracle jamais
  construit en auto, candidat index rejete en amont
  saved_total 80 407 < seuil 1 % 99 705 ; sao
  dictionnaire vide, egalite triviale, seul samba
  vrai held-out des paliers ; dickens economie 858
  long+court sous la porte, 883 = long seul, gain
  renonce par la porte = 0, ~387 octets = cout du
  choix plus grand dictionnaire seulement),
  corps v6.4 toujours compares d'abord, plus petit
  solide gagne, jamais pire en taille au niveau
  candidat par construction (auto non prouve par
  construction, sorties anticipees/seuils ; 0
  regression mesuree) ; decodeur
  inchange ; ablation ctx_index_candidate=False =
  v6.4 exacte octet pour octet (24 corpus), rapide
  inchange. 24 corpus : 3 gains (2 reels en
  echantillon + 1 construit), 21 egalites dont samba
  held-out (seul vrai held-out des paliers) et sao
  (egalite triviale, dictionnaire vide), 0
  regression ; Silesia nci ->
  1 451 560 (ablation 1 458 496, -6 936 ; bat
  bz2-9/lzma-6/zstd-19/gzip-9 mesures, lzma-9e non
  mesure), reymont -> 1 238 696 (ablation 1 238 765,
  -69, lzma-9e mesure 1 315 592 derriere) ; dickens
  egalite 2 769 776, xml/mr/sao/samba/n3.py/changelog
  egalites bz2-9 ou lzma-6 devant de 22-25 octets,
  samba held-out egalite 3 787 425 (aucun gain
  held-out reel) ; construit biaise en frequence
  5 759 820 -> 107 068 (ablation 110 780, bat bz2-9
  118 252 ; meme graine 65 test/benchmark, rien
  d'independant prouve) ; courtes/CRLF/2 octets/
  mixte inchanges, bz2-9/zstd-19 devant nommes ;
  constr_courtes_uniques lzma-6 57 848 devant
  57 870 nomme, un classique devant sur 13/24 ;
  reel_n3py non gele (n3.py courant). Temps plus lent (nci
  42,75 s contre 33,31, samba paye-rejete 49,23
  contre 38,86 egalite, xml paye-rejete ; bruit
  +-5 % ; candidat xml +48 %) : plus petit, pas
  plus rapide, zstd-3 beaucoup plus rapide en pur
  (temps des classiques non mesures cette passe,
  tailles seulement). Calibration en echantillon
  nommee (porte 8 192 : reymont 8 637, 445
  au-dessus, gain -69 = 0,0056 % pour +17 % de
  temps, porte 16 384 le perdrait et garderait xml
  paye-rejete ; porte absolue ne borne pas le
  temps, samba +10,37 s egalite ; memoire adverse
  +12,2 Mio, pic ~15x fichier surtout preexistant ;
  malleabilite decodeur preexistante v6.3/v6.4
  renommee), checkpoint benchmark avec hash de
  code pre-critique (commentaires corriges apres
  critique, hash actuel different, ablation/
  roundtrip cibles re-verifies, tailles inchangees),
  test v6.5 cible vert, CLI cmp exact sur reymont,
  suite complete non re-verifiee. Familles
  connues, nouveaute non demontree. Detail
  ctx65_results.md. Aucun deploiement MoodSync, rien
  publie. Prochaine piste : solides separes
  dict/lit/tok, grammaire sur jetons, corrections
  preflate a alignement, Canterbury.

## v6.6 — solides séparés dict/lit/tok (30 décembre 2026)

- 2026-12-30 v6.6 : solides separes dict/lit/tok sur
  le meilleur corps index tid 28 (3 blocs meme codec,
  plus petit gagne, decodeur inchange compatible v6.5 ;
  separation de flux zstd/blaris retenue, FSE/grammaire
  jetons/preflate ecartes, Canterbury absent). Ablation
  split_index_candidate=False = v6.5 exacte (24 corpus),
  rapide inchange. 3 gains reels mais EN ECHANTILLON de
  calibration (oracle v6.5 avait mesure ces corpus,
  technique choisie pour eux ; aucun gain held-out,
  sao/samba n'exercent pas le split, ooffice/osdb
  held-out egalites exactes apres critique) : dickens
  2 769 776 -> 2 768 304 (-0,053 %), reymont ->
  1 237 071 (-0,131 %, bat lzma-9e mesure), nci ->
  1 449 666 (-0,130 %) ; 21 inchanges (split essaye/
  rejete non journalise, mr bloque porte 1 %, xml non
  teste en auto), 0 regression empirique (jamais pire
  prouve au niveau candidat seulement) ; classique
  devant sur 13/24 dont quasi-egalites 24-25 octets,
  lzma-9e non mesure dickens/nci. Temps +14 a +21 %
  compression sur les gagnants, decompression egale,
  bruit >= 4 %, zstd-3 beaucoup plus rapide en pur :
  plus petit, pas plus rapide. Critique independante
  integree au rapport, test v6.6 cible vert, suite
  complete non re-verifiee. Famille classique,
  nouveaute non demontree. Detail split66_results.md.
  Aucun deploiement MoodSync. Prochaine piste : split
  sous plafond proche + journalisation, grammaire sur
  jetons, corrections preflate, Canterbury.

## v6.7 — codec par partie du split index (30 décembre 2026 soir)

- 2026-12-30 v6.7 : codec par partie du split index
  v6.6 (dict/jetons <= 4 Mio dans l'autre codec
  bz2-9/lzma-6, litterales seulement en bz2 alterne
  <= 16 Mio, tid 29 si mixte, split essaye sous
  plafond proche <= 2 % ; oracles Re-Pair/bitmap
  perdants en solide ecartes, front-coding dict note,
  Canterbury inaccessible, site annonce retablissement
  5 janvier 2027). Ablation
  partcodec_index_candidate=False = v6.6 exacte
  (27 corpus), rapide inchange. 4 gains, 23 egalites,
  0 regression : nci 1 449 666 -> 1 442 251
  (-0,51 %, litterales bz2), reymont -> 1 236 180
  (-891, bat lzma-9e mesure), dickens -4, construit
  biaise -187 ; gains reels en echantillon de
  calibration, aucun gain held-out (sao/samba/ooffice/
  osdb/x-ray egalites, x-ray +5,7 s paye-rejete,
  xml +1,0 s toujours derriere bz2-9 de 24 octets) ;
  classique devant sur 16/27, lzma-9e non mesure gros
  Silesia sauf reymont. Temps plus lent (nci 53,7 s
  contre 51,3, decompression 1,12 contre 0,86),
  zstd-3 beaucoup plus rapide en pur : plus petit,
  pas plus rapide. Critique independante corrigee
  (decodeur tid 29 durci, blob emis relu, tailles
  re-verifiees), test v6.7 cible ecrit, suite complete
  non re-verifiee. Famille classique, nouveaute non
  demontree. Detail partcodec67_results.md. Aucun
  deploiement MoodSync, rien publie GitHub.
  Prochaine piste : front-coding dictionnaire,
  journalisation split, preflate, Canterbury 5/1.
- 2026-12-31 v6.8 : dictionnaire index front-code
  (prefixe commun varint + suffixe, partie dict du
  split, dict >= 256 Kio, economie brute >= 15 %,
  bz2-9/lzma-6 bornes, tid 30/31 ; oracles flux
  separes/back/front+back/trie+front perdants ou
  derriere sur nci). Ablation front=False = v6.7
  exacte (28 corpus). 2 gains (nci 1 405 023,
  -37 228, bat lzma-9e mesure 1 449 272 ; construit
  biaise -32 441), 26 egalites dont held-out
  sao/ooffice/osdb/x-ray, 0 regression, aucun gain
  held-out, classique devant 16/28, plus lent
  (samba paye-rejete +1,8 s apres porte estimation).
  Critique corrigee (litterales vides, fenetre
  plafond 10 %, bornes temps, decodeur durci).
  Detail front68_results.md. Aucun deploiement.
- 2026-12-31 v6.9 : porte dictionnaire front
  128 Kio au lieu de 256 Kio (pivot oracle69 : front
  sur variante ctx non gagnante sans gain nulle part
  sur reels nci/reymont/dickens/xml/samba/mozilla/
  webster -- ctx deja corps gagnant quand le front
  aide, sinon front perdant en solide ou ctx non
  construit ; FSST+/front-coding retenus, OptFSST
  ecarte, Canterbury annonce 5 janvier 2027).
  Ablation front128=False = v6.8 exacte (30 corpus),
  aucun nouveau tid, rapide inchange. 1 gain
  construit biaise seulement (biaise_freq -757,
  dict 177060), 29 egalites, 0 regression, aucun
  gain reel ni held-out : mozilla 13503625 egalite
  (lzma-6 devant de 25), webster 8644739 egalite
  (lzma-6 devant de 15891), mozilla/webster =
  calibration v6.9 (oracle informe le pivot, critique
  integree), classique devant 18/30, xml paye-rejete,
  temps 1 passe bruit fort, plus petit pas plus
  rapide. Test v6.9 cible vert, CLI cmp reymont,
  suite complete non re-verifiee, nouveaute non
  demontree. Detail ctxfront69_results.md. Aucun
  deploiement, rien publie. Prochaine piste : vrai
  held-out dict 128-256 Kio, preflate, Canterbury.
- 2026-12-31 v7.0 : litterales index >16 Mio en
  lzma-6 si corps gagnant bz2-9 et candidat a +-2 %
  du plafond (oracle70 webster lit -14 318, echantillon
  stratifie trompeur 1,107 ecarte ; FSST+/preflate
  retenus, OptFSST/PAQ ecartes, Canterbury 5 jan 2027).
  Ablation litlzma=False = v6.9 exacte (30 corpus),
  aucun nouveau tid, rapide inchange. 1 gain
  calibration seulement (webster 8644739 -> 8641017,
  -3722, bat bz2-9, lzma-6 plein devant de 12169,
  temps 76,5 s contre 32,5), 29 egalites, 0 regression,
  aucun held-out (seul declenchement des 30 corpus),
  classique devant 18/30. Critique corrigee : bug
  tout-lzma indecodable (wrap codecs[0], relecture
  tid 28, test regression), cout paye-rejete nomme.
  Detail litlzma70_results.md. Aucun deploiement,
  rien publie. Prochaine piste : held-out lit>16 Mio,
  filtres lc/lp, preflate, Canterbury.
- 2026-12-31 v7.1 : reglage lzma lc4/lp0/pb0 sur
  solides lzma-6 deja payes si corps >= 256 Kio et
  >= 90 % imprimable (upgrade/surf/litterales index
  split ; oracle71 Silesia entiers gains texte,
  catastrophes binaires exclues, echantillon non
  predictif ; FSST+/preflate retenus, OptFSST/PAQ
  ecartes, Canterbury 5 jan 2027). Ablation
  litctx=False = v7.0 exacte (30 corpus), aucun
  nouveau tid/codec, rapide inchange. 3 gains, 26
  egalites, 1 regression, net -17280 : samba
  3787425 -> 3779821 (bat lzma-6 plein), webster
  -> 8631553 (lzma-6 plein devant de 2705),
  courtes_uniques construit -252, lignes_uniques
  construit +40. Held-out reel stdlib Python
  4669101 -> 889220 contre ablation 891288.
  Critique integree : samba/webster calibration
  oracle, remplacement sans filet (largeur fixe
  +8,8 % du solide, regression non bornee), seuil
  90 % calibre, francais UTF-8 accentue exclu,
  sites non couverts nommes, classique mesure
  devant au moins 16/30 (lzma-9e non mesure gros
  Silesia), temps 1 passe aucun claim vitesse.
  Detail litctx71_results.md. Aucun deploiement.
  Prochaine piste : separer lc/pb, porte UTF-8,
  preflate, Canterbury.
- 2027-01-01 v7.2 REJETE : reglage lc4/pb0 etendu
  aux sites index (corps non-split, front-code,
  dictionnaire split ; oracle72 separation lc/pb,
  lc4/pb2 non-texte renonce : sao +5388, .so reel
  +4900, echantillon non predictif ; porte UTF-8
  sure mais sans gain N3 mesure). Candidat force
  30 corpus : 0 gain, 29 egalites, 1 regression
  construite +152, ablation = v7.1 exacte, aucun
  nouveau tid/codec. Critique integree : defaut
  passe a False (livre = v7.1), code garde pour
  reproduire, labels heldout herites faux,
  classique mesure devant 16/30, temps bruit.
  Detail litctx72_results.md. Aucun deploiement.
  Prochaine piste : porte UTF-8 documentee,
  comparaison solides bornee, preflate, Canterbury
  5 jan 2027.
- 2027-01-01 v7.3 REJETE en defaut : comparaison
  bornee des deux solides lzma-6 (choix v7.1 contre
  lc4/lp0/pb2, plus petit gagne au niveau solide,
  256 Kio..16 Mio, sites litctx ; FSST+/OptFSST en
  veille, PAQ/contexte-mixing ecartes trop lents,
  Canterbury 5 jan 2027). Candidat force 30 corpus :
  1 gain ooffice 2426841 -> 2418225 (-8616, gain
  oracle72 exact = calibration, labels heldout faux,
  capture 1/~9 gains oracle), 29 egalites, 0
  regression, ablation = v7.1 exacte, aucun nouveau
  tid/codec, rapide inchange. Temps 341,0 s contre
  302,6 (+12,7 %, osdb +73 % a zero gain). Critique
  tres dure integree : defaut False (livre = v7.1),
  jamais-pire au niveau solide seulement, classique
  mesure devant 15/30 (plancher, lzma lc4/pb2 pur
  25 octets devant N3 sur ooffice), test v7.3 vert,
  suite complete non re-verifiee. Detail
  twosolid73_results.md. Aucun deploiement, rien
  publie. Prochaine piste : twosolid max-only avec
  porte plafond, preflate, Canterbury 5 jan 2027.
- 2027-01-01 v7.4 : porte colonnes par pente
  (oracle UTF-8 negatif vrai francais 98,7 %
  imprimable ; pivot test v5.1 rouge records auto
  12111 contre 102 mode 11, veto fenetres 4 Kio).
  Pente 4/16 Kio si meilleur < 2 %, ablation False
  = v7.3 exacte 32 corpus, 1 gain construit records
  12111 -> 102, 31 egalites, 0 regression, classique
  devant 16/32, temps +38,8 s (mode 11 plein
  records), cout nul hors regime. Critique integree
  (sortie anticipee routee, memoisation, plancher
  512, estimateur x52 nomme), aucun gain reel,
  nouveaute non demontree. Detail
  slope74_results.md. Rien publie/deployer.
- 2027-01-01 v7.5 : budget tokens header-only
  deflate releve 1M -> 4M si payload >= 1 Mio
  (oracle 26 flux reels : 21 header-only, plafond 1M
  bloquait mr/ooffice/osdb/reymont et index.html
  Joyfun 3,13M tokens, ZIP stocke ; preflate retenu
  famille, neuronal/PAQ ecartes, Canterbury 5 jan
  2027). Ablation False = v7.4 exacte (36 corpus),
  aucun nouveau tid/codec, decodeur inchange.
  3 gains conteneurs reels (calibration oracle, 32
  corpus bruts inertes) : ZIP Joyfun 3020465 ->
  2523929 (ablation stockee, classiques ~3,02M),
  gzip-9 reymont 1820826 -> 1319470, silesia.zip
  68182744 -> 56256957 (ablation 59193145, -5,0 %,
  classiques mesures ~68M, zstd-19/lzma-9e non
  mesures a cette taille), 33 egalites, 0 regression,
  classique mesure devant 16/36. Temps comp x2-8,
  decomp 7-54 s sur gros header-only, aucun claim
  vitesse. Critique tres dure integree : comparaison
  prediction en flux (abandon 1er ecart, 1 liste
  tokens), budget global 24M tokens/fichier,
  negatifs/held-out re-mesures (PNG hero egalite
  +2,8 s, ZIP Info-ZIP dickens gain, ZIP/PDF reels
  egalites), tailles identiques apres correctifs,
  test v7.5, suite complete non re-verifiee.
  Detail header75_results.md. Aucun deploiement,
  nouveaute non demontree. Prochaine piste :
  corrections tokens bornees (samba), parse deflate
  rapide, contexte grammatical, Canterbury.
- 2027-01-02 v7.6 : corrections de tokens bornees
  (codes segment 201+, premier ecart >= 8192 tokens,
  segments <= 2048, tokens reels <= 16384, blob <=
  min(256 Kio, payload/4), re-emission exacte verifiee)
  + parse deflate rapide table 10 bits cachee (critique
  tres dure integree : premier oracle samba bugue --
  2,13M tokens divergents annonces, reels 6 segments/
  6 tokens contre 24 predits, blob 58 o ; cache tables
  apres regression petits blocs 1,27x ; sao/x-ray
  exacts niveau 6 ; preflate famille, neuronal ecarte,
  Canterbury 5 jan 2027). Ablations separees :
  corr=False = header-only v7.5, double False = v7.5
  exacte en compression (8/9 corpus octet pour octet,
  silesia taille v7.5 reproduite), decompression
  toujours rapide. 9 corpus : 1 gain reel silesia.zip
  56256957 -> 54726741 (-1530216, -2,72 %, samba
  deballe ; classiques mesures ~68M, zstd-19/lzma-9e
  non mesures), 8 egalites dont PNG hero stocke,
  classique devant sur 3 controles (bz2-9 de 21-22 o).
  Parse x3,25-4,51 (min de 3), petits blocs x19 ;
  comp silesia 204,5 s contre 179,7, decomp 35,4
  contre 27,6 (samba deballe), temps 1 passe bruit
  nomme, aucun claim vitesse vs zstd. Test v7.6 vert,
  suite complete non re-verifiee, nouveaute non
  demontree. Detail corr76_results.md. Aucun
  deploiement. Prochaine piste : reencode rapide,
  contexte grammatical, Canterbury.
