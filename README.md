# N3 — compression sans perte (v4.4 front-coding de lignes, 26 décembre 2026)

**Ambition** : découvrir une manière plus intelligente de représenter les données
pour qu'elles prennent moins de place, sans perdre la moindre information.
**État honnête** : ce prototype assemble des techniques **déjà connues**
(BWT, grammaire/BPE, skipgrammes Colibri, transposition, relations
prédictives entre blocs et entre colonnes, codage arithmétique).
Il ne démontre **pas** que N3 est une invention nouvelle. La recherche continue
en arrière-plan ; publication GitHub seulement quand Eri le décidera, une fois
le travail jugé terminé — pas maintenant.

- Langage : Python 3, aucune dépendance obligatoire (numpy utilisé s'il est
  présent pour le suffix array, repli Python pur sinon), ordinateur ordinaire.
- Fichiers : `n3.py` (codec + CLI), `benchmark.py`, `ablation.py`, `test_n3.py`,
  `results.md` / `results.json`, `ablation.md` / `ablation.json`,
  `relation_benchmark.py`, `relation_results.md` / `.json` (v1.0),
  `align_benchmark.py`, `align_results.md` / `.json` (v1.2),
  `global_benchmark.py`, `global_results.md` / `.json` (v1.3),
  `unwrap_benchmark.py`, `unwrap_results.md` / `.json` (v1.4),
  `recognizer_benchmark.py`, `recognizer_results.md` / `.json` (v1.5),
  `surf_benchmark.py`, `surf_results.md` / `.json` (v1.6),
  `alp_benchmark.py`, `alp_results.md` / `.json` (v1.7),
  `csv_benchmark.py`, `csv_results.md` / `.json` (v1.8),
  `json_benchmark.py`, `json_results.md` / `.json` (v1.9),
  `jsonkey_benchmark.py`, `jsonkey_results.md` / `.json` (v2.0),
  `exp_benchmark.py`, `exp_results.md` / `.json` (v2.1),
  `sparse_benchmark.py`, `sparse_results.md` / `.json` (v2.2),
  `typed_benchmark.py`, `typed_results.md` / `.json` (v2.3),
  `hex_benchmark.py`, `hex_results.md` / `.json` (v2.4),
  `ipv6_benchmark.py`, `ipv6_results.md` / `.json` (v2.5),
  `probe_benchmark.py`, `probe_results.md` / `.json` (v2.6),
  `bcj_benchmark.py`, `bcj_results.md` / `.json` (v2.7),
  `apache_benchmark.py`, `apache_results.md` / `.json` (v2.8),
  `mac_benchmark.py`, `mac_results.md` / `.json` (v2.9),
  `jwt_benchmark.py`, `jwt_results.md` / `.json` (v3.0),
  `image_benchmark.py`, `image_results.md` / `.json` (v3.1),
  `audio_benchmark.py`, `audio_results.md` / `.json` (v3.2),
  `jsonstr_benchmark.py`, `jsonstr_results.md` / `.json` (v3.3),
  `jsonboth_benchmark.py`, `jsonboth_results.md` / `.json` (v3.4),
  `csvboth_benchmark.py`, `csvboth_results.md` / `.json` (v3.5),
  `kvboth_benchmark.py`, `kvboth_results.md` / `.json` (v3.6),
  `ctxval_benchmark.py`, `ctxval_results.md` / `.json` (v3.7),
  `jsonbool_benchmark.py`, `jsonbool_results.md` / `.json` (v3.8),
  `kvspace_benchmark.py`, `kvspace_results.md` / `.json` (v3.9),
  `arbitrate_benchmark.py`, `arbitrate_results.md` / `.json` (v4.0),
  `arbitrate_csv_benchmark.py`, `arbitrate_csv_results.md` / `.json` (v4.1),
  `csvpipe_benchmark.py`, `csvpipe_results.md` / `.json` (v4.2),
  `date_benchmark.py`, `date_results.md` / `.json` (v4.3),
  `front_benchmark.py`, `front_results.md` / `.json` (v4.4),
  `independent_benchmark.py`, `independent_results.md` / `.json`
  (contrôle indépendant fichiers réels système),
  `corpus/` (corpus gelés, voir `corpus/LISEZMOI.md`),
  `results_v06.*` / `results_v07.*` / `results_v08.*` (runs de référence).
- Usage : `python3 n3.py compress entrée sortie.n3` (moteur rapide par
  défaut ; `... sortie.n3 max` = recherche relations) puis
  `python3 n3.py decompress sortie.n3 retour` (vérifié par `cmp`).
  En ligne : https://moodsync.alwaysdata.net/N3/ (moteur hors web).
- Les fichiers v0.1 à v0.9 restent décompressibles (fixtures
  v0.2/v0.3/v0.4/v0.5/v0.6/v0.7/v0.9 dans les tests). `n3.inspect(blob)` décompose la
  taille totale : en-tête de fichier, octets de dictionnaire, reste du payload.

## Modes (le compresseur sonde puis garde le plus petit)

| Mode | Idée |
|---|---|
| 0 stocké | données telles quelles (aléatoire détecté par sonde, instantané) |
| 1 BWT | Burrows-Wheeler (sentinelle) + MTF + RLE + arithmétique adaptatif rapide ; variante contexte = classe du symbole précédent, gardée si plus petite |
| 2 grammaire-mots | classes de mots façon **Colibri** + fusion de paires (BPE/Re-Pair) |
| 3 grammaire-octets | même fusion sur les octets bruts |
| 4 mots+skip | mode 2 + **skipgrammes** A ? B (un trou), trou codé dans le contexte du motif |
| 5 octets+skip | mode 3 + skipgrammes |
| 6 stride+BWT | transposition par colonnes (enregistrements de taille fixe détectés par sonde) puis BWT |
| 7 GRAMMAR_SELECTIVE | dictionnaire sélectif v0.4 : seuls les mots au gain marginal estimé positif entrent au dictionnaire, les autres vont dans un flux littéral BWT séparé via un symbole d'échappement |
| 8 fusions élaguées | v0.5 : fusions choisies au gain marginal mesuré (delta entropique exact - coût dictionnaire + bonus de raccourcissement), candidates au gain <= 0 éliminées, gains recalculés après chaque fusion ; mots/octets x bonus 0/1, plus petit total gardé |
| 9 combiné | v0.6 : mode 8 + dictionnaire sélectif construit avec les fusions au gain (sélectif+gain), toutes constructions comparées, plus petit total réel gardé ; aucune technique nouvelle, intégration du meilleur résultat v0.5 |
| 10 relations | v0.7 : chaque bloc prédit depuis un bloc antérieur, voisin ou éloigné, par identité / +constante / XOR constante / affine a*x+b mod 256, ou règle interne (suite arithmétique, delta) ; résidu + descripteurs en BWT ; candidats éloignés par signatures normalisées exactes et partielles (tronquées 8 octets) ; v1.2 alignement libre : références décalées/inversées par index glissant de fenêtres normalisées de 8 octets |
| 12 rapide spécialisé | v1.1 adaptatif, v1.2 zstd serveur, v1.4 texte encodé, **v1.5 reconnaisseur (priorité d'Eri)** : empreinte de 8 Kio répartie en 4 fenêtres (entropie + résidus petits à décalage 1..32 + sondes de répétition longue + lignes-gabarits) -> **une seule voie** décidée (image/audio/colonnes/texte/logs/incompressible stocké), une transformée, un noyau par règle ; plus de tournoi de transformées/noyaux compressés sur échantillon (ancien comportement gardé en variante `trial` pour ablation). v1.6 surf par segments, v1.7 flottants décimaux ALP (entier caché x10^e reconnu sur échantillon, exceptions stockées), v1.8 CSV décimal (squelette littéral + colonnes d'entiers x10^-e en plans, ablation no_csv = v1.7), v1.9 JSON décimal (squelette littéral + entiers x10^-e regroupés par décimales en plans, chaînes jamais touchées, ablation no_json = v1.8), v2.0 regroupement JSON par clé/position (contexte de squelette + décimales, ablation no_jsonkey = v1.9), v2.1 exposant flottant séparé BF16/FP16/FP32 (reconnaissance par entropie d'exposant, Huffman seul, ablation no_exp = v2.0), v2.2 tableau creux (bitmap packé + valeurs non nulles, deux flux Huffman, ablation no_sparse = v2.1), v2.3 flux latéraux typés logs (UUID/horodatages ISO/IPv4 en squelette + flux, ablation no_typed = v2.2), v2.4 identifiants hexadécimaux nus 16/24/32/40/64 en flux typés (ablation no_hex = v2.3), v2.5 IPv6 canonique RFC 5952 en flux typés (majuscules, mappé ::ffff:a.b.c.d, embarqué générique NAT64, ablation no_ipv6 = v2.4), v2.6 probe réparti de noyau 4x4 Kio à marges asymétriques (piste d'Eri, Anwar AJIUE 2026 ; ablation no_probe = v2.5), v2.7 filtre BCJ x86 ELF décidé par probe 8x8 Kio (ablation no_bcj = v2.6), v2.8 horodatages Apache/syslog typés (no_apache = v2.7), v2.9 MAC EUI-48 typées (no_mac = v2.8), v3.0 JWT compacts typés segments décodés (no_jwt = v2.9), v3.1 probe de filtre image par blocs de lignes (no_imgprobe = v3.0), v3.2 probe d'ordre audio delta 1/2 (no_audioprobe = v3.1), v3.3 dictionnaire de chaînes JSON par clé tid 17 (no_jsonstr = v3.2), v3.4 JSON chaînes+nombres tid 18 (no_jsonboth = v3.3), v3.5 CSV colonnaire tid 19 (no_csvboth = v3.4), v3.6 clé=valeur tid 20 (no_kvboth = v3.5), v3.7 valeurs YAML/XML tid 21 (no_ctxval = v3.6), v3.8 booléens/null JSON (no_jsonbool = v3.7), v3.9 espaces TOML (no_kvspace = v3.8), v4.0 arbitrage JSON par proxy, v4.1 arbitrage CSV (no_arbitrate = v3.9), v4.2 tableaux pipe (no_csvpipe = v4.1), v4.3 dates/heures seules typées ISO/FR/HH:MM:SS (no_date = v4.2), v4.4 front-coding de lignes tid 22 + arbitrage noyau réel (no_front = v4.3). `effort="fast"`, défaut web et CLI. Chiffres : `recognizer_results.md`, `surf_results.md`, `alp_results.md`, `csv_results.md`, `json_results.md`, `jsonkey_results.md`, `exp_results.md`, `sparse_results.md`, `typed_results.md`, `hex_results.md`, `ipv6_results.md`, `probe_results.md`, `bcj_results.md`, `apache_results.md`, `mac_results.md`, `jwt_results.md`, `image_results.md`, `audio_results.md`, `jsonstr_results.md`, `jsonboth_results.md`, `csvboth_results.md`, `kvboth_results.md`, `ctxval_results.md`, `jsonbool_results.md`, `kvspace_results.md`, `arbitrate_results.md`, `arbitrate_csv_results.md`, `csvpipe_results.md`, `independent_results.md`, `front_results.md` |
| 11 colonnes | v0.8 + v0.9 + v1.0 : fichier vu comme enregistrements de stride S ; chaque colonne prédite par une colonne antérieure (+constante / XOR / affine a*x+b), par **deux colonnes antérieures** (v0.9 : somme / différence / XOR / combinaison p*y+q*z+c, types 6-9), par **trois colonnes antérieures** (v1.0 : somme signée type C=A+B-D / XOR / combinaison p*y+q*z+r*w+c, types 10-13) ou par sa progression verticale (delta constant / affine sur valeur précédente) ; prédicteur choisi sur échantillon, seuil d'acceptation 0,7, résidus + descripteurs en BWT ; sonde de signatures de colonnes en auto |

**Reconnaisseur spécialisé (v1.5, priorité d'Eri, la seule technique
ajoutée)** : faire de N3 un compresseur spécialisé extrêmement rapide
qui reconnaît automatiquement les structures intéressantes, plutôt
qu'un moteur qui essaie des dizaines de transformations coûteuses.
Avant : jusqu'à 9 transformées candidates + plusieurs noyaux, chacun
compressé sur 64 Kio du **début** du fichier. Découverte qui motive le
changement : sur un binaire système réel (500 000 o), ce tournoi
choisissait transposé+delta et donnait **424 474**, contre 238 020 sans
transformée — le début du fichier trompait la sonde. Maintenant :
empreinte de 8 Kio en 4 fenêtres réparties sur tout le fichier,
entropie d'ordre 0, taux de résidus petits à décalage (autocorrélation,
décalages 1..32, exigé >= 0,32 et >= 1,8x la médiane : un exécutable
est à ~0,30 partout, ratio ~1,1, donc pas de transformée), sondes de
répétition longue distance (24 sondes de 16 octets par find() en C,
répétées à > 32 Kio), lignes-gabarits (logs : 89 % de lignes de même
longueur -> lzma-0), entropie > 7,85 sans répétition -> stocké
immédiatement. Filtre image au taux de résidus petits (16 lignes,
arithmétique seule). Inverse delta par blocs de 4 Kio (même format).
Résultats mesurés (recognizer_results.md, local Python 3.12 sans zstd,
médianes 5 passes, roundtrip exact, ablation `trial` = ancien tournoi) :
records 765/13,0 ms -> **413/4,8 ms**, aléatoire 24,9 -> **1,2 ms**
stocké, image BMP même taille 439 014 en 30,8 -> **15,6 ms**, audio
même taille en 13,2 -> **5,7 ms**, float64 même taille en 34,4 ->
**8,4 ms**, code répété 63 554/20,3 ms -> **17 290/6,2 ms** (répétitions
longues reconnues), exe réel 424 474 -> **238 020** (zip-6 238 104),
logs même taille 3 821 plus vite. Limite honnête : libc réelle
213 162 (trial, lzma-0 choisi par tournoi) contre **236 294** en v1.5
mais 89,1 -> 45,2 ms ; le binaire générique local reste dominé par
zlib-6 (sur le serveur, zstd-1). Serveur Python 3.14/zstd mesuré en
staging : texte/code répétés mêmes tailles en 0,5-0,9 ms (trial
4,5-7,3 ms), image même taille 438 480 en 5,6 ms, audio 248 073
(zstd-3, trial Huffman 243 868) en 2,8 ms. Familles connues
(autocorrélation, entropie, sélection de codec) ; nouveauté non
démontrée. Rien publié sur GitHub.

**Alignement libre (v1.2, expérience n°2 du plan d'Eri, la seule
technique ajoutée)** : les limites mesurées v0.7 — copie décalée
(décalage non multiple du bloc) et copie inversée, invisibles pour
les signatures alignées sur les blocs — deviennent découvrables dans
le mode 10. Index glissant de signatures normalisées de fenêtres de
8 octets (+constante / XOR / affine, et les mêmes sur fenêtres
inversées), à chaque position jusqu'à 256 Kio (pas 2/4 au-delà,
plafond de recherche), index partagé entre constructions, au plus 6
candidats vérifiés par bloc au seuil renforcé 0,35, descripteur =
type 9-14 + distance en octets + constante ou (a,b). Garde-fou : la
construction alignement est comparée au plus petit total réel à la
construction sans alignement (`full+noalign` = comportement v1.1
exact), donc jamais de régression de taille, seulement du temps.
Sonde étendue : si la sonde alignée échoue et que les données sont
sinon incompressibles (ratio zlib > 0,85), une sonde glissante
(index pas 8, candidats vérifiés sur 32 octets) déclenche si > 10 %
des blocs sont expliqués par une référence décalée/inversée.
Résultats mesurés (align_results.md, tailles totales, corpus rel_*
construits) :
- `rel_affine_decalee` : auto 16 019 (stocké) -> **8 491**
  (gzip 16 036) ; ablation noshift/noalign forcé 16 738, norev 8 491.
- `rel_copie_inversee` : auto 16 006 -> **8 639** ; norev/noalign
  16 729, noshift 8 639. Nouveaux corpus : add décalée **8 470**,
  add décalée bruitée 5 % **9 249**, XOR inversée **8 632**, affine
  inversée bruitée 5 % **9 796** (noalign ~16 700 partout).
- Bonus mesuré : les références décalées améliorent aussi les copies
  bruitées alignées (add bruit5 11 784 -> **9 143**, affine bruit5
  11 973 -> **9 897**, affine bruit faible 9 274 -> **8 628**) en
  trouvant des segments sources plus propres ; répétitif 109 -> **105**.
- Corpus habituels : auto inchangé partout (texte 14 521, code
  15 116, logs 5 782, binaire 5 224, markdown 7 059, aléatoire
  stocké) ; mode 10 forcé = noalign sur texte/code/logs/binaire/
  markdown/aléatoire (garde-fou actif).
- Limites mesurées : `rel_gabarits` mode 10 forcé **1 298** (bat
  lzma 2 304, noalign 2 918) mais l'auto reste 2 426 — la garde
  ratio > 0,85 de la sonde alignement bloque les données
  compressibles à gabarits (sans elle, code taux vérifié 0,22 et
  binaire 0,40 déclencheraient pour payer le mode 10 sans gagner ;
  logs 0,91 déclencherait pour ~égalité). Coût temps : auto sur
  copies relationnelles ~2,3-3,0 s (contre ~1,3-1,9 s v1.0), série
  arithmétique auto 2,26 s (sonde alignement déclenche, colonnes
  gagnent quand même 1 280), mode 10 forcé logs 10,8 s. Moteur
  rapide v1.1 inchangé (défaut web/CLI). Nouveauté non démontrée :
  références à distance quelconque et motifs inversés sont des
  familles connues (LZ, delta binaire, grammaire).
- Prochaine boucle (plan d'Eri) : expérience n°3 score global de
  choix de prédicteur (coûts source/transformée/métadonnées et
  interactions, cas gabarits/logs/col_arith8), n°4 contexte
  grammatical, n°5 Canterbury/Silesia quand fichiers en local.

**Score global de choix de prédicteur (v1.3, expérience n°3 du plan
d'Eri, la seule technique ajoutée)** : décider au total réel ou estimé
(descripteurs + résidus + en-têtes, interactions BWT comprises) plutôt
qu'au score local ou aux seuils de sonde/ratio. Deux applications :
1. Mode 11 : en variante pleine, une quatrième construction
   sans-croisé (littéral + vertical, = `no_cross`) est comparée au
   plus petit total réel, élaguée avant BWT si son meilleur score de
   résidu dépasse 2x celui des autres constructions (heuristique
   assumée). `col_arith8` auto 112 -> **91** (= no_cross, le complet
   au score local perdait depuis v0.8) ; ablation `full+no_global`
   = 112 (v1.2 exact), aucun autre corpus colonnes ne change.
2. Sélection auto du mode 10 : les autres candidats sont calculés
   d'abord ; si la sonde historique ne déclenche pas mais que les
   taux de signatures montrent un potentiel (exact > 0,10 ou tronqué
   > 0,30), le total mode 10 estimé sur échantillon causal de 16 Kio
   (bloc 64, descripteurs+résidus BWT extrapolés linéairement,
   conservateur mesuré) doit battre 95 % du meilleur candidat déjà
   calculé pour payer la construction complète.
Résultats mesurés (global_results.md, 40 corpus, roundtrip exact,
ablation `global_score=False` = v1.2 exacte) :
- `rel_gabarits` (raté par la sonde : exact 0,032, tronqué 0,658,
  ratio 0,116) : estimation 2 153 < 95 % de 2 426, déclenche, auto
  2 426 -> **1 298** (mode 10, bat lzma 2 304), au prix du temps
  mode 10 complet (auto 6,86 s contre 0,37 s).
- `logs_json` (bloqué par la garde ratio) : estimation 16 075 contre
  meilleur candidat 5 782, rejeté, auto inchangé 5 782 ; coût de
  l'estimation ~0,45 s (auto 0,80 s contre 0,35 s).
- `col_arith8` : estimation 7 181 contre 91, mode 10 rejeté (forcé
  il donnait 2 691) ; auto 112 -> **91** par la construction
  sans-croisé.
- Les 38 autres corpus : auto inchangé au octet près (texte 14 521,
  code 15 116, binaire 5 224, markdown 7 059, relations et colonnes
  idem v1.2). Temps : estimation payée seulement sur potentiel
  (logs, gabarits, col_arith8 ici) ; mode 11 parfois plus lent quand
  la construction sans-croisé passe l'élagage sans gagner
  (col_bruit8 auto 2,01 s contre 0,94 s, col_diff8 2,69 contre 1,71).
- Limites mesurées : estimation conservatrice (bloc 64 seul,
  extrapolation linéaire alors que les références s'accumulent) —
  gabarits à 1 000 enregistrements (38 890 octets) : estimation
  1 422 contre seuil 1 355, déclenchement raté alors que le mode 10
  gagnerait ; échantillon = début du fichier seulement, une relation
  qui n'apparaît qu'en seconde moitié échappe à l'estimation (la
  sonde historique couvre 64 Kio). Nouveauté non démontrée : comparer
  des constructions au total et estimer sur échantillon sont des
  familles connues (sélection de codec type BtrBlocks).
- Prochaine boucle (plan d'Eri) : n°4 contexte grammatical, n°5
  Canterbury/Silesia quand fichiers en local ; quatre sources,
  lin3 stride > 16.

**Relations entre colonnes (v0.8, la seule technique ajoutée)** : le trou
mesuré en v0.7 (série arithmétique 4 270 contre stride 1 955, champs
corrélés d'un même enregistrement invisibles pour les répétitions).
Résultats mesurés (relation_results.md, tailles totales) :
- `col_affine16` (12 colonnes dérivées de 4 aléatoires) : auto **16 785**
  contre gzip 64 038 / lzma 64 064 / bz2 64 625 ; sans mode 11 : 64 007.
  Ablation : no_cross 55 159, col-no_affine 41 719, no_vertical 16 785
  (le croisé porte tout ici).
- `col_arith8` (progressions par colonne) : auto **112** contre lzma
  2 876 ; sans mode 11 : 5 617. Ablation honnête : no_cross 91 et
  col-no_affine 91 battent le mode complet 112 — un prédicteur croisé
  choisi au score local peut dégrader la structure globale du BWT
  (même leçon que le seuil du mode 10, score global = prochaine piste).
- `col_bruit8` (relations colonnes bruitées 5 %) : auto **17 402**
  contre ~32 000 pour les classiques et sans mode 11.
- Corpus habituels : binaire structuré auto 6 546 -> **5 224** (mode 11
  bat stride, lzma 10 508) ; série arithmétique auto 1 955 -> **1 280** ;
  gabarits forcé 2 324 bat l'auto 2 426 mais la sonde ne déclenche pas
  (raté mesuré) ; texte/code/logs/markdown inchangés en auto (sonde
  silencieuse, ~3 ms) ; mode 11 forcé y perd (texte 22 464).
- Limite v0.8, levée en v0.9 : `col_somme8` (colonne = somme de deux
  autres) restait à 32 007, relation à deux sources non découverte.
- Temps mode 11 forcé v0.8 : 0,4-1,6 s compression, décompression
  0,03-0,31 s. Nouveauté non démontrée : filtres prédictifs et delta de
  colonnes sont des familles connues.

**Relations à deux sources (v0.9, la seule technique ajoutée)** : le trou
mesuré en v0.8. Types 6-9 du mode 11 : colonne = somme / différence /
XOR de deux colonnes antérieures (+constante), ou combinaison linéaire
p*y+q*z+c à petits coefficients (|p|,|q| <= 8, résolus par triplets de
l'échantillon, déterminant impair inversible mod 256). Criblage bon
marché sur 24 positions (constante de la première, sortie anticipée),
évaluation sur échantillon des seuls survivants, pénalité de score pour
le descripteur plus long. Sécurité mesurée : le mode complet est le
minimum de la construction deux-sources et de la construction `no_two`
(= comportement v0.8 exact), donc jamais pire que v0.8 à stride égal.
Résultats (relation_results.md, tailles totales, corpus construits) :
- `col_somme8` : auto 32 007 -> **16 765** (gzip/lzma/bz2 ~32 000) ;
  ablation `no_two` forcé 33 349 = chiffre v0.8 exact, `no_sum` 33 349,
  autres familles retirées sans effet.
- `col_diff8` **16 770** (no_two/no_diff 25 061 : une partie se
  réexprime en une source via les colonnes dérivées), `col_xor2_8`
  **16 772** (no_two/no_xor2 33 339), `col_lin2_8` **16 767**
  (no_two/no_lin2 33 343), somme bruitée 5 % **17 869** (no_two
  33 342), mixte une+deux sources 64 000 -> **16 779** (no_two 41 729 ;
  chaque famille retirée dégrade : 20 951-25 110).
- `col_trois8` (somme de trois colonnes) : auto **32 007**, limite
  assumée v0.9, aucune paire intermédiaire présente.
- Corpus habituels : auto **inchangé partout** (texte 14 521, code
  15 116, logs 5 782, répétitif 109, binaire 5 224, aléatoire 32 775,
  petit 76, markdown 7 059) ; `no_two` forcé retombe exactement sur
  les chiffres v0.8. La comparaison de sécurité sert vraiment :
  `deux_brut` sur répétitif donne 422 contre 360 au complet.
- Temps : auto deux-sources 1,6-1,7 s compression / ~0,16 s
  décompression (32 000 octets) ; mode 11 forcé texte 1,32 -> 1,46 s,
  répétitif 0,41 -> 1,59 s (criblage des paires), décompression
  inchangée. Nouveauté non démontrée : prédiction multi-sources =
  famille connue (filtres type PNG/JPEG-LS), l'assemblage criblage +
  score + sécurité no_two est l'expérience.

**Relations à trois sources (v1.0, la seule technique ajoutée,
proposition d'Eri expérience n°1)** : le trou mesuré en v0.9. Types
10-13 du mode 11 : colonne = somme signée s1*y+s2*z+s3*w+c (type 10
si tous les signes sont +, type 11 sinon, masque des signes négatifs ;
exemple d'Eri C=A+B-D), XOR de trois colonnes, ou combinaison
linéaire p*y+q*z+r*w+c à petits coefficients (|p|,|q|,|r| <= 8,
résolus par quadruplets, déterminant impair inversible mod 256 ;
cherchée seulement pour stride <= 16, limite assumée). Les candidats
somme signée/XOR sont découverts par signatures normalisées sur
4 fenêtres de 8 positions de l'échantillon + table des sommes signées
de paires de colonnes (recherche de la signature manquante, pas
d'énumération des triplets), criblés sur 24 positions, évalués sur
l'échantillon, au plus 256 évaluations par colonne (collisions
massives sur texte périodique mesurées : 16 380 spécifications sur un
cas de test). Sécurité héritée : le mode complet est le minimum des
constructions complète, `no_three` (= v0.9 exact) et `no_two`
(= v0.8 exact), donc jamais pire que v0.9 en taille. Sonde étendue :
passe trois-sources si rien n'a déclenché (signatures de paires
2 fenêtres + lin3 stride <= 16), coût mesuré ~85 ms sur corpus
ordinaire sans relation (contre ~37 ms en v0.9), aucun faux
déclenchement sur les 8 corpus habituels.
Résultats (relation_results.md, tailles totales, corpus construits) :
- `col_trois8` (somme de trois colonnes) : auto 32 007 -> **16 754**
  (gzip/lzma/bz2 ~32 000) ; ablation `no_three` forcé 33 355 =
  chiffre v0.9 exact, `no_sum3` 20 919 (une partie se réexprime via
  les colonnes dérivées), autres familles retirées sans effet.
- `col_mix3_8` (C=A+B-D) auto **16 762** (`no_three` 33 347,
  `no_mix3` 29 217), `col_xor3_8` **16 759** (`no_xor3` 33 344),
  `col_lin3_8` **16 756** (`no_lin3` 33 335), somme trois bruitée
  5 % **17 874** (`no_three` 33 362, `no_sum3` 22 289), mixte
  une+deux+trois sources 64 000 -> **16 788** (`no_three` 29 267,
  `no_two` 50 022, `no_xor3` 20 953).
- `col_quatre10` (quatre sources) : auto **32 007** stocké, limite
  assumée v1.0, sonde silencieuse.
- Corpus habituels : auto inchangé (texte 14 521, code 15 116, logs
  5 782, répétitif 109, binaire 5 224, aléatoire 32 775, petit 76,
  markdown 7 059) ; `no_three` forcé retombe exactement sur les
  chiffres v0.9 sur tous les anciens corpus, et l'auto ne change que
  sur `col_trois8` parmi eux. Le filet sert : `brut` sur répétitif
  donne 461 contre 360 au complet.
- Temps auto trois-sources 1,75-1,84 s compression (32 000 octets,
  benchmark), décompression ~0,16 s ; mode 11 forcé texte
  1,46 -> 1,61 s. Nouveauté non démontrée : prédiction
  multi-références et régression modulaire sont des familles connues,
  l'assemblage signatures de paires + score + sécurité est
  l'expérience. Gains prouvés sur corpus construits de relations,
  pas encore sur données indépendantes (Canterbury/Silesia absents).

**Dictionnaire de grammaire compressé (v0.3, la seule technique ajoutée)** :
l'en-tête grammaire (vocabulaire + fusions + skipgrammes) est essayé en
clair (plain, façon v0.2), en BWT récursif, et — mots seulement — en
vocabulaire trié + front-coding + BWT récursif ; le plus petit payload
total gagne. Codecs forçables (`dict_codec=`) pour l'ablation.

**Dictionnaire sélectif (v0.4, la seule technique ajoutée, plan d'Eri)** :
chaque mot candidat est analysé (occurrences, coût de stockage estimé,
économie de référence estimée ; gain = freq*(len-1) - K*(len+2)).
Plusieurs seuils K=(2,6,10) + fréquence>=2 sont essayés, le plus petit
total réel (dictionnaire + flux littéral + en-têtes) gagne — gain marginal
mesuré, pas seulement estimé. Anciens modes inchangés, mode 7 désactivable
(`disabled_modes={7}`) pour l'ablation.

**Fusions élaguées (v0.5, la seule technique ajoutée, protocole d'Eri)** :
chaque candidate est mesurée (remplacements réels, delta exact du coût
entropique d'ordre 0, coût d'entrée dictionnaire estimé à 16 bits,
bonus de raccourcissement 0 ou 1 bit/symbole supprimé), les candidates
au gain net <= 0 sont éliminées, on accepte la meilleure et on recalcule.
Variantes forcées (`criterion="freq"`, `dict_bits=`, `length_bonus=`,
`kind="selective"`) pour l'ablation.

**Combiné (v0.6, plan d'Eri, intégration sans technique nouvelle)** :
le sélectif+gain découvert en ablation v0.5 devient une construction du
mode 9, comparée aux constructions mots/octets du mode 8 ; le plus petit
total réel gagne, aucun genre n'est choisi d'avance. Le mode 9 entre dans
la sélection automatique sous la même sonde que les autres modes
grammaire ; `compress(data, effort="max")` compare tous les modes pour
valider que la sonde n'écarte pas un gagnant.

**Relations entre blocs (v0.7, la technique ajoutée)** : signatures
normalisées invariantes par la relation (x-x0 pour +constante, x^x0
pour XOR, différences normalisées pour l'affine) pour trouver des
zones semblables non identiques, même éloignées ; la boucle a ajouté
les signatures **partielles** tronquées à 8 octets (relations bruitées
ou diluées), un seuil d'acceptation renforcé pour les candidats
partiels, la comparaison des constructions partielle/exacte au plus
petit total réel, et une sonde de déclenchement mesurée. Familles
connues (prédictif/delta, filtres PNG, delta binaire) : l'assemblage
est l'expérience, aucune invention revendiquée.

Sélection automatique par sonde (échantillon zlib + détection de stride
+ sonde relations) : on n'essaie la grammaire que si les données sont
très répétitives ou le fichier petit, là où elle peut gagner, et le
mode 10 seulement si la sonde relations déclenche ; sinon BWT
(+ stride si détecté).
Les modes forcés restent disponibles (`compress_mode`) pour les benchmarks.

## Ce que v0.2 a appris (mesuré, pas supposé)

1. **Adaptation rapide du modèle arithmétique = plus gros gain.** Incrément
   ~32 (selon taille d'alphabet) au lieu de 1 : logs 6 514 → 5 782,
   texte 14 808 → 14 521, binaire 14 180 → 12 384 (avant stride).
   L'oubli rapide suit les statistiques locales mieux qu'un modèle figé.
2. **Contexte sur symboles BWT** (classe du précédent) : aide le binaire
   structuré, nuit légèrement au texte/logs → gardé seulement s'il gagne.
   La modélisation PPM naïve d'ordre 1–3 sur les octets bruts est très
   inférieure à BWT sur tous nos corpus (mesuré en entropie idéale).
3. **Skipgrammes Colibri : gain marginal, ± quelques %.** Meilleurs sur
   code/texte en octets (19 905 → 19 666 ; 11 762 → 11 658), pires sur logs
   en octets, quasi neutres en mots. Le trou codé en contexte du motif
   n'a pas débloqué le gain espéré : A et B sont déjà prédictibles après
   fusion de paires. Piste à repenser (skipgrammes *avant* fusions ?,
   trous de longueur variable ?), pas à abandonner ni à survendre.
   Attention implémentation : ne jamais fusionner à travers une frontière
   d'arbre (A trou du précédent, ou trou = skipgramme) — bug trouvé et
   corrigé par le benchmark roundtrip.
4. **Transposition par stride : énorme sur enregistrements fixes.**
   Binaire structuré (enregistrements 16 o) : 6 546, contre lzma 10 508
   et bz2 11 973. Détection par sonde fiable sur nos corpus (aucun faux
   positif). Idée connue (colonnes), mais l'assemblage sonde+stride+BWT
   est notre meilleur résultat actuel.
5. **Blocs BWT plus petits : toujours pires** (4–32 Ko testés). Le BWT
   global gagne ; pas de découpage.
6. **Vitesse : 0,2–0,5 s** par corpus (contre 2–9 s en v0.1) grâce à la
   sonde (aléatoire : 0,0 s), au suffix array numpy optionnel et à la
   BWT à sentinelle (moitié plus courte que les rotations doublées).
   Reste ~50× plus lent que gzip. Livre ×20 (935 Ko) : 28 559 en 3,7 s,
   derrière lzma (16 400, dictionnaire) mais devant bz2 (45 123).

## Ce que v0.3 a appris (dictionnaire compressé + ablation, mesuré)

Une seule technique ajoutée, comme demandé. Tailles **totales**,
dictionnaire et en-têtes compris ; temps compression **et**
décompression dans `results.md` ; ablation complète dans `ablation.md`
(codec dictionnaire forcé par mode, auto sans chaque mode, composants).

1. **Le dictionnaire en clair était le boulet de la grammaire-mots.**
   Texte du livre, mode 4 : en-tête 13 353 → **5 274 octets**
   (front-coding trié + BWT récursif), total 25 641 → **17 562 (-31,5 %)**.
   Code, mode 4 : 15 893 → **13 380 (-15,8 %)**. Aléatoire forcé en mots :
   -12,1 %. Le BWT récursif seul donne déjà l'essentiel sur logs/binaire/
   petit texte ; le front-coding ne gagne que quand le vocabulaire est
   gros (texte, code, aléatoire), il perd sur logs (vocabulaire 48 mots).
   Sur le très répétitif, plain gagne encore : auto = plain, mais le
   cadrage v0.3 coûte +2 octets vs v0.2 (130 contre 128).
2. **Grammaire-octets : gain dictionnaire faible (0,3–4 %)** hors
   répétitif/petit texte (19–25 %), car l'en-tête n'y est que les fusions
   (~1,1–1,4 Ko) ; le payload de séquence domine.
3. **Malgré ça, la grammaire ne bat toujours pas le BWT**, sauf très
   répétitif (130). Texte : grammaire-mots+skip 17 562 contre BWT 14 521
   et bz2 14 506. Le dictionnaire reste ~30 % du total texte
   (5 274/17 562) et la séquence arithmétique 12 281. Cause mesurée :
   919/1 815 mots du livre sont des hapax (51 %, 6 797 octets de
   dictionnaire en clair) ; code : 308/815 hapax. Prochaine expérience
   logique, une à la fois : **élagage du vocabulaire/fusions au gain
   réel** (ne pas mettre en dictionnaire ce qui ne paie pas son entrée),
   avant tout nouveau modèle de séquence.
4. **Ablation auto sans chaque mode** : le BWT porte texte/code/logs/
   petit texte (sans lui, l'auto retombe en stocké : la sonde n'essaie
   pas la grammaire sur ces corpus — limite de sélection révélée, la
   grammaire forcée ferait 17 562 sur le texte) ; le stride porte le
   binaire (sans lui 6 546 → 12 384) ; le stocké porte l'aléatoire
   (32 775, sans lui 34 151) ; mots+skip porte le répétitif
   (sans lui 130 → 153). Les modes 2, 3, 5 ne servent jamais à l'auto
   actuel sur ces corpus.
5. **Composants** : contexte BWT = gain seulement sur binaire structuré
   (12 758 → 12 384), neutre ailleurs (plain choisi). Adaptation rapide
   vs inc=1 : -291 texte, -733 logs, -1 428 binaire, mais **+1 259 sur
   aléatoire** (elle nuit à l'incompressible ; le mode stocké couvre).
   Skipgrammes : petit gain texte/code (-24/-91 mots, -284/-366 octets),
   **perte sur logs** (+37/+102), neutres ailleurs — marginal confirmé.
6. **Temps (1 passe)** : auto 0,23–0,50 s compression, 0,12–0,24 s
   décompression sur les gros corpus ; grammaire forcée 1,4–4,8 s
   compression (fusions Python), 0,05–0,37 s décompression. Le
   dictionnaire compressé ajoute ~0,2–0,6 s de compression et
   ~0,03–0,11 s de décompression sur texte/code/aléatoire en mots.
   gzip reste ~50–100× plus rapide en compression.

## Ce que v0.4 a appris (dictionnaire sélectif, mesuré)

Plan d'Eri suivi : candidats analysés, élagage au gain marginal, mode
expérimental GRAMMAR_SELECTIVE sans supprimer les anciens, ablation,
benchmarks v0.3 (modes 2/4) / v0.4 / gzip-9 / lzma-9e / bz2-9, tailles
totales dictionnaire+littéraux+en-têtes compris, temps compression et
décompression, roundtrip exact sur tous les corpus (vide et aléatoire
inclus dans les tests).

1. **Épeler les mots non retenus dans la séquence = perdant.** Première
   représentation mesurée : texte 18 490 contre 17 586 (mode 2), code
   15 822 contre 15 641. Une entrée dictionnaire front+BWT coûte ~3 octets ;
   épeler un hapax symbole par symbole dans la séquence arithmétique coûte
   plus. L'hypothèse « sortir les hapax du dictionnaire » ne suffit pas,
   il faut une représentation littérale bon marché.
2. **Flux littéral séparé = le gain.** Symbole d'échappement dans la
   séquence + mots non retenus concaténés et compressés en BWT : le
   sélectif devient la meilleure grammaire sur texte (**17 372**, mode 2 :
   17 586, mode 4 : 17 562), code (**15 418**, modes 2/4 : 15 641/15 496,
   corpus grossi à 49 739), binaire structuré (13 398, égalité octets,
   modes mots 13 807) et petit texte (111 contre 121). Sur le texte,
   K=10 ne retient que **53 mots sur 1 750 candidats** (914 hapax) :
   dictionnaire 1 204 octets + flux littéral 9 752, contre dictionnaire
   5 203 en mode 2. Deux entrées ne se concurrencent pas utilement au-delà
   du seuil : la grille de K mesure le gain marginal réel de chaque niveau
   d'élagage (texte mf2 17 736 → K=2 17 645 → K=6 17 424 → K=10 17 372).
3. **Pertes honnêtes** : logs 7 070 contre 7 042 (mode 2, vocabulaire déjà
   minuscule, rien à élaguer), répétitif 140 contre 130 (cadrage du flux
   littéral), aléatoire forcé 36 040 (mieux que mots 39 580, pire que
   stocké 32 775 et octets 34 278 ; la variante épelée y gagne, 34 555).
   L'auto est **inchangé partout** : la sonde n'essaie la grammaire que si
   très répétitif ou petit fichier, où le sélectif ne gagne pas ; ablation
   sans mode 7 = (=) sur tous les corpus. Petit bonus : sans BWT, le petit
   texte retombe sur le sélectif (111) au lieu du stocké.
4. **Toujours derrière BWT/bz2 sur texte** (17 372 contre BWT 14 521,
   bz2 14 506) : hypothèse partiellement validée — le dictionnaire
   sélectif améliore la grammaire, il ne la rend pas championne. Temps :
   sélectif auto 6,7 s (texte) / 7,9 s (code) en compression à cause de la
   grille de seuils (4 constructions), 0,21/0,16 s en décompression.
   Aucune invention revendiquée.

## Ce que v0.5 a appris (élagage des fusions, mesuré)

Protocole d'Eri : coût réel de chaque fusion, élimination des gains
nuls/négatifs, recalcul après chaque fusion, comparaison v0.4/gzip/
lzma/bz2, ablation et roundtrip exact. Tailles totales, dictionnaire et
en-têtes compris (`results.md`, `ablation.md` section 5). Attention :
le corpus code_python = n3.py + benchmark.py, il grossit à chaque
version (49 739 en v0.4, 60 418 en v0.5) ; les comparaisons code sont
valables dans un même run, pas entre versions.

1. **Élaguer sans reclasser = catastrophique.** Garder la sélection par
   fréquence et s'arrêter dès que la paire la plus fréquente a un gain
   entropique <= 0 : texte mots 19 234 (32 fusions) contre 17 586,
   code mots 23 652 (0 fusion !), binaire 23 244 (0 fusion). La paire la
   plus fréquente est souvent espace+espace, au gain d'ordre 0 négatif
   au départ (l'espace est déjà un symbole bon marché) alors qu'elle
   habilite les fusions suivantes. L'hypothèse d'Eri se précise :
   certaines fusions sont inutiles combinées, mais le gain myope d'ordre
   0 ne suffit pas à les identifier une par une dans l'ordre fréquentiel.
2. **Choisir au gain net = amélioration reproductible de la grammaire.**
   Mode 8 auto contre meilleure grammaire v0.4 comparable : texte
   17 432 contre 17 586 (mots), code 17 989 contre 18 621, logs
   **6 510 contre 7 042 (-7,6 %)**, répétitif **115 contre 130** (et
   l'auto global passe de 130 à 115, mode 8), aléatoire forcé 34 151
   contre 34 278 (octets ; 0 fusion retenue en mots : 38 587 contre
   39 580), petit texte 118 contre 121. Seule dégradation : binaire
   structuré 13 448 contre 13 398 (+0,4 %).
3. **Le binaire révèle la limite du modèle, et le bonus la corrige.**
   Sans bonus de raccourcissement, le gain myope refuse les fusions
   habilitantes des zéros groupés : binaire octets 16 561 (42 fusions).
   Avec 1 bit par symbole supprimé : 13 448 (326 fusions), mais le
   texte perd ~120 octets (17 552 contre 17 432) et les logs mots
   ~16. Aucune valeur ne domine : grille (0, 1), plus petit total réel.
   dict_bits=16 est le bon ordre (0 = trop de fusions sur logs/aléatoire,
   32 = trop peu sur texte/code).
4. **Découverte de la boucle : sélectif + gain.** Appliquer les fusions
   au gain au dictionnaire sélectif v0.4 (forcé, pas encore dans
   l'auto) donne la meilleure grammaire sur texte (**16 453** contre
   17 372 sélectif et 17 432 élagué), code (17 970 contre 18 408),
   petit texte (**100** contre 111), répétitif (135 contre 140) et
   aléatoire (35 805 contre 36 040) ; logs 6 541 (mode 8 mots fait
   6 510) ; binaire 16 565 (même limite myope, bonus 0). C'est la
   prochaine expérience évidente : intégrer sélectif+gain au mode 8 /
   à la sélection, avec le bonus en grille.
5. **Toujours derrière BWT/bz2 en auto** sauf répétitif : texte auto
   14 521 (BWT) contre bz2 14 506, logs 5 782 contre 5 674, code
   15 112 contre 15 062, binaire 6 546 (stride, bat tout), aléatoire
   32 775 stocké. Temps : mode 8 forcé 21 s (texte) à 30 s (code) en
   compression — 4 constructions mots/octets x bonus 0/1, c'est le
   prix actuel ; décompression 0,06-0,28 s. Aucune invention
   revendiquée : sélection de fusions par coût est une famille connue
   (grammaires à modèle de coût / MDL), ici mesurée et assemblée.

## Ce que v0.6 a appris (intégration sélectif+gain, mesuré)

Plan d'Eri : transformer le meilleur résultat v0.5 en amélioration
exploitable automatiquement, sans ajouter de technique. Référence
16 453 octets (texte, sélectif+gain forcé) reproduite exactement avant
intégration, puis comme mode 9. Corpus code gelé
(`corpus/code_python_gele.txt`, 60 436 octets ; run v0.5 : 60 418,
comparaison code à corpus très légèrement différent), nouveau corpus
markdown français gelé (19 154). Canterbury/Silesia absents en local :
non testés, support prêt dans `benchmark.py` (plafond 1 Mio/fichier).

1. **Le combiné est la meilleure grammaire, jamais pire.** Mode 9 contre
   mode 8 : texte **16 453** (selective) contre 17 432, code **17 946**
   contre 18 005, petit texte **100** contre 118, markdown **8 050**
   contre 8 562 ; égalités logs 6 510 (words), répétitif 115 (words),
   binaire 13 448 (bytes), aléatoire 34 151 (bytes). Par construction
   (plus petit total de toutes les constructions), il ne peut pas perdre
   contre le mode 8 ni contre le sélectif+gain forcé ; le genre gagnant
   varie selon le corpus, c'est la comparaison qui décide.
2. **L'auto ne change pas, et la sonde est validée sur ces corpus.**
   Tailles auto identiques à la v0.5 sur les 7 corpus d'origine (code
   15 116 contre 15 112, corpus gelé légèrement différent) ; markdown
   auto 7 059 (BWT, bat bz2 7 071). `effort="max"` (tous modes comparés)
   ne bat la sonde sur **aucun** des 8 corpus, mais coûte 12,6 s contre
   0,36 s sur le texte et 16,1 s contre 0,42 s sur le code : comparer
   exhaustivement la grammaire partout n'achète rien ici, la sonde
   reste. Ablation sans mode : sans 8 et sans 9 donnent tous deux 115
   sur le répétitif (redondance mode 8/mode 9), sans 1 BWT est le seul
   retrait catastrophique sur texte/code/logs/markdown.
3. **Vitesse : fusions incrémentales exactes.** Index de paires maintenu
   (liste chaînée + comptes/positions + tas versionné, départage des
   égalités = première occurrence, comme `Counter.most_common`) :
   mêmes fusions et mêmes séquences que le rescanning v0.5, exigées par
   assertion sur les 8 corpus x mots/octets (ablation section 7) et
   dans les tests. Temps des fusions élaguées length_bonus 0 : texte
   mots 2,75 → 0,33 s, octets 6,97 → 0,64 s ; code 6,47 → 0,79 et
   8,16 → 0,78 ; logs 1,03 → 0,39 et 2,10 → 0,60. Petits cas
   légèrement plus lents (répétitif mots 0,051 → 0,062, aléatoire
   0,014 → 0,082 : coût fixe de l'index). Bout en bout : mode 8 forcé
   texte 21,3 → **3,1 s**, code 29,3 → **3,6 s** ; mode 9 forcé texte
   5,6 s, code 7,9 s (toutes constructions) ; sélectif texte
   6,7 → 1,8 s (fusions par fréquence aussi incrémentales).
   Décompression inchangée (0,06-0,28 s).
4. **Toujours derrière BWT/bz2 en auto** sauf répétitif et binaire
   stride : la grammaire combinée (16 453 texte) reste loin du BWT
   (14 521). La question scientifique d'Eri — quelles transformations
   combiner — a une réponse partielle mesurée : sélectif+gain est la
   bonne combinaison grammaire, mais la grammaire d'ordre 0 ne bat pas
   BWT sur du texte réel. Aucune invention revendiquée.


## Ce que v0.7 a appris (relations entre blocs, mesuré)

Direction d'Eri : découvrir des relations mathématiques entre zones,
y compris éloignées et semblables sans être identiques, au lieu de
chercher seulement des répétitions. Mode 10 (relations exactes, sonde
exacte seuil 0,25) validé en boucle puis amélioré par une seule
technique : les **signatures partielles**. Historique du seuil :
sans seuil d'acceptation, texte forcé 42 335 et logs 26 125 (le score
local choisissait delta/linéaire partout) ; seuil 0,7 x bloc mesuré
texte 14 535, logs 5 797. Détail complet et ablation dans
`relation_results.md` (20 corpus, roundtrip partout) ; benchmark
principal dans `results.md`.

1. **Les relations éloignées exactes écrasent ce que LZ/BWT ne voient
   pas.** Copie affine/additive/XOR d'une zone aléatoire de 8 000
   octets : auto **8 451 / 8 448 / 8 448** contre gzip ~16 023 et
   auto sans mode 10 16 006. Ablation : prev_only et exact_only
   retombent à ~16 725 (c'est bien la découverte éloignée + la
   relation non triviale qui gagnent), no_affine perd la copie affine.
   Sur les 8 corpus habituels, auto inchangé sauf répétitif
   115 -> **109** (mode 10) ; mode 10 forcé proche du BWT sur texte
   (14 535), logs (5 797), markdown (7 073), perd sur code (18 029,
   no_linear 15 991 : linéaire/delta y détruisent la structure),
   binaire (15 115 contre stride 6 546), série arithmétique
   (4 270 contre auto stride 1 955) et gabarits (2 918 contre
   lzma 2 304). Corpus `rel_*` synthétiques assumés : ils prouvent
   le mécanisme, pas un gain sur données réelles.
2. **La signature exacte rate le bruité et le dilué ; la partielle
   les récupère.** Un octet bruité casse la signature entière :
   copie +constante bruitée à 5 % forcée 13 526 (exact) ->
   **11 784** (partiel), affine bruitée 5 % 13 570 -> **11 973**,
   bruitée 1 % 9 850 -> **9 075**, affine bruit faible 9 976 ->
   **9 274**. Sonde refaite sur taux mesurés (exact > 0,10, ou
   tronqué > 0,30 avec exact > 0,05, garde ratio zlib < 0,2) :
   la copie diluée (1/4 du fichier, exact 0,20) et les bruitées
   déclenchent maintenant en auto (quart 40 007 -> **33 385**,
   bruitées 5 % 16 006 -> **11 784 / 11 973**) sans faux
   déclenchement sur texte/code/logs/binaire/aléatoire/markdown.
3. **Un faux candidat partiel accepté est destructeur ; la
   comparaison des constructions est la parade.** Partiel seul au
   seuil ordinaire : logs forcé 5 797 -> 13 383, gabarits
   2 918 -> 3 968 (le score local ignore la structure globale du
   BWT du résidu). Seuil renforcé (0,35 x bloc) pour les candidats
   partiels + constructions partielle et exacte comparées au plus
   petit total réel : le partiel ne peut plus dégrader la taille,
   seulement coûter du temps (mode 10 forcé ~x2, 1,3-4,4 s ;
   auto répétitif 2,91 s). Aucun seuil unique ne dominait
   (balayage 0,06-0,5 mesuré).
4. **Limites mesurées, pas cachées.** Copie décalée (alignement non
   multiple de la taille de bloc) et copie inversée : invisibles
   pour la sonde et le mode (auto = stocké 16 019 / 16 006, forcé
   pire). Relations dans des données déjà très compressibles :
   la garde ratio les écarte en auto (effort="max" les essaie).
   Prochaine piste relations : alignement libre (signatures sur
   fenêtres glissantes) ou relations entre colonnes après stride.
5. **Nouveauté honnêtement non démontrée** : codage prédictif/delta,
   filtres type PNG et delta binaire (bsdiff/zdelta) sont des
   familles connues. L'assemblage signatures normalisées exactes et
   partielles + choix au score avec seuils + résidu BWT + sonde est
   l'architecture expérimentale ; elle gagne là où les classiques
   sont aveugles (relations construites), pas encore sur données
   réelles.

## Résultats v0.2 (historique) (roundtrip exact vérifié partout, voir results.md)

- **Texte français (46 747 o)** : N3 **14 521** — bat gzip (17 217) et
  lzma (16 200), à 0,1 % de bz2 (14 506).
- **Code Python (30 885 o, a grossi avec n3.py)** : N3 **8 774** — bat
  gzip/bz2, à 0,3 % de lzma (8 752).
- **Logs JSON (101 886 o)** : N3 **5 782** — bat gzip/lzma, à 2 % de bz2.
- **Très répétitif (50 400 o)** : N3 **128** (mots+skip) — bat tout le monde.
- **Binaire structuré (64 000 o)** : N3 **6 546** (stride) — bat tout le
  monde, lzma 10 508.
- **Aléatoire** : **32 775** stocké, instantané. **Petit texte** : 76,
  quasi égal à gzip (75).

## Limites honnêtes

1. Aucune nouveauté démontrée : assemblage + sélection + réglages mesurés.
2. Grammaire combinée (v0.6) intégrée et comparée automatiquement, mais
   toujours derrière BWT sur texte/code/logs/markdown ; séquence
   d'ordre 0. Mode 9 forcé encore lent (5,6 s texte, 7,9 s code, toutes
   constructions) ; l'auto par sonde reste rapide hors déclenchement
   relations (0,02-0,53 s ; répétitif 2,91 s, relations 1,3-4,6 s).
   Mode 10 prouvé sur corpus synthétiques de relations seulement ;
   estimation du score global conservatrice (déclenchement raté
   mesuré à 1 000 enregistrements gabarits), échantillon = début du
   fichier.
3. Corpus petits et en partie synthétiques ; Canterbury/Silesia pas
   encore testés (absents en local, support prêt, plafond 1 Mio/fichier).
   Corpus code et markdown gelés depuis la v0.6.
4. Python pur sans numpy : suffix array lent sur gros fichiers.

## Prochaines pistes

1. Contexte grammatical (expérience n°4 d'Eri) ; quatre sources et
   lin3 stride > 16 ; estimation du score global moins conservatrice
   (échantillon réparti, correction d'extrapolation mesurée).
2. Contexte sur la séquence grammaire (aujourd'hui ordre 0) et sur le
   flux littéral : c'est là que le combiné perd contre BWT.
3. Contexte plus riche après BWT (mélange de contextes type PAQ-lite sur
   les symboles MTF, pas sur les octets).
4. Skipgrammes avant fusions de paires, trous variables, ou skipgrammes
   sur classes de mots brutes (avant que BPE rende A/B prédictibles).
5. Stride généralisé : transposition + grammaire, détection sur
   échantillon plus grand.
6. Benchmarks Canterbury/Silesia (déposer les fichiers dans `corpus/`),
   fichiers > 1 Mo par blocs, temps de décompression.

## Journal

- 2026-12-26 v4.4 : front-coding de lignes (une
  technique ; exploration littérature d'abord :
  FastCDC/dédup par chunks retenue en piste mais
  écartée à cette échelle — lzma/zstd dédupliquent
  déjà dans leur fenêtre, la dédup ne gagne qu'au-delà ;
  front coding/incrémental retenu : Witten-Moffat-Bell,
  lexiques Lucene/RocksDB, GNU locate, dictionnaires
  d'URL/chemins). Listes groupées/triées (chemins, URL,
  dictionnaires) : suffixes + longueurs de préfixe
  commun en flux séparés (tid 22, noyau lzma-0), LCP
  par XOR de grands entiers (~2,4x la dichotomie),
  reconnaissance échantillon réparti 4x8 Kio (ratio
  préfixe/ligne >= 0,30), garde-fous globaux, arbitrage
  au noyau réel lzma-0 contre les voies structurées
  (dates séquentielles : front 658 contre typé 2 209),
  listes accentuées UTF-8 acceptées en genre
  binaire-lignes. Ablation no_front = v4.3 exacte
  octet pour octet (23 corpus contre code sauvegardé,
  surf/cascade vérifiés par la critique). Mesuré
  (front_results.md, roundtrip exact, CLI cmp OK) :
  chemins système générés depuis /usr/share
  1 790 231 -> 102 652 (no_front 174 947, bz2-9
  141 243, lzma-9e 121 876, zstd-19 134 709 ; temps
  comp ~116 ms contre bz2-9 ~263, lzma-9e ~1 514,
  zstd-3 ~15 mais 170 842 ; décomp ~19 ms contre
  gzip-9 ~4), URL depuis chemins 57 908 (87 898,
  lzma-9e 72 964), mots dérivés triés 10 466
  (12 065, lzma-9e 11 028), liste accentuée UTF-8
  1 038 (2 049), CSV trié 25 535 (31 070, lzma-9e
  23 312 devant) ; égalités code Python système
  (418 127, bz2-9/lzma-9e devant), changelogs,
  markdown, prose, aléatoire. Bilan tableau : 10/23
  victoires contre le meilleur classique, aucune
  régression contre no_front. Domaine borné : listes
  groupées/triées seulement (chemins mélangés :
  front rejeté, 375 586 contre bz2-9 188 801,
  préexistant) ; compression ~2x no_front sur les
  corpus front, décompression ~2-4x. Critique
  indépendante reçue, corrigée, re-mesurée : arbitrage
  proxy zlib-1 inversé sur CSV trié (+36 % contre
  no_front -> arbitrage lzma-0 exact), garde-fou
  échantillon trompé par hétérogénéité alignée
  (+1,4 % -> garde-fou global zlib-1 plein fichier),
  préfixe 255 petit total (+17 % -> comparaison
  exacte si payload < 2 %), UTF-8 accentué bloqué
  par _classify, étiquettes corpus réévaluées.
  Limites : lignes > ~850 octets jamais front-codées
  (plafond 255), CR seul rejeté, < 64 lignes rejeté,
  Canterbury/Silesia absents. Familles connues,
  nouveauté non démontrée. Rien publié, aucun
  déploiement. Prochaine piste : contexte
  grammatical, Canterbury/Silesia, dédup blocs
  répétés au-delà des fenêtres LZ.

- 2026-12-26 v4.3 : dates/heures seules typées (une
  technique ; exploration littérature d'abord :
  LogFold ICSE 2026 jetons structurés à délimiteurs
  retenu, OptFSST VLDB 2026 et LLM-compresseurs
  écartés : DP Python coûteux / GPU, pas le mode
  rapide). Date ISO seule, FR JJ/MM/AAAA, heure
  HH:MM:SS(.frac) -> entier jours/secondes en flux
  delta tid 15, validation calendaire exacte,
  frontières / et :, garde-fous contre payload sans
  dates et contre générique lzma-0 si dates seules.
  Ablation no_date = v4.2 exacte octet pour octet
  (corpus homogènes ; tranche de garde étendue à
  3 positions, voir critique). Mesuré
  (date_results.md, construits + changelogs réels,
  roundtrip exact, CLI cmp OK) : ISO séquentiel
  222 890 -> 2 209 (no_date 4 681, lzma-9e 3 540),
  FR séquentiel 2 029 (7 009), heure séquentielle
  2 273 (14 161), hétérogène texte puis dates
  858 780 -> 3 909 (14 129) ; aléatoires : ISO
  27 118 (no_date 35 678 mais bz2-9 20 408 devant),
  heure 34 886 (bz2-9 31 272 devant) ; constante,
  changelogs réels (60 850, lzma-9e 52 172 devant),
  texte gelé, aléatoire : égalités. Séquentiels =
  borne haute. Temps : compression ~8-13x no_date
  sur corpus dates (~83 ms/223 Ko), décompression
  ~25 ms contre ~1 ms générique ; arbitrage JSONL
  coûteux (547 ms). Critique indépendante reçue,
  corrigée, re-mesurée : roundtrip an 0000 jan/fév
  cassé (era _civil_from_days, bug préexistant ts
  v2.3, valeurs encodées inchangées), régression
  JSONL dates+énums +50,4 % contre v4.2 (arbitrage
  typé contre chaînes JSON v3.3 ajouté, égalité
  18 886, bz2-9 17 250 reste devant), tranche
  unique n/3 ratant les dates en seconde moitié
  (3 positions essayées). Limites : aucun gain sur
  corpus réels testés, Canterbury/Silesia absents,
  formats US/RFC 822/chemins non couverts, part
  >= 8 %. Familles connues, nouveauté non démontrée.
  Rien publié, aucun déploiement. Prochaine piste :
  chemins/URL structurés (LogFold), contexte
  grammatical, Canterbury/Silesia.
- Nuit 2026-12-25→26 v2.6→v3.2 (une technique à la
  fois, ablation exacte octet pour octet contre le code
  sauvegardé de la version précédente à chaque passe,
  roundtrip exact, rien déployé/publié ; v1.8 reste en
  ligne) : v2.6 probe réparti de noyau (binaires réels
  -7,6/-10 %, texte répété -22 %, zéros -14 % ; marge
  symétrique catastrophique sur répétitions longues,
  d'où marges asymétriques) ; v2.7 BCJ x86 ELF probe
  décidé (7 ELF réels -0,9 à -6,1 %) ; v2.8 Apache/
  syslog typés (syslog -43,5 %, devant bz2-9) ; v2.9
  MAC typées (DHCP -26,9 %) ; v3.0 JWT typés (HS256
  -16,9 % devant bz2-9/lzma-9e) ; v3.1 probe filtre
  image (icône réelle -82,6 %, couverture gain manqué
  échantillon trompeur) ; v3.2 probe ordre audio
  (musique construite -0,8 %). Dédup blocs fixes
  écartée (gain seulement aligné construit, versions
  réelles décalées ~0). Contrôle indépendant fichiers
  réels système : total N3 2 205 326 devant gzip-9/
  bz2-9/zstd-3, derrière lzma-9e (+9,8 %) et zstd-19
  (+3,2 %) ; probe bz2 invisible à 16 Kio (BWT 900 Kio).
  v3.3 chaînes JSON par clé (enum -31,7 %, logs
  niveau -73 %), v3.4 chaînes+nombres (enum -52,2 %
  de plus), v3.5 CSV colonnaire (enum -61,3 %),
  v3.6 clé=valeur (KV logs -67,2 %), v3.7 YAML/XML
  (-65,7 %), v3.8 booléens JSON (-66,5 %),
  v3.9 TOML (-62,9 %), v4.0/v4.1 arbitrages JSON/CSV
  (-14,8 %/-31,6 %), v4.2 pipe (-65,3 %). Détails probe/bcj/apache/mac/jwt/image/audio/jsonstr/jsonboth/csvboth/kvboth/ctxval/jsonbool/kvspace/arbitrate/arbitrate_csv/csvpipe/date/
  independent_results.md. Familles connues, nouveauté
  non démontrée. Prochaines pistes : contexte
  grammatical, Canterbury/Silesia (fichiers absents),
  effort équilibré bz2 à décider par Eri.

- 2026-12-25 (après-midi) v2.5 : IPv6 canonique en flux
  typés (une seule technique ; exploration littérature
  d'abord). Sources : RFC 5952 (écriture canonique),
  LogLite VLDB 2025 variables typées — retenus ;
  LogPrism 2026 (arbre de redondance unifié, coûteux en
  Python rapide) et GPT-2 préprocesseur (modèle externe
  lent, +0,34 % annoncé sur logs) — écartés. v2.5 :
  écriture canonique stricte validée par reformatage
  exact (majuscules uniformes, mappé ::ffff:a.b.c.d,
  embarqué générique NAT64 64:ff9b::a.b.c.d) -> 16
  octets en plans dans le squelette v2.3, frontières
  strictes (colon exclu, pas de sous-jeton), rescan
  IPv4 des candidats rejetés, garde-fou global contre
  le payload sans IPv6 (proxy zlib-1). Ablation
  no_ipv6 = v2.4 exacte (octet pour octet contre le
  code sauvegardé, 31 corpus). Corpus construits
  (adresses générées canoniques = borne haute) + 1
  fichier réel indépendant, roundtrip exact : log
  ts+IPv6 608 362 -> 70 815 (no_ipv6 107 827, bz2-9
  104 033, zstd-19 107 783), global aléatoire
  139 971 (199 627), link-local 65 111 (99 187),
  préfixes variés 49 151 (81 759), dilué 34 623
  (68 131) ; égalités mappé/boucle/NAT64/non-canonique
  (garde-fou ou littéral, aucun gain) ; classiques
  devant sur exceptions/texte/code gelés/licence
  réelle (lzma-9e, zstd-19). Vitesse : compression
  ~2-7x plus lente que no_ipv6 sur IPv6 (parse +
  garde-fou), décompression plus lente aussi.
  Critique indépendante reçue et corrigée : crash
  candidat tronqué, +81 % NAT64 avant embarqué/rescan,
  régressions mappé/boucle avant garde-fou, rapport
  sans gras + temps des classiques. Détail
  ipv6_results.md. Limites : aucun log IPv6 réel,
  Canterbury/Silesia toujours absents en local,
  écritures non canoniques littérales, part >= 8 %.
  Familles connues, nouveauté non démontrée. Rien
  publié sur GitHub, aucun déploiement. Prochaine
  piste : contexte grammatical, Canterbury/Silesia
  (fichiers à récupérer), vitesse du parse typé.

- 2026-12-25 (matin) v2.4 : identifiants hexadécimaux nus
  (une seule technique ; exploration littérature d'abord,
  critère d'Eri : vraiment peu connu et rapide). Sources :
  OpenTelemetry traceId 32 caractères hex = 16 octets /
  spanId 16 = 8 et coût de l'hex (double la taille,
  identifiants aléatoires incompressibles décodés) —
  retenus ; CLP/LogLite variables typées, OpenZL
  format-aware (transformées révélant la structure retenu,
  trainer offline écarté : forme à fournir). Écartés : zxc
  (C, LZ classique, patinage), GN dictionnaire d'historique
  de conversation (état externe, pas autonome), FFT-dict
  (aucun design à 5-10 % de LZMA d'après son auteur).
  v2.4 : longueurs canoniques 16/24/32/40/64 (span,
  ObjectId, trace/MD5, SHA-1/git, SHA-256), casse uniforme,
  frontières strictes (pas de match au milieu d'un jeton
  plus long, pas de 0x), groupe par (casse, longueur) ->
  octets en plans dans le squelette v2.3 ; casse mixte et
  autres longueurs littérales. Ablation no_hex = v2.3
  exacte (ancienne regex, octet pour octet contre le code
  sauvegardé sur les 14 corpus v2.3). Corpus construits,
  roundtrip exact : log ts+trace+span 761 318 -> 158 595
  (no_hex 214 603, bz2-9 195 749), trace seul
  527 033 -> 146 243 (191 483), span seul
  295 020 -> 81 659 (110 263), SHA-256 662 890 -> 258 983
  (328 391), ObjectId 493 452 -> 119 487 (162 531),
  majuscules 478 890 -> 131 107 (179 443) ; git SHA-40
  611 597 -> 153 719 mais bz2-9 152 623 / lzma-9e 151 704
  devant ; trace répétée 518 contre 502 no_hex ;
  exceptions rejetées par le garde-fou (égalité v2.3,
  bz2-9 devant) ; contrôles UUID/Apache/texte/code
  inchangés. Coût : compression ~1,3-2x no_hex sur hex,
  décompression plus lente (reformatage par jeton).
  Détail hex_results.md. Limites : corpus construits,
  aucun log réel, pas d'IPv6, part >= 8 %. Familles
  connues, nouveauté non démontrée. Rien publié sur
  GitHub, aucun déploiement cette passe. Prochaine piste :
  IPv6 typé, contexte grammatical, Canterbury/Silesia.

- 2026-12-25 (nuit) v2.3 : flux latéraux typés pour logs
  (une seule technique ; exploration littérature d'abord,
  critère d'Eri : vraiment peu connu et rapide, pas les
  classiques où l'on patine). Sources consultées : CLP
  (OSDI 2021, gabarit + variables dictionnaire/non-
  dictionnaire + horodatages delta, colonnes + zstd),
  LogLite (VLDB 2025, logs texte/JSON légers sans règles,
  +67,8 % de ratio annoncé contre les baselines), LogGrep
  (partitionnement vertical, motifs d'exécution type
  sous-réseau IP) et DeLog (regroupement par motif, pas
  l'exactitude du parseur) — retenu le principe variables
  typées, écarté le minage complet de gabarits (coûteux,
  famille classique, le squelette + lzma-0 couvre déjà le
  texte statique répété). Écartés : compression d'image
  apprise à dictionnaire CVPR 2025 (avec perte, neuronal,
  impossible rapide en Python ordinaire), EP-SLZW (LZW
  adaptatif classique, patinage), recherche sans
  décompression type logjar (autre produit). v2.3 : trois
  types canoniques stricts reconnus par regex en C, après
  JSON/CSV — UUID minuscules/majuscules -> 16 octets en
  plans (version/variante et préfixes v1/v7 isolés),
  horodatage ISO YYYY-MM-DD[T ]HH:MM:SS[.f][fuseau] ->
  entier échelle 10^f delta zigzag ou brut, groupe par
  format, IPv4 canonique -> 4 plans d'octets ; squelette
  littéral octet pour octet, placeholder par groupe,
  exceptions littérales (casse mixte, date invalide,
  fraction > 6, zéro de tête). Échantillon réparti
  4 x 4 Kio part >= 6 %, garde-fou tranche contiguë
  32 Kio transformée <= 90 % brute zlib-1 (échantillon
  réparti du payload mesuré trompeur : ratio 1,09 contre
  0,50 en tranche, les flux UUID aléatoires surpondérés),
  plein fichier >= 50 jetons et >= 8 % des octets,
  noyau lzma-0. Ablation no_typed = v2.2 exacte (octet
  pour octet, 14 corpus contre le code sauvegardé).
  Corpus logs construits (aucun log réel), roundtrip
  exact : log ts+UUID+IP 812 054 -> 139 203 (no_typed
  240 743, bz2-9 179 560, zip-6 240 089), JSONL
  809 663 -> 103 591 (no_typed 207 707), horodatage seul
  540 930 -> 23 423 (no_typed 45 767), UUID seul
  559 052 -> 142 071, UUIDv7+ts 486 000 -> 58 355,
  session répétée 568 374 -> 538, exceptions
  718 240 -> 170 887 ; IP seule 69 459 mais bz2-9
  61 128 devant ; contrôles Apache/CSV/JSON/texte/code
  inchangés en taille. Coût : compression ~2x no_typed
  sur logs typés, décompression plus lente (reformatage
  par jeton), détection ~1 ms sur contrôles. Détail
  typed_results.md. Limites : corpus construits, pas
  d'Apache/syslog/IPv6/hex nu, part >= 8 % exigée.
  Familles connues (variables typées CLP/LogLite,
  squelette + flux, plans/delta), nouveauté non
  démontrée. Rien publié sur GitHub, aucun déploiement
  cette passe. Prochaine piste : identifiants
  hexadécimaux nus / IPv6 typés, contexte grammatical,
  Canterbury/Silesia, vitesse du reformatage.

- 2026-12-24 (nuit) v2.2 : tableau creux bitmap + valeurs
  (une seule technique ; exploration littérature d'abord,
  critère d'Eri : vraiment peu connu et rapide). Sources
  consultées : SpInfer (EuroSys 2025, bitmap 1 bit/élément +
  valeurs packées pour LLM élagués) et Roaring/nulls
  BtrBlocks — retenus : limite mesurée v2.1, BF16 sparse
  50 % 91 582 contre bz2-9 85 581, l'exposant de chaque zéro
  payé. NeuralZip/retrANSMIT (paires d'exposants, codes
  partagés) — écartés cette passe : codage de paires en
  Python lent, gain incertain si exposants indépendants.
  OptFSST/FSST — écarté : le noyau C couvre déjà le texte,
  Python lent. Gorilla/Chimp/Elf — écartés : bit à bit lent
  en Python, territoire ALP pour le décimal. Codecs appris
  (FMT) — impossible rapide sur ordinateur ordinaire.
  v2.2 : largeur d'élément 2/4/8 reconnue à la fraction
  d'éléments exactement nuls sur 32 Kio répartis (>= 25 %),
  bitmap PACKÉ en bits (en octets 0/1 Huffman bute sur
  1 bit/symbole, mesuré), seules valeurs non nulles
  (BF16 : signe+mantisse | exposant v2.1 ; sinon plans
  d'octets, FP16/FP32 compris), deux flux Huffman séparés
  (une seule table dégrade bitmap+mantisses+exposants,
  mesuré blocs). Ambiguïté de largeur (sous-éléments d'un
  nul sont nuls : FP32 2 et 4 à 50 %, blocs BF16 2/4/8 à
  50 %) tranchée par règle : BF16 si entropie d'exposant
  <= 3,6 bits, sinon plus grande largeur candidate ;
  garde-fou taille échantillon <= zlib-6 brut. Ablation
  no_sparse = v2.1 exacte (octet pour octet, 17 corpus
  contre le code sauvegardé). Corpus construits (poids
  élagués simulés, aucun vrai modèle), roundtrip exact :
  BF16 creux 50 % 200 000 -> 79 321 (no_sparse 91 639,
  bz2-9 85 427, zip-6 106 196), creux 90 % 21 249
  (no_sparse 31 050, bz2-9 22 114), blocs creux 69 233
  (bz2-9 70 251), FP32 creux 50 % 400 000 -> 180 307
  (no_sparse 221 665, bz2-9 207 209), int64 creux 60 %
  166 178 (no_sparse 187 530) ; contrôles dense/aléatoire/
  records/texte/code inchangés en taille. Coût : compression
  ~2x no_sparse sur creux (25 ms/200 Ko, extraction Python),
  décompression 23 ms (dispersion élément par élément)
  contre 1,8 ms exposant dense. Détail sparse_results.md.
  Limites : corpus construits iid/blocs, alignement offset 0
  supposé, sparsité < 25 % non reconnue, aucun vrai modèle
  élagué testé. Familles connues (bitmap SpInfer/Roaring,
  plans, Huffman), nouveauté non démontrée. Rien publié
  sur GitHub, aucun déploiement cette passe. Prochaine
  piste : flux latéraux typés UUID + horodatages ISO
  (LogLite/CLP, piste v2.1), puis contexte grammatical,
  Canterbury/Silesia.

- 2026-12-24 (nuit) v2.1 : exposant flottant séparé (une seule
  technique ; exploration littérature d'abord, critère d'Eri :
  vraiment peu connu et rapide, pas les classiques). Sources
  consultées : ZipNN (2025, exposants BF16/FP32 concentrés,
  Huffman seul sans LZ, ~66 % de la taille BF16), DFloat11
  (NeurIPS 2025, entropie d'exposant ~2,6 bits, signe+mantisse
  bruts), AdaCode (exposants BF16 contigus, codes courts +
  outliers) — retenus : c'est exactement le trou mesuré de N3,
  le reconnaisseur v1.5 voyait l'entropie haute de la mantisse
  et restait en voie générique taille zip. LogLite (PVLDB
  2025), CLP et LogReducer (flux latéraux typés : horodatages
  delta, UUID/hex en binaire) — retenus comme prochaine piste,
  écart mesuré cette nuit : logs ISO+UUID+IP construits, moteur
  rapide 165 207 contre bz2-9 123 449. Écartés : compression
  par LLM / codecs synthétisés par fichier (impossible rapide
  en Python ordinaire, seuil d'impossibilité), UltraDelta
  (quantification, pas sans perte au bit près), Elf/Chimp
  (séries temporelles flottantes, territoire ALP déjà couvert
  pour le décimal). v2.1 : reconnaissance par entropie
  d'exposant sur 4 Kio répartis (6 hypothèses BF16/FP16/FP32 x
  LE/BE, seuils 3,6/3,4 bits), départage de <= 3 hypothèses
  proches par taille Huffman réelle sur 32/64 Kio (l'estimation
  par entropie de plans prenait BF16 pour FP32 : 136 620
  contre 133 470), garde-fou <= 95 % du zlib-6 brut échantillon
  sinon voie v2.0 inchangée ; transformée BF16 signe+mantisse
  recombinés + octet exposant, FP16/FP32 plans sans delta,
  noyau Huffman seul par règle. Ablation no_exp = v2.0 exacte
  (octet pour octet, 15 corpus contre le code sauvegardé).
  Corpus construits (poids gaussiens simulés, aucun vrai modèle
  testé), roundtrip exact : BF16 200 000 -> 133 470 (no_exp
  158 912, zip-6 158 897, bz2-9 139 531, lzma-9e 144 492 ;
  17,4 ms contre 28,3 no_exp), BF16 BE idem, BF16 sparse 50 %
  91 582 (no_exp 106 215, bz2-9 85 581 devant), FP16 169 591
  (no_exp 184 467, bz2-9 179 650), FP32 400 000 -> 335 812
  (no_exp 371 075, bz2-9 380 599, lzma-9e 369 224), FP32 sinus
  326 618 (lzma-9e 225 800 loin devant : structure temporelle
  non exploitée) ; contrôles prix ALP/records/texte/code/
  aléatoire inchangés en taille, capteur int16 inchangé mais
  +~3 ms de détection rejetée. Détail exp_results.md. Limites :
  corpus construits, longueur multiple de la largeur exigée,
  pas de FP64/FP8, échantillon réparti, petits fichiers
  (< ~24 Kio) rejetés par le coût des tables Huffman.
  Familles connues (ZipNN/DFloat11, plans d'octets, Huffman),
  nouveauté non démontrée. Rien publié sur GitHub, aucun
  déploiement cette passe. Prochaine piste : flux latéraux
  typés UUID + horodatages ISO dans texte/logs/JSON
  (LogLite/CLP/LogReducer), puis contexte grammatical,
  Canterbury/Silesia.

- 2026-12-24 v2.0 : regroupement JSON par clé/position (limite
  mesurée de v1.9, une seule technique). Les entiers de mêmes
  décimales mais de rôles différents se mélangeaient (id
  séquentiel + compte aléatoire, lat + lon) et le delta du
  groupe mélangé détruisait chaque régularité. Groupe =
  (contexte, décimales), contexte = suffixe du segment de
  squelette précédant le nombre après la dernière virgule ou
  accolade ('"lat":' contre '"lon":', '[' contre '' pour les
  tuples, '' tableau plat), redérivé par le décodeur depuis le
  squelette, sans parseur JSON complet. Garde-fous : contexte
  <= 48 octets, groupe propre si >= 16 valeurs, <= 80
  contextes, débordement fusionné ; si aucun e n'a deux
  groupes, format v1.9 sans contexte (+4 à +8 octets mesurés
  sinon). Ablation no_jsonkey = v1.9 exacte (octet pour octet
  contre le code sauvegardé), anciens fichiers v1.9 lus.
  Corpus construits, roundtrip exact : id/compte 407 203 ->
  33 494 (v1.9 52 290, zip-6 85 038, lzma-9e 52 832),
  ts/id/compte 527 517 -> 31 618 (v1.9 51 542), marche+
  aléatoire 2dp 358 276 -> 33 490 (v1.9 51 914), tuples
  [lat,lon] 289 987 -> 83 328 (v1.9 ne déclenchait pas :
  120 733), capteurs 609 654 -> 56 490 (v1.9 58 534),
  lat/lon 469 998 -> 80 686 (v1.9 82 814), clés uniques
  253 154 -> 34 098 (v1.9 34 702) ; corpus v1.9 où les
  décimales séparaient déjà : égalité exacte ; contrôles
  inchangés. Détail jsonkey_results.md. Coût compression
  ~+25 % contre v1.9. Limites : corpus construits, contexte
  local (pas de chemin de clés), positions de tuple > 1
  fusionnées, échantillon de tête inchangé. Familles connues
  (colonnaire par champ, squelette + flux par rôle),
  nouveauté non démontrée. Rien publié, aucun déploiement
  cette passe (local seulement). Prochaine piste : contexte
  grammatical, Canterbury/Silesia, vitesse du parse texte.
- 2026-12-24 v1.9 : nombres décimaux JSON (prolongement mesuré
  de v1.8 ; le contrôle json_nombres de csv_results.md restait à
  100 006). Même entier caché, en JSON : scan regex en C
  consommant d'abord les chaînes (échappements compris, chiffres
  dans les chaînes jamais touchés), nombres canoniques hors
  chaînes regroupés par décimales, placeholder par groupe dans
  un squelette littéral octet pour octet, entiers x10^-e en
  plans (bruts/delta zigzag à l'entropie), noyau lzma-0 par
  règle. Exceptions littérales : exponentielle, -0/-0.00,
  zéros de tête, +1/.5/1., > 12 décimales, très grands entiers.
  Déclenché seulement si JSON plausible ({ ou [, hors chaînes
  structure/true/false/null seulement), échantillon de tête
  concluant (part >= 12 %, pas entiers-seuls < 27 % : logs
  ts/ms 23 % rejetés sans parse complet), plein fichier
  >= 15 % numérique et estimation échantillon <= 90 % (garde-fou
  comme CSV, logs ratio 1,29 contre gains 0,07-0,77) ; ablation
  no_json = v1.8 exacte (vérifiée octet pour octet sur les
  corpus CSV). Corpus JSON construits, roundtrip exact :
  ts/prix/mesure 483 984 -> 43 134 (no_json 100 006, zip-6
  105 218), mixte nom/prix/mesure 601 916 -> 43 326 (no_json
  98 906), coordonnées 5dp 470 003 -> 82 850 (no_json 136 714),
  tableau prix 206 730 -> 66 546, marche prix 140 001 -> 209,
  entiers id/compte 407 209 -> 52 334, décimales variées
  400 746 -> 48 822, exceptions 5 % + chaînes 664 396 ->
  42 322, document pretty 403 844 -> 43 218 ; contrôles
  chaînes numériques/logs/CSV/texte/code inchangés, aucun faux
  déclenchement. Détail json_results.md. Limites : corpus
  construits, regroupement par décimales seulement (pas par
  clé), échantillon de tête, parse Python par jeton
  (~115 ms contre ~30 ms no_json sur ces corpus). Familles
  connues (pseudodécimal, squelette + flux, colonnaire),
  nouveauté non démontrée. Rien publié sur GitHub, aucun
  déploiement MoodSync cette passe (local seulement).
  Prochaine piste : regroupement par clé/position pour les
  entiers de rôles différents, contexte grammatical,
  Canterbury/Silesia, vitesse du parse texte (CSV/JSON).
- 2026-12-24 v1.8 : CSV décimal (piste retenue en v1.7). Même
  entier caché qu'ALP, en texte : délimiteur reconnu (; tab | , ou
  colonne unique, départagé au score numérique d'échantillon — la
  virgule décimale française imite un délimiteur), format
  majoritaire par colonne (>= 80 %), champs canoniques remplacés
  par un placeholder dans un squelette littéral (en-tête, texte,
  exceptions, vides octet pour octet), entiers x10^-e par colonne
  en plans (bruts/delta zigzag à l'entropie des plans), noyau par
  règle (lzma-0, mesuré devant zstd-3 en staging serveur), déclenché seulement si
  champs décimaux >= 20 % et payload nettement gagnant, ablation
  no_csv = v1.7. Corpus CSV construits, roundtrip exact :
  mixte nom;prix;mesure 483 745 -> 85 990 (no_csv 161 624, zip-6
  161 708), coordonnées 5dp 346 683 -> 107 322 (no_csv 162 470),
  prix FR 2 col 255 745 -> 79 210 (no_csv 117 938), dot-comma
  413 427 -> 105 230 (no_csv 187 062), exceptions 5 % 83 834
  (no_csv 159 376), marche prix 140 000 -> 205 (no_csv 9 849) ;
  contrôles JSON/guillemets/texte/code/logs inchangés, aucun faux
  déclenchement. Détail csv_results.md. Limites : corpus construits,
  pas de guillemets, décimales fixes par colonne, parse Python par
  champ (~3x plus lent que zip en compression). Familles connues
  (pseudodécimal en texte, colonnaire, squelette + flux),
  nouveauté non démontrée. Rien publié sur GitHub. Prochaine
  Déployé MoodSync /N3 (backup serveur
  ~/private-backups/n3-v18-csv-20261224-1351/, hash identique au
  local, page vérifiée CSV mixte 483 745 -> 85 990, retour cmp
  exact, ancien fichier v1.7 décompressé). Prochaine piste :
  contexte grammatical, Canterbury/Silesia, vitesse du parse CSV
  (regex C / SWAR).

- 2026-12-24 v1.7 : flottants décimaux ALP (piste retenue en v1.6).
  Reconnaissance sur échantillon réparti (128 valeurs, préfiltre C
  sur l'octet d'exposant, exposant décimal -12..12 choisi au coût
  estimé), entiers valeur x10^e en plans d'octets (bruts ou delta
  zigzag à l'entropie des plans), exceptions NaN/inf/-0.0/non
  décimal stockées, reconstruction vérifiée valeur par valeur,
  > 15 % d'exceptions = repli v1.6, ablation no_alp = v1.6.
  Prix float64 construits 160 000 -> 44 188 (no_alp 64 185, zip-6
  64 269), mesures 3dp 41 311 (no_alp 130 877, zip-6 65 390),
  coordonnées 5dp 55 198 (no_alp 102 632), float32 prix 80 000 ->
  44 160 (no_alp 62 770) ; sinus non décimal et contrôles
  records/code/aléatoire/exe inchangés. Détail alp_results.md.
  Déployé MoodSync /N3 (backup serveur
  ~/private-backups/n3-v17-alp-20261224-1231/, hash identique au
  local, page vérifiée prix 160 000 -> 44 188, retour cmp exact,
  ancien fichier v1.6 décompressé). Familles connues (ALP,
  pseudodécimal), nouveauté non démontrée. Rien publié sur GitHub.
  Prochaine piste : flottants décimaux en texte CSV, contexte
  grammatical, Canterbury/Silesia.

- 2026-12-24 v1.6 : surf intuitif par segments (demande d'Eri :
  articles/GitHub sélectionnés, contourner, surfer sur les structures).
  BtrBlocks retenu, ALP en piste, FSST/PAQ zappés. Segments 128 Kio
  classés par empreinte, surf si >= 2 classes, chaque segment par le
  reconnaisseur v1.5, garde-fou total réel contre v1.5 (ablation
  no_surf). Gradient+logs 461 264 -> 6 970 (v1.5 17 222, zip-6 17 207),
  records+floats+logs 104 010 contre 108 813, homogènes inchangés.
  Détail surf_results.md. Nouveauté non démontrée. Rien publié.

- 2026-12-24 v1.5 : reconnaisseur spécialisé (priorité d'Eri : rapide,
  reconnaître les structures, pas des dizaines de transformées
  coûteuses). Empreinte 8 Kio répartie (entropie, autocorrélation à
  décalage, répétitions longues, lignes-gabarits) -> une voie, un
  noyau par règle ; ancien tournoi gardé en variante `trial` (ablation).
  Records 765 -> 413, aléatoire 24,9 -> 1,2 ms, image/audio même taille
  ~2x plus vite, exe réel 424 474 -> 238 020 ; limite libc taille
  (236 294 contre 213 162 trial, 2x plus vite). Détail
  recognizer_results.md. Déployé MoodSync /N3 (backup serveur
  ~/private-backups/n3-v15-recognizer-20261224-1142/, page vérifiée
  records/image/logs par cmp). Nouveauté non démontrée. Rien publié.

- 2026-12-24 v1.4 : reconnaissance de structure (direction d'Eri :
  structures mal exploitées par les autres moteurs). Texte encodé
  hex/base64/PEM reconnu sur échantillon, décodé, puis cascade moteur
  rapide complet sur le contenu réel (double encodage défait) ;
  accepté seulement si ré-encodage canonique identique octet pour
  octet. PEM BMP construit 1 062 446 -> 7 213 (zip-6 280 666,
  ablation no_unwrap 155 086), hex records 512 001 -> 629,
  base64 code gelé 326 570 -> 63 570 (zip-6 106 237), double
  base64 69 004 -> 8 127 ; base64 aléatoire ~zip, texte/code
  inchangés, CRLF non reconnu. Détail unwrap_results.md.
  Nouveauté non démontrée. Rien publié.

- 2026-12-24 v1.3 : score global de choix de prédicteur (expérience
  n°3 d'Eri), une technique. Mode 11 : construction sans-croisé
  comparée au total réel (élagage score x2), col_arith8 auto
  112 -> 91. Sélection mode 10 : estimation du total sur échantillon
  16 Kio contre meilleur candidat déjà calculé quand la sonde montre
  un potentiel sans déclencher ; gabarits auto 2 426 -> 1 298, logs
  rejeté par l'estimation (16 075 contre 5 782, +0,45 s), 38 autres
  corpus inchangés au octet. Ablation global_score=False = v1.2
  exacte, benchmark 40 corpus global_results.md. Nouveauté non
  démontrée. Rien publié, GitHub seulement quand Eri dira terminé et
  après validation.
- 2026-12-24 v1.2 : alignement libre (mode 10, expérience n°2) ;
  décalée 16 019 -> 8 491, inversée 16 006 -> 8 639, gabarits forcé
  1 298 mais auto 2 426 (garde de sonde, levée en v1.3). Détail
  align_results.md. Rien publié.
- 2026-12-23 v1.0 : relations à trois sources (mode 11, types 10-13),
  proposition d'Eri expérience n°1, une technique. Somme signée
  C=A+B-D / XOR / combinaison p*y+q*z+r*w+c (stride <= 16 pour lin3)
  de trois colonnes antérieures, découverte par signatures de paires,
  criblage 24 positions, plafond 256 évaluations/colonne, sécurité =
  minimum avec no_three (v0.9 exact) et no_two (v0.8 exact), sonde
  trois-sources (~85 ms sans relation). col_trois8 auto 32 007 ->
  16 754, mix3 16 762, xor3 16 759, lin3 16 756, bruitée 17 874,
  mixte trois 16 788 ; quatre sources limite assumée (32 007) ; auto
  inchangé sur les 8 corpus habituels. Ablation complète
  relation_results.md. Nouveauté non démontrée. Rien publié, GitHub
  seulement quand Eri dira terminé et après validation.
- 2026-12-23 v0.9 : relations à deux sources (mode 11, types 6-9),
  une technique. Somme/différence/XOR/combinaison p*y+q*z+c de deux
  colonnes antérieures, criblage 24 positions, sécurité = minimum avec
  la construction no_two (v0.8 exact). col_somme8 auto 32 007 ->
  16 765, diff 16 770, xor2 16 772, lin2 16 767, somme bruitée 5 %
  17 869, mixte 16 779 ; trois sources limite assumée (32 007) ; auto
  inchangé sur les 8 corpus habituels, no_two = chiffres v0.8 exacts.
  Ablation complète relation_results.md. Nouveauté non démontrée.
  Rien publié, GitHub seulement quand Eri dira terminé et après
  validation.
- 2026-12-23 v0.8 : relations entre colonnes (mode 11), une technique.
  Colonnes d'enregistrements prédites entre elles (affine/add/XOR) ou
  en progression verticale, choix sur échantillon + seuil 0,7, sonde
  de signatures. col_affine16 auto 16 785 (classiques ~64 000),
  col_arith8 112, col_bruit8 17 402, binaire structuré auto
  6 546 -> 5 224, série arithmétique 1 955 -> 1 280 ; somme de deux
  colonnes non découverte, sonde rate les gabarits. Ablation complète
  relation_results.md. Nouveauté non démontrée. Rien publié, GitHub
  seulement quand Eri dira terminé et après validation.
- 2026-12-23 v0.7 : mode 10 relations entre blocs (signatures
  normalisées add/XOR/affine, zones éloignées, seuil d'acceptation
  mesuré, sonde dédiée), puis signatures partielles tronquées
  8 octets en boucle : copies affine/add/XOR éloignées 16 000 ->
  ~8 450 là où gzip/lzma/bz2 restent ~16 000 ; bruité 5 % auto
  16 006 -> 11 784/11 973, copie diluée 40 007 -> 33 385, auto
  répétitif 115 -> 109, inchangé ailleurs ; faux candidats partiels
  neutralisés (seuil renforcé + comparaison partielle/exacte, temps
  mode 10 ~x2) ; copie décalée/inversée limites mesurées. Ablation
  et benchmarks dédiés (relation_results.md, results.md). Nouveauté
  non démontrée (familles prédictives connues). Rien publié, GitHub
  seulement quand Eri dira terminé et après validation.
- 2026-12-23 v0.6 : plan d'Eri, intégration sans technique nouvelle.
  Sélectif+gain devient le mode 9 combiné (mots/octets/sélectif, plus
  petit total), référence texte 16 453 reproduite exactement ; entré
  dans la sélection auto sous la sonde, `effort="max"` de validation
  (ne bat la sonde sur aucun des 8 corpus). Fusions incrémentales
  exactes (mêmes fusions que le rescanning, assertion partout) :
  mode 8 forcé texte 21,3 -> 3,1 s. Corpus code gelé (60 436),
  markdown français gelé ajouté, Canterbury/Silesia non testés
  (absents en local, support prêt). Auto inchangé. Rien publié,
  GitHub seulement quand Eri dira terminé et après validation.
- 2026-12-23 v0.1 : 4 modes, premier benchmark honnête.
- 2026-12-23 v0.2 : adaptation rapide, contexte BWT optionnel, skipgrammes
  (marginal), stride+BWT (gros gain binaire), sonde de sélection, vitesse
  ×10–20, compatibilité v0.1. Recherche en arrière-plan toutes les 6 h.
  **Ne pas publier sur GitHub tant qu'Eri n'a pas dit que c'est terminé.**
- 2026-12-23 v0.5 : élagage des fusions (mode 8), gain marginal mesuré
  (delta entropique exact - 16 bits dictionnaire + bonus 0/1), élimination
  des candidates <= 0, recalcul après chaque fusion. Élagage sans
  reclassement catastrophique ; choix au gain = grammaire améliorée sur
  6 corpus sur 7 (logs -7,6 %, répétitif auto 130 -> 115), binaire
  +0,4 % après correction par le bonus. Sélectif+gain découvert en
  ablation (texte 16 453), pas encore intégré. Rien publié.
- 2026-12-23 v0.4 : dictionnaire sélectif GRAMMAR_SELECTIVE (mode 7),
  gain marginal estimé + grille de seuils mesurée, flux littéral BWT
  (la variante épelée est mesurée perdante sur texte/code). Meilleure
  grammaire sur texte/code/binaire/petit texte, auto inchangé, ablation
  dédiée. Compatibilité v0.1/v0.2/v0.3 par fixtures. Rien publié.
- 2026-12-23 v0.3 : dictionnaire de grammaire compressé (plain / BWT
  récursif / front-coding trié + BWT, plus petit gagne), `inspect()`,
  benchmark avec temps compression+décompression et décomposition
  dictionnaire/en-têtes, `ablation.py` (codec forcé, auto sans chaque
  mode, composants). Texte grammaire-mots+skip 25 641 → 17 562 ;
  auto inchangé sauf répétitif 128 → 130 (cadrage). Compatibilité
  v0.1/v0.2 vérifiée par fixtures.

- 2026-12-23 v1.1 : moteur rapide adaptatif (mode 12), demande d'Eri :
  s'adapter automatiquement image/texte/etc, nouvelle architecture,
  ultra rapide, au moins aussi rapide que zip. Sonde/classification,
  transformées SWAR, noyau C stdlib choisi sur échantillon, blocs
  parallèles. Mesuré vs zip-6 (fast_results.md) : image BMP/PNM -31,8 %
  de taille, audio WAV -26,3 %, records -99 %, déjà-compressé stocké
  immédiat, texte/code ~zip en taille et temps du même ordre (même
  famille deflate, honnête), code XL parallèle plus rapide que zip.
  Décompression image/audio plus lente que zip (inverse delta SWAR) :
  limite assumée. Aucune invention revendiquée. Déployé sur
  MoodSync /N3 (défaut rapide, effort max = recherche relations).

## v4.5 — auto rapide d'abord (26 décembre 2026)

Voir speed_results.md : mode 12 d'abord dès 16 Kio,
sonde bz2-9 3x256 Kio, tournoi si gain estimé > 5 %,
gardes relations/colonnes si ratio > 0,30 (critique
v4.5 corrigée et re-mesurée sur code gelé). Ablation
fast_first=False = v4.4 exacte. 10/14 corpus en
14-171 ms contre 0,8-21,5 s ; 4/14 tournoi inchangé
en taille ; zstd-3 toujours plus rapide en pur.

## v4.6 — noyau BWT rapide (26 décembre 2026)

Voir bwtfast_results.md : SA clé combinée radix,
arithmétique inlinée, sonde de variante bornée/
élargie, ablation fast_bwt=False = v4.5 exacte,
critique v4.6 corrigée et re-mesurée. Code Python
x2,3 plus rapide à taille égale ; tournoi et
décompression mode 1 encore en secondes.

## v4.7 — candidat bz2-9 en C + garde ELF (26 décembre 2026)

Voir bz2cand_results.md : bz2-9 entier avant le
tournoi Python, rendu sans tournoi si gain >= 5 %
et sondes négatives ; garde ELF par estimation
colonnes répartie 2x4 Kio (openssl indépendant
161 s -> ~1 s, même taille) ; ablation
bz2_candidate=False = v4.6 exacte ; critique
v4.7 corrigée et re-mesurée (estimation bon
marché, disabled_modes, max contient rapide+bz2,
régressions de taille dites : chemins mélangés
+12,8 %, prose +6,9 %, code +1,8 % contre
vitesse x7-x19). lzma-9e devant sur ELF,
zstd-3 plus rapide en pur, Canterbury/Silesia
absents, nouveauté non démontrée, rien publié,
aucun déploiement.

## v4.8 — candidat noyau lzma-6 sondé (26 décembre 2026)

Voir lzma6_results.md : en auto/max (jamais effort
rapide), le corps déjà transformé par le rapide
(front-coding, BCJ, flux typés, brut) est sondé en
8x8 Kio répartis, noyau actuel contre lzma-6 sur le
même corps ; gain d'échantillon >= 2 % et estimation
pouvant battre le meilleur candidat connu (bz2
calculé avant, marge 20 %) -> plein lzma-6 un seul
flux (codec 9 nouveau, anciens décodeurs ne le
lisent pas), gardé si gain final >= 1 %. Ablation
lzma6_candidate=False = v4.7 exacte octet pour
octet. Critique indépendante corrigée et re-mesurée
(gardes sur le payload rapide v4.7 : régression
stride+texte +167 % avant correction ; plafond
bz2 ; gain final minimal ; tid 7/8 exclus ; codec
inconnu = erreur propre). Mesuré 26 corpus (réels
système + construits étiquetés + indépendants +
Silesia officiel entier xml/reymont, MD5 vérifié ;
Canterbury officiel en 503, non testé) : 13/26
plus petits, 0 régression, total -4,8 % ; chemins
triés 91 056 (-11,3 %, bat lzma-9e), changelogs
52 210 (-14,2 %), ELF bash/openssl/libc -9 à
-10 % (bat lzma-9e), CSV trié -25,5 %, code
335 026 (-3,1 %, lzma-9e 334 460 encore devant) ;
Silesia xml/reymont égalité v4.7 (bz2 gagne,
upgrade écarté par le plafond), ooffice tournoi
137 s et surf exclu (limites). Temps auto en
hausse là où lzma-6 paie (x2-3), 13/26 à gain nul
pour +981 ms cumulées. Suite complète verte, CLI
cmp OK. Familles connues (LZMA, sélecteur OpenZL/
GPX), nouveauté non démontrée. Rien publié, aucun
déploiement, v1.8 reste en ligne. Prochaine piste :
budget temps du tournoi (ooffice), candidat surf,
contexte grammatical, Canterbury.

## v4.9 — candidat lzma-6 brut sondé sur surf (27 décembre 2026)

Voir surf49_results.md : le surf (tid 8) était exclu
de l'upgrade v4.8 ; segmenter détruit les répétitions
longues entre segments. Si le rapide surfe, sonde
4x32 Kio lzma-6 contre bz2-9 sur le même échantillon,
plein lzma-6 brut (tid 0 codec 9) si gain échantillon
>= 5 % et estimation < 3x meilleur candidat connu,
rendu si gain final >= 1 %. Sortie sans tournoi si
gain >= 5 % contre rapide et bz2 et gardes
relations/colonnes/stride/grammaire rejettent
(compromis taille/temps assumé). Ablation
surf_lzma6_candidate=False = v4.8 exacte octet pour
octet. Critique indépendante corrigée et re-mesurée
(sonde comparative : extrapolation 8x8 Kio ratait
gradient+logs estimé 11 881 réel 2 532 ; garde ELF
incluant le candidat ; estimations durcies).
Mesuré 32 corpus, 3 surfants, tous en gain : Silesia
ooffice entier 2 426 841 en 6,8 s (tournoi 137 s
mesuré v4.8, autre run ; rapide surf 2 919 217,
bz2-9 2 862 526, lzma-9e 2 427 224, zstd-19
2 598 906), gradient+logs construit 2 553 (ablation
2 903, lzma-9e 2 364 devant), alterné logs/records
construit 27 962 (ablation 140 299, lzma-9e 23 228
devant) ; 29/31 autres inchangés, inertes par
construction. Classiques devant sur 16/32, zstd-3
bien plus rapide en pur, Canterbury non testé,
nouveauté non démontrée. Suite verte avant v4.9 +
test v4.9 ciblé vert, CLI cmp OK. Rien publié, aucun
déploiement, v1.8 reste en ligne. Prochaine piste :
budget temps du tournoi accepté (stride24 10,6 s),
contexte grammatical, Canterbury, surfants réels
held-out.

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
- 2026-12-27 v5.1 : budget tournoi (OpenZL sélecteur budgété retenu ;
  SA-IS/partDNA/RLCSA et neural écartés, contourner le BWT Python).
  En auto >= 1 Mio avec candidat C fort déjà calculé
  (bz2-9/lzma-6/delta+lzma-6 <= 98 %), sauter BWT/grammaire/stride
  Python ; relations/colonnes seulement si portes réparties
  promettent un gain net ; max garde tout, ablation
  tournament_budget=False = v5.0 exacte. 42 corpus : mr Silesia
  974 s -> 11,9 s pour +3,4 % de taille, x-ray 279 s -> 10,1 s
  pour +0,9 %, seules régressions ; held-out mozilla/nci/samba/
  webster première lecture (49,2/8,3/19,1/8,5 s, tailles au niveau
  bz2/lzma-6, lzma-6 brut devant sur nci/webster) ; budget engagé
  sur 6/42 lignes. Critique indépendante corrigée : estimation de
  tête seule vetoait relations+prose construit (+63,9 %) et
  colonnes stride24+patchs (+33,4 %, aussi en sortie anticipée) ;
  portes réparties les autorisent (261 724 = ablation ;
  308 398 contre ablation 411 538), mr reste veto. Borne honnête :
  +3,4 % mesuré, pas un plafond ; temps auto non borné (pile C,
  modes autorisés). Classiques devant 24/42 (lzma-6 brut inclus),
  Canterbury toujours non testé, nouveauté non démontrée. Détail
  budget51_results.md. Rien publié, aucun déploiement. Prochaine
  piste : pile C mozilla/samba (49/19 s), candidat lzma-6 brut
  sondé (affine géant stocké contre lzma-6 2 097 964), contexte
  grammatical, Canterbury.
- 2026-12-27 v5.2 : répétitions longues exactes (sélection par
  sonde 2026-12-20, OpenZL sélecteur, zstd --long/dedup retenus ;
  neural/FFT-dict/SeqCDC écartés). Constat : sonde échantillon
  lzma-6/bz2-9 aveugle sur nci/webster (ratio 1,09-1,14 alors
  que plein lzma-6 gagne 1,85 %/0,18 % ; plein partout refusé,
  12,5 s/43,4 s) ; copie affine géante + répétition exacte à
  2 Mio stockée 2 597 160 contre lzma-6 brut 2 097 964.
  Une technique : 31 aiguilles de 1 Kio bytes.find à distance
  >= 1 Mio, porte >= 2 hits, fichier >= 1,25 Mio, plafond
  > 8 %, plein lzma-6 brut (dict 64 Mio si > 8 Mio) si
  < 99 % du plafond ; ablation = v5.1 exacte. 46 corpus :
  4 gains (affine -19,2 %, affine décalée -19,2 %, aléatoire
  dup -33,3 %, libc+bash+libc construit depuis fichiers réels
  -4,0 %), 0 régression de taille, classiques devant 28/46.
  Critique corrigée : candidat exclu du budget fort v5.1
  (+6,25 % hors défaut avant), double plein lzma-6 supprimé
  (texte_dup 1 831 -> 1 410 ms), docstring corrigée.
  Limites : aucun gain réel (Silesia 0/12, nci/webster
  inchangés), candidat = lzma-6 brut + en-tête, falaises
  distance/taille/copie éditée mesurées, Canterbury 503.
  Nouveauté non démontrée. Détail long52_results.md.
  Rien publié, aucun déploiement. Prochaine piste : pile C
  mozilla/samba, contexte grammatical, Canterbury.
- 2026-12-27 v5.3 : arbitrage surf/plain par estimation
  stratifiée (OpenZL/BtrBlocks retenus ; grammaire
  contexte, threads C et chunks lzma parallèles mesurés
  perdants écartés). Le rapide payait surf+plain entiers
  (mozilla 6,8+3,1 s, plain gagne) ; >= 4 Mio : plain
  d'abord, estimation surf 6 segments/classe pondérés,
  surf sauf si estimation >= 1,02 plain, pas de sonde
  si picks > nseg/3, max sans sonde. 22 corpus (12
  Silesia entiers + 10 construits) : tailles identiques
  à l'ablation partout, sonde décisive sur 9 fichiers ;
  rapide mozilla 9,84 -> 3,75 s, samba 4,32 -> 1,82 s,
  auto mozilla 50,0 -> 45,1 s (lzma-6 plein domine) ;
  surf-gagnants plus lents (ooffice +0,25 s rapide).
  Critique corrigée : alterne tronqué 4 Mio +9,9 %
  avant garde picks, bande < 2 % sacrifiée avant seuil
  1,02, ablation cascade hex, mécanisme delta/plafond.
  Classiques devant en taille sur la plupart des
  Silesia, Canterbury non testé, nouveauté non
  démontrée. Détail surf53_results.md. Rien publié,
  aucun déploiement. Prochaine piste : pile C restante
  (bz2 plein quand lzma-6 gagne), contexte grammatical.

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

- 2026-12-30 v6.6 : solides separes dict/lit/tok du
  meilleur corps index tid 28 (3 blocs meme codec,
  plus petit gagne). 24 corpus : 3 gains en echantillon
  (dickens 2 768 304, reymont 1 237 071, nci
  1 449 666), 21 inchanges, 0 regression, aucun gain
  held-out, classique devant 13/24, plus lent.
  Detail split66_results.md.
- 2026-12-30 v6.7 : codec par partie du split index
  (dict/jetons <= 4 Mio autre codec bz2-9/lzma-6,
  litterales bz2 alterne seulement <= 16 Mio, tid 29
  si mixte, split sous plafond proche <= 2 % ; oracles
  Re-Pair/bitmap perdants ecartes, Canterbury
  inaccessible jusqu'au 5 janvier 2027 annonce).
  Ablation partcodec=False = v6.6 exacte (27 corpus).
  4 gains (nci 1 442 251, reymont 1 236 180, dickens
  -4, construit -187), 23 egalites dont held-out
  sao/samba/ooffice/osdb/x-ray, 0 regression, aucun
  gain held-out, classique devant 16/27, plus lent
  (paye-rejete xml/x-ray nommes). Critique corrigee
  (decodeur tid 29 durci). Detail
  partcodec67_results.md. Aucun deploiement.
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
- 2027-01-01 v7.4 : porte colonnes sous budget par
  pente (columns_slope_candidate defaut ; oracle
  porte UTF-8 negatif sur vrai francais 98,7 %
  imprimable, piste abandonnee ; pivot defaut test
  v5.1 rouge : records arithmetiques auto 12111
  contre 102 mode 11, veto fenetres 4 Kio frais
  fixes). Raffinement pente fenetres appariees
  4/16 Kio si meilleur < 2 % taille, ablation False
  = v7.3 exacte (32 corpus), aucun nouveau tid.
  1 gain construit records 12111 -> 102, 31
  egalites, 0 regression, variante records non
  calibree egalite 1699, classique devant 16/32.
  Temps 348,4 s contre 309,6 (mode 11 plein records
  39,9 s, decompression 4,1 s) : plus petit, plus
  lent sur ce cas, cout nul hors regime. Critique
  tres dure integree : sortie anticipee < 2 %
  routee par la porte (records 100k 86 contre 2009),
  porte memoisee, plancher gain 512, fenetres
  pleines, estimateur x52 nomme, test v7.4, CLI
  cmp OK, suite complete non re-verifiee. Aucun
  gain reel/held-out, nouveaute non demontree.
  Detail slope74_results.md. Aucun deploiement,
  rien publie. Prochaine piste : preflate, contexte
  grammatical, Canterbury 5 jan 2027.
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
