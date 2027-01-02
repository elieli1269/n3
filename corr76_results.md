# v7.6 — corrections de tokens bornées (samba) + parse deflate rapide

## Littérature / exploration

Preflate (preflate-rs, docs.rs) relu : prédicteur zlib
rejoué + corrections CABAC. Ici pas de re-jeu du
chercheur de matches : corrections statiques bornées
seulement, acceptées si la divergence mesurée est
petite. StateSMix/cmx (context-mixing neuronal, ~2 000
tok/s ou 1,3 h/Go) écartés : trop lents en Python
ordinaire. Canterbury toujours absent en local
(dossier vide), annoncé 5 janvier 2027.

Oracle, corrigé après critique très dure : le premier
oracle (hash de segment à poids d'indice absolu,
`oracle76c.py`) annonçait 2,13M tokens divergents sur
samba — faux. Mesure exacte (`oracle76e.py`, segments
entre synchros d'offset, comparaison exacte) : samba
ne diverge de la prédiction zlib-6 que de **6 segments,
6 tokens réels contre 24 prédits, 24 octets bruts**,
premier écart au token 1 574 993, blob de corrections
58 octets. Aucun paramètre testé ne reproduit samba
(niveaux 1-9, memLevel 7/8/9 au niveau 6, stratégies
au niveau 6, chunking 64K/256K/1M sans flush).
sao/x-ray sont en fait exacts au niveau 6 (déjà
déballés, pas un plafond de tokens).

## Techniques (deux switches séparés, ablations exactes)

1. `token_corr_candidate` (défaut, auto/max) : codes
   segment 201+paramètre. Si le header-only échoue et
   que le premier écart de tokens est tardif
   (>= 8 192 tokens identiques, payload >= 8 Kio), un
   seul essai sur le paramètre au premier écart le plus
   tardif : segments divergents entre synchros
   d'offset (fusion écarts <= 2), tokens réels stockés
   tels quels. Bornes : segments <= 2 048, tokens réels
   <= 16 384, blob <= min(256 Kio, payload/4).
   Acceptation seulement si ré-émission sous les
   en-têtes originaux == payload à l'octet près.
   Décodeur durci (couverture brute égale des deux
   côtés, comptes bornés, ntok vérifié), dispatch
   conteneur/PNG/PDF, codes filtrés 214-216 rejetés
   hors PNG comme 114-116.
2. `fast_parse_candidate` (défaut) : parse deflate à
   table de consultation 10 bits + registre de bits
   bulk, cache borné des tables (128 entrées, purge
   complète ; critique : sans cache, un flux à 20 000
   petits blocs statiques rendait le rapide 1,27x plus
   lent que le lent), table distances construite au
   premier match. Même contrat que le parse bit à bit
   v7.5 conservé (`_deflate_parse_slow`) : équivalence
   fuzz 221 valides / 1 123 rejets identiques ici,
   26 538 comparaisons sans divergence par la critique
   indépendante. Tailles identiques par construction.

Ablations : `token_corr_candidate=False` = header-only
v7.5 (parse rapide) ; les deux False = v7.5 exacte en
compression (assert octet pour octet sur 8/9 corpus,
silesia.zip excepté : taille v7.5 connue 56 256 957
reproduite par l'ablation corrections). Décompression
toujours rapide, sans interrupteur (critique) :
l'équivalence des parseurs est porteuse pour les
anciens blobs. Rapide (effort fast) inchangé.

## Mesuré (corr76_benchmark.py, roundtrip exact)

9 corpus, temps 1 passe (bruit démontré sur petits
corpus, ordres de grandeur seulement) :

- **reel_zip_silesia 68 182 744 -> 54 726 741**
  (ablation corrections 56 256 957, **-1 530 216,
  -2,72 %** : samba déballé, payload 5 446 199
  remplacé par brut + 58 o de corrections dans le
  solide ; gzip-9 67 980 443, bz2-9 68 384 330,
  lzma-6 67 957 796, zstd-3 68 113 485, zstd-19/
  lzma-9e non mesurés à cette taille). Compression
  204,5 s contre 179,7 (parse prédit + marche de
  divergence samba), décompression 35,4 contre 27,6
  (samba déballé coûte parse+ré-émission).
- 8 autres corpus : tailles identiques à l'ablation
  (joyfun 2 523 929, gzip-9 reymont 1 319 470,
  changelog 407 282, PNG hero 1 718 060 stocké,
  contrôles inchangés). Coût corrections payé-rejeté
  ~0,25-0,35 s sur joyfun/reymont/PNG hero.
- Classique mesuré devant sur les 3 contrôles texte/
  code (bz2-9 de 21-22 o) ; N3 devant sur logs et
  tous les conteneurs mesurés.
- Parse micro-bench (min de 3, entrées silesia.zip) :
  rapide 1,18-4,12 s contre lent 3,94-15,81 s,
  **x3,25 a x4,51** ; petits blocs 20k : 0,40 contre
  7,49 s (x19, cache). Bout-en-bout décompression
  joyfun 4,39 s (ablation double-off compression
  34,8 s contre 14,3) : le prochain goulot est
  `_deflate_reencode`, pas le parse. Aucune claim de
  vitesse contre zstd en pur : N3 reste beaucoup plus
  lent, c'est un gain interne.

Test v7.6 ciblé vert (équivalence parse, expected/
counter, corrections synthétiques code 201+,
petits blocs, gzip CLI -9) ; suite complète non
re-vérifiée. Familles connues (preflate/precomp,
tables Huffman), nouveauté non démontrée. Aucun
déploiement MoodSync, jamais YouTube.

## Prochaine piste

Ré-émission deflate rapide (reencode par token =
goulot décompression), corrections sur flux à premier
écart plus précoce si bornes tenues, contexte
grammatical, Canterbury dès le 5 janvier 2027.
