# N3 — 5 dernières versions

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
