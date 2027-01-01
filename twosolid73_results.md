# v7.3 — comparaison bornée des deux solides : REJETÉE en défaut

## Littérature / exploration

FSST+ (thèse UvA-VU 2025, préfixes partagés, DICT FSST+
parfois devant zstd sur colonnes préfixées) et OptFSST
(VLDB 2026, encodage optimal par DP) retenus en veille ;
contexte-mixing type PAQ/HELICASE et codecs appris
écartés (trop lents en Python ordinaire, ~0,25 Mo/s
annoncé pour HELICASE). Canterbury toujours absent en
local, annoncé 5 janvier 2027. Piste choisie dans la
liste v7.2 : comparaison des deux solides bornée.

## Technique testée (une seule, aucun nouveau format)

`lzma_twosolid_candidate` : sur les sites déjà couverts
par litctx v7.1 (upgrade, surf, littérales index split
dont partcodec i=1), solides 256 Kio..16 Mio, on paie un
second solide lzma-6 lc4/lp0/pb2 et on garde le plus
petit réel contre le choix v7.1 (preset 6 ou lc4/pb0
texte), égalité = base. Ablation False = comportement
livré v7.1 exacte octet pour octet (30 corpus contre
code v7.2 sauvegardé). Sites non couverts : corps index
non-split, front-code, dictionnaire/jetons du split,
long_repeat, delta/conteneurs. Rapide inchangé.

## Mesuré (twosolid73_benchmark.py, roundtrip exact)

30 corpus (mêmes que v7.1/v7.2), candidat forcé True :
**1 gain, 29 égalités, 0 régression**.

- silesia_ooffice 2 426 841 -> 2 418 225 (−8 616),
  exactement le gain oracle72 : confirmation de
  plomberie, pas validation indépendante (label
  *_heldout hérité faux, oracle72 a mesuré ooffice/
  sao/samba/osdb/x-ray en plein). Taux de capture
  oracle : 1 gain réalisé sur ~9 gains bruts prédits
  (osdb/nci/webster/mr/mozilla/x-ray non réalisés :
  bz2/index gagne, borne 16 Mio, littérales ≠ brut).
- Temps total 341,0 s contre 302,6 ablation (+12,7 %,
  1 passe, bruit sur les petites lignes) ; pires cas à
  zéro gain : osdb +73 %, sao +62 %, mr +53 %,
  prefixes +48 %, x-ray +39 %. 35,1 s des 38,4 s
  supplémentaires payées sur des égalités.
- Classique mesuré devant 15/30 (plancher : lzma-9e
  non mesuré sur gros Silesia ; et lzma-6 lc4/pb2 pur
  fait 2 418 200 sur ooffice, 25 octets devant N3 —
  l'en-tête). zstd-3 reste beaucoup plus rapide en pur.

## Décision (critique indépendante très dure intégrée)

Candidat **rejeté en défaut** : défaut False aux deux
signatures, comportement livré = v7.1 octet pour octet,
code gardé pour reproduire le benchmark. Motifs :
gain de calibration unique, coût temps disproportionné
contre la priorité vitesse d'Eri, alt payé même quand
la base perd déjà largement contre bz2 (pas de porte
plafond), borne par solide et non par fichier.

Corrections de critique intégrées : « jamais pire »
restreint au niveau solide (un plafond abaissé peut
rejeter un meilleur candidat surf, régression finale
possible, 0 observée ≠ preuve) ; ablation litctx
corrigée (litctx=False ne reproduit v7.0 que si
twosolid=False aussi) ; docstring benchmark réécrite ;
test v7.3 ajouté et vert (dont ancien décodeur v7.2
sur le solide alt, bornes, rapide inchangé) ; suite
complète non re-vérifiée (échec v5.1 connu). Après le
flip du défaut, hash JSON et ligne reel_n3py périmés,
29 autres lignes valides. Nouveauté non démontrée
(réglage LZMA classique). Aucun déploiement MoodSync,
jamais YouTube. GitHub : snapshot préparé, repo
toujours absent sous elieli1269 (relaunch avec Eri
présent pour approuver).

## Prochaine piste

Twosolid seulement en effort max avec porte plafond
(alt si base à ~1 % du meilleur candidat) et/ou
restriction non-texte, mesuré dédié ; sinon porte
UTF-8 documentée, corrections preflate, contexte
grammatical, Canterbury dès le 5 janvier 2027.
