# N3 — 5 dernières versions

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
  deflate 1M -> 4M si payload >= 1 Mio (oracle 26
  flux reels 21 header-only, plafond bloquait
  mr/ooffice/osdb/reymont + index.html Joyfun
  3,13M tokens ZIP stocke ; preflate famille,
  neuronal ecartes, Canterbury 5 jan). Ablation
  False = v7.4 exacte 36 corpus, aucun nouveau
  tid/codec. 3 gains conteneurs reels calibration
  (32 bruts inertes) : ZIP Joyfun 3020465 ->
  2523929, gzip-9 reymont 1820826 -> 1319470,
  silesia.zip 68182744 -> 56256957 (ablation
  59193145), 33 egalites, 0 regression, classique
  devant 16/36, comp x2-8, decomp 7-54 s. Critique
  integree : comparaison en flux, budget global
  24M/fichier, negatifs/held-out re-mesures.
  Detail header75_results.md. Rien deploye,
  nouveaute non demontree.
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
