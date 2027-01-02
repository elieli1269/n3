#!/usr/bin/env python3
"""
N3 v1.2 (alignement libre + moteur rapide adaptatif v1.1 + N3 Original) — prototype de compression SANS PERTE (recherche, pas une invention prouvée).

Idées combinées (toutes connues, assemblage expérimental) :
  1. Inspiration Colibri Core : encodage en "classes" — les motifs fréquents
     reçoivent les petits identifiants (idée proche de Huffman), et on cherche
     des motifs (n-grammes) fréquents dans les données.
  2. Fusion itérative de la paire adjacente la plus fréquente
     (famille BPE / Re-Pair / compression par grammaire).
  3. Transformée de Burrows-Wheeler + Move-To-Front + RLE des zéros
     (famille bzip2), comme mode alternatif.
  4. Codage arithmétique adaptatif d'ordre 0 (range coder 32 bits) en sortie.
  5. Le compresseur essaie plusieurs modes et garde le plus petit,
     en-tête compris. Mode "stocké" si rien ne gagne (données aléatoires).

Format : magic b"N3\\x09" + 1 octet de mode + varint(longueur) + payload.
Modes : 0=stocké, 1=BWT (contexte optionnel), 2=grammaire-mots,
3=grammaire-octets, 4=mots+skipgrammes, 5=octets+skipgrammes,
6=transposition par stride + BWT (enregistrements de taille fixe),
7=dictionnaire sélectif, 8=fusions élaguées (mots/octets),
9=combiné sélectif+gain (mots/octets/sélectif, plus petit total),
10=relations entre blocs (identité/+constante/XOR/affine a*x+b, y compris
éloignés, découverts par signatures normalisées exactes et partielles,
alignement libre décalé/inversé v1.2),
12=rapide adaptatif (sonde+transformée+noyau C+parallèle, effort="fast"),
11=relations entre colonnes (enregistrements de stride S : chaque colonne
prédite par une autre colonne a*x+b/+constante/XOR, par DEUX colonnes
antérieures (somme/différence/XOR, ou p*y+q*z+c à petits coefficients,
v0.9), par TROIS colonnes antérieures (somme signée type C=A+B-D, XOR,
ou p*y+q*z+r*w+c à petits coefficients, v1.0), ou par sa propre
progression verticale delta/affine ; résidu BWT).
Les fichiers v0.1 à v0.9 (magics N3\\x01..N3\\x08) restent décompressibles.

v1.2 (24/12/2026, expérience n°2 du plan d'Eri) — UNE technique :
alignement libre dans le mode 10. Les copies décalées (décalage non
multiple de la taille de bloc, limite mesurée v0.7 : rel_affine_decalee
auto 16 019, stocké) et inversées (rel_copie_inversee auto 16 006,
stocké) deviennent découvrables : index glissant de signatures
normalisées de fenêtres de 8 octets (+constante/XOR/affine, et les
mêmes sur fenêtres inversées), à chaque position jusqu'à 256 Kio
(pas 2/4 au-delà, plafond de recherche), candidats vérifiés sur le
bloc entier au seuil renforcé 0,35 (comme les signatures partielles),
au plus 6 candidats évalués par bloc, descripteur = type 9-14 +
distance en octets (varint) + constante ou (a,b). Garde-fou : la
construction alignement est comparée au plus petit total réel à la
construction sans alignement (comportement v1.1 exact, variante
full+noalign ; no_shift/no_reverse = ablation par famille), donc pas
de régression de taille, seulement du temps. Sonde étendue : si la
sonde alignée échoue et que les données sont sinon incompressibles
(ratio zlib > 0,85 — mesuré : sans cette garde, code/binaire
déclencheraient sur leurs gabarits répétés, taux vérifié 0,22/0,40,
pour payer le mode 10 sans gagner), une sonde glissante (index pas 8,
candidats vérifiés sur 32 octets) déclenche si > 10 % des blocs sont
expliqués par une référence décalée/inversée. Familles connues :
références LZ à distance quelconque, delta binaire, motifs inversés
type grammaire ; aucune invention revendiquée. Chiffres et ablation :
align_results.md.

v1.0 (23/12/2026, proposition d'Eri, expérience n°1) — UNE technique :
relations à trois sources entre colonnes (extension du mode 11), le
trou mesuré en v0.9 (col_trois8 : colonne = somme de trois autres,
32 007, non découverte). Chaque colonne peut en plus être prédite par
trois colonnes antérieures : somme signée s1*y+s2*z+s3*w+c (mod 256,
type C=A+B-D ; type 10 si tous les signes sont +, type 11 sinon),
XOR y^z^w^c (type 12), ou combinaison p*y+q*z+r*w+c à petits
coefficients (type 13, |p|,|q|,|r| <= 8, résolus mod 256 depuis des
quadruplets de lignes quand le déterminant est impair ; cherchée
seulement pour stride <= 16, le nombre de triplets explosant au-delà).
Les candidats somme signée/XOR ne sont pas énumérés triplet par
triplet : signatures normalisées sur 4 fenêtres de 8 positions de
l'échantillon, table des sommes signées de paires de colonnes, et
recherche de la signature manquante (une fenêtre propre suffit, donc
le bruit à 5 % laisse passer). Évaluation sur l'échantillon entier,
même seuil d'acceptation 0,7, pénalité de score pour le descripteur
plus long, et seulement si le meilleur candidat une/deux sources
n'explique pas déjà quasi parfaitement la colonne. Garde-fou hérité :
la construction trois-sources est comparée au plus petit total réel
aux constructions sans trois sources (comportement v0.9) et sans deux
sources (v0.8), donc le mode 11 ne peut pas régresser en taille par
rapport à v0.9, seulement coûter du temps ; no_fallback retire ces
comparaisons (ablation), no_three = v0.9 exact. Sonde étendue : si
aucun stride ne passe le seuil, une passe trois-sources (signatures
de paires + lin3 stride <= 16) cherche les relations trois sources
pures, invisibles aux signatures une/deux sources. Familles connues :
prédicteurs multi-références, régression linéaire modulaire ; aucune
invention revendiquée. Ablation et chiffres : relation_results.md.

v0.9 (23/12/2026) — UNE technique : relations à deux sources entre
colonnes (extension du mode 11), le trou mesuré en v0.8 (col_somme8 :
colonne = somme de deux autres, 32 007, non découverte). Chaque colonne
peut en plus être prédite par deux colonnes antérieures : somme
y+z+c, différence y-z+c, XOR y^z^c (mod 256, constante = mode du
résidu échantillon), ou combinaison p*y+q*z+c à petits coefficients
(|p|,|q| <= 8, résolus mod 256 depuis des triplets de lignes quand le
déterminant est impair). Candidats criblés sur 24 positions réparties
de l'échantillon (désaccords <= moitié, sortie anticipée), évalués sur
l'échantillon entier, même seuil d'acceptation 0,7, pénalité de score
pour le descripteur plus long. Garde-fou mesuré depuis v0.7/v0.8 (un
prédicteur au score local peut dégrader le BWT global) : la
construction deux-sources est comparée au plus petit total réel à la
construction sans deux sources (variante no_two = comportement v0.8
exact), donc le mode 11 ne peut pas régresser en taille, seulement
coûter du temps ; no_fallback retire cette comparaison (ablation).
Sonde étendue : signatures normalisées fenêtrées (4 fenêtres de
4 lignes) cherchant une paire dont la signature somme/différence/XOR
égale celle de la colonne, tolérant le bruit (une fenêtre propre
suffit). Familles connues : prédicteurs multi-références, filtres
type PNG (Paeth combine déjà deux voisins), codage prédictif
linéaire ; aucune invention revendiquée. Ablation et chiffres :
relation_results.md (corpus col_*).

v0.8 (23/12/2026) — UNE technique : relations entre colonnes (mode 11),
le trou mesuré en v0.7 (série arithmétique, champs corrélés d'un même
enregistrement). Le fichier est vu comme des enregistrements de stride
S ; chaque colonne est prédite soit par une colonne antérieure
(+constante, XOR constante, affine a*x+b mod 256), soit par sa propre
progression verticale (delta constant, affine sur la valeur précédente).
Le prédicteur est choisi sur échantillon (384 lignes réparties) au score
de résidu, accepté seulement sous le seuil 0,7 x échantillon (sinon
littéral, comme le seuil du mode 10 : une relation faible détruit la
structure que le BWT aurait exploitée) ; résidus concaténés colonne par
colonne + descripteurs, chacun en BWT. Sonde de signatures de colonnes
pour l'auto. Familles connues : filtres prédictifs type PNG, delta de
colonnes type formats colonnaires ; l'assemblage découverte+seuil+sonde
est l'expérience, aucune invention revendiquée. Ablation et chiffres :
relation_results.md (corpus col_*).

v0.7 (23/12/2026) — relations entre blocs (mode 10) + signatures
partielles : chaque bloc est prédit depuis un bloc antérieur (voisin ou
éloigné) par identité, +constante, XOR constante ou affine a*x+b
mod 256, ou par règle interne (suite arithmétique, delta) ; seuls le
résidu et un descripteur par bloc sont stockés, chacun en BWT. Les
candidats éloignés sont trouvés par signatures normalisées invariantes
par la relation ; la boucle a ajouté les signatures tronquées à
8 octets (relations bruitées/diluées que la signature exacte rate),
avec seuil d'acceptation renforcé pour les candidats partiels et
comparaison des constructions partielle/exacte au plus petit total
réel. Sonde de déclenchement mesurée (exact/tronqué + garde ratio).
Familles connues : codage prédictif/delta, filtres PNG, delta binaire,
transformées avant LZ ; l'assemblage est l'expérience, aucune
invention revendiquée. Détail et ablation : relation_results.md.

v0.6 (23/12/2026, plan d'Eri) — intégration, pas de technique nouvelle :
le meilleur résultat v0.5 (dictionnaire sélectif v0.4 + fusions au gain
v0.5, forcé en ablation : 16 453 octets sur le texte français, reproduit
exactement avant intégration) devient le mode 9, comparé aux autres
modes par la sélection automatique et retenu seulement s'il produit le
plus petit total. La sonde de sélection ne lance la grammaire que si
très répétitif ou petit fichier ; effort="max" compare tous les modes
(validation : mesure ce que la sonde écarte). Vitesse : les fusions
(fréquence et élaguées) utilisent un index incrémental de paires
(liste chaînée + comptes maintenus) qui reproduit exactement les mêmes
fusions que le rescanning v0.5, départage des égalités compris
(compte décroissant, puis première occurrence) ; l'ancien rescanning
est conservé en référence pour l'ablation (merge_pairs_rescan,
merge_pairs_pruned_rescan).

v0.3 (23/12/2026) — UNE seule technique ajoutée, priorité d'Eri :
dictionnaire de grammaire compressé. L'en-tête grammaire (vocabulaire +
fusions + skipgrammes) n'est plus stocké en clair par défaut : le
compresseur essaie (0) clair, (1) BWT récursif de l'en-tête sérialisé,
(2) vocabulaire trié + front-coding puis BWT récursif (mots seulement),
et garde le plus petit, en-tête de fichier compris dans la taille totale.
Aucune autre technique nouvelle dans cette passe ; les variantes forcées
(dict_codec=...) servent aux tests d'ablation.

v0.2 (23/12/2026, recherche) :
  - modèle arithmétique à adaptation rapide (incrément 32, oubli par
    rééchelonnage) : le gain le plus gros mesuré, voir README ;
  - contexte optionnel sur les symboles BWT (classe du symbole précédent) ;
  - skipgrammes façon Colibri : motifs A ? B avec un trou d'un symbole,
    le symbole du trou étant codé dans le contexte du motif ;
  - suffix array en radix sort, sélection de mode par sonde (échantillon
    zlib + répétition de mots) pour ne plus payer les modes perdants.

Usage : python3 n3.py compress|decompress entrée sortie
"""
import heapq
import math
import re
import sys
import zlib
from collections import Counter

MAGIC = b"N3\x0a"
MAGIC_V9 = b"N3\x09"
MAGIC_V8 = b"N3\x08"
MAGIC_V7 = b"N3\x07"
MAGIC_V6 = b"N3\x06"
MAGIC_V5 = b"N3\x05"
MAGIC_V4 = b"N3\x04"
MAGIC_V3 = b"N3\x03"
MAGIC_V2 = b"N3\x02"
MAGIC_V1 = b"N3\x01"
MAX_MERGES = 384
MIN_PAIR_COUNT = 3
# Modèle adaptatif v0.2 : adaptation rapide, incrément selon la taille
# d'alphabet (petit alphabet BWT -> oubli rapide gagnant ; grand alphabet
# grammaire -> adaptation lente). v0.1 : inc=1 partout.
MODEL_CAP = 16384
# v4.6 : noyau BWT rapide a sortie identique (SA radix numpy +
# arithmetique inlinee). fast_bwt=False dans compress() =
# comportement v4.5 exact (ablation). Drapeau module, usage
# sequentiel (pas de concurrence sur le meme processus).
import threading as _threading
_FAST_BWT_LOCAL = _threading.local()


def _fast_bwt() -> bool:
    return getattr(_FAST_BWT_LOCAL, "value", True)


def _set_fast_bwt(value: bool) -> bool:
    old = _fast_bwt()
    _FAST_BWT_LOCAL.value = value
    return old


def model_inc(alphabet: int) -> int:
    return max(2, min(32, 8192 // max(1, alphabet)))


# ---------------------------------------------------------------- varint
def put_varint(out: bytearray, n: int) -> None:
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return


def get_varint(data: bytes, pos: int):
    n = shift = 0
    while True:
        b = data[pos]
        pos += 1
        n |= (b & 0x7F) << shift
        if not (b & 0x80):
            return n, pos
        shift += 7


# ------------------------------------------------- codage arithmétique adaptatif
class AdaptiveModel:
    """Fréquences adaptatives d'ordre 0 (arbre de Fenwick), rééchelonnées."""

    def __init__(self, alphabet: int, inc: int = None, cap: int = MODEL_CAP):
        self.alphabet = alphabet
        self.inc = model_inc(alphabet) if inc is None else inc
        self.cap = cap
        self.freq = [1] * alphabet
        self.total = alphabet
        self._rebuild()

    def _rebuild(self):
        n = self.alphabet
        self.tree = [0] * (n + 1)
        for i, f in enumerate(self.freq, 1):
            self.tree[i] += f
            j = i + (i & -i)
            if j <= n:
                self.tree[j] += self.tree[i]

    def _add(self, sym: int, delta: int):
        i = sym + 1
        n = self.alphabet
        while i <= n:
            self.tree[i] += delta
            i += i & -i

    def _prefix(self, sym: int) -> int:
        """Somme des fréquences des symboles < sym."""
        i, acc = sym, 0
        while i > 0:
            acc += self.tree[i]
            i -= i & -i
        return acc

    def update(self, sym: int) -> None:
        self.freq[sym] += self.inc
        self._add(sym, self.inc)
        self.total += self.inc
        if self.total >= self.cap:
            self.freq = [(f + 1) >> 1 for f in self.freq]
            self.total = sum(self.freq)
            self._rebuild()

    def cum(self, sym: int):
        lo = self._prefix(sym)
        return lo, lo + self.freq[sym]

    def find(self, scaled: int):
        """Symbole dont l'intervalle contient scaled, + son cum bas."""
        idx, bit = 0, 1 << (self.alphabet.bit_length())
        while bit:
            nxt = idx + bit
            if nxt <= self.alphabet and self.tree[nxt] <= scaled:
                scaled -= self.tree[nxt]
                idx = nxt
            bit >>= 1
        sym = idx  # nombre de symboles entièrement avant -> index 0-based
        return sym, self._prefix(sym)


TOP = 1 << 32
HALF = 1 << 31
QUARTER = 1 << 30


def _arith_encode_fast(symbols, alphabet, ctx_fn, nctx, inc, cap):
    """v4.6 : arith_encode inlinee (modele Fenwick sans appels
    de methodes par symbole). Sortie octet pour octet
    identique a arith_encode v4.5."""
    inc_v = model_inc(alphabet) if inc is None else inc
    freqs = [[1] * alphabet for _ in range(nctx)]
    trees = []
    for _ in range(nctx):
        tree = [0] * (alphabet + 1)
        for i in range(1, alphabet + 1):
            tree[i] += 1
            j = i + (i & -i)
            if j <= alphabet:
                tree[j] += tree[i]
        trees.append(tree)
    totals = [alphabet] * nctx
    out = bytearray()
    bitbuf = bitcnt = 0
    low, high, pending = 0, TOP - 1, 0
    for i, sym in enumerate(symbols):
        c = ctx_fn(symbols, i) if ctx_fn else 0
        freq, tree, total = freqs[c], trees[c], totals[c]
        # prefix(sym)
        lo_c, j = 0, sym
        while j > 0:
            lo_c += tree[j]
            j -= j & -j
        hi_c = lo_c + freq[sym]
        rng = high - low + 1
        high = low + (rng * hi_c) // total - 1
        low = low + (rng * lo_c) // total
        # update(sym)
        freq[sym] += inc_v
        j = sym + 1
        while j <= alphabet:
            tree[j] += inc_v
            j += j & -j
        total += inc_v
        if total >= cap:
            freq = [(f + 1) >> 1 for f in freq]
            freqs[c] = freq
            total = sum(freq)
            tree = [0] * (alphabet + 1)
            for ii, f in enumerate(freq, 1):
                tree[ii] += f
                jj = ii + (ii & -ii)
                if jj <= alphabet:
                    tree[jj] += tree[ii]
            trees[c] = tree
        totals[c] = total
        while True:
            if high < HALF:
                bit = 0
            elif low >= HALF:
                bit = 1
                low -= HALF
                high -= HALF
            elif low >= QUARTER and high < 3 * QUARTER:
                pending += 1
                low -= QUARTER
                high -= QUARTER
                low = (low << 1) & 0xFFFFFFFF
                high = ((high << 1) | 1) & 0xFFFFFFFF
                continue
            else:
                break
            # emit(bit) + pending bits opposes
            b = bit
            for _ in range(pending + 1):
                bitbuf = (bitbuf << 1) | b
                bitcnt += 1
                if bitcnt == 8:
                    out.append(bitbuf)
                    bitbuf = bitcnt = 0
                b = 1 - bit
            pending = 0
            low = (low << 1) & 0xFFFFFFFF
            high = ((high << 1) | 1) & 0xFFFFFFFF
    pending += 1
    bit = 0 if low < QUARTER else 1
    b = bit
    for _ in range(pending + 1):
        bitbuf = (bitbuf << 1) | b
        bitcnt += 1
        if bitcnt == 8:
            out.append(bitbuf)
            bitbuf = bitcnt = 0
        b = 1 - bit
    if bitcnt:
        out.append(bitbuf << (8 - bitcnt))
    return bytes(out)


def arith_encode(symbols, alphabet: int, ctx_fn=None, nctx: int = 1,
                 inc: int = None, cap: int = MODEL_CAP) -> bytes:
    """ctx_fn(symbols, i) -> contexte du symbole i (défaut : ordre 0)."""
    if _fast_bwt():
        return _arith_encode_fast(symbols, alphabet, ctx_fn, nctx,
                                  inc, cap)
    models = [AdaptiveModel(alphabet, inc, cap) for _ in range(nctx)]
    out = bytearray()
    bitbuf = 0
    bitcnt = 0
    low, high, pending = 0, TOP - 1, 0

    def emit(bit):
        nonlocal pending, bitbuf, bitcnt
        # bit suivi de `pending` bits opposés, empaquetés en octets
        for b in (bit,) + (1 - bit,) * pending:
            bitbuf = (bitbuf << 1) | b
            bitcnt += 1
            if bitcnt == 8:
                out.append(bitbuf)
                bitbuf = 0
                bitcnt = 0
        pending = 0

    for i, sym in enumerate(symbols):
        model = models[ctx_fn(symbols, i) if ctx_fn else 0]
        lo_c, hi_c = model.cum(sym)
        rng = high - low + 1
        high = low + (rng * hi_c) // model.total - 1
        low = low + (rng * lo_c) // model.total
        model.update(sym)
        while True:
            if high < HALF:
                emit(0)
            elif low >= HALF:
                emit(1)
                low -= HALF
                high -= HALF
            elif low >= QUARTER and high < 3 * QUARTER:
                pending += 1
                low -= QUARTER
                high -= QUARTER
            else:
                break
            low = (low << 1) & 0xFFFFFFFF
            high = ((high << 1) | 1) & 0xFFFFFFFF
    pending += 1
    emit(0 if low < QUARTER else 1)
    if bitcnt:
        out.append(bitbuf << (8 - bitcnt))
    return bytes(out)


def _arith_decode_fast(data, count, alphabet, ctx_fn, nctx, inc, cap):
    """v4.6 : arith_decode inlinee, symboles identiques."""
    inc_v = model_inc(alphabet) if inc is None else inc
    freqs = [[1] * alphabet for _ in range(nctx)]
    trees = []
    for _ in range(nctx):
        tree = [0] * (alphabet + 1)
        for i in range(1, alphabet + 1):
            tree[i] += 1
            j = i + (i & -i)
            if j <= alphabet:
                tree[j] += tree[i]
        trees.append(tree)
    totals = [alphabet] * nctx
    total_bits = len(data) * 8
    pos = 0
    low, high, code = 0, TOP - 1, 0
    for _ in range(32):
        bit = 0
        if pos < total_bits:
            bit = (data[pos >> 3] >> (7 - (pos & 7))) & 1
        pos += 1
        code = (code << 1) | bit
    symbols = []
    top_bit = 1 << (alphabet.bit_length())
    for i in range(count):
        c = ctx_fn(symbols, i) if ctx_fn else 0
        freq, tree, total = freqs[c], trees[c], totals[c]
        rng = high - low + 1
        scaled = ((code - low + 1) * total - 1) // rng
        # find(scaled)
        idx, bitmask = 0, top_bit
        sc = scaled
        while bitmask:
            nxt = idx + bitmask
            if nxt <= alphabet and tree[nxt] <= sc:
                sc -= tree[nxt]
                idx = nxt
            bitmask >>= 1
        sym = idx
        acc, j = 0, sym
        while j > 0:
            acc += tree[j]
            j -= j & -j
        lo_c, hi_c = acc, acc + freq[sym]
        high = low + (rng * hi_c) // total - 1
        low = low + (rng * lo_c) // total
        freq[sym] += inc_v
        j = sym + 1
        while j <= alphabet:
            tree[j] += inc_v
            j += j & -j
        total += inc_v
        if total >= cap:
            freq = [(f + 1) >> 1 for f in freq]
            freqs[c] = freq
            total = sum(freq)
            tree = [0] * (alphabet + 1)
            for ii, f in enumerate(freq, 1):
                tree[ii] += f
                jj = ii + (ii & -ii)
                if jj <= alphabet:
                    tree[jj] += tree[ii]
            trees[c] = tree
        totals[c] = total
        symbols.append(sym)
        while True:
            if high < HALF:
                pass
            elif low >= HALF:
                low -= HALF
                high -= HALF
                code -= HALF
            elif low >= QUARTER and high < 3 * QUARTER:
                low -= QUARTER
                high -= QUARTER
                code -= QUARTER
            else:
                break
            low = (low << 1) & 0xFFFFFFFF
            high = ((high << 1) | 1) & 0xFFFFFFFF
            bit = 0
            if pos < total_bits:
                bit = (data[pos >> 3] >> (7 - (pos & 7))) & 1
            pos += 1
            code = ((code << 1) & 0xFFFFFFFF) | bit
    return symbols


def arith_decode(data: bytes, count: int, alphabet: int, ctx_fn=None,
                 nctx: int = 1, inc: int = None, cap: int = MODEL_CAP):
    if _fast_bwt():
        return _arith_decode_fast(data, count, alphabet, ctx_fn,
                                  nctx, inc, cap)
    models = [AdaptiveModel(alphabet, inc, cap) for _ in range(nctx)]
    total_bits = len(data) * 8
    pos = 0

    def next_bit():
        nonlocal pos
        if pos >= total_bits:
            pos += 1
            return 0
        b = (data[pos >> 3] >> (7 - (pos & 7))) & 1
        pos += 1
        return b

    low, high, code = 0, TOP - 1, 0
    for _ in range(32):
        code = (code << 1) | next_bit()
    symbols = []
    for i in range(count):
        model = models[ctx_fn(symbols, i) if ctx_fn else 0]
        rng = high - low + 1
        scaled = ((code - low + 1) * model.total - 1) // rng
        sym, acc = model.find(scaled)
        lo_c, hi_c = acc, acc + model.freq[sym]
        high = low + (rng * hi_c) // model.total - 1
        low = low + (rng * lo_c) // model.total
        model.update(sym)
        symbols.append(sym)
        while True:
            if high < HALF:
                pass
            elif low >= HALF:
                low -= HALF
                high -= HALF
                code -= HALF
            elif low >= QUARTER and high < 3 * QUARTER:
                low -= QUARTER
                high -= QUARTER
                code -= QUARTER
            else:
                break
            low = (low << 1) & 0xFFFFFFFF
            high = ((high << 1) | 1) & 0xFFFFFFFF
            code = ((code << 1) & 0xFFFFFFFF) | next_bit()
    return symbols


# ---------------------------------------------------------------- BWT
def suffix_array(symbols):
    """SA par doublement. numpy si disponible (rapide), sinon Python pur."""
    n = len(symbols)
    if n == 0:
        return []
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None and n > 2000:
        rank = np.array(symbols, dtype=np.int64)
        sa = np.arange(n)
        k = 1
        while True:
            second = np.full(n, -1, dtype=np.int64)
            idx = sa + k
            valid = idx < n
            second[valid] = rank[idx[valid]]
            if _fast_bwt():
                # v4.6 : cle combinee unique + argsort stable
                # (radix sur entiers) au lieu de lexsort.
                # Meme SA, mesure x2 a x6,6 plus rapide.
                key = rank[sa] * (n + 1) + (second + 1)
                sa = sa[np.argsort(key, kind="stable")]
            else:
                sa = sa[np.lexsort((second, rank[sa]))]
            first = rank[sa]
            sec = np.full(n, -1, dtype=np.int64)
            idx = sa + k
            valid = idx < n
            sec[valid] = rank[idx[valid]]
            diff = np.empty(n, dtype=bool)
            diff[0] = False
            diff[1:] = (first[1:] != first[:-1]) | (sec[1:] != sec[:-1])
            newrank = np.empty(n, dtype=np.int64)
            newrank[sa] = np.cumsum(diff)
            rank = newrank
            if rank[sa[-1]] == n - 1:
                return sa.tolist()
            k <<= 1
    sa = list(range(n))
    rank = list(symbols)
    k = 1
    while True:
        sa.sort(key=lambda i: (rank[i], rank[i + k] if i + k < n else -1))
        tmp = [0] * n
        for i in range(1, n):
            a, b = sa[i - 1], sa[i]
            tmp[b] = tmp[a] + ((rank[a], rank[a + k] if a + k < n else -1) <
                               (rank[b], rank[b + k] if b + k < n else -1))
        rank = tmp
        if rank[sa[-1]] == n - 1:
            return sa
        k <<= 1


def bwt_encode(data: bytes):
    """BWT avec sentinelle 0, symboles = octet+1. Retourne (L, primary)."""
    n = len(data)
    symbols = [b + 1 for b in data] + [0]
    sa = suffix_array(symbols)
    last = [symbols[i - 1] for i in sa]  # i=0 -> sentinelle en fin (cyclique)
    primary = sa.index(0)
    return last, primary


def bwt_decode(last, primary: int) -> bytes:
    n = len(last)
    if n == 0:
        return b""
    counts = Counter(last)
    starts, total = {}, 0
    for b in sorted(counts):
        starts[b] = total
        total += counts[b]
    occ = Counter()
    t = [0] * n
    for i, b in enumerate(last):
        t[starts[b] + occ[b]] = i
        occ[b] += 1
    out = bytearray()
    idx = primary
    for _ in range(n):
        idx = t[idx]
        sym = last[idx]
        if sym:
            out.append(sym - 1)
    return bytes(out)


def _prev_class_ctx(symbols, i):
    if i == 0:
        return 0
    p = symbols[i - 1]
    return 0 if p <= 1 else 1 if p <= 5 else 2 if p <= 20 else 3


def mode_bwt_compress(data: bytes, use_context: bool = True,
                      inc: int = None) -> bytes:
    """use_context/inc : interrupteurs d'ablation (défauts = v0.2)."""
    last, primary = bwt_encode(data)
    table = list(range(257))
    mtf = []
    for b in last:
        i = table.index(b)
        mtf.append(i)
        if i:
            table.pop(i)
            table.insert(0, b)
    symbols, run = [], 0
    for v in mtf:
        if v == 0:
            run += 1
        else:
            while run:
                run -= 1
                symbols.append(run & 1)
                run >>= 1
            symbols.append(v + 1)
    while run:
        run -= 1
        symbols.append(run & 1)
        run >>= 1
    # Deux variantes : ordre 0, et contexte = classe du symbole précédent.
    # On garde la plus petite (1 octet de drapeau).
    if _fast_bwt() and use_context and len(symbols) >= 2000:
        # v4.6 : choix de variante par sonde distribuee
        # 4 fenetres, un seul encodage complet ensuite
        # (le double encodage dominait le temps du tournoi).
        # Critique v4.6 : sonde bornee a n_sym//8 par
        # fenetre (sinon elle ralentit les petits appels),
        # et double encodage complet si la marge de la
        # sonde est < 2 % (erreur de sonde non bornee).
        n_sym = len(symbols)
        w = min(16384, max(256, n_sym // 8))
        sample = []
        for s in sorted({0, n_sym // 3, 2 * n_sym // 3,
                         max(0, n_sym - w)}):
            sample += symbols[s:s + w]
        p = len(arith_encode(sample, 258, inc=inc))
        q = len(arith_encode(sample, 258, _prev_class_ctx, 4,
                             inc=inc))
        if abs(p - q) < 0.02 * max(p, q) and n_sym > 131072:
            # Marge faible : sonde elargie 4x64 K avant de
            # choisir (critique v4.6 : erreur de sonde non
            # bornee sur sequence adverse ; le double
            # encodage complet annulait le gain vitesse,
            # marges reelles mesurees 0,05-0,67 %).
            w2 = min(65536, n_sym // 2)
            sample2 = []
            for s in sorted({0, n_sym // 3, 2 * n_sym // 3,
                             max(0, n_sym - w2)}):
                sample2 += symbols[s:s + w2]
            p = len(arith_encode(sample2, 258, inc=inc))
            q = len(arith_encode(sample2, 258,
                                 _prev_class_ctx, 4, inc=inc))
        if q < p:
            best_flag = 1
            best = arith_encode(symbols, 258, _prev_class_ctx, 4,
                                inc=inc)
        else:
            best_flag = 0
            best = arith_encode(symbols, 258, inc=inc)
    else:
        plain = arith_encode(symbols, 258, inc=inc)
        best_flag, best = 0, plain
        if use_context and len(symbols) >= 2000:
            ctx = arith_encode(symbols, 258, _prev_class_ctx, 4,
                               inc=inc)
            if len(ctx) < len(best):
                best_flag, best = 1, ctx
    payload = bytearray()
    payload.append(best_flag)
    put_varint(payload, primary)
    put_varint(payload, len(symbols))
    payload += best
    return bytes(payload)


def mode_bwt_decompress(payload: bytes, orig_len: int, version: int = 2,
                        inc: int = None) -> bytes:
    if version == 1:
        # v0.1 : pas de drapeau, MTF sur 256 valeurs, modèle inc=1, L en octets
        primary, pos = get_varint(payload, 0)
        count, pos = get_varint(payload, pos)
        symbols = arith_decode(payload[pos:], count, 258, inc=1, cap=16384)
        mtf = _unrle(symbols)
        table = list(range(256))
        last = bytearray()
        for i in mtf:
            b = table[i]
            last.append(b)
            if i:
                table.pop(i)
                table.insert(0, b)
        # ancien décodeur cyclique sans sentinelle
        n = len(last)
        counts = Counter(last)
        starts, total = {}, 0
        for b in sorted(counts):
            starts[b] = total
            total += counts[b]
        occ = Counter()
        t = [0] * n
        for i, b in enumerate(last):
            t[starts[b] + occ[b]] = i
            occ[b] += 1
        out = bytearray()
        idx = primary
        for _ in range(n):
            idx = t[idx]
            out.append(last[idx])
        return bytes(out)
    flag = payload[0]
    primary, pos = get_varint(payload, 1)
    count, pos = get_varint(payload, pos)
    if flag:
        symbols = arith_decode(payload[pos:], count, 258, _prev_class_ctx, 4,
                               inc=inc)
    else:
        symbols = arith_decode(payload[pos:], count, 258, inc=inc)
    mtf = _unrle(symbols)
    table = list(range(257))
    last = []
    for i in mtf:
        b = table[i]
        last.append(b)
        if i:
            table.pop(i)
            table.insert(0, b)
    return bwt_decode(last, primary)


def _unrle(symbols):
    mtf, run, mult = [], 0, 1
    for s in symbols:
        if s <= 1:
            run += (s + 1) * mult
            mult <<= 1
        else:
            if run:
                mtf.extend([0] * run)
                run, mult = 0, 1
            mtf.append(s - 1)
    if run:
        mtf.extend([0] * run)
    return mtf


# ------------------------------------------------- grammaire / classes (Colibri)
WORD_RE = re.compile(rb"[A-Za-z\xc0-\xff]+|[^A-Za-z\xc0-\xff]")


class _PairIndex:
    """Index incrémental des paires adjacentes d'une séquence (v0.6).

    Liste chaînée (sym/prv/nxt, le nœud fusionné garde l'indice du nœud
    gauche) + comptes et positions de paires maintenus à chaque fusion.
    top(k) reproduit l'ordre de Counter.most_common(k) du rescanning :
    compte décroissant, égalités départagées par la première occurrence
    dans la séquence courante (= plus petit indice de nœud gauche).
    Tas paresseux versionné pour les candidates ; les mises à jour d'une
    fusion sont groupées (touched) avant republication dans le tas."""

    def __init__(self, seq):
        self.sym = list(seq)
        n0 = len(self.sym)
        self.prv = [i - 1 for i in range(n0)]
        self.nxt = [i + 1 for i in range(n0)]
        if n0:
            self.nxt[-1] = -1
        self.pair_counts = {}
        self.pair_pos = {}
        self.pair_heap = {}
        self.pair_ver = {}
        self.cand_heap = []
        self.touched = set()
        for i in range(n0 - 1):
            pair = (self.sym[i], self.sym[i + 1])
            pos = self.pair_pos.get(pair)
            if pos is None:
                self.pair_pos[pair] = {i}
                self.pair_heap[pair] = [i]
                self.pair_counts[pair] = 1
            else:
                pos.add(i)
                self.pair_heap[pair].append(i)
                self.pair_counts[pair] += 1
        for pair in self.pair_pos:
            heapq.heapify(self.pair_heap[pair])
            self._push_cand(pair)

    def _pair_min(self, pair):
        heap = self.pair_heap[pair]
        pos = self.pair_pos[pair]
        while heap and heap[0] not in pos:
            heapq.heappop(heap)
        return heap[0] if heap else 1 << 62

    def _push_cand(self, pair):
        self.pair_ver[pair] = self.pair_ver.get(pair, 0) + 1
        heapq.heappush(self.cand_heap, (-self.pair_counts[pair],
                                        self._pair_min(pair),
                                        self.pair_ver[pair], pair))

    def _pair_remove(self, pair, i):
        pos = self.pair_pos.get(pair)
        if pos is None or i not in pos:
            return
        pos.discard(i)
        count = self.pair_counts[pair] - 1
        if count:
            self.pair_counts[pair] = count
            self.touched.add(pair)
        else:
            del self.pair_counts[pair]
            del self.pair_pos[pair]
            del self.pair_heap[pair]
            self.pair_ver[pair] = self.pair_ver.get(pair, 0) + 1
            self.touched.discard(pair)

    def _pair_add(self, pair, i):
        pos = self.pair_pos.get(pair)
        if pos is None:
            self.pair_pos[pair] = {i}
            self.pair_heap[pair] = [i]
            self.pair_counts[pair] = 1
        else:
            if i in pos:
                return
            pos.add(i)
            heapq.heappush(self.pair_heap[pair], i)
            self.pair_counts[pair] += 1
        self.touched.add(pair)

    def top(self, k):
        """k paires les plus fréquentes, ordre most_common exact."""
        candidates = []
        while self.cand_heap and len(candidates) < k:
            neg_count, _first, ver, pair = heapq.heappop(self.cand_heap)
            if self.pair_counts.get(pair) != -neg_count \
                    or self.pair_ver.get(pair) != ver:
                continue
            candidates.append((pair, -neg_count))
        for pair, count in candidates:
            heapq.heappush(self.cand_heap, (-count, self._pair_min(pair),
                                            self.pair_ver[pair], pair))
        return candidates

    def merge(self, a, b, new_id):
        """Fusionne toutes les occurrences non chevauchantes de (a, b),
        de gauche à droite. Retourne le nombre de remplacements."""
        positions = sorted(self.pair_pos[(a, b)])
        used = 0
        for left in positions:
            right = self.nxt[left]
            if right == -1 or self.sym[left] != a or self.sym[right] != b:
                continue  # chevauchement : déjà consommé
            prev_left = self.prv[left]
            if prev_left != -1:
                self._pair_remove((self.sym[prev_left], a), prev_left)
            self._pair_remove((a, b), left)
            next_right = self.nxt[right]
            if next_right != -1:
                self._pair_remove((b, self.sym[next_right]), right)
            self.sym[left] = new_id
            self.nxt[left] = next_right
            if next_right != -1:
                self.prv[next_right] = left
            self.sym[right] = -1
            self.nxt[right] = -2
            self.prv[right] = -2
            if prev_left != -1:
                self._pair_add((self.sym[prev_left], new_id), prev_left)
            if next_right != -1:
                self._pair_add((new_id, self.sym[next_right]), left)
            used += 1
        for pair in self.touched:
            if pair in self.pair_counts:
                self._push_cand(pair)
        self.touched.clear()
        return used

    def sequence(self):
        out = []
        if self.sym:
            i = 0
            while i != -1:
                out.append(self.sym[i])
                i = self.nxt[i]
        return out


def merge_pairs(seq, base_alphabet: int, max_merges=MAX_MERGES,
                min_pair_count=MIN_PAIR_COUNT):
    """Fusionne répétitivement la paire adjacente la plus fréquente
    (index incrémental v0.6, mêmes fusions que merge_pairs_rescan).
    Retourne (séquence finale, liste des fusions [(a,b), ...])."""
    index = _PairIndex(seq)
    merges = []
    next_id = base_alphabet
    n_seq = len(seq)
    for _ in range(max_merges):
        if n_seq < 2:
            break
        candidates = index.top(1)
        if not candidates or candidates[0][1] < min_pair_count:
            break
        pair = candidates[0][0]
        n_seq -= index.merge(pair[0], pair[1], next_id)
        merges.append(pair)
        next_id += 1
    return index.sequence(), merges


def merge_pairs_rescan(seq, base_alphabet: int, max_merges=MAX_MERGES,
                       min_pair_count=MIN_PAIR_COUNT):
    """Fusionne répétitivement la paire adjacente la plus fréquente.
    Retourne (séquence finale, liste des fusions [(a,b), ...])."""
    merges = []
    seq = list(seq)
    next_id = base_alphabet
    for _ in range(max_merges):
        if len(seq) < 2:
            break
        pair, cnt = Counter(zip(seq, seq[1:])).most_common(1)[0]
        if cnt < min_pair_count:
            break
        a, b = pair
        new_seq, i = [], 0
        while i < len(seq):
            if i + 1 < len(seq) and seq[i] == a and seq[i + 1] == b:
                new_seq.append(next_id)
                i += 2
            else:
                new_seq.append(seq[i])
                i += 1
        seq = new_seq
        merges.append(pair)
        next_id += 1
    return seq, merges


# --------------------------------------- élagage des fusions (v0.5, mode 8)
# Protocole d'Eri : mesurer le coût réel de chaque fusion, éliminer celles
# au gain nul ou négatif, recalculer après chaque élimination/fusion.
# Coût mesuré d'une candidate (a, b) remplaçant r occurrences réelles :
#   delta_séquence = variation exacte du coût entropique d'ordre 0 de la
#     séquence, B = N*log2(N) - somme(n_i*log2(n_i)), avant/après fusion ;
#   coût_dictionnaire = dict_bits (entrée de fusion dans l'en-tête
#     compressé, estimé ; grille testée en ablation) ;
#   gain_net = -delta_séquence - dict_bits + length_bonus * r.
# length_bonus (bits par symbole supprimé) valorise le raccourcissement de
# la séquence au-delà de l'entropie d'ordre 0 : sans lui (0), le modèle
# myope refuse les fusions "habilitantes" du binaire structuré (zéros
# groupés : 16 560 contre 13 398 en fréquence) ; avec 1 bit, le binaire
# revient à ~13 447 mais le texte perd ~120 octets. Aucune valeur ne
# domine partout : le mode 8 essaie (0, 1) et garde le plus petit total
# réel, comme la grille K du sélectif v0.4.
# criterion="gain" : on accepte la candidate au meilleur gain net parmi les
# topk paires les plus fréquentes, on élimine les autres ce tour-ci, puis
# on recalcule tout. criterion="freq" (ablation) : ancienne sélection par
# fréquence, mais arrêt dès que la paire la plus fréquente a un gain <= 0
# (élagage seul, sans reclassement) — mesuré très inférieur, voir README :
# la paire la plus fréquente (souvent espace+espace) a un gain entropique
# négatif au départ alors que d'autres fusions sont rentables, et elle le
# devient plus tard après d'autres fusions.
PRUNED_DICT_BITS = 16
PRUNED_MAX_MERGES = 768
PRUNED_TOPK = 200
PRUNED_LENGTH_BONUS_GRID = (0, 1)


def _run_replacements(seq):
    """{symbole: remplacements non chevauchants de (symbole, symbole)}."""
    repl = {}
    prev, run = None, 0
    for s in seq:
        if s == prev:
            run += 1
        else:
            if run >= 2:
                repl[prev] = repl.get(prev, 0) + run // 2
            prev, run = s, 1
    if run >= 2:
        repl[prev] = repl.get(prev, 0) + run // 2
    return repl


def merge_pairs_pruned(seq, base_alphabet: int,
                       dict_bits: int = PRUNED_DICT_BITS,
                       max_merges: int = PRUNED_MAX_MERGES,
                       min_pair_count: int = MIN_PAIR_COUNT,
                       criterion: str = "gain", topk: int = PRUNED_TOPK,
                       length_bonus: float = 0, stats: dict = None):
    """Fusions élaguées au gain marginal mesuré (v0.5), index
    incrémental v0.6 : mêmes fusions, même départage, que
    merge_pairs_pruned_rescan (vérifié par les tests et l'ablation)."""
    if criterion not in ("gain", "freq"):
        raise ValueError(f"criterion inconnu {criterion}")
    index = _PairIndex(seq)
    merges = []
    detail = []
    next_id = base_alphabet
    counts = Counter(seq)
    f = [0.0] * (len(seq) + 1)
    for n in range(2, len(seq) + 1):
        f[n] = n * math.log2(n)
    n_seq = len(seq)
    eliminated_last = 0
    stop_reason = "max_merges"
    for _ in range(max_merges):
        if n_seq < 2:
            stop_reason = "sequence_trop_courte"
            break
        candidates = index.top(topk if criterion == "gain" else 1)
        best = None
        eliminated_last = 0
        for (a, b), c in candidates:
            if c < min_pair_count:
                continue
            if a == b:
                # remplacements non chevauchants, glouton gauche->droite
                r = 0
                prev_right = -2
                for i in sorted(index.pair_pos[(a, b)]):
                    if i != prev_right:
                        r += 1
                        prev_right = index.nxt[i]
            else:
                r = c
            if r < 1:
                continue
            na, nb = counts[a], counts[b]
            if a == b:
                delta = f[n_seq - r] - f[n_seq] + f[na] - f[na - 2 * r] - f[r]
            else:
                delta = (f[n_seq - r] - f[n_seq] + f[na] + f[nb]
                         - f[na - r] - f[nb - r] - f[r])
            net = -delta - dict_bits + length_bonus * r
            if net <= 0:
                eliminated_last += 1
                continue
            score = net if criterion == "gain" else c
            if best is None or score > best[0]:
                best = (score, a, b, r, net)
        if best is None:
            stop_reason = "aucun_gain_positif"
            break
        _, a, b, r, net = best
        used = index.merge(a, b, next_id)
        n_seq -= used
        if a == b:
            counts[a] -= 2 * used
        else:
            counts[a] -= used
            counts[b] -= used
        counts[next_id] = used
        merges.append((a, b))
        detail.append((used, round(net, 1)))
        next_id += 1
    if stats is not None:
        stats.update({
            "merges": len(merges),
            "detail": detail,
            "gain_net_estime_bits": round(sum(d[1] for d in detail), 1),
            "eliminated_last_round": eliminated_last,
            "stop_reason": stop_reason,
            "dict_bits": dict_bits,
            "criterion": criterion,
            "length_bonus": length_bonus,
        })
    return index.sequence(), merges


def merge_pairs_pruned_rescan(seq, base_alphabet: int,
                              dict_bits: int = PRUNED_DICT_BITS,
                              max_merges: int = PRUNED_MAX_MERGES,
                              min_pair_count: int = MIN_PAIR_COUNT,
                              criterion: str = "gain", topk: int = PRUNED_TOPK,
                              length_bonus: float = 0, stats: dict = None):
    """Référence v0.5 par rescanning complet (ablation vitesse/exactitude).
    Fusions élaguées au gain marginal mesuré (v0.5).
    Retourne (séquence finale, fusions). stats (optionnel) reçoit le détail :
    détail par fusion acceptée (remplacements, gain net estimé en bits),
    candidates éliminées au dernier tour, raison d'arrêt."""
    if criterion not in ("gain", "freq"):
        raise ValueError(f"criterion inconnu {criterion}")
    seq = list(seq)
    merges = []
    detail = []
    next_id = base_alphabet
    counts = Counter(seq)
    # f(n) = n*log2(n), précalculé : delta entropique exact en O(1)/paire.
    f = [0.0] * (len(seq) + 1)
    for n in range(2, len(seq) + 1):
        f[n] = n * math.log2(n)
    eliminated_last = 0
    stop_reason = "max_merges"
    for _ in range(max_merges):
        if len(seq) < 2:
            stop_reason = "sequence_trop_courte"
            break
        pairs = Counter(zip(seq, seq[1:]))
        candidates = pairs.most_common(topk if criterion == "gain" else 1)
        repl = None
        if any(a == b and c >= min_pair_count for (a, b), c in candidates):
            repl = _run_replacements(seq)
        n_seq = len(seq)
        best = None
        eliminated_last = 0
        for (a, b), c in candidates:
            if c < min_pair_count:
                continue
            r = repl.get(a, 0) if a == b else c
            if r < 1:
                continue
            na, nb = counts[a], counts[b]
            if a == b:
                delta = f[n_seq - r] - f[n_seq] + f[na] - f[na - 2 * r] - f[r]
            else:
                delta = (f[n_seq - r] - f[n_seq] + f[na] + f[nb]
                         - f[na - r] - f[nb - r] - f[r])
            net = -delta - dict_bits + length_bonus * r
            if net <= 0:
                eliminated_last += 1
                continue
            score = net if criterion == "gain" else c
            if best is None or score > best[0]:
                best = (score, a, b, r, net)
        if best is None:
            stop_reason = "aucun_gain_positif"
            break
        _, a, b, r, net = best
        new_seq, i, used = [], 0, 0
        while i < len(seq):
            if i + 1 < len(seq) and seq[i] == a and seq[i + 1] == b:
                new_seq.append(next_id)
                i += 2
                used += 1
            else:
                new_seq.append(seq[i])
                i += 1
        seq = new_seq
        if a == b:
            counts[a] -= 2 * used
        else:
            counts[a] -= used
            counts[b] -= used
        counts[next_id] = used
        merges.append((a, b))
        detail.append((used, round(net, 1)))
        next_id += 1
    if stats is not None:
        stats.update({
            "merges": len(merges),
            "detail": detail,
            "gain_net_estime_bits": round(sum(d[1] for d in detail), 1),
            "eliminated_last_round": eliminated_last,
            "stop_reason": stop_reason,
            "dict_bits": dict_bits,
            "criterion": criterion,
            "length_bonus": length_bonus,
        })
    return seq, merges


def expand_grammar(seq, base_tokens, merges) -> bytes:
    """base_tokens: id -> bytes pour les symboles de base ; merges étendent."""
    expansions = list(base_tokens)
    for a, b in merges:
        expansions.append(expansions[a] + expansions[b])
    return b"".join(expansions[s] for s in seq)


def skip_merges(seq, base: int, max_skips: int = 48):
    """Skipgrammes Colibri : fusionne A ? B (un symbole trou) en [S, trou].
    A et B sont des symboles non-skip ; le trou peut être n'importe quoi.
    Retourne (séquence, [(a, b), ...])."""
    seq = list(seq)
    skips = []
    next_id = base
    min_count = max(6, len(seq) // 2000)
    for _ in range(max_skips):
        if len(seq) < 3:
            break
        # Ne jamais traverser une frontière d'arbre : A ne doit pas être
        # le trou du skipgramme précédent, et le trou ne doit pas être un
        # skipgramme (sinon seq[i+2] serait son propre trou).
        cnt = Counter((seq[i], seq[i + 2]) for i in range(len(seq) - 2)
                      if seq[i] < base and seq[i + 1] < base
                      and seq[i + 2] < base
                      and (i == 0 or seq[i - 1] < base))
        if not cnt:
            break
        (a, b), c = cnt.most_common(1)[0]
        if c < min_count:
            break
        out, i, used = [], 0, 0
        while i < len(seq):
            if (i + 2 < len(seq) and seq[i] == a and seq[i + 1] < base
                    and seq[i + 2] == b
                    and (i == 0 or seq[i - 1] < base)):
                out.append(next_id)
                out.append(seq[i + 1])
                i += 3
                used += 1
            else:
                out.append(seq[i])
                i += 1
        if used < min_count:
            break
        seq = out
        skips.append((a, b))
        next_id += 1
    return seq, skips


def expand_with_skips(seq, base_tokens, merges, skips) -> bytes:
    expansions = list(base_tokens)
    for a, b in merges:
        expansions.append(expansions[a] + expansions[b])
    base = len(expansions)
    pos = 0

    def parse_one() -> bytes:
        nonlocal pos
        sym = seq[pos]
        pos += 1
        if sym < base:
            return expansions[sym]
        a, b = skips[sym - base]
        return expansions[a] + parse_one() + expansions[b]

    out = bytearray()
    while pos < len(seq):
        out += parse_one()
    return bytes(out)


def _skip_ctx_factory(base: int):
    """Contexte : le symbole qui suit un skipgramme (le trou) est codé
    dans un modèle propre à ce motif ; tout le reste en contexte 0."""
    def ctx(symbols, i):
        if i and symbols[i - 1] >= base:
            return 1 + (symbols[i - 1] - base)
        return 0
    return ctx


# --------------------------------------- dictionnaire de grammaire (v0.3)
# En-tête grammaire = vocabulaire (mots) + fusions + skipgrammes.
# Codecs d'en-tête : 0 = clair (v0.2), 1 = BWT récursif de l'en-tête
# sérialisé, 2 = vocabulaire trié + front-coding, puis BWT récursif
# (mots seulement). Le compresseur garde le plus petit payload total.
DICT_CODECS = {"plain": 0, "bwt": 1, "front_bwt": 2}


def _serialize_merges_skips(out: bytearray, merges, skips) -> None:
    put_varint(out, len(merges))
    for a, b in merges:
        put_varint(out, a)
        put_varint(out, b)
    put_varint(out, len(skips))
    for a, b in skips:
        put_varint(out, a)
        put_varint(out, b)


def _serialize_header(vocab, merges, skips, front: bool = False) -> bytes:
    """vocab=None pour la grammaire-octets (base 256 implicite)."""
    out = bytearray()
    if vocab is not None:
        put_varint(out, len(vocab))
        if front:
            prev = b""
            for w in vocab:  # vocab doit être trié
                shared = 0
                limit = min(len(prev), len(w))
                while shared < limit and prev[shared] == w[shared]:
                    shared += 1
                put_varint(out, shared)
                put_varint(out, len(w) - shared)
                out += w[shared:]
                prev = w
        else:
            for w in vocab:
                put_varint(out, len(w))
                out += w
    _serialize_merges_skips(out, merges, skips)
    return bytes(out)


def _parse_header(header: bytes, words: bool, front: bool = False):
    pos = 0
    vocab = None
    if words:
        n_vocab, pos = get_varint(header, pos)
        vocab = []
        prev = b""
        for _ in range(n_vocab):
            if front:
                shared, pos = get_varint(header, pos)
                ln, pos = get_varint(header, pos)
                w = prev[:shared] + header[pos:pos + ln]
                pos += ln
                prev = w
            else:
                ln, pos = get_varint(header, pos)
                w = header[pos:pos + ln]
                pos += ln
            vocab.append(w)
    n_merges, pos = get_varint(header, pos)
    merges = []
    for _ in range(n_merges):
        a, pos = get_varint(header, pos)
        b, pos = get_varint(header, pos)
        merges.append((a, b))
    n_skips, pos = get_varint(header, pos)
    skips = []
    for _ in range(n_skips):
        a, pos = get_varint(header, pos)
        b, pos = get_varint(header, pos)
        skips.append((a, b))
    return vocab, merges, skips


def _seq_encode(seq, base_full: int, skips) -> bytes:
    alphabet = base_full + len(skips)
    if skips:
        return arith_encode(seq, alphabet, _skip_ctx_factory(base_full),
                            1 + len(skips))
    return arith_encode(seq, alphabet)


def _seq_decode(blob: bytes, count: int, base_full: int, skips):
    alphabet = base_full + len(skips)
    if skips:
        return arith_decode(blob, count, alphabet,
                            _skip_ctx_factory(base_full), 1 + len(skips))
    return arith_decode(blob, count, alphabet)


def _remap_sorted_vocab(vocab, seq, merges, skips, vocab_offset: int = 0):
    """Permute les ids de base vers l'ordre trié (front-coding) sans
    changer la grammaire. vocab_offset=256 pour le mode sélectif : les
    octets de base 0-255 et les ids fusionnés/skip sont inchangés."""
    order = sorted(range(len(vocab)), key=lambda i: vocab[i])
    perm = [0] * len(vocab)
    for new_id, old_id in enumerate(order):
        perm[old_id] = new_id
    nv = len(vocab)

    def r(sym):
        return vocab_offset + perm[sym - vocab_offset] \
            if vocab_offset <= sym < vocab_offset + nv else sym

    return ([vocab[i] for i in order],
            [r(s) for s in seq],
            [(r(a), r(b)) for a, b in merges],
            [(r(a), r(b)) for a, b in skips])


def _grammar_payload(seq, merges, skips, base_full: int, vocab=None,
                     dict_codec: str = "auto", vocab_offset: int = 0) -> bytes:
    """Payload grammaire v0.3. dict_codec forcé = ablation."""
    if dict_codec not in ("auto", "plain", "bwt", "front_bwt"):
        raise ValueError(f"dict_codec inconnu {dict_codec}")
    if dict_codec == "front_bwt" and vocab is None:
        raise ValueError("front_bwt : grammaire-mots seulement")
    candidates = []

    def build(codec_id, header_blob, seq_bytes, seq_len):
        out = bytearray([codec_id])
        put_varint(out, len(header_blob))
        out += header_blob
        put_varint(out, seq_len)
        out += seq_bytes
        return bytes(out)

    header = _serialize_header(vocab, merges, skips)
    seq_bytes = None
    if dict_codec in ("auto", "plain", "bwt"):
        seq_bytes = _seq_encode(seq, base_full, skips)
    if dict_codec in ("auto", "plain"):
        candidates.append(build(0, header, seq_bytes, len(seq)))
    if dict_codec in ("auto", "bwt"):
        candidates.append(build(1, mode_bwt_compress(header),
                                seq_bytes, len(seq)))
    if vocab is not None and dict_codec in ("auto", "front_bwt"):
        s_vocab, s_seq, s_merges, s_skips = _remap_sorted_vocab(
            vocab, seq, merges, skips, vocab_offset)
        f_header = _serialize_header(s_vocab, s_merges, s_skips, front=True)
        candidates.append(build(2, mode_bwt_compress(f_header),
                                _seq_encode(s_seq, base_full, s_skips),
                                len(s_seq)))
    return min(candidates, key=len)


def _grammar_read_v3(payload: bytes, words: bool, selective: bool = False):
    codec = payload[0]
    hlen, pos = get_varint(payload, 1)
    blob = payload[pos:pos + hlen]
    pos += hlen
    header = blob if codec == 0 else mode_bwt_decompress(blob, 0, 2)
    vocab, merges, skips = _parse_header(header, words, front=(codec == 2))
    base = (256 + len(vocab)) if selective else len(vocab) if words else 256
    base_full = base + len(merges)
    count, pos = get_varint(payload, pos)
    seq = _seq_decode(payload[pos:], count, base_full, skips)
    return vocab, seq, merges, skips


def _grammar_read_legacy(payload: bytes, pos: int, base: int,
                         version: int = 2):
    """Format v0.1/v0.2 : en-tête en clair, sans codec d'en-tête."""
    n_merges, pos = get_varint(payload, pos)
    merges = []
    for _ in range(n_merges):
        a, pos = get_varint(payload, pos)
        b, pos = get_varint(payload, pos)
        merges.append((a, b))
    skips = []
    if version >= 2:
        n_skips, pos = get_varint(payload, pos)
        for _ in range(n_skips):
            a, pos = get_varint(payload, pos)
            b, pos = get_varint(payload, pos)
            skips.append((a, b))
    count, pos = get_varint(payload, pos)
    full_base = base + n_merges
    alphabet = full_base + len(skips)
    kw = {} if version >= 2 else {"inc": 1, "cap": 16384}
    if skips:
        seq = arith_decode(payload[pos:], count, alphabet,
                           _skip_ctx_factory(full_base), 1 + len(skips), **kw)
    else:
        seq = arith_decode(payload[pos:], count, alphabet, **kw)
    return seq, merges, skips


def mode_grammar_bytes_compress(data: bytes, use_skips: bool = False,
                                dict_codec: str = "auto") -> bytes:
    seq, merges = merge_pairs(list(data), 256)
    skips = []
    if use_skips:
        seq, skips = skip_merges(seq, 256 + len(merges))
    return _grammar_payload(seq, merges, skips, 256 + len(merges),
                            vocab=None, dict_codec=dict_codec)


def mode_grammar_bytes_decompress(payload: bytes, version: int = 3) -> bytes:
    base_tokens = [bytes([i]) for i in range(256)]
    if version >= 3:
        _, seq, merges, skips = _grammar_read_v3(payload, words=False)
    else:
        seq, merges, skips = _grammar_read_legacy(payload, 0, 256, version)
    if skips:
        return expand_with_skips(seq, base_tokens, merges, skips)
    return expand_grammar(seq, base_tokens, merges)


def mode_grammar_words_compress(data: bytes, use_skips: bool = False,
                                dict_codec: str = "auto") -> bytes:
    tokens = WORD_RE.findall(data)
    vocab = [w for w, _ in Counter(tokens).most_common()]
    class_id = {w: i for i, w in enumerate(vocab)}
    seq0 = [class_id[t] for t in tokens]
    seq, merges = merge_pairs(seq0, len(vocab))
    skips = []
    if use_skips:
        seq, skips = skip_merges(seq, len(vocab) + len(merges))
    return _grammar_payload(seq, merges, skips, len(vocab) + len(merges),
                            vocab=vocab, dict_codec=dict_codec)


def mode_grammar_words_decompress(payload: bytes, version: int = 3) -> bytes:
    if version >= 3:
        vocab, seq, merges, skips = _grammar_read_v3(payload, words=True)
    else:
        n_vocab, pos = get_varint(payload, 0)
        vocab = []
        for _ in range(n_vocab):
            ln, pos = get_varint(payload, pos)
            vocab.append(payload[pos:pos + ln])
            pos += ln
        seq, merges, skips = _grammar_read_legacy(payload, pos, n_vocab,
                                                  version)
    if skips:
        return expand_with_skips(seq, vocab, merges, skips)
    return expand_grammar(seq, vocab, merges)

# --------------------------------- dictionnaire sélectif (v0.4, mode 7)
# Analyse des candidats (étape 1 du plan) : occurrences, coût de stockage
# estimé (entrée dictionnaire compressée) et économie de référence estimée.
# Gain estimé = freq*(len-1) - K*(len+2) ; K règle la sévérité d'élagage.
# Plusieurs K sont essayés, le plus petit TOTAL réel gagne (gain marginal
# mesuré, pas seulement estimé).
#
# Représentation des mots NON retenus : première version mesurée = épelés
# en octets dans la séquence -> PERDANTE sur texte/code (18 483 contre
# 17 586 en mode 2) : une entrée dictionnaire front+BWT coûte ~3 octets,
# épeler un hapax dans la séquence arithmétique coûte plus. Version
# retenue : un symbole ÉCHAPPEMENT dans la séquence + flux littéral séparé
# (mots non retenus concaténés, séparateur \x00, compressé BWT). Le flux
# littéral se compresse comme du texte, sans payer d'entrée par mot.
# literal_mode="spell" garde la variante perdante pour l'ablation.
SELECTIVE_K_GRID = (2, 6, 10)
SELECTIVE_MIN_FREQ = 2


def selective_candidates(data: bytes):
    """[(mot, occurrences, gain_estimé_K=4), ...] triés par gain décroissant."""
    tokens = WORD_RE.findall(data)
    counts = Counter(tokens)
    rows = [(w, c, c * (len(w) - 1) - 4 * (len(w) + 2))
            for w, c in counts.items() if len(w) >= 2]
    return tokens, sorted(rows, key=lambda r: -r[2])


def _selective_build(data: bytes, vocab, literal_mode: str = "stream",
                     max_merges=MAX_MERGES, min_pair_count=MIN_PAIR_COUNT,
                     merge_criterion=None, dict_bits=PRUNED_DICT_BITS,
                     length_bonus=0):
    tokens = WORD_RE.findall(data)
    class_id = {w: 256 + i for i, w in enumerate(vocab)}
    escape = 256 + len(vocab)
    seq0, literals = [], []
    for t in tokens:
        cid = class_id.get(t)
        if cid is not None:
            seq0.append(cid)
        elif len(t) == 1:
            seq0.append(t[0])
        elif literal_mode == "spell":
            seq0.extend(t)
        else:
            seq0.append(escape)
            literals.append(t)
    base = escape + (1 if literal_mode == "stream" else 0)
    if merge_criterion is not None:
        seq, merges = merge_pairs_pruned(
            seq0, base, dict_bits=dict_bits,
            max_merges=PRUNED_MAX_MERGES if max_merges == MAX_MERGES
            else max_merges,
            min_pair_count=min_pair_count, criterion=merge_criterion,
            length_bonus=length_bonus)
    else:
        seq, merges = merge_pairs(seq0, base, max_merges, min_pair_count)
    return seq, merges, literals


def _selective_payload(seq, merges, vocab, literals, literal_mode,
                       dict_codec):
    if literal_mode == "spell":
        return _grammar_payload(seq, merges, [],
                                256 + len(vocab) + len(merges),
                                vocab=vocab, dict_codec=dict_codec,
                                vocab_offset=256)
    # En-tête dictionnaire : mêmes codecs qu'en v0.3, plus petit gagne.
    base_full = 256 + len(vocab) + 1 + len(merges)
    seq_bytes = _seq_encode(seq, base_full, [])
    lit_blob = mode_bwt_compress(b"\x00".join(literals)) if literals else b""
    candidates = []

    def build(codec_id, header_blob, seq_b):
        out = bytearray([codec_id])
        put_varint(out, len(header_blob))
        out += header_blob
        put_varint(out, len(lit_blob))
        out += lit_blob
        put_varint(out, len(seq))
        out += seq_b
        return bytes(out)

    if dict_codec in ("auto", "plain"):
        candidates.append(build(0, _serialize_header(vocab, merges, []),
                                seq_bytes))
    if dict_codec in ("auto", "bwt"):
        candidates.append(build(
            1, mode_bwt_compress(_serialize_header(vocab, merges, [])),
            seq_bytes))
    if dict_codec in ("auto", "front_bwt"):
        s_vocab, s_seq, s_merges, _ = _remap_sorted_vocab(
            vocab, seq, merges, [], 256)
        candidates.append(build(
            2, mode_bwt_compress(_serialize_header(s_vocab, s_merges, [],
                                                   front=True)),
            _seq_encode(s_seq, base_full, [])))
    return min(candidates, key=len)


def mode_grammar_selective_compress(data: bytes, dict_codec: str = "auto",
                                    k=None, min_freq=None,
                                    literal_mode: str = "stream",
                                    max_merges=MAX_MERGES,
                                    min_pair_count=MIN_PAIR_COUNT,
                                    merge_criterion=None,
                                    dict_bits=PRUNED_DICT_BITS,
                                    length_bonus=0) -> bytes:
    """GRAMMAR_SELECTIVE. k/min_freq forcés = ablation d'un seul seuil ;
    par défaut grille de seuils, plus petit total réel gardé."""
    tokens, rows = selective_candidates(data)
    counts = Counter(tokens)
    if k is not None:
        vocab_sets = [[w for w, c, _ in rows
                       if c >= SELECTIVE_MIN_FREQ
                       and c * (len(w) - 1) > k * (len(w) + 2)]]
    elif min_freq is not None:
        vocab_sets = [[w for w, c, _ in rows if c >= min_freq]]
    else:
        vocab_sets, seen = [], set()
        for kk in SELECTIVE_K_GRID:
            vocab = tuple(w for w, c, _ in rows
                          if c >= SELECTIVE_MIN_FREQ
                          and c * (len(w) - 1) > kk * (len(w) + 2))
            if vocab not in seen:
                seen.add(vocab)
                vocab_sets.append(list(vocab))
        vocab = tuple(w for w, c, _ in rows if c >= 2)
        if vocab not in seen:
            vocab_sets.append(list(vocab))
    best = None
    for vocab in vocab_sets:
        vocab = sorted(vocab, key=lambda w: -counts[w])
        seq, merges, literals = _selective_build(
            data, vocab, literal_mode, max_merges, min_pair_count,
            merge_criterion, dict_bits, length_bonus)
        payload = _selective_payload(seq, merges, vocab, literals,
                                     literal_mode, dict_codec)
        if best is None or len(payload) < len(best):
            best = payload
    return best


def mode_grammar_selective_decompress(payload: bytes) -> bytes:
    codec = payload[0]
    hlen, pos = get_varint(payload, 1)
    blob = payload[pos:pos + hlen]
    pos += hlen
    header = blob if codec == 0 else mode_bwt_decompress(blob, 0, 2)
    vocab, merges, _ = _parse_header(header, True, front=(codec == 2))
    lit_len, pos = get_varint(payload, pos)
    lit_blob = payload[pos:pos + lit_len]
    pos += lit_len
    literals = mode_bwt_decompress(lit_blob, 0, 2).split(b"\x00") \
        if lit_len else []
    escape = 256 + len(vocab)
    base_full = escape + 1 + len(merges)
    count, pos = get_varint(payload, pos)
    seq = _seq_decode(payload[pos:], count, base_full, [])
    # Expansion par arbre : feuilles = octets / mots / échappement.
    nodes = [(bytes([i]),) for i in range(256)] + [(w,) for w in vocab] \
        + [(None,)]
    for a, b in merges:
        nodes.append((a, b))
    out = bytearray()
    lit_iter = iter(literals)
    stack = list(reversed(seq))
    while stack:
        node = nodes[stack.pop()]
        if len(node) == 1:
            out += next(lit_iter) if node[0] is None else node[0]
        else:
            stack.append(node[1])
            stack.append(node[0])
    return bytes(out)


# --------------------------------- fusions élaguées (v0.5, mode 8)
# Payload : 1 octet de genre (0=mots, 1=octets, 2=sélectif) + payload du
# mode correspondant, construit avec merge_pairs_pruned au lieu de
# merge_pairs. kind="auto" (mode 8) essaie mots et octets, garde le plus
# petit total réel. Le mode 9 (v0.6) ajoute le genre sélectif
# (combinaison v0.4+v0.5) à cette comparaison : mêmes constructions,
# plus petit total réel, aucun genre choisi d'avance.
PRUNED_KINDS = {"words": 0, "bytes": 1, "selective": 2}


def mode_grammar_pruned_compress(data: bytes, kind: str = "auto",
                                 dict_bits: int = PRUNED_DICT_BITS,
                                 criterion: str = "gain",
                                 dict_codec: str = "auto",
                                 max_merges: int = PRUNED_MAX_MERGES,
                                 selective_k=None,
                                 length_bonus=None,
                                 stats: dict = None) -> bytes:
    """length_bonus=None : grille (0, 1) essayée, plus petit total gardé
    (genre sélectif : 0 seulement, pour ne pas multiplier sa grille K)."""
    if kind not in ("auto", "combined", "words", "bytes", "selective"):
        raise ValueError(f"kind inconnu {kind}")
    kinds = (["words", "bytes"] if kind == "auto" else
             ["words", "bytes", "selective"] if kind == "combined" else
             [kind])
    if dict_codec == "front_bwt" and kind in ("auto", "combined"):
        kinds = [k for k in kinds if k != "bytes"]
    candidates = []
    for k in kinds:
        bonuses = (PRUNED_LENGTH_BONUS_GRID if length_bonus is None
                   and k != "selective" else
                   (0 if length_bonus is None else length_bonus,))
        for lb in bonuses:
            st = {} if stats is not None else None
            if k == "words":
                tokens = WORD_RE.findall(data)
                vocab = [w for w, _ in Counter(tokens).most_common()]
                class_id = {w: i for i, w in enumerate(vocab)}
                seq0 = [class_id[t] for t in tokens]
                seq, merges = merge_pairs_pruned(
                    seq0, len(vocab), dict_bits, max_merges,
                    criterion=criterion, length_bonus=lb, stats=st)
                payload = _grammar_payload(seq, merges, [],
                                           len(vocab) + len(merges),
                                           vocab=vocab,
                                           dict_codec=dict_codec)
            elif k == "bytes":
                seq, merges = merge_pairs_pruned(
                    list(data), 256, dict_bits, max_merges,
                    criterion=criterion, length_bonus=lb, stats=st)
                payload = _grammar_payload(seq, merges, [],
                                           256 + len(merges),
                                           vocab=None,
                                           dict_codec=dict_codec)
            else:
                payload = mode_grammar_selective_compress(
                    data, dict_codec=dict_codec, k=selective_k,
                    merge_criterion=criterion, dict_bits=dict_bits,
                    length_bonus=lb)
                if st is not None:
                    st["merges"] = None
            candidates.append(bytes([PRUNED_KINDS[k]]) + payload)
            if stats is not None:
                stats[f"{k}_L{lb}"] = st
    return min(candidates, key=len)


def mode_grammar_combined_compress(data: bytes, dict_codec: str = "auto",
                                   stats: dict = None) -> bytes:
    """Mode 9 v0.6 : mots/octets x length_bonus 0/1 + sélectif+gain
    (grille K), plus petit total réel gardé, dictionnaire et en-têtes
    compris. Aucune technique nouvelle : intégration du meilleur
    résultat v0.5 à la comparaison automatique."""
    return mode_grammar_pruned_compress(data, kind="combined",
                                        dict_codec=dict_codec, stats=stats)


def mode_grammar_pruned_decompress(payload: bytes) -> bytes:
    kind, rest = payload[0], payload[1:]
    if kind == 0:
        return mode_grammar_words_decompress(rest, version=3)
    if kind == 1:
        return mode_grammar_bytes_decompress(rest, version=3)
    if kind == 2:
        return mode_grammar_selective_decompress(rest)
    raise ValueError(f"genre élagué inconnu {kind}")


# ------------------------------------------------- relations (mode 10, v0.7)
# Découverte de relations entre blocs, y compris éloignés : chaque bloc
# est prédit depuis un bloc antérieur par une relation mathématique
# (identité, +constante, XOR constante, affine a*x+b mod 256), ou par
# une règle interne (suite arithmétique, delta). Les candidats éloignés
# sont trouvés par signatures normalisées : deux blocs reliés par
# +constante ont la même signature (x - x0), par XOR la même (x ^ x0).
# On ne stocke que le résidu (différence à la prédiction), compressé en
# BWT, plus un descripteur par bloc, lui aussi compressé en BWT.
# Familles connues : codage prédictif/delta, filtres PNG, delta binaire
# (bsdiff/zdelta), transformées avant LZ. L'assemblage (signatures
# normalisées + choix de relation au score + résidu BWT) est l'expérience.

REL_LITERAL, REL_PREV_ADD, REL_PREV_XOR, REL_REF_ADD, REL_REF_XOR, \
    REL_LINEAR, REL_DELTA, REL_REF_AFFINE, REL_PREV_AFFINE = range(9)
# v1.2 alignement libre : référence à distance en octets quelconque
# (décalée) ou segment source lu à l'envers (inversée)
REL_SHIFT_ADD, REL_SHIFT_XOR, REL_SHIFT_AFFINE, \
    REL_REV_ADD, REL_REV_XOR, REL_REV_AFFINE = range(9, 15)


def _rel_score(residual: bytes) -> float:
    """Score d'un résidu : octets non nuls + pénalité d'amplitude signée.
    Approximation du coût après BWT+arithmétique, pas le coût exact."""
    nz = 0
    amp = 0
    for r in residual:
        if r:
            nz += 1
            amp += r if r < 128 else 256 - r
    return nz + amp / 256.0


def _rel_best_const(block, ref, xor: bool):
    """Constante (add ou xor) maximisant les résidus nuls, et le résidu."""
    if xor:
        vals = [x ^ y for x, y in zip(block, ref)]
    else:
        vals = [(x - y) & 0xFF for x, y in zip(block, ref)]
    c = Counter(vals).most_common(1)[0][0]
    if xor:
        residual = bytes(v ^ c for v in vals)
    else:
        residual = bytes((v - c) & 0xFF for v in vals)
    return c, residual


def _rel_affine_fit(block, ref):
    """Cherche a impair, b tels que bloc ~= a*ref + b (mod 256).
    a est déduit d'une paire de positions où ref diffère d'un impair
    (inversible mod 256) ; b = valeur la plus fréquente de x - a*ref.
    Retourne (a, b, résidu) ou None."""
    a = None
    for i in range(len(block)):
        for j in range(i + 1, min(len(block), i + 9)):
            dref = (ref[i] - ref[j]) & 0xFF
            if dref & 1:
                inv = pow(dref, -1, 256)
                a = (((block[i] - block[j]) & 0xFF) * inv) & 0xFF
                break
        if a is not None:
            break
    if a is None or a in (0, 1):
        return None
    vals = [(x - a * y) & 0xFF for x, y in zip(block, ref)]
    b = Counter(vals).most_common(1)[0][0]
    residual = bytes((v - b) & 0xFF for v in vals)
    return a, b, residual



def _sig_affine(block: bytes):
    """Signature invariante par transformation affine a*x+b (a impair) :
    différences consécutives normalisées par l'inverse de la première
    différence impaire. Deux blocs reliés par une affine exacte ont la
    même signature ; un bruit même faible la casse (limite mesurée)."""
    diffs = [(block[i + 1] - block[i]) & 0xFF for i in range(len(block) - 1)]
    for k, d in enumerate(diffs):
        if d & 1:
            inv = pow(d, -1, 256)
            return bytes([k]) + bytes((x * inv) & 0xFF for x in diffs)
    return None


def _win_sigs(w: bytes):
    """Signatures normalisées d'une fenêtre de 8 octets, invariantes
    par +constante, XOR constante et affine a*x+b (dans cet ordre)."""
    return (bytes((x - w[0]) & 0xFF for x in w),
            bytes(x ^ w[0] for x in w),
            _sig_affine(w))


def _relation_build(data: bytes, block_size: int, variant: str,
                    win_tables=None):
    """Retourne (descripteurs bytes, résidus bytes) pour une taille de bloc.
    variant : full / prev_only / no_affine / exact_only / no_linear /
    no_distant (ablation). Suffixe "+exact" : signatures exactes seulement
    (comportement v0.7 initial) ; sinon signatures partielles tronquées
    à 8 octets en plus des exactes, pour découvrir des relations
    bruitées qu'une signature exacte entière rate (un octet bruité
    casse la signature). Attention mesurée : un faux candidat partiel
    accepté au seuil ordinaire détruit la structure globale du BWT du
    résidu (logs 5 797 -> 13 383) ; les candidats découverts seulement
    par signature partielle exigent donc un score <= 0,35 x bloc,
    contre 0,7 pour les autres."""
    fuzzy = "+exact" not in variant
    no_shift = "+noshift" in variant or "+noalign" in variant
    no_reverse = "+norev" in variant or "+noalign" in variant
    for suffix in ("+exact", "+noalign", "+noshift", "+norev"):
        variant = variant.replace(suffix, "")
    # Alignement libre v1.2 : seulement là où les références éloignées
    # existent déjà (pas prev_only/no_distant/exact_only)
    align = variant in ("full", "no_affine", "no_linear") and \
        not (no_shift and no_reverse)
    blocks = [data[i:i + block_size]
              for i in range(0, len(data), block_size)] or [b""]
    desc = bytearray()
    residuals = bytearray()
    sig_add, sig_xor, sig_exact, sig_aff = {}, {}, {}, {}
    sig_add8, sig_xor8, sig_aff8 = {}, {}, {}
    # Index glissant v1.2 : signature de fenêtre 8 octets -> dernières
    # positions (plafond 4 par signature, 12 candidats évalués/bloc).
    # Pas 1 jusqu'à 256 Kio, 2 jusqu'à 512 Kio, 4 au-delà : plafond de
    # recherche assumé, un décalage non multiple du pas peut échapper
    # aux très gros fichiers.
    win_step = 1 if len(data) <= 262144 else 2 if len(data) <= 524288 else 4
    shared_index = win_tables is not None
    if not shared_index:
        win_tables = [dict() for _ in range(6)]  # shift add/xor/aff, rev
    win_indexed = 0
    for idx, block in enumerate(blocks):
        cur_start = idx * block_size
        if align and not shared_index:
            while win_indexed + 8 <= cur_start:
                w = data[win_indexed:win_indexed + 8]
                tables = _win_sigs(w) + _win_sigs(w[::-1])
                for k, sig in enumerate(tables):
                    if sig is None or (k < 3 and no_shift) or \
                            (k >= 3 and no_reverse):
                        continue
                    lst = win_tables[k].get(sig)
                    if lst is None:
                        win_tables[k][sig] = [win_indexed]
                    else:
                        lst.append(win_indexed)
                        del lst[:-4]
                win_indexed += win_step
        candidates = []  # (score, type, params, résidu, seuil d'acceptation)
        candidates.append((_rel_score(block) + 0.5, REL_LITERAL, b"", block, 9e9))
        if variant != "no_linear" and len(block) >= 2:
            step = (block[1] - block[0]) & 0xFF
            # step le plus fréquent entre octets consécutifs
            diffs = [(block[i + 1] - block[i]) & 0xFF
                     for i in range(len(block) - 1)]
            step = Counter(diffs).most_common(1)[0][0]
            residual = bytes(
                (x - (block[0] + i * step)) & 0xFF
                for i, x in enumerate(block))
            candidates.append((_rel_score(residual) + 1.0, REL_LINEAR,
                               bytes([block[0], step]), residual, 0.7))
            # delta : résidu = différences, premier octet tel quel
            residual = bytes([block[0]] + diffs)
            candidates.append((_rel_score(residual) + 0.5, REL_DELTA,
                               b"", residual, 0.7))
        refs = []  # (index_ref, distant?, partiel seulement?)
        if idx > 0:
            refs.append((idx - 1, False, False))
        if variant not in ("prev_only", "no_distant") and len(block) == block_size:
            sa = bytes((x - block[0]) & 0xFF for x in block)
            sx = bytes(x ^ block[0] for x in block)
            sf = _sig_affine(block)
            lookups = [(sa, sig_add, False), (sx, sig_xor, False),
                       (block, sig_exact, False), (sf, sig_aff, False)]
            if fuzzy:
                lookups += [(sa[:8], sig_add8, True),
                            (sx[:8], sig_xor8, True),
                            (sf[:8] if sf else None, sig_aff8, True)]
            for sig, table, partial in lookups:
                if sig is None:
                    continue
                j = table.get(sig)
                if j is not None and j != idx - 1:
                    refs.append((j, True, partial))
        # Un même bloc référencé par signature exacte et partielle
        # garde le seuil ordinaire (exact d'abord dans refs).
        seen_refs = set()
        for j, distant, partial in refs:
            if j in seen_refs:
                continue
            seen_refs.add(j)
            thr = 0.35 if partial else 0.7
            ref = blocks[j]
            if len(ref) != len(block):
                continue
            dist = idx - j
            for xor in (False, True):
                c, residual = _rel_best_const(block, ref, xor)
                if variant == "exact_only" and c != 0:
                    continue
                if distant:
                    params = bytearray()
                    put_varint(params, dist)
                    params.append(c)
                    typ = REL_REF_XOR if xor else REL_REF_ADD
                else:
                    params = bytes([c])
                    typ = REL_PREV_XOR if xor else REL_PREV_ADD
                candidates.append((_rel_score(residual) + 1.0 + len(params) / 8,
                                   typ, bytes(params), residual, thr))
            if variant != "no_affine" and variant != "exact_only":
                fit = _rel_affine_fit(block, ref)
                if fit:
                    a, b, residual = fit
                    if distant:
                        params = bytearray()
                        put_varint(params, dist)
                        params += bytes([a, b])
                        typ = REL_REF_AFFINE
                    else:
                        params = bytes([a, b])
                        typ = REL_PREV_AFFINE
                    candidates.append((_rel_score(residual) + 1.5,
                                       typ, bytes(params), residual, thr))
        if align and len(block) == block_size and \
                min(c[0] for c in candidates) > 2.0:
            # Sous-fenêtres du bloc cherchées dans l'index glissant :
            # une fenêtre propre suffit (tolère le bruit ailleurs).
            found = {}  # (pos, inversé?) -> ordre de découverte
            for off in range(0, block_size - 7, 8):
                for k, sig in enumerate(_win_sigs(block[off:off + 8])):
                    if sig is None:
                        continue
                    if not no_shift:
                        taken = 0
                        for q in reversed(win_tables[k].get(sig, ())):
                            pos = q - off
                            if 0 <= pos and pos + block_size <= cur_start:
                                found.setdefault((pos, False), len(found))
                                taken += 1
                                if taken >= 4:
                                    break
                    if not no_reverse:
                        taken = 0
                        for q in reversed(win_tables[3 + k].get(sig, ())):
                            # fenêtre source [q,q+8) lue à l'envers =
                            # sous-fenêtre du bloc à l'offset off
                            pos = q - (block_size - off - 8)
                            if 0 <= pos and pos + block_size <= cur_start:
                                found.setdefault((pos, True), len(found))
                                taken += 1
                                if taken >= 4:
                                    break
            for (pos, rev), _order in sorted(found.items(),
                                             key=lambda kv: kv[1])[:6]:
                ref = data[pos:pos + block_size]
                if rev:
                    ref = ref[::-1]
                dist = cur_start - pos
                for xor in (False, True):
                    c, residual = _rel_best_const(block, ref, xor)
                    params = bytearray()
                    put_varint(params, dist)
                    params.append(c)
                    typ = (REL_REV_XOR if rev else REL_SHIFT_XOR) if xor \
                        else (REL_REV_ADD if rev else REL_SHIFT_ADD)
                    candidates.append(
                        (_rel_score(residual) + 1.0 + len(params) / 8,
                         typ, bytes(params), residual, 0.35))
                if variant != "no_affine" and \
                        min(c[0] for c in candidates[-2:]) > 2.0:
                    fit = _rel_affine_fit(block, ref)
                    if fit:
                        a, b, residual = fit
                        params = bytearray()
                        put_varint(params, dist)
                        params += bytes([a, b])
                        typ = REL_REV_AFFINE if rev else REL_SHIFT_AFFINE
                        candidates.append((_rel_score(residual) + 1.5,
                                           typ, bytes(params),
                                           residual, 0.35))
        # Relation faible = destructrice : le score local ignore la
        # structure globale que le BWT du résidu aurait exploitée.
        # On ne garde que les candidates sous leur seuil (0,7 ordinaire,
        # 0,25 si découverte par signature partielle seulement), puis
        # la meilleure ; le littéral passe toujours.
        ok = [c for c in candidates if c[0] <= c[4] * len(block)]
        score, typ, params, residual, _thr = min(ok, key=lambda c: c[0])
        desc.append(typ)
        desc += params
        residuals += residual
        if len(block) == block_size:
            sa = bytes((x - block[0]) & 0xFF for x in block)
            sx = bytes(x ^ block[0] for x in block)
            sig_add[sa] = idx
            sig_xor[sx] = idx
            sig_exact[block] = idx
            sf = _sig_affine(block)
            if sf is not None:
                sig_aff[sf] = idx
            if fuzzy:
                sig_add8[sa[:8]] = idx
                sig_xor8[sx[:8]] = idx
                if sf is not None:
                    sig_aff8[sf[:8]] = idx
    return bytes(desc), bytes(residuals)


def mode_relation_compress(data: bytes, variant: str = "full") -> bytes:
    """Mode 10 : relations entre blocs. Essaie les tailles de bloc
    16/32/64 et, sauf variante "+exact" forcée (ablation v0.7 initial)
    ou prev_only (pas de distant, partiel sans objet), les deux
    constructions signatures partielles et signatures exactes, et
    (v1.2) avec/sans alignement libre ; garde le plus petit total réel
    (descripteurs + résidus, chacun BWT, en-têtes compris). Ni le
    partiel ni l'alignement ne peuvent donc dégrader la taille,
    seulement coûter du temps (mesuré dans align_results.md)."""
    base = variant
    for suffix in ("+exact", "+noalign", "+noshift", "+norev"):
        base = base.replace(suffix, "")
    align_active = base in ("full", "no_affine", "no_linear") and \
        "+noalign" not in variant
    variants = [variant]
    if align_active:
        # Garde-fou v1.2 : comparer sans alignement (comportement
        # v1.1 exact, signatures partielles et exactes)
        variants.append(variant + "+noalign")
        if "+exact" not in variant:
            variants.append(variant + "+exact+noalign")
    elif "+exact" not in variant and variant not in ("prev_only",
                                                     "no_distant"):
        variants.append(variant + "+exact")
    # Index glissant partagé entre constructions (positions complètes,
    # filtrées à la lecture) : l'indexer par construction coûtait
    # ~x6. Au-delà de 256 Kio, indexation incrémentale pas 2/4.
    shared = None
    if align_active and len(data) <= 262144:
        shared = [dict() for _ in range(6)]
        for q in range(len(data) - 7):
            w = data[q:q + 8]
            for k, sig in enumerate(_win_sigs(w) + _win_sigs(w[::-1])):
                if sig is not None:
                    shared[k].setdefault(sig, []).append(q)
    best = None
    for var in variants:
        for block_size in (16, 32, 64):
            if len(data) > block_size * 2 or block_size == 16:
                desc, residuals = _relation_build(data, block_size, var, shared)
                desc_blob = mode_bwt_compress(desc)
                res_blob = mode_bwt_compress(residuals)
                payload = bytearray([block_size])
                put_varint(payload, len(desc))
                put_varint(payload, len(desc_blob))
                payload += desc_blob
                payload += res_blob
                if best is None or len(payload) < len(best):
                    best = bytes(payload)
    return best


def mode_relation_decompress(payload: bytes, orig_len: int) -> bytes:
    block_size = payload[0]
    desc_len, pos = get_varint(payload, 1)
    desc_blob_len, pos = get_varint(payload, pos)
    desc = mode_bwt_decompress(payload[pos:pos + desc_blob_len], desc_len, 2)
    residuals = mode_bwt_decompress(payload[pos + desc_blob_len:], orig_len, 2)
    blocks = []
    out = bytearray()
    dpos = rpos = 0
    remaining = orig_len
    while remaining > 0:
        ln = min(block_size, remaining)
        typ = desc[dpos]
        dpos += 1
        residual = residuals[rpos:rpos + ln]
        rpos += ln
        if typ == REL_LITERAL:
            block = residual
        elif typ == REL_LINEAR:
            start, step = desc[dpos], desc[dpos + 1]
            dpos += 2
            block = bytes((residual[i] + start + i * step) & 0xFF
                          for i in range(ln))
        elif typ == REL_DELTA:
            buf = bytearray(ln)
            acc = 0
            for i in range(ln):
                acc = (acc + residual[i]) & 0xFF if i else residual[0]
                buf[i] = acc
            block = bytes(buf)
        else:
            if typ in (REL_PREV_ADD, REL_PREV_XOR, REL_PREV_AFFINE):
                ref = blocks[-1]
                dist = 1
            elif typ in (REL_SHIFT_ADD, REL_SHIFT_XOR, REL_SHIFT_AFFINE,
                         REL_REV_ADD, REL_REV_XOR, REL_REV_AFFINE):
                dist, dpos = get_varint(desc, dpos)
                ref = bytes(out[len(out) - dist:len(out) - dist + ln])
                if typ in (REL_REV_ADD, REL_REV_XOR, REL_REV_AFFINE):
                    ref = ref[::-1]
            else:
                dist, dpos = get_varint(desc, dpos)
                ref = blocks[-dist]
            if typ in (REL_PREV_ADD, REL_REF_ADD,
                       REL_SHIFT_ADD, REL_REV_ADD):
                c = desc[dpos]
                dpos += 1
                block = bytes((residual[i] + ref[i] + c) & 0xFF
                              for i in range(ln))
            elif typ in (REL_PREV_XOR, REL_REF_XOR,
                         REL_SHIFT_XOR, REL_REV_XOR):
                c = desc[dpos]
                dpos += 1
                block = bytes(residual[i] ^ ref[i] ^ c for i in range(ln))
            elif typ in (REL_PREV_AFFINE, REL_REF_AFFINE,
                         REL_SHIFT_AFFINE, REL_REV_AFFINE):
                a, b = desc[dpos], desc[dpos + 1]
                dpos += 2
                block = bytes((residual[i] + a * ref[i] + b) & 0xFF
                              for i in range(ln))
            else:
                raise ValueError(f"type relation inconnu {typ}")
        blocks.append(block)
        out += block
        remaining -= ln
    return bytes(out)


def _probe_relation_rates(data: bytes):
    """Taux (exact, tronqué 8 octets) de blocs de 32 octets dont la
    signature normalisée (+constante, XOR ou affine) a déjà été vue,
    tables séparées par type, sur les 64 premiers Kio."""
    seen = [set(), set(), set()]
    seen8 = [set(), set(), set()]
    total = hits = hits8 = 0
    sample = data[:65536]
    for i in range(0, len(sample) - 31, 32):
        block = sample[i:i + 32]
        sigs = [bytes((x - block[0]) & 0xFF for x in block),
                bytes(x ^ block[0] for x in block),
                _sig_affine(block)]
        if any(sig is not None and sig in seen[k]
               for k, sig in enumerate(sigs)):
            hits += 1
        if any(sig is not None and sig[:8] in seen8[k]
               for k, sig in enumerate(sigs)):
            hits8 += 1
        for k, sig in enumerate(sigs):
            if sig is not None:
                seen[k].add(sig)
                seen8[k].add(sig[:8])
        total += 1
    if not total:
        return 0.0, 0.0
    return hits / total, hits8 / total


def _estimate_relation_total(data: bytes) -> float:
    """Score global v1.3 : estimation du total mode 10 (descripteurs
    + résidus + en-têtes, extrapolé) depuis un échantillon causal de
    16 Kio construit en bloc 64 puis codé en BWT comme le vrai mode.
    Conservateur mesuré : bloc 64 seul (le vrai mode essaie aussi
    16/32, donc l'estimation majore le total sur l'échantillon) et
    extrapolation linéaire (les références s'accumulent, le total
    réel croît moins vite : gabarits estimé 2 153, réel 1 298 ;
    logs estimé 16 075, réel 5 797 — l'ordre de grandeur suffit à
    trancher contre le meilleur candidat déjà calculé)."""
    sample = data[:16384]
    desc, residuals = _relation_build(sample, 64, "full")
    est = len(mode_bwt_compress(desc)) + len(mode_bwt_compress(residuals))
    return est * len(data) / len(sample)


def _probe_relation(data: bytes) -> bool:
    """Sonde : fraction de blocs de 32 octets dont la signature
    normalisée (+constante, XOR ou affine) a déjà été vue, en exact
    et en tronqué 8 octets (tables séparées par type). Déclenche si
    exact > 0,10 (relation diluée : copie = 1/4 du fichier -> 0,20,
    ratée par l'ancien seuil 0,25) ou tronqué > 0,30 avec exact
    > 0,05 (relation bruitée 5 % : exact 0,08, tronqué 0,33).
    Garde : données déjà très compressibles (ratio zlib < 0,2) et
    exact < 0,9 -> pas de déclenchement (logs exact 0,19/tronqué 0,65
    mais ratio 0,12 : le mode 10 y perd contre BWT, seul le temps
    serait payé ; répétitif exact 0,996 déclenche et gagne).
    Limites mesurées v0.7 : copie décalée/inversée invisibles ici ;
    v1.2 ajoute _probe_align sous garde ratio > 0,85 (voir plus bas).
    v1.3 : quand cette sonde ne déclenche pas mais que les taux
    montrent un potentiel (exact > 0,10 ou tronqué > 0,30 : gabarits
    exact 0,032/tronqué 0,658 ratés ici, logs et col_arith8 bloqués
    par la garde ratio), compress() tranche au score global estimé
    contre le meilleur candidat déjà calculé, pas au ratio."""
    if len(data) < 2048:
        return False
    exact_rate, trunc_rate = _probe_relation_rates(data)
    if exact_rate > 0.10 or (trunc_rate > 0.30 and exact_rate > 0.05):
        if exact_rate < 0.9 and _probe_ratio(data) < 0.2:
            return False
        return True
    # v1.2 : copie décalée/inversée, invisible ci-dessus. Garde ratio
    # > 0,85 mesurée : code (taux vérifié 0,22) et binaire structuré
    # (0,40) déclencheraient sur leurs gabarits répétés et paieraient
    # le mode 10 sans gagner ; les copies décalées/inversées d'une
    # zone aléatoire sont sinon incompressibles (ratio ~1,0). Une
    # copie décalée dans un fichier par ailleurs compressible échappe
    # donc à l'auto (effort="max" la trouve) : limite assumée.
    if _probe_ratio(data) <= 0.85:
        return False
    return _probe_align(data)


def _probe_align(data: bytes) -> bool:
    """Sonde alignement libre v1.2 : index glissant pas 8 des
    signatures de fenêtres de 8 octets (décalé + inversé), blocs de
    32 testés aux offsets 0..7 (toutes les résidus mod 8), candidats
    vérifiés sur le bloc entier au seuil 0,35, au plus 6 par bloc.
    Déclenche si > 10 % des blocs testés sont expliqués. Mesuré :
    décalée/inversée 0,57, aléatoire et colonnes 0,00."""
    sample = data[:65536]
    seen = [dict() for _ in range(6)]
    indexed = total = hits = 0
    for start in range(0, len(sample) - 39, 32):
        while indexed < start - 32:
            w = sample[indexed:indexed + 8]
            for k, sig in enumerate(_win_sigs(w) + _win_sigs(w[::-1])):
                if sig is not None:
                    seen[k][sig] = indexed
            indexed += 8
        if start < 2048:
            continue
        total += 1
        block = sample[start:start + 32]
        cands = {}
        for off in range(8):
            for k, sig in enumerate(_win_sigs(block[off:off + 8])):
                if sig is None:
                    continue
                q = seen[k].get(sig)
                if q is not None and 0 <= q - off and \
                        q - off + 32 <= start:
                    cands.setdefault((q - off, False), k)
                q = seen[3 + k].get(sig)
                if q is not None and 0 <= q - 24 + off and \
                        q - 24 + off + 32 <= start:
                    cands.setdefault((q - 24 + off, True), k)
        for (pos, rev), k in list(cands.items())[:6]:
            ref = sample[pos:pos + 32]
            if rev:
                ref = ref[::-1]
            if k < 2:
                _c, residual = _rel_best_const(block, ref, k == 1)
                score = _rel_score(residual)
            else:
                fit = _rel_affine_fit(block, ref)
                score = _rel_score(fit[2]) if fit else 9e9
            if score <= 0.35 * 32:
                hits += 1
                break
    return total > 0 and hits / total > 0.10


# ------------------------------------------------- transposition par stride
def stride_transpose(data: bytes, stride: int) -> bytes:
    return b"".join(data[i::stride] for i in range(stride))


def stride_untranspose(data: bytes, stride: int, orig_len: int) -> bytes:
    cols, pos = [], 0
    for i in range(stride):
        ln = (orig_len - 1 - i) // stride + 1 if i < orig_len else 0
        cols.append(data[pos:pos + ln])
        pos += ln
    out = bytearray(orig_len)
    for i, col in enumerate(cols):
        out[i::stride] = col
    return bytes(out)


def mode_stride_compress(data: bytes, stride: int) -> bytes:
    return bytes([stride]) + mode_bwt_compress(stride_transpose(data, stride))


def mode_stride_decompress(payload: bytes, orig_len: int) -> bytes:
    stride = payload[0]
    transposed = mode_bwt_decompress(payload[1:], orig_len, 2)
    return stride_untranspose(transposed, stride, orig_len)


def _probe_stride(data: bytes):
    """Détecte un stride d'enregistrements via sonde zlib sur échantillon.
    Retourne le stride si le gain est net, sinon None."""
    if len(data) < 4096:
        return None
    sample = data[:16384]
    plain = len(zlib.compress(sample, 6))
    best_stride, best_len = None, plain
    for stride in (2, 3, 4, 6, 8, 12, 16, 24, 32):
        t = stride_transpose(sample, stride)
        ln = len(zlib.compress(t, 6))
        if ln < best_len:
            best_stride, best_len = stride, ln
    if best_stride and best_len < plain * 0.85:
        return best_stride
    return None


# ------------------------------------------- relations colonnes (mode 11, v0.8)
# v0.9 : relations à DEUX sources (types 6-9) en plus des types v0.8
# (0-5, inchangés). v1.0 : relations à TROIS sources (types 10-13) ;
# les blobs v0.8/v0.9 mode 11 restent lisibles tels quels.
COL_LITERAL, COL_VDELTA, COL_VAFFINE, COL_ADD, COL_XOR, COL_AFFINE, \
    COL_SUM2, COL_DIFF2, COL_XOR2, COL_LIN2, \
    COL_SUM3, COL_MIX3, COL_XOR3, COL_LIN3 = range(14)
COLUMN_STRIDES = (2, 3, 4, 6, 8, 12, 16, 24, 32)


def _col_sample(col: bytes, limit: int = 384) -> bytes:
    """Échantillon réparti sur toute la colonne (pas seulement le début :
    une relation qui n'existe qu'au début ne doit pas être choisie)."""
    if len(col) <= limit:
        return col
    step = len(col) / limit
    return bytes(col[int(i * step)] for i in range(limit))


def _col_variant_flags(variant: str):
    """Variantes d'ablation du mode 11, composables par '+' :
    full (défaut), no_cross (vertical seulement), no_vertical (croisé
    seulement), no_affine (pas d'a*x+b ni de combinaisons linéaires),
    no_two (pas de deux ni trois sources : comportement v0.8 exact),
    no_sum / no_diff / no_xor2 / no_lin2 (retirer une famille
    deux-sources), no_three (pas de trois sources : comportement
    v0.9 exact, filet no_two compris), no_sum3 / no_mix3 / no_xor3 /
    no_lin3 (retirer une famille trois-sources), no_fallback (ne pas
    comparer aux constructions sans trois/deux sources : mesure le
    brut), no_global (v1.3 : ne pas comparer à la construction
    sans-croisé, comportement v1.2 exact)."""
    return {t for t in variant.split("+") if t and t != "full"}


def _col_lin2_fits(smp, ref_a, ref_b):
    """Coefficients (p, q) petits tels que smp ~= p*ref_a + q*ref_b + c
    (mod 256), résolus depuis des triplets de lignes de l'échantillon :
    deux équations de différences, déterminant impair = inversible
    mod 256. Plusieurs triplets répartis pour tolérer le bruit (un
    triplet bruité donne des coefficients quelconques, presque jamais
    petits tous les deux ; le score sur échantillon entier tranche).
    Exclut les cas déjà couverts : somme (1,1), différences (1,-1) et
    (-1,1), et p ou q nul (affine une source)."""
    fits = set()
    n = len(smp)
    for start in (0, n // 6, n // 3, n // 2, 2 * n // 3,
                  5 * n // 6):
        if start + 2 >= n:
            continue
        da1 = (ref_a[start + 1] - ref_a[start]) & 0xFF
        db1 = (ref_b[start + 1] - ref_b[start]) & 0xFF
        dx1 = (smp[start + 1] - smp[start]) & 0xFF
        da2 = (ref_a[start + 2] - ref_a[start]) & 0xFF
        db2 = (ref_b[start + 2] - ref_b[start]) & 0xFF
        dx2 = (smp[start + 2] - smp[start]) & 0xFF
        det = (da1 * db2 - da2 * db1) & 0xFF
        if not det & 1:
            continue
        inv = pow(det, -1, 256)
        p = ((dx1 * db2 - dx2 * db1) * inv) & 0xFF
        q = ((da1 * dx2 - da2 * dx1) * inv) & 0xFF
        ps = p - 256 if p > 127 else p
        qs = q - 256 if q > 127 else q
        if ps and qs and abs(ps) <= 8 and abs(qs) <= 8 \
                and (ps, qs) not in ((1, 1), (1, -1), (-1, 1)):
            fits.add((p, q))
    return fits


def _col_two_candidates(col, smp, cols, samples, screens, j, flags):
    """Candidats deux-sources pour la colonne j : somme, différence
    (deux ordres), XOR de deux colonnes antérieures, et combinaison
    p*y+q*z+c à petits coefficients. Criblage bon marché sur 24
    positions réparties de l'échantillon (constante déduite de la
    première position, désaccords comptés, sortie anticipée dès que
    toutes les familles dépassent la moitié : sur données sans
    relation, presque chaque position désaccorde partout), puis
    évaluation sur l'échantillon entier des seuls survivants, comme
    les candidats une source. Pénalité de score : descripteur de
    4 octets (type + 2 sources + constante), 6 pour lin2."""
    out = []
    idx = screens[0]
    xs = screens[1][j]
    limit = len(idx) // 2
    want_sum = "no_sum" not in flags
    want_diff = "no_diff" not in flags
    want_xor = "no_xor2" not in flags
    want_lin = "no_lin2" not in flags and "no_affine" not in flags
    for k in range(j):
        if len(samples[k]) < len(smp):
            continue
        ys = screens[1][k]
        for l in range(k + 1, j):
            if len(samples[l]) < len(smp):
                continue
            zs = screens[1][l]
            # Désaccords au criblage, constante = première position.
            c_sum = (xs[0] - ys[0] - zs[0]) & 0xFF
            c_dkl = (xs[0] - ys[0] + zs[0]) & 0xFF
            c_dlk = (xs[0] - zs[0] + ys[0]) & 0xFF
            c_xor = xs[0] ^ ys[0] ^ zs[0]
            m_sum = m_dkl = m_dlk = m_xor = 0
            for t in range(1, len(idx)):
                x, y, z = xs[t], ys[t], zs[t]
                if (x - y - z) & 0xFF != c_sum:
                    m_sum += 1
                if (x - y + z) & 0xFF != c_dkl:
                    m_dkl += 1
                if (x - z + y) & 0xFF != c_dlk:
                    m_dlk += 1
                if x ^ y ^ z != c_xor:
                    m_xor += 1
                if m_sum > limit and m_dkl > limit and m_dlk > limit \
                        and m_xor > limit:
                    break
            ref_k, ref_l = samples[k], samples[l]
            passed = []
            if want_sum and m_sum <= limit:
                passed.append((COL_SUM2, k, l))
            if want_diff and m_dkl <= limit:
                passed.append((COL_DIFF2, k, l))
            if want_diff and m_dlk <= limit:
                passed.append((COL_DIFF2, l, k))
            if want_xor and m_xor <= limit:
                passed.append((COL_XOR2, k, l))
            for typ, a, b in passed:
                ref_a, ref_b = samples[a], samples[b]
                if typ == COL_SUM2:
                    vals = [(x - y - z) & 0xFF
                            for x, y, z in zip(smp, ref_a, ref_b)]
                elif typ == COL_DIFF2:
                    vals = [(x - y + z) & 0xFF
                            for x, y, z in zip(smp, ref_a, ref_b)]
                else:
                    vals = [x ^ y ^ z
                            for x, y, z in zip(smp, ref_a, ref_b)]
                c = Counter(vals).most_common(1)[0][0]
                if typ == COL_XOR2:
                    res_smp = bytes(v ^ c for v in vals)
                    fn = lambda col=col, a=a, b=b, c=c: bytes(
                        x ^ y ^ z ^ c
                        for x, y, z in zip(col, cols[a], cols[b]))
                elif typ == COL_SUM2:
                    res_smp = bytes((v - c) & 0xFF for v in vals)
                    fn = lambda col=col, a=a, b=b, c=c: bytes(
                        (x - y - z - c) & 0xFF
                        for x, y, z in zip(col, cols[a], cols[b]))
                else:
                    res_smp = bytes((v - c) & 0xFF for v in vals)
                    fn = lambda col=col, a=a, b=b, c=c: bytes(
                        (x - y + z - c) & 0xFF
                        for x, y, z in zip(col, cols[a], cols[b]))
                out.append((_rel_score(res_smp) + 2.0, typ,
                            bytes([a, b, c]), fn))
            # Linéaire deux sources : seulement si aucune famille
            # simple n'est quasi exacte au criblage (sinon redondant).
            if want_lin and min(m_sum, m_dkl, m_dlk, m_xor) > 2:
                for p, q in _col_lin2_fits(smp, ref_k, ref_l):
                    vals = [(x - p * y - q * z) & 0xFF
                            for x, y, z in zip(smp, ref_k, ref_l)]
                    c = Counter(vals).most_common(1)[0][0]
                    res_smp = bytes((v - c) & 0xFF for v in vals)
                    out.append((
                        _rel_score(res_smp) + 3.0, COL_LIN2,
                        bytes([k, l, p, q, c]),
                        lambda col=col, k=k, l=l, p=p, q=q, c=c: bytes(
                            (x - p * y - q * z - c) & 0xFF
                            for x, y, z in zip(col, cols[k], cols[l]))))
    return out



def _col_lin3_fits(smp, ref_a, ref_b, ref_c, starts=None):
    """Coefficients (p, q, r) petits tels que
    smp ~= p*ref_a + q*ref_b + r*ref_c + c (mod 256), résolus depuis
    des quadruplets de lignes de l'échantillon : trois équations de
    différences, déterminant impair = inversible mod 256 (règle de
    Cramer). Plusieurs quadruplets répartis pour tolérer le bruit
    (starts réduit en sonde, où le coût compte). Exclut les cas déjà
    couverts : un coefficient nul (deux sources) et les trois
    coefficients de valeur absolue 1 (somme signée)."""
    fits = set()
    n = len(smp)
    if starts is None:
        starts = (0, n // 6, n // 3, n // 2, 2 * n // 3, 5 * n // 6)
    for start in starts:
        if start + 3 >= n:
            continue
        a1 = (ref_a[start + 1] - ref_a[start]) & 0xFF
        b1 = (ref_b[start + 1] - ref_b[start]) & 0xFF
        c1 = (ref_c[start + 1] - ref_c[start]) & 0xFF
        x1 = (smp[start + 1] - smp[start]) & 0xFF
        a2 = (ref_a[start + 2] - ref_a[start]) & 0xFF
        b2 = (ref_b[start + 2] - ref_b[start]) & 0xFF
        c2 = (ref_c[start + 2] - ref_c[start]) & 0xFF
        x2 = (smp[start + 2] - smp[start]) & 0xFF
        a3 = (ref_a[start + 3] - ref_a[start]) & 0xFF
        b3 = (ref_b[start + 3] - ref_b[start]) & 0xFF
        c3 = (ref_c[start + 3] - ref_c[start]) & 0xFF
        x3 = (smp[start + 3] - smp[start]) & 0xFF
        det = (a1 * (b2 * c3 - b3 * c2) - b1 * (a2 * c3 - a3 * c2)
               + c1 * (a2 * b3 - a3 * b2)) & 0xFF
        if not det & 1:
            continue
        inv = pow(det, -1, 256)
        p = ((x1 * (b2 * c3 - b3 * c2) - b1 * (x2 * c3 - x3 * c2)
              + c1 * (x2 * b3 - x3 * b2)) * inv) & 0xFF
        q = ((a1 * (x2 * c3 - x3 * c2) - x1 * (a2 * c3 - a3 * c2)
              + c1 * (a2 * x3 - a3 * x2)) * inv) & 0xFF
        r = ((a1 * (b2 * x3 - b3 * x2) - b1 * (a2 * x3 - a3 * x2)
              + x1 * (a2 * b3 - a3 * b2)) * inv) & 0xFF
        ps = p - 256 if p > 127 else p
        qs = q - 256 if q > 127 else q
        rs = r - 256 if r > 127 else r
        if ps and qs and rs and abs(ps) <= 8 and abs(qs) <= 8 \
                and abs(rs) <= 8 \
                and not (abs(ps) == abs(qs) == abs(rs) == 1):
            fits.add((p, q, r))
    return fits


def _three_windows(screens, stride, fractions=(0, 0.25, 0.5, 0.75),
                   width=4):
    """Fenêtres de signatures trois-sources : fenêtres de `width`
    positions du criblage (positions réparties de l'échantillon ;
    width=8 en construction pour éviter les collisions de signatures
    sur texte à petit alphabet, width=4 en sonde). Pour chaque
    fenêtre, signatures normalisées de toutes les colonnes (différences
    depuis la première position, XOR depuis la première) et tables des
    sommes signées / XOR de paires de colonnes : chercher une relation
    trois sources devient chercher la signature manquante, sans
    énumérer les triplets. Une fenêtre propre suffit (bruit toléré)."""
    idx, values = screens
    starts = []
    for start in (int(f * len(idx)) for f in fractions):
        start = min(start, max(0, len(idx) - width))
        if start not in starts:
            starts.append(start)
    if not starts and len(idx) >= 2:
        starts = [0]
    windows = []
    for start in starts:
        width = min(width, len(idx) - start)
        dsigs, xsigs = [], []
        for j in range(stride):
            vals = values[j][start:start + width]
            dsigs.append(bytes((x - vals[0]) & 0xFF for x in vals))
            xsigs.append(bytes(x ^ vals[0] for x in vals))
        pair_sum, pair_xor = {}, {}
        for k in range(stride):
            for l in range(k + 1, stride):
                dk, dl = dsigs[k], dsigs[l]
                for sk in (1, -1):
                    for sl in (1, -1):
                        sig = bytes((sk * dk[i] + sl * dl[i]) & 0xFF
                                    for i in range(width))
                        pair_sum.setdefault(sig, []).append((k, l, sk, sl))
                sig = bytes(xsigs[k][i] ^ xsigs[l][i]
                            for i in range(width))
                pair_xor.setdefault(sig, []).append((k, l))
        windows.append((dsigs, xsigs, pair_sum, pair_xor))
    return windows


def _three_specs(windows, j, eligible, want_signed, want_xor,
                 limit=4096):
    """Spécifications candidates trois-sources pour la colonne j,
    dédupliquées : ("signed", (k,l,m), (s1,s2,s3)) et ("xor", (k,l,m)).
    Sources toutes antérieures à j et éligibles (échantillon assez
    long). Faux positif aléatoire : signature de 3 octets utiles,
    ~256^-3 par recherche, négligeable sur données aléatoires ; sur
    texte périodique à petit alphabet les collisions peuvent au
    contraire générer des milliers de spécifications, d'où le plafond
    `limit` (1 en sonde : seule l'existence compte)."""
    specs = {}
    elig = set(eligible)
    for dsigs, xsigs, pair_sum, pair_xor in windows:
        if want_signed:
            dj = dsigs[j]
            width = len(dj)
            for m in eligible:
                dm = dsigs[m]
                for sm in (1, -1):
                    need = bytes((dj[i] - sm * dm[i]) & 0xFF
                                 for i in range(width))
                    for k, l, sk, sl in pair_sum.get(need, ()):
                        if k >= j or l >= j or m in (k, l) \
                                or k not in elig or l not in elig:
                            continue
                        signs = {k: sk, l: sl, m: sm}
                        triple = tuple(sorted(signs))
                        key = ("signed", triple,
                               tuple(signs[t] for t in triple))
                        specs[key] = key
                        if len(specs) >= limit:
                            return list(specs.values())
        if want_xor:
            xj = xsigs[j]
            width = len(xj)
            for m in eligible:
                xm = xsigs[m]
                need = bytes(xj[i] ^ xm[i] for i in range(width))
                for k, l in pair_xor.get(need, ()):
                    if k >= j or l >= j or m in (k, l) \
                            or k not in elig or l not in elig:
                        continue
                    triple = tuple(sorted((k, l, m)))
                    specs[("xor", triple)] = ("xor", triple)
                    if len(specs) >= limit:
                        return list(specs.values())
    return list(specs.values())


def _col_three_candidates(col, smp, cols, samples, windows, screens,
                          j, flags, stride):
    """Candidats trois-sources pour la colonne j : somme signée
    s1*y+s2*z+s3*w+c (type 10 si tous +, type 11 sinon, masque des
    signes négatifs), XOR y^z^w^c (type 12), combinaison linéaire
    p*y+q*z+r*w+c à petits coefficients (type 13, stride <= 16
    seulement : au-delà le nombre de triplets à résoudre explose,
    limite assumée). Candidats somme/XOR découverts par signatures
    de paires (voir _three_windows), évalués sur l'échantillon
    entier comme les candidats une/deux sources. Pénalités de score :
    descripteur de 5 octets (somme/XOR), 6 (mixte), 8 (lin3).
    Au plus 256 candidats criblés sont évalués par colonne et la
    recherche s'arrête dès qu'un candidat est exact à pénalité
    minimale : borne le
    temps sur texte périodique à collisions massives, au prix d'une
    opportunité éventuellement manquée là (jamais une régression :
    le filet no_three compare au total réel)."""
    out = []
    want_sum = "no_sum3" not in flags
    want_mix = "no_mix3" not in flags
    want_xor = "no_xor3" not in flags
    want_lin = "no_lin3" not in flags and "no_affine" not in flags \
        and stride <= 16
    eligible = [i for i in range(j) if len(samples[i]) >= len(smp)]
    if len(eligible) < 3:
        return out
    specs = _three_specs(windows, j, eligible,
                         want_sum or want_mix, want_xor)
    # Criblage sur les 24 positions avant évaluation sur l'échantillon
    # entier : sur texte à petit alphabet, les collisions de
    # signatures peuvent générer des milliers de faux candidats.
    xs = screens[1][j]

    def screened(vals):
        c = Counter(vals).most_common(1)[0][0]
        return sum(1 for v in vals if v != c) <= len(vals) // 2
    best_signed_score = None
    best_total = None
    evaluated = 0
    for spec in specs:
        if evaluated >= 256:
            break
        if spec[0] == "signed":
            _kind, (k, l, m), signs = spec
            if signs == (1, 1, 1) and not want_sum:
                continue
            if signs != (1, 1, 1) and not want_mix:
                continue
            if not screened([(x - signs[0] * y - signs[1] * z
                              - signs[2] * w) & 0xFF
                             for x, y, z, w in zip(
                                 xs, screens[1][k], screens[1][l],
                                 screens[1][m])]):
                continue
            evaluated += 1
            refs = (samples[k], samples[l], samples[m])
            vals = [(x - signs[0] * y - signs[1] * z - signs[2] * w)
                    & 0xFF for x, y, z, w in zip(smp, *refs)]
            c = Counter(vals).most_common(1)[0][0]
            res_smp = bytes((v - c) & 0xFF for v in vals)
            score = _rel_score(res_smp)
            if best_signed_score is None or score < best_signed_score:
                best_signed_score = score
            if signs == (1, 1, 1):
                typ, params, penalty = COL_SUM3, bytes([k, l, m, c]), 2.5
            else:
                mask = sum(1 << t for t in range(3) if signs[t] < 0)
                typ = COL_MIX3
                params, penalty = bytes([k, l, m, mask, c]), 3.0
            if best_total is None or score + penalty < best_total:
                best_total = score + penalty
            out.append((score + penalty, typ, params,
                        lambda col=col, k=k, l=l, m=m, signs=signs, c=c:
                        bytes((x - signs[0] * y - signs[1] * z
                               - signs[2] * w - c) & 0xFF
                              for x, y, z, w in zip(
                                  col, cols[k], cols[l], cols[m]))))
            if best_total is not None and best_total <= 2.5:
                break
        else:
            _kind, (k, l, m) = spec
            if not screened([x ^ y ^ z ^ w for x, y, z, w in zip(
                    xs, screens[1][k], screens[1][l], screens[1][m])]):
                continue
            evaluated += 1
            refs = (samples[k], samples[l], samples[m])
            vals = [x ^ y ^ z ^ w for x, y, z, w in zip(smp, *refs)]
            c = Counter(vals).most_common(1)[0][0]
            res_smp = bytes(v ^ c for v in vals)
            score = _rel_score(res_smp)
            if best_signed_score is None or score < best_signed_score:
                best_signed_score = score
            if best_total is None or score + 2.5 < best_total:
                best_total = score + 2.5
            out.append((score + 2.5, COL_XOR3, bytes([k, l, m, c]),
                        lambda col=col, k=k, l=l, m=m, c=c: bytes(
                            x ^ y ^ z ^ w ^ c
                            for x, y, z, w in zip(
                                col, cols[k], cols[l], cols[m]))))
            if best_total is not None and best_total <= 2.5:
                break
    # Linéaire trois sources : seulement si aucune famille simple
    # n'est quasi exacte sur l'échantillon (sinon redondant).
    if want_lin and (best_signed_score is None
                     or best_signed_score > 0.03 * len(smp)):
        for ai in range(len(eligible)):
            for bi in range(ai + 1, len(eligible)):
                for ci in range(bi + 1, len(eligible)):
                    k, l, m = eligible[ai], eligible[bi], eligible[ci]
                    for p, q, r in _col_lin3_fits(
                            smp, samples[k], samples[l], samples[m]):
                        if not screened(
                                [(x - p * y - q * z - r * w) & 0xFF
                                 for x, y, z, w in zip(
                                     xs, screens[1][k], screens[1][l],
                                     screens[1][m])]):
                            continue
                        vals = [(x - p * y - q * z - r * w) & 0xFF
                                for x, y, z, w in zip(
                                    smp, samples[k], samples[l],
                                    samples[m])]
                        c = Counter(vals).most_common(1)[0][0]
                        res_smp = bytes((v - c) & 0xFF for v in vals)
                        out.append((
                            _rel_score(res_smp) + 4.0, COL_LIN3,
                            bytes([k, l, m, p, q, r, c]),
                            lambda col=col, k=k, l=l, m=m, p=p, q=q,
                            r=r, c=c: bytes(
                                (x - p * y - q * z - r * w - c) & 0xFF
                                for x, y, z, w in zip(
                                    col, cols[k], cols[l], cols[m]))))
    return out


def _column_build(data: bytes, stride: int, flags):
    """Retourne la liste des constructions (descripteurs, résidus) à
    comparer au plus petit total réel pour un stride. flags : voir
    _col_variant_flags. Choix du prédicteur sur échantillon, résidu
    calculé sur la colonne entière ; seuil d'acceptation 0,7 comme le
    mode 10. Les candidats deux-sources (v0.9) ne sont cherchés que si
    le meilleur candidat v0.8 n'explique pas déjà quasi parfaitement
    la colonne (score > 3 % de l'échantillon), et les trois-sources
    (v1.0) seulement si le meilleur candidat une/deux sources ne
    l'explique pas non plus : rien à gagner sinon, et c'est là que le
    criblage coûterait pour rien. Constructions comparées (candidats
    partagés, mêmes choix que des constructions séparées) : complète,
    sans trois sources (= v0.9) et sans deux sources (= v0.8), selon
    les flags ; no_fallback ne garde que la complète (brut). v1.3
    score global : en variante pleine seulement, une quatrième
    construction sans-croisé (littéral + vertical, = no_cross) est
    aussi comparée au total réel — un prédicteur croisé choisi au
    score local ne peut plus dégrader la structure globale du BWT
    (col_arith8 : no_cross 91 battait le complet 112 depuis v0.8).
    Les variantes d'ablation gardent leurs chiffres exacts (no_two
    = v0.8, no_three = v0.9, full+no_global = v1.2)."""
    cols = [data[j::stride] for j in range(stride)]
    samples = [_col_sample(c) for c in cols]
    # Positions de criblage deux-sources : 24 positions réparties de
    # l'échantillon (les échantillons de colonnes plus courtes sont
    # préfixés, les positions restent valides par colonne).
    two_allowed = "no_cross" not in flags and "no_two" not in flags
    three_allowed = two_allowed and "no_three" not in flags
    screens = None
    if two_allowed:
        n = max(len(s) for s in samples)
        idx = list(range(0, n, max(1, n // 24)))[:24] or [0]
        screens = (idx, [[s[i] if i < len(s) else 0 for i in idx]
                          for s in samples])
    windows = _three_windows(screens, stride, width=8) \
        if three_allowed else None
    # Constructions à produire : 0 complète, 1 sans trois, 2 sans deux,
    # 3 sans-croisé (v1.3, variante pleine seulement).
    if "no_fallback" in flags:
        needed = [0]
    elif not flags:
        needed = [0, 1, 2, 3]
    elif three_allowed:
        needed = [0, 1, 2]
    elif two_allowed:
        needed = [1, 2]
    else:
        needed = [2]
    outs = [(bytearray(), bytearray()) for _ in range(4)]
    for j, col in enumerate(cols):
        smp = samples[j]
        # (score échantillon, type, params, fonction résidu colonne entière)
        candidates = [(_rel_score(smp) + 0.5, COL_LITERAL, b"",
                       lambda c=col: c)]
        if "no_vertical" not in flags and len(col) >= 2:
            # delta vertical : diffs sur paires consécutives échantillonnées
            idx = range(1, len(col), max(1, len(col) // 384))
            diffs = [(col[i] - col[i - 1]) & 0xFF for i in idx]
            d = Counter(diffs).most_common(1)[0][0]
            res_smp = bytes([smp[0]] + [(x - d) & 0xFF for x in diffs[:len(smp) - 1]])
            candidates.append((
                _rel_score(res_smp) + 1.0, COL_VDELTA, bytes([d]),
                lambda c=col, d=d: bytes(
                    [c[0]] + [(c[i] - c[i - 1] - d) & 0xFF
                              for i in range(1, len(c))])))
            if "no_affine" not in flags:
                prev = bytes(col[i - 1] for i in idx)
                cur = bytes(col[i] for i in idx)
                fit = _rel_affine_fit(cur, prev)
                if fit:
                    a, b, res_fit = fit
                    candidates.append((
                        _rel_score(res_fit) + 1.5, COL_VAFFINE,
                        bytes([a, b]),
                        lambda c=col, a=a, b=b: bytes(
                            [c[0]] + [(c[i] - a * c[i - 1] - b) & 0xFF
                                      for i in range(1, len(c))])))
        n_vertical = len(candidates)  # littéral + vertical (slot 3 v1.3)
        if "no_cross" not in flags:
            for k in range(j):
                ref_smp = samples[k][:len(smp)]
                if len(ref_smp) < len(smp):
                    continue
                for xor, typ in ((False, COL_ADD), (True, COL_XOR)):
                    c, res_smp = _rel_best_const(smp, ref_smp, xor)
                    if xor:
                        fn = lambda col=col, k=k, c=c: bytes(
                            x ^ y ^ c for x, y in zip(col, cols[k]))
                    else:
                        fn = lambda col=col, k=k, c=c: bytes(
                            (x - y - c) & 0xFF
                            for x, y in zip(col, cols[k]))
                    candidates.append((_rel_score(res_smp) + 1.0, typ,
                                       bytes([k, c]), fn))
                if "no_affine" not in flags:
                    fit = _rel_affine_fit(smp, ref_smp)
                    if fit:
                        a, b, res_smp = fit
                        candidates.append((
                            _rel_score(res_smp) + 1.5, COL_AFFINE,
                            bytes([k, a, b]),
                            lambda col=col, k=k, a=a, b=b: bytes(
                                (x - a * y - b) & 0xFF
                                for x, y in zip(col, cols[k]))))
            if screens is not None and j >= 2 and \
                    min(c[0] for c in candidates) > 0.03 * len(smp):
                two = _col_two_candidates(
                    col, smp, cols, samples, screens, j, flags)
            else:
                two = []
            if windows is not None and j >= 3 and \
                    min(c[0] for c in candidates + two) > 0.03 * len(smp):
                three = _col_three_candidates(
                    col, smp, cols, samples, windows, screens, j, flags,
                    stride)
            else:
                three = []
        else:
            two = []
            three = []
        cand_lists = (candidates + two + three, candidates + two,
                      candidates, candidates[:n_vertical])
        for slot in needed:
            d_out, r_out = outs[slot]
            ok = [c for c in cand_lists[slot]
                  if c[1] == COL_LITERAL or c[0] <= 0.7 * max(1, len(smp))]
            _score, typ, params, fn = min(ok, key=lambda c: c[0])
            d_out.append(typ)
            d_out += params
            r_out += fn()
    return [(bytes(outs[slot][0]), bytes(outs[slot][1]))
            for slot in needed]


def mode_column_compress(data: bytes, variant: str = "full",
                         strides=None) -> bytes:
    """Mode 11 : relations entre colonnes. Essaie les strides candidats
    (sonde en auto, tous en forcé) et garde le plus petit total réel,
    descripteurs et en-têtes compris. v0.9/v1.0 : les constructions
    sans deux sources (no_two, v0.8) et sans trois sources (no_three,
    v0.9) sont aussi construites et comparées au total réel — un
    prédicteur multi-sources choisi au score local ne peut donc pas
    dégrader la taille par rapport à la version précédente, seulement
    coûter du temps (leçon col_arith8 v0.8 : no_cross battait le
    complet). no_fallback retire ces comparaisons pour l'ablation."""
    if strides is None:
        strides = COLUMN_STRIDES
    flags = _col_variant_flags(variant)
    # Construire tous les strides candidats est bon marché (choix sur
    # échantillon) ; le BWT du résidu domine le temps. On ne BWT donc
    # que les 2 meilleurs strides au score de résidu de chaque
    # construction (approximation mesurée v0.8), dédupliqués quand les
    # deux constructions coïncident, puis plus petit total réel.
    best = None
    seen = set()
    builds_per_construction = [[], [], [], []]
    for stride in strides:
        if stride >= len(data) or len(data) // stride < 4:
            continue
        for slot, built in enumerate(_column_build(data, stride, flags)):
            desc, residuals = built
            builds_per_construction[slot].append(
                (_rel_score(residuals) + 3 * len(desc), stride,
                 desc, residuals))
    # Élagage v1.3 : la construction sans-croisé (4e groupe, variante
    # pleine) ne paie ses BWT que si son meilleur score de résidu est
    # dans un facteur 2 des autres constructions (col_arith8 1 039
    # contre 1 097 : gardée et gagnante ; col_affine16 79 877 contre
    # 20 088 : écartée, elle perdait 55 159 contre 16 785). Heuristique
    # assumée : un résidu vertical très répétitif au score élevé mais
    # au BWT minuscule pourrait être écarté à tort.
    if builds_per_construction[3] and any(builds_per_construction[:3]):
        best_other = min(b[0] for builds in builds_per_construction[:3]
                         for b in builds)
        if min(b[0] for b in builds_per_construction[3]) > 2 * best_other:
            builds_per_construction[3] = []
    for builds in builds_per_construction:
        builds.sort(key=lambda b: b[0])
        for _score, stride, desc, residuals in builds[:2]:
            key = (stride, desc, residuals)
            if key in seen:
                continue
            seen.add(key)
            desc_blob = mode_bwt_compress(desc)
            res_blob = mode_bwt_compress(residuals)
            payload = bytearray([stride])
            put_varint(payload, len(desc))
            put_varint(payload, len(desc_blob))
            payload += desc_blob
            payload += res_blob
            if best is None or len(payload) < len(best):
                best = bytes(payload)
    if best is None:  # trop petit pour des colonnes : stride 1 littéral
        desc, residuals = bytes([COL_LITERAL]), data
        desc_blob = mode_bwt_compress(desc)
        payload = bytearray([1])
        put_varint(payload, len(desc))
        put_varint(payload, len(desc_blob))
        payload += desc_blob
        payload += mode_bwt_compress(residuals)
        best = bytes(payload)
    return best


def mode_column_decompress(payload: bytes, orig_len: int) -> bytes:
    stride = payload[0]
    desc_len, pos = get_varint(payload, 1)
    desc_blob_len, pos = get_varint(payload, pos)
    desc = mode_bwt_decompress(payload[pos:pos + desc_blob_len], desc_len, 2)
    residuals = mode_bwt_decompress(payload[pos + desc_blob_len:], orig_len, 2)
    cols = []
    dpos = rpos = 0
    for j in range(stride):
        ln = (orig_len - 1 - j) // stride + 1 if j < orig_len else 0
        typ = desc[dpos]
        dpos += 1
        residual = residuals[rpos:rpos + ln]
        rpos += ln
        if typ == COL_LITERAL or ln == 0:
            col = residual
        elif typ == COL_VDELTA:
            d = desc[dpos]
            dpos += 1
            out = bytearray(ln)
            acc = residual[0]
            out[0] = acc
            for i in range(1, ln):
                acc = (acc + d + residual[i]) & 0xFF
                out[i] = acc
            col = bytes(out)
        elif typ == COL_VAFFINE:
            a, b = desc[dpos], desc[dpos + 1]
            dpos += 2
            out = bytearray(ln)
            acc = residual[0]
            out[0] = acc
            for i in range(1, ln):
                acc = (residual[i] + a * acc + b) & 0xFF
                out[i] = acc
            col = bytes(out)
        elif typ in (COL_ADD, COL_XOR, COL_AFFINE):
            k = desc[dpos]
            dpos += 1
            ref = cols[k]
            if typ == COL_ADD:
                c = desc[dpos]
                dpos += 1
                col = bytes((residual[i] + ref[i] + c) & 0xFF
                            for i in range(ln))
            elif typ == COL_XOR:
                c = desc[dpos]
                dpos += 1
                col = bytes(residual[i] ^ ref[i] ^ c for i in range(ln))
            else:
                a, b = desc[dpos], desc[dpos + 1]
                dpos += 2
                col = bytes((residual[i] + a * ref[i] + b) & 0xFF
                            for i in range(ln))
        elif typ in (COL_SUM2, COL_DIFF2, COL_XOR2, COL_LIN2):
            # Deux sources antérieures (v0.9) : déjà reconstruites.
            k, l = desc[dpos], desc[dpos + 1]
            dpos += 2
            ref_a, ref_b = cols[k], cols[l]
            if typ == COL_LIN2:
                p, q, c = desc[dpos], desc[dpos + 1], desc[dpos + 2]
                dpos += 3
                col = bytes((residual[i] + p * ref_a[i] + q * ref_b[i] + c)
                            & 0xFF for i in range(ln))
            else:
                c = desc[dpos]
                dpos += 1
                if typ == COL_SUM2:
                    col = bytes((residual[i] + ref_a[i] + ref_b[i] + c)
                                & 0xFF for i in range(ln))
                elif typ == COL_DIFF2:
                    col = bytes((residual[i] + ref_a[i] - ref_b[i] + c)
                                & 0xFF for i in range(ln))
                else:
                    col = bytes(residual[i] ^ ref_a[i] ^ ref_b[i] ^ c
                                for i in range(ln))
        elif typ in (COL_SUM3, COL_MIX3, COL_XOR3, COL_LIN3):
            # Trois sources antérieures (v1.0) : déjà reconstruites.
            k, l, m = desc[dpos], desc[dpos + 1], desc[dpos + 2]
            dpos += 3
            ref_a, ref_b, ref_c = cols[k], cols[l], cols[m]
            if typ == COL_LIN3:
                p, q, r, c = desc[dpos:dpos + 4]
                dpos += 4
                col = bytes((residual[i] + p * ref_a[i] + q * ref_b[i]
                             + r * ref_c[i] + c) & 0xFF
                            for i in range(ln))
            elif typ == COL_XOR3:
                c = desc[dpos]
                dpos += 1
                col = bytes(residual[i] ^ ref_a[i] ^ ref_b[i]
                            ^ ref_c[i] ^ c for i in range(ln))
            else:
                if typ == COL_MIX3:
                    mask = desc[dpos]
                    dpos += 1
                    signs = tuple(-1 if mask >> t & 1 else 1
                                  for t in range(3))
                else:
                    signs = (1, 1, 1)
                c = desc[dpos]
                dpos += 1
                col = bytes((residual[i] + signs[0] * ref_a[i]
                             + signs[1] * ref_b[i]
                             + signs[2] * ref_c[i] + c) & 0xFF
                            for i in range(ln))
        else:
            raise ValueError(f"type colonne inconnu {typ}")
        cols.append(col)
    out = bytearray(orig_len)
    for j, col in enumerate(cols):
        out[j::stride] = col
    return bytes(out)


def _probe_columns(data: bytes):
    """Sonde colonnes : pour chaque stride, fraction de colonnes
    expliquées sur échantillon (signature normalisée +constante/XOR/
    affine partagée avec une colonne antérieure, préfixe 8 pour tolérer
    le bruit, progression verticale quasi constante, ou — v0.9 —
    signature somme/différence/XOR de deux colonnes antérieures sur
    une fenêtre de 4 lignes, 4 fenêtres réparties : une seule fenêtre
    propre suffit, donc le bruit à 5 % laisse passer). Si aucun stride
    ne passe le seuil, une passe lin2 (p*y+q*z+c, coefficients résolus
    sur fenêtres de 8 lignes) cherche les relations linéaires deux
    sources pures, invisibles aux signatures somme/diff/XOR ; elle ne
    tourne que dans ce cas, son coût (~20 ms mesurés) n'est payé que
    là où rien n'a déclenché. Même logique v1.0 : si toujours rien,
    une passe trois-sources (signatures de paires somme signée/XOR,
    lin3 stride <= 16) cherche les relations trois sources pures. Retourne au plus 3 strides : le meilleur
    au score, le plus petit au-dessus du seuil (un multiple du vrai
    stride explique aussi, et les grands strides gonflent la fraction
    expliquée car les paires sources y sont plus nombreuses — mesuré
    sur la série arithmétique : sans le petit stride, l'auto passait
    de 1 280 à 1 808), et le deuxième au score. Garde-fou : le mode 11
    n'entre en auto que si la sonde voit des relations ; sinon seul
    le temps de sonde est payé."""
    if len(data) < 2048:
        return []
    fracs = {}
    explained_by_stride = {}
    for stride in COLUMN_STRIDES:
        rows = min(64, len(data) // stride)
        if rows < 16:
            continue
        sample = data[:stride * rows]
        seen = [set(), set(), set()]
        explained = set()
        for j in range(stride):
            col = sample[j::stride]
            sigs = [bytes((x - col[0]) & 0xFF for x in col[:8]),
                    bytes(x ^ col[0] for x in col[:8]),
                    (_sig_affine(col[:24]) or b"")[:8]]
            cross = any(sig and sig in seen[t] for t, sig in enumerate(sigs))
            diffs = [(col[i] - col[i - 1]) & 0xFF for i in range(1, len(col))]
            vertical = diffs and Counter(diffs).most_common(1)[0][1] >= 0.8 * len(diffs)
            if cross or vertical:
                explained.add(j)
            for t, sig in enumerate(sigs):
                if sig:
                    seen[t].add(sig)
        # Deux sources (v0.9) : signatures normalisées par fenêtre,
        # recherche par table de hachage de la signature manquante.
        # Faux positif aléatoire : signature de 4 octets dont le
        # premier est toujours 0, soit ~256^-3 par paire comparée.
        cols_sample = [sample[j::stride] for j in range(stride)]
        for start in (0, rows // 4, rows // 2, 3 * rows // 4):
            if start + 4 > rows:
                continue
            dsigs = [bytes((c[start + i] - c[start]) & 0xFF
                           for i in range(4)) for c in cols_sample]
            xsigs = [bytes(c[start + i] ^ c[start]
                           for i in range(4)) for c in cols_sample]
            dmap, xmap = {}, {}
            for j in range(stride):
                if j >= 2 and j not in explained:
                    dj, xj = dsigs[j], xsigs[j]
                    for k in range(j):
                        dk = dsigs[k]
                        need_sum = bytes((dj[i] - dk[i]) & 0xFF
                                         for i in range(4))
                        l = dmap.get(need_sum)
                        if l is None or l == k:
                            need_diff = bytes((dk[i] - dj[i]) & 0xFF
                                              for i in range(4))
                            l = dmap.get(need_diff)
                        if l is None or l == k:
                            xk = xsigs[k]
                            need_xor = bytes(xj[i] ^ xk[i]
                                             for i in range(4))
                            l = xmap.get(need_xor)
                        if l is not None and l != k:
                            explained.add(j)
                            break
                dmap.setdefault(dsigs[j], j)
                xmap.setdefault(xsigs[j], j)
        explained_by_stride[stride] = explained
        fracs[stride] = len(explained) / stride
    if fracs and max(fracs.values()) < 0.34:
        # Passe lin2 (v0.9) : p*y+q*z+c à petits coefficients, résolus
        # depuis des paires d'équations de différences sur fenêtres de
        # 8 lignes (déterminant impair requis, probabilité 3/8 par
        # paire d'équations : trois paires x deux fenêtres donnent
        # ~94 % de détection par colonne exacte), vérifiés sur toute
        # la fenêtre. Faux positif aléatoire négligeable (8 lignes).
        for stride in COLUMN_STRIDES:
            rows = min(64, len(data) // stride)
            if rows < 16 or stride not in fracs:
                continue
            sample = data[:stride * rows]
            cols_sample = [sample[j::stride] for j in range(stride)]
            explained = explained_by_stride[stride]
            for start in (0, rows // 2):
                if start + 8 > rows:
                    continue
                d = [[(c[start + i] - c[start]) & 0xFF for i in range(8)]
                     for c in cols_sample]
                for j in range(2, stride):
                    if j in explained:
                        continue
                    dj = d[j]
                    found = False
                    for k in range(j):
                        dk = d[k]
                        for l in range(k + 1, j):
                            dl = d[l]
                            for r1, r2 in ((1, 2), (3, 4), (5, 6)):
                                det = (dk[r1] * dl[r2]
                                       - dk[r2] * dl[r1]) & 0xFF
                                if not det & 1:
                                    continue
                                inv = pow(det, -1, 256)
                                p = ((dj[r1] * dl[r2]
                                      - dj[r2] * dl[r1]) * inv) & 0xFF
                                q = ((dk[r1] * dj[r2]
                                      - dk[r2] * dj[r1]) * inv) & 0xFF
                                ps = p - 256 if p > 127 else p
                                qs = q - 256 if q > 127 else q
                                if ps and qs and abs(ps) <= 8 \
                                        and abs(qs) <= 8 and (ps, qs) \
                                        not in ((1, 1), (1, -1), (-1, 1)) \
                                        and all((p * dk[i] + q * dl[i])
                                                & 0xFF == dj[i]
                                                for i in range(8)):
                                    explained.add(j)
                                    found = True
                                    break
                            if found:
                                break
                        if found:
                            break
            fracs[stride] = len(explained) / stride
    if fracs and max(fracs.values()) < 0.34:
        # Passe trois-sources (v1.0) : somme signée/XOR par signatures
        # de paires sur 2 fenêtres (une propre suffit, bruit toléré),
        # et lin3 p*y+q*z+r*w+c pour stride <= 16 (coefficients
        # résolus sur fenêtres de 8 lignes, vérifiés sur toute la
        # fenêtre). Ne tourne que si rien n'a déclenché : une relation
        # trois sources pure est invisible aux passes une/deux/lin2.
        for stride in COLUMN_STRIDES:
            rows = min(64, len(data) // stride)
            if rows < 16 or stride not in fracs:
                continue
            sample = data[:stride * rows]
            cols_sample = [sample[j::stride] for j in range(stride)]
            explained = explained_by_stride[stride]
            windows = _three_windows((list(range(rows)), cols_sample),
                                     stride, fractions=(0, 0.5))
            for j in range(3, stride):
                if j not in explained and _three_specs(
                        windows, j, list(range(j)), True, True, limit=1):
                    explained.add(j)
            if stride <= 16:
                for start in (0, rows // 2):
                    if start + 8 > rows:
                        continue
                    slices = [c[start:start + 8] for c in cols_sample]
                    for j in range(3, stride):
                        if j in explained:
                            continue
                        found = False
                        for k in range(j):
                            for l in range(k + 1, j):
                                for m in range(l + 1, j):
                                    for p, q, r in _col_lin3_fits(
                                            slices[j], slices[k],
                                            slices[l], slices[m],
                                            starts=(0, 2)):
                                        if all(
                                                (p * (slices[k][i]
                                                      - slices[k][0])
                                                 + q * (slices[l][i]
                                                        - slices[l][0])
                                                 + r * (slices[m][i]
                                                        - slices[m][0]))
                                                & 0xFF
                                                == (slices[j][i]
                                                    - slices[j][0]) & 0xFF
                                                for i in range(8)):
                                            explained.add(j)
                                            found = True
                                            break
                                    if found:
                                        break
                                if found:
                                    break
                            if found:
                                break
            fracs[stride] = len(explained) / stride
    scored = []
    for stride, frac in fracs.items():
        if frac >= 0.34:
            # Pénalité de stride : un multiple du vrai stride explique
            # aussi (sous-colonnes), mais le vrai stride donne des
            # descripteurs plus courts et le meilleur total mesuré.
            scored.append((frac - 0.004 * stride, stride))
    if not scored:
        return []
    scored.sort(reverse=True)
    ranked = [stride for _score, stride in scored]
    selected = []
    for stride in (ranked[0], min(ranked),
                   ranked[1] if len(ranked) > 1 else None):
        if stride is not None and stride not in selected:
            selected.append(stride)
    return selected[:3]


# ------------------------------------------------- v1.1 moteur rapide adaptatif
# Architecture (nouvelle passe, mesurée — pas une invention revendiquée) :
#   sonde/classification (magic + échantillon) -> transformée réversible
#   spécialisée (image planaire+filtre, audio planaire+delta, enregistrements
#   transposés, delta générique) -> noyau entropique C de la bibliothèque
#   standard (zlib/bz2, seuls disponibles sur le serveur) choisi sur
#   échantillon -> blocs indépendants compressés en parallèle (threads,
#   le noyau C relâche le GIL) pour les gros fichiers.
# Les transformées delta sont calculées en arithmétique SWAR sur grands
# entiers (C) plutôt qu'en boucle Python : c'est ce qui rend le moteur
# rapide en Python pur. Familles connues : filtres PNG, formats colonnaires,
# delta, LZ77/Huffman (zlib), BWT (bz2). L'assemblage sonde+transformée+
# choix de noyau+parallèle est l'expérience ; chiffres : fast_results.md.
import bz2 as _bz2
import os as _os
from concurrent.futures import ThreadPoolExecutor as _TPE

FAST_BLOCK = 4194304
_FAST_CODECS = {0: "stocké", 1: "zlib-1", 2: "zlib-6", 3: "zlib-9", 4: "bz2-9", 5: "zstd-1", 6: "zstd-3", 7: "lzma-0", 8: "zlib-huffman", 9: "lzma-6", 10: "delta+lzma-6"}
try:
    from compression import zstd as _zstd
except Exception:
    _zstd = None
try:
    import lzma as _lzma
except Exception:
    _lzma = None
_FAST_TRANSFORMS = {0: "aucune", 1: "planaire+delta", 2: "transposé+delta",
                    3: "image planaire+filtre", 4: "audio planaire+delta",
                    5: "delta", 6: "xor-delta",
                    7: "texte encodé reconnu (hex/base64) décodé puis cascade",
                    8: "surf intuitif par segments v1.6",
                    9: "flottants décimaux ALP (entiers x10^-e, plans)",
                    10: "CSV décimal (squelette + entiers x10^-e en plans)",
                    11: "JSON décimal (squelette + entiers x10^-e en plans)",
                    12: "JSON décimal par clé/position v2.0 (squelette + entiers x10^-e en plans)",
                    13: "exposant flottant séparé v2.1 (BF16/FP16/FP32, Huffman seul)",
                    14: "tableau creux v2.2 (bitmap packé + valeurs non nulles, Huffman seul)",
                    15: "flux typés logs v2.3-v4.3 (UUID/horodatages ISO/Apache/syslog/IPv4/MAC/JWT/hexadécimaux nus/IPv6 canonique/dates-heures seules en flux latéraux)",
                    16: "BCJ x86 ELF v2.7 (adresses relatives CALL/JMP -> absolues, probe décidé)",
                    17: "chaînes JSON par clé v3.3 (dictionnaire de valeurs + codes)",
                    18: "JSON chaînes+nombres v3.4 (dictionnaire + plans par clé)",
                    19: "CSV colonnaire v3.5 (dictionnaire + plans par colonne)",
                    20: "clé=valeur v3.6 (dictionnaire + plans par clé)",
                    21: "valeurs YAML/XML v3.7 (dictionnaire + plans par clé/tag)",
                    22: "front-coding de lignes v4.4 (suffixes + longueurs de préfixe commun)",
                    23: "conteneur ZIP/gzip v5.7 (squelette verbatim + contenus deflate reproductibles en solide)",
                    24: "PNG v5.8 (squelette verbatim + flux IDAT/zTXt/iCCP reproductibles en solide)",
                    25: "PDF v5.9 (squelette verbatim + flux ASCII85/FlateDecode reproductibles en solide)",
                    26: "JPEG v6.1 (squelette verbatim + symboles Huffman par composante/position, amplitudes separees, solide)",
                    27: "JPEG progressif v6.2 (squelette verbatim + symboles Huffman par composante/position, bits supplementaires separes, solide)",
                    28: "index de lignes repetees v6.3/v6.4 (dictionnaire trie des lignes repetees >= 9 octets, courtes 2-8 octets v6.4, + lignes uniques en ordre + flux de jetons, solide)",
                    29: "index de lignes v6.7, solides separes, codec alterne par partie (dict/jetons/litterales v7.0)",
                    30: "index de lignes v6.8, dictionnaire front-code (prefixe commun varint + suffixe), solides separes meme codec",
                    31: "index de lignes v6.8, dictionnaire front-code, solides separes, codec alterne par partie"}


_NON_PRINTABLE = bytes(b for b in range(256)
                       if not (9 <= b <= 13 or 32 <= b <= 126 or b >= 192))
_SWAR_CACHE = {}


def _swar_masks(n):
    if n not in _SWAR_CACHE:
        mf = (1 << (8 * n)) - 1
        unit = mf // 255
        _SWAR_CACHE[n] = (unit * 0x7F, unit * 0x80, mf)
    return _SWAR_CACHE[n]


def _swar_sub(a: bytes, b: bytes) -> bytes:
    """Soustraction octet par octet mod 256 (SWAR, sans retenue entre octets)."""
    if not a:
        return a
    x = int.from_bytes(a, "little"); y = int.from_bytes(b, "little")
    m7, m8, mf = _swar_masks(len(a))
    return ((((x | m8) - (y & m7)) ^ ((~(x ^ y)) & m8)) & mf).to_bytes(len(a), "little")


def _swar_add(a: bytes, b: bytes) -> bytes:
    if not a:
        return a
    x = int.from_bytes(a, "little"); y = int.from_bytes(b, "little")
    m7, m8, mf = _swar_masks(len(a))
    return ((((x & m7) + (y & m7)) ^ ((x ^ y) & m8)) & mf).to_bytes(len(a), "little")


def _shifted(d: bytes, k: int) -> bytes:
    return b"\x00" * k + d[:-k] if 0 < k < len(d) else (d if k == 0 else b"\x00" * len(d))


def _delta_sub(d: bytes, k: int = 1) -> bytes:
    return _swar_sub(d, _shifted(d, k))


def _undelta_sub(d: bytes, k: int = 1) -> bytes:
    """Somme préfixe mod 256 par doublement (log2 passes SWAR).
    v1.5 : par blocs de 4 Kio avec report, les grands entiers SWAR de
    la taille du fichier coûtaient plus cher que les blocs (décompression
    image mesurée) ; même résultat, même format."""
    if len(d) > 8192:
        chunk = max(4096, k)
        chunk = (chunk + k - 1) // k * k
        out, carry = bytearray(), None
        for i in range(0, len(d), chunk):
            blk = _undelta_sub(d[i:i + chunk], k)
            if carry is not None:
                blk = _swar_add(blk, (carry * ((len(blk) + k - 1) // k))[:len(blk)])
            out += blk
            carry = bytes(out[-k:])
        return bytes(out)
    step = k
    while step < len(d):
        d = _swar_add(d, _shifted(d, step))
        step *= 2
    return d


def _delta_xor(d: bytes, k: int = 1) -> bytes:
    if not d:
        return d
    x = int.from_bytes(d, "little")
    return (x ^ ((x << (8 * k)) & ((1 << (8 * len(d))) - 1))).to_bytes(len(d), "little")


def _undelta_xor(d: bytes, k: int = 1) -> bytes:
    if len(d) > 8192:
        chunk = max(4096, k)
        chunk = (chunk + k - 1) // k * k
        out, carry = bytearray(), None
        for i in range(0, len(d), chunk):
            blk = _undelta_xor(d[i:i + chunk], k)
            if carry is not None:
                rep = (carry * ((len(blk) + k - 1) // k))[:len(blk)]
                blk = (int.from_bytes(blk, "little")
                       ^ int.from_bytes(rep, "little")).to_bytes(len(blk), "little")
            out += blk
            carry = bytes(out[-k:])
        return bytes(out)
    step = k
    while step < len(d):
        d = _delta_xor(d, step)
        step *= 2
    return d


def _planar(d: bytes, n: int) -> bytes:
    return b"".join(d[i::n] for i in range(n))


def _unplanar(d: bytes, n: int, total: int) -> bytes:
    out = bytearray(total)
    pos = 0
    for i in range(n):
        size = len(range(i, total, n))
        out[i::n] = d[pos:pos + size]
        pos += size
    return bytes(out)


# --- v1.4 reconnaissance de structure : texte encodé (hex/base64/PEM).
# Les moteurs généraux voient des caractères à ~6 bits d'entropie (base64)
# ou 4 bits (hex) et ne récupèrent jamais le contenu réel : si le contenu
# décodé est une image, des enregistrements ou du texte, sa structure reste
# invisible. Ici on reconnaît vite (alphabet sur échantillon, en C via
# translate), on décode, puis on re-compresse le décodé par le moteur
# rapide complet (cascade type BtrBlocks : la sortie d'une étape est
# réexaminée, double encodage compris). Exactitude : on n'accepte que si
# le ré-encodage canonique reproduit l'original octet pour octet
# (casse, largeur de ligne, padding) ; sinon repli, jamais de perte.
import base64 as _b64

_ENC_KINDS = {1: "hex-minuscules", 2: "hex-majuscules",
              3: "base64", 4: "base64url"}


def _enc_reencode(kind, width, raw: bytes) -> bytes:
    if kind == 1:
        txt = raw.hex().encode()
    elif kind == 2:
        txt = raw.hex().upper().encode()
    elif kind == 3:
        txt = _b64.b64encode(raw)
    else:
        txt = _b64.urlsafe_b64encode(raw)
    if width:
        txt = b"\n".join(txt[i:i + width] for i in range(0, len(txt), width))
    return txt


def _detect_encoded(data: bytes):
    """Retourne (kind, width, core, trailing) ou None. core = texte encodé
    sans le(s) saut(s) de ligne final(aux), stockés à part."""
    n = len(data)
    if n < 1024:
        return None
    core = data.rstrip(b"\r\n")
    trailing = data[len(core):]
    if len(trailing) > 2 or not core:
        return None
    sample = core[:8192]
    # Rejet rapide : alphabet restreint sur l'échantillon.
    for kind, allowed in ((1, b"0123456789abcdef\n"),
                          (2, b"0123456789ABCDEF\n"),
                          (3, b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=\n"),
                          (4, b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_=\n")):
        if sample.translate(None, allowed):
            continue
        lines = core.split(b"\n")
        if any(b"\r" in ln for ln in lines):
            continue
        width = len(lines[0]) if len(lines) > 1 else 0
        if width and (width < 16 or any(len(ln) != width for ln in lines[:-1])
                      or len(lines[-1]) > width):
            continue
        flat = core.replace(b"\n", b"")
        try:
            if kind in (1, 2):
                if len(flat) % 2:
                    continue
                raw = bytes.fromhex(flat.decode())
            elif kind == 3:
                raw = _b64.b64decode(flat, validate=True)
            else:
                raw = _b64.urlsafe_b64decode(flat + b"=" * (-len(flat) % 4))
        except Exception:
            continue
        if _enc_reencode(kind, width, raw) == core:
            return kind, width, core, trailing
    return None


def _fast_variant(no_surf=False, no_alp=False, no_csv=False,
                  no_json=False, no_zstd=False, no_jsonkey=False,
                  no_exp=False, no_sparse=False, no_typed=False,
                  no_hex=False, no_ipv6=False, no_probe=False, no_bcj=False,
                  no_apache=False, no_mac=False, no_jwt=False,
                  no_imgprobe=False, no_audioprobe=False,
                  no_jsonstr=False, no_jsonboth=False,
                  no_csvboth=False, no_kvboth=False,
                  no_ctxval=False, no_jsonbool=False,
                  no_kvspace=False, no_arbitrate=False,
                  no_csvpipe=False, no_date=False,
                  no_front=False, no_surfprobe=False):
    """Nom de variante combinée (ablations v1.6 surf, v1.7 ALP,
    v1.8 CSV, v1.9 JSON, v2.0 regroupement JSON par clé/position,
    v2.1 exposant séparé, v2.2 tableau creux, v2.3 flux typés
    logs, v2.4 identifiants hexadécimaux nus, v2.5 IPv6
    canonique, noyau zstd) :
    chaque drapeau retire UNE chose, no_json seul reproduit donc
    la v1.8 exacte, no_jsonkey seul la v1.9, no_exp seul la
    v2.0, no_sparse seul la v2.1, no_typed seul la v2.2 et
    no_hex seul la v2.3, no_ipv6 seul la v2.4 et no_probe
    seul la v2.5 (règle de noyau v1.5 sans probe v2.6)
    et no_bcj seul la v2.6 (sans filtre BCJ x86 v2.7)
    et no_apache seul la v2.7 (sans horodatages
    Apache/syslog v2.8) et no_mac seul la v2.8
    (sans adresses MAC typées v2.9) et no_jwt seul
    la v2.9 (sans JWT typés v3.0) et no_imgprobe
    seul la v3.0 (filtre image par taux de résidus
    v1.5, sans probe v3.1) et no_audioprobe seul
    la v3.1 (delta audio ordre 1, sans probe v3.2)
    no_jsonstr seul la v3.2 (sans dictionnaire de
    chaînes JSON v3.3) et no_jsonboth seul la v3.3
    (sans JSON chaînes+nombres v3.4) et no_csvboth
    seul la v3.4 (sans CSV colonnaire v3.5) et
    no_kvboth seul la v3.5 (sans clé=valeur v3.6) et
    no_ctxval seul la v3.6 (sans valeurs YAML/XML v3.7)
    no_jsonbool seul la v3.7 (sans booléens/null
    JSON v3.8) et no_kvspace seul la v3.8 (sans
    espaces TOML autour de = v3.9) et no_arbitrate
    seul la v3.9 (ordre fixe des voies JSON v4.0) et
    no_csvpipe seul la v4.1 (sans tableaux pipe v4.2),
    no_date seul la v4.2 (sans dates/heures seules v4.3)
    et no_front seul la v4.3 (sans front-coding de
    lignes v4.4)."""
    parts = []
    if no_surf:
        parts.append("no_surf")
    if no_alp:
        parts.append("no_alp")
    if no_csv:
        parts.append("no_csv")
    if no_json:
        parts.append("no_json")
    if no_jsonkey:
        parts.append("no_jsonkey")
    if no_exp:
        parts.append("no_exp")
    if no_sparse:
        parts.append("no_sparse")
    if no_typed:
        parts.append("no_typed")
    if no_hex:
        parts.append("no_hex")
    if no_ipv6:
        parts.append("no_ipv6")
    if no_probe:
        parts.append("no_probe")
    if no_bcj:
        parts.append("no_bcj")
    if no_apache:
        parts.append("no_apache")
    if no_mac:
        parts.append("no_mac")
    if no_jwt:
        parts.append("no_jwt")
    if no_imgprobe:
        parts.append("no_imgprobe")
    if no_audioprobe:
        parts.append("no_audioprobe")
    if no_jsonstr:
        parts.append("no_jsonstr")
    if no_jsonboth:
        parts.append("no_jsonboth")
    if no_csvboth:
        parts.append("no_csvboth")
    if no_kvboth:
        parts.append("no_kvboth")
    if no_ctxval:
        parts.append("no_ctxval")
    if no_jsonbool:
        parts.append("no_jsonbool")
    if no_kvspace:
        parts.append("no_kvspace")
    if no_arbitrate:
        parts.append("no_arbitrate")
    if no_csvpipe:
        parts.append("no_csvpipe")
    if no_date:
        parts.append("no_date")
    if no_front:
        parts.append("no_front")
    if no_surfprobe:
        parts.append("no_surfprobe")
    if no_zstd:
        parts.append("no_zstd")
    return "_".join(parts) if parts else "full"


def _variant_has(variant: str, flag: str) -> bool:
    """Présence d'un drapeau dans un nom de variante combinée.
    Frontière de mot exigée : "no_json" ne doit pas matcher
    "no_jsonkey" (v2.0), ce qu'un simple `in` ferait."""
    start = 0
    while True:
        i = variant.find(flag, start)
        if i < 0:
            return False
        before = variant[i - 1] if i else "_"
        after = variant[i + len(flag):i + len(flag) + 1] or "_"
        if not before.isalpha() and not after.isalpha():
            return True
        start = i + 1


_FAST_FLAGS = (
    "no_surf", "no_alp", "no_csv", "no_json", "no_jsonkey",
    "no_exp", "no_sparse", "no_typed", "no_hex", "no_ipv6",
    "no_probe", "no_bcj", "no_apache", "no_mac", "no_jwt",
    "no_imgprobe", "no_audioprobe", "no_jsonstr",
    "no_jsonboth", "no_csvboth", "no_kvboth", "no_ctxval",
    "no_jsonbool", "no_kvspace", "no_arbitrate",
    "no_csvpipe", "no_date", "no_front", "no_surfprobe",
    "no_zstd")


def _is_fast_combo(variant: str) -> bool:
    """Variante combinée valide : "full" ou drapeaux
    d'ablation joints par "_", chacun au plus une fois.
    Remplace l'ancien frozenset exhaustif (2^22 noms,
    import mesuré 13,8 s en v3.6)."""
    if variant == "full":
        return True
    rest, seen = variant, set()
    while rest:
        for flag in _FAST_FLAGS:
            if rest == flag or rest.startswith(flag + "_"):
                if flag in seen:
                    return False
                seen.add(flag)
                rest = rest[len(flag):].lstrip("_")
                break
        else:
            return False
    return bool(seen)


# Code surf stocké dans params[1] : bit0 no_zstd, bit1 no_alp,
# bit2 no_csv, bit3 no_json, bit4 no_jsonkey, bit5 no_exp,
# bit6 no_sparse, bit7 no_typed, bit8 no_hex, bit9 no_ipv6,
# bit10 no_probe, bit11 no_bcj, bit12 no_apache,
# bit13 no_mac, bit14 no_jwt,
# bit15 no_imgprobe, bit16 no_audioprobe,
# bit17 no_jsonstr, bit18 no_jsonboth, bit19 no_csvboth,
# bit20 no_kvboth, bit21 no_ctxval, bit22 no_jsonbool,
# bit23 no_kvspace, bit24 no_arbitrate, bit25 no_csvpipe,
# bit26 no_date, bit27 no_front
# (décodage seulement : ces drapeaux d'encodage ne
# sont pas stockés, format
# surf v1.6-v2.6 inchangé).
_SURF_INNER_CACHE = {}


def _surf_inner(i: int) -> str:
    """Variante interne surf depuis le code de bits,
    calculée à la demande (l'ancien tuple exhaustif
    faisait 2^21 entrées à l'import en v3.6)."""
    got = _SURF_INNER_CACHE.get(i)
    if got is None:
        got = _fast_variant(
            True, bool(i & 2), bool(i & 4), bool(i & 8),
            bool(i & 1), bool(i & 16), bool(i & 32),
            bool(i & 64), bool(i & 128), bool(i & 256),
            bool(i & 512), bool(i & 1024), bool(i & 2048),
            bool(i & 4096), bool(i & 8192), bool(i & 16384),
            bool(i & 32768), bool(i & 65536),
            bool(i & 131072), bool(i & 262144),
            bool(i & 524288), bool(i & 1048576),
            bool(i & 2097152), bool(i & 4194304),
            bool(i & 8388608), bool(i & 16777216),
            bool(i & 33554432), bool(i & 67108864),
            bool(i & 134217728))
        _SURF_INNER_CACHE[i] = got
    return got


def _fast_transform(tid, body, params, variant="full"):
    p1, p2, p3, p4 = params
    if tid == 0:
        return body
    if tid == 1:  # planaire + delta par plan
        planes = [body[i::p1] for i in range(p1)]
        return b"".join(_delta_sub(p) for p in planes)
    if tid == 2:  # transposé (colonnes) + delta
        return _delta_sub(_planar(body, p1))
    if tid == 3:  # image : plans + filtre sub/up/aucun (p3)
        planes = [body[i::p2] for i in range(p2)]
        if p3 == 1:
            return b"".join(_delta_sub(p, 1) for p in planes)
        if p3 == 2:
            return b"".join(_delta_sub(p, p1) for p in planes)
        return b"".join(planes)
    if tid == 4:  # audio : plans d'octets + delta (p4=2 : ordre 2 v3.2)
        planes = [body[i::p1] for i in range(p1)]
        if p4 == 2:
            return b"".join(_delta_sub(_delta_sub(p)) for p in planes)
        return b"".join(_delta_sub(p) for p in planes)
    if tid == 5:
        return _delta_sub(body, p1)
    if tid == 6:
        return _delta_xor(body, p1)
    if tid == 7:  # décoder, puis cascade moteur rapide sur le contenu réel
        kind, width = p1, p2
        flat = body.replace(b"\n", b"")
        if kind in (1, 2):
            raw = bytes.fromhex(flat.decode())
        elif kind == 3:
            raw = _b64.b64decode(flat, validate=True)
        else:
            raw = _b64.urlsafe_b64decode(flat + b"=" * (-len(flat) % 4))
        # Cascade : les ablations se propagent au contenu décodé.
        cascade = _fast_variant(no_alp=_variant_has(variant, "no_alp"),
                                no_csv=_variant_has(variant, "no_csv"),
                                no_json=_variant_has(variant, "no_json"),
                                no_zstd=_variant_has(variant, "no_zstd"),
                                no_jsonkey=_variant_has(variant, "no_jsonkey"),
                                no_exp=_variant_has(variant, "no_exp"),
                                no_sparse=_variant_has(variant, "no_sparse"),
                                no_typed=_variant_has(variant, "no_typed"),
                                no_hex=_variant_has(variant, "no_hex"),
                                no_ipv6=_variant_has(variant, "no_ipv6"),
                                no_probe=_variant_has(variant, "no_probe"),
                                no_bcj=_variant_has(variant, "no_bcj"),
                                no_apache=_variant_has(variant, "no_apache"),
                                no_mac=_variant_has(variant, "no_mac"),
                                no_jwt=_variant_has(variant, "no_jwt"),
                                no_imgprobe=_variant_has(variant, "no_imgprobe"),
                                no_audioprobe=_variant_has(variant, "no_audioprobe"),
                                no_jsonstr=_variant_has(variant, "no_jsonstr"),
                                no_jsonboth=_variant_has(variant, "no_jsonboth"),
                                no_csvboth=_variant_has(variant, "no_csvboth"),
                                no_kvboth=_variant_has(variant, "no_kvboth"),
                                no_ctxval=_variant_has(variant, "no_ctxval"),
                                no_jsonbool=_variant_has(variant, "no_jsonbool"),
                                no_kvspace=_variant_has(variant, "no_kvspace"),
                                no_arbitrate=_variant_has(variant, "no_arbitrate"),
                                no_csvpipe=_variant_has(variant, "no_csvpipe"),
                                no_date=_variant_has(variant, "no_date"),
                                no_front=_variant_has(variant, "no_front"),
                                no_surfprobe=_variant_has(
                                    variant, "no_surfprobe"))
        return mode_fast_compress(raw, cascade)
    if tid == 8:  # surf intuitif v1.6 : chaque segment suit sa structure
        seg_size = p1 or 131072
        inner = _surf_inner(p2)
        if ((_variant_has(variant, "no_probe")
                and not _variant_has(inner, "no_probe"))
                or (_variant_has(variant, "no_bcj")
                    and not _variant_has(inner, "no_bcj"))
                or (_variant_has(variant, "no_apache")
                    and not _variant_has(inner, "no_apache"))
                or (_variant_has(variant, "no_mac")
                    and not _variant_has(inner, "no_mac"))
                or (_variant_has(variant, "no_jwt")
                    and not _variant_has(inner, "no_jwt"))
                or (_variant_has(variant, "no_imgprobe")
                    and not _variant_has(inner, "no_imgprobe"))
                or (_variant_has(variant, "no_audioprobe")
                    and not _variant_has(inner, "no_audioprobe"))
                or (_variant_has(variant, "no_jsonstr")
                    and not _variant_has(inner, "no_jsonstr"))
                or (_variant_has(variant, "no_jsonboth")
                    and not _variant_has(inner, "no_jsonboth"))
                or (_variant_has(variant, "no_csvboth")
                    and not _variant_has(inner, "no_csvboth"))
                or (_variant_has(variant, "no_kvboth")
                    and not _variant_has(inner, "no_kvboth"))
                or (_variant_has(variant, "no_ctxval")
                    and not _variant_has(inner, "no_ctxval"))
                or (_variant_has(variant, "no_jsonbool")
                    and not _variant_has(inner, "no_jsonbool"))
                or (_variant_has(variant, "no_kvspace")
                    and not _variant_has(inner, "no_kvspace"))
                or (_variant_has(variant, "no_arbitrate")
                    and not _variant_has(inner, "no_arbitrate"))
                or (_variant_has(variant, "no_csvpipe")
                    and not _variant_has(inner, "no_csvpipe"))
                or (_variant_has(variant, "no_date")
                    and not _variant_has(inner, "no_date"))
                or (_variant_has(variant, "no_front")
                    and not _variant_has(inner, "no_front"))):
            # v2.6 : drapeau d'encodage seulement, non stocké
            # (format surf v2.5 inchangé, no_probe exacte).
            inner = _fast_variant(
                True, _variant_has(inner, "no_alp"),
                _variant_has(inner, "no_csv"),
                _variant_has(inner, "no_json"),
                _variant_has(inner, "no_zstd"),
                _variant_has(inner, "no_jsonkey"),
                _variant_has(inner, "no_exp"),
                _variant_has(inner, "no_sparse"),
                _variant_has(inner, "no_typed"),
                _variant_has(inner, "no_hex"),
                _variant_has(inner, "no_ipv6"),
                _variant_has(variant, "no_probe")
                or _variant_has(inner, "no_probe"),
                _variant_has(variant, "no_bcj")
                or _variant_has(inner, "no_bcj"),
                _variant_has(variant, "no_apache")
                or _variant_has(inner, "no_apache"),
                _variant_has(variant, "no_mac")
                or _variant_has(inner, "no_mac"),
                _variant_has(variant, "no_jwt")
                or _variant_has(inner, "no_jwt"),
                _variant_has(variant, "no_imgprobe")
                or _variant_has(inner, "no_imgprobe"),
                _variant_has(variant, "no_audioprobe")
                or _variant_has(inner, "no_audioprobe"),
                _variant_has(variant, "no_jsonstr")
                or _variant_has(inner, "no_jsonstr"),
                _variant_has(variant, "no_jsonboth")
                or _variant_has(inner, "no_jsonboth"),
                _variant_has(variant, "no_csvboth")
                or _variant_has(inner, "no_csvboth"),
                _variant_has(variant, "no_kvboth")
                or _variant_has(inner, "no_kvboth"),
                _variant_has(variant, "no_ctxval")
                or _variant_has(inner, "no_ctxval"),
                _variant_has(variant, "no_jsonbool")
                or _variant_has(inner, "no_jsonbool"),
                _variant_has(variant, "no_kvspace")
                or _variant_has(inner, "no_kvspace"),
                _variant_has(variant, "no_arbitrate")
                or _variant_has(inner, "no_arbitrate"),
                _variant_has(variant, "no_csvpipe")
                or _variant_has(inner, "no_csvpipe"),
                _variant_has(variant, "no_date")
                or _variant_has(inner, "no_date"),
                _variant_has(variant, "no_front")
                or _variant_has(inner, "no_front"))
        out = bytearray()
        for i in range(0, len(body), seg_size):
            payload = mode_fast_compress(body[i:i + seg_size], inner)
            put_varint(out, len(payload)); out += payload
        return bytes(out)
    if tid == 9:  # flottants décimaux ALP v1.7
        payload = _alp_encode(body, params)
        if payload is None:
            raise ValueError("ALP refusé : trop d'exceptions")
        return payload
    if tid == 10:  # CSV décimal v1.8 : déjà encodé à la détection
        return body
    if tid in (11, 12):  # JSON décimal v1.9/v2.0 : déjà encodé
        return body
    if tid == 13:  # exposant séparé v2.1
        return _exp_encode(body, params)
    if tid == 14:  # tableau creux v2.2
        return _sparse_encode(body, params)
    if tid == 15:  # flux typés logs v2.3 : déjà encodé à la détection
        return body
    if tid == 16:  # BCJ x86 v2.7 : adresses relatives -> absolues
        return _bcj_x86(body, True)
    if tid in (17, 18, 19, 20, 21):  # JSON/CSV/KV/YAML : déjà encodé
        return body
    if tid == 22:  # front-coding lignes v4.4 : déjà encodé
        return body
    if tid == 23:  # conteneur ZIP/gzip v5.7 : déjà encodé
        return body
    if tid == 24:  # PNG v5.8 : déjà encodé
        return body
    if tid == 25:  # PDF v5.9 : déjà encodé
        return body
    if tid == 26:  # JPEG v6.1 : déjà encodé
        return body
    if tid == 27:  # JPEG progressif v6.2 : déjà encodé
        return body
    if tid in (28, 29, 30, 31):  # index v6.3/v6.7/v6.8 : déjà encodé
        return body
    raise ValueError(f"transformée inconnue {tid}")


def _fast_untransform(tid, body, params, body_len):
    p1, p2, p3, p4 = params
    if tid == 0:
        return body
    if tid in (1, 4):
        n = p1
        out_planes, pos = [], 0
        for i in range(n):
            size = len(range(i, body_len, n))
            plane = _undelta_sub(body[pos:pos + size])
            if tid == 4 and p4 == 2:
                plane = _undelta_sub(plane)
            out_planes.append(plane)
            pos += size
        return _unplanar(b"".join(out_planes), n, body_len)
    if tid == 2:
        return _unplanar(_undelta_sub(body), p1, body_len)
    if tid == 3:
        planes, pos = [], 0
        for i in range(p2):
            size = len(range(i, body_len, p2))
            plane = body[pos:pos + size]; pos += size
            if p3 == 1:
                plane = _undelta_sub(plane, 1)
            elif p3 == 2:
                plane = _undelta_sub(plane, p1)
            planes.append(plane)
        return _unplanar(b"".join(planes), p2, body_len)
    if tid == 5:
        return _undelta_sub(body, p1)
    if tid == 6:
        return _undelta_xor(body, p1)
    if tid == 7:
        raw = mode_fast_decompress(body, 0)
        return _enc_reencode(p1, p2, raw)
    if tid == 8:
        out, pos = bytearray(), 0
        while pos < len(body):
            size, pos = get_varint(body, pos)
            out += mode_fast_decompress(body[pos:pos + size], 0)
            pos += size
        return bytes(out)
    if tid == 9:
        return _alp_decode(body, params, body_len)
    if tid == 10:
        return _csv_decode(body, params, body_len)
    if tid == 11:
        return _json_decode(body, params, body_len)
    if tid == 12:
        return _json_decode_key(body, params, body_len)
    if tid == 13:
        return _exp_decode(body, params, body_len)
    if tid == 14:
        return _sparse_decode(body, params, body_len)
    if tid == 15:
        return _typed_decode(body, params, body_len)
    if tid == 16:
        return _bcj_x86(body, False)
    if tid == 17:
        return _jsonstr_decode(body, params, body_len)
    if tid == 18:
        return _jsonboth_decode(body, params, body_len)
    if tid == 19:
        return _csvboth_decode(body, params, body_len)
    if tid == 20:
        return _kvboth_decode(body, params, body_len)
    if tid == 21:
        return _ctxval_decode(body, params, body_len)
    if tid == 22:
        return _front_decode(body, params, body_len)
    if tid == 23:
        return _container_decode(body, body_len)
    if tid == 24:
        return _png_decode(body, body_len)
    if tid == 25:
        return _pdf_decode(body, body_len)
    if tid == 26:
        return _jpeg_decode(body, body_len)
    if tid == 27:
        return _jpeg_prog_decode(body, body_len)
    if tid in (28, 29):
        return _index_decode(body, body_len)
    if tid in (30, 31):
        return _index_decode(body, body_len, front=True)
    raise ValueError(f"transformée inconnue {tid}")


_BCJ_PAT = re.compile(rb"[\xe8\xe9]")


def _bcj_x86(data: bytes, encode: bool, start: int = 0) -> bytes:
    """Filtre BCJ x86 (famille xz --x86, 0-15 % annoncés sur
    exécutables) : les opérandes 32 bits des CALL/JMP
    relatifs (E8/E9) deviennent absolus, les mêmes cibles
    se répètent alors octet pour octet. Scan par regex en
    C + saut de 5 après conversion : l'opcode converti ne
    change pas et la zone sautée est la même dans les deux
    sens, donc réversible exactement même sur faux
    positifs (E8 dans un immédiat). start = offset absolu
    du début de data (probe sur fenêtres)."""
    out = bytearray(data)
    pos = 0
    n = len(data)
    for m in _BCJ_PAT.finditer(data):
        i = m.start()
        if i < pos or i + 5 > n:
            continue
        addr = int.from_bytes(out[i + 1:i + 5], "little", signed=True)
        addr = addr + (start + i + 5) if encode else addr - (start + i + 5)
        out[i + 1:i + 5] = (addr & 0xFFFFFFFF).to_bytes(4, "little")
        pos = i + 5
    return bytes(out)


def _is_elf_x86(data: bytes) -> bool:
    """ELF little-endian, e_machine x86 (3) ou x86-64 (62).
    Hors ELF x86 le BCJ perd mesuré (records +11 % lzma-0,
    float64 +0,9 %) : reconnaissance stricte, jamais deviné."""
    return (len(data) >= 65536 and data[:4] == b"\x7fELF"
            and data[4] in (1, 2) and data[5] == 1
            and int.from_bytes(data[18:20], "little") in (3, 62))


def _bcj_worth_it(body: bytes) -> bool:
    """Probe réparti 8x8 Kio : BCJ de chaque fenêtre à son
    offset réel contre fenêtre brute, noyau lzma-0
    (zlib-6 sans lzma) ; accepté si gain d'échantillon
    >= 0,3 %. 4x4 Kio ratait libc/zstd réels (échantillon
    -0,6/-0,4 % pour un gain plein fichier +1,6/+0,9 % ;
    8x8 Kio : +0,65/+1,32 %, mesuré sur 7 ELF réels tous
    positifs). Le BCJ Python coûte ~65 ms/Mio en encodage
    et autant en décodage, à payer seulement si ça gagne ;
    fichiers objet à adresses de remplissage écartés par
    ce garde-fou, cas connu xz."""
    n = len(body)
    plain, conv = [], []
    for i in range(8):
        off = int(i * (n - 8192) / 7)
        win = body[off:off + 8192]
        plain.append(win)
        conv.append(_bcj_x86(win, True, off))
    codec = 7 if _lzma is not None else 2
    a = len(_codec_compress(codec, b"".join(plain)))
    b = len(_codec_compress(codec, b"".join(conv)))
    return b < a * 0.997


def _classify(data: bytes):
    """Retourne (genre, tid, prefix, body, params, suffix_len).
    prefix+suffix sont stockés tels quels (en-têtes de fichier)."""
    n = len(data)
    # BMP non compressé 8/24/32 bpp
    if n > 54 and data[:2] == b"BM":
        try:
            off = int.from_bytes(data[10:14], "little")
            dib = int.from_bytes(data[14:18], "little")
            w = int.from_bytes(data[18:22], "little", signed=True)
            h = int.from_bytes(data[22:26], "little", signed=True)
            bpp = int.from_bytes(data[28:30], "little")
            comp = int.from_bytes(data[30:34], "little") if dib >= 40 else 0
            if comp == 0 and bpp in (8, 24, 32) and w > 0 and h != 0 and 54 <= off < n:
                ch = bpp // 8
                row = w * ch
                pad = (4 - row % 4) % 4
                rows = abs(h)
                need = rows * (row + pad)
                if off + need <= n:
                    pix = data[off:off + need]
                    if pad:
                        # Le padding n'est jeté (puis réinséré à zéro) que
                        # s'il est déjà nul partout ; sinon la transformée
                        # image serait AVEC perte -> repli générique.
                        pads = b"".join(
                            pix[i * (row + pad) + row:(i + 1) * (row + pad)]
                            for i in range(rows))
                        if any(pads):
                            raise ValueError("padding BMP non nul")
                        pix = b"".join(pix[i * (row + pad):i * (row + pad) + row]
                                       for i in range(rows))
                    suffix = data[off + need:]
                    return ("image-bmp", 3, data[:off] + suffix, pix,
                            (w, ch, 1, pad), len(suffix))
        except Exception:
            pass
    # PNM binaire P5/P6, maxval < 256
    if n > 16 and data[:2] in (b"P5", b"P6") and data[2:3] in b" \t\r\n":
        try:
            tokens, pos = [], 2
            while len(tokens) < 3:
                while pos < n and data[pos:pos + 1] in b" \t\r\n":
                    pos += 1
                if data[pos:pos + 1] == b"#":
                    while pos < n and data[pos:pos + 1] not in b"\r\n":
                        pos += 1
                    continue
                start = pos
                while pos < n and data[pos:pos + 1] not in b" \t\r\n":
                    pos += 1
                tokens.append(int(data[start:pos]))
            pos += 1  # un seul blanc après maxval
            w, h, maxval = tokens
            ch = 1 if data[:2] == b"P5" else 3
            if maxval < 256 and w > 0 and h > 0 and pos + w * h * ch <= n:
                body = data[pos:pos + w * h * ch]
                suffix = data[pos + w * h * ch:]
                return ("image-pnm", 3, data[:pos] + suffix, body,
                        (w, ch, 1, 0), len(suffix))
        except Exception:
            pass
    # WAV PCM
    if n > 44 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        try:
            pos, fmt = 12, None
            while pos + 8 <= n:
                cid = data[pos:pos + 4]
                size = int.from_bytes(data[pos + 4:pos + 8], "little")
                if cid == b"fmt ":
                    fmt = (int.from_bytes(data[pos + 8:pos + 10], "little"),
                           int.from_bytes(data[pos + 10:pos + 12], "little"),
                           int.from_bytes(data[pos + 22:pos + 24], "little"))
                elif cid == b"data" and fmt and fmt[0] == 1:
                    channels, bits = fmt[1], fmt[2]
                    frame = channels * max(1, bits // 8)
                    start = pos + 8
                    end = min(n, start + size)
                    body = data[start:end]
                    body = body[:len(body) // frame * frame]
                    suffix = data[start + len(body):]
                    return ("audio-wav", 4, data[:start] + suffix, body,
                            (frame, channels, bits, 0), len(suffix))
                pos += 8 + size + (size & 1)
        except Exception:
            pass
    # Texte encodé reconnu (v1.4) : hex/base64/PEM canonique.
    enc = _detect_encoded(data)
    if enc is not None:
        kind, width, core, trailing = enc
        return ("texte-encode", 7, trailing, core,
                (kind, width, 0, 0), len(trailing))
    # Déjà compressé : stocker, ne pas payer de noyau
    magics = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"PK\x03\x04",
              b"\x1f\x8b", b"\xfd7zXZ", b"7z\xbc\xaf", b"ID3",
              b"\xff\xfb", b"OggS", b"fLaC", b"Rar!")
    if any(data.startswith(m) for m in magics) or data[4:8] == b"ftyp":
        return ("deja-compresse", 0, b"", data, (0, 0, 0, 0), 0)
    sample = data[:16384]
    # Comptage en C (translate) plutôt qu'en boucle Python : même sémantique.
    printable = len(sample.translate(None, _NON_PRINTABLE))
    if sample and printable / len(sample) > 0.92:
        return ("texte", 0, b"", data, (0, 0, 0, 0), 0)
    return ("binaire", 0, b"", data, (0, 0, 0, 0), 0)


def _sample(data: bytes, limit=16384) -> bytes:
    """Échantillon réparti en 8 fenêtres : représentatif même après
    transformée planaire (un seul bloc contigu ne verrait qu'un plan)."""
    if len(data) <= limit:
        return data
    chunk = limit // 8
    step = (len(data) - chunk) // 7
    return b"".join(data[i * step:i * step + chunk] for i in range(8))


def _codec_compress(codec, chunk):
    if codec == 0:
        return chunk
    if codec == 4:
        return _bz2.compress(chunk, 9)
    if codec in (5, 6):
        if _zstd is None:
            raise ValueError("zstd indisponible: Python 3.14+ requis pour ce fichier")
        return _zstd.compress(chunk, level=1 if codec == 5 else 3)
    if codec == 7:
        return _lzma.compress(chunk, preset=0)
    if codec == 9:
        # v4.8 : noyau lzma-6 (candidat auto seulement,
        # jamais dans l'effort rapide).
        return _lzma.compress(chunk, preset=6)
    if codec == 8:
        co = zlib.compressobj(6, zlib.DEFLATED, 15, 8, zlib.Z_HUFFMAN_ONLY)
        return co.compress(chunk) + co.flush()
    return zlib.compress(chunk, {1: 1, 2: 6, 3: 9}[codec])


def _codec_decompress(codec, chunk):
    if codec == 0:
        return chunk
    if codec == 4:
        return _bz2.decompress(chunk)
    if codec in (5, 6):
        if _zstd is None:
            raise ValueError("zstd indisponible: Python 3.14+ requis pour ce fichier")
        return _zstd.decompress(chunk)
    if codec in (7, 9, 10):
        # codec 10 (v5.0) : flux XZ delta+lzma-6, les
        # filtres sont auto-descriptifs dans le flux.
        return _lzma.decompress(chunk)
    if codec == 8:
        return zlib.decompress(chunk)
    if codec in (1, 2, 3):
        return zlib.decompress(chunk)
    raise ValueError(f"codec rapide inconnu {codec}")


def _choose_codec(sample_t: bytes, genre: str, tid: int = 0) -> int:
    """v1.2 choix sur échantillon entre noyaux C stdlib.
    Contournement mesuré: PAQ/contexte en Python pur est impossible
    en rapide; on garde la découverte de relations/transformées en
    amont et on choisit le meilleur noyau C disponible. zstd (Python
    3.14+, compression.zstd) gagne vitesse+taille quand présent;
    sinon zlib, et lzma-0 seulement si gain net >12% sur échantillon
    (binaires/texte structuré) car plus lent."""
    if len(sample_t) < 512:
        return 5 if _zstd is not None else 2
    cand = []
    z1 = len(zlib.compress(sample_t, 1)); cand.append((z1, 1))
    if z1 >= len(sample_t) * 0.99 and _zstd is None:
        return 0
    z6 = len(zlib.compress(sample_t, 6)); cand.append((z6, 2))
    if _zstd is not None:
        s1 = len(_zstd.compress(sample_t, level=1)); cand.append((s1, 5))
        if s1 >= len(sample_t) * 0.99:
            return 0
        # zstd-3 seulement si gain net sur échantillon
        s3 = len(_zstd.compress(sample_t, level=3))
        if s3 < s1 * 0.98:
            cand.append((s3, 6))
        # zstd domine zlib en vitesse; ne garder zlib que si nettement
        # plus petit sur échantillon contigu (rare, petits binaires)
        cand = [c for c in cand if c[1] in (5, 6) or c[0] < s1 * 0.90]
    if tid:
        h = len(_codec_compress(8, sample_t))
        if h < min(c[0] for c in cand) * 0.98:
            cand.append((h, 8))
    # lzma-0: candidat seulement genres où il a prouvé, gain exigé
    if _lzma is not None and genre in ("texte", "binaire") and tid == 0:
        l0 = len(_lzma.compress(sample_t, preset=0))
        best = min(c[0] for c in cand)
        if l0 < best * 0.96:
            cand.append((l0, 7))
    return min(cand)[1]


def _sample_size(sample_t: bytes) -> int:
    if _zstd is not None:
        return len(_zstd.compress(sample_t, level=1))
    return len(zlib.compress(sample_t, 1))


# --- v1.5 reconnaisseur spécialisé (priorité d'Eri) : reconnaître vite,
# décider UNE voie, ne pas essayer des dizaines de transformées/noyaux.
# Avant (variante "trial", gardée pour ablation) : jusqu'à 9 transformées
# candidates compressées sur 64 Kio + tournoi de noyaux sur 64 Kio.
# Maintenant : empreinte de 8 Kio répartie en 4 fenêtres sur tout le
# fichier (le début seul trompait : binaire réel 424 Ko contre 238 Ko
# sans transformée, mesuré), entropie d'ordre 0 + taux de résidus petits
# à décalage (autocorrélation) pour les décalages 1..32, sondes de
# répétition longue distance par find() en C. Une seule transformée et
# un seul noyau sont ensuite appliqués, choisis par règle selon la
# structure reconnue. Familles connues (autocorrélation, entropie,
# sélection de codec) : l'assemblage est l'expérience.
_SMALL_DELETE = bytes(b for b in range(256) if not (b <= 16 or b >= 240))
_LAGS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32)


def _small_rate(residual: bytes) -> float:
    return len(residual.translate(None, _SMALL_DELETE)) / max(1, len(residual))


def _windows(data: bytes, total: int = 16384):
    if len(data) <= total:
        return [data]
    w = total // 4
    return [data[int(i * (len(data) - w) / 3):int(i * (len(data) - w) / 3) + w]
            for i in range(4)]


_COUNT_LOG = [0.0] + [v * __import__("math").log2(v) for v in range(1, 65537)]


def _entropy(sample: bytes) -> float:
    if not sample:
        return 0.0
    from collections import Counter
    import math as _math
    n = len(sample)
    if n <= 65536:
        return _math.log2(n) - sum(_COUNT_LOG[v] for v in Counter(sample).values()) / n
    return -sum(v / n * _math.log2(v / n) for v in Counter(sample).values())


def _recognize_binary(body: bytes):
    """Retourne (lag, score, entropie). lag>0 = structure en colonnes/
    canaux de période lag reconnue (records, float64, RGB brut...) :
    score = fraction de résidus petits à ce décalage, exigé >= 0,32 et
    >= 1,8x la médiane des décalages (un exécutable est à ~0,30 partout,
    ratio ~1,1 : pas de transformée, là où le tournoi sur le début du
    fichier en choisissait une désastreuse). Plus petit lag quasi-optimal
    (les multiples de la période scorent aussi haut)."""
    ws = _windows(body, 8192)
    ent = _entropy(b"".join(ws))
    if ent > 7.85:
        return 0, 0.0, ent  # aucun décalage ne structure l'entropie max
    scores = {}
    for lag in _LAGS:
        small = tot = 0
        for s in ws:
            if len(s) > lag:
                r = _swar_sub(s[lag:], s[:-lag])
                small += len(r.translate(None, _SMALL_DELETE))
                tot += len(r)
        scores[lag] = small / tot if tot else 0.0
    ordered = sorted(scores.values())
    median = ordered[len(ordered) // 2]
    best = max(scores.values())
    if best >= 0.32 and best >= 1.8 * median:
        lag = min(l for l in _LAGS if scores[l] >= 0.98 * best)
        return lag, best, ent
    return 0, best, ent


def _long_repeat_hits(data: bytes) -> int:
    """Sondes de 16 octets réparties, retrouvées à > 32 Kio en arrière
    (find en C) : signature des répétitions que deflate (fenêtre 32 Kio)
    ne voit pas mais lzma/zstd oui (texte répété, gabarits de logs)."""
    n = len(data)
    if n <= 65536:
        return 0
    hits = 0
    for i in range(24):
        if hits >= 6 or hits + (24 - i) < 6:
            break  # décision déjà prise, ne pas payer les sondes restantes
        pos = int((i + 0.5) * n / 24)
        end = min(pos - 32768, 524288)
        if end > 0 and data.find(data[pos:pos + 16], 0, end) >= 0:
            hits += 1
    return hits


def _codec_rule(genre: str, tid: int, transformed: bytes,
                lag_score: float, long_hits: int, params=()) -> int:
    """Un seul noyau, par règle selon la structure reconnue (v1.5).
    zstd présent (serveur Python 3.14) : zstd-3 pour le texte, les
    répétitions longues et les résidus quasi vides, zstd-1 sinon.
    Sans zstd : lzma-0 seulement là où sa fenêtre longue paie (texte à
    répétitions longues), Huffman seul sur résidus image/audio lisses
    (les matchs LZ y nuisent, mesuré), zlib-6 sinon."""
    if tid == 7 or genre in ("deja-compresse", "incompressible"):
        return 0
    if tid == 14:
        # Tableau creux v2.2 : deux flux Huffman internes
        # (bitmap, valeurs) déjà compressés, noyau stocké.
        return 0
    if tid == 13:
        # Exposant séparé v2.1 : Huffman seul, pas de LZ (ZipNN :
        # les matchs LZ sur mantisse quasi aléatoire coûtent plus
        # qu'ils ne rapportent, mesuré plans BF16 zlib-6 142 204
        # contre Huffman seul 134 960).
        return 8
    if tid in (10, 11, 15, 17, 18, 19, 20, 21, 22):
        # Squelette + plans/flux typés : lzma-0 (lignes-gabarits comme les
        # logs ; CSV mesuré dot-comma 105 230 contre 147 383 zlib-6,
        # et en staging serveur coordonnées 107 322 contre
        # 115 912 zstd-3, mixte 85 990 contre 86 305 ; JSON v1.9
        # mesuré local prix/mesure 43 180 contre 44 601 zlib-6,
        # coordonnées 82 856 contre 86 453, mixte 43 316 contre
        # 47 096 — seul le tableau de nombres purs préfère zlib-6
        # de 0,1 %, la règle reste lzma-0).
        return 7 if _lzma is not None else 2
    if genre == "texte":
        # Lignes-gabarits (logs : 89 % de lignes de même longueur) :
        # lzma-0 écrase zstd-3 (3 800 contre 6 472 mesuré serveur).
        lines = transformed[:16384].split(b"\n")[:-1]
        if len(lines) >= 20 and _lzma is not None:
            from collections import Counter
            share = Counter(len(x) for x in lines).most_common(1)[0][1] / len(lines)
            if share >= 0.5:
                return 7
        if long_hits >= 6:
            return 6 if _zstd is not None else (7 if _lzma is not None else 2)
        return 2  # texte ordinaire : zlib-6, taille zip, sans tournoi
    if tid == 9:
        # Plans d'entiers ALP, mesuré serveur : largeur >= 4, zlib-6
        # bat zstd-3 en taille (coordonnées 55 171 contre 57 836) ;
        # largeur <= 2, zstd-3 gagne taille et vitesse (série 44
        # contre 151). Sans zstd : zlib-6.
        if _zstd is not None and len(params) > 2 and params[2] <= 2:
            return 6
        return 2
    if tid == 3:
        return 5 if _zstd is not None else 8
    if tid == 4:
        return 6 if _zstd is not None else 8
    if tid == 1:
        ent = _entropy(_sample(transformed))
        if ent < 2.0 and _lzma is not None:
            return 7  # résidus quasi vides : records/timestamps
        if lag_score > 0.9 and 3.5 < ent < 6.5:
            return 5 if _zstd is not None else 8  # signal lisse type RGB
        if ent > 6.5:
            return 2  # float64 : zlib-6 bat zstd-1 en taille, mesuré
        return 5 if _zstd is not None else 2
    if long_hits >= 6 and _lzma is not None:
        return 7
    return 5 if _zstd is not None else 2


def _probe_codec(transformed: bytes, rule_codec: int, tid: int = 0) -> int:
    """v2.6 probe réparti de noyau (piste d'Eri, 25 déc.) :
    la règle v1.5 choisit un noyau sans essai et perd mesuré
    7-28 % sur binaires réels (zlib-6 gardé là où lzma-0
    gagne), texte très répété (lzma-0 gardé là où zlib-6
    gagne) et zéros épars (Huffman seul gagne). Anwar
    (AJIUE 2026, DOI 10.63841/iue34667) : compresser les
    premiers 16 Ko par chaque candidat laisse 1,3 %
    d'excès vs oracle ; 4 blocs de 4 Kio répartis, 0,09 %.
    Ici : 4 fenêtres de 4 Kio réparties sur le flux
    transformé, concaténées (les fenêtres séparées paient
    l'en-tête lzma 4 fois et choisissent mal, mesuré),
    candidats rapides seulement (zlib-6, Huffman seul,
    lzma-0, zstd-1/3 si présent ; bz2-9 exclu du rapide,
    décompression lente, il reste l'oracle qui bat le
    probe sur texte/code). Marges asymétriques mesurées :
    adopter lzma/Huffman/zstd sur gain d'échantillon
    >= 2 % (l'échantillon défavorise déjà lzma, donc
    conservateur) ; quitter un noyau à fenêtre longue
    (lzma-0, zstd-3) exige >= 15 % et tid 0 seulement —
    l'échantillon ne voit pas les répétitions longues
    que la règle avait détectées (code gelé x4 : zlib
    gagne l'échantillon de 3,5 % mais perd le plein
    fichier 63 547 contre 17 283 ; records transformés :
    fenêtres tombées dans des plans quasi vides, marge
    d'échantillon 52 % trompeuse ; texte répété construit :
    marge 21,8 %, bascule correcte 61 079 -> 47 449).
    Seuil 64 Kio : le probe coûte ~3,7 ms, à amortir.
    Ablation no_probe = v2.5 exacte."""
    if rule_codec == 0 or len(transformed) < 65536:
        return rule_codec
    sample = b"".join(_windows(transformed, 16384))
    cands = {rule_codec, 2, 8}
    if _lzma is not None:
        cands.add(7)
    if _zstd is not None:
        cands.update((5, 6))
    scores = {c: len(_codec_compress(c, sample)) for c in cands}
    best = min(scores, key=scores.get)
    if best == rule_codec:
        return rule_codec
    if rule_codec in (6, 7) and best not in (6, 7):
        # Quitter la fenêtre longue : preuve forte exigée.
        if tid == 0 and scores[best] < scores[rule_codec] * 0.85:
            return best
        return rule_codec
    if scores[best] < scores[rule_codec] * 0.98:
        return best
    return rule_codec


def _probe_image_filter(body: bytes, w: int, ch: int,
                        rule_filt: int) -> int:
    """v3.1 probe de filtre image : la règle v1.5 (taux de
    résidus petits sur 16 lignes de tête) se trompe mesuré
    sur image réelle (icône 620x300 : sub choisi 6 254
    contre up+lzma-0 1 012 ; couverture réelle sub 707 914
    contre up 694 763 zlib-6). 4 blocs de lignes
    consécutives répartis (l'adjacence verticale du filtre
    up exige des lignes voisines), échantillon plafonné
    64 Kio, chaque filtre (aucun/sub/up) compressé par le
    meilleur noyau rapide de l'échantillon (zlib-6,
    Huffman, lzma-0, zstd-1/3 si présent) ; renverse la
    règle seulement sur gain d'échantillon >= 2 %.
    Delta 2D (cur-gauche-haut+haut-gauche) mesuré pire
    sur 3 images, écarté ; Paeth par ligne en Python pur
    trop lent, écarté."""
    row = w * ch
    rows = len(body) // row if row else 0
    if rows < 32 or len(body) < 65536:
        return rule_filt, None
    block_rows = max(4, min(16, 16384 // max(1, row)))
    sample = b"".join(
        body[int(i * (rows - block_rows) / 3) * row:
             (int(i * (rows - block_rows) / 3) + block_rows) * row]
        for i in range(4))
    kernels = [2, 8] + ([7] if _lzma is not None else []) + \
        ([5, 6] if _zstd is not None else [])
    scores = {}
    kernel_scores = {}
    for filt in (0, 1, 2):
        t = _fast_transform(3, sample, (w, ch, filt, 0))
        kernel_scores[filt] = {k: len(_codec_compress(k, t))
                               for k in kernels}
        scores[filt] = min(kernel_scores[filt].values())
    best = min(scores, key=scores.get)
    chosen = best if (best != rule_filt
                      and scores[best] < scores[rule_filt] * 0.98) \
        else rule_filt
    # Indice noyau : le probe noyau v2.6 sur fenêtres de
    # plans épars rate lzma (icône réelle : plein fichier
    # lzma-0 1 012 contre zlib-6 3 466, probe plans garde
    # zlib) ; l'échantillon de lignes, lui, voit juste.
    # Forcé seulement si marge >= 10 % contre zlib-6 et
    # Huffman sur l'échantillon du filtre choisi.
    ks = kernel_scores[chosen]
    ranked = sorted(ks.values())
    best_kernel = min(ks, key=ks.get)
    hint = best_kernel if len(ranked) > 1 and \
        ranked[0] < ranked[1] * 0.90 else None
    return chosen, hint


def _probe_audio_order(body: bytes, frame: int):
    """v3.2 probe d'ordre audio : delta ordre 1 (v1.1) contre
    ordre 2 (prédicteur fixe type FLAC, dérivée seconde par
    plan d'octets, SWAR) sur 4 blocs de trames répartis,
    échantillon <= 64 Kio, meilleur noyau rapide par ordre ;
    ordre 2 seulement si gain d'échantillon >= 2 % (musique
    construite -4,7 % Huffman, voix construite +6,3 % :
    la règle fixe perdrait d'un côté). Indice noyau comme
    image v3.1 si marge >= 10 %."""
    if len(body) < 65536 or frame <= 0:
        return 0, None
    frames = len(body) // frame
    block = max(1024, min(16384 // frame, frames // 4))
    sample = b"".join(
        body[int(i * (frames - block) / 3) * frame:
             (int(i * (frames - block) / 3) + block) * frame]
        for i in range(4))
    kernels = [2, 8] + ([7] if _lzma is not None else []) + \
        ([5, 6] if _zstd is not None else [])
    scores, kernel_scores = {}, {}
    for order in (0, 2):
        t = _fast_transform(4, sample, (frame, 0, 0, order))
        kernel_scores[order] = {k: len(_codec_compress(k, t))
                                for k in kernels}
        scores[order] = min(kernel_scores[order].values())
    chosen = 2 if scores[2] < scores[0] * 0.98 else 0
    ks = kernel_scores[chosen]
    ranked = sorted(ks.values())
    best_kernel = min(ks, key=ks.get)
    hint = best_kernel if len(ranked) > 1 and \
        ranked[0] < ranked[1] * 0.90 else None
    return chosen, hint


def _surf_segment_class(seg: bytes) -> str:
    """Empreinte intuitive d'un segment (échantillon réparti 2 Kio) :
    texte / zéros / entropie haute / colonnes à décalage 8 / binaire."""
    if len(seg) > 2048:
        step = len(seg) // 4
        sample = b"".join(seg[i * step:i * step + 512] for i in range(4))
    else:
        sample = seg
    if not sample:
        return "vide"
    printable = len(sample.translate(None, _NON_PRINTABLE)) / len(sample)
    if printable > 0.92:
        return "texte"
    zeros = sample.count(0) / len(sample)
    if zeros > 0.30:
        return "zeros"
    if _entropy(sample) > 7.5:
        return "entropie"
    if len(sample) > 64:
        r = _swar_sub(sample[8:], sample[:-8])
        if _small_rate(r) > 0.45:
            return "colonnes"
    return "binaire"


def _surf_worth_it(data: bytes, seg_size: int = 131072) -> bool:
    """Surf intuitif (v1.6, demande d'Eri) : le fichier change de
    structure en cours de route (texte puis records puis aléatoire...).
    Un seul genre pour tout le fichier exploite mal chaque zone ;
    BtrBlocks choisit par bloc, ici on surfe de segment en segment,
    chacun reconnu par le reconnaisseur v1.5. Déclenché seulement si
    au moins deux classes de segments coexistent (fichier homogène :
    aucun coût, aucun risque). Familles connues (sélection par bloc)."""
    if len(data) < 2 * seg_size:
        return False
    classes = [_surf_segment_class(data[i:i + seg_size])
               for i in range(0, len(data), seg_size)]
    return len(set(classes)) >= 2


# --- v4.4 front-coding de lignes (tid 22) : listes triées
# ou quasi triées (chemins de fichiers, URL, dictionnaires,
# manifestes) — chaque ligne partage un long préfixe avec la
# précédente, que les noyaux généraux ne voient qu'en
# références LZ courtes et coûteuses (bz2/lzma lents ou
# fenêtre). Encodage incrémental (front coding, Witten et
# al. Managing Gigabytes ; lexiques Lucene/RocksDB, GNU
# locate) : flux de suffixes terminés par \n, puis flux
# séparé des longueurs de préfixe commun (1 octet/ligne,
# plafonné 255), noyau lzma-0. LCP par XOR de grands
# entiers little-endian (premier octet différent = plus
# petit bit à 1), mesuré ~2,4x plus rapide que la recherche
# dichotomique de slices sur chemins réels. Reconnaissance :
# échantillon réparti 4x8 Kio, ratio préfixe/ligne >= 0,30
# et garde-fou zlib-1 sur l'échantillon front-codé contre
# brut (>= 3 % de gain exigé) ; voie après JSON/CSV/KV/
# typés, qui gagnent quand leurs structures dominent.
# Ablation no_front = v4.3 exacte. Familles connues
# (front coding, flux séparés) ; nouveauté non démontrée.
def _lcp_len(a: bytes, b: bytes) -> int:
    m = min(len(a), len(b))
    if not m:
        return 0
    x = int.from_bytes(a[:m], "little") ^ \
        int.from_bytes(b[:m], "little")
    return m if not x else ((x & -x).bit_length() - 1) // 8


def _front_encode_lines(lines) -> bytes:
    ps = bytearray()
    out = bytearray()
    prev = b""
    for ln in lines:
        p = _lcp_len(prev, ln)
        if p > 255:
            p = 255
        ps.append(p)
        out += ln[p:]
        out.append(10)
        prev = ln
    return bytes(out) + bytes(ps)


def _front_detect_encode(body: bytes):
    wins = _windows(body, 32768)
    # Listes accentuées UTF-8 : _classify les juge
    # "binaire" (octets de continuation non imprimables),
    # donc la voie front accepte aussi ce genre si
    # l'échantillon est du texte en lignes (contrôles
    # quasi absents, sauts de ligne présents).
    sample = b"".join(wins)
    controls = sum(sample.count(bytes([b]))
                   for b in range(32) if b not in (9, 10, 13))
    if controls > 0.01 * len(sample) or sample.count(10) < 32:
        return None
    sample_lines = []
    pairs = psum = lsum = 0
    for w in wins:
        ls = w.split(b"\n")
        if len(body) > 32768:
            ls = ls[1:-1]  # lignes partielles des bords
        sample_lines.append(ls)
        prev = None
        for ln in ls:
            if prev is not None:
                psum += min(_lcp_len(prev, ln), 255)
                lsum += len(ln) + 1
                pairs += 1
            prev = ln
    if pairs < 32 or not lsum or psum < 0.30 * lsum:
        return None
    raw_s = b"\n".join(ln for ls in sample_lines for ln in ls)
    enc_s = b"".join(_front_encode_lines(ls)
                      for ls in sample_lines if ls)
    if len(zlib.compress(enc_s, 1)) >= \
            len(zlib.compress(raw_s, 1)) * 0.97:
        return None
    lines = body.split(b"\n")
    if len(lines) < 64:
        return None
    transformed = _front_encode_lines(lines)
    # Garde-fou global (critique v4.4) : l'échantillon
    # réparti peut être trompé par l'hétérogénéité
    # (zones triées alignées sur les fenêtres, +1,4 %
    # mesuré) ; zlib-1 plein fichier des deux côtés,
    # gain >= 8 % exigé (cas légitimes mesurés <= 0,88).
    if len(zlib.compress(transformed, 1)) >= \
            len(zlib.compress(body, 1)) * 0.92:
        return None
    # Payload minuscule (< 2 % du corps) : le générique
    # lzma-0 écrase parfois le front (préfixe 255,
    # 500 lignes : 546 contre 465 mesuré) ; comparaison
    # exacte au noyau réel dans ce régime seulement.
    if len(transformed) < 0.02 * len(body) and _lzma is not None:
        if len(_codec_compress(7, transformed)) >= \
                len(_codec_compress(7, body)):
            return None
    return (len(lines), 0, 0, 0), transformed


def _front_decode(body: bytes, params, body_len: int) -> bytes:
    n = params[0]
    if n <= 0 or n > len(body):
        raise ValueError("front-coding : nombre de lignes invalide")
    ps = body[-n:]
    suffixes = body[:-n].split(b"\n")
    if len(suffixes) != n + 1:
        raise ValueError("front-coding : flux de suffixes invalide")
    out = []
    prev = b""
    for p, suf in zip(ps, suffixes):
        if p > len(prev):
            raise ValueError(
                "front-coding : préfixe plus long que la "
                "ligne précédente")
        cur = prev[:p] + suf
        out.append(cur)
        prev = cur
    result = b"\n".join(out)
    if len(result) != body_len:
        raise ValueError("front-coding : longueur produite "
                         "différente du corps annoncé")
    return result



# --- v1.7 flottants décimaux (ALP/pseudodécimal, piste retenue en v1.6) :
# un float64/float32 qui représente un nombre décimal court (prix 12,34,
# mesure 100,123, coordonnée 48,12345) contient un entier caché :
# valeur x 10^e est un entier exact, et l'entier divisé par 10^e redonne
# la valeur bit pour bit. Les moteurs généraux compressent la mantisse
# binaire (~52 bits quasi aléatoires pour un prix) ; ici on reconnaît
# l'exposant décimal sur échantillon réparti (128 valeurs, rejet rapide
# par préfiltre C sur l'octet d'exposant, puis exposant minimal par
# valeur), on convertit en entiers, et on compresse les entiers en
# plans d'octets (bruts ou delta zigzag, choisi à l'entropie des plans
# sur échantillon) par le noyau C habituel. Exceptions (NaN, inf,
# -0.0, valeur non décimale à cet exposant, entier hors largeur) :
# position + octets d'origine stockés, placeholder = entier précédent ;
# reconstruction vérifiée valeur par valeur à l'encodage (retour
# entier/10^e comparé en bloc, array C), donc jamais de perte. Si les
# exceptions dépassent 15 % ou le payload ne gagne pas, repli sur la
# voie v1.6 (lag planaire). Familles connues : ALP (Afroozeh & Boncz,
# SIGMOD 2023), pseudodécimal BtrBlocks, plans d'octets, delta zigzag.
# L'assemblage reconnaisseur + exceptions + choix de représentation
# sur échantillon est l'expérience ; nouveauté non démontrée.
# Limites assumées : little-endian seulement, |valeur| <= 4e18,
# exposant décimal -12..12, pas de flottants décimaux en texte CSV.
import struct as _struct
import operator as _operator
from array import array as _array
import sys as _sys

# Exposant plafonné à 12 : au-delà, la grille décimale est plus fine
# que l'espacement float64, tout flottant devient "décimal" et le gain
# disparaît (sinus mesuré : rejet en 20 valeurs au lieu de 128).
_ALP_E_ORDER = (2, 3, 1, 0, 4, 5, 6, 7, 8, -1, -2, -3, 9, 10, 11, 12,
                -4, -5, -6, -7, -8, -9, -10, -11, -12)
_ALP_SIGNED = {1: "b", 2: "h", 4: "i", 8: "q"}
_ALP_UNSIGNED = {1: "B", 2: "H", 4: "I", 8: "Q"}
_ALP_TOP_OK = {
    8: bytes([0x00, 0x80] + list(range(0x3C, 0x44)) + list(range(0xBC, 0xC4))),
    4: bytes([0x00, 0x80] + list(range(0x2B, 0x54)) + list(range(0xAB, 0xD4))),
}


def _alp_top_bad(body: bytes, width: int) -> float:
    """Fraction d'octets de poids fort hors plage d'exposants usuelle,
    échantillon réparti en 4 fenêtres, translate() en C. Sert de rejet
    rapide et de choix de largeur : un float32 relu en float64 passe
    le préfiltre 8 mais son score 4 est meilleur (mesuré)."""
    n = len(body)
    tops = bytearray()
    for frac in (0, 1, 2, 3):
        start = (n - 4096) * frac // 3 if n > 4096 else 0
        start -= start % width
        tops += body[start:start + 4096][width - 1::width]
    if not tops:
        return 1.0
    return len(bytes(tops).translate(None, _ALP_TOP_OK[width])) / len(tops)


def _alp_exact(v: float, e: int, code: str) -> bool:
    f = 10.0 ** e
    limit = 4.0e18 / f
    if not (-limit < v < limit):
        return False
    back = round(v * f) / f
    if code == "f":
        # Tolérance = demi-ulp float32 ; un cas limite rejeté ici
        # devient simplement une exception à l'encodage (sans perte).
        return abs(back - v) < math.ulp(v) * 2 ** 28
    return back == v


def _alp_min_exp(v: float, code: str):
    """Plus petit exposant décimal e tel que v x 10^e soit un entier
    exact reconstructible, ou None. Ordre d'essai par vraisemblance
    (2 = prix d'abord) : un prix coûte 2 vérifications, un flottant
    non décimal les 28, mais le rejet précoce borne le total."""
    if not (1e-18 <= abs(v) <= 4.0e18):
        return None
    for e in _ALP_E_ORDER:
        if _alp_exact(v, e, code):
            while e > -12 and _alp_exact(v, e - 1, code):
                e -= 1
            return e
    return None


def _alp_width(mn: int, mx: int, signed: bool) -> int:
    """Largeur d'entier 1/2/4/8 avec marge x2 sur l'échantillon :
    les valeurs pleine échelle hors échantillon restent dans la
    largeur, sinon elles deviennent des exceptions."""
    for w in (1, 2, 4, 8):
        if signed:
            lo, hi = -(1 << (8 * w - 1)), (1 << (8 * w - 1)) - 1
            if mn >= lo // 2 and mx <= hi // 2:
                return w
        elif mx <= ((1 << (8 * w)) - 1) // 2:
            return w
    return 8


def _alp_plane_bits(ints, width: int, signed: bool) -> float:
    code = (_ALP_SIGNED if signed else _ALP_UNSIGNED)[width]
    arr = _array(code, ints)
    if _sys.byteorder == "big":
        arr.byteswap()
    raw = arr.tobytes()
    return sum(_entropy(raw[i::width]) for i in range(width))


def _alp_detect_width(body: bytes, width: int):
    n = len(body) // width
    code = "d" if width == 8 else "f"
    if n < 256:
        return None
    vals = []
    for frac in (0, 1, 2, 3):
        start = (n - 64) * frac // 3
        vals.extend(_struct.unpack_from(f"<64{code}", body, start * width))
    subset = vals[::2]  # 128 valeurs réparties
    mins, nones = [], 0
    for v in subset:
        if v == 0:
            mins.append(None)
            continue
        e = _alp_min_exp(v, code)
        mins.append(e)
        if e is None:
            nones += 1
            if nones > 19:  # couverture max < 85 % : rejet
                return None
    best = None
    for e in sorted({m for m in mins if m is not None}):
        ints, covered = [], 0
        f = 10.0 ** e
        for v, m in zip(subset, mins):
            if v == 0 or (m is not None and m <= e):
                ints.append(round(v * f))
                covered += 1
        if covered < 0.85 * len(subset) or covered < 16:
            continue
        bits = max(1, (max(ints) - min(ints)).bit_length())
        est = bits + (1 - covered / len(subset)) * (width * 8 + 16) + 2
        if best is None or est < best[0]:
            best = (est, e)
    if best is None or best[0] > width * 8 - 6:
        return None
    e = best[1]
    f = 10.0 ** e
    limit = 4.0e18 / f
    ints, prev, exc = [], 0, 0
    for v in vals:
        if -limit < v < limit and _alp_exact(v, e, code) and not (
                v == 0 and _struct.pack(f"<{code}", v)[-1] & 0x80):
            prev = round(v * f)
            ints.append(prev)
        else:
            ints.append(prev)
            exc += 1
    if exc > 0.15 * len(vals):
        return None
    # Représentation : entiers bruts en plans, ou delta zigzag en plans,
    # entropie des plans d'octets sur l'échantillon (delta remis à zéro
    # aux frontières de fenêtres de l'échantillon).
    wa = _alp_width(min(ints), max(ints), True)
    bits_a = _alp_plane_bits(ints, wa, True)
    zz, prev = [], 0
    for i, iv in enumerate(ints):
        if i % 64 == 0:
            prev = iv
        d = iv - prev
        prev = iv
        zz.append(d * 2 if d >= 0 else -d * 2 - 1)
    # Largeur delta = largeur des entiers bruts : un saut hors
    # échantillon (retour de période) reste dans la largeur, le plan
    # de poids fort quasi nul coûte presque rien au noyau.
    wc = wa
    bits_c = _alp_plane_bits(zz, wc, False)
    if bits_c < bits_a:
        return (width, e + 32, wc, 1)
    return (width, e + 32, wa, 0)


def _alp_detect(body: bytes):
    """Params (largeur float, exposant+32, largeur entier, sous-mode)
    ou None. float64 d'abord, float32 ensuite."""
    if len(body) < 4096 or len(body) % 4:
        return None
    scored = sorted((_alp_top_bad(body, w), w) for w in (8, 4)
                    if len(body) % w == 0)
    for bad, width in scored:
        if bad > 0.15:
            continue
        params = _alp_detect_width(body, width)
        if params is not None:
            return params
    return None


def _alp_encode(body: bytes, params):
    width, e, int_width, submode = params[0], params[1] - 32, params[2], params[3]
    code = "d" if width == 8 else "f"
    n = len(body) // width
    vals = _array(code)
    vals.frombytes(body[:n * width])
    if _sys.byteorder == "big":
        vals.byteswap()
    f = 10.0 ** e
    limit = 4.0e18 / f
    try:
        # Voie rapide sans garde par valeur ; NaN/inf/énorme lèvent
        # et retombent sur la voie gardée (exceptions stockées).
        ints = [round(v * f) for v in vals]
        backs = _array(code, [iv / f for iv in ints])
    except (OverflowError, ValueError):
        ints = [round(v * f) if -limit < v < limit else 0 for v in vals]
        backs = _array(code, [iv / f for iv in ints])
    exceptions = []
    neg_zero = (b"\x00" * (width - 1) + b"\x80") in body
    if submode == 0:
        lo = -(1 << (8 * int_width - 1))
        hi = (1 << (8 * int_width - 1)) - 1
        width_bad = bool(ints) and (min(ints) < lo or max(ints) > hi)
    else:
        lo, hi, width_bad = 0, 0, False
    if backs != vals or neg_zero or width_bad:
        prev = 0
        for i, (v, back) in enumerate(zip(vals, backs)):
            bad = back != v or (v == 0 and body[i * width + width - 1] & 0x80)
            if not bad and submode == 0 and not (lo <= ints[i] <= hi):
                bad = True
            if bad:
                exceptions.append(i)
                ints[i] = prev
            else:
                prev = ints[i]
    if len(exceptions) > 0.15 * n:
        return None
    if submode == 1:
        deltas = [ints[0]] + list(map(_operator.sub, ints[1:], ints)) if ints else []
        stream_ints = [d * 2 if d >= 0 else -d * 2 - 1 for d in deltas]
        if stream_ints and max(stream_ints) > (1 << (8 * int_width)) - 1:
            return None  # delta hors largeur échantillonnée : repli
        arr = _array(_ALP_UNSIGNED[int_width], stream_ints)
    else:
        arr = _array(_ALP_SIGNED[int_width], ints)
    if _sys.byteorder == "big":
        arr.byteswap()
    out = bytearray()
    put_varint(out, len(exceptions))
    prev_idx = -1
    for i in exceptions:
        put_varint(out, i - prev_idx - 1)
        out += body[i * width:(i + 1) * width]
        prev_idx = i
    out += _planar(arr.tobytes(), int_width)
    return bytes(out)


def _alp_decode(payload: bytes, params, body_len: int) -> bytes:
    width, e, int_width, submode = params[0], params[1] - 32, params[2], params[3]
    code = "d" if width == 8 else "f"
    n = body_len // width
    nexc, pos = get_varint(payload, 0)
    exceptions, prev_idx = [], -1
    for _ in range(nexc):
        gap, pos = get_varint(payload, pos)
        idx = prev_idx + gap + 1
        exceptions.append((idx, payload[pos:pos + width]))
        pos += width
        prev_idx = idx
    stream = payload[pos:pos + n * int_width]
    arr = _array((_ALP_UNSIGNED if submode else _ALP_SIGNED)[int_width])
    arr.frombytes(_unplanar(stream, int_width, n * int_width))
    if _sys.byteorder == "big":
        arr.byteswap()
    ints = list(arr)
    if submode == 1:
        out_ints, cur = [], 0
        for zz in ints:
            cur += (zz >> 1) ^ -(zz & 1)
            out_ints.append(cur)
        ints = out_ints
    f = 10.0 ** e
    vals = _array(code, [iv / f for iv in ints])
    if _sys.byteorder == "big":
        vals.byteswap()
    out = bytearray(vals.tobytes())
    for idx, raw in exceptions:
        out[idx * width:(idx + 1) * width] = raw
    return bytes(out)



# --- v1.8 CSV décimal (piste retenue en v1.7) : la même structure
# qu'ALP, mais en texte. Un champ "12,34" ou "48.12345" cache un
# entier exact valeur x 10^e ; zip compresse les chiffres ASCII un
# par un, sans voir l'entier ni la colonne. Ici on reconnaît le
# délimiteur (; \t | , ou colonne unique) et, par colonne, le format
# décimal majoritaire (séparateur, nombre de décimales), on remplace
# chaque champ conforme par un placeholder d'un octet dans un
# squelette littéral (en-tête, texte, dates, exceptions, vides,
# lignes irrégulières : tout le reste octet pour octet), et on
# compresse les entiers par colonne en plans d'octets (bruts ou
# delta zigzag, entropie des plans) sous le même noyau C.
# Exactitude : seuls les champs canoniques sont remplacés (pas de
# zéro initial superflu, pas de +, pas de -0,00, décimales fixes) ;
# tout le reste reste littéral dans le squelette, donc aucune perte
# possible. Déclenché seulement si les champs décimaux pèsent
# >= 20 % du fichier et le payload transformé <= 92 % de l'original
# (avant noyau) ; sinon voie texte v1.7. Familles connues :
# pseudodécimal/ALP appliqué au texte, formats colonnaires,
# squelette + flux de valeurs (type FSST/colonnaire) ; nouveauté
# non démontrée. Limites assumées : pas de champs entre guillemets,
# décimales fixes par colonne, <= 64 colonnes, partie entière
# <= 15 chiffres, pas d'espaces autour des champs numériques.
def _csv_field_value(field: bytes):
    """(séparateur, décimales, entier x10^e) si champ décimal
    canonique, sinon None."""
    n = len(field)
    if n < 3 or n > 25:
        return None
    neg = field[0] == 45  # '-'
    rest = field[1:] if neg else field
    i = rest.find(b",")
    sep = 44
    if i < 0:
        i = rest.find(b".")
        sep = 46
        if i < 0:
            return None
    e = len(rest) - i - 1
    if i < 1 or i > 15 or e < 1 or e > 9:
        return None
    intpart, frac = rest[:i], rest[i + 1:]
    if not intpart.isdigit() or not frac.isdigit():
        return None
    if i > 1 and intpart[0] == 48:  # zéro initial superflu
        return None
    value = int(intpart + frac)
    if neg:
        if value == 0:
            return None  # -0,00 resterait littéral
        value = -value
    return sep, e, value


def _csv_signed_width(mn: int, mx: int) -> int:
    for w in (1, 2, 4, 8):
        if -(1 << (8 * w - 1)) <= mn and mx <= (1 << (8 * w - 1)) - 1:
            return w
    return 8


def _csv_unsigned_width(mx: int) -> int:
    for w in (1, 2, 4, 8):
        if mx <= (1 << (8 * w)) - 1:
            return w
    return 8


def _csv_detect_encode(data: bytes):
    """(params, payload) ou None. Détection et encodage en une
    passe : le parse complet EST la reconnaissance (pas de double
    coût), borné par les rejets rapides sur échantillon."""
    n = len(data)
    if n < 4096 or b"\x00" in data or b'"' in data[:8192]:
        return None
    lines = data.split(b"\n")
    if len(lines) < 50:
        return None
    sample = [ln[:-1] if ln.endswith(b"\r") else ln
              for ln in lines[:200] if ln.strip(b"\r")]
    if len(sample) < 40:
        return None
    # Délimiteur : compte modal cohérent sur l'échantillon, départagé
    # au score numérique (part des octets en champs décimaux
    # conformes) — la virgule décimale française imite un
    # délimiteur virgule, le score la démasque (fragments entiers
    # non décimaux contre colonne unique conforme).
    from collections import Counter
    candidates = [(0, 1)]
    for cand in (59, 9, 124, 44):
        counts = Counter(ln.count(bytes([cand])) for ln in sample)
        mode_count, mode_freq = counts.most_common(1)[0]
        if 1 <= mode_count <= 63 and mode_freq >= 0.85 * len(sample):
            candidates.append((cand, mode_count + 1))
    sample_bytes = sum(len(ln) + 1 for ln in sample)
    delim, ncols, best_score = 0, 1, -1.0
    for cand, cols_n in candidates:
        numeric = 0
        for ln in sample:
            fields = ln.split(bytes([cand])) if cand else [ln]
            if len(fields) != cols_n:
                continue
            numeric += sum(len(f) for f in fields if _csv_field_value(f))
        score = numeric / sample_bytes
        if score > best_score + 0.02 or (score > best_score
                                         and cand and not delim):
            delim, ncols, best_score = cand, cols_n, score
    if best_score < 0.20:
        return None
    # Parse complet : champs par colonne (lignes régulières seulement).
    rows = []
    col_fields = [[] for _ in range(ncols)]  # (ligne, champ)
    for ri, ln in enumerate(lines):
        core = ln[:-1] if ln.endswith(b"\r") else ln
        fields = core.split(bytes([delim])) if delim else [core]
        rows.append(fields if len(fields) == ncols else None)
        if len(fields) == ncols:
            for ci, f in enumerate(fields):
                if f:
                    col_fields[ci].append((ri, f))
    # Classification par colonne : format majoritaire >= 80 %.
    cols = []  # None ou dict(sep, e, ints, rows_conformes)
    numeric_bytes = 0
    total_values = 0
    for ci in range(ncols):
        fields = col_fields[ci]
        if len(fields) < 50:
            cols.append(None)
            continue
        groups = {}
        for ri, f in fields:
            got = _csv_field_value(f)
            if got:
                groups.setdefault((got[0], got[1]), []).append(
                    (ri, got[2], len(f)))
        if not groups:
            cols.append(None)
            continue
        (sep, e), vals = max(groups.items(), key=lambda kv: len(kv[1]))
        if len(vals) < 50 or len(vals) < 0.8 * len(fields):
            cols.append(None)
            continue
        ints = [v for _ri, v, _ln in vals]
        # Représentation : bruts signés ou delta zigzag, entropie
        # des plans d'octets sur la colonne entière.
        wa = _csv_signed_width(min(ints), max(ints))
        step = max(1, len(ints) // 8192)
        bits_a = _alp_plane_bits(ints[::step], wa, True)
        zz, prev = [], 0
        for iv in ints:
            d = iv - prev
            prev = iv
            zz.append(d * 2 if d >= 0 else -d * 2 - 1)
        wc = _csv_unsigned_width(max(zz) if zz else 0)
        bits_c = _alp_plane_bits(zz[::step], wc, False)
        if bits_c < bits_a:
            stream, width, submode = zz, wc, 1
        else:
            stream, width, submode = ints, wa, 0
        cols.append(dict(sep=sep, e=e, stream=stream, width=width,
                         submode=submode,
                         rows={ri for ri, _v, _ln in vals}))
        numeric_bytes += sum(ln for _ri, _v, ln in vals)
        total_values += len(vals)
    if not any(cols) or total_values < 100:
        return None
    if numeric_bytes < 0.20 * n:
        return None
    # Squelette : champs conformes -> placeholder, reste littéral.
    out_lines = []
    for ri, ln in enumerate(lines):
        fields = rows[ri]
        if fields is None:
            out_lines.append(ln)
            continue
        cr = ln.endswith(b"\r")
        new = [b"\x00" if cols[ci] and ri in cols[ci]["rows"] else f
               for ci, f in enumerate(fields)]
        joined = bytes([delim]).join(new) if delim else new[0]
        out_lines.append(joined + (b"\r" if cr else b""))
    skeleton = b"\n".join(out_lines)
    payload = bytearray()
    put_varint(payload, ncols)
    for col in cols:
        if col is None:
            payload.append(0)
        else:
            payload.append(1)
            payload += bytes([col["sep"], col["e"], col["width"],
                              col["submode"]])
            put_varint(payload, len(col["stream"]))
    put_varint(payload, len(skeleton))
    payload += skeleton
    for col in cols:
        if col is None:
            continue
        code = (_ALP_UNSIGNED if col["submode"]
                else _ALP_SIGNED)[col["width"]]
        arr = _array(code, col["stream"])
        if _sys.byteorder == "big":
            arr.byteswap()
        payload += _planar(arr.tobytes(), col["width"])
    if len(payload) > 0.92 * n:
        # Payload brut trompeur (plans à octets quasi nuls, squelette
        # répétitif) : estimation sur échantillon réparti, zlib-1 en C.
        est_csv = len(zlib.compress(_sample(bytes(payload)), 1))
        est_plain = len(zlib.compress(_sample(data), 1))
        if est_csv > 0.90 * est_plain:
            return None
    return (delim, 0, 0, 0), bytes(payload)


def _csv_decode(payload: bytes, params, body_len: int) -> bytes:
    delim = params[0]
    ncols, pos = get_varint(payload, 0)
    cols = []
    for _ in range(ncols):
        kind = payload[pos]; pos += 1
        if kind == 0:
            cols.append(None)
        else:
            sep, e, width, submode = payload[pos:pos + 4]; pos += 4
            count, pos = get_varint(payload, pos)
            cols.append([sep, e, width, submode, count, None])
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]; pos += skel_len
    for col in cols:
        if col is None:
            continue
        sep, e, width, submode, count = col[:5]
        stream = payload[pos:pos + count * width]; pos += count * width
        arr = _array((_ALP_UNSIGNED if submode else _ALP_SIGNED)[width])
        arr.frombytes(_unplanar(stream, width, count * width))
        if _sys.byteorder == "big":
            arr.byteswap()
        ints = list(arr)
        if submode:
            out_ints, cur = [], 0
            for zz in ints:
                cur += (zz >> 1) ^ -(zz & 1)
                out_ints.append(cur)
            ints = out_ints
        values = []
        for iv in ints:
            sign = b"-" if iv < 0 else b""
            digits = str(abs(iv)).rjust(e + 1, "0").encode()
            values.append(sign + digits[:-e] + bytes([sep]) + digits[-e:])
        col[5] = iter(values)
    out_lines = []
    for ln in skeleton.split(b"\n"):
        cr = ln.endswith(b"\r")
        core = ln[:-1] if cr else ln
        fields = core.split(bytes([delim])) if delim else [core]
        if len(fields) == ncols:
            fields = [next(cols[ci][5]) if f == b"\x00" and cols[ci]
                      else f for ci, f in enumerate(fields)]
            joined = bytes([delim]).join(fields) if delim else fields[0]
            out_lines.append(joined + (b"\r" if cr else b""))
        else:
            out_lines.append(ln)
    return b"\n".join(out_lines)


# --- v1.9 nombres décimaux JSON (prolongement mesuré de v1.8) : le
# contrôle json_nombres de csv_results.md restait à 100 006 sans voie
# spécialisée. Même entier caché qu'ALP/CSV, en JSON : un nombre
# canonique 12.34 / -48.12345 / 1700000000 cache l'entier exact
# valeur x10^e. Scan par regex en C qui consomme d'abord les chaînes
# (échappements \" \\ \uXXXX compris : les chiffres dans les chaînes
# ne sont JAMAIS touchés), puis les jetons numériques hors chaînes.
# Regroupement par nombre de décimales e (0 = entiers), chaque groupe
# en plans d'octets (bruts signés ou delta zigzag, entropie des
# plans comme CSV/ALP), squelette littéral octet pour octet (clés,
# chaînes, structure, espaces, exceptions) où chaque nombre remplacé
# devient un placeholder d'un octet propre à son groupe e (octets de
# contrôle hors \t\n\r, interdits dans l'original). Exceptions
# littérales dans le squelette : notation exponentielle, -0/-0.00,
# zéros de tête, +1, .5, 1., plus de 12 décimales, partie entière
# > 15 chiffres ou total > 18 chiffres (très grands entiers).
# Plausibilité JSON : commence par { ou [ (après espaces/BOM), et
# tout ce qui est hors chaînes/nombres ne contient que structure
# {}[],: blancs et true/false/null — sinon rejet (faux JSON, code).
# Déclenchement : échantillon de tête 16 Kio (part numérique
# canonique >= 12 %, pas entiers-seuls à part < 27 % — logs JSON
# ts/ms mesurés part 0,23 contre entiers id/compte tête ~0,30,
# estimation finale logs ratio 1,29 rejetée,
# la règle évite le parse complet — et estimation zlib-1 du
# payload échantillon <= 90 % de l'échantillon brut), puis plein
# fichier
# (>= 100 nombres, >= 15 % des octets numériques — exceptions
# mesurées part 0,182, gain 99 266 -> ~42 300 — même estimation
# sur échantillon réparti) ; sinon voie v1.8 inchangée. Le garde-fou
# est l'estimation échantillon comme CSV, pas la comparaison réelle
# des deux voies : elle sépare nettement les cas mesurés et évite de
# payer le noyau de la voie perdante. JSONL supporté (une ligne =
# un objet, le squelette garde les sauts de ligne). Familles connues
# (pseudodécimal, squelette + flux, colonnaire par décimales) ;
# nouveauté non démontrée. Limites assumées : regroupement par e
# seulement (pas par clé/position : entiers de rôles différents
# mélangés), échantillon de tête (nombres seulement en fin de
# fichier ratés), décimales > 12 littérales, parse Python par jeton.
# Chaîne d'abord (jamais touchée), puis nombre canonique capturé,
# puis jeton numérique non canonique (exception littérale, non
# capturé) : 1.2e3, 0123, +1, .5, 1. restent dans le squelette.
_JSON_TOKEN = re.compile(
    rb'"(?:\\[\s\S]|[^"\\])*"'
    rb'|(?<![0-9A-Za-z_+\-.])(-?(?:0|[1-9]\d*)(?:\.\d+)?)'
    rb'(?![0-9A-Za-z_+\-.])'
    rb'|(?<![0-9A-Za-z_+\-.])(?:[+-]?(?:\d+(?:\.\d*)?|\.\d+)'
    rb'(?:[eE][+-]?\d*)?)(?![0-9A-Za-z_+\-.])')
_JSON_PLACEHOLDER = tuple(bytes([b]) for b in
                          (1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 14, 15, 16))
_JSON_PLACEHOLDER_E = {b[0]: e for e, b in enumerate(_JSON_PLACEHOLDER)}
_JSON_FORBIDDEN = bytes(b[0] for b in _JSON_PLACEHOLDER)
_JSON_GAP_OK = b"{}[],: \t\n\rtruefalsn\xef\xbb\xbf"
_JSON_PLACEHOLDER_RE = re.compile(rb"([\x01-\x08\x0b\x0c\x0e-\x10])")

# --- v2.0 regroupement JSON par clé/position (une seule technique,
# limite mesurée de v1.9) : en v1.9 les entiers de même nombre de
# décimales se mélangent, même de rôles très différents (id
# séquentiel + compte aléatoire, lat + lon, temp + pression) :
# le delta zigzag du groupe mélangé détruit la régularité de
# chaque rôle. Ici le groupe devient (contexte, décimales), le
# contexte étant le suffixe du segment de squelette qui précède
# le nombre, après la dernière virgule ou accolade ouvrante :
# '"lat":' contre '"lon":', '"id":' contre '"compte":', '['
# contre '' pour les positions d'un tableau de tuples, '' pour
# un tableau plat. Le décodeur redérive le même contexte depuis
# le squelette, aucun parseur JSON complet. Garde-fous mesurés :
# contexte tronqué à 48 octets, groupe propre seulement si
# >= 16 valeurs et au plus 80 contextes (les plus fréquents),
# le reste fusionne dans le groupe de débordement (contexte vide,
# même décimales) : pas d'explosion d'en-têtes sur clés uniques.
# Le contexte est stocké dans l'en-tête du groupe (quelques
# octets, compressés par le noyau avec le squelette qui contient
# déjà les clés). Ablation no_jsonkey = v1.9 exacte (tid 11,
# anciens fichiers toujours lus). Familles connues : colonnaire
# par champ, squelette + flux par rôle ; nouveauté non démontrée.
_JSON_KEY_MIN = 16
_JSON_KEY_MAX = 80


def _json_context(segment: bytes) -> bytes:
    """Contexte clé/position d'un nombre : suffixe du segment de
    squelette précédent, après la dernière ',' ou '{'."""
    idx = segment.rfind(b",")
    brace = segment.rfind(b"{")
    if brace > idx:
        idx = brace
    return segment[idx + 1:].strip()[-48:]


def _json_encode_payload(data: bytes, min_count: int, min_share: float,
                         validate: bool, by_key: bool = False):
    """(payload, groupes e, part numérique) ou None.
    validate=False pour l'échantillon de tête tronqué (pas de
    contrôle des écarts). by_key=True : regroupement v2.0 par
    (contexte clé/position, décimales) au lieu des décimales
    seules (v1.9)."""
    groups = {}
    entries = [] if by_key else None
    parts, gaps = [], []
    parts_append, gaps_append = parts.append, gaps.append
    groups_get = groups.get
    last = prev_end = 0
    numeric = count = 0
    for m in _JSON_TOKEN.finditer(data):
        start, end = m.span()
        if validate:
            gaps_append(data[prev_end:start])
            prev_end = end
        tok = m.group(1)
        if tok is None:
            continue  # chaîne ou exception littérale : jamais touchée
        dot = tok.find(b".")
        neg = tok[0] == 45
        e = len(tok) - dot - 1 if dot >= 0 else 0
        int_digits = (dot if dot >= 0 else len(tok)) - (1 if neg else 0)
        if e > 12 or int_digits > 15 or int_digits + e > 18:
            continue  # très grand / trop de décimales : littéral
        value = int(tok.replace(b".", b"")) if dot >= 0 else int(tok)
        if neg and value == 0:
            continue  # -0 / -0.00 : littéral
        if by_key:
            entries.append((_json_context(data[last:start]), e, value))
        else:
            lst = groups_get(e)
            if lst is None:
                groups[e] = [value]
            else:
                lst.append(value)
        numeric += len(tok)
        count += 1
        parts_append(data[last:start])
        parts_append(_JSON_PLACEHOLDER[e])
        last = end
    if validate:
        gaps.append(data[prev_end:])
        if b"".join(gaps).translate(None, _JSON_GAP_OK):
            return None  # hors chaînes : pas du JSON plausible
    if count < min_count or numeric < min_share * len(data):
        return None
    parts.append(data[last:])
    skeleton = b"".join(parts)
    if by_key:
        counts = {}
        for ctx, e, _value in entries:
            counts[(ctx, e)] = counts.get((ctx, e), 0) + 1
        qualifying = sorted(
            (key for key, cnt in counts.items()
             if key[0] and cnt >= _JSON_KEY_MIN),
            key=lambda key: -counts[key])[:_JSON_KEY_MAX]
        allowed = set(qualifying)
        groups = {}
        for ctx, e, value in entries:
            key = (ctx, e) if (ctx, e) in allowed else (b"", e)
            lst = groups.get(key)
            if lst is None:
                groups[key] = [value]
            else:
                lst.append(value)
        group_items = list(groups.items())  # ordre d'apparition
        # Garde-fou mesuré : si aucun e n'a deux groupes, les
        # décimales séparaient déjà les rôles et le contexte
        # n'ajouterait que ses en-têtes (+4 à +8 octets mesurés
        # sur les corpus v1.9 ts/prix/mesure, pretty) : on écrit
        # alors le format v1.9 sans contexte, tid 11.
        per_e = {}
        for (ctx, e), _ints in group_items:
            per_e[e] = per_e.get(e, 0) + 1
        write_ctx = any(cnt >= 2 for cnt in per_e.values())
    else:
        group_items = [(e, groups[e]) for e in sorted(groups)]
        write_ctx = False
    payload = bytearray()
    put_varint(payload, len(group_items))
    streams = []
    for key, ints in group_items:
        e = key[1] if by_key else key
        wa = _csv_signed_width(min(ints), max(ints))
        step = max(1, len(ints) // 8192)
        bits_a = _alp_plane_bits(ints[::step], wa, True)
        zz, prev = [], 0
        for iv in ints:
            d = iv - prev
            prev = iv
            zz.append(d * 2 if d >= 0 else -d * 2 - 1)
        wc = _csv_unsigned_width(max(zz) if zz else 0)
        bits_c = _alp_plane_bits(zz[::step], wc, False)
        if bits_c < bits_a:
            stream, width, submode = zz, wc, 1
        else:
            stream, width, submode = ints, wa, 0
        streams.append((stream, width, submode))
        payload.append(e)
        payload.append(width)
        payload.append(submode)
        put_varint(payload, len(ints))
        if write_ctx:
            put_varint(payload, len(key[0]))
            payload += key[0]
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream, width, submode in streams:
        code = (_ALP_UNSIGNED if submode else _ALP_SIGNED)[width]
        arr = _array(code, stream)
        if _sys.byteorder == "big":
            arr.byteswap()
        payload += _planar(arr.tobytes(), width)
    return (bytes(payload),
            {key[1] if by_key else key for key, _ints in group_items},
            numeric / len(data), write_ctx)


def _json_detect_encode(data: bytes, by_key: bool = True):
    """(params, payload, tid) ou None. Échantillon de tête d'abord :
    ne pas payer le parse complet sur les contrôles (logs JSON
    ts/ms rejetés par l'estimation, mesuré ratio 1,29)."""
    n = len(data)
    if n < 4096:
        return None
    head = data.lstrip(b" \t\r\n")
    if head.startswith(b"\xef\xbb\xbf"):
        head = head[3:].lstrip(b" \t\r\n")
    if not head or head[0] not in (123, 91):  # { ou [
        return None
    if len(data.translate(None, _JSON_FORBIDDEN)) != n:
        return None  # placeholder déjà présent dans l'original
    if n > 16384:
        sample = data[:16384]
        got = _json_encode_payload(sample, 20, 0.12, False, by_key)
        if got is None:
            return None
        sample_payload, sample_groups, sample_share, _ctx = got
        # Entiers seuls et part faible = logs JSON ts/ms mesurés :
        # l'estimation finale les rejette (ratio 1,29), la règle
        # d'échantillon évite de payer le parse complet pour rien.
        if sample_groups == {0} and sample_share < 0.27:
            return None
        if len(zlib.compress(sample_payload, 1)) > \
                0.90 * len(zlib.compress(sample, 1)):
            return None
    got = _json_encode_payload(data, 100, 0.15, True, by_key)
    if got is None:
        return None
    payload, write_ctx = got[0], got[3]
    # Garde-fou final, estimation échantillon réparti comme CSV :
    # jamais nettement pire que no_json sur les cas mesurés.
    if len(zlib.compress(_sample(payload), 1)) > \
            0.90 * len(zlib.compress(_sample(data), 1)):
        return None
    return (0, 0, 0, 0), payload, 12 if write_ctx else 11


def _json_format_ints(ints, e, submode):
    if submode:
        out_ints, cur = [], 0
        for zz in ints:
            cur += (zz >> 1) ^ -(zz & 1)
            out_ints.append(cur)
        ints = out_ints
    formatted = []
    for iv in ints:
        sign = b"-" if iv < 0 else b""
        if e == 0:
            formatted.append(sign + str(abs(iv)).encode())
        else:
            digits = str(abs(iv)).rjust(e + 1, "0").encode()
            formatted.append(sign + digits[:-e] + b"." + digits[-e:])
    return formatted


def _json_decode_key(payload: bytes, params, body_len: int) -> bytes:
    """Décodeur v2.0 : groupes (contexte, décimales), contexte
    redérivé du segment de squelette précédant chaque nombre ;
    contexte absent des en-têtes = groupe de débordement."""
    ngroups, pos = get_varint(payload, 0)
    headers = []
    for _ in range(ngroups):
        e, width, submode = payload[pos:pos + 3]
        pos += 3
        count, pos = get_varint(payload, pos)
        ctx_len, pos = get_varint(payload, pos)
        ctx = payload[pos:pos + ctx_len]
        pos += ctx_len
        headers.append((ctx, e, width, submode, count))
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]
    pos += skel_len
    values = {}
    for ctx, e, width, submode, count in headers:
        stream = payload[pos:pos + count * width]
        pos += count * width
        arr = _array((_ALP_UNSIGNED if submode else _ALP_SIGNED)[width])
        arr.frombytes(_unplanar(stream, width, count * width))
        if _sys.byteorder == "big":
            arr.byteswap()
        values[(ctx, e)] = iter(
            _json_format_ints(list(arr), e, submode))
    parts = _JSON_PLACEHOLDER_RE.split(skeleton)
    for i in range(1, len(parts), 2):
        e = _JSON_PLACEHOLDER_E[parts[i][0]]
        ctx = _json_context(parts[i - 1])
        it = values.get((ctx, e))
        if it is None:
            it = values[(b"", e)]
        parts[i] = next(it)
    out = b"".join(parts)
    if len(out) != body_len:
        raise ValueError(f"JSON clé/position : longueur {len(out)} != {body_len}")
    return out


_JSON_LITERAL_RE = re.compile(rb"(?<![A-Za-z0-9_])(true|false|null)"
                              rb"(?![A-Za-z0-9_])")


def _json_literal_entries(data: bytes, string_spans):
    """Entrées (début, fin, contexte, jeton) pour les
    littéraux true/false/null hors chaînes (v3.8),
    regroupés par contexte de clé comme les chaînes."""
    entries = []
    span_idx = 0
    spans = sorted(string_spans)
    for m in _JSON_LITERAL_RE.finditer(data):
        start, end = m.span()
        while span_idx < len(spans) and spans[span_idx][1] <= start:
            span_idx += 1
        if (span_idx < len(spans)
                and spans[span_idx][0] <= start < spans[span_idx][1]):
            continue  # dans une chaîne
        ctx = _json_context(data[max(0, start - 64):start])
        if not ctx.endswith(b":"):
            ctx = b"[]"
        entries.append((start, end, ctx, data[start:end]))
    return entries


def _jsonstr_encode_payload(data: bytes, min_count: int,
                            min_share: float,
                            allow_bool: bool = True):
    """Payload chaînes JSON ou None. Valeurs chaînes
    regroupées par contexte de clé ('"status":'), clés
    elles-mêmes jamais touchées (chaîne suivie de ':'),
    dictionnaire exact par groupe (jeton brut, échappements
    compris), codes 1 ou 2 octets dans le flux, squelette
    littéral. Groupe qualifié : >= 32 occurrences,
    <= 512 distinctes, distinctes/occurrences <= 0,5."""
    groups = {}
    entries = []  # (début, fin, contexte, jeton)
    string_spans = []
    gaps, prev_end = [], 0
    for m in _JSON_TOKEN.finditer(data):
        start, end = m.span()
        gaps.append(data[prev_end:start])
        prev_end = end
        if data[start] != 34:  # pas une chaîne
            continue
        string_spans.append((start, end))
        # Clé ou valeur ? Une clé est suivie de ':'.
        j = end
        while j < len(data) and data[j] in b" \t\r\n":
            j += 1
        if j < len(data) and data[j] == 58:
            continue
        ctx = _json_context(data[max(0, start - 64):start])
        if not ctx.endswith(b":"):
            ctx = b"[]"  # valeur de tableau
        tok = data[start:end]
        entries.append((start, end, ctx, tok))
        groups.setdefault(ctx, []).append(tok)
    gaps.append(data[prev_end:])
    if b"".join(gaps).translate(None, _JSON_GAP_OK):
        return None
    if allow_bool:
        for entry in _json_literal_entries(data, string_spans):
            entries.append(entry)
            groups.setdefault(entry[2], []).append(entry[3])
        entries.sort()
    qualifying = []
    for ctx, values in groups.items():
        distinct = len(set(values))
        if (len(values) >= 32 and distinct <= 512
                and distinct <= len(values) * 0.5):
            qualifying.append(ctx)
    qualifying.sort(key=lambda c: -len(groups[c]))
    qualifying = qualifying[:24]
    if not qualifying:
        return None
    allowed = set(qualifying)
    selected = [e for e in entries if e[2] in allowed]
    share = sum(e[1] - e[0] for e in selected)
    if len(selected) < min_count or share < min_share * len(data):
        return None
    placeholders = {ctx: _TYPED_PLACEHOLDERS[i]
                    for i, ctx in enumerate(qualifying)}
    dictionaries = {}
    codes = {ctx: [] for ctx in qualifying}
    for ctx in qualifying:
        seen = {}
        for tok in groups[ctx]:
            if tok not in seen:
                seen[tok] = len(seen)
        dictionaries[ctx] = sorted(seen, key=seen.get)
    parts, last = [], 0
    for start, end, ctx, tok in selected:
        parts.append(data[last:start])
        parts.append(bytes([placeholders[ctx]]))
        last = end
    code_of = {ctx: {tok: i for i, tok in enumerate(dictionaries[ctx])}
               for ctx in qualifying}
    codes = {ctx: [] for ctx in qualifying}
    for _s, _e, ctx, tok in selected:
        codes[ctx].append(code_of[ctx][tok])
    parts.append(data[last:])
    skeleton = b"".join(parts)
    payload = bytearray()
    put_varint(payload, len(qualifying))
    streams = []
    for ctx in qualifying:
        dictionary = dictionaries[ctx]
        width = 1 if len(dictionary) <= 256 else 2
        payload.append(placeholders[ctx])
        put_varint(payload, len(ctx))
        payload += ctx
        put_varint(payload, len(dictionary))
        for tok in dictionary:
            put_varint(payload, len(tok))
            payload += tok
        put_varint(payload, len(codes[ctx]))
        payload.append(width)
        if width == 1:
            streams.append(bytes(codes[ctx]))
        else:
            arr = _array("H", codes[ctx])
            if _sys.byteorder == "big":
                arr.byteswap()
            streams.append(arr.tobytes())
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream in streams:
        payload += stream
    return bytes(payload)


def _jsonstr_detect_encode(data: bytes,
                           allow_bool: bool = True):
    """(params, payload) ou None, garde-fou échantillon."""
    n = len(data)
    if n < 4096:
        return None
    head = data.lstrip(b" \t\r\n")
    if head.startswith(b"\xef\xbb\xbf"):
        head = head[3:].lstrip(b" \t\r\n")
    if not head or head[0] not in (123, 91):
        return None
    if len(data.translate(None, _TYPED_FORBIDDEN)) != n:
        return None
    payload = _jsonstr_encode_payload(data, 100, 0.15,
                                      allow_bool)
    if payload is None:
        return None
    # Garde-fou proxy plein fichier : l'échantillon réparti
    # du payload (squelette puis codes) est trompeur mesuré
    # (ratio 1,17 là où le plein fichier vaut 0,76).
    if len(zlib.compress(payload, 1)) > \
            0.95 * len(zlib.compress(data, 1)):
        return None
    return (0, 0, 0, 0), payload


def _jsonstr_decode(payload: bytes, params, body_len: int) -> bytes:
    ngroups, pos = get_varint(payload, 0)
    headers = []
    for _ in range(ngroups):
        placeholder = payload[pos]
        pos += 1
        ctx_len, pos = get_varint(payload, pos)
        pos += ctx_len
        ndict, pos = get_varint(payload, pos)
        dictionary = []
        for _i in range(ndict):
            tok_len, pos = get_varint(payload, pos)
            dictionary.append(payload[pos:pos + tok_len])
            pos += tok_len
        count, pos = get_varint(payload, pos)
        width = payload[pos]
        pos += 1
        headers.append((placeholder, dictionary, count, width))
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]
    pos += skel_len
    values = {}
    for placeholder, dictionary, count, width in headers:
        if width == 1:
            codes = list(payload[pos:pos + count])
            pos += count
        else:
            arr = _array("H")
            arr.frombytes(payload[pos:pos + count * 2])
            if _sys.byteorder == "big":
                arr.byteswap()
            codes = list(arr)
            pos += count * 2
        values[placeholder] = iter([dictionary[c] for c in codes])
    pattern = re.compile(b"([" + re.escape(
        bytes(h[0] for h in headers)) + b"])")
    parts = pattern.split(skeleton)
    for i in range(1, len(parts), 2):
        parts[i] = next(values[parts[i][0]])
    out = b"".join(parts)
    if len(out) != body_len:
        raise ValueError(
            f"chaînes JSON : longueur {len(out)} != {body_len}")
    return out



def _jsonboth_encode_payload(data: bytes,
                             allow_bool: bool = True):
    """Payload JSON chaînes+nombres ou None (v3.4).

    Un seul squelette : valeurs chaînes énumérées par
    contexte de clé (dictionnaire + codes, v3.3) et
    nombres canoniques par (contexte, décimales) en
    plans ALP/delta (v2.0), placeholders distincts.
    Exige au moins un groupe chaîne qualifié (sinon la
    voie nombres v2.0 suffit) et une part numérique
    >= 5 % (sinon v3.3 suffit)."""
    str_groups = {}
    num_groups = {}
    entries = []  # (début, fin, type, clé, jeton/valeur)
    string_spans = []
    gaps, prev_end = [], 0
    numeric = 0
    for m in _JSON_TOKEN.finditer(data):
        start, end = m.span()
        gaps.append(data[prev_end:start])
        prev_end = end
        if data[start] == 34:
            string_spans.append((start, end))
            j = end
            while j < len(data) and data[j] in b" \t\r\n":
                j += 1
            if j < len(data) and data[j] == 58:
                continue  # clé
            ctx = _json_context(data[max(0, start - 64):start])
            if not ctx.endswith(b":"):
                ctx = b"[]"
            tok = data[start:end]
            entries.append((start, end, 0, ctx, tok))
            str_groups.setdefault(ctx, []).append(tok)
            continue
        tok = m.group(1)
        if tok is None:
            continue
        dot = tok.find(b".")
        neg = tok[0] == 45
        e = len(tok) - dot - 1 if dot >= 0 else 0
        int_digits = (dot if dot >= 0 else len(tok)) - (1 if neg else 0)
        if e > 12 or int_digits > 15 or int_digits + e > 18:
            continue
        value = int(tok.replace(b".", b"")) if dot >= 0 else int(tok)
        if neg and value == 0:
            continue
        ctx = _json_context(data[max(0, start - 64):start])
        entries.append((start, end, 1, (ctx, e), value))
        num_groups.setdefault((ctx, e), []).append(value)
        numeric += len(tok)
    gaps.append(data[prev_end:])
    if b"".join(gaps).translate(None, _JSON_GAP_OK):
        return None
    if allow_bool:
        for start, end, ctx, tok in _json_literal_entries(
                data, string_spans):
            entries.append((start, end, 0, ctx, tok))
            str_groups.setdefault(ctx, []).append(tok)
        entries.sort()
    str_qual = [ctx for ctx, values in str_groups.items()
                if len(values) >= 32
                and len(set(values)) <= 512
                and len(set(values)) <= len(values) * 0.5]
    if not str_qual or numeric < 0.05 * len(data):
        return None
    str_qual.sort(key=lambda c: -len(str_groups[c]))
    num_qual = [key for key, values in num_groups.items()
                if len(values) >= 16]
    num_qual.sort(key=lambda k: -len(num_groups[k]))
    # Au plus 24 placeholders : chaînes d'abord, puis
    # nombres les plus fréquents.
    str_qual = str_qual[:24]
    num_qual = num_qual[:24 - len(str_qual)]
    if not num_qual:
        return None
    str_allowed, num_allowed = set(str_qual), set(num_qual)
    selected = [e for e in entries
                if (e[2] == 0 and e[3] in str_allowed)
                or (e[2] == 1 and e[3] in num_allowed)]
    share = sum(e[1] - e[0] for e in selected)
    if len(selected) < 100 or share < 0.20 * len(data):
        return None
    placeholders = {}
    for i, ctx in enumerate(str_qual):
        placeholders[(0, ctx)] = _TYPED_PLACEHOLDERS[i]
    for i, key in enumerate(num_qual):
        placeholders[(1, key)] = _TYPED_PLACEHOLDERS[
            len(str_qual) + i]
    dictionaries, code_of = {}, {}
    for ctx in str_qual:
        seen = {}
        for tok in str_groups[ctx]:
            if tok not in seen:
                seen[tok] = len(seen)
        dictionaries[ctx] = sorted(seen, key=seen.get)
        code_of[ctx] = {tok: i for i, tok in
                        enumerate(dictionaries[ctx])}
    parts, last = [], 0
    str_codes = {ctx: [] for ctx in str_qual}
    for start, end, kind, key, value in selected:
        parts.append(data[last:start])
        parts.append(bytes([placeholders[(kind, key)]]))
        if kind == 0:
            str_codes[key].append(code_of[key][value])
        last = end
    parts.append(data[last:])
    skeleton = b"".join(parts)
    payload = bytearray()
    put_varint(payload, len(str_qual))
    streams = []
    for ctx in str_qual:
        dictionary = dictionaries[ctx]
        width = 1 if len(dictionary) <= 256 else 2
        payload.append(placeholders[(0, ctx)])
        put_varint(payload, len(dictionary))
        for tok in dictionary:
            put_varint(payload, len(tok))
            payload += tok
        put_varint(payload, len(str_codes[ctx]))
        payload.append(width)
        if width == 1:
            streams.append(bytes(str_codes[ctx]))
        else:
            arr = _array("H", str_codes[ctx])
            if _sys.byteorder == "big":
                arr.byteswap()
            streams.append(arr.tobytes())
    put_varint(payload, len(num_qual))
    for key in num_qual:
        ctx, e = key
        ints = num_groups[key]
        wa = _csv_signed_width(min(ints), max(ints))
        step = max(1, len(ints) // 8192)
        bits_a = _alp_plane_bits(ints[::step], wa, True)
        zz, prev = [], 0
        for iv in ints:
            d = iv - prev
            prev = iv
            zz.append(d * 2 if d >= 0 else -d * 2 - 1)
        wc = _csv_unsigned_width(max(zz) if zz else 0)
        bits_c = _alp_plane_bits(zz[::step], wc, False)
        if bits_c < bits_a:
            stream, width, submode = zz, wc, 1
        else:
            stream, width, submode = ints, wa, 0
        payload.append(placeholders[(1, key)])
        payload.append(e)
        payload.append(width)
        payload.append(submode)
        put_varint(payload, len(ints))
        code = (_ALP_UNSIGNED if submode else _ALP_SIGNED)[width]
        arr = _array(code, stream)
        if _sys.byteorder == "big":
            arr.byteswap()
        streams.append(_planar(arr.tobytes(), width))
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream in streams:
        payload += stream
    return bytes(payload)


def _jsonboth_detect_encode(data: bytes,
                            allow_bool: bool = True):
    n = len(data)
    if n < 4096:
        return None
    head = data.lstrip(b" \t\r\n")
    if head.startswith(b"\xef\xbb\xbf"):
        head = head[3:].lstrip(b" \t\r\n")
    if not head or head[0] not in (123, 91):
        return None
    if len(data.translate(None, _TYPED_FORBIDDEN)) != n:
        return None
    # Porte échantillon : sans groupe chaîne énuméré dans
    # les 16 premiers Kio, ne pas payer le scan complet
    # (texte libre mesuré 220 contre 113 ms sans porte).
    sample = data[:16384]
    seen = {}
    for m in _JSON_TOKEN.finditer(sample):
        start, end = m.span()
        if sample[start] != 34:
            continue
        j = end
        while j < len(sample) and sample[j] in b" \t\r\n":
            j += 1
        if j < len(sample) and sample[j] == 58:
            continue
        ctx = _json_context(sample[max(0, start - 64):start])
        if not ctx.endswith(b":"):
            ctx = b"[]"
        seen.setdefault(ctx, []).append(sample[start:end])
    if allow_bool:
        spans = [(m.start(), m.end())
                 for m in _JSON_TOKEN.finditer(sample)
                 if sample[m.start()] == 34]
        for _s, _e, ctx, tok in _json_literal_entries(
                sample, spans):
            seen.setdefault(ctx, []).append(tok)
    if not any(len(v) >= 8 and len(set(v)) <= len(v) * 0.5
               for v in seen.values()):
        return None
    payload = _jsonboth_encode_payload(data, allow_bool)
    if payload is None:
        return None
    if len(zlib.compress(payload, 1)) > \
            0.95 * len(zlib.compress(data, 1)):
        return None
    return (0, 0, 0, 0), payload


def _jsonboth_decode(payload: bytes, params, body_len: int) -> bytes:
    nstr, pos = get_varint(payload, 0)
    headers = []
    for _ in range(nstr):
        placeholder = payload[pos]
        pos += 1
        ndict, pos = get_varint(payload, pos)
        dictionary = []
        for _i in range(ndict):
            tok_len, pos = get_varint(payload, pos)
            dictionary.append(payload[pos:pos + tok_len])
            pos += tok_len
        count, pos = get_varint(payload, pos)
        width = payload[pos]
        pos += 1
        headers.append((placeholder, dictionary, count, width, None))
    nnum, pos = get_varint(payload, pos)
    for _ in range(nnum):
        placeholder, e, width, submode = payload[pos:pos + 4]
        pos += 4
        count, pos = get_varint(payload, pos)
        headers.append((placeholder, None, count, width,
                        (e, submode)))
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]
    pos += skel_len
    values = {}
    for placeholder, dictionary, count, width, num in headers:
        if num is None:
            if width == 1:
                codes = list(payload[pos:pos + count])
                pos += count
            else:
                arr = _array("H")
                arr.frombytes(payload[pos:pos + count * 2])
                if _sys.byteorder == "big":
                    arr.byteswap()
                codes = list(arr)
                pos += count * 2
            values[placeholder] = iter(
                [dictionary[c] for c in codes])
        else:
            e, submode = num
            stream = payload[pos:pos + count * width]
            pos += count * width
            arr = _array((_ALP_UNSIGNED if submode
                          else _ALP_SIGNED)[width])
            arr.frombytes(_unplanar(stream, width, count * width))
            if _sys.byteorder == "big":
                arr.byteswap()
            values[placeholder] = iter(
                _json_format_ints(list(arr), e, submode))
    pattern = re.compile(b"([" + re.escape(
        bytes(h[0] for h in headers)) + b"])")
    parts = pattern.split(skeleton)
    for i in range(1, len(parts), 2):
        parts[i] = next(values[parts[i][0]])
    out = b"".join(parts)
    if len(out) != body_len:
        raise ValueError(
            f"JSON chaînes+nombres : longueur {len(out)}"
            f" != {body_len}")
    return out



_CSV_NUM_RE = re.compile(rb"^-?(?:0|[1-9]\d*)(?:\.(\d+))?$")


def _csvboth_encode_payload(data: bytes,
                            allow_pipe: bool = True):
    """Payload CSV colonnaire ou None (v3.5).

    CSV simple (sans guillemets, rejet si '"' présent) :
    délimiteur , ; ou tabulation, nombre de champs
    constant sur >= 90 % des lignes. Colonnes chaînes
    énumérées -> dictionnaire + codes ; colonnes
    numériques décimales (décimales uniformes) -> plans
    ALP/delta ; autres champs littéraux dans le
    squelette (délimiteurs et fins de ligne inclus).
    Exige au moins une colonne chaîne énumérée."""
    if b'"' in data:
        return None
    lines = data.split(b"\n")
    trailing = lines[-1] == b""
    if trailing:
        lines = lines[:-1]
    if len(lines) < 101:
        return None
    if any(line.endswith(b"\r") for line in lines):
        return None
    best = None
    delims = (b",", b";", b"\t", b"|") if allow_pipe \
        else (b",", b";", b"\t")
    for delim in delims:
        counts = [line.count(delim) for line in lines[1:]]
        if not counts:
            continue
        mode = max(set(counts), key=counts.count)
        frac = counts.count(mode) / len(counts)
        if mode >= 1 and frac >= 0.90:
            if best is None or frac > best[0]:
                best = (frac, delim, mode + 1)
    if best is None:
        return None
    _frac, delim, ncols = best
    rows = []
    for line in lines:
        fields = line.split(delim)
        rows.append(fields if len(fields) == ncols else None)
    # Colonnes analysées sur les lignes conformes hors
    # première ligne (en-tête possible, toujours littéral).
    body_rows = [r for r in rows[1:] if r is not None]
    if len(body_rows) < 100:
        return None
    col_kind = []
    for c in range(ncols):
        values = [r[c].strip(b" ") if allow_pipe else r[c]
                  for r in body_rows]
        parsed = []
        es = set()
        for v in values:
            m = _CSV_NUM_RE.match(v)
            if m and len(v) <= 18:
                e = len(m.group(1)) if m.group(1) else 0
                iv = int(v.replace(b".", b""))
                if not (iv == 0 and v.startswith(b"-")):
                    parsed.append(iv)
                    es.add(e)
                    continue
            parsed.append(None)
        n_parsed = sum(1 for x in parsed if x is not None)
        if n_parsed >= 0.9 * len(values) and len(es) == 1:
            col_kind.append(("num", es.pop(), parsed))
            continue
        distinct = len(set(values))
        avg_len = sum(len(v) for v in values) / len(values)
        if (distinct <= 512 and distinct <= len(values) * 0.5
                and avg_len >= 3):
            col_kind.append(("str", None, values))
            continue
        col_kind.append((None, None, None))
    if not any(k[0] == "str" for k in col_kind):
        return None
    captured = [c for c, k in enumerate(col_kind) if k[0]]
    if len(captured) > 24:
        captured = captured[:24]
    share = 0
    for c in captured:
        share += sum(len(r[c].strip(b" ")) for r in body_rows)
    if share < 0.20 * len(data):
        return None
    placeholders = {c: _TYPED_PLACEHOLDERS[i]
                    for i, c in enumerate(captured)}
    dictionaries, code_of, str_codes = {}, {}, {}
    for c in captured:
        if col_kind[c][0] != "str":
            continue
        seen = {}
        for v in col_kind[c][2]:
            if v not in seen:
                seen[v] = len(seen)
        dictionaries[c] = sorted(seen, key=seen.get)
        code_of[c] = {v: i for i, v in enumerate(dictionaries[c])}
        str_codes[c] = []
    # Squelette : première ligne littérale, puis chaque
    # ligne conforme avec placeholders, lignes non
    # conformes littérales.
    parts = [lines[0], b"\n"]
    row_index = 0  # index dans body_rows
    for li in range(1, len(lines)):
        fields = rows[li]
        if fields is None:
            parts.append(lines[li])
        else:
            for c in range(ncols):
                if c:
                    parts.append(delim)
                if c in placeholders and not (
                        col_kind[c][0] == "num"
                        and col_kind[c][2][row_index] is None):
                    field = fields[c]
                    if allow_pipe:
                        core = field.strip(b" ")
                        lead = field[:len(field)
                                     - len(field.lstrip(b" "))]
                        trail = field[len(lead) + len(core):]
                        parts.append(lead)
                        parts.append(bytes([placeholders[c]]))
                        parts.append(trail)
                    else:
                        core = field
                        parts.append(bytes([placeholders[c]]))
                    if col_kind[c][0] == "str":
                        str_codes[c].append(code_of[c][core])
                else:
                    parts.append(fields[c])
            row_index += 1
        if li < len(lines) - 1 or trailing:
            parts.append(b"\n")
    skeleton = b"".join(parts)
    payload = bytearray()
    put_varint(payload, len(captured))
    streams = []
    for c in captured:
        kind, e, values = col_kind[c]
        payload.append(placeholders[c])
        if kind == "str":
            payload.append(0)
            dictionary = dictionaries[c]
            width = 1 if len(dictionary) <= 256 else 2
            put_varint(payload, len(dictionary))
            for tok in dictionary:
                put_varint(payload, len(tok))
                payload += tok
            put_varint(payload, len(str_codes[c]))
            payload.append(width)
            if width == 1:
                streams.append(bytes(str_codes[c]))
            else:
                arr = _array("H", str_codes[c])
                if _sys.byteorder == "big":
                    arr.byteswap()
                streams.append(arr.tobytes())
        else:
            ints = [v for v in values if v is not None]
            wa = _csv_signed_width(min(ints), max(ints))
            step = max(1, len(ints) // 8192)
            bits_a = _alp_plane_bits(ints[::step], wa, True)
            zz, prev = [], 0
            for iv in ints:
                d = iv - prev
                prev = iv
                zz.append(d * 2 if d >= 0 else -d * 2 - 1)
            wc = _csv_unsigned_width(max(zz) if zz else 0)
            bits_c = _alp_plane_bits(zz[::step], wc, False)
            if bits_c < bits_a:
                stream, width, submode = zz, wc, 1
            else:
                stream, width, submode = ints, wa, 0
            payload.append(1)
            payload.append(e)
            payload.append(width)
            payload.append(submode)
            put_varint(payload, len(ints))
            code = (_ALP_UNSIGNED if submode
                    else _ALP_SIGNED)[width]
            arr = _array(code, stream)
            if _sys.byteorder == "big":
                arr.byteswap()
            streams.append(_planar(arr.tobytes(), width))
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream in streams:
        payload += stream
    return bytes(payload)


def _csvboth_detect_encode(data: bytes,
                           allow_pipe: bool = True):
    n = len(data)
    if n < 4096:
        return None
    if len(data.translate(None, _TYPED_FORBIDDEN)) != n:
        return None
    # Porte échantillon : délimiteur constant dans la tête.
    head_lines = data[:16384].split(b"\n")[1:60]
    if len(head_lines) < 20:
        return None
    ok = False
    delims = (b",", b";", b"\t", b"|") if allow_pipe \
        else (b",", b";", b"\t")
    for delim in delims:
        counts = [line.count(delim) for line in head_lines]
        mode = max(set(counts), key=counts.count)
        if mode >= 1 and counts.count(mode) >= 0.9 * len(counts):
            ok = True
    if not ok:
        return None
    payload = _csvboth_encode_payload(data, allow_pipe)
    if payload is None:
        return None
    if len(zlib.compress(payload, 1)) > \
            0.95 * len(zlib.compress(data, 1)):
        return None
    return (0, 0, 0, 0), payload


def _csvboth_decode(payload: bytes, params, body_len: int) -> bytes:
    ngroups, pos = get_varint(payload, 0)
    headers = []
    for _ in range(ngroups):
        placeholder = payload[pos]
        kind = payload[pos + 1]
        pos += 2
        if kind == 0:
            ndict, pos = get_varint(payload, pos)
            dictionary = []
            for _i in range(ndict):
                tok_len, pos = get_varint(payload, pos)
                dictionary.append(payload[pos:pos + tok_len])
                pos += tok_len
            count, pos = get_varint(payload, pos)
            width = payload[pos]
            pos += 1
            headers.append((placeholder, dictionary, count,
                            width, None))
        else:
            e, width, submode = payload[pos:pos + 3]
            pos += 3
            count, pos = get_varint(payload, pos)
            headers.append((placeholder, None, count, width,
                            (e, submode)))
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]
    pos += skel_len
    values = {}
    for placeholder, dictionary, count, width, num in headers:
        if num is None:
            if width == 1:
                codes = list(payload[pos:pos + count])
                pos += count
            else:
                arr = _array("H")
                arr.frombytes(payload[pos:pos + count * 2])
                if _sys.byteorder == "big":
                    arr.byteswap()
                codes = list(arr)
                pos += count * 2
            values[placeholder] = iter(
                [dictionary[c] for c in codes])
        else:
            e, submode = num
            stream = payload[pos:pos + count * width]
            pos += count * width
            arr = _array((_ALP_UNSIGNED if submode
                          else _ALP_SIGNED)[width])
            arr.frombytes(_unplanar(stream, width, count * width))
            if _sys.byteorder == "big":
                arr.byteswap()
            values[placeholder] = iter(
                _json_format_ints(list(arr), e, submode))
    pattern = re.compile(b"([" + re.escape(
        bytes(h[0] for h in headers)) + b"])")
    parts = pattern.split(skeleton)
    for i in range(1, len(parts), 2):
        parts[i] = next(values[parts[i][0]])
    out = b"".join(parts)
    if len(out) != body_len:
        raise ValueError(
            f"CSV colonnaire : longueur {len(out)}"
            f" != {body_len}")
    return out



_KV_RE = re.compile(
    rb"([A-Za-z_][A-Za-z0-9_.\-]{0,31})="
    rb"(\"[^\"]*\"|[^\s,;<>\"']+)")
_KV_SPACE_RE = re.compile(
    rb"([A-Za-z_][A-Za-z0-9_.\-]{0,31})[ \t]*=[ \t]*"
    rb"(\"[^\"]*\"|[^\s,;<>\"']+)")


def _kvboth_encode_payload(data: bytes,
                           allow_spaces: bool = True):
    """Payload clé=valeur ou None (v3.6).

    Jetons key=value / key="value" regroupés par clé :
    valeurs énumérées en dictionnaire+codes, valeurs
    numériques canoniques (décimales uniformes par clé)
    en plans ALP/delta, squelette littéral. Au moins
    deux clés qualifiées, part capturée >= 20 %."""
    groups = {}
    entries = []
    pattern = _KV_SPACE_RE if allow_spaces else _KV_RE
    for m in pattern.finditer(data):
        key, tok = m.group(1), m.group(2)
        entries.append((m.start(2), m.end(2), key, tok))
        groups.setdefault(key, []).append(tok)
    if len(entries) < 100:
        return None
    qualifying = {}
    for key, values in groups.items():
        if len(values) < 32:
            continue
        parsed, es = [], set()
        for v in values:
            mm = _CSV_NUM_RE.match(v)
            if mm and len(v) <= 18:
                e = len(mm.group(1)) if mm.group(1) else 0
                iv = int(v.replace(b".", b""))
                if not (iv == 0 and v.startswith(b"-")):
                    parsed.append(iv)
                    es.add(e)
                    continue
            parsed.append(None)
        n_parsed = sum(1 for x in parsed if x is not None)
        if n_parsed >= 0.9 * len(values) and len(es) == 1:
            qualifying[key] = ("num", es.pop(), parsed)
            continue
        distinct = len(set(values))
        if distinct <= 512 and distinct <= len(values) * 0.5:
            qualifying[key] = ("str", None, values)
    if len(qualifying) < 2:
        return None
    keys = sorted(qualifying,
                  key=lambda k: -len(groups[k]))[:24]
    allowed = set(keys)
    selected = []
    # Index d'occurrence par clé pour les flux numériques
    # à exceptions littérales.
    occurrence = {k: 0 for k in keys}
    share = 0
    for start, end, key, tok in entries:
        if key not in allowed:
            continue
        kind, _e, values = qualifying[key]
        idx = occurrence[key]
        occurrence[key] += 1
        if kind == "num" and values[idx] is None:
            continue
        selected.append((start, end, key, tok))
        share += end - start
    if len(selected) < 100 or share < 0.20 * len(data):
        return None
    placeholders = {k: _TYPED_PLACEHOLDERS[i]
                    for i, k in enumerate(keys)}
    dictionaries, code_of, str_codes = {}, {}, {}
    for k in keys:
        if qualifying[k][0] != "str":
            continue
        seen = {}
        for v in qualifying[k][2]:
            if v not in seen:
                seen[v] = len(seen)
        dictionaries[k] = sorted(seen, key=seen.get)
        code_of[k] = {v: i for i, v in enumerate(dictionaries[k])}
        str_codes[k] = []
    parts, last = [], 0
    for start, end, key, tok in selected:
        parts.append(data[last:start])
        parts.append(bytes([placeholders[key]]))
        if qualifying[key][0] == "str":
            str_codes[key].append(code_of[key][tok])
        last = end
    parts.append(data[last:])
    skeleton = b"".join(parts)
    payload = bytearray()
    put_varint(payload, len(keys))
    streams = []
    for k in keys:
        kind, e, values = qualifying[k]
        payload.append(placeholders[k])
        if kind == "str":
            payload.append(0)
            dictionary = dictionaries[k]
            width = 1 if len(dictionary) <= 256 else 2
            put_varint(payload, len(dictionary))
            for tok in dictionary:
                put_varint(payload, len(tok))
                payload += tok
            put_varint(payload, len(str_codes[k]))
            payload.append(width)
            if width == 1:
                streams.append(bytes(str_codes[k]))
            else:
                arr = _array("H", str_codes[k])
                if _sys.byteorder == "big":
                    arr.byteswap()
                streams.append(arr.tobytes())
        else:
            ints = [v for v in values if v is not None]
            wa = _csv_signed_width(min(ints), max(ints))
            step = max(1, len(ints) // 8192)
            bits_a = _alp_plane_bits(ints[::step], wa, True)
            zz, prev = [], 0
            for iv in ints:
                d = iv - prev
                prev = iv
                zz.append(d * 2 if d >= 0 else -d * 2 - 1)
            wc = _csv_unsigned_width(max(zz) if zz else 0)
            bits_c = _alp_plane_bits(zz[::step], wc, False)
            if bits_c < bits_a:
                stream, width, submode = zz, wc, 1
            else:
                stream, width, submode = ints, wa, 0
            payload.append(1)
            payload.append(e)
            payload.append(width)
            payload.append(submode)
            put_varint(payload, len(ints))
            code = (_ALP_UNSIGNED if submode
                    else _ALP_SIGNED)[width]
            arr = _array(code, stream)
            if _sys.byteorder == "big":
                arr.byteswap()
            streams.append(_planar(arr.tobytes(), width))
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream in streams:
        payload += stream
    return bytes(payload)


def _kvboth_detect_encode(data: bytes,
                          allow_spaces: bool = True):
    n = len(data)
    if n < 4096:
        return None
    if len(data.translate(None, _TYPED_FORBIDDEN)) != n:
        return None
    # Porte échantillon : au moins 20 jetons clé=valeur
    # dans les 16 premiers Kio.
    pattern = _KV_SPACE_RE if allow_spaces else _KV_RE
    sample_groups = {}
    for key, tok in pattern.findall(data[:16384]):
        sample_groups.setdefault(key, []).append(tok)
    if sum(len(v) for v in sample_groups.values()) < 20:
        return None
    # Porte qualification échantillon : au moins deux
    # clés énumérées/numériques dans la tête, sinon ne
    # pas payer le scan complet (code Python mesuré
    # 79 contre 28 ms avec les espaces TOML v3.9).
    qualified = 0
    for values in sample_groups.values():
        if len(values) < 8:
            continue
        if len(set(values)) <= len(values) * 0.5:
            qualified += 1
            continue
        numeric = sum(1 for v in values
                      if _CSV_NUM_RE.match(v))
        if numeric >= 0.9 * len(values):
            qualified += 1
    if qualified < 2:
        return None
    payload = _kvboth_encode_payload(data, allow_spaces)
    if payload is None:
        return None
    if len(zlib.compress(payload, 1)) > \
            0.95 * len(zlib.compress(data, 1)):
        return None
    return (0, 0, 0, 0), payload


def _kvboth_decode(payload: bytes, params, body_len: int) -> bytes:
    return _csvboth_decode(payload, params, body_len)



_YAML_RE = re.compile(
    rb"(?m)^[ \t]*-?[ \t]*([A-Za-z_][A-Za-z0-9_\-]{0,31}):"
    rb" ([^\n]{1,80})$")
_XML_RE = re.compile(
    rb"<([A-Za-z_][A-Za-z0-9_\-]{0,31})>([^<]{1,80})</\1>")


def _ctxval_encode_payload(data: bytes):
    """Payload valeurs par contexte ou None (v3.7).

    Valeurs YAML `clé: valeur` (fin de ligne) et XML
    `<tag>valeur</tag>` regroupées par clé/tag :
    énumérées en dictionnaire+codes, numériques en
    plans ALP/delta, squelette littéral. Au moins deux
    groupes qualifiés, part capturée >= 20 %."""
    groups = {}
    entries = []
    for m in _YAML_RE.finditer(data):
        key = b"y:" + m.group(1)
        tok = m.group(2)
        if tok.endswith(b"\r"):
            continue
        entries.append((m.start(2), m.end(2), key, tok))
        groups.setdefault(key, []).append(tok)
    for m in _XML_RE.finditer(data):
        key = b"x:" + m.group(1)
        tok = m.group(2)
        entries.append((m.start(2), m.end(2), key, tok))
        groups.setdefault(key, []).append(tok)
    if len(entries) < 100:
        return None
    entries.sort()
    # Chevauchements possibles (YAML dans XML etc.) :
    # garder une suite non chevauchante.
    clean, last_end = [], -1
    for entry in entries:
        if entry[0] >= last_end:
            clean.append(entry)
            last_end = entry[1]
    entries = clean
    groups = {}
    for _s, _e, key, tok in entries:
        groups.setdefault(key, []).append(tok)
    qualifying = {}
    for key, values in groups.items():
        if len(values) < 32:
            continue
        parsed, es = [], set()
        for v in values:
            mm = _CSV_NUM_RE.match(v)
            if mm and len(v) <= 18:
                e = len(mm.group(1)) if mm.group(1) else 0
                iv = int(v.replace(b".", b""))
                if not (iv == 0 and v.startswith(b"-")):
                    parsed.append(iv)
                    es.add(e)
                    continue
            parsed.append(None)
        n_parsed = sum(1 for x in parsed if x is not None)
        if n_parsed >= 0.9 * len(values) and len(es) == 1:
            qualifying[key] = ("num", es.pop(), parsed)
            continue
        distinct = len(set(values))
        if distinct <= 512 and distinct <= len(values) * 0.5:
            qualifying[key] = ("str", None, values)
    if len(qualifying) < 2:
        return None
    keys = sorted(qualifying,
                  key=lambda k: -len(groups[k]))[:24]
    allowed = set(keys)
    selected = []
    occurrence = {k: 0 for k in keys}
    share = 0
    for start, end, key, tok in entries:
        if key not in allowed:
            continue
        kind, _e, values = qualifying[key]
        idx = occurrence[key]
        occurrence[key] += 1
        if kind == "num" and values[idx] is None:
            continue
        selected.append((start, end, key, tok))
        share += end - start
    if len(selected) < 100 or share < 0.20 * len(data):
        return None
    placeholders = {k: _TYPED_PLACEHOLDERS[i]
                    for i, k in enumerate(keys)}
    dictionaries, code_of, str_codes = {}, {}, {}
    for k in keys:
        if qualifying[k][0] != "str":
            continue
        seen = {}
        for v in qualifying[k][2]:
            if v not in seen:
                seen[v] = len(seen)
        dictionaries[k] = sorted(seen, key=seen.get)
        code_of[k] = {v: i for i, v in enumerate(dictionaries[k])}
        str_codes[k] = []
    parts, last = [], 0
    for start, end, key, tok in selected:
        parts.append(data[last:start])
        parts.append(bytes([placeholders[key]]))
        if qualifying[key][0] == "str":
            str_codes[key].append(code_of[key][tok])
        last = end
    parts.append(data[last:])
    skeleton = b"".join(parts)
    payload = bytearray()
    put_varint(payload, len(keys))
    streams = []
    for k in keys:
        kind, e, values = qualifying[k]
        payload.append(placeholders[k])
        if kind == "str":
            payload.append(0)
            dictionary = dictionaries[k]
            width = 1 if len(dictionary) <= 256 else 2
            put_varint(payload, len(dictionary))
            for tok in dictionary:
                put_varint(payload, len(tok))
                payload += tok
            put_varint(payload, len(str_codes[k]))
            payload.append(width)
            if width == 1:
                streams.append(bytes(str_codes[k]))
            else:
                arr = _array("H", str_codes[k])
                if _sys.byteorder == "big":
                    arr.byteswap()
                streams.append(arr.tobytes())
        else:
            ints = [v for v in values if v is not None]
            wa = _csv_signed_width(min(ints), max(ints))
            step = max(1, len(ints) // 8192)
            bits_a = _alp_plane_bits(ints[::step], wa, True)
            zz, prev = [], 0
            for iv in ints:
                d = iv - prev
                prev = iv
                zz.append(d * 2 if d >= 0 else -d * 2 - 1)
            wc = _csv_unsigned_width(max(zz) if zz else 0)
            bits_c = _alp_plane_bits(zz[::step], wc, False)
            if bits_c < bits_a:
                stream, width, submode = zz, wc, 1
            else:
                stream, width, submode = ints, wa, 0
            payload.append(1)
            payload.append(e)
            payload.append(width)
            payload.append(submode)
            put_varint(payload, len(ints))
            code = (_ALP_UNSIGNED if submode
                    else _ALP_SIGNED)[width]
            arr = _array(code, stream)
            if _sys.byteorder == "big":
                arr.byteswap()
            streams.append(_planar(arr.tobytes(), width))
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream in streams:
        payload += stream
    return bytes(payload)


def _ctxval_detect_encode(data: bytes):
    n = len(data)
    if n < 4096:
        return None
    if len(data.translate(None, _TYPED_FORBIDDEN)) != n:
        return None
    head = data[:16384]
    if len(_YAML_RE.findall(head)) + \
            len(_XML_RE.findall(head)) < 20:
        return None
    payload = _ctxval_encode_payload(data)
    if payload is None:
        return None
    if len(zlib.compress(payload, 1)) > \
            0.95 * len(zlib.compress(data, 1)):
        return None
    return (0, 0, 0, 0), payload


def _ctxval_decode(payload: bytes, params, body_len: int) -> bytes:
    return _csvboth_decode(payload, params, body_len)


def _json_decode(payload: bytes, params, body_len: int) -> bytes:
    ngroups, pos = get_varint(payload, 0)
    headers = []
    for _ in range(ngroups):
        e, width, submode = payload[pos:pos + 3]
        pos += 3
        count, pos = get_varint(payload, pos)
        headers.append((e, width, submode, count))
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]
    pos += skel_len
    values = {}
    for e, width, submode, count in headers:
        stream = payload[pos:pos + count * width]
        pos += count * width
        arr = _array((_ALP_UNSIGNED if submode else _ALP_SIGNED)[width])
        arr.frombytes(_unplanar(stream, width, count * width))
        if _sys.byteorder == "big":
            arr.byteswap()
        ints = list(arr)
        if submode:
            out_ints, cur = [], 0
            for zz in ints:
                cur += (zz >> 1) ^ -(zz & 1)
                out_ints.append(cur)
            ints = out_ints
        formatted = []
        for iv in ints:
            sign = b"-" if iv < 0 else b""
            if e == 0:
                formatted.append(sign + str(abs(iv)).encode())
            else:
                digits = str(abs(iv)).rjust(e + 1, "0").encode()
                formatted.append(sign + digits[:-e] + b"." + digits[-e:])
        values[e] = iter(formatted)
    parts = _JSON_PLACEHOLDER_RE.split(skeleton)
    for i in range(1, len(parts), 2):
        parts[i] = next(values[_JSON_PLACEHOLDER_E[parts[i][0]]])
    out = b"".join(parts)
    if len(out) != body_len:
        raise ValueError(f"JSON décimal : longueur {len(out)} != {body_len}")
    return out



# --- v2.1 exposant flottant séparé (piste littérature 2025 :
# ZipNN / DFloat11 / AdaCode). Un tableau de poids BF16/FP16/FP32
# a une mantisse quasi aléatoire (entropie ~maximale : le
# reconnaisseur v1.5 le voyait comme binaire générique, taille
# zip) mais un exposant concentré (~2,6 bits mesurés dans la
# littérature, ~40 valeurs sur 256). Le gain est donc dans le
# champ exposant seul, et le LZ y nuit : Huffman seul sur
# l'exposant séparé. Ici : reconnaissance par entropie de
# l'exposant sur échantillon réparti (6 hypothèses format x
# boutisme, arithmétique par tables en C), une seule voie,
# transformée = exposant dans son propre flux (BF16 : signe+
# mantisse recombinés en 1 octet + octet exposant, façon
# DFloat11 ; FP16/FP32 : plans d'octets sans delta, l'exposant
# tombe dans son plan), noyau Huffman seul (codec 8) par règle.
# Garde-fou mesuré : Huffman de l'échantillon transformé
# (64 Kio répartis) <= 95 % du zlib-6 brut, sinon voie v2.0
# inchangée (entiers lisses et records, où zlib gagne déjà,
# sont rejetés par ce garde-fou). Ablation no_exp = v2.0
# exacte. Familles connues (ZipNN, DFloat11, plans d'octets,
# Huffman) ; nouveauté non démontrée. Limites : longueur
# multiple de la largeur exigée, pas de FP64/FP8, échantillon
# réparti (structure seulement locale ratée), format deviné
# par entropie (un faux positif reste sans perte, seul le
# garde-fou protège la taille).
_EXP_AND7F = bytes(b & 0x7F for b in range(256))
_EXP_AND80 = bytes(b & 0x80 for b in range(256))
_EXP_SHL1 = bytes((b & 0x7F) << 1 for b in range(256))
_EXP_SHR7 = bytes(b >> 7 for b in range(256))
_EXP_SHL7 = bytes((b & 1) << 7 for b in range(256))
_EXP_SHR1 = bytes((b >> 1) & 0x7F for b in range(256))
_EXP_FP16 = bytes((b >> 2) & 31 for b in range(256))
_EXP_WIDTH = {1: 2, 2: 2, 3: 4}  # 1=BF16, 2=FP16, 3=FP32


def _or_bytes(a: bytes, b: bytes) -> bytes:
    return (int.from_bytes(a, "little")
            | int.from_bytes(b, "little")).to_bytes(len(a), "little")


def _exp_reverse(body: bytes, width: int) -> bytes:
    """Inverse l'ordre des octets de chaque élément (BE <-> LE)."""
    planes = b"".join(body[i::width] for i in reversed(range(width)))
    return _unplanar(planes, width, len(body))


def _exp_encode(body: bytes, params) -> bytes:
    fmt, endian = params[0], params[1]
    width = _EXP_WIDTH[fmt]
    le = _exp_reverse(body, width) if endian else body
    if fmt == 1:  # BF16 : signe+mantisse (1 o) | exposant (1 o)
        lo, hi = le[0::2], le[1::2]
        sm = _or_bytes(lo.translate(_EXP_AND7F), hi.translate(_EXP_AND80))
        ex = _or_bytes(hi.translate(_EXP_SHL1), lo.translate(_EXP_SHR7))
        return sm + ex
    return _planar(le, width)  # FP16/FP32 : plans, exposant isolé


def _exp_decode(body: bytes, params, body_len: int) -> bytes:
    fmt, endian = params[0], params[1]
    width = _EXP_WIDTH[fmt]
    if fmt == 1:
        half = body_len // 2
        sm, ex = body[:half], body[half:body_len]
        lo = _or_bytes(sm.translate(_EXP_AND7F), ex.translate(_EXP_SHL7))
        hi = _or_bytes(sm.translate(_EXP_AND80), ex.translate(_EXP_SHR1))
        le = _unplanar(lo + hi, 2, body_len)
    else:
        le = _unplanar(body, width, body_len)
    return _exp_reverse(le, width) if endian else le


def _exp_exponents(le: bytes, fmt: int) -> bytes:
    if fmt == 1:
        return _or_bytes(le[1::2].translate(_EXP_SHL1),
                         le[0::2].translate(_EXP_SHR7))
    if fmt == 2:
        return le[1::2].translate(_EXP_FP16)
    return _or_bytes(le[3::4].translate(_EXP_SHL1),
                     le[2::4].translate(_EXP_SHR7))


def _exp_detect(body: bytes):
    """(fmt, endian, 0, 0) ou None. Échantillon réparti aligné,
    entropie d'exposant par hypothèse, garde-fou taille réelle
    sur échantillon (Huffman transformé contre zlib-6 brut)."""
    n = len(body)
    # Étage 1 léger (4 Kio répartis) : entropie d'exposant seule,
    # pour ne pas taxer les contrôles binaires (records/aléatoire
    # mesurés +2 a +7 ms avec 16 Kio x 6 hypothèses).
    if n <= 4096:
        sample = body[:n - (n % 4)]
    else:
        parts = []
        for i in range(4):
            off = int(i * (n - 1024) / 3) & ~3
            parts.append(body[off:off + 1024])
        sample = b"".join(parts)
    candidates = []  # (ratio estimé, fmt, endian)
    for fmt, width in _EXP_WIDTH.items():
        if n % width or len(sample) % width:
            continue
        for endian in (0, 1):
            le = _exp_reverse(sample, width) if endian else sample
            ex = _exp_exponents(le, fmt)
            ent = _entropy(ex)
            if ent > (3.4 if fmt == 2 else 3.6):
                continue
            if len(set(ex)) > 80:
                continue
            if fmt == 1:
                est = 8.0 + ent
            else:
                est = sum(_entropy(le[i::width]) for i in range(width))
            candidates.append((est / (8 * width), fmt, endian))
    # Ratio estimé très bas = structure déjà très compressible
    # (records, entiers lisses : zlib brut gagne, garde-fou
    # inutile) ; les poids mesurés sont a 0,62-0,79.
    candidates = [c for c in candidates if c[0] >= 0.55]
    if not candidates:
        return None
    candidates.sort()
    # L'estimation par entropie de plans sous-estime le coût
    # Huffman octet (BF16 pris pour FP32 mesuré : 136 620
    # contre 133 470) : départager au plus 3 hypothèses proches
    # par la taille Huffman réelle sur 64 Kio répartis. Sur
    # 16 Kio, le coût des tables Huffman par bloc masque le
    # gain (BF16 ratio 0,98 sur 16 Kio, 0,83 sur 32 Kio+).
    shortlist = [c for c in candidates
                 if c[0] <= candidates[0][0] + 0.08][:3]
    # 32 Kio suffisent en largeur 2 (ratio BF16 0,83 mesuré),
    # 64 Kio en FP32 (0,96 sur 32 Kio, 0,90 sur 64 Kio).
    guard = 65536 if any(fmt == 3 for _r, fmt, _e in shortlist) \
        else 32768
    if n > guard:
        w = guard // 4
        parts = []
        for i in range(4):
            off = int(i * (n - w) / 3) & ~3
            parts.append(body[off:off + w])
        sample = b"".join(parts)
    elif n > 16384:
        sample = body[:n - (n % 4)]
    scored = [(len(_codec_compress(
        8, _exp_encode(sample, (fmt, endian, 0, 0)))), fmt, endian)
        for _ratio, fmt, endian in shortlist]
    size, fmt, endian = min(scored)
    if size > 0.95 * len(zlib.compress(sample, 6)):
        return None
    return (fmt, endian, 0, 0)


# --- v2.2 tableau creux : bitmap packé + valeurs non nulles.
# Littérature : SpInfer (EuroSys 2025, bitmap 1 bit/élément +
# valeurs packées pour LLM élagués), Roaring/nulls BtrBlocks.
# Limite mesurée v2.1 : BF16 sparse 50 % 91 582 contre bz2-9
# 85 581 (l'exposant de chaque zéro est payé, la BWT exploite
# les zéros). Ici on reconnaît la largeur d'élément (2/4/8) à
# la fraction d'éléments exactement nuls sur échantillon
# réparti, on stocke un bitmap PACKÉ en bits (en octets 0/1,
# Huffman bute sur son plancher 1 bit/symbole, mesuré) et les
# seules valeurs non nulles (exposant séparé v2.1 si flottant
# reconnu, plans d'octets sinon), Huffman seul par règle.
# Garde-fou : taille de l'échantillon transformé <= zlib-6
# brut de l'échantillon, sinon voie v2.1 inchangée.
_SPARSE_FLAG = bytes(0 if i == 0 else 1 for i in range(256))
_SPARSE_UNPACK = [bytes((v >> j) & 1 for j in range(8))
                  for v in range(256)]


def _sparse_flags(body: bytes, width: int) -> bytes:
    """1 octet 0/1 par élément : 1 si l'élément est non nul."""
    orp = body[0::width]
    for i in range(1, width):
        plane = body[i::width]
        orp = (int.from_bytes(orp, "little")
               | int.from_bytes(plane, "little")).to_bytes(len(orp), "little")
    return orp.translate(_SPARSE_FLAG)


def _sparse_pack(flag: bytes) -> bytes:
    """Packe les drapeaux 0/1 en bits (gather SWAR par mot 64)."""
    from array import array as _array
    pad = -len(flag) % 8
    words = _array("Q")
    words.frombytes(flag + b"\x00" * pad)
    if _array("Q").itemsize != 8:  # pragma: no cover
        raise ValueError("mot 64 bits indisponible")
    import sys as _sys
    if _sys.byteorder != "little":
        words.byteswap()
    return bytes(((x & 0x0101010101010101) * 0x0102040810204080)
                 >> 56 & 0xFF for x in words)


def _sparse_encode(body: bytes, params) -> bytes:
    width, kind, endian = params[0], params[1], params[2]
    flag = _sparse_flags(body, width)
    idx = [i for i, f in enumerate(flag) if f]
    if kind == 1:  # BF16 : signe+mantisse | exposant, sur non-nuls
        lo = body[1::2] if endian else body[0::2]
        hi = body[0::2] if endian else body[1::2]
        lo = bytes(lo[i] for i in idx)
        hi = bytes(hi[i] for i in idx)
        sm = _or_bytes(lo.translate(_EXP_AND7F), hi.translate(_EXP_AND80))
        ex = _or_bytes(hi.translate(_EXP_SHL1), lo.translate(_EXP_SHR7))
        vals = sm + ex
    else:  # plans d'octets des non-nuls (FP16/FP32 = plans aussi)
        planes = [body[j::width] for j in range(width)]
        vals = b"".join(bytes(plane[i] for i in idx) for plane in planes)
    # Deux flux Huffman séparés : une seule table pour bitmap
    # (00/FF en blocs) + mantisses aléatoires + exposants
    # concentrés dégrade chaque flux (blocs creux mesurés).
    bitmap = _codec_compress(8, _sparse_pack(flag))
    out = bytearray()
    put_varint(out, len(bitmap))
    return bytes(out) + bitmap + _codec_compress(8, vals)


def _sparse_decode(body: bytes, params, body_len: int) -> bytes:
    width, kind, endian = params[0], params[1], params[2]
    n = body_len // width
    blen, pos = get_varint(body, 0)
    packed = _codec_decompress(8, body[pos:pos + blen])
    flag = b"".join(_SPARSE_UNPACK[b] for b in packed)[:n]
    vals = _codec_decompress(8, body[pos + blen:])
    nnz = sum(flag)
    if kind == 1:
        vals = _exp_decode(vals, (1, endian, 0, 0), nnz * width)
    else:
        vals = _unplanar(vals, width, nnz * width)
    out = bytearray(body_len)
    pos = 0
    for i, f in enumerate(flag):
        if f:
            out[i * width:(i + 1) * width] = vals[pos:pos + width]
            pos += width
    return bytes(out)


def _sparse_detect(body: bytes):
    """(width, kind, endian, 0) ou None. kind 0=plans bruts
    (FP16/FP32 compris : leur exposant séparé v2.1 EST les
    plans), 1=BF16 (signe+mantisse | exposant). Largeurs
    candidates : fraction nulle >= 25 % et à 0,05 du maximum
    (blocs creux : égalité 2/4/8, seule la vraie largeur
    gagne au score échantillon) ; départage par taille
    Huffman réelle de l'échantillon transformé."""
    n = len(body)
    if n > 32768:
        parts = []
        for i in range(4):
            off = int(i * (n - 8192) / 3) & ~7
            parts.append(body[off:off + 8192])
        sample = b"".join(parts)
    else:
        sample = body[:n - (n % 8)]
    fracs = {}
    for width in (2, 4, 8):
        if n % width:
            continue
        flag = _sparse_flags(sample, width)
        fracs[width] = 1.0 - sum(flag) / len(flag)
    if not fracs or max(fracs.values()) < 0.25:
        return None
    top = max(fracs.values())
    widths = [w for w, f in fracs.items()
              if f >= 0.25 and f >= top - 0.05]
    # Ambiguïté de largeur : les sous-éléments d'un élément nul
    # sont nuls, donc 2/4/8 peuvent égaler la fraction nulle
    # (FP32 creux : 2 et 4 à 50 % ; blocs BF16 : 2/4/8 à 50 %).
    # L'échantillon départage mal (scores quasi égaux, plein
    # fichier différent, mesuré). Règle : BF16 seulement si
    # l'entropie d'exposant interprétée BF16 est concentrée
    # (<= 3,6 bits, seuil v2.1 ; FP32/int64 lus en BF16 sont
    # au-dessus), sinon plus grande largeur candidate en plans.
    chosen = None
    if 2 in widths:
        ents = []
        for endian in (0, 1):
            le = _exp_reverse(sample, 2) if endian else sample
            ents.append((_entropy(_exp_exponents(le, 1)), endian))
        ent, endian = min(ents)
        if ent <= 3.6:
            chosen = (2, 1, endian)
    if chosen is None:
        chosen = (max(widths), 0, 0)
    width, kind, endian = chosen
    size = len(_sparse_encode(sample, (width, kind, endian, 0)))
    if size > len(zlib.compress(sample, 6)):
        return None
    return (width, kind, endian, 0)


# --- v2.3 flux latéraux typés pour logs (littérature CLP OSDI 2021,
# LogLite VLDB 2025, LogGrep/DeLog : séparer les variables typées du
# texte statique répété, chaque type compresse selon sa propre
# régularité). Version étroite et rapide, pas de minage de gabarits
# (coûteux, famille classique déjà couverte par le squelette LZ) :
# seuls trois types à format canonique strict sont reconnus par une
# regex en C — UUID (36 caractères hexadécimaux -> 16 octets en
# plans, les nibbles version/variante et les préfixes v1/v7 tombent
# dans leurs plans), horodatage ISO (YYYY-MM-DD[T ]HH:MM:SS[.f][tz]
# -> entier échelle 10^f en delta zigzag ou brut, groupe par format
# séparateur/fraction/fuseau), IPv4 canonique (-> 4 plans d'octets,
# le sous-réseau constant disparaît). Le reste du fichier est un
# squelette littéral octet pour octet où chaque jeton remplacé
# devient un placeholder d'un octet propre à son groupe (octets de
# contrôle interdits dans l'original, sinon repli). Exceptions
# littérales : UUID casse mixte, date invalide, seconde intercalaire,
# fraction > 6 chiffres, IPv4 à zéro de tête ou octet > 255, formats
# non ISO (Apache, syslog) — jamais de perte possible, le squelette
# garde tout ce qui n'est pas remplacé. Déclenchement : échantillon
# réparti 4 x 4 Kio (part de jetons >= 6 %), garde-fou sur une
# tranche contiguë de 32 Kio au tiers du fichier transformée puis
# compressée zlib-1 (<= 90 % de la tranche brute ; un échantillon
# réparti du payload surpondère les flux aléatoires UUID, mesuré
# ratio 1,09 contre 0,50 en tranche), puis plein fichier
# (>= 50 jetons, >= 8 % des octets, groupes >= 8 valeurs, au plus
# 24 groupes). Ablation no_typed = v2.2 exacte. Familles
# connues (variables typées CLP/LogLite, squelette + flux,
# plans/delta) ; nouveauté non démontrée. Limites assumées :
# échantillon réparti mais seuils sur part globale (logs dilués
# ratés), pas d'horodatage sans secondes ni fraction à virgule,
# pas d'IPv6, parse Python par jeton.
# v2.4 : identifiants hexadécimaux nus (littérature OpenTelemetry :
# traceId 32 caractères hex = 16 octets, spanId 16 = 8, l'hex
# double la taille ; CLP/LogLite variables typées). Longueurs
# canoniques seulement 16/24/32/40/64 (span, ObjectId, trace/MD5,
# SHA-1/git, SHA-256), casse uniforme minuscule ou majuscule,
# frontières strictes (pas de match au milieu d'un jeton plus
# long, pas de 0x), groupe par (casse, longueur) -> octets en
# plans. Casse mixte et autres longueurs restent littérales.
# Ablation no_hex = v2.3 exacte (ancienne regex).
# v2.5 : IPv6 canonique (RFC 5952 : minuscules, zéros de tête
# supprimés, plus longue suite de groupes nuls >= 2 remplacée
# par ::, première en cas d'égalité ; variante majuscule
# uniforme acceptée comme pour UUID/hex ; forme mappée
# ::ffff:a.b.c.d reconnue). Le préfixe constant (2001:db8:,
# fe80:, ::ffff:) tombe dans ses plans, l'identifiant
# d'interface aléatoire reste le plancher incompressible.
# Validation par reformatage canonique exact : toute autre
# écriture (zéros de tête, :: pour un seul groupe, suite non
# maximale, casse mixte, zone %eth0 laissée au squelette)
# reste littérale, jamais de perte. Ablation no_ipv6 = v2.4
# exacte (regex sans les groupes IPv6).
_TYPED_PLACEHOLDERS = (1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 14, 15, 16,
                       17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27,
                       28, 29, 30, 31)
_TYPED_FORBIDDEN = bytes(_TYPED_PLACEHOLDERS)
_TYPED_MONTHS = (b"Jan", b"Feb", b"Mar", b"Apr", b"May", b"Jun",
                 b"Jul", b"Aug", b"Sep", b"Oct", b"Nov", b"Dec")


def _typed_regex(allow_hex, allow_ipv6, allow_apache=True,
                 allow_mac=True, allow_jwt=True,
                 allow_date=True):
    parts = [
        rb"(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"
        rb"(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2}|[+-]\d{4})?)",
        rb"(?P<uuid>[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
        rb"[0-9a-f]{4}-[0-9a-f]{12})",
        rb"(?P<UUID>[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-"
        rb"[0-9A-F]{4}-[0-9A-F]{12})",
    ]
    if allow_date:
        # v4.3 : dates/heures seules (jetons structurés à
        # délimiteurs, LogFold ICSE 2026) : ISO, FR
        # JJ/MM/AAAA, HH:MM:SS(.frac). Après ts complet,
        # avant MAC/IPv6/IPv4 ; frontières / et : exclues
        # pour ne pas avaler un chemin ou un fragment.
        # Validation calendaire exacte, sinon littéral.
        parts += [
            rb"(?<!/)(?P<date>\d{4}-\d{2}-\d{2})(?!/)",
            rb"(?<!/)(?P<frdate>\d{2}/\d{2}/\d{4})(?!/)",
            rb"(?<!:)(?P<time>\d{2}:\d{2}:\d{2}"
            rb"(?:\.\d{1,6})?)(?!:)",
        ]
    if allow_jwt:
        # v3.0 : JWT compact eyJ... (en-tête JSON base64url
        # commence presque toujours par eyJ = '{"') ; les
        # trois segments sont décodés et validés canoniques
        # dans _typed_jwt_value, sinon littéral.
        parts.append(
            rb"(?P<jwt>eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"
            rb"\.[A-Za-z0-9_-]{16,})")
    if allow_mac:
        # v2.9 : MAC EUI-48, avant IPv6 (aa:bb:cc:dd:ee:ff
        # est aussi un candidat IPv6 invalide qui avalerait
        # le jeton). Casse uniforme, séparateur : ou -.
        parts += [
            rb"(?P<mac>[0-9a-f]{2}(?::[0-9a-f]{2}){5})",
            rb"(?P<MAC>[0-9A-F]{2}(?::[0-9A-F]{2}){5})",
            rb"(?P<macd>[0-9a-f]{2}(?:-[0-9a-f]{2}){5})",
            rb"(?P<MACD>[0-9A-F]{2}(?:-[0-9A-F]{2}){5})",
        ]
    if allow_ipv6:
        # Candidats larges, validés par reformatage canonique
        # exact dans _typed_ipv6_value ; un candidat invalide
        # reste littéral dans le squelette.
        parts += [
            rb"(?<![:0-9A-Za-z_.-])"
            rb"(?P<ip6>(?:[0-9a-f]{1,4}(?::[0-9a-f]{0,4}){2,7}"
            rb"|::[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,6}|::)"
            rb"(?::(?:\d{1,3}\.){3}\d{1,3})?)"
            rb"(?![:0-9A-Za-z_.-])",
            rb"(?<![:0-9A-Za-z_.-])"
            rb"(?P<IP6>(?:[0-9A-F]{1,4}(?::[0-9A-F]{0,4}){2,7}"
            rb"|::[0-9A-F]{1,4}(?::[0-9A-F]{1,4}){0,6}|::)"
            rb"(?::(?:\d{1,3}\.){3}\d{1,3})?)"
            rb"(?![:0-9A-Za-z_.-])",
        ]
    if allow_apache:
        # v2.8 : horodatages Apache CLF et syslog (mois
        # anglais, jour syslog paddé espace) ; validation
        # calendaire exacte dans _typed_token, sinon
        # littéral. Crochets Apache laissés au squelette.
        months = rb"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
        parts += [
            rb"(?P<apache>\d{2}/" + months +
            rb"/\d{4}:\d{2}:\d{2}:\d{2}(?: [+-]\d{4})?)",
            rb"(?P<syslog>" + months +
            rb" (?: \d|\d{2}) \d{2}:\d{2}:\d{2})",
        ]
    parts.append(rb"(?P<ip>(?:\d{1,3}\.){3}\d{1,3})")
    if allow_hex:
        parts += [
            rb"(?P<hex>[0-9a-f]{64}|[0-9a-f]{40}|[0-9a-f]{32}"
            rb"|[0-9a-f]{24}|[0-9a-f]{16})",
            rb"(?P<HEX>[0-9A-F]{64}|[0-9A-F]{40}|[0-9A-F]{32}"
            rb"|[0-9A-F]{24}|[0-9A-F]{16})",
        ]
    return re.compile(rb"(?<![0-9A-Za-z_.-])(?:"
                      + rb"|".join(parts)
                      + rb")(?![0-9A-Za-z_.-])")


_TYPED_REGEXES = {(h, i, a, m, j, d): _typed_regex(h, i, a, m, j, d)
                  for h in (False, True) for i in (False, True)
                  for a in (False, True) for m in (False, True)
                  for j in (False, True) for d in (False, True)}
_TYPED_RE = _TYPED_REGEXES[(False, False, False, False, False, False)]
_TYPED_RE_HEX = _TYPED_REGEXES[(True, False, False, False, False, False)]
_TYPED_RE_IPV6 = _TYPED_REGEXES[(False, True, False, False, False, False)]
_TYPED_RE_FULL = _TYPED_REGEXES[(True, True, True, True, True, True)]
_TYPED_DIM = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _days_from_civil(y, m, d):
    y -= 1 if m <= 2 else 0
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m - 3 if m > 2 else m + 9) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _civil_from_days(z):
    # v4.3 critique : era en division plancher Python ;
    # l'ajustement type C++ (z - 146096) décalait d'un
    # jour janvier/février de l'an 0000 (roundtrip cassé,
    # bug préexistant du ts v2.3). Valeurs encodées
    # inchangées, décodage corrigé.
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return y + (1 if m <= 2 else 0), m, d


def _typed_ts_value(tok: bytes):
    """(clé de groupe, entier échelle) ou None si date/heure
    invalide (reste littéral dans le squelette)."""
    y, mo, d = int(tok[0:4]), int(tok[5:7]), int(tok[8:10])
    hh, mm, ss = int(tok[11:13]), int(tok[14:16]), int(tok[17:19])
    if not (1 <= mo <= 12 and hh < 24 and mm < 60 and ss < 60):
        return None
    dim = _TYPED_DIM[mo - 1] + (1 if mo == 2 and y % 4 == 0
                                and (y % 100 != 0 or y % 400 == 0)
                                else 0)
    if not (1 <= d <= dim):
        return None
    rest = tok[19:]
    frac = 0
    frac_val = 0
    if rest[:1] == b".":
        i = 1
        while i < len(rest) and 48 <= rest[i] <= 57:
            i += 1
        frac = i - 1
        frac_val = int(rest[1:i])
        rest = rest[i:]
    days = _days_from_civil(y, mo, d)
    value = ((days * 86400 + hh * 3600 + mm * 60 + ss)
             * (10 ** frac) + frac_val)
    return (2, tok[10], frac, rest), value


def _ipv6_format(raw: bytes, upper: bool, mapped: bool) -> bytes:
    """Écriture canonique RFC 5952 des 16 octets. mapped=1 :
    ::ffff:a.b.c.d ; mapped=2 : IPv4 embarqué générique
    (NAT64 64:ff9b::a.b.c.d, 2001:db8::a.b.c.d)."""
    if mapped == 1:
        text = "::ffff:" + ".".join(str(b) for b in raw[12:])
    elif mapped == 2:
        groups = [int.from_bytes(raw[i:i + 2], "big")
                  for i in range(0, 12, 2)]
        elems = [format(g, "x") for g in groups] + [
            ".".join(str(b) for b in raw[12:])]
        best_start, best_len = -1, 0
        i = 0
        while i < 6:
            if groups[i] == 0:
                j = i
                while j < 6 and groups[j] == 0:
                    j += 1
                if j - i > best_len:
                    best_start, best_len = i, j - i
                i = j
            else:
                i += 1
        if best_len < 2:
            text = ":".join(elems)
        else:
            text = (":".join(elems[:best_start]) + "::"
                    + ":".join(elems[best_start + best_len:]))
    else:
        groups = [int.from_bytes(raw[i:i + 2], "big")
                  for i in range(0, 16, 2)]
        best_start, best_len = -1, 0
        i = 0
        while i < 8:
            if groups[i] == 0:
                j = i
                while j < 8 and groups[j] == 0:
                    j += 1
                if j - i > best_len:
                    best_start, best_len = i, j - i
                i = j
            else:
                i += 1
        if best_len < 2:
            text = ":".join(format(g, "x") for g in groups)
        else:
            left = ":".join(format(g, "x")
                            for g in groups[:best_start])
            right = ":".join(
                format(g, "x")
                for g in groups[best_start + best_len:])
            text = left + "::" + right
    return (text.upper() if upper else text).encode()


def _ipv6_groups_raw(tok: bytes):
    """16 octets d'une écriture en groupes hexadécimaux
    (sans validation canonique) ou None."""
    if tok.count(b"::") > 1:
        return None
    if b"::" in tok:
        left, right = tok.split(b"::")
        lg = left.split(b":") if left else []
        rg = right.split(b":") if right else []
        if len(lg) + len(rg) > 6:
            return None  # :: doit représenter >= 2 groupes
        groups = lg + [b"0"] * (8 - len(lg) - len(rg)) + rg
    else:
        groups = tok.split(b":")
        if len(groups) != 8:
            return None
    if any(not g or len(g) > 4 for g in groups):
        return None  # candidat tronqué (fenêtre d'échantillon)
    try:
        return b"".join(int(g, 16).to_bytes(2, "big")
                        for g in groups)
    except ValueError:
        return None


def _typed_ipv6_value(tok: bytes, upper: bool):
    """(clé de groupe, 16 octets) ou None si l'écriture n'est
    pas exactement la forme canonique (reste littérale)."""
    if len(tok) < 3:
        return None  # "::" seul : ponctuation, pas une adresse
    if b"." in tok:
        head, _, dotted = tok.rpartition(b":")
        parts = dotted.split(b".")
        if len(parts) != 4:
            return None
        octets = []
        for part in parts:
            if not part or (len(part) > 1 and part[0] == 48):
                return None
            v = int(part)
            if v > 255:
                return None
            octets.append(v)
        if head == (b"::FFFF" if upper else b"::ffff"):
            raw = b"\x00" * 10 + b"\xff\xff" + bytes(octets)
            kind, mapped = (10 if upper else 9), 1
        else:
            # IPv4 embarqué générique (NAT64...) : le préfixe
            # vaut les 6 premiers groupes, le pointé les 32
            # derniers bits. Sans cela le candidat rejeté
            # avalerait l'IPv4 que v2.4 capturait (critique
            # v2.5 : +81 % sur log NAT64).
            raw = _ipv6_groups_raw(head + b":0:0")
            if raw is None:
                return None
            raw = raw[:12] + bytes(octets)
            kind, mapped = (12 if upper else 11), 2
    else:
        raw = _ipv6_groups_raw(tok)
        if raw is None:
            return None
        kind, mapped = (8 if upper else 7), 0
    if _ipv6_format(raw, upper, mapped) != tok:
        return None
    return (kind,), raw


def _typed_apache_value(tok: bytes):
    """(clé, secondes) ou None. Format DD/Mon/YYYY:HH:MM:SS
    [ +HHMM] ; le fuseau fait partie de la clé de groupe."""
    d = int(tok[0:2])
    mo = _TYPED_MONTHS.index(tok[3:6]) + 1
    y = int(tok[7:11])
    hh, mm, ss = int(tok[12:14]), int(tok[15:17]), int(tok[18:20])
    tz = tok[20:]
    if hh >= 24 or mm >= 60 or ss >= 60:
        return None
    if tz and (int(tz[2:4]) > 23 or int(tz[4:6]) >= 60):
        return None
    dim = _TYPED_DIM[mo - 1] + (1 if mo == 2 and y % 4 == 0
                                and (y % 100 != 0 or y % 400 == 0)
                                else 0)
    if not (1 <= d <= dim):
        return None
    value = (_days_from_civil(y, mo, d) * 86400
             + hh * 3600 + mm * 60 + ss)
    return (13, tz), value


def _typed_syslog_value(tok: bytes):
    """(clé, secondes) ou None. Format Mon␣␣D HH:MM:SS
    (jour paddé espace, pas d'année : année bissextile
    2000 de référence pour le 29 février, décodage exact
    mois/jour). "Dec 05" rejeté : le décodage canonique
    donnerait "Dec  5"."""
    mo = _TYPED_MONTHS.index(tok[0:3]) + 1
    day_field = tok[4:6]
    if day_field[0] == 48:
        return None
    d = int(day_field)
    hh, mm, ss = int(tok[7:9]), int(tok[10:12]), int(tok[13:15])
    if hh >= 24 or mm >= 60 or ss >= 60:
        return None
    dim = _TYPED_DIM[mo - 1] + (1 if mo == 2 else 0)
    if not (1 <= d <= dim):
        return None
    value = (_days_from_civil(2000, mo, d) * 86400
             + hh * 3600 + mm * 60 + ss)
    return (14,), value


def _typed_date_value(y, mo, d, kind):
    """(clé, jours) ou None si date calendaire invalide."""
    if not (1 <= mo <= 12):
        return None
    dim = _TYPED_DIM[mo - 1] + (1 if mo == 2 and y % 4 == 0
                                and (y % 100 != 0 or y % 400 == 0)
                                else 0)
    if not (1 <= d <= dim):
        return None
    return (kind,), _days_from_civil(y, mo, d)


def _typed_time_value(tok: bytes):
    """(clé (22, frac), secondes échelle) ou None."""
    hh, mm, ss = int(tok[0:2]), int(tok[3:5]), int(tok[6:8])
    if not (hh < 24 and mm < 60 and ss < 60):
        return None
    frac = len(tok) - 9 if len(tok) > 8 else 0
    frac_val = int(tok[9:]) if frac else 0
    return (22, frac), (hh * 3600 + mm * 60 + ss) * (10 ** frac) + frac_val


def _typed_jwt_value(tok: bytes):
    """(clé, flux variable) ou None. Segments base64url
    sans padding, ré-encodage canonique exact exigé
    (bits de queue nuls), en-tête et payload objets JSON
    (en-tête avec "alg"). Valeur = varint(longueur)+octets
    décodés par segment : les payloads JSON se compressent
    ensemble dans le flux, la signature reste le plancher
    aléatoire. Aucun secret n'est interprété, seulement
    décodé/ré-encodé à l'octet près."""
    segs = tok.split(b".")
    if len(segs) != 3:
        return None
    out = bytearray()
    for idx, seg in enumerate(segs):
        if len(seg) % 4 == 1:
            return None
        try:
            raw = _b64.urlsafe_b64decode(
                seg + b"=" * (-len(seg) % 4))
        except Exception:
            return None
        if _b64.urlsafe_b64encode(raw).rstrip(b"=") != seg:
            return None
        if idx < 2:
            text = raw.strip()
            if not (text.startswith(b"{") and text.endswith(b"}")):
                return None
            if idx == 0 and b'"alg"' not in text:
                return None
        put_varint(out, len(raw))
        out += raw
    return (19,), bytes(out)


def _typed_token(m):
    """(clé de groupe, valeur) ou None (exception littérale)."""
    # v4.3 : dispatch rapide par lastgroup pour les types
    # fréquents (évite ~9 appels group() par jeton).
    name = m.lastgroup
    if name == "date":
        tok_d = m.group()
        return _typed_date_value(int(tok_d[0:4]), int(tok_d[5:7]),
                                 int(tok_d[8:10]), 20)
    if name == "frdate":
        tok_d = m.group()
        return _typed_date_value(int(tok_d[6:10]), int(tok_d[3:5]),
                                 int(tok_d[0:2]), 21)
    if name == "time":
        return _typed_time_value(m.group())
    if name == "ts":
        return _typed_ts_value(m.group())
    try:
        tok_j = m.group("jwt")
    except IndexError:
        tok_j = None
    if tok_j is not None:
        return _typed_jwt_value(tok_j)
    for name, kind, sep in (("mac", 15, b":"), ("MAC", 16, b":"),
                            ("macd", 17, b"-"), ("MACD", 18, b"-")):
        try:
            tok_m = m.group(name)
        except IndexError:
            tok_m = None
        if tok_m is not None:
            return (kind,), bytes.fromhex(
                tok_m.replace(sep, b"").decode())
    for name, fn in (("apache", _typed_apache_value),
                     ("syslog", _typed_syslog_value)):
        try:
            tok_a = m.group(name)
        except IndexError:
            tok_a = None
        if tok_a is not None:
            return fn(tok_a)
    if m.group("ts") is not None:
        return _typed_ts_value(m.group("ts"))
    for name in ("date", "frdate", "time"):
        try:
            tok_d = m.group(name)
        except IndexError:
            tok_d = None
        if tok_d is not None:
            if name == "date":
                return _typed_date_value(
                    int(tok_d[0:4]), int(tok_d[5:7]),
                    int(tok_d[8:10]), 20)
            if name == "frdate":
                return _typed_date_value(
                    int(tok_d[6:10]), int(tok_d[3:5]),
                    int(tok_d[0:2]), 21)
            return _typed_time_value(tok_d)
    if m.group("uuid") is not None:
        return (1,), bytes.fromhex(
            m.group("uuid").replace(b"-", b"").decode())
    if m.group("UUID") is not None:
        return (4,), bytes.fromhex(
            m.group("UUID").replace(b"-", b"").decode())
    # Groupes ip6/IP6 absents des anciennes regex (no_ipv6).
    for name, upper in (("ip6", False), ("IP6", True)):
        try:
            tok6 = m.group(name)
        except IndexError:
            tok6 = None
        if tok6 is not None:
            return _typed_ipv6_value(tok6, upper)
    # Groupes hex/HEX absents de l'ancienne regex (no_hex).
    for name, kind in (("hex", 5), ("HEX", 6)):
        try:
            tok_hex = m.group(name)
        except IndexError:
            tok_hex = None
        if tok_hex is not None:
            return (kind, len(tok_hex)), bytes.fromhex(
                tok_hex.decode())
    tok = m.group("ip")
    parts = tok.split(b".")
    octets = []
    for part in parts:
        if len(part) > 1 and part[0] == 48:
            return None  # zéro de tête : littéral
        v = int(part)
        if v > 255:
            return None
        octets.append(v)
    return (3,), bytes(octets)


_TYPED_IPV4_TAIL = re.compile(rb"(?:\d{1,3}\.){3}\d{1,3}$")


def _typed_match(m):
    """(début relatif, clé, valeur) ou None. Un candidat
    IPv6 rejeté (écriture non canonique) est rescanné pour
    son IPv4 final, que v2.4 capturait : finditer ne
    rescane pas l'intérieur d'un match rejeté."""
    got = _typed_token(m)
    if got is not None:
        return 0, got[0], got[1]
    tail = _TYPED_IPV4_TAIL.search(m.group(0))
    if tail is None:
        return None
    octets = []
    for part in tail.group(0).split(b"."):
        if len(part) > 1 and part[0] == 48:
            return None
        v = int(part)
        if v > 255:
            return None
        octets.append(v)
    return tail.start(), (3,), bytes(octets)


def _typed_encode_payload(data: bytes, min_count: int,
                          min_share: float, allow_hex=True,
                          allow_ipv6=True, allow_apache=True,
                          allow_mac=True, allow_jwt=True,
                          allow_date=True):
    """Payload typé ou None (sans garde-fou d'estimation)."""
    n = len(data)
    matches = []  # (début, fin, clé, valeur)
    counts = {}
    regex = _TYPED_REGEXES[(allow_hex, allow_ipv6, allow_apache, allow_mac, allow_jwt, allow_date)]
    for m in regex.finditer(data):
        got = _typed_match(m)
        if got is None:
            continue
        rel, key, value = got
        matches.append((m.start() + rel, m.end(), key, value))
        counts[key] = counts.get(key, 0) + 1
    qualifying = sorted((k for k, c in counts.items() if c >= 8),
                        key=lambda k: -counts[k])[:24]
    allowed = set(qualifying)
    selected = [mt for mt in matches if mt[2] in allowed]
    share = sum(e - s for s, e, _k, _v in selected)
    if len(selected) < min_count or share < min_share * n:
        return None
    placeholders = {key: _TYPED_PLACEHOLDERS[i]
                    for i, key in enumerate(qualifying)}
    groups = {key: [] for key in qualifying}
    parts, last = [], 0
    for start, end, key, value in selected:
        parts.append(data[last:start])
        parts.append(bytes([placeholders[key]]))
        groups[key].append(value)
        last = end
    parts.append(data[last:])
    skeleton = b"".join(parts)
    payload = bytearray()
    put_varint(payload, len(qualifying))
    streams = []
    for key in qualifying:
        values = groups[key]
        payload.append(placeholders[key])
        payload.append(key[0])
        if key[0] in (2, 13, 14, 20, 21, 22):
            if key[0] == 22:
                payload.append(key[1])
            if key[0] == 2:
                _kind, sep, frac, tz = key
                payload.append(sep)
                payload.append(frac)
                put_varint(payload, len(tz))
                payload += tz
            elif key[0] == 13:
                tz = key[1]
                put_varint(payload, len(tz))
                payload += tz
            wa = _csv_signed_width(min(values), max(values))
            step = max(1, len(values) // 8192)
            bits_a = _alp_plane_bits(values[::step], wa, True)
            zz, prev = [], values[0]
            for iv in values:
                d = iv - prev
                prev = iv
                zz.append(d * 2 if d >= 0 else -d * 2 - 1)
            wc = _csv_unsigned_width(max(zz) if zz else 0)
            bits_c = _alp_plane_bits(zz[::step], wc, False)
            if bits_c < bits_a:
                stream, width, submode = zz, wc, 1
            else:
                stream, width, submode = values, wa, 0
            payload.append(width)
            payload.append(submode)
            base = values[0]
            put_varint(payload, base * 2 if base >= 0 else -base * 2 - 1)
            put_varint(payload, len(values))
            code = (_ALP_UNSIGNED if submode
                    else _ALP_SIGNED)[width]
            arr = _array(code, stream)
            if _sys.byteorder == "big":
                arr.byteswap()
            streams.append(_planar(arr.tobytes(), width))
        elif key[0] == 19:
            stream = b"".join(values)
            put_varint(payload, len(values))
            put_varint(payload, len(stream))
            streams.append(stream)
        else:
            if key[0] in (5, 6):
                payload.append(key[1] // 2)
            put_varint(payload, len(values))
            width = (16 if key[0] in (1, 4, 7, 8, 9, 10, 11, 12)
                     else 6 if key[0] in (15, 16, 17, 18)
                     else key[1] // 2 if key[0] in (5, 6) else 4)
            streams.append(b"".join(
                bytes(v[j] for v in values) for j in range(width)))
    put_varint(payload, len(skeleton))
    payload += skeleton
    for stream in streams:
        payload += stream
    return bytes(payload)


def _typed_payload_kinds(payload: bytes):
    ngroups, pos = get_varint(payload, 0)
    kinds = set()
    for _ in range(ngroups):
        kind = payload[pos + 1]
        kinds.add(kind)
        pos += 2
        if kind == 22:
            pos += 1 + 2
            _base, pos = get_varint(payload, pos)
            _count, pos = get_varint(payload, pos)
        elif kind in (20, 21):
            pos += 2
            _base, pos = get_varint(payload, pos)
            _count, pos = get_varint(payload, pos)
        elif kind == 2:
            pos += 2
            tz_len, pos = get_varint(payload, pos)
            pos += tz_len + 2
            _base, pos = get_varint(payload, pos)
            _count, pos = get_varint(payload, pos)
        elif kind == 13:
            tz_len, pos = get_varint(payload, pos)
            pos += tz_len + 2
            _base, pos = get_varint(payload, pos)
            _count, pos = get_varint(payload, pos)
        elif kind == 19:
            _count, pos = get_varint(payload, pos)
            _slen, pos = get_varint(payload, pos)
        elif kind == 14:
            pos += 2
            _base, pos = get_varint(payload, pos)
            _count, pos = get_varint(payload, pos)
        else:
            if kind in (5, 6):
                pos += 1
            _count, pos = get_varint(payload, pos)
    return kinds


def _typed_detect_encode(data: bytes, allow_hex=True,
                         allow_ipv6=True, allow_apache=True,
                         allow_mac=True, allow_jwt=True,
                         allow_date=True):
    """(params, payload) ou None. Échantillon réparti d'abord :
    ne pas payer le parse complet sur texte/code ordinaires."""
    n = len(data)
    if n < 4096:
        return None
    if len(data.translate(None, _TYPED_FORBIDDEN)) != n:
        return None  # placeholder déjà présent dans l'original
    if n > 16384:
        windows = []
        for i in range(4):
            off = int(i * (n - 4096) / 3)
            windows.append(data[off:off + 4096])
    else:
        windows = [data]
    sample_bytes = sum(len(w) for w in windows)
    token_bytes = token_count = 0
    regex = _TYPED_REGEXES[(allow_hex, allow_ipv6, allow_apache, allow_mac, allow_jwt, allow_date)]
    for w in windows:
        for m in regex.finditer(w):
            if _typed_match(m) is not None:
                token_bytes += m.end() - m.start()
                token_count += 1
    if token_count < 12 or token_bytes < 0.06 * sample_bytes:
        return None
    if n > 32768:
        # v4.3 critique : une seule tranche à n/3 ratait
        # les fichiers hétérogènes (texte puis logs datés
        # en seconde moitié : refusé alors que le payload
        # forcé gagnait 3 888 contre 14 129). On essaie
        # n/3, puis 2n/3, puis le début ; le premier
        # succès garde le comportement historique exact.
        accepted = False
        for anchor in (n // 3, 2 * n // 3, 0):
            start = data.find(b"\n", anchor) + 1 if anchor else 0
            end = data.rfind(b"\n", start, start + 32768) + 1
            chunk = data[start:end] if end > start else data[:32768]
            chunk_payload = _typed_encode_payload(
                chunk, 20, 0.06, allow_hex, allow_ipv6, allow_apache, allow_mac, allow_jwt, allow_date)
            if chunk_payload is None:
                continue
            # JWT (kind 19) : la signature aléatoire domine
            # la tranche, ratio proche de 0,94 même quand
            # le plein fichier gagne (RS256 mesuré) ; seuil
            # relâché, garde-fou global ci-dessous.
            limit = 0.98 if 19 in _typed_payload_kinds(
                chunk_payload) else 0.90
            if len(zlib.compress(chunk_payload, 1)) <= \
                    limit * len(zlib.compress(chunk, 1)):
                accepted = True
                break
        if not accepted:
            return None
    payload = _typed_encode_payload(
        data, 50, 0.08, allow_hex, allow_ipv6, allow_apache, allow_mac, allow_jwt, allow_date)
    if payload is None:
        return None
    kinds = _typed_payload_kinds(payload)
    if 19 in kinds and len(zlib.compress(payload, 1)) >= \
            len(zlib.compress(data, 1)):
        # JWT répétés : le générique exploite les répétitions
        # de jetons entiers mieux que le flux décodé (mesuré
        # 178 891 contre 172 257 en proxy zlib-1).
        return None
    if allow_jwt and 19 in kinds:
        alt = _typed_encode_payload(
            data, 50, 0.08, allow_hex, allow_ipv6, allow_apache,
            allow_mac, False, allow_date)
        if alt is not None and len(zlib.compress(alt, 1)) < \
                len(zlib.compress(payload, 1)):
            payload = alt
            kinds = _typed_payload_kinds(payload)
    if allow_mac and kinds & {15, 16, 17, 18}:
        alt = _typed_encode_payload(
            data, 50, 0.08, allow_hex, allow_ipv6, allow_apache, False, allow_jwt, allow_date)
        if alt is not None and len(zlib.compress(alt, 1)) < \
                len(zlib.compress(payload, 1)):
            payload = alt
            kinds = _typed_payload_kinds(payload)
    if allow_apache and kinds & {13, 14}:
        # Garde-fou global comme IPv6 v2.5 : ne jamais
        # régresser contre le payload sans Apache/syslog.
        alt = _typed_encode_payload(
            data, 50, 0.08, allow_hex, allow_ipv6, False, allow_mac, allow_jwt, allow_date)
        if alt is not None and len(zlib.compress(alt, 1)) < \
                len(zlib.compress(payload, 1)):
            payload = alt
            kinds = _typed_payload_kinds(payload)
    if allow_ipv6 and kinds & {7, 8, 9, 10, 11, 12}:
        # Garde-fou global (critique v2.5) : ::1 constant ou
        # ::ffff:+IPv4 paient 16 octets de plans là où v2.4
        # payait 4 ou rien (régressions mesurées +24/+48).
        # On compare au payload sans IPv6, proxy zlib-1 ;
        # coût : un second encodage quand IPv6 est présent.
        alt = _typed_encode_payload(
            data, 50, 0.08, allow_hex, False, allow_apache, allow_mac, allow_jwt, allow_date)
        if alt is not None and len(zlib.compress(alt, 1)) < \
                len(zlib.compress(payload, 1)):
            payload = alt
            kinds = _typed_payload_kinds(payload)
    if allow_date and kinds & {20, 21, 22}:
        # Garde-fou global v4.3 : dates aléatoires ou déjà
        # bien codées par le squelette ne doivent jamais
        # régresser contre le payload sans dates/heures.
        # Si seuls les types date/heures ont qualifié,
        # l'alternative sans dates est forcément vide
        # (aucun autre jeton ne peut apparaître dans
        # l'intervalle d'une date/heure) : pas de
        # second encodage complet.
        alt = None if kinds <= {20, 21, 22} else \
            _typed_encode_payload(
                data, 50, 0.08, allow_hex, allow_ipv6,
                allow_apache, allow_mac, allow_jwt, False)
        if alt is not None and len(zlib.compress(alt, 1)) < \
                len(zlib.compress(payload, 1)):
            payload = alt
        elif alt is None and _lzma is not None and \
                len(_lzma.compress(payload, preset=0)) >= \
                len(_lzma.compress(data, preset=0)):
            # Date constante répétée : le générique exploite
            # la répétition entière mieux que le flux
            # (mesuré 193 contre 185 sans dates ; proxy
            # lzma-0, le noyau réel des flux typés, zlib-1
            # donnait l'ordre inverse).
            return None
    return (0, 0, 0, 0), payload


def _typed_decode(payload: bytes, params, body_len: int) -> bytes:
    ngroups, pos = get_varint(payload, 0)
    headers = []
    for _ in range(ngroups):
        placeholder, kind = payload[pos], payload[pos + 1]
        pos += 2
        if kind in (2, 13, 14, 20, 21, 22):
            sep, frac, tz = 84, 0, b""
            if kind == 22:
                frac = payload[pos]
                pos += 1
            if kind == 2:
                sep, frac = payload[pos], payload[pos + 1]
                pos += 2
                tz_len, pos = get_varint(payload, pos)
                tz = payload[pos:pos + tz_len]
                pos += tz_len
            elif kind == 13:
                tz_len, pos = get_varint(payload, pos)
                tz = payload[pos:pos + tz_len]
                pos += tz_len
            width, submode = payload[pos], payload[pos + 1]
            pos += 2
            base_zz, pos = get_varint(payload, pos)
            base = (base_zz >> 1) ^ -(base_zz & 1)
            count, pos = get_varint(payload, pos)
            headers.append((placeholder, kind, sep, frac, tz,
                            width, submode, base, count))
        elif kind == 19:
            count, pos = get_varint(payload, pos)
            slen, pos = get_varint(payload, pos)
            headers.append((placeholder, kind, count, slen))
        else:
            width = 0
            if kind in (5, 6):
                width, pos = payload[pos], pos + 1
            count, pos = get_varint(payload, pos)
            headers.append((placeholder, kind, count, width))
    skel_len, pos = get_varint(payload, pos)
    skeleton = payload[pos:pos + skel_len]
    pos += skel_len
    values = {}
    for header in headers:
        placeholder, kind = header[0], header[1]
        if kind in (2, 13, 14, 20, 21, 22):
            _ph, _k, sep, frac, tz, width, submode, base, count = header
            stream = payload[pos:pos + count * width]
            pos += count * width
            arr = _array((_ALP_UNSIGNED if submode
                          else _ALP_SIGNED)[width])
            arr.frombytes(_unplanar(stream, width, count * width))
            if _sys.byteorder == "big":
                arr.byteswap()
            ints = list(arr)
            if submode:
                out_ints, cur = [], base
                for zz in ints:
                    cur += (zz >> 1) ^ -(zz & 1)
                    out_ints.append(cur)
                ints = out_ints
            scale = 10 ** frac
            formatted = []
            for iv in ints:
                sec_total, frac_val = divmod(iv, scale)
                days, sod = divmod(sec_total, 86400)
                y, mo, d = _civil_from_days(days)
                hh, rem = divmod(sod, 3600)
                mm, ss = divmod(rem, 60)
                if kind == 20:
                    y, mo, d = _civil_from_days(iv)
                    formatted.append(
                        f"{y:04d}-{mo:02d}-{d:02d}".encode())
                elif kind == 21:
                    y, mo, d = _civil_from_days(iv)
                    formatted.append(
                        f"{d:02d}/{mo:02d}/{y:04d}".encode())
                elif kind == 22:
                    sec_total, frac_val = divmod(iv, scale)
                    hh, rem = divmod(sec_total, 3600)
                    mm, ss = divmod(rem, 60)
                    text = f"{hh:02d}:{mm:02d}:{ss:02d}".encode()
                    if frac:
                        text += f".{frac_val:0{frac}d}".encode()
                    formatted.append(text)
                elif kind == 13:
                    text = (f"{d:02d}/".encode()
                            + _TYPED_MONTHS[mo - 1]
                            + f"/{y:04d}:{hh:02d}:{mm:02d}:{ss:02d}".encode())
                    formatted.append(text + tz)
                elif kind == 14:
                    formatted.append(
                        _TYPED_MONTHS[mo - 1]
                        + f" {d:2d} {hh:02d}:{mm:02d}:{ss:02d}".encode())
                else:
                    text = (f"{y:04d}-{mo:02d}-{d:02d}".encode()
                            + bytes([sep])
                            + f"{hh:02d}:{mm:02d}:{ss:02d}".encode())
                    if frac:
                        text += f".{frac_val:0{frac}d}".encode()
                    formatted.append(text + tz)
            values[placeholder] = iter(formatted)
        elif kind == 19:
            count, slen = header[2], header[3]
            stream = payload[pos:pos + slen]
            pos += slen
            formatted, spos = [], 0
            for _ in range(count):
                segs = []
                for _seg in range(3):
                    seg_len, spos = get_varint(stream, spos)
                    raw = stream[spos:spos + seg_len]
                    spos += seg_len
                    segs.append(
                        _b64.urlsafe_b64encode(raw).rstrip(b"="))
                formatted.append(b".".join(segs))
            if spos != slen:
                raise ValueError("flux JWT incohérent")
            values[placeholder] = iter(formatted)
        else:
            count = header[2]
            width = (16 if kind in (1, 4, 7, 8, 9, 10, 11, 12)
                     else 6 if kind in (15, 16, 17, 18)
                     else header[3] if kind in (5, 6) else 4)
            planes = [payload[pos + j * count:pos + (j + 1) * count]
                      for j in range(width)]
            pos += width * count
            formatted = []
            for i in range(count):
                raw = bytes(planes[j][i] for j in range(width))
                if kind in (1, 4):
                    hx = raw.hex()
                    text = (f"{hx[0:8]}-{hx[8:12]}-{hx[12:16]}-"
                            f"{hx[16:20]}-{hx[20:32]}")
                    formatted.append(
                        (text.upper() if kind == 4 else text).encode())
                elif kind in (7, 8, 9, 10, 11, 12):
                    formatted.append(_ipv6_format(
                        raw, kind in (8, 10, 12),
                        1 if kind in (9, 10)
                        else 2 if kind in (11, 12) else 0))
                elif kind in (15, 16, 17, 18):
                    sep = b"-" if kind in (17, 18) else b":"
                    parts = [f"{b:02x}" for b in raw]
                    text = sep.decode().join(parts)
                    formatted.append(
                        (text.upper() if kind in (16, 18)
                         else text).encode())
                elif kind in (5, 6):
                    hx = raw.hex()
                    formatted.append(
                        (hx.upper() if kind == 6 else hx).encode())
                else:
                    formatted.append(b".".join(
                        str(b).encode() for b in raw))
            values[placeholder] = iter(formatted)
    pattern = re.compile(b"([" + re.escape(
        bytes(h[0] for h in headers)) + b"])")
    parts = pattern.split(skeleton)
    for i in range(1, len(parts), 2):
        parts[i] = next(values[parts[i][0]])
    out = b"".join(parts)
    if len(out) != body_len:
        raise ValueError(
            f"flux typés : longueur {len(out)} != {body_len}")
    return out


def mode_fast_compress(data: bytes, variant: str = "full") -> bytes:
    """Mode 12. variant (ablation, chaque variante retire UNE chose) :
    full (v1.5 reconnaisseur, une voie) | trial (ancien tournoi de
    transformées/noyaux sur échantillon, ablation de la v1.5) |
    no_unwrap (pas de reconnaissance hex/base64 v1.4) |
    no_transform (classification + choix de noyau gardés, aucune
    transformée) | no_parallel (blocs en série) | no_adapt (zlib-6 fixe,
    aucune transformée) | no_classify (pas de classification par magic,
    mais reconnaissance générique gardée) | no_alp (pas de
    reconnaissance flottants décimaux v1.7, comportement v1.6) |
    no_csv (pas de CSV décimal v1.8, comportement v1.7) |
    no_json (pas de JSON décimal v1.9, comportement v1.8) |
    no_jsonkey (JSON par décimales seules, comportement v1.9),
    no_exp (pas d'exposant séparé v2.1, comportement v2.0),
    no_sparse (pas de tableau creux v2.2, comportement v2.1),
    no_typed (pas de flux typés logs v2.3, comportement v2.2),
    no_hex (pas d'identifiants hexadécimaux nus v2.4),
    no_ipv6 (pas d'IPv6 canonique v2.5, comportement v2.4),
    no_probe (pas de probe réparti de noyau v2.6,
    comportement v2.5), no_bcj (pas de filtre BCJ x86
    ELF v2.7, comportement v2.6), no_apache (pas
    d'horodatages Apache/syslog v2.8, comportement v2.7),
    no_mac (pas d'adresses MAC typées v2.9, comportement
    v2.8), no_jwt (pas de JWT typés v3.0, comportement
    v2.9), no_imgprobe (pas de probe de filtre image
    v3.1, comportement v3.0), no_audioprobe (pas de
    probe d'ordre audio v3.2, comportement v3.1),
    no_jsonstr (pas de dictionnaire de chaînes JSON
    v3.3, comportement v3.2), no_jsonboth (pas de
    JSON chaînes+nombres v3.4, comportement v3.3),
    no_csvboth (pas de CSV colonnaire v3.5,
    comportement v3.4), no_kvboth (pas de clé=valeur
    v3.6, comportement v3.5), no_ctxval (pas de
    valeurs YAML/XML v3.7, comportement v3.6),
    no_jsonbool (pas de booléens/null JSON v3.8,
    comportement v3.7), no_kvspace (pas d'espaces
    TOML v3.9, comportement v3.8), no_arbitrate
    (pas d'arbitrage JSON v4.0, comportement v3.9),
    no_csvpipe (pas de tableaux pipe v4.2,
    comportement v4.1), no_date (pas de dates/heures
    seules typées v4.3, comportement v4.2),
    no_front (pas de front-coding de lignes v4.4,
    comportement v4.3)
    et combinaisons no_surf/no_alp/no_csv/no_json/
    no_jsonkey/no_exp/no_sparse/no_typed/no_hex/no_ipv6/
    no_probe/no_bcj/no_apache/no_mac/no_jwt/no_imgprobe/no_audioprobe/no_jsonstr/no_jsonboth/no_csvboth/no_kvboth/no_ctxval/no_jsonbool/no_kvspace/no_arbitrate/no_csvpipe/no_date/no_front/no_zstd."""
    if not _is_fast_combo(variant) and variant not in (
            "trial", "no_transform", "no_parallel", "no_adapt",
            "no_classify", "no_unwrap"):
        raise ValueError(f"variante mode 12 inconnue {variant}")
    global _zstd
    saved_zstd = _zstd
    if _variant_has(variant, "no_zstd"):
        _zstd = None
    try:
        return _mode_fast_inner(data, variant)
    finally:
        _zstd = saved_zstd


def _mode_fast_inner_surf(data: bytes, variant: str) -> bytes:
    code = ((_variant_has(variant, "no_zstd")) + 2 * (_variant_has(variant, "no_alp"))
            + 4 * (_variant_has(variant, "no_csv")) + 8 * (_variant_has(variant, "no_json"))
            + 16 * (_variant_has(variant, "no_jsonkey"))
            + 32 * (_variant_has(variant, "no_exp"))
            + 64 * (_variant_has(variant, "no_sparse"))
            + 128 * (_variant_has(variant, "no_typed"))
            + 256 * (_variant_has(variant, "no_hex"))
            + 512 * (_variant_has(variant, "no_ipv6")))
    params = (131072, code, 0, 0)
    transformed = _fast_transform(8, data, params, variant)
    out = bytearray([8, 0])
    put_varint(out, 0)
    for p in params:
        put_varint(out, p)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(transformed))
    out += transformed
    return bytes(out)


def _estimate_surf_total(data: bytes, inner_variant: str,
                         seg_size: int = 131072) -> float:
    """v5.3 : estimation du total surf par echantillon
    stratifie. Constat : sur les gros fichiers heterogenes
    le rapide payait surf entier + plain entier pour en
    garder un (mozilla 51 Mio : surf 6,8 s puis plain
    3,1 s, plain gagne 15,68 contre 16,81 Mio ; samba,
    xml, reymont, mr idem, ooffice seul surf gagnant
    2,92 contre 3,10 Mio). Un echantillon uniforme de
    8 segments ratait ooffice (segments echantillonnes
    plus faciles que la moyenne, estimation plain
    gagnant a tort) et la concatenation de segments
    distants creait de fausses repetitions. Ici :
    classes de segments (_surf_segment_class, deja
    calculees par _surf_worth_it), 6 segments par
    classe (repartis dans la liste de la classe),
    payloads reels de ces segments avec la variante
    interne exacte du surf, ponderes par les octets
    totaux de la classe. 2 segments/classe mesurait
    +8,8 % d'erreur sur l'alterne construit x8
    (decision plain a tort, surf gagnait 3,4 % en
    rapide et l'auto perdait le candidat delta :
    plain tid 0 declenche l'upgrade lzma-6 qui
    abaisse le plafond du delta et le fait rejeter,
    29 164 contre 3 867, critique v5.3) ; 6/classe
    mesure -0,1 % sur ce corpus et decisions
    correctes sur les 6 Silesia surfants (erreurs
    -1,4 % a +7,1 %, mozilla +4,6 %, samba +5,1 %,
    ooffice -1,4 %). Cout : au plus 36 segments,
    0,16-0,53 s mesures, contre 0,85-6,8 s de surf
    entier evite quand plain gagne. La variance
    intra-classe reste reelle (samba a 3-4/classe
    estimait surf gagnant a tort, temps seul) : une
    regression de taille reste possible sur un
    fichier adverse, compromis assume. Critique
    v5.3 : a exactement 4 Mio, l'alterne tronque
    perdait +9,9 % en rapide (estimation +10,5 %,
    classe zeros bimodale, 20 picks sur 32
    segments) ; si les picks depassent le tiers
    des segments, pas d'estimation (None) et le
    surf entier est paye comme en v5.2 : on ne
    paie pas 62 % du surf pour risquer la
    regression. Les Silesia surfants sont a
    7/41 a 30/391 picks, gain preserve."""
    nseg = (len(data) + seg_size - 1) // seg_size
    by_class = {}
    for i in range(nseg):
        seg = data[i * seg_size:(i + 1) * seg_size]
        by_class.setdefault(_surf_segment_class(seg),
                            []).append(i)
    picks_by_class = []
    for idx in by_class.values():
        picks_by_class.append(sorted(
            {idx[min(len(idx) - 1,
                     int(len(idx) * (j + 0.5) / 6))]
             for j in range(6)}))
    if sum(len(p) for p in picks_by_class) * 3 > nseg:
        return None
    est = 24.0 + 3.0 * nseg  # en-tete + varints segments
    for idx, picks in zip(by_class.values(), picks_by_class):
        sampled_payload = 0
        sampled_bytes = 0
        for i in picks:
            seg = data[i * seg_size:(i + 1) * seg_size]
            sampled_payload += len(
                mode_fast_compress(seg, inner_variant))
            sampled_bytes += len(seg)
        class_bytes = sum(
            min(seg_size, len(data) - i * seg_size)
            for i in idx)
        est += sampled_payload / sampled_bytes * class_bytes
    return est


def _mode_fast_inner(data: bytes, variant: str) -> bytes:
    genre, tid, prefix, body, params, suffix_len = _classify(data)
    if variant == "no_classify":
        genre, tid, prefix, body, params, suffix_len = \
            "binaire", 0, b"", data, (0, 0, 0, 0), 0
    elif variant == "no_unwrap" and tid == 7:
        genre, tid, prefix, body, params, suffix_len = \
            "texte", 0, b"", data, (0, 0, 0, 0), 0
    elif variant in ("no_transform", "no_adapt"):
        # Genre gardé (il pilote le choix de noyau / le stockage des
        # déjà-compressés) ; seule la transformée est retirée.
        tid, prefix, body, params, suffix_len = 0, b"", data, (0, 0, 0, 0), 0
    if (_is_fast_combo(variant) and not _variant_has(variant, "no_surf")
            and genre in ("texte", "binaire")
            and _surf_worth_it(data)):
        # Garde-fou score global (leçon v1.3, mesuré) : segmenter peut
        # détruire les répétitions longues entre segments (logs+records
        # construit : surf 95 904 contre 49 411 sans). On surfe, on
        # compare au total réel avec la voie v1.5, on garde le plus
        # petit ; le prix est le temps des deux voies, rapporté.
        # v5.3 : sur >= 4 Mio, plain d'abord (moins cher :
        # noyau en blocs paralleles contre reconnaissance
        # par segment), estimation surf stratifiee
        # (_estimate_surf_total) ; le surf entier n'est
        # paye sauf si l'estimation depasse plain de
        # >= 2 % (critique v5.3 : le seuil inverse
        # sacrifiait par construction les surf
        # gagnants de < 2 %, cas reel ooffice+26
        # segments mozilla surf -0,43 % estimation
        # +0,5 % ; les plain-gagnants Silesia mesures
        # sont a estimation/plain 1,04-1,15, gain
        # preserve, les quasi-egalites paient les
        # deux voies, temps seul),
        # et alors le min reel tranche (jamais pire).
        # Sinon plain est rendu sans payer le surf :
        # compromis taille/temps assume comme le budget
        # v5.1, une estimation qui surestime le surf de
        # plus de la marge peut rendre plain alors que
        # surf gagnait (mesure a 2 segments/classe sur
        # l'alterne construit x8, corrige a 6/classe ;
        # risque residuel assume). Ablation no_surfprobe
        # = v5.2 exacte (surf puis plain, min reel).
        plain_variant = _fast_variant(
            True, _variant_has(variant, "no_alp"), _variant_has(variant, "no_csv"),
            _variant_has(variant, "no_json"), _variant_has(variant, "no_zstd"),
            _variant_has(variant, "no_jsonkey"),
            _variant_has(variant, "no_exp"),
            _variant_has(variant, "no_sparse"),
            _variant_has(variant, "no_typed"),
            _variant_has(variant, "no_hex"),
            _variant_has(variant, "no_ipv6"),
            _variant_has(variant, "no_probe"),
            _variant_has(variant, "no_bcj"),
            _variant_has(variant, "no_apache"),
            _variant_has(variant, "no_mac"),
            _variant_has(variant, "no_jwt"),
            _variant_has(variant, "no_imgprobe"),
            _variant_has(variant, "no_audioprobe"),
            _variant_has(variant, "no_jsonstr"),
            _variant_has(variant, "no_jsonboth"),
            _variant_has(variant, "no_csvboth"),
            _variant_has(variant, "no_kvboth"),
            _variant_has(variant, "no_ctxval"),
            _variant_has(variant, "no_jsonbool"),
            _variant_has(variant, "no_kvspace"),
            _variant_has(variant, "no_arbitrate"),
            _variant_has(variant, "no_csvpipe"),
            _variant_has(variant, "no_date"),
            _variant_has(variant, "no_front"),
            no_surfprobe=_variant_has(variant, "no_surfprobe"))
        if (len(data) >= 4194304
                and not _variant_has(variant, "no_surfprobe")):
            plain = mode_fast_compress(data, plain_variant)
            est = _estimate_surf_total(data, plain_variant)
            if est is not None and est >= 1.02 * len(plain):
                return plain
            surf = _mode_fast_inner_surf(data, variant)
            return surf if len(surf) < len(plain) else plain
        surf = _mode_fast_inner_surf(data, variant)
        plain = mode_fast_compress(data, plain_variant)
        return surf if len(surf) < len(plain) else plain
    transformed = None
    lag_score, long_hits = 0.0, 0
    img_kernel_hint = None
    if (genre == "binaire" and not _variant_has(variant, "no_alp")
            and _is_fast_combo(variant)
            and len(body) >= 4096):
        # v1.7 : flottants décimaux reconnus avant la voie lag —
        # l'entier caché vaut mieux que les plans de mantisse.
        alp_params = _alp_detect(body)
        if alp_params is not None:
            payload = _alp_encode(body, alp_params)
            if payload is not None:
                tid, params, transformed = 9, alp_params, payload
    if (transformed is None and genre == "binaire"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_sparse")
            and len(body) >= 4096):
        # v2.2 : tableau creux reconnu (éléments nuls nombreux)
        # avant l'exposant séparé, qui paie l'exposant de chaque
        # zéro et que bz2 battait sur BF16 sparse 50 %.
        got = _sparse_detect(body)
        if got is not None:
            params, tid = got, 14
            transformed = _sparse_encode(body, params)
    if (transformed is None and genre == "binaire"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_exp")
            and len(body) >= 4096):
        # v2.1 : tableau flottant à exposant concentré reconnu
        # (poids BF16/FP16/FP32) avant la voie lag, que l'entropie
        # haute de la mantisse rendait aveugle.
        got = _exp_detect(body)
        if got is not None:
            params, tid = got, 13
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant) and not _variant_has(variant, "no_json")
            and len(body) >= 4096):
        # v1.9/v2.0 : JSON décimal reconnu (squelette + entiers
        # en plans, regroupés par clé/position sauf ablation
        # no_jsonkey = v1.9) ; rejet rapide si pas { ou [.
        got = _json_detect_encode(body, not _variant_has(variant, "no_jsonkey"))
        if got is not None:
            params, transformed, tid = got
            if (not _variant_has(variant, "no_arbitrate")
                    and not _variant_has(variant, "no_jsonboth")):
                # v4.0 arbitrage : la voie nombres gagne par
                # ordre mais chaînes+nombres peut être
                # meilleur (enum contrôle mesuré 19 302
                # contre payload lzma-0 16 424) ; proxy
                # zlib-1 plein payload des deux côtés.
                both = _jsonboth_detect_encode(
                    body,
                    not _variant_has(variant, "no_jsonbool"))
                if both is not None and \
                        len(zlib.compress(both[1], 1)) < \
                        len(zlib.compress(transformed, 1)):
                    params, transformed = both
                    tid = 18
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_jsonboth")
            and len(body) >= 4096):
        # v3.4 : JSON chaînes énumérées + nombres par clé
        # dans un seul squelette, quand la voie nombres
        # v2.0 a rejeté (chaînes dominantes).
        got = _jsonboth_detect_encode(
            body, not _variant_has(variant, "no_jsonbool"))
        if got is not None:
            params, transformed = got
            tid = 18
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant) and not _variant_has(variant, "no_csv")
            and len(body) >= 4096):
        # v1.8 : CSV décimal reconnu (squelette + entiers en plans).
        got = _csv_detect_encode(body)
        if got is not None:
            params, transformed = got
            tid = 10
            if (not _variant_has(variant, "no_arbitrate")
                    and not _variant_has(variant, "no_csvboth")):
                # v4.1 arbitrage CSV : nombres v1.8 contre
                # colonnaire v3.5, proxy zlib-1 (mixte
                # construit mesuré 58 882 contre payload
                # lzma-0 40 192).
                both = _csvboth_detect_encode(
                    body,
                    not _variant_has(variant,
                                     "no_csvpipe"))
                if both is not None and \
                        len(zlib.compress(both[1], 1)) < \
                        len(zlib.compress(transformed, 1)):
                    params, transformed = both
                    tid = 19
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_csvboth")
            and len(body) >= 4096):
        # v3.5 : CSV colonnaire chaînes énumérées +
        # nombres par colonne, quand la voie CSV
        # nombres v1.8 a rejeté.
        got = _csvboth_detect_encode(
            body, not _variant_has(variant, "no_csvpipe"))
        if got is not None:
            params, transformed = got
            tid = 19
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_kvboth")
            and len(body) >= 4096):
        # v3.6 : jetons clé=valeur par clé (logs KV,
        # attributs HTML/XML), avant les flux typés.
        got = _kvboth_detect_encode(
            body, not _variant_has(variant, "no_kvspace"))
        if got is not None:
            params, transformed = got
            tid = 20
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_ctxval")
            and len(body) >= 4096):
        # v3.7 : valeurs YAML clé: / XML <tag> par
        # clé/tag, avant les flux typés.
        got = _ctxval_detect_encode(body)
        if got is not None:
            params, transformed = got
            tid = 21
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_typed")
            and len(body) >= 4096):
        # v2.3 : flux typés logs (UUID/horodatages ISO/IPv4)
        # reconnus après JSON/CSV, dont les voies gagnent quand
        # les nombres décimaux dominent ; rejet rapide sur
        # échantillon réparti sinon.
        got = _typed_detect_encode(
            body, not _variant_has(variant, "no_hex"),
            not _variant_has(variant, "no_ipv6"),
            not _variant_has(variant, "no_apache"),
            not _variant_has(variant, "no_mac"),
            not _variant_has(variant, "no_jwt"),
            not _variant_has(variant, "no_date"))
        if got is not None:
            params, transformed = got
            tid = 15
            if (_typed_payload_kinds(transformed) & {20, 21, 22}
                    and not _variant_has(variant, "no_jsonstr")):
                # v4.3 critique : les dates typées bloquaient
                # la voie chaînes JSON v3.3 (après les flux
                # typés) : JSONL dates aléatoires + énums
                # courts mesuré +50,4 % contre v4.2.
                # Arbitrage proxy zlib-1, seulement quand
                # des dates/heures sont présentes (ablation
                # no_date exacte préservée) ; jsonstr rejette
                # vite hors JSON.
                alt = _jsonstr_detect_encode(
                    body, not _variant_has(variant, "no_jsonbool"))
                if alt is not None and \
                        len(zlib.compress(alt[1], 1)) < \
                        len(zlib.compress(transformed, 1)):
                    params, transformed = alt
                    tid = 17
    if (transformed is None and genre == "texte"
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_jsonstr")
            and len(body) >= 4096):
        # v3.3 : valeurs chaînes JSON énumérées par clé,
        # après JSON nombres/CSV/typés qui gagnent quand
        # leurs structures dominent.
        got = _jsonstr_detect_encode(
            body, not _variant_has(variant, "no_jsonbool"))
        if got is not None:
            params, transformed = got
            tid = 17
    if (transformed is None and genre in ("texte", "binaire")
            and tid == 0
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_front")
            and len(body) >= 4096):
        # v4.4 : front-coding de lignes (listes triées :
        # chemins, URL, dictionnaires), après les voies
        # structurées qui gagnent quand elles dominent.
        got = _front_detect_encode(body)
        if got is not None:
            params, transformed = got
            tid = 22
    if (transformed is not None and tid in
            (10, 11, 12, 15, 17, 18, 19, 20, 21)
            and genre == "texte" and _is_fast_combo(variant)
            and not _variant_has(variant, "no_front")
            and len(body) >= 4096):
        # v4.4 arbitrage : une voie structurée bloque le
        # front-coding, qui peut la battre quand les lignes
        # sont quasi identiques et triées (dates
        # séquentielles mesurées : typé 1 421 contre front
        # 506). Arbitrage au noyau réel lzma-0 sur les deux
        # payloads (critique v4.4 : le proxy zlib-1 jugeait
        # à l'envers sur CSV trié, +36 % contre no_front,
        # car zlib-1 sous-exploite les plans quasi nuls du
        # payload structuré) ; pré-filtre proxy zlib-1
        # pour ne payer la comparaison exacte que si le
        # front semble gagner.
        got = _front_detect_encode(body)
        if got is not None and \
                len(zlib.compress(got[1], 1)) < \
                len(zlib.compress(transformed, 1)) * 0.98:
            kernel = 7 if _lzma is not None else 2
            if len(_codec_compress(kernel, got[1])) < \
                    len(_codec_compress(kernel, transformed)) \
                    * 0.995:
                params, transformed = got
                tid = 22
    if (transformed is None and genre == "binaire" and tid == 0
            and _is_fast_combo(variant)
            and not _variant_has(variant, "no_bcj")
            and _is_elf_x86(body) and _bcj_worth_it(body)):
        # v2.7 : ELF x86 reconnu, BCJ décidé par probe.
        tid, params = 16, (0, 0, 0, 0)
    if (transformed is None and genre == "binaire" and tid != 16
            and (_is_fast_combo(variant)
                 or variant in ("trial", "no_classify"))
            and len(body) >= 4096):
        if variant == "trial":
            # Ancien tournoi (ablation) : candidats génériques jugés en
            # compressant 64 Kio du début du fichier, gain > 8 % exigé.
            sample = body[:65536]
            base = _sample_size(sample)
            best = (base, 0, (0, 0, 0, 0))
            for stride in (4, 8, 12, 16, 24, 32):
                cand = _delta_sub(_planar(sample, stride))
                size = _sample_size(cand)
                if size < best[0]:
                    best = (size, 2, (stride, 0, 0, 0))
            for nch in (2, 3, 4):
                cand = _fast_transform(1, sample, (nch, 0, 0, 0))
                size = _sample_size(cand)
                if size < best[0]:
                    best = (size, 1, (nch, 0, 0, 0))
            if best[0] < base * 0.92:
                tid, params = best[1], best[2]
        else:
            # v1.5 : empreinte répartie, une seule voie décidée.
            lag, lag_score, ent = _recognize_binary(body)
            if lag:
                tid, params = 1, (lag, 0, 0, 0)
            elif ent > 7.85:
                # Entropie quasi maximale et aucune répétition longue :
                # stocker tout de suite, ne payer aucun noyau.
                long_hits = _long_repeat_hits(body)
                if long_hits < 6:
                    genre = "incompressible"
    if tid == 3 and (_is_fast_combo(variant)
                     or variant in ("trial", "no_unwrap")):
        w, ch = params[0], params[1]
        if variant == "trial":
            # Ancien choix : 3 filtres compressés sur 64 lignes.
            sample_body = body[:w * ch * 64]
            scores = [_sample_size(_fast_transform(
                3, sample_body, (w, ch, filt, params[3]))) for filt in (0, 1, 2)]
            params = (w, ch, scores.index(min(scores)), params[3])
        else:
            # v1.5 : filtre au taux de résidus petits sur 16 lignes,
            # arithmétique seule, aucune compression d'essai.
            sample_body = body[:w * ch * 16]
            scores = [_small_rate(_fast_transform(
                3, sample_body, (w, ch, filt, params[3]))) for filt in (0, 1, 2)]
            rule_filt = scores.index(max(scores))
            if (_is_fast_combo(variant)
                    and not _variant_has(variant, "no_imgprobe")):
                # v3.1 : probe réparti filtre+noyau.
                rule_filt, img_kernel_hint = _probe_image_filter(
                    body, w, ch, rule_filt)
            params = (w, ch, rule_filt, params[3])
    if (tid == 4 and _is_fast_combo(variant)
            and not _variant_has(variant, "no_audioprobe")):
        # v3.2 : probe d'ordre audio (params[3] libre).
        order, hint = _probe_audio_order(body, params[0])
        if order:
            params = (params[0], params[1], params[2], order)
        if hint is not None:
            img_kernel_hint = hint
    if transformed is None:
        transformed = _fast_transform(tid, body, params, variant)
    if tid in (7, 8):
        codec = 0  # charge utile déjà compressée par la cascade interne
    elif variant == "no_adapt":
        codec = 2
    elif genre == "deja-compresse":
        codec = 0
    elif variant == "trial":
        sample_c = _sample(transformed, 65536) if tid else (transformed[len(transformed)//3:len(transformed)//3+65536] or transformed)
        codec = _choose_codec(sample_c, genre, tid)
        if _zstd is not None and tid == 0 and len(transformed) > 131072 and codec in (1, 2):
            # Répétitions à longue distance invisibles sur échantillon:
            # fenêtre zstd >> deflate 32Kio, mesuré code répété 42K vs 151K.
            codec = 5
    else:
        if genre == "texte" and not long_hits:
            long_hits = _long_repeat_hits(body)
        codec = _codec_rule(genre, tid, transformed, lag_score, long_hits,
                            params)
        if (_is_fast_combo(variant)
                and not _variant_has(variant, "no_probe")
                and tid not in (13, 14)):
            # v2.6 : probe réparti 4x4 Kio, renverse la règle
            # seulement sur gain d'échantillon >= 2 %.
            codec = _probe_codec(transformed, codec, tid)
        if img_kernel_hint is not None:
            codec = img_kernel_hint
    blocks = [transformed[i:i + FAST_BLOCK]
              for i in range(0, len(transformed), FAST_BLOCK)] or [b""]
    if variant != "no_parallel" and len(blocks) >= 8 and len(transformed) >= 1048576 and codec != 0:
        workers = min(4, _os.cpu_count() or 1, len(blocks))
        with _TPE(workers) as ex:
            comp = list(ex.map(lambda c: _codec_compress(codec, c), blocks))
    else:
        comp = [_codec_compress(codec, c) for c in blocks]
    out = bytearray([tid, codec])
    put_varint(out, len(prefix)); out += prefix
    for p in params:
        put_varint(out, p)
    put_varint(out, suffix_len)
    put_varint(out, len(body))
    put_varint(out, len(blocks))
    for c in comp:
        put_varint(out, len(c))
    for c in comp:
        out += c
    return bytes(out)


def mode_fast_decompress(payload: bytes, orig_len: int) -> bytes:
    tid, codec = payload[0], payload[1]
    pos = 2
    plen, pos = get_varint(payload, pos)
    prefix = payload[pos:pos + plen]; pos += plen
    params = []
    for _ in range(4):
        v, pos = get_varint(payload, pos); params.append(v)
    suffix_len, pos = get_varint(payload, pos)
    body_len, pos = get_varint(payload, pos)
    nblocks, pos = get_varint(payload, pos)
    sizes = []
    for _ in range(nblocks):
        v, pos = get_varint(payload, pos); sizes.append(v)
    comp, off = [], pos
    for s in sizes:
        comp.append(payload[off:off + s]); off += s
    if tid == 29 and (codec != 0 or nblocks != 3
                      or params[0] in (0, 7)
                      or params[0] > 7 or any(params[1:])
                      or plen or suffix_len
                      or off != len(payload)):
        # v6.7 : tid 29 = index, 3 blocs, codec 0, params[0]
        # = bitmap mixte (bit i : bloc i en lzma-6, sinon
        # bz2-9 ; 0/7 homogenes jamais emis, tid 28 pour
        # ca), autres params, prefixe et suffixe nuls,
        # aucun octet trainant. Critique v6.7 constat 3.
        raise ValueError("index : en-tete tid 29 incoherent")
    if tid in (30, 31) and (nblocks != 3 or plen or suffix_len
                            or off != len(payload)
                            or (tid == 30 and (codec not in (4, 9)
                                               or any(params)))
                            or (tid == 31 and (codec != 0
                                               or params[0] in (0, 7)
                                               or params[0] > 7
                                               or any(params[1:])))):
        # v6.8 : tid 30/31 = index dictionnaire front-code,
        # 3 blocs seulement ; 30 codec unique bz2-9/lzma-6
        # params nuls, 31 codec 0 bitmap mixte comme tid 29.
        raise ValueError("index : en-tete tid 30/31 incoherent")
    if tid == 28 and codec not in (4, 9):
        # Critique v6.3 constat 2 : l'encodeur n'emet que
        # bz2-9/lzma-6 ; tout autre codec contournait la
        # borne solide (bombes 50 Mo mesurees en codec
        # 7/2, rejetees seulement apres allocation).
        raise ValueError("index : codec solide inconnu")
    if tid in (27, 28, 29, 30, 31) and (codec in (3, 4, 9)
                                        or tid in (29, 31)):
        # Critique v6.2 constat 5 : expansion solide bornee
        # (un blob crafte de 97 octets allouait 50 Mo). Le
        # corps legitime vaut au plus ~2x l'original mesure
        # (restart) ; borne large a 16x + 1 Mio. v6.3 : le
        # corps index vaut au plus ~1,5x l'original (jeton
        # par ligne), borne 4x + 1 Mio. Critique v6.3
        # constat 2 : plafond sur le TOTAL des blocs (30
        # blocs sous le plafond/bloc joignaient ~42 Mo) et
        # rapporte a orig_len quand il est connu (body_len
        # declare craftable ; appels imbriques tid 7/8 a 0).
        ref_len = body_len
        if orig_len:
            ref_len = min(ref_len, orig_len)
        cap = (16 if tid == 27 else 4) * ref_len + 1048576
        blocks = []
        total = 0
        for bi, c in enumerate(comp):
            block_codec = codec
            if tid in (29, 31):
                block_codec = 9 if params[0] >> bi & 1 else 4
            if block_codec == 3:
                dec_obj = zlib.decompressobj()
            elif block_codec == 4:
                dec_obj = _bz2.BZ2Decompressor()
            elif _lzma is None:
                # Critique v6.7 constat 4 : module lzma
                # absent = ValueError, pas AttributeError.
                raise ValueError("solide lzma indisponible")
            else:
                dec_obj = _lzma.LZMADecompressor()
            try:
                block = dec_obj.decompress(
                    c, cap - total + 1)
            except Exception as exc:
                raise ValueError(
                    "solide illisible") from exc
            total += len(block)
            if total > cap or getattr(dec_obj, "unconsumed_tail", b""):
                raise ValueError(
                    "expansion solide excessive")
            if tid in (29, 30, 31) and (not dec_obj.eof
                                        or dec_obj.unused_data):
                # Critique v6.7 constat 3 : bloc tronque
                # ou octets trainants dans le bloc.
                raise ValueError("index : bloc index incoherent")
            blocks.append(block)
    elif nblocks >= 8 and body_len >= 1048576 and codec != 0:
        workers = min(4, _os.cpu_count() or 1, nblocks)
        with _TPE(workers) as ex:
            blocks = list(ex.map(lambda c: _codec_decompress(codec, c), comp))
    else:
        blocks = [_codec_decompress(codec, c) for c in comp]
    transformed = b"".join(blocks)
    body = _fast_untransform(tid, transformed, tuple(params), body_len)
    if tid == 3 and params[3]:  # réinsérer le padding BMP
        w, ch, pad = params[0], params[1], params[3]
        row = w * ch
        body = b"".join(body[i * row:(i + 1) * row] + b"\x00" * pad
                        for i in range(len(body) // row))
    if suffix_len:
        return prefix[:-suffix_len] + body + prefix[-suffix_len:]
    return prefix + body


# ---------------------------------------------------------------- API
def _probe_ratio(data: bytes) -> float:
    """Sonde rapide : ratio zlib sur échantillon (début + milieu).
    Sert uniquement à choisir quels modes essayer, pas à compresser."""
    if len(data) <= 16384:
        sample = data
    else:
        mid = len(data) // 2
        sample = data[:8192] + data[mid:mid + 8192]
    if not sample:
        return 1.0
    return len(zlib.compress(sample, 6)) / len(sample)


def _bz2_sample_ratio(data: bytes) -> float:
    """v4.5 : ratio bz2-9 médian sur 3 fenêtres de 256 Kio
    (début/milieu/fin). bz2 (BWT C) estime ce que le
    tournoi coûteux (BWT Python + arithmétique) pourrait
    gagner ; sert de garde-fou au chemin rapide d'abord,
    pas à compresser. Fenêtres de 256 Kio mesurées : en
    16-128 Kio le ratio bz2 est gonflé et la sonde ratait
    le gain BWT réel sur code Python (+23 % de taille)."""
    n = len(data)
    w = min(n, 262144)
    ratios = []
    for s in sorted({0, max(0, n // 2 - w // 2), max(0, n - w)}):
        seg = data[s:s + w]
        ratios.append(len(_bz2.compress(seg, 9)) / len(seg))
    return sorted(ratios)[len(ratios) // 2]


def _bz2_candidate_payload(data: bytes) -> bytes:
    """v4.7 : bz2-9 entier (BWT en C) emballe comme un
    payload mode 12 tid 0 codec 4, un seul bloc ; le
    decodeur mode 12 existant le relit tel quel."""
    comp = _bz2.compress(data, 9)
    out = bytearray([0, 4])
    put_varint(out, 0)          # prefixe vide
    for _ in range(4):
        put_varint(out, 0)      # params
    put_varint(out, 0)          # suffixe
    put_varint(out, len(data))  # corps
    put_varint(out, 1)          # un bloc
    put_varint(out, len(comp))
    out += comp
    return bytes(out)


def _zlib9_candidate_payload(data: bytes) -> bytes:
    # v6.2 (critique constat 3) : zlib-9 entier emballe
    # comme un payload mode 12 tid 0 codec 3, option de la
    # garde JPEG progressif (gzip-9 battait le candidat
    # progressif sur plusieurs reels, bz2-9 seul ne le
    # voyait pas).
    comp = zlib.compress(data, 9)
    out = bytearray([0, 3])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(comp))
    out += comp
    return bytes(out)


def _bz2_probe_skip(data: bytes) -> bool:
    """v5.4 : arbitrage bz2-9 / lzma-6 par echantillon
    stratifie (8 fenetres de 16 Kio aux huitiemes).
    En auto le bz2-9 plein (C, ~0,11 s/Mio) etait paye
    puis jete quand le candidat lzma-6 gagnait nettement
    (mozilla bz2 5,6 s pour 17,9 Mio contre lzma-6
    13,5 Mio ; samba 2,3 s ; sao/ooffice idem). Sur
    l'echantillon commun, lzma-6/bz2-9 vaut 0,780-0,924
    sur ces 4 Silesia et >= 0,960 sur les 8 autres
    (seuil calibre et evalue sur Silesia, critique v5.4) :
    seuil 0,93, seulement >= 4 Mio (en dessous la sonde
    ~0,10 s mange le gain) et rapide tid 0/8 (corps brut
    ou surf, l'echantillon brut represente le candidat
    lzma-6 ; un corps transforme BCJ/front/typé n'est
    pas represente). Compromis taille/temps comme le
    budget v5.1 : un fichier adverse (echantillon
    lzma-friendly, reste bz2-friendly) peut rendre le
    lzma-6 la ou bz2 plein aurait gagne, sans borne ;
    si aucun candidat lzma/delta/long ne bat le rapide,
    le bz2 plein est paye en repli (voir _compress_impl).
    Jamais en max (contrat plus petit total reel)."""
    if _lzma is None or len(data) < 4194304:
        return False
    chunk = 16384
    sample = b"".join(
        data[min(len(data) * i // 8, len(data) - chunk):
             min(len(data) * i // 8, len(data) - chunk) + chunk]
        for i in range(8))
    return (len(_lzma.compress(sample, preset=6))
            <= 0.93 * len(_bz2.compress(sample, 9)))


def _column_estimate_rejects(data: bytes, best_len: int,
                             strides) -> bool:
    """v4.7 : estimation colonnes repartie 2x4 Kio
    (mode 11 sur fenetres aux quarts 1/4 et 3/4,
    critique v4.7 : 4x16 Kio coutait 3,3 s sur gawk).
    Sur ELF reel la sonde colonnes declenche mais le
    mode 11 complet coute 161 s pour perdre contre le
    rapide ; l'estimation extrapole a >= 90 % du
    meilleur candidat sur 6 ELF held-out, seuil de
    rejet 75 %. Echantillon de tete seul mesure
    trompeur (en-tetes ELF)."""
    total = 0
    sampled = 0
    for off in (len(data) // 4, 3 * len(data) // 4):
        seg = data[off:off + 4096]
        if not seg:
            continue
        total += len(mode_column_compress(
            seg, "full", strides=strides))
        sampled += len(seg)
    if not sampled:
        return True
    return total / sampled * len(data) >= 0.75 * best_len


def _budget_relation_allows(data: bytes, best_len: int) -> bool:
    """v5.1 critique : porte relations sous budget.
    L'estimation de tete seule vetoait un mode 10 sonde
    gagnant sur fichier heterogene (relations+prose
    construit : estimation 1 145 362, reel 261 784,
    +63,9 % si veto). Ici taux et estimation sont
    repartis (4 fenetres), et le biais conservateur
    connu de l'estimation (reel = 0,36-0,60 x estimation,
    garde v4.9 a 0,5x) n'est applique que si le taux
    exact distribue est fort (>= 0,40 : relations+prose
    0,50, Silesia mr 0,246 reste veto, son gain reel
    etait +3,3 % pour 974 s). Sans potentiel sonde,
    pas d'estimation payee. Borne non garantie : une
    relation diluee (exact < 0,40) peut encore etre
    vetoee a perte, compromis budget assume."""
    sample = b"".join(
        data[int(len(data) * f):int(len(data) * f) + 65536]
        for f in (0.0, 0.25, 0.5, 0.75))
    exact_rate, trunc_rate = _probe_relation_rates(sample)
    if exact_rate <= 0.10 and trunc_rate <= 0.30:
        return False
    ratios = []
    for f in (0.0, 0.25, 0.5, 0.75):
        seg = data[int(len(data) * f):int(len(data) * f) + 16384]
        desc, residuals = _relation_build(seg, 64, "full")
        ratios.append(
            (len(mode_bwt_compress(desc))
             + len(mode_bwt_compress(residuals))) / len(seg))
    est = sum(ratios) / len(ratios) * len(data)
    return (est < 0.80 * best_len
            or (exact_rate >= 0.40
                and 0.5 * est < 0.95 * best_len))


_COLUMNS_GATE_CACHE = {}


def _budget_columns_allows(data: bytes, best_len: int,
                           strides,
                           slope: bool = True) -> bool:
    # Critique v7.4 : decision memoisee par (contenu,
    # best, strides, slope) ; la porte etait payee 2-3x
    # par compress (garde + tournoi + sortie anticipee).
    import hashlib as _hl
    key = (_hl.blake2b(data, digest_size=16).digest(),
           best_len, tuple(strides or ()), slope)
    hit = _COLUMNS_GATE_CACHE.get(key)
    if hit is not None:
        return hit
    out = _budget_columns_allows_uncached(
        data, best_len, strides, slope)
    if len(_COLUMNS_GATE_CACHE) >= 8:
        _COLUMNS_GATE_CACHE.clear()
    _COLUMNS_GATE_CACHE[key] = out
    return out


def _budget_columns_allows_uncached(data: bytes,
                                    best_len: int,
                                    strides,
                                    slope: bool = True) -> bool:
    """v5.1 critique : porte colonnes sous budget.
    L'estimation v4.7 (2 fenetres de 4 Kio aux quarts)
    vetoait un mode 11 gagnant quand des patchs de
    prose tombaient sur les quarts (stride24+patchs
    construit : estimation rejette, reel 308 358 contre
    lzma-6 411 322, +33,4 % si veto). Ici 8 fenetres
    reparties, mediane (robuste aux patchs), seuil
    0,95 x meilleur (les fenetres de 4 Kio surestiment
    par frais fixes : stride24 mediane estimee
    364 395, reel 308 358 ; x-ray/xml/ooffice Silesia
    restent rejetes, medianes 1,3-3,2 x meilleur)."""
    ratios = []
    sizes4 = []
    for k in range(8):
        seg = data[len(data) * k // 8:len(data) * k // 8 + 4096]
        if seg:
            sz = len(mode_column_compress(
                seg, "full", strides=strides))
            sizes4.append((len(data) * k // 8, sz))
            ratios.append(sz / len(seg))
    if not ratios:
        return False
    ratios.sort()
    median = ratios[len(ratios) // 2]
    if median * len(data) < 0.95 * best_len:
        return True
    # v7.4 : raffinement par pente quand le meilleur
    # candidat est minuscule (< 2 % de la taille) : les
    # frais fixes d'une fenetre 4 Kio (plancher ~1,6 %
    # mesure sur records arithmetiques) dominent alors
    # l'estimation et vetoaient un mode 11 reel de
    # 102 octets contre 12 111 (regression d'interaction
    # delta+lzma, test v5.1 rouge). Pente marginale entre
    # fenetres appariees 4 Kio et 16 Kio aux memes
    # departs, mediane des 8 estimations extrapolees.
    # Oracle74 : records estime 5 332 (passe), x-ray/
    # xml/ooffice hors regime (< 2 % faux) inchanges.
    # slope=False = v7.3 exact.
    # Critique v7.4 : plancher de gain absolu (ne pas
    # payer un mode 11 plein pour < 512 octets), fenetres
    # 16 Kio pleines seulement, sz16 <= sz4 non
    # informatif (pas de pente nulle fabriquee).
    # L'estimation reste tres conservative (records :
    # 5 332 estimes, 102 reels, x52) : filtre, pas
    # predicteur. Seuil 2 % calibre sur ce seul cas,
    # decision non monotone a la frontiere assumee.
    if not slope or best_len >= 0.02 * len(data) \
            or len(data) < 131072 or best_len <= 512:
        return False
    ests = []
    for start, sz4 in sizes4:
        seg16 = data[start:start + 16384]
        if len(seg16) < 16384:
            continue
        sz16 = len(mode_column_compress(
            seg16, "full", strides=strides))
        if sz16 <= sz4:
            continue
        marg = (sz16 - sz4) / 12288
        ests.append(sz4 + marg * (len(data) - 4096))
    if len(ests) < 4:
        return False
    ests.sort()
    est = ests[len(ests) // 2]
    return est < 0.95 * best_len \
        and best_len - est > 512


def _lzma6_solid(data: bytes, litctx: bool = False,
                 twosolid: bool = False) -> bytes:
    """v7.1 : solide lzma-6, contexte litteral regle
    lc=4/lp=0/pb=0 quand le corps est du texte reconnu
    (>= 256 Kio, >= 90 % imprimable au sens
    _NON_PRINTABLE), sinon preset 6 par defaut
    (lc=3/lp=0/pb=2). Oracle71 (Silesia entiers) :
    gains texte dickens -5 608, reymont -1 376,
    nci -6 620, samba -7 604, webster -9 996 ;
    pertes xml +548 (texte, assumee), osdb +17 480
    (84,5 % imprimable au sens _NON_PRINTABLE, exclu),
    sao +224 192 et mozilla +313 108 (binaires,
    exclus) ; ooffice -6 456 manque (54,2 %
    imprimable, gain renonce). Seuil 90 % calibre
    entre samba (92,4 %) et osdb (84,5 %), porte
    256 Kio non calibree, lc+pb changes ensemble
    (attribution confondue, critique v7.1). Ce n'est
    pas "texte reconnu" au sens large : francais
    UTF-8 dense en accents mesure 85,9 % (octets de
    continuation 128-191 non imprimables), porte
    fermee malgre un gain lc4 mesure ; et un corps
    100 % imprimable a largeur fixe perd +8,8 % du
    solide (pb=0 detruit le contexte de position,
    critique v7.1) : remplacement heuristique sans
    comparaison des deux solides, regression hors
    corpus possible et non bornee au niveau candidat.
    Sites non couverts assumes : index non-split,
    dictionnaire front-code, dict/jetons du split,
    long_repeat brut, delta/conteneurs.
    L'echantillon ne predit pas le signe (dickens/
    reymont/samba echantillon >= defaut, plein
    gagnant) : reconnaissance texte, pas sonde.
    Flux XZ auto-descriptif : codec 9 inchange,
    decodeur inchange. litctx=False = preset 6
    exact (ablation v7.0)."""
    if litctx and len(data) >= 262144 and \
            len(data.translate(None, _NON_PRINTABLE)) \
            >= 0.90 * len(data):
        base = _lzma.compress(
            data, format=_lzma.FORMAT_XZ,
            filters=[{"id": _lzma.FILTER_LZMA2,
                      "preset": 6, "lc": 4, "lp": 0,
                      "pb": 0}])
    else:
        base = _lzma.compress(data, preset=6)
    if twosolid and 262144 <= len(data) <= 16777216:
        # v7.3 : comparaison bornee des deux solides.
        # Oracle72 : lc4/lp0/pb2 gagne souvent sur
        # non-texte (ooffice -8 616, osdb -7 884,
        # nci -5 708, webster -7 316) mais perd sao
        # +5 388 et un .so reel +4 900, et aucun
        # echantillon ne predit le signe : on paie le
        # second solide (256 Kio..16 Mio seulement,
        # sites deja couverts par litctx v7.1) et on
        # garde le plus petit reel, egalite = base.
        # Jamais pire que v7.1 en taille au niveau
        # solide ; cout = un lzma-6 supplementaire.
        # twosolid=False = v7.2/v7.1 exact.
        alt = _lzma.compress(
            data, format=_lzma.FORMAT_XZ,
            filters=[{"id": _lzma.FILTER_LZMA2,
                      "preset": 6, "lc": 4, "lp": 0,
                      "pb": 2}])
        if len(alt) < len(base):
            return alt
    return base


def _lzma6_upgrade_payload(fast_payload: bytes, ceiling=None,
                           litctx: bool = False,
                           twosolid: bool = False):
    """v4.8 : candidat noyau lzma-6 sur le corps deja
    transforme par le rapide (front-coding, BCJ, flux
    typés, ou brut tid 0). Le rapide choisit lzma-0 /
    zlib-6 pour la vitesse ; en auto, une sonde
    repartie 8x8 Kio sur le corps transforme compare
    le noyau actuel a lzma-6 (meme corps, comparaison
    juste) et le plein lzma-6 en un seul flux n'est
    paye que si le gain d'echantillon est >= 2 % et
    si l'estimation peut battre le meilleur candidat
    deja connu (ceiling, marge 20 % car la sonde
    sous-estime les matches longs, critique v4.8).
    Rendu seulement si gain final >= 1 % contre le
    payload rapide (le prix du codec 9 nouveau, que
    les anciens decodeurs ne lisent pas, ne se paie
    pas pour quelques octets) ; les anciens fichiers
    restent lisibles. Surf (tid 8) et cascade (tid 7)
    exclus explicitement. Les decisions de garde de
    l'auto restent sur le payload rapide v4.7, ce
    candidat ne sert que de valeur rendue/candidat
    (critique v4.8 : sinon regression +167 % mesuree
    sur stride+texte)."""
    if _lzma is None or len(fast_payload) < 3:
        return None
    tid, codec = fast_payload[0], fast_payload[1]
    if tid in (7, 8) or codec not in (2, 3, 7):
        return None
    pos = 2
    plen, pos = get_varint(fast_payload, pos)
    prefix = fast_payload[pos:pos + plen]
    pos += plen
    params = []
    for _ in range(4):
        v, pos = get_varint(fast_payload, pos)
        params.append(v)
    suffix_len, pos = get_varint(fast_payload, pos)
    body_len, pos = get_varint(fast_payload, pos)
    nblocks, pos = get_varint(fast_payload, pos)
    sizes = []
    for _ in range(nblocks):
        v, pos = get_varint(fast_payload, pos)
        sizes.append(v)
    comp, off = [], pos
    for s in sizes:
        comp.append(fast_payload[off:off + s])
        off += s
    transformed = b"".join(
        _codec_decompress(codec, c) for c in comp)
    if len(transformed) < 16384:
        return None
    if len(transformed) <= 65536:
        sample = transformed
    else:
        chunk = 8192
        step = (len(transformed) - chunk) // 7
        sample = b"".join(
            transformed[i * step:i * step + chunk]
            for i in range(8))
    cur = len(_codec_compress(codec, sample))
    samp6 = _lzma.compress(sample, preset=6)
    if len(samp6) >= 0.98 * cur:
        return None
    if ceiling is not None and sample is not transformed:
        est = len(fast_payload) * len(samp6) / cur
        if est >= 1.20 * ceiling:
            return None
    full = samp6 if sample is transformed else \
        _lzma6_solid(transformed, litctx, twosolid)
    out = bytearray([tid, 9])
    put_varint(out, len(prefix))
    out += prefix
    for p in params:
        put_varint(out, p)
    put_varint(out, suffix_len)
    put_varint(out, body_len)
    put_varint(out, 1)
    put_varint(out, len(full))
    out += full
    if len(out) >= 0.99 * len(fast_payload):
        return None
    return bytes(out)


def _surf_lzma6_candidate_payload(data: bytes, fast_payload: bytes,
                                  ceiling: int,
                                  litctx: bool = False,
                                  twosolid: bool = False):
    """v4.9 : candidat lzma-6 brut sonde quand le rapide
    est en surf (tid 8), exclu de l'upgrade v4.8 car ses
    segments sont deja des payloads complets. Segmenter
    detruit les repetitions longues entre segments :
    sur Silesia ooffice entier, surf 2 919 209 et bz2-9
    2 862 543 contre lzma-6 brut 2 426 816, et la sonde
    colonnes positive envoyait l'auto en tournoi Python
    (137 s mesures v4.8). Sonde repartie 8x8 Kio sur les
    donnees brutes ; le plein lzma-6 (tid 0 codec 9,
    format v4.8) n'est paye que si, sur le meme
    echantillon reparti 4x32 Kio, lzma-6 bat bz2-9 de
    >= 5 % et si l'estimation lineaire reste sous
    3x le meilleur candidat connu (ceiling) ; rendu
    seulement si le total reel bat 99 % de ce plafond.
    Critique v4.9 : l'extrapolation lineaire seule
    (8x8 Kio, seuil 95 % du plafond) ratait les
    repetitions longues visees (gradient+logs estime
    11 881, reel 2 532, candidat rejete) ; la
    comparaison sur echantillon commun, comme
    l'upgrade v4.8, voit le signal relatif. Un faux
    positif reste possible (plein paye puis rejete,
    temps seul). Jamais en effort rapide."""
    if _lzma is None or not fast_payload or fast_payload[0] != 8:
        return None
    if len(data) <= 131072:
        sample = data
    else:
        chunk = 32768
        sample = b"".join(
            data[min(int(len(data) * f), len(data) - chunk):
                 min(int(len(data) * f), len(data) - chunk) + chunk]
            for f in (0.0, 1 / 3, 2 / 3, 0.9))
    samp_lzma = len(_lzma.compress(sample, preset=6))
    if samp_lzma >= 0.95 * len(_bz2.compress(sample, 9)):
        return None
    est = samp_lzma / len(sample) * len(data)
    if est >= 3.0 * ceiling:
        return None
    full = _lzma6_solid(data, litctx, twosolid)
    out = bytearray([0, 9])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(full))
    out += full
    if len(out) >= 0.99 * ceiling:
        return None
    return bytes(out)


_DELTA_LAGS = tuple(range(1, 65))


def _xwide_delta_payload(data: bytes, ceiling: int, ws):
    """v5.6 : distances delta 257..1024, au-dela de la
    plage du filtre XZ (dist 1-256, man xz) : limite
    mesuree v5.5 (enregistrements stride 300 : auto
    450 851 contre lzma-6 brut 167 480, alors que le
    residu delta a la vraie distance rend 75 100).
    Transformee delta maison SWAR existante (tid 5,
    _delta_sub/_undelta_sub, aucun nouveau format :
    les anciens decodeurs lisent tid 5 + codec 9),
    noyau lzma-6 sur les residus. Sonde seulement
    quand les distances <= 256 ont echoue (jamais
    payee quand elles gagnent ; un melange ou <= 256
    gagne partiellement et 257..1024 gagnerait plus
    reste rate, limite assumee) : 768 distances sur
    1 fenetre de 2 Kio (< 256 Kio) ou 2 fenetres
    reparties de 2 Kio, pre-porte 0,68 ou pic relatif
    (score >= 0,55 et >= 2x la mediane, comme v5.5),
    re-score 32 Kio des 4 meilleures, porte finale
    0,70 ou pic confirme >= 0,55. Echantillon reparti
    32 Kio : delta (maison si > 256, XZ sinon) de la
    meilleure distance et ses diviseurs /2 /4 contre
    brut du meme echantillon, gain >= 10 % exige,
    extrapolation < 2x plafond, plein rendu seulement
    si total reel < 99 % du plafond (jamais pire en
    taille ; faux positif = temps seul)."""
    if ceiling <= 1024:
        return None
    # Critique v5.6 : deux fenetres aussi sous 256 Kio
    # (prefixe logs 10 k + stride 300 rate avec une
    # seule fenetre de tete).
    probe_ws = [data[:2048],
                data[len(data) * 2 // 3:
                     len(data) * 2 // 3 + 2048]]
    scores = {}
    for lag in range(257, 1025):
        small = tot = 0
        for w in probe_ws:
            if len(w) > lag:
                r = _swar_sub(w[lag:], w[:-lag])
                small += len(r.translate(
                    None, _SMALL_DELETE))
                tot += len(r)
        scores[lag] = small / tot if tot else 0.0
    ranked = sorted(scores.items(),
                    key=lambda kv: -kv[1])[:4]
    ordered = sorted(scores.values())
    median = ordered[len(ordered) // 2]
    # Critique v5.6 : plancher pic 0,55 calibre sur
    # derive 0..28 ; derive 0..40 (score 0,429, ratio
    # 3,3x la mediane, oracle -31 %) etait rejete.
    # Pic admis aussi des 0,40 si ratio >= 2,5 (sao
    # Silesia 0,392/2,88 reste sous le plancher).
    peak = bool(ranked and median > 0 and (
        (ranked[0][1] >= 0.55
         and ranked[0][1] >= 2.0 * median)
        or (ranked[0][1] >= 0.40
            and ranked[0][1] >= 2.5 * median)))
    if not ranked or (ranked[0][1] < 0.68 and not peak):
        return None
    full_scores = {}
    for lag, _pre in ranked:
        small = tot = 0
        for w in ws:
            if len(w) > lag:
                r = _swar_sub(w[lag:], w[:-lag])
                small += len(r.translate(
                    None, _SMALL_DELETE))
                tot += len(r)
        full_scores[lag] = small / tot if tot else 0.0
    best_lag, best_score = max(
        full_scores.items(), key=lambda kv: kv[1])
    if best_score < 0.70 and not (peak and best_score >= 0.40):
        return None
    sample = b"".join(_windows(data, 32768))
    plain = len(_lzma.compress(sample, preset=6))
    # Critique v5.6 : le meilleur lag peut etre un
    # multiple 3x de la periode (melange 300+128 :
    # 900 devant 300, diviseurs /2 /4 = 450/225, vraie
    # periode absente, gain entier rate). Echantillonner
    # les 4 lags re-scores et les diviseurs /2 /3 /4
    # du meilleur, plafond 6 comme le chemin <= 256.
    dists = [best_lag]
    for lag, _sc in sorted(full_scores.items(),
                           key=lambda kv: -kv[1]):
        if lag not in dists:
            dists.append(lag)
    for div in (2, 3, 4):
        if best_lag % div == 0:
            d = best_lag // div
            if d >= 1 and d not in dists:
                dists.append(d)
    dists = dists[:6]
    best = None
    for dist in dists:
        if dist <= 256:
            ln = len(_lzma.compress(
                sample, format=_lzma.FORMAT_XZ,
                filters=[{"id": _lzma.FILTER_DELTA,
                          "dist": dist},
                         {"id": _lzma.FILTER_LZMA2,
                          "preset": 6}]))
        else:
            ln = len(_lzma.compress(
                _delta_sub(sample, dist), preset=6))
        if best is None or ln < best[0]:
            best = (ln, dist)
    # Critique v5.6 : porte echantillon aussi contre le
    # plafond (bruit 30 % : ratio 0,908 contre brut
    # rejete alors que l'oracle bat le plafond stocke
    # de 30 % ; l'extrapolation tranche).
    if best is None or (best[0] >= 0.90 * plain
                        and best[0] / len(sample) * len(data)
                        >= 0.90 * ceiling):
        return None
    if best[0] / len(sample) * len(data) >= 2.0 * ceiling:
        return None
    dist = best[1]
    if dist <= 256:
        full = _lzma.compress(
            data, format=_lzma.FORMAT_XZ,
            filters=[{"id": _lzma.FILTER_DELTA,
                      "dist": dist},
                     {"id": _lzma.FILTER_LZMA2,
                      "preset": 6}])
        out = bytearray([0, 10])
        put_varint(out, 0)
        put_varint(out, dist)
        for _ in range(3):
            put_varint(out, 0)
    else:
        full = _lzma.compress(
            _delta_sub(data, dist), preset=6)
        out = bytearray([5, 9])
        put_varint(out, 0)
        put_varint(out, dist)
        for _ in range(3):
            put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(full))
    out += full
    if len(out) >= 0.99 * ceiling:
        return None
    return bytes(out)


def _delta_lzma_candidate_payload(data: bytes, ceiling: int,
                                  wide: bool = True,
                                  xwide: bool = True):
    """v5.0 : candidat filtre delta XZ (distance = periode
    d'enregistrement/canal) + lzma-6, sonde en deux temps.
    Le filtre delta est connu (man xz : dist = octets par
    pixel ; Python lzma FILTER_DELTA) mais les presets ne
    l'essaient jamais : sur records 12 octets melanges a
    des logs, l'auto v4.9 rendait 27 798 la ou delta dist
    24 rend ~2 504 (les compteurs deviennent constants a
    distance une periode, les logs restent compressibles).
    Reconnaissance rapide, pas de tournoi : 1) taux de
    residus petits (SWAR, 4 fenetres, 32 Kio) pour 14
    distances 1..64 toutes scorees (critique v5.0 :
    periodes 7/9/11/13/36/96 ratees par la liste de 14),
    porte >= 0,70 ou pic large v5.5 (texte/code ~0,68 a distance 1
    rejetes sans payer d'echantillon, sao 0,19 / osdb
    0,44 / aleatoire ~0,13 aussi ; records 0,999,
    logs+records 0,815, mr Silesia 0,902, gradient 1D
    distance 1 assumee) ; structure absente des
    fenetres = faux negatif assume, pas de regression ;
    2) echantillon reparti 32 Kio en lzma-6 (lzma-0
    classait mal les distances : 24 pire sur echantillon
    preset 0, meilleur en plein preset 6), delta des
    2 meilleures distances et leurs diviseurs contre
    brut du meme echantillon, gain >= 10 % exige (texte/
    code : delta perd sur l'echantillon, rejete ; mr
    Silesia ratio 0,97 rejete, bz2 reste devant de toute
    facon). Plein lzma-6 seulement ensuite, rendu
    seulement si total reel < 99 % du plafond connu
    (jamais pire en taille ; faux positif = temps seul).
    Payload tid 0 codec 10, params[0] = distance.
    Jamais en effort rapide."""
    if _lzma is None or len(data) < 16384:
        return None
    ws = _windows(data, 32768)
    scores = {}
    for lag in _DELTA_LAGS:
        small = tot = 0
        for w in ws:
            if len(w) > lag:
                r = _swar_sub(w[lag:], w[:-lag])
                small += len(r.translate(None, _SMALL_DELETE))
                tot += len(r)
        scores[lag] = small / tot if tot else 0.0
    wide_peak = False
    wide_best = None
    # Critique v5.5 : plafond minuscule (texte repete,
    # 245 octets) : aucun candidat delta+lzma-6 ne peut
    # passer sous 99 % du plafond, ne pas payer la sonde.
    if wide and ceiling > 1024:
        # v5.5 : distances larges 65..256 (plage complete
        # du filtre delta XZ, man xz dist 1-256 ; v5.0
        # s'arretait a 64, aveugle aux enregistrements
        # larges / lignes d'image > 64 octets). Sonde en
        # deux temps pour la vitesse : 192 distances sur
        # 8 Kio repartis (~15-20 ms mesures), re-score
        # complet 32 Kio des 4 meilleures seulement si la
        # pre-porte 0,68 passe (porte finale 0,70 inchangee
        # sur le score complet ; un faux negatif de
        # pre-porte rend le comportement v5.4, jamais pire).
        ws_small = _windows(data, 8192)
        wide_scores = {}
        for lag in range(65, 257):
            small = tot = 0
            for w in ws_small:
                if len(w) > lag:
                    r = _swar_sub(w[lag:], w[:-lag])
                    small += len(r.translate(
                        None, _SMALL_DELETE))
                    tot += len(r)
            wide_scores[lag] = small / tot if tot else 0.0
        ranked = sorted(wide_scores.items(),
                        key=lambda kv: -kv[1])[:4]
        # Heterogene large+logs mesure : score complet
        # 0,62-0,69 (< porte 0,70) mais pic relatif net
        # (meilleur/mediane des scores larges = 3,05,
        # contre <= 1,64 sur texte/code/Silesia mesures
        # hors sao 2,8 a score 0,38) et echantillon delta
        # 3 884 contre 6 428 brut. Pic large = score
        # >= 0,60 et ratio >= 2 : admis a l'echantillon
        # meme sous 0,70 (l'echantillon et le plafond
        # tranchent ensuite, jamais pire en taille).
        ordered = sorted(wide_scores.values())
        wide_median = ordered[len(ordered) // 2]
        wide_peak = bool(
            ranked and ranked[0][1] >= 0.55
            and wide_median > 0
            and ranked[0][1] >= 2.0 * wide_median)
        if ranked and (ranked[0][1] >= 0.68 or wide_peak):
            for lag, _pre in ranked:
                small = tot = 0
                for w in ws:
                    if len(w) > lag:
                        r = _swar_sub(w[lag:], w[:-lag])
                        small += len(r.translate(
                            None, _SMALL_DELETE))
                        tot += len(r)
                scores[lag] = small / tot if tot else 0.0
            wide_best = max(
                ((lag, scores[lag]) for lag, _p in ranked
                 if lag in scores),
                key=lambda kv: kv[1], default=None)
            # Seuil complet 0,55 (critique v5.5 : pas de
            # derive uniforme 0..28 -> score 0,586 mais
            # entropie residu ~4,9 bits, gain delta reel ;
            # l'echantillon et le plafond restent juges).
            wide_peak = bool(
                wide_peak and wide_best
                and wide_best[1] >= 0.55)
    top = sorted(scores.items(), key=lambda kv: -kv[1])[:2]
    if not top or (top[0][1] < 0.70 and not wide_peak):
        # v5.6 : distances 257..1024 seulement ici, quand
        # <= 256 a echoue (ablation xwide=False = v5.5).
        if xwide:
            return _xwide_delta_payload(data, ceiling, ws)
        return None
    sample = b"".join(_windows(data, 32768))
    plain = len(_lzma.compress(sample, preset=6))
    # Les multiples de la periode scorent aussi haut que
    # la periode (48 pour des records de 12/24) et
    # l'echantillon peut preferer le multiple alors que
    # le plein prefere la periode : essayer aussi les
    # diviseurs par 2 des deux meilleures distances.
    dists = []
    if wide and wide_best:
        # Critique v5.5 : la meilleure distance large est
        # toujours echantillonnee (deux lags etroits
        # pouvaient l'ecarter du top-2, image lisse), et
        # diviseurs en chaine (256->128->64, 192->96->48) ;
        # primaires d'abord, puis moities, puis quarts,
        # cap 6 a l'echantillon. Ablation wide=False :
        # construction v5.4 inchangee ci-dessous.
        primaries = [d for d, _sc in top] + [wide_best[0]]
        for div in (1, 2, 4):
            for dist in primaries:
                d = dist // div if dist % div == 0 else dist
                if div == 1:
                    d = dist
                if d >= 1 and d not in dists:
                    dists.append(d)
    else:
        for dist, _score in top:
            for d in (dist, dist // 2 if dist % 2 == 0 else dist):
                if d >= 1 and d not in dists:
                    dists.append(d)
    best = None
    for dist in dists[:6]:
        ln = len(_lzma.compress(
            sample, format=_lzma.FORMAT_XZ,
            filters=[{"id": _lzma.FILTER_DELTA, "dist": dist},
                     {"id": _lzma.FILTER_LZMA2, "preset": 6}]))
        if best is None or ln < best[0]:
            best = (ln, dist)
    if best is None or best[0] >= 0.90 * plain:
        # Critique v5.6 : repli xwide (fraction25 :
        # lag 50 des logs passait la porte, candidat
        # rejete, stride 300 jamais sonde).
        return (_xwide_delta_payload(data, ceiling, ws)
                if xwide else None)
    # Critique v5.0 : ne pas payer le plein lzma-6 si
    # l'extrapolation de l'echantillon depasse deja
    # 2x le plafond (marge large : logs+records estime
    # 18 573 pour 2 504 reels, l'echantillon fenetre
    # surestime ; un faux positif sous 2x reste possible,
    # temps seul).
    if best[0] / len(sample) * len(data) >= 2.0 * ceiling:
        return (_xwide_delta_payload(data, ceiling, ws)
                if xwide else None)
    dist = best[1]
    full = _lzma.compress(
        data, format=_lzma.FORMAT_XZ,
        filters=[{"id": _lzma.FILTER_DELTA, "dist": dist},
                 {"id": _lzma.FILTER_LZMA2, "preset": 6}])
    out = bytearray([0, 10])
    put_varint(out, 0)
    put_varint(out, dist)
    for _ in range(3):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(full))
    out += full
    if len(out) >= 0.99 * ceiling:
        return (_xwide_delta_payload(data, ceiling, ws)
                if xwide else None)
    return bytes(out)


def _long_repeat_candidate_payload(data: bytes, ceiling: int,
                                   existing=()):
    """v5.2 : candidat lzma-6 brut a dictionnaire large,
    sonde par repetitions exactes longue distance.
    Constat v5.1 : copie affine geante + repetition
    exacte a 2 Mio rendue stockee (2 597 160) la ou
    lzma-6 brut rend 2 097 964 (-19 %) : bz2-9 (blocs
    900 Kio) et le rapide (fenetres courtes) sont
    aveugles aux repetitions au-dela de ~1 Mio, et la
    sonde echantillon v4.9 ne les voit pas non plus
    (mesure : nci/webster, lzma-6/bz2-9 = 1,09-1,14
    sur echantillons repartis et contigus 4 Mio alors
    que le plein lzma-6 gagne ; payer le plein partout
    couterait 12-43 s pour -0,2 a -1,9 %, refuse).
    Reconnaissance rapide type zstd --long / dedup
    (recherche C bytes.find, insensible au decalage,
    contrairement aux blocs haches alignes mesures
    aveugles apres un decalage de 1 234 octets) :
    31 positions reparties, aiguilles de 1 Kio
    cherchees a distance >= 1 Mio en arriere. Porte :
    >= 2 hits (critique v5.2 : la fraction >= 6 %
    d'abord annoncee etait redondante, 2/31 = 6,45 % ;
    le vrai seuil est 2 hits quelle que soit la
    taille). Affine decalee 6/19, libc+bash+libc
    construit depuis fichiers reels 11/26, Silesia
    entiers 0 hit sur les 12 fichiers. Cout sonde
    reellement paye sur Silesia 5-152 ms pour zero
    gain (11/12 fichiers, plafond > 8 %) ; nci
    (~304 ms en isolation) n'est jamais sonde, son
    plafond bz2 vaut 5,4 % <= 8 % (porte plafond
    avant sonde). Critique v5.2 : si surf ou
    l'upgrade tid 0 a deja calcule le meme plein
    lzma-6 brut (fichier <= 8 Mio, payload identique
    octet pour octet mesure), ne pas le repayer ;
    au-dela de 8 Mio le dictionnaire 64 Mio peut
    encore battre le dict 8 Mio, candidat garde.
    Plein lzma-6 seulement ensuite, diction-
    naire 64 Mio si fichier > 8 Mio (repetition a
    21 Mio captee, mesure ; decodeur codec 9 existant,
    flux auto-descriptif), rendu seulement si total
    reel < 99 % du plafond connu (jamais pire que ce
    plafond ; faux positif = temps seul). Le candidat
    est exclu de l'ensemble fort du budget tournoi
    v5.1 (critique v5.2 : engage seul, il sautait le
    BWT et rendait +6,25 % hors defaut). Jamais en
    effort rapide."""
    if _lzma is None or len(data) < 1310720:
        return None
    if len(data) <= 8388608 and any(
            len(p) > 1 and p[0] == 0 and p[1] == 9
            for p in existing):
        return None
    if ceiling <= 0.08 * len(data):
        return None
    hits = tot = 0
    for k in range(1, 32):
        pos = len(data) * k // 32
        if pos < 1048576 + 1024:
            continue
        tot += 1
        if data.find(data[pos:pos + 1024],
                     0, pos - 1048576 + 1024) >= 0:
            hits += 1
    if hits < 2 or not tot:
        return None
    if len(data) > 8388608:
        full = _lzma.compress(
            data, format=_lzma.FORMAT_XZ,
            filters=[{"id": _lzma.FILTER_LZMA2,
                      "preset": 6,
                      "dict_size": 67108864}])
    else:
        full = _lzma.compress(data, preset=6)
    out = bytearray([0, 9])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(full))
    out += full
    if len(out) >= 0.99 * ceiling:
        return None
    return bytes(out)



# v5.7 : conteneur ZIP/gzip. Les classiques (et le rapide
# v1.5, genre deja-compresse) stockent un ZIP/gzip tel
# quel : le deflate interne (fenetre 32 Kio, niveau 6 le
# plus souvent) est le plafond. On deballe : squelette
# verbatim (en-tetes locaux, repertoire central, queues)
# + contenus bruts des flux deflate que zlib sait
# reproduire a l'octet pres (niveau/memLevel verifies
# par recompression, abandon des la premiere divergence),
# le tout en solide sous lzma-6. Un flux non reproductible
# (autre implémentation deflate, flushs intermediaires,
# chiffre) reste litteral dans le squelette : jamais de
# reconstruction approximative, le retour est exact ou le
# candidat n'existe pas. Famille connue (recompression
# de conteneur, type precomp), nouveaute non demontree.
_DEFLATE_PARAMS = ((6, 8, 0), (9, 8, 0), (1, 8, 0),
                   (6, 9, 0), (9, 9, 0), (1, 9, 0),
                   (2, 8, 0), (3, 8, 0), (4, 8, 0),
                   (5, 8, 0), (7, 8, 0), (8, 8, 0),
                   (0, 8, 0),
                   # v5.8 codes 14-16 : Z_FILTERED (libpng),
                   # essayes seulement pour PNG (filtered=True)
                   # pour garder l'ablation v5.7 exacte.
                   (6, 8, 1), (9, 8, 1), (1, 8, 1))


def _deflate_reproduce(raw: bytes, payload: bytes, hint=None,
                       filtered=False):
    """Code (index+1 dans _DEFLATE_PARAMS) si zlib
    reproduit payload exactement depuis raw, sinon 0.
    Comparaison en flux : abandon a la premiere
    divergence (une autre implementation deflate diverge
    des les premiers blocs, cout quasi nul). Niveaux
    6/9/1 toujours essayes (defauts Python/Java, gzip -9,
    gzip -1) ; les autres seulement sur <= 2 Mio."""
    order = list(range(len(_DEFLATE_PARAMS)))
    if not filtered:
        order = [i for i in order
                 if _DEFLATE_PARAMS[i][2] == 0]
    else:
        # PNG : defauts Pillow/zlib (6,0) et libpng
        # filtre (6,1) d'abord, puis 9/1 des deux
        # strategies, le reste ensuite.
        head = [(6, 8, 0), (6, 8, 1), (9, 8, 0),
                (1, 8, 0), (9, 8, 1), (1, 8, 1)]
        first = [_DEFLATE_PARAMS.index(h) for h in head]
        order = first + [i for i in order
                         if i not in first]
    if hint in (6, 9, 1):
        # Critique v5.8 V2 : restreindre a order (deja
        # sans Z_FILTERED hors PNG), sinon l'ablation
        # conteneur gzip n'est plus v5.7 exacte.
        first = [i for i in order
                 if _DEFLATE_PARAMS[i][0] == hint]
        order = first + [i for i in order if i not in first]
    if len(raw) > 2097152:
        order = [i for i in order
                 if _DEFLATE_PARAMS[i][0] in (6, 9, 1)
                 and _DEFLATE_PARAMS[i][1] == 8]
    for idx in order:
        level, mem, strat = _DEFLATE_PARAMS[idx]
        co = zlib.compressobj(level, zlib.DEFLATED, -15,
                              mem, strat)
        pos = 0
        ok = True
        for off in range(0, len(raw), 262144):
            out = co.compress(raw[off:off + 262144])
            if payload[pos:pos + len(out)] != out:
                ok = False
                break
            pos += len(out)
        if ok:
            out = co.flush()
            if payload[pos:] == out:
                return idx + 1
    return 0


# --- v6.0 : en-tetes deflate seuls (codes segment
# 101+code parametre). Constat mesure : certains flux
# non reproductibles a l'octet pres (clash-war.zip reel,
# changelog.gz systeme, gzip -9/-1) ont exactement la
# meme sequence de tokens (litteraux/matches) qu'une
# recompression zlib aux parametres usuels ; seuls les
# en-tetes de blocs (arbres Huffman dynamiques, decoupage
# en blocs) different, parce que l'encodeur d'origine
# (gzip, Java, autre zlib) construit ses arbres
# autrement. Preflate stocke texte clair + corrections
# de tokens ; ici les corrections de tokens sont nulles
# par construction, on ne stocke que le texte clair
# (deja stocke par v5.7-v5.9) + les en-tetes originaux
# (quelques centaines d'octets), et le decodeur
# re-emet les tokens predits sous les en-tetes
# originaux. Verification exacte a la compression :
# re-encodage == payload, sinon litteral. Les flux
# d'une autre implementation (libdeflate/zopfli :
# deps.png, logo2.png mesures) ont des tokens differents
# et restent litteraux : corrections completes hors
# perimetre. Famille preflate/precomp connue, nouveaute
# non demontree.

_DEFLATE_LBASE = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15,
                  17, 19, 23, 27, 31, 35, 43, 51, 59,
                  67, 83, 99, 115, 131, 163, 195, 227,
                  258)
_DEFLATE_LEXT = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1,
                 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4,
                 5, 5, 5, 5, 0)
_DEFLATE_DBASE = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33,
                  49, 65, 97, 129, 193, 257, 385, 513,
                  769, 1025, 1537, 2049, 3073, 4097,
                  6145, 8193, 12289, 16385, 24577)
_DEFLATE_DEXT = (0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4,
                 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10,
                 10, 11, 11, 12, 12, 13, 13)
_DEFLATE_CLORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5,
                    11, 4, 12, 3, 13, 2, 14, 1, 15)
_DEFLATE_HDR_BASE = 100
# v7.5 critique : budget global de tokens visites par
# les parses header-only "big" (>= 1 Mio) pour un
# fichier, pose par compress() ; None = pas de budget
# (appels directs). Borne le cout d'un conteneur
# crafté multi-entrees non concordantes.
import contextvars as _contextvars
_BIG_TOKEN_BUDGET = _contextvars.ContextVar(
    "n3_big_token_budget", default=None)


def _deflate_rev(v, n):
    r = 0
    for _ in range(n):
        r = (r << 1) | (v & 1)
        v >>= 1
    return r


def _deflate_codes(lengths):
    """Codes canoniques [(code, longueur) ou None] ou
    None si sur-souscrit. Les codes incomplets (cas
    deflate legal : un seul code distance) sont acceptes
    tels quels : l'assignation canonique est la meme a
    la re-emission."""
    if not lengths or max(lengths) > 15 \
            or min(lengths) < 0:
        return None
    maxl = max(lengths)
    bl = [0] * (maxl + 1)
    for l in lengths:
        if l:
            bl[l] += 1
    left = 1
    for bits in range(1, maxl + 1):
        left <<= 1
        left -= bl[bits]
        if left < 0:
            return None  # sur-souscrit
    # Critique v6.0 : code incomplet seulement si un
    # seul symbole est code (exception deflate du code
    # distance unique) ; aucun symbole code = invalide.
    if sum(bl) == 0 or (left > 0 and sum(bl) != 1
                        and lengths != [5] * 30):
        # [5]*30 = arbre distance statique deflate,
        # incomplet par construction (30 codes 5 bits).
        return None
    code = 0
    nextc = [0] * (maxl + 2)
    for bits in range(1, maxl + 1):
        code = (code + bl[bits - 1]) << 1
        nextc[bits] = code
    out = [None] * len(lengths)
    for sym, l in enumerate(lengths):
        if l:
            out[sym] = (nextc[l], l)
            nextc[l] += 1
    return out


def _deflate_rcodes(lengths):
    """Codes canoniques bits renverses (prets a emettre
    en LSB d'abord), ou None. Critique v6.0 : evite un
    renversement par token a la re-emission."""
    codes = _deflate_codes(lengths)
    if codes is None:
        return None
    return [None if cl is None
            else (_deflate_rev(cl[0], cl[1]), cl[1])
            for cl in codes]


_DEFLATE_DSYM = [None] * 32769
for _ds in range(30):
    for _d in range(_DEFLATE_DBASE[_ds],
                    _DEFLATE_DBASE[_ds]
                    + (1 << _DEFLATE_DEXT[_ds])):
        _DEFLATE_DSYM[_d] = _ds
del _ds, _d


def _deflate_table(lengths):
    codes = _deflate_codes(lengths)
    if codes is None:
        return None, 0
    tab = {}
    for sym, cl in enumerate(codes):
        if cl:
            tab[(cl[1], _deflate_rev(cl[0], cl[1]))] = sym
    return tab, (max(lengths) if lengths else 0)


class _DeflateBitReader:
    __slots__ = ("d", "pos", "acc", "nbits")

    def __init__(self, d):
        self.d = d
        self.pos = 0
        self.acc = 0
        self.nbits = 0

    def get(self, n):
        while self.nbits < n:
            if self.pos >= len(self.d):
                raise ValueError("deflate tronque")
            self.acc |= self.d[self.pos] << self.nbits
            self.pos += 1
            self.nbits += 8
        v = self.acc & ((1 << n) - 1) if n else 0
        self.acc >>= n
        self.nbits -= n
        return v

    def align(self):
        # Critique v6.0 : bits de padding non nuls avant
        # un bloc stocke = non re-emettable, rejeter.
        drop = self.nbits % 8
        if self.acc & ((1 << drop) - 1):
            raise ValueError("padding non nul")
        self.acc >>= drop
        self.nbits -= drop


def _deflate_huff_decode(br, tab, maxl):
    code = 0
    for l in range(1, maxl + 1):
        code |= br.get(1) << (l - 1)
        s = tab.get((l, code))
        if s is not None:
            return s
    raise ValueError("code Huffman invalide")


def _deflate_parse_slow(payload: bytes, raw_len: int,
                   max_tokens=None, expected=None,
                   counter=None):
    """(tokens, blocs) ou None. Token = (genre, valeur,
    distance, symbole longueur) ; genre 0 litteral,
    1 match. Bloc = dict bfinal/btype/ntok (+ en-tete
    dynamique). Le texte reconstruit doit faire
    exactement raw_len (borne anti-bombe pendant le
    parse) ; l'appelant compare au texte attendu.
    Padding final non nul ou octets trainants : None
    (la re-emission ne saurait pas les reproduire)."""
    br = _DeflateBitReader(payload)
    toks = []
    blocks = []
    plain_len = 0
    # v7.5 critique : expected = comparaison token par
    # token en flux, abandon au premier ecart, rien
    # n'est stocke (une seule liste de tokens en
    # memoire, cas non concordant borne au premier
    # desaccord). counter[0] compte les tokens visites
    # (budget global par fichier).
    def emit(tok):
        if counter is not None:
            counter[0] += 1
        if expected is not None:
            i = emit.i
            emit.i = i + 1
            if i >= len(expected) or expected[i] != tok:
                raise ValueError("token different")
        else:
            toks.append(tok)
    emit.i = 0
    try:
        while True:
            bfinal = br.get(1)
            btype = br.get(2)
            blk = {"bfinal": bfinal, "btype": btype,
                   "ntok": 0}
            if btype == 0:
                br.align()
                v = br.get(32)
                ln = v & 0xFFFF
                if (v >> 16) != (ln ^ 0xFFFF):
                    return None
                blk["len"] = ln
                for _ in range(ln):
                    emit((0, br.get(8), 0, 0))
                blk["ntok"] = ln
                plain_len += ln
            elif btype in (1, 2):
                if btype == 1:
                    litlen = [8] * 144 + [9] * 112 \
                        + [7] * 24 + [8] * 8
                    distlen = [5] * 30
                else:
                    hlit = br.get(5) + 257
                    hdist = br.get(5) + 1
                    hclen = br.get(4) + 4
                    cl = [0] * 19
                    clraw = []
                    for i in range(hclen):
                        v = br.get(3)
                        cl[_DEFLATE_CLORDER[i]] = v
                        clraw.append(v)
                    ct, cm = _deflate_table(cl)
                    if ct is None or not cm:
                        return None
                    lengths = []
                    ops = []
                    while len(lengths) < hlit + hdist:
                        s = _deflate_huff_decode(
                            br, ct, cm)
                        if s < 16:
                            lengths.append(s)
                            ops.append((s, 0))
                        elif s == 16:
                            if not lengths:
                                return None
                            r = br.get(2) + 3
                            lengths += [lengths[-1]] * r
                            ops.append((16, r))
                        elif s == 17:
                            r = br.get(3) + 3
                            lengths += [0] * r
                            ops.append((17, r))
                        else:
                            r = br.get(7) + 11
                            lengths += [0] * r
                            ops.append((18, r))
                    if len(lengths) != hlit + hdist:
                        return None
                    litlen = lengths[:hlit]
                    distlen = lengths[hlit:]
                    blk.update(hlit=hlit, hdist=hdist,
                               hclen=hclen, cl=cl,
                               clraw=clraw, ops=ops)
                blk["litlen"] = litlen
                blk["distlen"] = distlen
                lt, lm = _deflate_table(litlen)
                if lt is None or not lm:
                    return None
                if any(distlen):
                    dt, dm = _deflate_table(distlen)
                    if dt is None:
                        return None
                else:
                    dt, dm = None, 0
                while True:
                    s = _deflate_huff_decode(br, lt, lm)
                    if s < 256:
                        emit((0, s, 0, 0))
                        blk["ntok"] += 1
                        plain_len += 1
                    elif s == 256:
                        break
                    else:
                        e = _DEFLATE_LEXT[s - 257]
                        ev = br.get(e) if e else 0
                        length = _DEFLATE_LBASE[s - 257] \
                            + ev
                        if dt is None:
                            return None
                        ds = _deflate_huff_decode(
                            br, dt, dm)
                        if ds >= 30:
                            return None
                        de = _DEFLATE_DEXT[ds]
                        dv = br.get(de) if de else 0
                        dist = _DEFLATE_DBASE[ds] + dv
                        if dist > plain_len:
                            return None
                        emit((1, length, dist, s))
                        blk["ntok"] += 1
                        plain_len += length
                    if plain_len > raw_len:
                        return None
                    if max_tokens is not None and \
                            (len(toks) if expected is None
                             else emit.i) > max_tokens:
                        return None
            else:
                return None  # btype 3 reserve
            if plain_len > raw_len:
                return None
            blocks.append(blk)
            if len(blocks) > 100000:
                return None
            if bfinal:
                break
    except (ValueError, IndexError):
        return None
    if plain_len != raw_len or br.acc != 0 \
            or br.pos != len(payload):
        return None
    if expected is not None and emit.i != len(expected):
        return None
    return toks, blocks



# --- v7.6 : parse deflate rapide (table de consultation
# 10 bits + remplissage bulk du registre de bits).
# Oracle 2027-01-02, corrige apres critique (premier
# oracle bugue, hash de segment a poids absolu) : samba
# ne diverge de la prediction zlib-6 que de 6 segments /
# 6 tokens reels contre 24 predits (premier ecart token
# 1 574 993) ; sao/x-ray sont exacts niveau 6. D'ou
# v7.6 en deux switches separes : corrections bornees
# ci-dessous et parse rapide ici (le parse bit a bit
# v6.0 coutait l'essentiel des 7-54 s de decompression
# header-only v7.5 ; mesure bout-en-bout dans
# corr76_results.md). Meme contrat que
# _deflate_parse_slow (tokens, blocs, bornes, rejets),
# tailles identiques par construction ; ablation
# fast_parse_candidate=False = parse v7.5 exact.
# Famille connue (tables Huffman), nouveaute non
# demontree.
_FAST_PARSE = _contextvars.ContextVar(
    "n3_fast_parse", default=True)


# Critique v7.6 : cache borne des tables (les tables
# statiques etaient reconstruites a chaque bloc ; un
# flux a nombreux petits blocs rendait le parse rapide
# plus lent que le lent, mesure 1,27x). Cle = longueurs
# exactes + peek ; purge complete a 128 entrees.
_FAST_TABLE_CACHE = {}


def _deflate_fast_table(lengths, peek):
    """(table peek bits [sym<<4|longueur ou -1], codes
    longs {(longueur, code renverse): sym}, longueur
    max) ou None si arbre invalide (meme validation
    que _deflate_codes)."""
    key = (bytes(lengths), peek)
    got = _FAST_TABLE_CACHE.get(key, False)
    if got is not False:
        return got
    codes = _deflate_codes(lengths)
    if codes is None:
        result = None
    else:
        tab = [-1] * (1 << peek)
        slow = {}
        for sym, cl in enumerate(codes):
            if not cl:
                continue
            rev = _deflate_rev(cl[0], cl[1])
            if cl[1] <= peek:
                packed = (sym << 4) | cl[1]
                for v in range(rev, 1 << peek,
                               1 << cl[1]):
                    tab[v] = packed
            else:
                slow[(cl[1], rev)] = sym
        result = (tab, slow,
                  max(lengths) if lengths else 0)
    if len(_FAST_TABLE_CACHE) >= 128:
        _FAST_TABLE_CACHE.clear()
    _FAST_TABLE_CACHE[key] = result
    return result


def _deflate_parse_fast(payload: bytes, raw_len: int,
                        max_tokens=None, expected=None,
                        counter=None):
    """Meme contrat que _deflate_parse_slow."""
    d = payload
    n = len(d)
    pos = 0
    acc = 0
    nbits = 0
    toks = []
    blocks = []
    plain_len = 0
    emit_i = 0
    exp = expected
    cnt = counter
    try:
        while True:
            while nbits < 3 and pos < n:
                acc |= d[pos] << nbits
                pos += 1
                nbits += 8
            if nbits < 3:
                return None
            bfinal = acc & 1
            btype = (acc >> 1) & 3
            acc >>= 3
            nbits -= 3
            blk = {"bfinal": bfinal, "btype": btype,
                   "ntok": 0}
            if btype == 0:
                drop = nbits % 8
                if acc & ((1 << drop) - 1):
                    return None
                acc >>= drop
                nbits -= drop
                while nbits < 32 and pos < n:
                    acc |= d[pos] << nbits
                    pos += 1
                    nbits += 8
                if nbits < 32:
                    return None
                v = acc & 0xFFFFFFFF
                acc >>= 32
                nbits -= 32
                ln = v & 0xFFFF
                if (v >> 16) != (ln ^ 0xFFFF):
                    return None
                blk["len"] = ln
                for _ in range(ln):
                    while nbits < 8 and pos < n:
                        acc |= d[pos] << nbits
                        pos += 1
                        nbits += 8
                    if nbits < 8:
                        return None
                    tok = (0, acc & 255, 0, 0)
                    acc >>= 8
                    nbits -= 8
                    if cnt is not None:
                        cnt[0] += 1
                    if exp is not None:
                        if emit_i >= len(exp) \
                                or exp[emit_i] != tok:
                            raise ValueError(
                                "token different")
                        emit_i += 1
                    else:
                        toks.append(tok)
                blk["ntok"] = ln
                plain_len += ln
            elif btype in (1, 2):
                if btype == 1:
                    litlen = [8] * 144 + [9] * 112 \
                        + [7] * 24 + [8] * 8
                    distlen = [5] * 30
                else:
                    def get(n_):
                        nonlocal acc, nbits, pos
                        while nbits < n_ and pos < n:
                            acc |= d[pos] << nbits
                            pos += 1
                            nbits += 8
                        if nbits < n_:
                            raise ValueError(
                                "deflate tronque")
                        v_ = acc & ((1 << n_) - 1) \
                            if n_ else 0
                        acc >>= n_
                        nbits -= n_
                        return v_

                    hlit = get(5) + 257
                    hdist = get(5) + 1
                    hclen = get(4) + 4
                    cl = [0] * 19
                    clraw = []
                    for i in range(hclen):
                        v = get(3)
                        cl[_DEFLATE_CLORDER[i]] = v
                        clraw.append(v)
                    ct = _deflate_fast_table(cl, 7)
                    if ct is None or not ct[2]:
                        return None
                    ctab, cslow, cmax = ct
                    lengths = []
                    ops = []
                    while len(lengths) < hlit + hdist:
                        while nbits < 7 and pos < n:
                            acc |= d[pos] << nbits
                            pos += 1
                            nbits += 8
                        e = ctab[acc & 127]
                        if e >= 0:
                            l_ = e & 15
                            if l_ > nbits:
                                return None
                            acc >>= l_
                            nbits -= l_
                            s = e >> 4
                        else:
                            code = 0
                            s = None
                            for l_ in range(1, cmax + 1):
                                code |= get(1) << (l_ - 1)
                                s = cslow.get((l_, code))
                                if s is not None:
                                    break
                            if s is None:
                                return None
                        if s < 16:
                            lengths.append(s)
                            ops.append((s, 0))
                        elif s == 16:
                            if not lengths:
                                return None
                            r = get(2) + 3
                            lengths += [lengths[-1]] * r
                            ops.append((16, r))
                        elif s == 17:
                            r = get(3) + 3
                            lengths += [0] * r
                            ops.append((17, r))
                        else:
                            r = get(7) + 11
                            lengths += [0] * r
                            ops.append((18, r))
                    if len(lengths) != hlit + hdist:
                        return None
                    litlen = lengths[:hlit]
                    distlen = lengths[hlit:]
                    blk.update(hlit=hlit, hdist=hdist,
                               hclen=hclen, cl=cl,
                               clraw=clraw, ops=ops)
                blk["litlen"] = litlen
                blk["distlen"] = distlen
                lt = _deflate_fast_table(litlen, 10)
                if lt is None or not lt[2]:
                    return None
                ltab, lslow, lmax = lt
                if any(distlen):
                    # Validation immediate (contrat du
                    # parse lent), table construite au
                    # premier match seulement (critique
                    # v7.6 : blocs sans match).
                    if _deflate_codes(distlen) is None:
                        return None
                    dtab = False
                else:
                    dtab = None
                ntok_blk = 0
                while True:
                    if nbits < 10:
                        while nbits < 32 and pos < n:
                            acc |= d[pos] << nbits
                            pos += 1
                            nbits += 8
                    e = ltab[acc & 1023]
                    if e >= 0:
                        l_ = e & 15
                        if l_ > nbits:
                            return None
                        acc >>= l_
                        nbits -= l_
                        s = e >> 4
                    else:
                        code = 0
                        s = None
                        for l_ in range(1, lmax + 1):
                            if nbits < 1:
                                while nbits < 32 \
                                        and pos < n:
                                    acc |= d[pos] << nbits
                                    pos += 1
                                    nbits += 8
                                if nbits < 1:
                                    return None
                            code |= (acc & 1) << (l_ - 1)
                            acc >>= 1
                            nbits -= 1
                            s = lslow.get((l_, code))
                            if s is not None:
                                break
                        if s is None:
                            return None
                    if s < 256:
                        tok = (0, s, 0, 0)
                        plain_len += 1
                    elif s == 256:
                        break
                    else:
                        ex = _DEFLATE_LEXT[s - 257]
                        if ex:
                            if nbits < ex:
                                while nbits < 32 \
                                        and pos < n:
                                    acc |= d[pos] << nbits
                                    pos += 1
                                    nbits += 8
                                if nbits < ex:
                                    return None
                            ev = acc & ((1 << ex) - 1)
                            acc >>= ex
                            nbits -= ex
                        else:
                            ev = 0
                        length = _DEFLATE_LBASE[s - 257] \
                            + ev
                        if dtab is None:
                            return None
                        if dtab is False:
                            dt = _deflate_fast_table(
                                distlen, 10)
                            if dt is None:
                                return None
                            dtab, dslow, dmax = dt
                        if nbits < 10:
                            while nbits < 32 and pos < n:
                                acc |= d[pos] << nbits
                                pos += 1
                                nbits += 8
                        e = dtab[acc & 1023]
                        if e >= 0:
                            l_ = e & 15
                            if l_ > nbits:
                                return None
                            acc >>= l_
                            nbits -= l_
                            ds = e >> 4
                        else:
                            code = 0
                            ds = None
                            for l_ in range(1, dmax + 1):
                                if nbits < 1:
                                    while nbits < 32 \
                                            and pos < n:
                                        acc |= d[pos] \
                                            << nbits
                                        pos += 1
                                        nbits += 8
                                    if nbits < 1:
                                        return None
                                code |= (acc & 1) \
                                    << (l_ - 1)
                                acc >>= 1
                                nbits -= 1
                                ds = dslow.get((l_, code))
                                if ds is not None:
                                    break
                            if ds is None:
                                return None
                        if ds >= 30:
                            return None
                        de = _DEFLATE_DEXT[ds]
                        if de:
                            if nbits < de:
                                while nbits < 32 \
                                        and pos < n:
                                    acc |= d[pos] << nbits
                                    pos += 1
                                    nbits += 8
                                if nbits < de:
                                    return None
                            dv = acc & ((1 << de) - 1)
                            acc >>= de
                            nbits -= de
                        else:
                            dv = 0
                        dist = _DEFLATE_DBASE[ds] + dv
                        if dist > plain_len:
                            return None
                        tok = (1, length, dist, s)
                        plain_len += length
                    if cnt is not None:
                        cnt[0] += 1
                    if exp is not None:
                        if emit_i >= len(exp) \
                                or exp[emit_i] != tok:
                            raise ValueError(
                                "token different")
                        emit_i += 1
                    else:
                        toks.append(tok)
                    ntok_blk += 1
                    if plain_len > raw_len:
                        return None
                    if max_tokens is not None and \
                            (emit_i if exp is not None
                             else len(toks)) > max_tokens:
                        return None
                blk["ntok"] = ntok_blk
            else:
                return None
            if plain_len > raw_len:
                return None
            blocks.append(blk)
            if len(blocks) > 100000:
                return None
            if bfinal:
                break
    except (ValueError, IndexError):
        return None
    # Bits restants : padding final < 8 bits, tous nuls,
    # aucun octet trainant (equivalent du controle
    # acc == 0 et pos == len du parse lent, qui lisait
    # octet par octet sans avance).
    if plain_len != raw_len or acc != 0 \
            or nbits + 8 * (n - pos) >= 8:
        return None
    if exp is not None and emit_i != len(exp):
        return None
    return toks, blocks


def _deflate_parse(payload: bytes, raw_len: int,
                   max_tokens=None, expected=None,
                   counter=None):
    if _FAST_PARSE.get():
        return _deflate_parse_fast(
            payload, raw_len, max_tokens, expected,
            counter)
    return _deflate_parse_slow(
        payload, raw_len, max_tokens, expected, counter)


def _deflate_reencode(toks, blocks) -> bytes:
    """Re-emet les tokens sous les en-tetes de blocs.
    Leve ValueError si incoherent (decodeur durci)."""
    out = bytearray()
    acc = 0
    nbits = 0

    def put(v, n):
        nonlocal acc, nbits
        acc |= v << nbits
        nbits += n
        while nbits >= 8:
            out.append(acc & 255)
            acc >>= 8
            nbits -= 8

    def putcode(cl):
        put(cl[0], cl[1])  # code deja renverse

    ti = 0
    for blk in blocks:
        put(blk["bfinal"], 1)
        put(blk["btype"], 2)
        if blk["btype"] == 0:
            if nbits % 8:
                put(0, 8 - nbits % 8)
            ln = blk["len"]
            if ln != blk["ntok"] or ln > 65535:
                raise ValueError("bloc stocke incoherent")
            put(ln, 16)
            put(ln ^ 0xFFFF, 16)
            for _ in range(ln):
                kind, val, dist, lsym = toks[ti]
                ti += 1
                if kind != 0:
                    raise ValueError("bloc stocke : match")
                put(val, 8)
            continue
        if blk["btype"] == 2:
            put(blk["hlit"] - 257, 5)
            put(blk["hdist"] - 1, 5)
            put(blk["hclen"] - 4, 4)
            for v in blk["clraw"]:
                put(v, 3)
            clcodes = _deflate_rcodes(blk["cl"])
            if clcodes is None:
                raise ValueError("en-tete cl invalide")
            for s, r in blk["ops"]:
                if clcodes[s] is None:
                    raise ValueError("op cl sans code")
                putcode(clcodes[s])
                if s == 16:
                    put(r - 3, 2)
                elif s == 17:
                    put(r - 3, 3)
                elif s == 18:
                    put(r - 11, 7)
        litcodes = _deflate_rcodes(blk["litlen"])
        # Distances toutes nulles = aucun match dans le
        # bloc, legal ; _deflate_codes rejette l'arbre
        # vide (critique v6.0), cas traite a part.
        distcodes = _deflate_rcodes(blk["distlen"]) \
            if any(blk["distlen"]) \
            else [None] * len(blk["distlen"])
        if litcodes is None or distcodes is None:
            raise ValueError("arbres invalides")
        for _ in range(blk["ntok"]):
            kind, val, dist, lsym = toks[ti]
            ti += 1
            if kind == 0:
                if val >= len(litcodes) \
                        or litcodes[val] is None:
                    raise ValueError("litteral sans code")
                putcode(litcodes[val])
            else:
                s = lsym
                if not 257 <= s <= 285 \
                        or s >= len(litcodes) \
                        or litcodes[s] is None:
                    raise ValueError("longueur sans code")
                putcode(litcodes[s])
                e = _DEFLATE_LEXT[s - 257]
                if not (_DEFLATE_LBASE[s - 257] <= val
                        <= _DEFLATE_LBASE[s - 257]
                        + (1 << e) - 1):
                    raise ValueError("longueur hors symbole")
                if e:
                    put(val - _DEFLATE_LBASE[s - 257], e)
                ds = _DEFLATE_DSYM[dist] \
                    if 1 <= dist <= 32768 else None
                if ds is None or ds >= len(distcodes) \
                        or distcodes[ds] is None:
                    raise ValueError("distance sans code")
                putcode(distcodes[ds])
                de = _DEFLATE_DEXT[ds]
                if de:
                    put(dist - _DEFLATE_DBASE[ds], de)
        if len(litcodes) <= 256 or litcodes[256] is None:
            raise ValueError("fin de bloc sans code")
        putcode(litcodes[256])
    if ti != len(toks):
        raise ValueError("tokens en trop")
    if nbits:
        out.append(acc & 255)
    return bytes(out)


def _deflate_header_blob(blocks) -> bytes:
    body = bytearray()
    put_varint(body, len(blocks))
    for blk in blocks:
        body.append(blk["bfinal"] | (blk["btype"] << 1))
        if blk["btype"] == 2:
            body.append(blk["hlit"] - 257)
            body.append(blk["hdist"] - 1)
            body.append(blk["hclen"] - 4)
            body += bytes(blk["clraw"])
            put_varint(body, len(blk["ops"]))
            for s, r in blk["ops"]:
                body.append(s)
                if s >= 16:
                    put_varint(body, r)
        put_varint(body, blk["ntok"])
    return bytes(body)


def _deflate_header_parse(blob: bytes):
    """Blocs depuis le blob en-tetes, ou ValueError.
    Validation complete : un blob crafte ne doit ni
    planter ni boucler (bornes sur tout)."""
    try:
        nblocks, pos = get_varint(blob, 0)
    except IndexError:
        raise ValueError("en-tetes tronques")
    if not 1 <= nblocks <= 100000:
        raise ValueError("en-tetes : nb blocs")
    blocks = []
    for bi in range(nblocks):
        if pos >= len(blob):
            raise ValueError("en-tetes tronques")
        flags = blob[pos]
        pos += 1
        bfinal = flags & 1
        btype = flags >> 1
        if btype > 2 or flags > 5:
            raise ValueError("en-tetes : type bloc")
        if bfinal != (1 if bi == nblocks - 1 else 0):
            raise ValueError("en-tetes : bfinal")
        blk = {"bfinal": bfinal, "btype": btype}
        if btype == 2:
            if pos + 3 > len(blob):
                raise ValueError("en-tetes tronques")
            hlit = blob[pos] + 257
            hdist = blob[pos + 1] + 1
            hclen = blob[pos + 2] + 4
            pos += 3
            if hlit > 288 or hdist > 32 or hclen > 19 \
                    or pos + hclen > len(blob):
                raise ValueError("en-tetes : dimensions")
            clraw = list(blob[pos:pos + hclen])
            pos += hclen
            if max(clraw) > 7:
                raise ValueError("en-tetes : cl")
            cl = [0] * 19
            for i, v in enumerate(clraw):
                cl[_DEFLATE_CLORDER[i]] = v
            if _deflate_codes(cl) is None:
                raise ValueError("en-tetes : cl invalide")
            try:
                nops, pos = get_varint(blob, pos)
            except IndexError:
                raise ValueError("en-tetes tronques")
            if nops > hlit + hdist:
                raise ValueError("en-tetes : nb ops")
            ops = []
            lengths = []
            for _ in range(nops):
                if pos >= len(blob):
                    raise ValueError("en-tetes tronques")
                s = blob[pos]
                pos += 1
                if s > 18:
                    raise ValueError("en-tetes : op")
                r = 0
                if s >= 16:
                    try:
                        r, pos = get_varint(blob, pos)
                    except IndexError:
                        raise ValueError("en-tetes tronques")
                    lo, hi = ((3, 6) if s == 16 else
                              (3, 10) if s == 17
                              else (11, 138))
                    if not lo <= r <= hi:
                        raise ValueError("en-tetes : repeat")
                ops.append((s, r))
                if s < 16:
                    lengths.append(s)
                elif s == 16:
                    if not lengths:
                        raise ValueError("en-tetes : repeat")
                    lengths += [lengths[-1]] * r
                else:
                    lengths += [0] * r
                if len(lengths) > hlit + hdist:
                    raise ValueError("en-tetes : longueurs")
            if len(lengths) != hlit + hdist:
                raise ValueError("en-tetes : longueurs")
            if lengths[256] == 0:
                raise ValueError("en-tetes : fin de bloc")
            clcodes = _deflate_codes(cl)
            if clcodes is None or any(
                    clcodes[s] is None for s, r in ops):
                raise ValueError("en-tetes : op sans code")
            blk.update(hlit=hlit, hdist=hdist,
                       hclen=hclen, cl=cl, clraw=clraw,
                       ops=ops, litlen=lengths[:hlit],
                       distlen=lengths[hlit:])
            if _deflate_codes(blk["litlen"]) is None \
                    or (any(blk["distlen"])
                        and _deflate_codes(
                            blk["distlen"]) is None):
                raise ValueError("en-tetes : arbres")
        elif btype == 1:
            blk["litlen"] = [8] * 144 + [9] * 112 \
                + [7] * 24 + [8] * 8
            blk["distlen"] = [5] * 30
        try:
            ntok, pos = get_varint(blob, pos)
        except IndexError:
            raise ValueError("en-tetes tronques")
        if ntok > 1 << 31:
            raise ValueError("en-tetes : ntok")
        blk["ntok"] = ntok
        if btype == 0:
            if ntok > 65535:
                raise ValueError("en-tetes : bloc stocke")
            blk["len"] = ntok
        blocks.append(blk)
    if pos != len(blob):
        raise ValueError("en-tetes : octets trainants")
    return blocks


# --- v7.6 : corrections de tokens bornees (codes
# segment 201+parametre). Oracle corrige 2027-01-02 :
# samba (silesia.zip, encodeur inconnu) ne diverge de
# la prediction zlib-6 que de 6 segments / 6 tokens
# reels contre 24 predits, premier ecart au token
# 1 574 993 ; le header-only v6.0 le laissait litteral
# (5 446 199 o) alors que son brut se compresse a
# ~3,79 Mo. Schema statique borne : segments divergents
# entre points de synchro d'offset brut, tokens reels
# du segment stockes tels quels, le decodeur recolle
# sur la prediction. Pas un predicteur preflate (pas de
# re-jeu du chercheur de matches) : accepte seulement
# si divergence petite (bornes ci-dessous) et
# re-emission exacte verifiee a la compression.
# Famille preflate/precomp connue, nouveaute non
# demontree.
_DEFLATE_CORR_BASE = 200
_TOKEN_CORR = _contextvars.ContextVar(
    "n3_token_corr", default=True)


def _deflate_corr_segments(toks, ptoks):
    """[(a0, a1, b0, b1)] segments divergents entre
    synchros d'offset (a = reel, b = predit), fusion
    des ecarts <= 2 tokens egaux. Termine toujours :
    a offset egal et tokens differents, les deux cotes
    avancent (critique v7.6 : la version oracle
    bouclait sur match contre match de meme longueur).
    """
    segs = []
    i = j = oi = oj = 0
    na, nb = len(toks), len(ptoks)
    while i < na and j < nb:
        if oi == oj and toks[i] == ptoks[j]:
            s = 1 if toks[i][0] == 0 else toks[i][1]
            oi += s
            oj += s
            i += 1
            j += 1
            continue
        a0, b0 = i, j
        while True:
            if oi < oj and i < na:
                oi += 1 if toks[i][0] == 0 else toks[i][1]
                i += 1
            elif oj < oi and j < nb:
                oj += 1 if ptoks[j][0] == 0 \
                    else ptoks[j][1]
                j += 1
            elif oi == oj and (i >= na or j >= nb
                               or toks[i] == ptoks[j]):
                break
            elif i < na and j < nb:
                oi += 1 if toks[i][0] == 0 else toks[i][1]
                oj += 1 if ptoks[j][0] == 0 \
                    else ptoks[j][1]
                i += 1
                j += 1
            else:
                break
        segs.append((a0, i, b0, j))
    if i < na or j < nb:
        segs.append((i, na, j, nb))
    merged = []
    for a0, a1, b0, b1 in segs:
        if merged and a0 - merged[-1][1] <= 2:
            merged[-1] = (merged[-1][0], a1,
                          merged[-1][2], b1)
        else:
            merged.append((a0, a1, b0, b1))
    return merged


def _deflate_corr_blob(toks, segs) -> bytes:
    body = bytearray()
    put_varint(body, len(segs))
    prev = 0
    for a0, a1, b0, b1 in segs:
        put_varint(body, b0 - prev)
        put_varint(body, b1 - b0)
        put_varint(body, a1 - a0)
        prev = b1
        for kind, val, dist, lsym in toks[a0:a1]:
            if kind == 0:
                body.append(0)
                body.append(val)
            else:
                body.append(1)
                put_varint(body, val)
                put_varint(body, dist)
                body.append(lsym - 257)
    return bytes(body)


def _deflate_corr_parse(blob: bytes):
    """[(delta, pred_count, [tokens reels])] valide,
    ou ValueError. Bornes anti-bombe sur tout."""
    try:
        nseg, pos = get_varint(blob, 0)
    except IndexError:
        raise ValueError("corrections tronquees")
    if nseg > 65536:
        raise ValueError("corrections : trop de segments")
    out = []
    total_act = 0
    for _ in range(nseg):
        try:
            delta, pos = get_varint(blob, pos)
            pcount, pos = get_varint(blob, pos)
            acount, pos = get_varint(blob, pos)
        except IndexError:
            raise ValueError("corrections tronquees")
        if pcount > (1 << 26) or acount > 65536:
            raise ValueError("corrections : comptes")
        total_act += acount
        if total_act > 262144:
            raise ValueError("corrections : trop de tokens")
        act = []
        for _ in range(acount):
            if pos >= len(blob):
                raise ValueError("corrections tronquees")
            tag = blob[pos]
            pos += 1
            if tag == 0:
                if pos >= len(blob):
                    raise ValueError(
                        "corrections tronquees")
                act.append((0, blob[pos], 0, 0))
                pos += 1
            elif tag == 1:
                try:
                    length, pos = get_varint(blob, pos)
                    dist, pos = get_varint(blob, pos)
                except IndexError:
                    raise ValueError(
                        "corrections tronquees")
                if pos >= len(blob):
                    raise ValueError(
                        "corrections tronquees")
                lsym = blob[pos] + 257
                pos += 1
                if not 3 <= length <= 258 \
                        or not 1 <= dist <= 32768 \
                        or lsym > 285 \
                        or not (_DEFLATE_LBASE[lsym - 257]
                                <= length
                                <= _DEFLATE_LBASE[lsym - 257]
                                + (1 << _DEFLATE_LEXT[
                                    lsym - 257]) - 1):
                    raise ValueError(
                        "corrections : match invalide")
                act.append((1, length, dist, lsym))
            else:
                raise ValueError("corrections : tag")
        out.append((delta, pcount, act))
    if pos != len(blob):
        raise ValueError("corrections : octets trainants")
    return out


def _deflate_corr_decode(code: int, stored: bytes) \
        -> bytes:
    """Flux deflate exact depuis en-tetes + corrections
    + brut. Leve ValueError si incoherent."""
    param = code - _DEFLATE_CORR_BASE
    if not 1 <= param <= len(_DEFLATE_PARAMS):
        raise ValueError("corrections : code inconnu")
    try:
        blen, pos = get_varint(stored, 0)
    except IndexError:
        raise ValueError("corrections tronquees")
    if blen > len(stored) - pos:
        raise ValueError("corrections tronquees")
    blocks = _deflate_header_parse(stored[pos:pos + blen])
    pos += blen
    try:
        clen, pos = get_varint(stored, pos)
    except IndexError:
        raise ValueError("corrections tronquees")
    if clen > len(stored) - pos:
        raise ValueError("corrections tronquees")
    segs = _deflate_corr_parse(stored[pos:pos + clen])
    raw = stored[pos + clen:]
    if sum(b["ntok"] for b in blocks) \
            > len(raw) + len(blocks) and raw:
        raise ValueError("corrections : ntok > brut")
    level, mem, strat = _DEFLATE_PARAMS[param - 1]
    co = zlib.compressobj(level, zlib.DEFLATED, -15,
                          mem, strat)
    pred = b"".join(
        co.compress(raw[off:off + 262144])
        for off in range(0, len(raw), 262144)) \
        + co.flush()
    got = _deflate_parse(pred, len(raw))
    if got is None:
        raise ValueError(
            "corrections : prediction illisible")
    ptoks = got[0]
    toks = []
    cursor = 0
    for delta, pcount, act in segs:
        start = cursor + delta
        if start > len(ptoks) \
                or start + pcount > len(ptoks):
            raise ValueError(
                "corrections : segment hors prediction")
        # Meme couverture brute des deux cotes.
        span_pred = sum(1 if t[0] == 0 else t[1]
                        for t in ptoks[start:
                                       start + pcount])
        span_act = sum(1 if t[0] == 0 else t[1]
                       for t in act)
        if span_pred != span_act:
            raise ValueError(
                "corrections : couverture differente")
        toks += ptoks[cursor:start]
        toks += act
        cursor = start + pcount
    toks += ptoks[cursor:]
    if sum(b["ntok"] for b in blocks) != len(toks):
        raise ValueError("corrections : ntok != tokens")
    return _deflate_reencode(toks, blocks)


def _deflate_header_try(raw: bytes, payload: bytes,
                        hint=None, filtered=False,
                        big=False):
    """(code 101+, prefixe varint+blob) si les tokens
    de payload sont exactement ceux d'une recompression
    zlib aux parametres usuels (6/9/1, + Z_FILTERED
    pour PNG) et que la re-emission sous les en-tetes
    originaux reproduit payload a l'octet pres.
    Portes (critique v6.0) : payload >= 2 Kio, brut
    <= 32 Mio, budget tokens min(1M, max(128K,
    payload)) applique pendant les parses, releve a
    4M si big et payload >= 1 Mio (v7.5, sous budget
    global par fichier) (un flux
    RLE/Huffman-only a ~2 tokens/octet compresse et
    ne peut pas etre a tokens identiques d'une
    prediction LZ usuelle : abandon tot plutot que
    secondes de parse sans gain). Pas de porte sur
    l'ecart de longueur predite : mesure clash +33,
    changelog +117, gzip-9 +184, mais un flux Z_FIXED
    (arbres statiques) a les memes tokens avec un
    ecart de dizaines de Kio. Niveaux 6/9/1 d'abord,
    niveaux voisins 2-5/7/8 ensuite sur payload
    <= 256 Kio (gzip -2..-8 mesures a tokens
    differents de 6/9/1)."""
    if len(payload) < 2048 or len(raw) > 33554432:
        return None
    # v7.5 : plafond tokens releve pour les gros flux
    # (payload >= 1 Mio) : le plafond 1M bloquait le
    # header-only sur des flux reels a tokens
    # identiques (mr/ooffice/osdb/reymont de
    # silesia.zip, index.html Joyfun 3,13M tokens : le
    # ZIP entier ressortait stocke). Plafond franc 4M
    # (tokens/payload peut depasser 1 : Joyfun 3,13M
    # tokens / 3,02M o), calibre sur ces cas, pas
    # derive. Critique v7.5 : comparaison prediction
    # en flux (abandon au premier ecart, une seule
    # liste de tokens) et budget global par fichier
    # (_BIG_TOKEN_BUDGET, tokens visites debites) :
    # budget epuise = retour au plafond v7.4 pour les
    # flux suivants. big=False ou payload < 1 Mio =
    # v7.4 exact.
    budget = _BIG_TOKEN_BUDGET.get()
    big = big and len(payload) >= 1048576 and \
        (budget is None or budget > 0)
    if big:
        max_tokens = 4000000
    else:
        max_tokens = min(1000000,
                         max(131072, len(payload)))
    counter = [0] if big and budget is not None else None
    got = _deflate_parse(payload, len(raw), max_tokens,
                         counter=counter)
    if counter is not None:
        budget -= counter[0]
        _BIG_TOKEN_BUDGET.set(budget)
    if got is None:
        return None
    toks, blocks = got
    # Pas de reconstruction du texte clair (critique
    # v6.0) : l'appelant a deja valide raw par zlib
    # (CRC/Adler), et l'acceptation exige tokens
    # predits identiques + re-emission == payload.
    blob = _deflate_header_blob(blocks)
    if len(blob) > len(payload) // 2:
        return None
    params = [(6, 8, 0), (9, 8, 0), (1, 8, 0)]
    if filtered:
        params = [(6, 8, 0), (6, 8, 1), (9, 8, 0),
                  (1, 8, 0), (9, 8, 1), (1, 8, 1)]
    if hint in (6, 9, 1):
        params.sort(key=lambda p: p[0] != hint)
    if len(payload) <= 262144 and not filtered:
        # Pas pour PNG (critique v6.0 re-mesure : les
        # 6 parses predits supplementaires coutaient
        # +0,4 s sur deps/logo2 sans gain ; les niveaux
        # voisins visent gzip/ZIP/PDF).
        params += [(lvl, 8, 0)
                   for lvl in (2, 3, 4, 5, 7, 8)]
    corr_on = _TOKEN_CORR.get() \
        and len(payload) >= 8192
    best_corr = None  # (premier_ecart, parametre)
    for level, mem, strat in params:
        co = zlib.compressobj(level, zlib.DEFLATED, -15,
                              mem, strat)
        pred = b"".join(
            co.compress(raw[off:off + 262144])
            for off in range(0, len(raw), 262144)) \
            + co.flush()
        counter = [0] if (big and budget is not None) \
            or corr_on else None
        got_pred = _deflate_parse(pred, len(raw),
                                  max_tokens,
                                  expected=toks,
                                  counter=counter)
        if counter is not None and big \
                and budget is not None:
            budget -= counter[0]
            _BIG_TOKEN_BUDGET.set(budget)
        if got_pred is None:
            # v7.6 : premier ecart tardif = candidat
            # corrections bornees (un seul essai, le
            # parametre au premier ecart le plus tardif).
            if corr_on and counter is not None \
                    and counter[0] >= 8193:
                first = counter[0] - 1
                if best_corr is None \
                        or first > best_corr[0]:
                    best_corr = (first,
                                 (level, mem, strat))
            continue
        try:
            if _deflate_reencode(toks, blocks) != payload:
                continue
        except ValueError:
            continue
        code = _DEFLATE_PARAMS.index((level, mem, strat)) \
            + 1 + _DEFLATE_HDR_BASE
        prefix = bytearray()
        put_varint(prefix, len(blob))
        prefix += blob
        return code, bytes(prefix)
    if best_corr is not None:
        # Bornes : segments <= 2048, tokens reels
        # <= 16384, blob <= min(256 Kio, payload/4).
        # Verification exacte par re-emission avant
        # acceptation, comme le header-only.
        level, mem, strat = best_corr[1]
        co = zlib.compressobj(level, zlib.DEFLATED, -15,
                              mem, strat)
        pred = b"".join(
            co.compress(raw[off:off + 262144])
            for off in range(0, len(raw), 262144)) \
            + co.flush()
        counter = [0] if big and budget is not None \
            else None
        got_pred = _deflate_parse(pred, len(raw),
                                  max_tokens,
                                  counter=counter)
        if counter is not None:
            budget -= counter[0]
            _BIG_TOKEN_BUDGET.set(budget)
        if got_pred is not None:
            ptoks = got_pred[0]
            segs = _deflate_corr_segments(toks, ptoks)
            act_toks = sum(a1 - a0
                           for a0, a1, b0, b1 in segs)
            if segs and len(segs) <= 2048 \
                    and act_toks <= 16384:
                cblob = _deflate_corr_blob(toks, segs)
                if len(cblob) <= min(262144,
                                     len(payload) // 4):
                    try:
                        ok = _deflate_reencode(
                            toks, blocks) == payload
                    except ValueError:
                        ok = False
                    if ok:
                        code = _DEFLATE_PARAMS.index(
                            (level, mem, strat)) + 1 \
                            + _DEFLATE_CORR_BASE
                        prefix = bytearray()
                        put_varint(prefix, len(blob))
                        prefix += blob
                        put_varint(prefix, len(cblob))
                        prefix += cblob
                        return code, bytes(prefix)
    return None


def _deflate_header_decode(code: int, stored: bytes) \
        -> bytes:
    """Flux deflate exact depuis prefixe en-tetes + brut.
    Leve ValueError si incoherent."""
    param = code - _DEFLATE_HDR_BASE
    if not 1 <= param <= len(_DEFLATE_PARAMS):
        raise ValueError("en-tetes : code inconnu")
    try:
        blen, pos = get_varint(stored, 0)
    except IndexError:
        raise ValueError("en-tetes tronques")
    if blen > len(stored) - pos:
        raise ValueError("en-tetes tronques")
    blocks = _deflate_header_parse(
        stored[pos:pos + blen])
    raw = stored[pos + blen:]
    if sum(b["ntok"] for b in blocks) > len(raw) + 1 \
            and raw:
        # Chaque token couvre >= 1 octet de brut, sauf
        # blocs vides : borne grossiere anti-bombe, le
        # compte exact est verifie sur les tokens.
        if sum(b["ntok"] for b in blocks) \
                > len(raw) + len(blocks):
            raise ValueError("en-tetes : ntok > brut")
    level, mem, strat = _DEFLATE_PARAMS[param - 1]
    co = zlib.compressobj(level, zlib.DEFLATED, -15,
                          mem, strat)
    pred = b"".join(
        co.compress(raw[off:off + 262144])
        for off in range(0, len(raw), 262144)) \
        + co.flush()
    got = _deflate_parse(pred, len(raw))
    if got is None:
        raise ValueError("en-tetes : prediction illisible")
    toks = got[0]
    if sum(b["ntok"] for b in blocks) != len(toks):
        raise ValueError("en-tetes : ntok != tokens")
    return _deflate_reencode(toks, blocks)


def _container_cap(data: bytes) -> int:
    return min(536870912, 32 * len(data) + 16777216)


def _container_segments_zip(data: bytes, header=True,
                            header_big=False):
    """Segments [(debut, fin, code, stocke)] ou None.
    Parse par le repertoire central (descripteurs de
    donnees et en-tetes locaux incoherents toleres : tout
    ce qui n'est pas un payload deflate reproductible
    reste litteral verbatim). Sentinelles ZIP64 rejetees (force_zip64 a
    tailles reelles au repertoire : fonctionne)."""
    n = len(data)
    # Critique v5.7 V4 : un faux EOCD dans le commentaire
    # ne doit pas masquer le vrai ; valider
    # cd_off+cd_size == eocd et continuer la recherche
    # arriere si le repertoire est incoherent.
    start = max(0, n - 65557)
    pos = data.rfind(b"PK\x05\x06", start)
    eocd = total = cd_size = cd_off = None
    while pos >= 0:
        if pos + 22 <= n:
            clen = int.from_bytes(data[pos + 20:pos + 22],
                                  "little")
            if pos + 22 + clen == n:
                t = int.from_bytes(data[pos + 10:pos + 12],
                                   "little")
                s = int.from_bytes(data[pos + 12:pos + 16],
                                   "little")
                o = int.from_bytes(data[pos + 16:pos + 20],
                                   "little")
                if o + s == pos and t <= 100000:
                    eocd, total, cd_size, cd_off = pos, t, s, o
                    break
        pos = data.rfind(b"PK\x05\x06", start, pos)
    if eocd is None:
        return None
    if total == 0xFFFF or cd_size == 0xFFFFFFFF \
            or cd_off == 0xFFFFFFFF:
        return None  # sentinelles ZIP64 : limite v5.7
    ranges = []
    pos = cd_off
    for _ in range(total):
        if pos + 46 > cd_off + cd_size \
                or data[pos:pos + 4] != b"PK\x01\x02":
            return None
        flags = int.from_bytes(data[pos + 8:pos + 10],
                               "little")
        method = int.from_bytes(data[pos + 10:pos + 12],
                                "little")
        crc = int.from_bytes(data[pos + 16:pos + 20],
                             "little")
        csize = int.from_bytes(data[pos + 20:pos + 24],
                               "little")
        usize = int.from_bytes(data[pos + 24:pos + 28],
                               "little")
        nlen = int.from_bytes(data[pos + 28:pos + 30],
                              "little")
        elen = int.from_bytes(data[pos + 30:pos + 32],
                              "little")
        clen = int.from_bytes(data[pos + 32:pos + 34],
                              "little")
        lho = int.from_bytes(data[pos + 42:pos + 46],
                             "little")
        pos += 46 + nlen + elen + clen
        if method != 8 or flags & 1:
            continue  # stocke/autre/chiffre : litteral
        # Critique v5.7 V5 : entree incoherente = litteral,
        # pas rejet global.
        if lho + 30 > n or data[lho:lho + 4] != b"PK\x03\x04":
            continue
        lnlen = int.from_bytes(data[lho + 26:lho + 28],
                               "little")
        lelen = int.from_bytes(data[lho + 28:lho + 30],
                               "little")
        pstart = lho + 30 + lnlen + lelen
        pend = pstart + csize
        if pend > n or usize > _container_cap(data):
            continue
        ranges.append((pstart, pend, crc, usize))
    if pos != cd_off + cd_size:
        return None
    # Critique v5.7 V3 : plafond cumule verifie sur les
    # usize declares avant toute decompression.
    if sum(r[3] for r in ranges) > _container_cap(data):
        return None
    return _container_build(data, ranges, header=header,
                            header_big=header_big)


def _container_segments_gzip(data: bytes, header=True,
                             header_big=False):
    """Membres gzip consecutifs ; en-tete (FEXTRA/FNAME/
    FCOMMENT/FHCRC) et queue CRC/ISIZE litteraux, flux
    deflate reproductible deballe. Octets apres le
    dernier membre : litteraux."""
    n = len(data)
    ranges = []
    pos = 0
    raw_seen = 0
    while data[pos:pos + 3] == b"\x1f\x8b\x08":
        if pos + 18 > n:
            break  # critique v5.7 V5 : reste litteral
        flg = data[pos + 3]
        xfl = data[pos + 8]
        p = pos + 10
        if flg & 4:
            if p + 2 > n:
                break
            p += 2 + int.from_bytes(data[p:p + 2], "little")
        if flg & 8:
            end = data.find(b"\x00", p)
            if end < 0:
                break
            p = end + 1
        if flg & 16:
            end = data.find(b"\x00", p)
            if end < 0:
                break
            p = end + 1
        if flg & 2:
            p += 2
        if p >= n:
            break
        hint = 9 if xfl == 2 else 1 if xfl == 4 else None
        # Avancer : decompression bornee pour localiser la
        # fin du flux (unused_data = queue + suite).
        # Critique v5.7 V3 : plafond cumule pendant le
        # deballage, pas apres.
        room = _container_cap(data) - raw_seen
        if room < 0:
            break
        dobj = zlib.decompressobj(-15)
        try:
            raw = dobj.decompress(data[p:], room + 1)
        except zlib.error:
            break
        if not dobj.eof or len(raw) > room:
            break
        consumed = (n - p) - len(dobj.unused_data)
        trailer = p + consumed
        if trailer + 8 > n:
            break
        crc = int.from_bytes(data[trailer:trailer + 4],
                             "little")
        isize = int.from_bytes(data[trailer + 4:trailer + 8],
                               "little")
        if zlib.crc32(raw) & 0xFFFFFFFF != crc \
                or len(raw) % 4294967296 != isize:
            break
        ranges.append((p, trailer,
                       (zlib.crc32(raw) & 0xFFFFFFFF,
                        len(raw), raw, hint)))
        raw_seen += len(raw)
        pos = trailer + 8
    if not ranges:
        return None
    return _container_build(data, ranges, gzip=True,
                            header=header,
                            header_big=header_big)


def _container_build(data: bytes, ranges, gzip=False,
                     header=True, header_big=False):
    """ranges triees sans chevauchement -> segments
    litteraux/deflate. Un flux non reproductible ou au
    CRC faux reste litteral (pas de rejet global)."""
    segs = []
    repro = 0
    raw_total = 0
    cursor = 0
    for item in sorted(ranges):
        pstart, pend = item[0], item[1]
        if pstart < cursor or pend > len(data):
            continue  # critique v5.7 V5 : chevauchement litteral
        if gzip:
            crc, usize, raw, hint = item[2]
        else:
            crc, usize = item[2], item[3]
            raw, hint = None, None
        payload = data[pstart:pend]
        code = 0
        if raw is None:
            try:
                dobj = zlib.decompressobj(-15)
                raw = dobj.decompress(payload, usize + 1)
            except zlib.error:
                raw = None
            if raw is not None and (not dobj.eof
                                    or dobj.unused_data
                                    or len(raw) != usize
                                    or zlib.crc32(raw)
                                    & 0xFFFFFFFF != crc):
                raw = None
        stored = raw
        if raw is not None:
            code = _deflate_reproduce(raw, payload, hint)
            if not code and header:
                # v6.0 : tokens identiques, en-tetes seuls.
                got_hdr = _deflate_header_try(
                    raw, payload, hint, big=header_big)
                if got_hdr is not None:
                    code, prefix = got_hdr
                    stored = prefix + raw
        if not code:
            continue  # litteral, fusionne au squelette
        if pstart > cursor:
            segs.append((0, data[cursor:pstart]))
        segs.append((code, stored))
        repro += pend - pstart
        raw_total += len(raw)
        cursor = pend
    if cursor < len(data):
        segs.append((0, data[cursor:]))
    literal = sum(len(s) for c, s in segs if c == 0)
    return segs, repro, raw_total, literal


def _container_candidate_payload(data: bytes,
                                 header=True,
                                 header_big=False):
    """Payload mode 12 tid 23 codec 9 (lzma-6, bz2-9
    sans lzma) ou None. Porte : flux reproductibles
    >= 40 % du fichier (sinon le plein lzma-6 du corps
    deballe ne peut pas battre le stocke de facon utile)
    et expansion bornee (anti zip-bomb : brut total
    <= 32x fichier + 16 Mio, <= 512 Mio). Rendu
    seulement si < 99 % du fichier."""
    if data[:4] == b"PK\x03\x04":
        got = _container_segments_zip(data, header,
                                      header_big)
    elif data[:3] == b"\x1f\x8b\x08":
        got = _container_segments_gzip(data, header,
                                       header_big)
    else:
        return None
    if got is None:
        return None
    segs, repro, raw_total, literal = got
    if repro < 0.40 * len(data):
        return None
    if raw_total > _container_cap(data):
        return None
    body = bytearray()
    put_varint(body, len(segs))
    for code, stored in segs:
        put_varint(body, code)
        put_varint(body, len(stored))
    for code, stored in segs:
        body += stored
    codec = 9 if _lzma is not None else 4
    comp = _codec_compress(codec, bytes(body))
    out = bytearray([23, codec])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(comp))
    out += comp
    if len(out) >= 0.99 * len(data):
        return None
    # Critique v5.7 V1 : auto-verification exacte du
    # corps avant de rendre le candidat (jamais de blob
    # illisible ou silencieusement faux).
    if _container_decode(bytes(body), len(data)) != data:
        return None
    return bytes(out), literal / len(data)


def _container_decode(body: bytes, body_len: int) -> bytes:
    # Critique v5.7 V1 : recompression par tranches de
    # 262144 exactement comme _deflate_reproduce ; en
    # one-shot le niveau 0 > 262144 produit d'autres
    # frontieres de blocs stored (corruption silencieuse
    # mesuree). V6 : codes/segments/trailing valides.
    if not body:
        raise ValueError("conteneur vide")
    nseg, pos = get_varint(body, 0)
    if nseg > 200001:
        raise ValueError("conteneur : trop de segments")
    descs = []
    for _ in range(nseg):
        code, pos = get_varint(body, pos)
        size, pos = get_varint(body, pos)
        if code in (14, 15, 16, 114, 115, 116,
                    214, 215, 216) or (
                code > len(_DEFLATE_PARAMS) and not (
                    _DEFLATE_HDR_BASE + 1 <= code
                    <= _DEFLATE_HDR_BASE
                    + len(_DEFLATE_PARAMS))
                and not (_DEFLATE_CORR_BASE + 1 <= code
                         <= _DEFLATE_CORR_BASE
                         + len(_DEFLATE_PARAMS))):
            # Codes 14-16/114-116 (Z_FILTERED) jamais
            # emis par l'encodeur conteneur (critique
            # v6.0, harmonise avec PDF).
            raise ValueError("conteneur : code inconnu")
        descs.append((code, size))
    out = bytearray()
    for code, size in descs:
        stored = body[pos:pos + size]
        if len(stored) != size:
            raise ValueError("conteneur tronque")
        pos += size
        if code == 0:
            out += stored
        elif code > _DEFLATE_CORR_BASE:
            out += _deflate_corr_decode(code, stored)
        elif code > _DEFLATE_HDR_BASE:
            out += _deflate_header_decode(code, stored)
        else:
            level, mem, strat = _DEFLATE_PARAMS[code - 1]
            co = zlib.compressobj(level, zlib.DEFLATED,
                                  -15, mem, strat)
            for off in range(0, len(stored), 262144):
                out += co.compress(stored[off:off + 262144])
            out += co.flush()
    if pos != len(body):
        raise ValueError("conteneur : octets traînants")
    if len(out) != body_len:
        raise ValueError("conteneur : longueur reconstruite fausse")
    return bytes(out)



_PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _png_segments(data: bytes, header=True,
                  header_big=False):
    """Segments PNG v5.8 ou None. Le flux zlib IDAT est
    decoupe en morceaux par les chunks (frontieres
    arbitraires) : chaque morceau devient un segment
    piece (kind 2, kind 3 pour le dernier), le premier
    porte en-tete zlib + Adler + scanlines brutes, les
    litteraux entre morceaux (CRC, en-tetes de chunk)
    restent verbatim. zTXt/iCCP >= 4 Kio : meme mecanisme,
    un seul morceau. Un flux non reproductible (libdeflate,
    zopfli, flushs par ligne) reste litteral : retour
    exact ou pas de candidat."""
    n = len(data)
    idat_slots = []
    other = []  # (debut, fin) flux zlib zTXt/iCCP
    pos = 8
    while pos + 8 <= n:
        ln = int.from_bytes(data[pos:pos + 4], "big")
        typ = data[pos + 4:pos + 8]
        if pos + 12 + ln > n or not typ.isalpha():
            break  # reste litteral verbatim
        start, end = pos + 8, pos + 8 + ln
        if typ == b"IDAT":
            idat_slots.append((start, end))
        elif typ in (b"zTXt", b"iCCP"):
            z = data.find(b"\x00", start, end)
            if z >= 0 and z + 2 <= end \
                    and data[z + 1] == 0 \
                    and end - (z + 2) >= 4096:
                other.append((z + 2, end))
        pos += 12 + ln
        if typ == b"IEND":
            break
    if not idat_slots:
        return None
    streams = [idat_slots] + [[slot] for slot in other]
    streams.sort(key=lambda slots: slots[0][0])
    accepted = []  # (slots, code, stored_premier_morceau)
    raw_total = 0
    last_end = -1
    for slots in streams:
        if slots[0][0] < last_end:
            continue  # entrelace avec un flux accepte
        payload = b"".join(data[a:b] for a, b in slots)
        if len(payload) < 7:
            continue
        cmf, flg = payload[0], payload[1]
        if cmf & 15 != 8 or (cmf * 256 + flg) % 31 \
                or flg & 0x20:  # FDICT : dictionnaire inconnu
            continue
        room = _container_cap(data) - raw_total
        if room < 0:
            break
        dobj = zlib.decompressobj(-15)
        try:
            raw = dobj.decompress(payload[2:-4], room + 1)
        except zlib.error:
            continue
        if not dobj.eof or dobj.unused_data \
                or len(raw) > room \
                or zlib.adler32(raw) & 0xFFFFFFFF != \
                int.from_bytes(payload[-4:], "big"):
            continue
        code = _deflate_reproduce(raw, payload[2:-4],
                                  filtered=True)
        prefix = b""
        if not code and header:
            got_hdr = _deflate_header_try(
                raw, payload[2:-4], filtered=True,
                big=header_big)
            if got_hdr is not None:
                code, prefix = got_hdr
        if not code:
            continue
        accepted.append((slots, code,
                         payload[:2] + payload[-4:]
                         + prefix + raw))
        raw_total += len(raw)
        last_end = slots[-1][1]
    if not accepted:
        return None
    segs = []  # (kind, stocke, longueur_morceau, code)
    repro = 0
    cursor = 0
    for slots, code, stored in accepted:
        for i, (a, b) in enumerate(slots):
            if a > cursor:
                segs.append((0, data[cursor:a], 0, 0))
            kind = 3 if i == len(slots) - 1 else 2
            segs.append((kind,
                         stored if i == 0 else b"",
                         b - a, code if i == 0 else 0))
            repro += b - a
            cursor = b
    if cursor < n:
        segs.append((0, data[cursor:], 0, 0))
    return segs, repro, raw_total, n - repro


def _png_candidate_payload(data: bytes, header=True,
                           header_big=False):
    """Payload mode 12 tid 24 ou None. Memes portes que
    le conteneur v5.7 (reproductible >= 40 %, expansion
    bornee, rendu si < 99 %). Corps solide : lzma-6 et
    bz2-9 essayes, plus petit garde (mesure oracle :
    bz2 bat souvent lzma-6 sur scanlines filtrees)."""
    got = _png_segments(data, header, header_big)
    if got is None:
        return None
    segs, repro, raw_total, literal = got
    if repro < 0.40 * len(data):
        return None
    if raw_total > _container_cap(data):
        return None
    if len(segs) > 200001:
        # Critique v5.8 V1 : le decodeur borne a 200001
        # segments ; sans borne ici, compress() levait
        # au lieu de retomber sur le tournoi.
        return None
    body = bytearray()
    put_varint(body, len(segs))
    for kind, stored, slot_len, code in segs:
        put_varint(body, kind)
        put_varint(body, len(stored))
        put_varint(body, slot_len)
        put_varint(body, code)
    for kind, stored, slot_len, code in segs:
        body += stored
    cands = [(4, _codec_compress(4, bytes(body)))]
    if _lzma is not None:
        cands.append((9, _codec_compress(9, bytes(body))))
    codec, comp = min(cands, key=lambda c: len(c[1]))
    out = bytearray([24, codec])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(comp))
    out += comp
    if len(out) >= 0.99 * len(data):
        return None
    if _png_decode(bytes(body), len(data)) != data:
        return None
    return bytes(out), literal / len(data)


def _png_decode(body: bytes, body_len: int) -> bytes:
    if not body:
        raise ValueError("PNG vide")
    nseg, pos = get_varint(body, 0)
    if nseg > 200001:
        raise ValueError("PNG : trop de segments")
    descs = []
    try:
        for _ in range(nseg):
            kind, pos = get_varint(body, pos)
            size, pos = get_varint(body, pos)
            slot_len, pos = get_varint(body, pos)
            code, pos = get_varint(body, pos)
            if kind not in (0, 2, 3) \
                    or (code > len(_DEFLATE_PARAMS)
                        and not (_DEFLATE_HDR_BASE + 1
                                 <= code
                                 <= _DEFLATE_HDR_BASE
                                 + len(_DEFLATE_PARAMS))
                        and not (_DEFLATE_CORR_BASE + 1
                                 <= code
                                 <= _DEFLATE_CORR_BASE
                                 + len(_DEFLATE_PARAMS))):
                raise ValueError("PNG : descripteur inconnu")
            descs.append((kind, size, slot_len, code))
    except IndexError:
        raise ValueError("PNG : descripteurs tronques")
    out = bytearray()
    stream = None
    offset = 0
    for kind, size, slot_len, code in descs:
        stored = body[pos:pos + size]
        if len(stored) != size:
            raise ValueError("PNG tronque")
        pos += size
        if kind == 0:
            if slot_len or code:
                raise ValueError("PNG : litteral incoherent")
            out += stored
            continue
        if stored:
            if stream is not None or not code \
                    or len(stored) < 6:
                raise ValueError("PNG : flux incoherent")
            if code > _DEFLATE_CORR_BASE:
                stream = stored[:2] \
                    + _deflate_corr_decode(
                        code, stored[6:]) \
                    + stored[2:6]
            elif code > _DEFLATE_HDR_BASE:
                stream = stored[:2] \
                    + _deflate_header_decode(
                        code, stored[6:]) \
                    + stored[2:6]
            else:
                level, mem, strat = \
                    _DEFLATE_PARAMS[code - 1]
                co = zlib.compressobj(
                    level, zlib.DEFLATED, -15, mem, strat)
                parts = [stored[:2]]
                for off in range(6, len(stored), 262144):
                    parts.append(co.compress(
                        stored[off:off + 262144]))
                parts.append(co.flush())
                parts.append(stored[2:6])
                stream = b"".join(parts)
            offset = 0
        elif code:
            raise ValueError("PNG : morceau incoherent")
        if stream is None \
                or offset + slot_len > len(stream):
            raise ValueError("PNG : morceau hors flux")
        out += stream[offset:offset + slot_len]
        offset += slot_len
        if kind == 3:
            if offset != len(stream):
                raise ValueError("PNG : flux inacheve")
            stream = None
    if stream is not None:
        raise ValueError("PNG : flux inacheve")
    if pos != len(body):
        raise ValueError("PNG : octets trainants")
    if len(out) != body_len:
        raise ValueError("PNG : longueur reconstruite fausse")
    return bytes(out)


# --- v5.9 : PDF deballe (tid 25). Meme famille precomp
# que v5.7/v5.8, appliquee aux flux PDF : squelette
# verbatim + contenus bruts des flux dont la chaine de
# filtres est exactement reproductible. Deux couches
# mesurees sur les PDF reels d'Eri : /FlateDecode seul
# (zlib, comme PNG) et /ASCII85Decode en couche externe
# (ReportLab : expansion ~25 % sur les images JPEG
# ASCII85+DCT et sur les flux de contenu
# ASCII85+Flate). Un flux n'est deballe que si la
# re-encode complete (ASCII85 exact, cadre compris, et
# deflate aux parametres retrouves) reproduit le
# payload a l'octet pres ; sinon il reste litteral.
# Familles connues (precomp/preflate), nouveaute non
# demontree.

_PDF_STREAM_RE = re.compile(
    rb"(?<![A-Za-z])stream(\r\n|\n|\r)")
_PDF_FILTER_RE = re.compile(
    rb"/Filter\s*(\[[^\]]*\]|/[A-Za-z0-9]+)")
_PDF_LENGTH_RE = re.compile(
    rb"/Length\s+(\d+)(?=\s*(?:/|>>))")


def _pdf_flate_stored(pay: bytes, room: int,
                      header=True, header_big=False):
    """(code, hdr+adler+raw) si pay est un flux zlib
    reproductible par _deflate_reproduce, sinon None."""
    if len(pay) < 7:
        return None
    cmf, flg = pay[0], pay[1]
    if cmf & 15 != 8 or (cmf * 256 + flg) % 31 \
            or flg & 0x20:  # FDICT : dictionnaire inconnu
        return None
    dobj = zlib.decompressobj(-15)
    try:
        raw = dobj.decompress(pay[2:-4], room + 1)
    except zlib.error:
        return None
    if not dobj.eof or dobj.unused_data \
            or len(raw) > room \
            or zlib.adler32(raw) & 0xFFFFFFFF != \
            int.from_bytes(pay[-4:], "big"):
        return None
    code = _deflate_reproduce(raw, pay[2:-4])
    prefix = b""
    if not code and header:
        got_hdr = _deflate_header_try(raw, pay[2:-4],
                                      big=header_big)
        if got_hdr is not None:
            code, prefix = got_hdr
    if not code:
        return None
    return code, pay[:2] + pay[-4:] + prefix + raw


def _pdf_try_stream(pay: bytes, names, room: int,
                    header=True, header_big=False):
    """(kind, code, stocke) ou None. kind 1 = Flate
    seul, 2/4 = ASCII85+Flate, 3/5 = ASCII85 seul
    (2/3 cadre ReportLab sans <~, 4/5 cadre Adobe)."""
    if names[0] == b"ASCII85Decode":
        try:
            dec = _b64.a85decode(pay.strip(), adobe=True)
        except Exception:
            return None
        if _b64.a85encode(dec) + b"~>" == pay:
            base = 2
        elif _b64.a85encode(dec, adobe=True) == pay:
            base = 4
        else:
            return None  # espaces/z/raccourcis : litteral
        if len(names) == 2 and names[1] == b"FlateDecode":
            got = _pdf_flate_stored(dec, room, header,
                                header_big)
            if got is None:
                return None
            return base, got[0], got[1]
        if len(dec) > room:
            return None
        return base + 1, 0, dec
    got = _pdf_flate_stored(pay, room, header,
                            header_big)
    if got is None:
        return None
    return 1, got[0], got[1]


def _pdf_segments(data: bytes, header=True,
                  header_big=False):
    """Segments PDF v5.9 ou None. Le dictionnaire du
    flux est cherche dans les 4 Kio avant le mot-cle
    stream (apres le dernier endobj) ; /Length direct
    borne le payload exactement, sinon recherche de
    endstream avec variantes de fin de ligne. Tout flux
    non exactement reproductible (DCTDecode nu, chiffre,
    ASCIIHex, abreviations d'images inline, deflate
    d'une autre implementation) reste litteral."""
    n = len(data)
    segs = []  # (kind, stocke, longueur_payload, code)
    repro = 0
    stored_total = 0
    cursor = 0
    accepted_end = 0
    for m in _PDF_STREAM_RE.finditer(data):
        start = m.end()
        if start < accepted_end:
            continue  # dans un flux deja accepte
        window = data[max(0, m.start() - 4096):m.start()]
        cut = window.rfind(b"endobj")
        if cut >= 0:
            window = window[cut + 6:]
        fms = list(_PDF_FILTER_RE.finditer(window))
        if not fms:
            continue
        names = re.findall(rb"/([A-Za-z0-9]+)",
                           fms[-1].group(1))
        if names != [b"FlateDecode"] and not (
                names and names[0] == b"ASCII85Decode"
                and len(names) <= 2):
            continue
        payloads = []
        lms = list(_PDF_LENGTH_RE.finditer(window))
        if lms:
            ln = int(lms[-1].group(1))
            if 0 < ln <= n - start:
                payloads = [data[start:start + ln]]
        # Critique v5.9 : un /Length faux ne doit pas
        # perdre le flux ; repli sur les payloads bornes
        # par endstream (4 premieres occurrences : un
        # faux endstream dans le payload ne bloque plus).
        end = start
        for _ in range(4):
            end = data.find(b"endstream", end)
            if end < 0:
                break
            pay = data[start:end]
            for cand in (pay,
                         pay[:-2] if pay.endswith(b"\r\n")
                         else pay[:-1]
                         if pay.endswith((b"\n", b"\r"))
                         else pay):
                if cand not in payloads:
                    payloads.append(cand)
            end += 9
        room = _container_cap(data) - stored_total
        if room < 0:
            break
        for pay in payloads:
            if len(pay) < 32:
                continue
            got = _pdf_try_stream(pay, names, room,
                                  header, header_big)
            if got is None:
                continue
            kind, code, stored = got
            if start > cursor:
                segs.append((0, data[cursor:start], 0, 0))
            segs.append((kind, stored, len(pay), code))
            repro += len(pay)
            stored_total += len(stored)
            cursor = start + len(pay)
            accepted_end = cursor
            break
    if not repro:
        return None
    if cursor < n:
        segs.append((0, data[cursor:], 0, 0))
    return segs, repro, stored_total, n - repro


def _pdf_candidate_payload(data: bytes, header=True,
                           header_big=False):
    """Payload mode 12 tid 25 ou None. Memes portes que
    PNG v5.8 (reproductible >= 40 %, expansion bornee,
    rendu si < 99 %). Corps solide lzma-6 et bz2-9 plus
    petit, bz2 seulement si corps <= 8 Mio (sur les
    gros corps type images JPEG deballees, bz2-9 coute
    des minutes pour un gain improbable face a lzma-6 ;
    limite nommee dans pdf59_results.md)."""
    got = _pdf_segments(data, header, header_big)
    if got is None:
        return None
    segs, repro, stored_total, literal = got
    if repro < 0.40 * len(data):
        return None
    if stored_total > _container_cap(data):
        return None
    if len(segs) > 200001:
        return None
    body = bytearray()
    put_varint(body, len(segs))
    for kind, stored, slot_len, code in segs:
        put_varint(body, kind)
        put_varint(body, len(stored))
        put_varint(body, slot_len)
        put_varint(body, code)
    for kind, stored, slot_len, code in segs:
        body += stored
    cands = []
    if _lzma is not None:
        cands.append((9, _codec_compress(9, bytes(body))))
    if _lzma is None or len(body) <= 8388608:
        cands.append((4, _codec_compress(4, bytes(body))))
    codec, comp = min(cands, key=lambda c: len(c[1]))
    out = bytearray([25, codec])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(comp))
    out += comp
    if len(out) >= 0.99 * len(data):
        return None
    if _pdf_decode(bytes(body), len(data)) != data:
        return None
    return bytes(out), literal / len(data)


def _pdf_decode(body: bytes, body_len: int) -> bytes:
    if not body:
        raise ValueError("PDF vide")
    try:
        nseg, pos = get_varint(body, 0)
    except IndexError:
        raise ValueError("PDF : descripteurs tronques")
    if nseg > 200001:
        raise ValueError("PDF : trop de segments")
    descs = []
    try:
        for _ in range(nseg):
            kind, pos = get_varint(body, pos)
            size, pos = get_varint(body, pos)
            slot_len, pos = get_varint(body, pos)
            code, pos = get_varint(body, pos)
            # Codes 14-16 (Z_FILTERED) jamais emis par
            # l'encodeur PDF : rejetes au decodage, y
            # compris en variante en-tetes (114-116).
            if kind > 5 or (code > 13 and not (
                    _DEFLATE_HDR_BASE + 1 <= code
                    <= _DEFLATE_HDR_BASE + 13)
                    and not (_DEFLATE_CORR_BASE + 1
                             <= code
                             <= _DEFLATE_CORR_BASE + 13)) \
                    or size > len(body) \
                    or slot_len > body_len:
                raise ValueError("PDF : descripteur inconnu")
            descs.append((kind, size, slot_len, code))
    except IndexError:
        raise ValueError("PDF : descripteurs tronques")
    out = bytearray()
    for kind, size, slot_len, code in descs:
        stored = body[pos:pos + size]
        if len(stored) != size:
            raise ValueError("PDF tronque")
        pos += size
        if kind == 0:
            if slot_len or code:
                raise ValueError("PDF : litteral incoherent")
            out += stored
            continue
        if kind in (1, 2, 4):  # flux zlib a reconstruire
            if not code or len(stored) < 6:
                raise ValueError("PDF : flux incoherent")
            if code > _DEFLATE_CORR_BASE:
                stream = stored[:2] \
                    + _deflate_corr_decode(
                        code, stored[6:]) \
                    + stored[2:6]
            elif code > _DEFLATE_HDR_BASE:
                stream = stored[:2] \
                    + _deflate_header_decode(
                        code, stored[6:]) \
                    + stored[2:6]
            else:
                level, mem, strat = \
                    _DEFLATE_PARAMS[code - 1]
                co = zlib.compressobj(
                    level, zlib.DEFLATED, -15, mem, strat)
                parts = [stored[:2]]
                for off in range(6, len(stored), 262144):
                    parts.append(co.compress(
                        stored[off:off + 262144]))
                parts.append(co.flush())
                parts.append(stored[2:6])
                stream = b"".join(parts)
        else:  # ASCII85 seul : stocke = octets decodes
            if code:
                raise ValueError("PDF : flux incoherent")
            stream = stored
        if kind in (2, 3):
            stream = _b64.a85encode(stream) + b"~>"
        elif kind in (4, 5):
            stream = _b64.a85encode(stream, adobe=True)
        if len(stream) != slot_len:
            raise ValueError("PDF : longueur de flux fausse")
        out += stream
        if len(out) > body_len:
            raise ValueError(
                "PDF : longueur reconstruite fausse")
    if pos != len(body):
        raise ValueError("PDF : octets trainants")
    if len(out) != body_len:
        raise ValueError("PDF : longueur reconstruite fausse")
    return bytes(out)



# --- v6.1 : JPEG baseline deballe (tid 26). Meme famille
# precomp/Lepton que v5.7-v6.0, appliquee au scan Huffman
# JPEG : squelette verbatim (segments avant SOS, EOI et
# trailing) + symboles Huffman regroupes par (composante
# du scan, position zigzag k=0..63, k=0 = categorie DC)
# + bits d'amplitude (extra bits) packes en un flux
# separe, le tout en solide lzma-6/bz2-9 plus petit.
# Oracle mesure avant integration : separation simple
# symboles/amplitudes -4,2 % sur hero.jpg reel, le
# regroupement (composante, k) porte le solide a
# -11,1 % ; les bits d'amplitude seuls sont
# incompressibles (Lepton gagne plus avec un modele de
# contexte des coefficients, hors perimetre Python
# rapide). Baseline/extended sequential Huffman (SOF0/
# SOF1, precision 8, un seul scan entrelace ou
# non-entrelace, restart DRI) seulement : progressif,
# arithmetique, sans perte et 12 bits rejetes vers le
# tournoi. Reconstruction exacte verifiee a la
# compression comme les autres conteneurs. Familles
# connues (Lepton, JPEG XL), nouveaute non demontree.

def _jpeg_parse_header(data: bytes):
    """En-tete JPEG baseline ou None : (prefix_len, h, w,
    comps, dri, scan, dht). prefix_len inclut le segment
    SOS ; comps = [(id, H, V)], scan = [(id, td, ta)],
    dht = {classe<<4|id: (counts16, syms)}."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    pos = 2
    dht = {}
    sof = None
    dri = 0
    while pos + 1 < len(data):
        if data[pos] != 0xFF:
            return None
        marker = data[pos + 1]
        if marker == 0xFF:  # octet de remplissage
            pos += 1
            continue
        if marker == 0x00 or marker == 0xD8:
            return None
        if marker == 0x01 or 0xD0 <= marker <= 0xD9:
            return None  # RST/EOI avant SOS : pas un scan unique
        if pos + 4 > len(data):
            return None
        ln = int.from_bytes(data[pos + 2:pos + 4], "big")
        if ln < 2 or pos + 2 + ln > len(data):
            return None
        seg = data[pos + 4:pos + 2 + ln]
        if marker == 0xC4:  # DHT
            i = 0
            while i < len(seg):
                if i + 17 > len(seg):
                    return None
                counts = seg[i + 1:i + 17]
                n = sum(counts)
                if n > 256 or i + 17 + n > len(seg):
                    return None
                # Sur-souscrit (Kraft > 1) rejete ; incomplet
                # admis (tables JPEG reelles parfois creuses).
                kraft = sum(c << (16 - l)
                            for l, c in enumerate(counts, 1))
                if kraft > (1 << 16):
                    return None
                dht[seg[i]] = (counts, seg[i + 17:i + 17 + n])
                i += 17 + n
        elif marker in (0xC0, 0xC1):  # SOF0/SOF1 Huffman
            if sof is not None or len(seg) < 6:
                return None
            prec = seg[0]
            h = int.from_bytes(seg[1:3], "big")
            w = int.from_bytes(seg[3:5], "big")
            ncomp = seg[5]
            if prec != 8 or not h or not w \
                    or not 1 <= ncomp <= 4 \
                    or len(seg) != 6 + 3 * ncomp:
                return None
            comps = []
            for j in range(ncomp):
                cid, hv = seg[6 + 3 * j], seg[7 + 3 * j]
                if not 1 <= hv >> 4 <= 4 \
                        or not 1 <= hv & 15 <= 4:
                    return None
                comps.append((cid, hv >> 4, hv & 15))
            if len({c[0] for c in comps}) != ncomp \
                    or sum(c[1] * c[2] for c in comps) > 10:
                return None
            sof = (h, w, comps)
        elif marker == 0xDD:  # DRI
            if ln != 4:
                return None
            dri = int.from_bytes(seg[:2], "big")
        elif marker == 0xDA:  # SOS
            if sof is None or not seg:
                return None
            ns = seg[0]
            if not 1 <= ns <= 4 or len(seg) != 4 + 2 * ns:
                return None
            if seg[1 + 2 * ns] != 0 \
                    or seg[2 + 2 * ns] != 63 \
                    or seg[3 + 2 * ns] != 0:
                return None  # parametres progressifs
            h, w, comps = sof
            if ns > 1 and ns != len(comps):
                return None  # scan partiel : multi-scan probable
            ids = {c[0] for c in comps}
            scan = []
            for j in range(ns):
                cid, tt = seg[1 + 2 * j], seg[2 + 2 * j]
                if cid not in ids or cid in [s[0] for s in scan] \
                        or tt >> 4 > 3 or tt & 15 > 3:
                    return None
                scan.append((cid, tt >> 4, tt & 15))
            for _cid, td, ta in scan:
                if td not in dht or (0x10 | ta) not in dht:
                    return None
            return (pos + 2 + ln, h, w, comps, dri, scan, dht)
        elif marker == 0xCC:  # DAC arithmetique
            return None
        elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8):
            return None  # autre SOF (progressif, sans perte...)
        pos += 2 + ln
    return None


def _jpeg_mcu_grid(h, w, comps, scan):
    """(mcux, mcuy, blocs par MCU) : [(index scan, nb blocs)]
    dans l'ordre du scan entrelace ; non-entrelace = 1
    composante, MCU = 1 bloc."""
    compmap = {c[0]: c for c in comps}
    hmax = max(c[1] for c in comps)
    vmax = max(c[2] for c in comps)
    if len(scan) == 1:
        _cid, hh, vv = compmap[scan[0][0]]
        bw = -(-(-(-w * hh // hmax)) // 8)
        bh = -(-(-(-h * vv // vmax)) // 8)
        return bw, bh, [(0, 1)]
    mcux = -(-w // (8 * hmax))
    mcuy = -(-h // (8 * vmax))
    blocks = []
    for idx, (cid, _td, _ta) in enumerate(scan):
        _c, hh, vv = compmap[cid]
        blocks.append((idx, hh * vv))
    return mcux, mcuy, blocks


def _jpeg_huff_tables(dht):
    """Tables de decodage (lookup 10 bits + lent) et
    d'encodage par cle DHT, ou None si symbole duplique."""
    dec = {}
    enc = {}
    for key, (counts, syms) in dht.items():
        tab = [None] * 1024
        slow = {}
        code = 0
        k = 0
        enc_tab = [None] * 256
        for ln in range(1, 17):
            for _ in range(counts[ln - 1]):
                s = syms[k]
                k += 1
                if enc_tab[s] is not None:
                    return None
                enc_tab[s] = (code, ln)
                if ln <= 10:
                    base = code << (10 - ln)
                    entry = (s, ln)
                    for j in range(base, base + (1 << (10 - ln))):
                        tab[j] = entry
                else:
                    slow[(ln, code)] = s
                code += 1
            code <<= 1
        dec[key] = (tab, slow)
        enc[key] = enc_tab
    return dec, enc


def _jpeg_extract_scan(data: bytes, start: int, nseg: int):
    """Segments du scan (debourres) ou None : (segments,
    fills, suffixe). fills[i] = octets FF de remplissage
    avant le marqueur qui termine le segment i ; suffixe
    commence au marqueur EOI. RST doivent suivre le cycle
    D0..D7 et le nombre de segments doit etre nseg."""
    segs = []
    fills = []
    cur = bytearray()
    fill = 0
    i = start
    n = len(data)
    while i < n:
        b = data[i]
        if b != 0xFF:
            cur.append(b)
            i += 1
            continue
        if i + 1 >= n:
            return None
        nb = data[i + 1]
        if nb == 0x00:
            cur.append(0xFF)
            i += 2
        elif nb == 0xFF:
            fill += 1
            i += 1
        elif 0xD0 <= nb <= 0xD7:
            if nb != 0xD0 + (len(segs) % 8):
                return None
            segs.append(bytes(cur))
            fills.append(fill)
            cur = bytearray()
            fill = 0
            i += 2
        elif nb == 0xD9:
            segs.append(bytes(cur))
            fills.append(fill)
            if len(segs) != nseg:
                return None
            return segs, fills, data[i:]
        else:
            return None  # marqueur inattendu (autre scan...)
    return None


def _jpeg_candidate_payload(data: bytes):
    """Payload mode 12 tid 26 ou None. Porte taille
    8 Kio..32 Mio (parse Python lineaire, borne le temps
    auto), rendu seulement si < 99 % du fichier, corps
    solide bz2-9/lzma-6 plus petit comme PNG."""
    if not 8192 <= len(data) <= 33554432:
        return None
    hdr = _jpeg_parse_header(data)
    if hdr is None:
        return None
    prefix_len, h, w, comps, dri, scan, dht = hdr
    mcux, mcuy, blocks = _jpeg_mcu_grid(h, w, comps, scan)
    total_mcu = mcux * mcuy
    nblocks = total_mcu * sum(nb for _i, nb in blocks)
    if total_mcu <= 0 or nblocks > 8000000:
        return None
    nseg = -(-total_mcu // dri) if dri else 1
    got = _jpeg_extract_scan(data, prefix_len, nseg)
    if got is None:
        return None
    segs, fills, suffix = got
    tables = _jpeg_huff_tables(dht)
    if tables is None:
        return None
    dec, _enc = tables
    ns = len(scan)
    streams = [bytearray() for _ in range(ns * 64)]
    extra = bytearray()
    ex_buf = 0
    ex_n = 0
    pads = bytearray()
    # Sequence de blocs par MCU : (index scan, table DC,
    # table AC) repete selon l'echantillonnage.
    seq = []
    for idx, nb in blocks:
        _cid, td, ta = scan[idx]
        seq.extend([(idx, dec[td], dec[0x10 | ta])] * nb)
    mcu = 0
    for seg in segs:
        seg_mcu = min(dri, total_mcu - mcu) if dri \
            else total_mcu
        buf = 0
        nbits = 0
        i = 0
        seg_len = len(seg)
        for _ in range(seg_mcu):
            for idx, (dtab, dslow), (atab, aslow) in seq:
                base = idx * 64
                # DC : categorie seule dans le flux k=0.
                if nbits < 16:
                    while nbits <= 56 and i < seg_len:
                        buf = (buf << 8) | seg[i]
                        i += 1
                        nbits += 8
                peek = (buf >> (nbits - 10)) & 1023 \
                    if nbits >= 10 else (buf << (10 - nbits)) & 1023
                entry = dtab[peek]
                if entry is None:
                    if nbits < 10:
                        return None
                    code = (buf >> (nbits - 10)) & 1023
                    nbits -= 10
                    buf &= (1 << nbits) - 1 if nbits else 0
                    ln = 10
                    while (ln, code) not in dslow:
                        if ln >= 16:
                            return None
                        if nbits < 1:
                            if i >= seg_len:
                                return None
                            buf = seg[i]
                            i += 1
                            nbits = 8
                        code = (code << 1) | (buf >> (nbits - 1))
                        nbits -= 1
                        buf &= (1 << nbits) - 1 if nbits else 0
                        ln += 1
                    s = dslow[(ln, code)]
                else:
                    s, ln = entry
                    if ln > nbits:
                        return None
                    nbits -= ln
                    buf &= (1 << nbits) - 1 if nbits else 0
                if s > 11:
                    return None
                streams[base].append(s)
                if s:
                    if nbits < s:
                        while nbits <= 56 and i < seg_len:
                            buf = (buf << 8) | seg[i]
                            i += 1
                            nbits += 8
                        if nbits < s:
                            return None
                    v = (buf >> (nbits - s)) & ((1 << s) - 1)
                    nbits -= s
                    buf &= (1 << nbits) - 1 if nbits else 0
                    ex_buf = (ex_buf << s) | v
                    ex_n += s
                    while ex_n >= 8:
                        ex_n -= 8
                        extra.append((ex_buf >> ex_n) & 255)
                    ex_buf &= (1 << ex_n) - 1 if ex_n else 0
                # AC jusqu'a EOB ou k=64.
                k = 1
                while k < 64:
                    if nbits < 16:
                        while nbits <= 56 and i < seg_len:
                            buf = (buf << 8) | seg[i]
                            i += 1
                            nbits += 8
                    peek = (buf >> (nbits - 10)) & 1023 \
                        if nbits >= 10 \
                        else (buf << (10 - nbits)) & 1023
                    entry = atab[peek]
                    if entry is None:
                        if nbits < 10:
                            return None
                        code = (buf >> (nbits - 10)) & 1023
                        nbits -= 10
                        buf &= (1 << nbits) - 1 if nbits else 0
                        ln = 10
                        while (ln, code) not in aslow:
                            if ln >= 16:
                                return None
                            if nbits < 1:
                                if i >= seg_len:
                                    return None
                                buf = seg[i]
                                i += 1
                                nbits = 8
                            code = (code << 1) \
                                | (buf >> (nbits - 1))
                            nbits -= 1
                            buf &= (1 << nbits) - 1 if nbits else 0
                            ln += 1
                        s = aslow[(ln, code)]
                    else:
                        s, ln = entry
                        if ln > nbits:
                            return None
                        nbits -= ln
                        buf &= (1 << nbits) - 1 if nbits else 0
                    streams[base + k].append(s)
                    r = s >> 4
                    size = s & 15
                    if size == 0:
                        if r == 15:  # ZRL
                            k += 16
                            if k > 64:
                                return None
                            continue
                        if r:
                            return None
                        break  # EOB
                    if size > 10:
                        return None
                    k += r + 1
                    if k > 64:
                        return None
                    if nbits < size:
                        while nbits <= 56 and i < seg_len:
                            buf = (buf << 8) | seg[i]
                            i += 1
                            nbits += 8
                        if nbits < size:
                            return None
                    v = (buf >> (nbits - size)) \
                        & ((1 << size) - 1)
                    nbits -= size
                    buf &= (1 << nbits) - 1 if nbits else 0
                    ex_buf = (ex_buf << size) | v
                    ex_n += size
                    while ex_n >= 8:
                        ex_n -= 8
                        extra.append((ex_buf >> ex_n) & 255)
                    ex_buf &= (1 << ex_n) - 1 if ex_n else 0
        mcu += seg_mcu
        # Fin de segment : bits restants = padding du
        # dernier octet, aucun octet non lu.
        if i != seg_len or nbits >= 8:
            return None
        pad_word = nbits | (buf << 3)
        pads.append(pad_word & 255)
        pads.append(pad_word >> 8)
    if ex_n:
        extra.append((ex_buf << (8 - ex_n)) & 255)
    prefix = data[:prefix_len]
    body = bytearray()
    put_varint(body, len(prefix))
    put_varint(body, len(suffix))
    put_varint(body, ns)
    put_varint(body, nseg)
    put_varint(body, 1 if any(fills) else 0)
    for st in streams:
        put_varint(body, len(st))
    put_varint(body, len(extra))
    if any(fills):
        for f in fills:
            put_varint(body, f)
    body += prefix
    body += suffix
    for st in streams:
        body += st
    body += pads
    body += extra
    cands = [(4, _codec_compress(4, bytes(body)))]
    if _lzma is not None:
        cands.append((9, _codec_compress(9, bytes(body))))
    codec, comp = min(cands, key=lambda c: len(c[1]))
    out = bytearray([26, codec])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(comp))
    out += comp
    if len(out) >= 0.99 * len(data):
        return None
    if _jpeg_decode(bytes(body), len(data)) != data:
        return None
    literal = (len(prefix) + len(suffix)) / len(data)
    return bytes(out), literal


def _jpeg_varint(body: bytes, pos: int):
    # Varint borne a 6 octets (critique v6.1 : get_varint
    # generique est quadratique sur continuation longue ;
    # toutes les valeurs JPEG tiennent en 35 bits).
    value = 0
    shift = 0
    for _ in range(6):
        if pos >= len(body):
            raise IndexError("varint tronque")
        byte = body[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
        shift += 7
    raise ValueError("JPEG : varint trop long")


def _jpeg_decode(body: bytes, body_len: int) -> bytes:
    if not body:
        raise ValueError("JPEG vide")
    try:
        prefix_len, pos = _jpeg_varint(body, 0)
        suffix_len, pos = _jpeg_varint(body, pos)
        ns, pos = _jpeg_varint(body, pos)
        nseg, pos = _jpeg_varint(body, pos)
        fill_flag, pos = _jpeg_varint(body, pos)
        if not 1 <= ns <= 4 or nseg < 1 or nseg > 8000000 \
                or fill_flag not in (0, 1):
            raise ValueError("JPEG : descripteur incoherent")
        stream_lens = []
        for _ in range(ns * 64):
            ln, pos = _jpeg_varint(body, pos)
            stream_lens.append(ln)
        extra_len, pos = _jpeg_varint(body, pos)
        fills = []
        if fill_flag:
            for _ in range(nseg):
                fill, pos = _jpeg_varint(body, pos)
                if fill > 1048576:
                    raise ValueError("JPEG : fill excessif")
                fills.append(fill)
    except IndexError:
        raise ValueError("JPEG : descripteurs tronques")
    total = prefix_len + suffix_len + sum(stream_lens) \
        + 2 * nseg + extra_len
    if pos + total != len(body):
        raise ValueError("JPEG : longueur de corps fausse")
    # Critique v6.1 constat 1 : la somme des fills est
    # bornee par la longueur reconstruite avant toute
    # emission (un corps crafte de 14 Kio allouait 2 Gio).
    if prefix_len + suffix_len + sum(fills) > body_len:
        raise ValueError("JPEG : fills excessifs")
    if not fills:
        fills = [0] * nseg
    prefix = body[pos:pos + prefix_len]
    pos += prefix_len
    suffix = body[pos:pos + suffix_len]
    pos += suffix_len
    if suffix[:2] != b"\xff\xd9":
        raise ValueError("JPEG : suffixe sans EOI")
    streams = []
    for ln in stream_lens:
        streams.append(body[pos:pos + ln])
        pos += ln
    pads = body[pos:pos + 2 * nseg]
    pos += 2 * nseg
    extra = body[pos:pos + extra_len]
    hdr = _jpeg_parse_header(prefix)
    if hdr is None or hdr[0] != prefix_len:
        raise ValueError("JPEG : squelette incoherent")
    _pl, h, w, comps, dri, scan, dht = hdr
    if len(scan) != ns:
        raise ValueError("JPEG : composantes incoherentes")
    mcux, mcuy, blocks = _jpeg_mcu_grid(h, w, comps, scan)
    total_mcu = mcux * mcuy
    if total_mcu <= 0 \
            or total_mcu * sum(nb for _i, nb in blocks) \
            > 8000000:
        raise ValueError("JPEG : grille excessive")
    if nseg != (-(-total_mcu // dri) if dri else 1):
        raise ValueError("JPEG : segments incoherents")
    tables = _jpeg_huff_tables(dht)
    if tables is None:
        raise ValueError("JPEG : tables incoherentes")
    _dec, enc = tables
    seq = []
    for idx, nb in blocks:
        _cid, td, ta = scan[idx]
        seq.extend([(idx, enc[td], enc[0x10 | ta])] * nb)
    ptr = [0] * (ns * 64)
    ex_i = 0
    ex_buf = 0
    ex_n = 0
    out = bytearray(prefix)
    mcu = 0
    for seg_idx in range(nseg):
        seg_mcu = min(dri, total_mcu - mcu) if dri \
            else total_mcu
        scan_out = bytearray()
        bit_buf = 0
        bit_n = 0
        for _ in range(seg_mcu):
            for idx, denc, aenc in seq:
                base = idx * 64
                st = streams[base]
                p = ptr[base]
                if p >= len(st):
                    raise ValueError("JPEG : flux DC epuise")
                s = st[p]
                ptr[base] = p + 1
                if s > 11 or denc[s] is None:
                    raise ValueError("JPEG : categorie DC fausse")
                code, ln = denc[s]
                v = 0
                if s:
                    while ex_n < s and ex_i < extra_len:
                        ex_buf = (ex_buf << 8) | extra[ex_i]
                        ex_i += 1
                        ex_n += 8
                    if ex_n < s:
                        raise ValueError("JPEG : amplitudes epuisees")
                    v = (ex_buf >> (ex_n - s)) & ((1 << s) - 1)
                    ex_n -= s
                    ex_buf &= (1 << ex_n) - 1 if ex_n else 0
                bit_buf = (bit_buf << (ln + s)) | (code << s) | v
                bit_n += ln + s
                while bit_n >= 8:
                    bit_n -= 8
                    byte = (bit_buf >> bit_n) & 255
                    scan_out.append(byte)
                    if byte == 0xFF:
                        scan_out.append(0)
                bit_buf &= (1 << bit_n) - 1 if bit_n else 0
                k = 1
                while k < 64:
                    st = streams[base + k]
                    p = ptr[base + k]
                    if p >= len(st):
                        raise ValueError("JPEG : flux AC epuise")
                    s = st[p]
                    ptr[base + k] = p + 1
                    if aenc[s] is None:
                        raise ValueError("JPEG : symbole AC sans code")
                    r = s >> 4
                    size = s & 15
                    if size == 0:
                        if r == 15:
                            k += 16
                            if k > 64:
                                raise ValueError("JPEG : ZRL hors bloc")
                        elif r:
                            raise ValueError("JPEG : symbole AC faux")
                        else:
                            k = 64  # EOB
                    else:
                        if size > 10:
                            raise ValueError("JPEG : amplitude AC fausse")
                        k += r + 1
                        if k > 64:
                            raise ValueError("JPEG : run hors bloc")
                    code, ln = aenc[s]
                    v = 0
                    if size:
                        while ex_n < size and ex_i < extra_len:
                            ex_buf = (ex_buf << 8) | extra[ex_i]
                            ex_i += 1
                            ex_n += 8
                        if ex_n < size:
                            raise ValueError(
                                "JPEG : amplitudes epuisees")
                        v = (ex_buf >> (ex_n - size)) \
                            & ((1 << size) - 1)
                        ex_n -= size
                        ex_buf &= (1 << ex_n) - 1 if ex_n else 0
                    bit_buf = (bit_buf << (ln + size)) \
                        | (code << size) | v
                    bit_n += ln + size
                    while bit_n >= 8:
                        bit_n -= 8
                        byte = (bit_buf >> bit_n) & 255
                        scan_out.append(byte)
                        if byte == 0xFF:
                            scan_out.append(0)
                    bit_buf &= (1 << bit_n) - 1 if bit_n else 0
        mcu += seg_mcu
        pad = pads[2 * seg_idx] | (pads[2 * seg_idx + 1] << 8)
        pad_len = pad & 7
        pad_val = pad >> 3
        if pad_val >= (1 << pad_len) if pad_len else pad_val:
            raise ValueError("JPEG : padding incoherent")
        # Le padding complete le dernier octet du segment :
        # bit_n bits en attente + pad_len = multiple de 8,
        # et pad_len < 8 (0 si deja aligne).
        if (bit_n + pad_len) % 8 or (bit_n == 0 and pad_len) \
                or (bit_n and not pad_len):
            raise ValueError("JPEG : alignement incoherent")
        if pad_len:
            bit_buf = (bit_buf << pad_len) | pad_val
            bit_n += pad_len
            while bit_n >= 8:
                bit_n -= 8
                byte = (bit_buf >> bit_n) & 255
                scan_out.append(byte)
                if byte == 0xFF:
                    scan_out.append(0)
            bit_buf &= (1 << bit_n) - 1 if bit_n else 0
        if bit_n:
            raise ValueError("JPEG : bits residuels")
        out += scan_out
        out += b"\xff" * fills[seg_idx]
        if seg_idx + 1 < nseg:
            out += bytes((0xFF, 0xD0 + (seg_idx % 8)))
    out += suffix
    for idx in range(ns * 64):
        if ptr[idx] != stream_lens[idx]:
            raise ValueError("JPEG : flux non consommes")
    if ex_i != extra_len or ex_n >= 8 or ex_buf:
        raise ValueError("JPEG : amplitudes non consommees")
    if len(out) != body_len:
        raise ValueError("JPEG : longueur reconstruite fausse")
    return bytes(out)



# --- v6.2 : JPEG progressif deballe (tid 27). Meme famille
# Lepton/precomp que v6.1, etendue aux scans multiples
# SOF2 : squelette verbatim (segments entre scans, EOI et
# trailing) + symboles Huffman regroupes par (composante,
# position zigzag k au moment du decodage) + bits
# supplementaires en un flux separe (amplitudes DC/AC
# premier scan, signes, bits de correction des scans de
# raffinement, bits EOBRUN, bits DC de raffinement), le
# tout en solide lzma-6/bz2-9 plus petit. Oracle mesure
# avant integration sur les progressifs reels mozjpeg de
# l'espace de travail (selection spectrale + approximation
# successive, tables optimisees par scan) : gain faible
# (-0,6 a -2,6 %, une perte rejetee par la porte 99 %),
# parce que les tables par scan sont deja optimisees,
# contrairement au baseline v6.1 (-11 %). L'etat des
# coefficients est suivi exactement (regles T.81 annexe G /
# jdphuff : EOBRUN, correction des coefficients deja non
# nuls, test (coef & p1) == 0) pour savoir ou tombent les
# bits de correction ; reconstruction exacte verifiee a la
# compression. Ablation jpeg_prog_candidate=False
# reproduit v6.1 exacte. Familles connues (Lepton, JPEG
# XL), nouveaute non demontree.

def _jpeg_prog_walk(data, pos, end, state):
    """Marche les segments litteraux de data[pos:end].
    Retourne ('sos', scan, pos_apres_sos), ('eoi', None,
    pos_marqueur) ou None. scan = (composantes, ss, se, ah,
    al, dri, dht_snapshot). state mute : sof/dht/dri."""
    while pos + 1 < end:
        if data[pos] != 0xFF:
            return None
        marker = data[pos + 1]
        if marker == 0xFF:  # remplissage
            pos += 1
            continue
        if marker == 0x00 or marker == 0xD8 \
                or marker == 0x01 or 0xD0 <= marker <= 0xD7:
            return None
        if marker == 0xD9:
            return ("eoi", None, pos)
        if pos + 4 > end:
            return None
        ln = int.from_bytes(data[pos + 2:pos + 4], "big")
        if ln < 2 or pos + 2 + ln > end:
            return None
        seg = data[pos + 4:pos + 2 + ln]
        if marker == 0xC4:  # DHT
            i = 0
            while i < len(seg):
                if i + 17 > len(seg):
                    return None
                counts = seg[i + 1:i + 17]
                n = sum(counts)
                if n > 256 or i + 17 + n > len(seg):
                    return None
                kraft = sum(c << (16 - l)
                            for l, c in enumerate(counts, 1))
                if kraft > (1 << 16):
                    return None
                state["dht"][seg[i]] = (
                    counts, seg[i + 17:i + 17 + n])
                i += 17 + n
        elif marker == 0xC2:  # SOF2 progressif Huffman
            if state["sof"] is not None or len(seg) < 6:
                return None
            prec = seg[0]
            h = int.from_bytes(seg[1:3], "big")
            w = int.from_bytes(seg[3:5], "big")
            ncomp = seg[5]
            if prec != 8 or not h or not w \
                    or not 1 <= ncomp <= 4 \
                    or len(seg) != 6 + 3 * ncomp:
                return None
            comps = []
            for j in range(ncomp):
                cid, hv = seg[6 + 3 * j], seg[7 + 3 * j]
                if not 1 <= hv >> 4 <= 4 \
                        or not 1 <= hv & 15 <= 4:
                    return None
                comps.append((cid, hv >> 4, hv & 15))
            if len({c[0] for c in comps}) != ncomp \
                    or sum(c[1] * c[2] for c in comps) > 10:
                return None
            state["sof"] = (h, w, comps)
        elif marker == 0xDD:  # DRI
            if ln != 4:
                return None
            state["dri"] = int.from_bytes(seg[:2], "big")
        elif marker == 0xDA:  # SOS
            if state["sof"] is None or not seg:
                return None
            ns = seg[0]
            if not 1 <= ns <= 4 or len(seg) != 4 + 2 * ns:
                return None
            ss = seg[1 + 2 * ns]
            se = seg[2 + 2 * ns]
            ah = seg[3 + 2 * ns] >> 4
            al = seg[3 + 2 * ns] & 15
            if al > 13 or (ah and al != ah - 1):
                return None
            if ss == 0:
                if se != 0:
                    return None
            else:
                # Scan AC : une composante, al borne pour
                # l'etat coefficients en int16.
                if ns != 1 or not 1 <= ss <= se <= 63 \
                        or al > 4:
                    return None
            _h, _w, comps = state["sof"]
            ids = {c[0] for c in comps}
            scan = []
            for j in range(ns):
                cid, tt = seg[1 + 2 * j], seg[2 + 2 * j]
                if cid not in ids \
                        or cid in [s[0] for s in scan] \
                        or tt >> 4 > 3 or tt & 15 > 3:
                    return None
                scan.append((cid, tt >> 4, tt & 15))
            for _cid, td, ta in scan:
                if ss == 0 and ah == 0 and td not in state["dht"]:
                    return None
                if ss > 0 and (0x10 | ta) not in state["dht"]:
                    return None
            return ("sos",
                    (scan, ss, se, ah, al, state["dri"],
                     dict(state["dht"])),
                    pos + 2 + ln)
        elif marker == 0xCC:  # DAC arithmetique
            return None
        elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8):
            return None  # autre SOF (baseline, sans perte...)
        pos += 2 + ln
    return None


def _jpeg_prog_parse(data: bytes):
    """(h, w, comps, chunks, scans) ou None. chunks[i] =
    litteral avant l'entropie du scan i, dernier chunk =
    segments eventuels + EOI + trailing. scans[i] =
    (scan, ss, se, ah, al, dri, dht, segments, fills)."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    state = {"sof": None, "dht": {}, "dri": 0}
    chunks = []
    scans = []
    pos = 2
    chunk_start = 0
    while True:
        got = _jpeg_prog_walk(data, pos, len(data), state)
        if got is None:
            return None
        kind, scan, newpos = got
        if kind == "eoi":
            chunks.append(data[chunk_start:])
            break
        if len(scans) >= 64:
            return None
        chunks.append(data[chunk_start:newpos])
        # Entropie jusqu'au prochain marqueur non RST.
        segs = []
        fills = []
        cur = bytearray()
        fill = 0
        i = newpos
        n = len(data)
        while i < n:
            b = data[i]
            if b != 0xFF:
                cur.append(b)
                i += 1
                continue
            if i + 1 >= n:
                return None
            nb = data[i + 1]
            if nb == 0x00:
                cur.append(0xFF)
                i += 2
            elif nb == 0xFF:
                fill += 1
                i += 1
            elif 0xD0 <= nb <= 0xD7:
                if nb != 0xD0 + (len(segs) % 8):
                    return None
                segs.append(bytes(cur))
                fills.append(fill)
                cur = bytearray()
                fill = 0
                i += 2
            else:
                break
        if i >= n:
            return None
        segs.append(bytes(cur))
        fills.append(fill)
        scans.append(scan + (segs, fills))
        pos = i
        chunk_start = i
    if state["sof"] is None or not scans:
        return None
    h, w, comps = state["sof"]
    return h, w, comps, chunks, scans


def _jpeg_prog_dims(h, w, comps):
    hmax = max(c[1] for c in comps)
    vmax = max(c[2] for c in comps)
    dims = []
    for _cid, hh, vv in comps:
        bw = -(-(-(-w * hh // hmax)) // 8)
        bh = -(-(-(-h * vv // vmax)) // 8)
        dims.append((bw, bh))
    return dims


class _JpegProgReader:
    __slots__ = ("seg", "i", "buf", "n")

    def __init__(self, seg):
        self.seg = seg
        self.i = 0
        self.buf = 0
        self.n = 0

    def bits(self, k):
        """k bits ou -1 si le segment est epuise."""
        if k == 0:
            return 0
        while self.n < k and self.i < len(self.seg):
            self.buf = (self.buf << 8) | self.seg[self.i]
            self.i += 1
            self.n += 8
        if self.n < k:
            return -1
        v = (self.buf >> (self.n - k)) & ((1 << k) - 1)
        self.n -= k
        self.buf &= (1 << self.n) - 1 if self.n else 0
        return v

    def sym(self, table):
        """Symbole Huffman ou -1 (meme logique que v6.1 :
        lookup 10 bits, chemin lent borne a 16)."""
        tab, slow = table
        if self.n < 16:
            while self.n <= 56 and self.i < len(self.seg):
                self.buf = (self.buf << 8) | self.seg[self.i]
                self.i += 1
                self.n += 8
        peek = (self.buf >> (self.n - 10)) & 1023 \
            if self.n >= 10 else (self.buf << (10 - self.n)) & 1023
        entry = tab[peek]
        if entry is not None:
            s, ln = entry
            if ln > self.n:
                return -1
            self.n -= ln
            self.buf &= (1 << self.n) - 1 if self.n else 0
            return s
        if self.n < 10:
            return -1
        code = (self.buf >> (self.n - 10)) & 1023
        self.n -= 10
        self.buf &= (1 << self.n) - 1 if self.n else 0
        ln = 10
        while (ln, code) not in slow:
            if ln >= 16:
                return -1
            bit = self.bits(1)
            if bit < 0:
                return -1
            code = (code << 1) | bit
            ln += 1
        return slow[(ln, code)]


def _jpeg_prog_coef_place(state, blk, k, val):
    # Etat coefficients creux (critique v6.2 constat 1) :
    # seuls les blocs a coefficients non nuls existent, en
    # dict blk -> (positions triees, {k: valeur}). Un corps
    # crafte a 800 000 blocs nuls n'alloue rien et les
    # boucles EOBRUN de raffinement n'iterent que sur les
    # coefficients non nuls de la bande.
    ent = state.get(blk)
    if ent is None:
        state[blk] = ([k], {k: val})
    elif k in ent[1]:
        ent[1][k] = val
    else:
        ks = ent[0]
        lo, hi = 0, len(ks)
        while lo < hi:
            mid = (lo + hi) // 2
            if ks[mid] < k:
                lo = mid + 1
            else:
                hi = mid
        ks.insert(lo, k)
        ent[1][k] = val


def _jpeg_prog_visits(scans, dims, comp_idx, h, w, comps):
    # Visites de blocs tous scans confondus, bornees par
    # l'appelant (critique v6.2 constat 1 : 64 scans x
    # 800 000 blocs craftes ne doivent pas couter ~200 s).
    hmax = max(c[1] for c in comps)
    vmax = max(c[2] for c in comps)
    visits = 0
    for scan in scans:
        comps_scan, ss = scan[0], scan[1]
        if ss == 0 and len(comps_scan) > 1:
            total = (-(-w // (8 * hmax))) * (-(-h // (8 * vmax)))
            per = sum(comps[comp_idx[cid]][1]
                      * comps[comp_idx[cid]][2]
                      for cid, _td, _ta in comps_scan)
            visits += total * per
        else:
            idx = comp_idx[comps_scan[0][0]]
            visits += dims[idx][0] * dims[idx][1]
    return visits


def _jpeg_prog_candidate_payload(data: bytes):
    """Payload mode 12 tid 27 ou None. Porte taille
    8 Kio..32 Mio et 800 000 blocs (etat coefficients),
    rendu des qu'il bat strictement le fichier."""
    if not 8192 <= len(data) <= 33554432:
        return None
    parsed = _jpeg_prog_parse(data)
    if parsed is None:
        return None
    h, w, comps, chunks, scans = parsed
    dims = _jpeg_prog_dims(h, w, comps)
    if sum(bw * bh for bw, bh in dims) > 800000:
        return None
    comp_idx = {c[0]: i for i, c in enumerate(comps)}
    hmax = max(c[1] for c in comps)
    vmax = max(c[2] for c in comps)
    if _jpeg_prog_visits(scans, dims, comp_idx, h, w, comps) \
            > max(8000000, 32 * len(data)):
        return None
    coef = [dict() for _ in dims]
    streams = [bytearray() for _ in range(len(comps) * 64)]
    extra = bytearray()
    ex = [0, 0]  # buf, nbits

    def put_extra(v, k):
        if not k:
            return
        ex[0] = (ex[0] << k) | v
        ex[1] += k
        while ex[1] >= 8:
            ex[1] -= 8
            extra.append((ex[0] >> ex[1]) & 255)
        ex[0] &= (1 << ex[1]) - 1 if ex[1] else 0

    pads = bytearray()
    fills_all = []
    for scan, ss, se, ah, al, dri, dht, segs, fills in scans:
        tables = _jpeg_huff_tables(dht)
        if tables is None:
            return None
        dec, _enc = tables
        if ss == 0:
            if len(scan) == 1:
                idx = comp_idx[scan[0][0]]
                total = dims[idx][0] * dims[idx][1]
                seq = [(idx, scan[0][1])]
            else:
                total = (-(-w // (8 * hmax))) \
                    * (-(-h // (8 * vmax)))
                seq = []
                for cid, td, _ta in scan:
                    idx = comp_idx[cid]
                    seq.extend([(idx, td)]
                               * (comps[idx][1] * comps[idx][2]))
            if len(segs) != (-(-total // dri) if dri else 1):
                return None
            mcu = 0
            for seg in segs:
                br = _JpegProgReader(seg)
                seg_mcu = min(dri, total - mcu) if dri else total
                for _ in range(seg_mcu):
                    for idx, td in seq:
                        if ah == 0:
                            s = br.sym(dec[td])
                            if s < 0 or s > 11:
                                return None
                            streams[idx * 64].append(s)
                            v = br.bits(s)
                            if v < 0:
                                return None
                            put_extra(v, s)
                        else:
                            v = br.bits(1)
                            if v < 0:
                                return None
                            put_extra(v, 1)
                mcu += seg_mcu
                if br.i != len(seg) or br.n >= 8:
                    return None
                pad_word = br.n | (br.buf << 3)
                pads.append(pad_word & 255)
                pads.append(pad_word >> 8)
            fills_all.extend(fills)
            continue
        # Scan AC, une composante.
        cid, _td, ta = scan[0]
        idx = comp_idx[cid]
        total = dims[idx][0] * dims[idx][1]
        if len(segs) != (-(-total // dri) if dri else 1):
            return None
        state = coef[idx]
        base = idx * 64
        table = dec[0x10 | ta]
        mcu = 0
        for seg in segs:
            br = _JpegProgReader(seg)
            seg_mcu = min(dri, total - mcu) if dri else total
            eobrun = 0
            for blk in range(mcu, mcu + seg_mcu):
                ent = state.get(blk)
                ks, vals = ent if ent else ((), {})
                if ah == 0:
                    if eobrun > 0:
                        eobrun -= 1
                        continue
                    k = ss
                    while k <= se:
                        s = br.sym(table)
                        if s < 0:
                            return None
                        streams[base + k].append(s)
                        r, sz = s >> 4, s & 15
                        if sz == 0:
                            if r < 15:
                                v = br.bits(r)
                                if v < 0:
                                    return None
                                put_extra(v, r)
                                eobrun = (1 << r) + v - 1
                                break
                            k += 16
                            continue
                        if sz > 10:
                            return None
                        k += r
                        if k > se:
                            return None
                        v = br.bits(sz)
                        if v < 0:
                            return None
                        put_extra(v, sz)
                        val = v if v >= (1 << (sz - 1)) \
                            else v - ((1 << sz) - 1)
                        _jpeg_prog_coef_place(
                            state, blk, k, val << al)
                        ent = state[blk]
                        ks, vals = ent
                        k += 1
                else:
                    p1 = 1 << al
                    if eobrun > 0:
                        for k in ks:
                            if ss <= k <= se:
                                c = vals[k]
                                bit = br.bits(1)
                                if bit < 0:
                                    return None
                                put_extra(bit, 1)
                                if bit and not (c & p1):
                                    vals[k] = c + p1 if c > 0 \
                                        else c - p1
                        eobrun -= 1
                        continue
                    k = ss
                    while k <= se:
                        s = br.sym(table)
                        if s < 0:
                            return None
                        streams[base + k].append(s)
                        r, sz = s >> 4, s & 15
                        if sz == 0 and r < 15:
                            v = br.bits(r)
                            if v < 0:
                                return None
                            put_extra(v, r)
                            eobrun = (1 << r) + v
                            for kk in ks:
                                if k <= kk <= se:
                                    c = vals[kk]
                                    bit = br.bits(1)
                                    if bit < 0:
                                        return None
                                    put_extra(bit, 1)
                                    if bit and not (c & p1):
                                        vals[kk] = \
                                            c + p1 if c > 0 \
                                            else c - p1
                            eobrun -= 1
                            break
                        if sz > 1:
                            return None
                        sign = 0
                        if sz == 1:
                            sign = br.bits(1)
                            if sign < 0:
                                return None
                            put_extra(sign, 1)
                        # Avancer sur r coefficients nuls
                        # (16 pour ZRL), correction des non
                        # nuls traverses.
                        run = r if sz else 15
                        placed = False
                        while k <= se:
                            c = vals.get(k, 0)
                            if c:
                                bit = br.bits(1)
                                if bit < 0:
                                    return None
                                put_extra(bit, 1)
                                if bit and not (c & p1):
                                    vals[k] = c + p1 if c > 0 \
                                        else c - p1
                                k += 1
                                continue
                            if run == 0:
                                if sz:
                                    _jpeg_prog_coef_place(
                                        state, blk, k,
                                        p1 if sign else -p1)
                                    ent = state[blk]
                                    ks, vals = ent
                                    placed = True
                                k += 1
                                break
                            run -= 1
                            k += 1
                        if sz and not placed:
                            return None
            mcu += seg_mcu
            if br.i != len(seg) or br.n >= 8:
                return None
            pad_word = br.n | (br.buf << 3)
            pads.append(pad_word & 255)
            pads.append(pad_word >> 8)
        fills_all.extend(fills)
    if ex[1]:
        extra.append((ex[0] << (8 - ex[1])) & 255)
    nseg_total = len(pads) // 2
    body = bytearray()
    put_varint(body, len(scans))
    put_varint(body, len(comps))
    for st in streams:
        put_varint(body, len(st))
    put_varint(body, len(extra))
    put_varint(body, nseg_total)
    put_varint(body, 1 if any(fills_all) else 0)
    for ch in chunks:
        put_varint(body, len(ch))
    if any(fills_all):
        for f in fills_all:
            put_varint(body, f)
    for ch in chunks:
        body += ch
    for st in streams:
        body += st
    body += pads
    body += extra
    cands = [(4, _codec_compress(4, bytes(body)))]
    if _lzma is not None:
        cands.append((9, _codec_compress(9, bytes(body))))
    codec, comp = min(cands, key=lambda c: len(c[1]))
    out = bytearray([27, codec])
    put_varint(out, 0)
    for _ in range(4):
        put_varint(out, 0)
    put_varint(out, 0)
    put_varint(out, len(data))
    put_varint(out, 1)
    put_varint(out, len(comp))
    out += comp
    # Porte plus basse que le baseline v6.1 (99 %) : les
    # tables par scan etant optimisees, le gain reel mesure
    # est de 0,6 a 2,6 % ; tout gain strict est rendu, la
    # selection auto compare ensuite au bz2-9 plein.
    if len(out) >= len(data):
        return None
    if _jpeg_prog_decode(bytes(body), len(data)) != data:
        return None
    literal = sum(len(ch) for ch in chunks) / len(data)
    return bytes(out), literal


def _jpeg_prog_decode(body: bytes, body_len: int) -> bytes:
    if not body:
        raise ValueError("JPEG progressif vide")
    try:
        nscans, pos = _jpeg_varint(body, 0)
        ncomp, pos = _jpeg_varint(body, pos)
        if not 1 <= nscans <= 64 or not 1 <= ncomp <= 4:
            raise ValueError("JPEG progressif : descripteur faux")
        stream_lens = []
        for _ in range(ncomp * 64):
            ln, pos = _jpeg_varint(body, pos)
            stream_lens.append(ln)
        extra_len, pos = _jpeg_varint(body, pos)
        nseg_total, pos = _jpeg_varint(body, pos)
        fill_flag, pos = _jpeg_varint(body, pos)
        if fill_flag not in (0, 1) or nseg_total < nscans \
                or nseg_total > 800000:
            raise ValueError("JPEG progressif : segments faux")
        chunk_lens = []
        for _ in range(nscans + 1):
            ln, pos = _jpeg_varint(body, pos)
            chunk_lens.append(ln)
        fills = []
        if fill_flag:
            for _ in range(nseg_total):
                f, pos = _jpeg_varint(body, pos)
                if f > 1048576:
                    raise ValueError("JPEG progressif : fill excessif")
                fills.append(f)
    except IndexError:
        raise ValueError("JPEG progressif : descripteurs tronques")
    total = sum(chunk_lens) + sum(stream_lens) \
        + 2 * nseg_total + extra_len
    if pos + total != len(body):
        raise ValueError("JPEG progressif : longueur de corps fausse")
    if sum(chunk_lens) + sum(fills) > body_len:
        raise ValueError("JPEG progressif : fills excessifs")
    if not fills:
        fills = [0] * nseg_total
    chunks = []
    for ln in chunk_lens:
        chunks.append(body[pos:pos + ln])
        pos += ln
    streams = []
    for ln in stream_lens:
        streams.append(body[pos:pos + ln])
        pos += ln
    pads = body[pos:pos + 2 * nseg_total]
    pos += 2 * nseg_total
    extra = body[pos:pos + extra_len]
    if chunks[0][:2] != b"\xff\xd8":
        raise ValueError("JPEG progressif : squelette sans SOI")
    state = {"sof": None, "dht": {}, "dri": 0}
    scans = []
    for i in range(nscans):
        got = _jpeg_prog_walk(chunks[i], 2 if i == 0 else 0,
                              len(chunks[i]), state)
        if got is None or got[0] != "sos" \
                or got[2] != len(chunks[i]):
            raise ValueError("JPEG progressif : chunk incoherent")
        scans.append(got[1])
    got = _jpeg_prog_walk(chunks[-1], 0, len(chunks[-1]), state)
    if got is None or got[0] != "eoi":
        raise ValueError("JPEG progressif : chunk final sans EOI")
    if state["sof"] is None:
        raise ValueError("JPEG progressif : sans SOF2")
    h, w, comps = state["sof"]
    if len(comps) != ncomp:
        raise ValueError("JPEG progressif : composantes fausses")
    dims = _jpeg_prog_dims(h, w, comps)
    if sum(bw * bh for bw, bh in dims) > 800000:
        raise ValueError("JPEG progressif : grille excessive")
    comp_idx = {c[0]: i for i, c in enumerate(comps)}
    hmax = max(c[1] for c in comps)
    vmax = max(c[2] for c in comps)
    if _jpeg_prog_visits(scans, dims, comp_idx, h, w, comps) \
            > max(8000000, 32 * body_len):
        raise ValueError("JPEG progressif : visites excessives")
    coef = [dict() for _ in dims]
    ptr = [0] * (ncomp * 64)
    ex = [0, 0, 0]  # index, buf, nbits

    def get_extra(k):
        if k == 0:
            return 0
        while ex[2] < k and ex[0] < extra_len:
            ex[1] = (ex[1] << 8) | extra[ex[0]]
            ex[0] += 1
            ex[2] += 8
        if ex[2] < k:
            raise ValueError("JPEG progressif : bits supplementaires epuises")
        v = (ex[1] >> (ex[2] - k)) & ((1 << k) - 1)
        ex[2] -= k
        ex[1] &= (1 << ex[2]) - 1 if ex[2] else 0
        return v

    def next_sym(stream_idx):
        p = ptr[stream_idx]
        if p >= stream_lens[stream_idx]:
            raise ValueError("JPEG progressif : flux epuise")
        ptr[stream_idx] = p + 1
        return streams[stream_idx][p]

    out = bytearray()
    seg_global = 0
    for scan_i, (scan, ss, se, ah, al, dri, dht) in enumerate(scans):
        out += chunks[scan_i]
        tables = _jpeg_huff_tables(dht)
        if tables is None:
            raise ValueError("JPEG progressif : tables incoherentes")
        _dec, enc = tables
        if ss == 0:
            if len(scan) == 1:
                idx = comp_idx[scan[0][0]]
                total_mcu = dims[idx][0] * dims[idx][1]
                seq = [(idx, scan[0][1])]
            else:
                total_mcu = (-(-w // (8 * hmax))) \
                    * (-(-h // (8 * vmax)))
                seq = []
                for cid, td, _ta in scan:
                    idx = comp_idx[cid]
                    seq.extend([(idx, td)]
                               * (comps[idx][1] * comps[idx][2]))
        else:
            idx = comp_idx[scan[0][0]]
            total_mcu = dims[idx][0] * dims[idx][1]
            seq = None
        nseg = -(-total_mcu // dri) if dri else 1
        if seg_global + nseg > nseg_total:
            raise ValueError("JPEG progressif : trop de segments")
        mcu = 0
        for seg_i in range(nseg):
            seg_mcu = min(dri, total_mcu - mcu) if dri \
                else total_mcu
            scan_out = bytearray()
            bit = [0, 0]  # buf, nbits

            def emit(code, ln, v=0, k=0):
                bit[0] = (bit[0] << (ln + k)) | (code << k) | v
                bit[1] += ln + k
                while bit[1] >= 8:
                    bit[1] -= 8
                    byte = (bit[0] >> bit[1]) & 255
                    scan_out.append(byte)
                    if byte == 0xFF:
                        scan_out.append(0)
                bit[0] &= (1 << bit[1]) - 1 if bit[1] else 0

            if ss == 0:
                for _ in range(seg_mcu):
                    for idx, td in seq:
                        if ah == 0:
                            s = next_sym(idx * 64)
                            if s > 11 or enc[td][s] is None:
                                raise ValueError(
                                    "JPEG progressif : categorie DC fausse")
                            code, ln = enc[td][s]
                            emit(code, ln, get_extra(s), s)
                        else:
                            emit(get_extra(1), 1)
            else:
                cid, _td, ta = scan[0]
                idx = comp_idx[cid]
                state = coef[idx]
                base = idx * 64
                aenc = enc[0x10 | ta]
                eobrun = 0
                for blk in range(mcu, mcu + seg_mcu):
                    ent = state.get(blk)
                    ks, vals = ent if ent else ((), {})
                    if ah == 0:
                        if eobrun > 0:
                            eobrun -= 1
                            continue
                        k = ss
                        while k <= se:
                            s = next_sym(base + k)
                            if aenc[s] is None:
                                raise ValueError(
                                    "JPEG progressif : symbole sans code")
                            r, sz = s >> 4, s & 15
                            code, ln = aenc[s]
                            if sz == 0:
                                if r < 15:
                                    v = get_extra(r)
                                    emit(code, ln, v, r)
                                    eobrun = (1 << r) + v - 1
                                    break
                                emit(code, ln)
                                k += 16
                                continue
                            if sz > 10:
                                raise ValueError(
                                    "JPEG progressif : amplitude fausse")
                            k += r
                            if k > se:
                                raise ValueError(
                                    "JPEG progressif : run hors bloc")
                            v = get_extra(sz)
                            emit(code, ln, v, sz)
                            val = v if v >= (1 << (sz - 1)) \
                                else v - ((1 << sz) - 1)
                            _jpeg_prog_coef_place(
                                state, blk, k, val << al)
                            ent = state[blk]
                            ks, vals = ent
                            k += 1
                    else:
                        p1 = 1 << al
                        if eobrun > 0:
                            for k in ks:
                                if ss <= k <= se:
                                    c = vals[k]
                                    bitv = get_extra(1)
                                    emit(bitv, 1)
                                    if bitv and not (c & p1):
                                        vals[k] = c + p1 if c > 0 \
                                            else c - p1
                            eobrun -= 1
                            continue
                        k = ss
                        while k <= se:
                            s = next_sym(base + k)
                            if aenc[s] is None:
                                raise ValueError(
                                    "JPEG progressif : symbole sans code")
                            r, sz = s >> 4, s & 15
                            code, ln = aenc[s]
                            if sz == 0 and r < 15:
                                v = get_extra(r)
                                emit(code, ln, v, r)
                                eobrun = (1 << r) + v
                                for kk in ks:
                                    if k <= kk <= se:
                                        c = vals[kk]
                                        bitv = get_extra(1)
                                        emit(bitv, 1)
                                        if bitv and not (c & p1):
                                            vals[kk] = \
                                                c + p1 if c > 0 \
                                                else c - p1
                                eobrun -= 1
                                break
                            if sz > 1:
                                raise ValueError(
                                    "JPEG progressif : symbole raffinement faux")
                            sign = 0
                            if sz == 1:
                                sign = get_extra(1)
                                emit(code, ln, sign, 1)
                            else:
                                emit(code, ln)
                            run = r if sz else 15
                            placed = False
                            while k <= se:
                                c = vals.get(k, 0)
                                if c:
                                    bitv = get_extra(1)
                                    emit(bitv, 1)
                                    if bitv and not (c & p1):
                                        vals[k] = c + p1 if c > 0 \
                                            else c - p1
                                    k += 1
                                    continue
                                if run == 0:
                                    if sz:
                                        _jpeg_prog_coef_place(
                                            state, blk, k,
                                            p1 if sign else -p1)
                                        ent = state[blk]
                                        ks, vals = ent
                                        placed = True
                                    k += 1
                                    break
                                run -= 1
                                k += 1
                            if sz and not placed:
                                raise ValueError(
                                    "JPEG progressif : coefficient hors bloc")
            mcu += seg_mcu
            pad = pads[2 * seg_global] \
                | (pads[2 * seg_global + 1] << 8)
            pad_len = pad & 7
            pad_val = pad >> 3
            if (pad_val >= (1 << pad_len)) if pad_len else pad_val:
                raise ValueError("JPEG progressif : padding incoherent")
            if (bit[1] + pad_len) % 8 \
                    or (bit[1] == 0 and pad_len) \
                    or (bit[1] and not pad_len):
                raise ValueError("JPEG progressif : alignement incoherent")
            if pad_len:
                emit(pad_val, pad_len)
            if bit[1]:
                raise ValueError("JPEG progressif : bits residuels")
            out += scan_out
            out += b"\xff" * fills[seg_global]
            if seg_i + 1 < nseg:
                out += bytes((0xFF, 0xD0 + (seg_i % 8)))
            seg_global += 1
            if len(out) > body_len:
                raise ValueError("JPEG progressif : longueur excessive")
    out += chunks[-1]
    if seg_global != nseg_total:
        raise ValueError("JPEG progressif : segments non consommes")
    for i in range(ncomp * 64):
        if ptr[i] != stream_lens[i]:
            raise ValueError("JPEG progressif : flux non consommes")
    if ex[0] != extra_len or ex[2] >= 8 or ex[1]:
        raise ValueError("JPEG progressif : bits non consommes")
    if len(out) != body_len:
        raise ValueError("JPEG progressif : longueur reconstruite fausse")
    return bytes(out)



# ---------------------------------------------------------------- v6.3
# Indexation demandee par Eri (28/12, relancee 29/12) : index
# des lignes repetees. Litterature exploree d'abord : FM-index /
# r-index / suffixient array (index compresses pour la recherche,
# ordres de grandeur plus lents que le tableau de suffixes en
# pratique, impossibles rapides en Python pur), preflate
# (corrections de tokens, piste suivante). Retenu, mesurable et
# rapide en C/Python : les lignes (separees par \n) repetees
# au moins deux fois et d'au moins 9 octets entrent une seule
# fois dans un dictionnaire trie (les lignes semblables se
# regroupent pour le noyau), les lignes uniques restent en
# ordre dans un flux litteral (contexte preserve), et un flux
# de jetons varint dit par ligne : 0 = litterale suivante,
# sinon id+1 dans le dictionnaire. Le tout en solide bz2-9,
# plus lzma-6 quand le gain bz2 est net ou le dictionnaire
# gros (oracle Silesia : lzma-6 du payload perd contre bz2-9
# sur dickens/reymont, gagne largement sur nci). Familles
# connues : deduplication / dictionnaire de lignes (type
# LogLite/CLP cote logs, dedup cote stockage), nouveaute non
# demontree. Ablation index_candidate=False = v6.2 exacte.
# v6.4 : oracle corrections de tokens bornees (preflate-lite)
# negatif mesure (hidden_files/corr64_oracle.txt) : sur les
# payloads deflate non reproductibles reels/construits, soit
# les tokens sont deja identiques (diffs=0, couverts v6.0),
# soit les comptes de tokens different (deps.png ecart min
# 28, logo2 1023, ubuntu-logo 9/56) : aucun cas a compte
# egal avec corrections bornees non nulles. Repli mesure :
# lignes courtes repetees 2-8 octets dans l'index tid 28
# (trou v6.3 : oui/non/ok x30 000 auto 694 contre bz2-9 74 ;
# oracle corps : bz2-9 72). Garde cout de jeton, variante
# longue v6.3 toujours construite en parallele, plus petit
# solide gagne : jamais pire en taille, temps paye-rejete
# quand les courtes perdent (dickens/xml/mr mesures).
# Ablation short_index_candidate=False = v6.3 exacte.
# v6.5 : contexte sur le flux de jetons de l'index
# (ordre du dictionnaire par paliers de frequence,
# trie dans chaque palier : ids petits pour les lignes
# frequentes, dictionnaire localement trie ; famille
# frequency-ordered tokenization / MTF). Oracles
# hidden_files/ctx65_oracle.txt + ctx65_oracle2.txt :
# delta zigzag perd partout sur reels, MTF exact perd
# xml/nci et coute 84 s de construction sur nci
# (list.index, alphabet ~40 000), cache recence 16
# mixte, frequence pure derriere paliers sur nci/xml ;
# paliers bit_length//2 gagnent nci (lzma-6 du corps
# long+court 1 458 472 -> 1 451 536), dickens et
# reymont en bz2-9, perdent xml/mr : variante de corps
# supplementaire comparee au total reel, corps v6.4
# toujours construits d'abord (egalite = v6.4),
# jamais pire en taille au niveau candidat par
# construction (auto non prouve : sorties
# anticipees/seuils peuvent changer le chemin).
# Porte temps : variante construite seulement si
# l'economie exacte d'octets de jetons varint
# >= 8 192 (declenchent en auto : nci 649 945, xml
# 16 943 paye-rejete, reymont 8 637, samba 181 036
# paye-rejete egalite ; mr economie oracle 18 577
# jamais construite en auto, candidat index rejete
# en amont saved_total 80 407 < seuil 1 % 99 705 ;
# sao dictionnaire vide, egalite triviale ; dickens
# economie 858 long+court sous la porte, 883 = long
# seul, gain renonce par la porte = 0, ~387 octets
# = cout du choix plus grand dictionnaire
# seulement). Decodeur tid 28 inchange (ordre du
# dictionnaire libre). Ablation
# ctx_index_candidate=False = v6.4 exacte.
def _short_select(rep, freq, data_len):
    """Courtes retenues + economie exacte de corps.

    Selection au delta de corps EXACT (critique v6.4
    constat 2 : l'ancien gain net au varint maximal
    rejetait b' \\n' x8 307 de nci, id reel petit, ~2 100
    octets perdus). Greedy en ordre trie : l'id d'une
    courte ne depend que des longues avant elle et des
    courtes deja retenues avant elle, donc son gain propre
    est exact a la decision ; le cout de decalage des
    longues est charge exactement a la courte qui fait
    franchir un seuil varint (128/16384/2097152) au jeton
    d'une longue apres elle (une seule longue par seuil) ;
    le delta d'en-tete (n_dict/dict_len/lit_len) est
    marginal exact. La somme des marginaux retenus =
    economie exacte du corps (longues+courtes) contre le
    corps longues seules (ou tout-litteral si rep vide).
    Seuil 32 octets par courte : ne filtre que les
    micro-gains, PAS le bruit de contexte (critique
    constat 1 : \\r\\n x34 612 de dickens, net +34 610 au
    varint maximal, admis ; c'est la comparaison des
    variantes qui protege dickens)."""
    cand = sorted(line for line, c in freq.items()
                  if c >= 8 and 2 <= len(line) <= 8
                  and line.endswith(b"\n"))

    def vlen_of(v):
        return (1 if v < 128 else
                2 if v < 16384 else
                3 if v < 2097152 else 4)

    rep_short = []
    saved_short = 0
    n_dict = len(rep)
    dict_len = sum(len(line) for line in rep)
    lit_len = data_len - sum(freq[line] * len(line)
                             for line in rep)
    p = 0  # longues strictement avant la courte
    for line in cand:
        while p < len(rep) and rep[p] < line:
            p += 1
        c = freq[line]
        net = c * (1 + len(line)
                   - vlen_of(p + len(rep_short) + 1)) \
            - len(line)
        for seuil in (128, 16384, 2097152):
            li = seuil - 2 - len(rep_short)
            if p <= li < len(rep):
                net -= freq[rep[li]]
        net -= (vlen_of(n_dict + 1) - vlen_of(n_dict)
                + vlen_of(dict_len + len(line))
                - vlen_of(dict_len)
                + vlen_of(lit_len - c * len(line))
                - vlen_of(lit_len))
        if net >= 32:
            rep_short.append(line)
            saved_short += net
            n_dict += 1
            dict_len += len(line)
            lit_len -= c * len(line)
    return rep_short, saved_short


def _index_candidate_payload(data: bytes, ceiling=None,
                             short=False, ctx=False,
                             split=False, partcodec=False,
                             front=False,
                             front_gate=131072,
                             litlzma=False, litctx=False,
                             litctx2=False, twosolid=False):
    """Payload mode 12 tid 28 ou None. Portes : 64 Kio..64 Mio,
    >= 1000 lignes, ligne moyenne <= 4 Kio, octets economises
    par les repetitions >= 1 % du fichier, >= 8 entrees au
    dictionnaire. Rendu seulement s'il bat strictement le
    plafond (meilleur candidat deja calcule).
    v6.4 short=True : les lignes courtes repetees de 2 a 8
    octets (freq >= 8, delta exact de corps a l'id reel
    >= 32 octets, decalage des longues inclus, voir
    _short_select ; variante construite seulement si
    l'economie exacte totale >= 2 048 octets) sont
    admises au dictionnaire dans une variante de corps
    supplementaire ; le corps v6.3 (lignes >= 9 seules) est
    toujours construit aussi quand il existe et le plus
    petit solide gagne, donc jamais pire en taille que v6.3
    (oracle : les lignes courtes font perdre dickens/xml/mr
    en bz2 malgre un corps plus petit, gagner reymont/nci).
    short=False reproduit v6.3 exact (ablation).
    v6.5 ctx=True : pour le plus grand dictionnaire,
    une variante de corps supplementaire
    ou le dictionnaire est ordonne par paliers de
    frequence (bit_length//2 decroissant, trie dans
    chaque palier) si l'economie exacte d'octets de
    jetons varint >= 8 192 ; corps v6.4 construits
    d'abord et plus petit solide gagne, donc jamais
    pire en taille que v6.4 au niveau candidat par
    construction (auto non prouve par construction :
    sorties anticipees/seuils ; oracle : paliers
    gagnent nci/dickens/reymont, perdent xml/mr en
    bz2-9, bases melangees dickens long seul).
    ctx=False reproduit v6.4 exact (ablation).
    v6.6 split=True : le meilleur corps est aussi essaye
    en 3 solides separes (en-tete+dictionnaire /
    litterales / jetons, 3 blocs du meme payload tid 28,
    decodeur inchange) avec le meme codec ; plus petit
    gagne, jamais pire en taille que v6.5 au niveau
    candidat. Oracle v6.5 : gains dickens/reymont/mr/nci
    en bz2-9, perte xml. split=False = v6.5 exact.
    v6.7 partcodec=True (avec split) : les parties
    dictionnaire et jetons du split (<= 4 Mio brutes)
    et les litterales si l'alternatif est bz2-9
    (<= 16 Mio) sont aussi essayees dans l'autre codec
    (bz2-9/lzma-6), plus petit par partie, emis tid 29
    si les codecs different ; et le split est essaye
    meme si le solide unique rate le plafond de <= 2 %
    (quasi-egalites xml/samba, piste v6.6). Oracle
    hidden_files/oracle67_*.txt : reymont -891 par
    partie, dickens -4, xml split2 par partie -2 115
    mais toujours derriere bz2-9, grammaire Re-Pair et
    bitmap+ids perdants en solide. partcodec=False =
    v6.6 exact.
    v6.8 front=True (avec split) : la partie
    dictionnaire du split est aussi essayee front-codee
    (par entree : varint longueur du prefixe commun
    avec l'entree precedente + varint longueur du
    suffixe + suffixe, ordre du dictionnaire inchange,
    jetons/litterales inchanges), en bz2-9 et lzma-6,
    seulement si le dictionnaire brut >= 256 Kio et le
    front-code brut economise >= 15 % (oracle
    hidden_files/oracle68.txt : nci partie dict
    130 492 lzma -> 93 264 bz2 front, total -37 250 ;
    reymont/xml/dickens/samba front perd en solide
    malgre un brut plus petit, d'ou la porte et la
    comparaison au total reel ; flux separes, back et
    front+back perdants ou derriere sur nci, trie+front
    gagne le dictionnaire mais perd les jetons).
    Emis tid 30 (codec unique) ou 31 (bitmap mixte)
    seulement si le total bat le meilleur candidat et
    le plafond ; front exige split=True (sinon inactif)
    et partcodec=False avec front actif ne reproduit
    pas v6.6 (le front essaie les deux codecs dict).
    Critique v6.8 corrigee : litterales vides admises
    sous front (split seul garde all(parts), ablation
    preservee), fenetre plafond elargie a 10 % quand
    dict >= 256 Kio (gain nci 2,6 % > fenetre v6.7),
    essais bornes (bz2 fpart <= 16 Mio, lzma <= 4 Mio),
    abandon precoce et prefixe commun par dichotomie
    sur tranches (C) pour les longues lignes.
    front=False = v6.7 exact.
    v6.9 front_gate=131072 (defaut) : porte
    dictionnaire front abaissee de 256 Kio a 128 Kio
    (pivot oracle69 : front sur variante ctx non
    gagnante ne gagne nulle part sur les reels mesures
    nci/reymont/dickens/xml/samba/mozilla/webster --
    le ctx est deja le corps gagnant quand le front
    aide, sinon le front perd en solide ou le ctx
    n'est pas construit ; en revanche la porte 256 Kio
    bloquait un dictionnaire de 177060 octets a
    economie brute front 49,6 % sur le corps ctx
    gagnant de constr_biaise_freq, gain oracle -757
    en total parties). Essai front lui-meme borne par
    la taille du dictionnaire, economie brute >= 15 %
    et comparaison au total reel inchanges : jamais
    pire en taille au niveau candidat (auto non
    prouve : seuils de sortie anticipee). Limite
    temps nommee (critique v6.9) : dans la fenetre
    plafond 10 %, si l'estimation gain dictionnaire
    passe a tort, les solides split complets sont
    payes, litterales non bornees par le
    dictionnaire ; faux positif mesure sur construit,
    egalite de taille protegee. front_gate=262144
    reproduit v6.8 exact (ablation via
    front128_index_candidate=False).
    v7.0 litlzma=True (avec partcodec) : les
    litterales > 16 Mio sont aussi essayees en
    lzma-6 quand le corps gagnant est bz2-9 et que
    le candidat est a +-2 % du plafond (cas decisif :
    oracle70 webster lit 39,4 Mio lzma-6 8 451 696
    contre bz2-9 8 466 014, -14 318, candidat index
    8 655 304 derriere bz2-9 8 644 714 ; echantillon
    stratifie trompeur ratio 1,107, donc pas de porte
    echantillon ; corps lzma entier 8 662 404 perdant,
    lit lc4lp0pb0 8 442 232 note non retenu). Cout
    fenetre plafond = heuristique de cout, pas borne
    de gain ni de temps : un seul solide lzma
    litterales par appel, mais jusqu'a ~64 Mio
    (webster +40,5 s pour un gain auto estime
    ~3 753 octets, lzma-6 plein toujours devant ;
    paye-rejete integral si lzma perd, aucun
    predicteur). Calibration : webster deja mesure
    v6.9, seul declenchement des 30 corpus, aucun
    held-out ; gains renonces hors fenetre (candidat
    deja gagnant >2 %, fenetre front 1,02-1,10,
    litterales <=16 Mio, ceiling=None). Exige
    split+partcodec, front non requis. Plus petit
    par partie
    puis total reel, tid 29/31 bitmap existants,
    decodeur inchange. litlzma=False = v6.9 exact.
    v7.1 litctx=True : les litterales du split
    compressees en lzma-6 (base si corps lzma,
    alternatif litlzma si corps bz2) passent par
    _lzma6_solid (lc=4/lp=0/pb=0 si texte reconnu,
    oracle71 + litterales webster -9 464 mesurees
    v7.0) ; dictionnaire/jetons inchanges, aucun
    nouveau tid/codec, decodeur inchange.
    litctx=False = v7.0 exact.
    v7.2 litctx2=True : le reglage lc4/pb0 s'etend
    aux sites index non couverts v7.1 -- corps
    non-split lzma, essai front-code, dictionnaire
    du split (base lzma et alternatif partcodec) ;
    jetons jamais regles (varints binaires, porte
    texte de toute facon fermee), estimation front
    (dict_trials) gardee en preset 6 par prudence.
    Oracle72 : lc4/pb2 sur non-texte gagne souvent
    (ooffice -8 616, osdb -7 884, mozilla -1 316)
    mais perd sao +5 388 et un .so reel +4 900,
    echantillon stratife non predictif du signe :
    pas d'elargissement heuristique. Aucun nouveau
    tid/codec, decodeur inchange.
    litctx2=False = v7.1 exact."""
    if not 65536 <= len(data) <= 67108864:
        return None
    nl = data.count(b"\n")
    # Critique v6.3 constat 3 : borne lignes AVANT split/
    # Counter (8 M lignes vides = 13,41 s et ~1 Gio RSS
    # mesures avant rejet ; nci legitime = 840 552 lignes).
    # Au-dela de 2 M lignes, gain manque assume.
    if nl < 1000 or nl > 2000000 \
            or len(data) // (nl + 1) > 4096:
        return None
    parts = data.split(b"\n")
    lines = [part + b"\n" for part in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    freq = Counter(lines)
    rep = sorted(line for line, c in freq.items()
                 if c >= 2 and len(line) >= 9)
    rep_short = []
    saved_short = 0
    if short:
        rep_short, saved_short = _short_select(
            rep, freq, len(data))
        if saved_short < 2048:
            # Borne temps (critique v6.4 constat 3) : sous
            # 2 048 octets d'economie exacte de corps, la
            # variante courte (double solide) n'est pas
            # construite ; gain de corps renonce <= 2 047
            # octets (l'effet contexte du solide, lui,
            # n'est pas borne par ce chiffre). Au-dela, le
            # paye-rejete reste possible et mesure (voir
            # short64_results.md, borne adverse nommee).
            rep_short = []
            saved_short = 0
    if not rep and not rep_short:
        return None
    saved = sum((freq[line] - 1) * len(line) for line in rep)
    saved_total = saved + saved_short
    # Porte 1 % : dickens gagne de 1,06 % contre bz2-9 avec
    # 1,33 % d'octets economises (minlen 9) ; a 2 % il etait
    # rejete. mr (0,15 %) reste dehors.
    if saved_total < 0.01 * len(data):
        return None
    if len(rep) + len(rep_short) < 8 \
            and saved_short < 0.30 * len(data):
        # v6.3 exigeait >= 8 entrees ; v6.4 admet un petit
        # dictionnaire court seulement si les repetitions
        # courtes dominent (oui/non/ok x30 000 : 3 entrees,
        # ~100 % economises, corps bz2-9 72 contre auto 694).
        return None
    if ceiling is not None and ceiling <= 0.08 * len(data) \
            and saved_total < 0.30 * len(data):
        # Un candidat deja a <= 8 % (structure exploitee) ne
        # sera pas battu par l'index sauf repetitions
        # dominantes : ne pas payer le solide pour rien.
        return None
    variants = []
    if rep:
        variants.append(rep)
    if rep_short:
        variants.append(sorted(rep + rep_short))
    if ctx:
        # v6.5 : variantes paliers de frequence apres
        # les corps v6.4 (a egalite de solide, v6.4
        # gagne). Porte 8 192 octets d'economie exacte
        # de jetons : borne le paye-rejete (double
        # solide) aux cas ou les ids tries coutent
        # vraiment cher ; l'economie de corps ne predit
        # pas le signe en solide (xml/samba egalent
        # malgre 16 943/181 036 octets economises ;
        # mr 18 577 oracle jamais construit en auto),
        # d'ou la comparaison au total reel.
        def vlen_of(v):
            return (1 if v < 128 else
                    2 if v < 16384 else
                    3 if v < 2097152 else 4)

        # Seulement le plus grand dictionnaire (long+
        # court si present) : un seul corps supplementaire
        # au maximum, paye-rejete borne (xml mesure
        # +1,5 s avec les deux variantes, ~+0,7 s avec
        # une ; nci 3 corps au lieu de 4).
        extra = []
        for v in variants[-1:]:
            buck = sorted(
                v, key=lambda line: (
                    -min(10, freq[line].bit_length() // 2),
                    line))
            if buck == v:
                continue
            pos = {line: i for i, line in enumerate(buck)}
            saving = sum(
                freq[line] * (vlen_of(i + 1)
                              - vlen_of(pos[line] + 1))
                for i, line in enumerate(v))
            if saving >= 8192:
                extra.append(buck)
        variants.extend(extra)
    # Corps de chaque variante en une seule passe sur les
    # lignes (la variante longue v6.3 d'abord : a egalite de
    # solide elle gagne, aucun changement gratuit).
    rids = [{line: i for i, line in enumerate(v)}
            for v in variants]
    lits = [bytearray() for _ in variants]
    toks = [bytearray() for _ in variants]
    for line in lines:
        for vi, rid in enumerate(rids):
            r = rid.get(line)
            if r is None:
                put_varint(toks[vi], 0)
                lits[vi] += line
            else:
                put_varint(toks[vi], r + 1)
    bodies = []
    for vi, v in enumerate(variants):
        dict_blob = b"".join(v)
        body = bytearray()
        put_varint(body, len(lines))
        put_varint(body, len(v))
        put_varint(body, len(dict_blob))
        put_varint(body, len(lits[vi]))
        body += dict_blob
        body += lits[vi]
        body += toks[vi]
        bodies.append(bytes(body))

    def wrap(codec, comp):
        return wrap_blocks(codec, [comp])

    def wrap_blocks(codec, comps, bitmap=None, front=False):
        # bitmap None : tid 28 (30 si front v6.8), codec
        # unique. Sinon tid 29 (31 si front), codec 0,
        # params[0] = bitmap des codecs.
        if bitmap is None:
            out = bytearray([30 if front else 28, codec])
        else:
            out = bytearray([31 if front else 29, 0])
        put_varint(out, 0)
        put_varint(out, bitmap or 0)
        for _ in range(3):
            put_varint(out, 0)
        put_varint(out, 0)
        put_varint(out, len(data))
        put_varint(out, len(comps))
        for comp in comps:
            put_varint(out, len(comp))
        for comp in comps:
            out += comp
        return bytes(out)

    best = None
    best_body = None
    best_codec = None
    for body in bodies:
        cand = wrap(4, _bz2.compress(body, 9))
        if best is None or len(cand) < len(best):
            best = cand
            best_body = body
            best_codec = 4
    # v6.7 : best est conserve meme au-dessus du plafond
    # (split sous plafond proche) ; le retour final
    # rejette >= plafond. partcodec=False : sorties
    # identiques a v6.6 (split seulement si < plafond).
    # lzma-6 du payload : seulement si le bz2 gagne deja
    # nettement (> 3 % sous le plafond), si le dictionnaire
    # est gros, ou si les repetitions dominent (bz2 peut
    # perdre la ou lzma gagne, cas nci mesure). Sinon le
    # temps lzma plein est paye pour rien (dickens/reymont/
    # xml/webster mesures : lzma du payload derriere bz2).
    # v6.4 : quand la regle declenche, lzma est essaye sur
    # chaque variante de corps (sinon le gagnant lzma v6.3
    # pourrait etre perdu, regression possible).
    if _lzma is not None and (
            ceiling is None
            or (best is not None and len(best) < 0.97 * ceiling)
            or len(rep) + len(rep_short) >= 5000
            or saved_total >= 0.30 * len(data)):
        for body in bodies:
            if len(body) > 25165824:
                continue
            cand = wrap(9, _lzma6_solid(body, litctx2))
            if best is None or len(cand) < len(best):
                best = cand
                best_body = body
                best_codec = 9
    # v6.6 : 3 solides separes sur le meilleur corps,
    # meme codec. Frontieres relues dans l'en-tete du
    # corps (n_lines, n_dict, dict_len, lit_len).
    # v6.8/v6.9 : en-tete relu avant la porte pour elargir
    # la fenetre plafond a 10 % sous front si dict
    # >= front_gate (128 Kio v6.9, 256 Kio v6.8)
    # (critique constat 1 ; front=False : porte v6.7
    # inchangee, lecture d'en-tete sans effet de sortie).
    pos = vals = parts = None
    d_end = l_end = 0
    if split and best is not None:
        pos = 0
        vals = []
        for _ in range(4):
            v, pos = get_varint(best_body, pos)
            vals.append(v)
        d_end = pos + vals[2]
        l_end = d_end + vals[3]
        parts = [best_body[:d_end], best_body[d_end:l_end],
                 best_body[l_end:]]
    if split and best is not None and (
            ceiling is None or len(best) < ceiling
            or (partcodec and len(best) < 1.02 * ceiling)
            or (front and vals[2] >= front_gate
                and len(best) < 1.10 * ceiling)):
        front_pre = None
        front_skip = False

        def _front_part():
            # v6.8 : partie dictionnaire front-codee +
            # essais solides bornes, ou None si porte
            # 15 % ratee. Dichotomie sur tranches (C)
            # pour les longues lignes, abandon precoce
            # (critique constat 2).
            dlines = [part + b"\n" for part in
                      parts[0][pos:d_end].split(b"\n")[:-1]]
            if len(dlines) != vals[1]:
                return None
            fc = bytearray()
            prev = b""
            fc_cap = 0.85 * vals[2]
            for li, line in enumerate(dlines):
                m = min(len(prev), len(line))
                if m > 64:
                    lo, hi = 0, m
                    while lo < hi:
                        mid = (lo + hi + 1) // 2
                        if prev[:mid] == line[:mid]:
                            lo = mid
                        else:
                            hi = mid - 1
                    k = lo
                else:
                    k = 0
                    while k < m and prev[k] == line[k]:
                        k += 1
                put_varint(fc, k)
                put_varint(fc, len(line) - k)
                fc += line[k:]
                prev = line
                if li & 1023 == 1023 and len(fc) > fc_cap:
                    return None
            if len(fc) > fc_cap:
                return None
            head = bytearray()
            for v in (vals[0], vals[1], len(fc), vals[3]):
                put_varint(head, v)
            fpart = bytes(head) + bytes(fc)
            trials = []
            if len(fpart) <= 16777216:
                trials.append((4, _bz2.compress(fpart, 9)))
            if _lzma is not None and len(fpart) <= 4194304:
                trials.append(
                    (9, _lzma6_solid(fpart, litctx2)))
            if not trials:
                return None
            return fpart, trials

        if front and ceiling is not None \
                and len(best) >= ceiling \
                and not (partcodec
                         and len(best) < 1.02 * ceiling) \
                and vals[2] >= front_gate:
            # Entre seulement par la fenetre front 10 % :
            # estimer le gain dictionnaire (solides dict
            # seuls, bornes) avant de payer les solides
            # litterales/jetons. Samba mesure : gain dict
            # negatif, +11,4 s paye-rejete sans cette
            # porte ; nci gain dict 37 228. Estimation =
            # gain dict seul (effet split ignore, limite
            # nommee) ; hors fenetre v6.7, aucune
            # regression vs v6.7 possible.
            front_pre = _front_part()
            if front_pre is None:
                front_skip = True
            else:
                dict_trials = []
                if len(parts[0]) <= 16777216:
                    dict_trials.append(
                        len(_bz2.compress(parts[0], 9)))
                if _lzma is not None \
                        and len(parts[0]) <= 4194304:
                    dict_trials.append(len(_lzma.compress(
                        parts[0], preset=6)))
                gain_est = (min(dict_trials)
                            - min(len(c) for _, c
                                  in front_pre[1])) \
                    if dict_trials else 0
                if gain_est <= 0 \
                        or len(best) - gain_est >= ceiling:
                    front_skip = True
        if (all(parts) or front) and not front_skip:
            if best_codec == 4:
                comps = [_bz2.compress(p, 9) for p in parts]
            else:
                comps = [_lzma6_solid(parts[0], litctx2),
                         _lzma6_solid(parts[1], litctx, twosolid),
                         _lzma.compress(parts[2], preset=6)]
            codecs = [best_codec] * 3
            if partcodec and _lzma is not None:
                # v6.7 : autre codec sur dictionnaire et
                # jetons (<= 4 Mio bruts, cout borne), et
                # sur les litterales seulement quand
                # l'alternatif est bz2-9 (best_codec lzma,
                # <= 16 Mio : bz2 en C est bon marche,
                # lzma plein sur grosses litterales non ;
                # oracle parties nci : litterales bz2
                # 824 361 contre lzma 831 776, dictionnaire
                # et jetons lzma devant ; reymont : jetons
                # lzma devant). Calibre en echantillon.
                for i in (0, 1, 2):
                    if i == 1:
                        if best_codec == 9:
                            if len(parts[i]) > 16777216:
                                continue
                        elif litlzma and \
                                len(parts[i]) > 16777216 \
                                and ceiling is not None \
                                and 0.98 * ceiling \
                                <= len(best) \
                                < 1.02 * ceiling:
                            # v7.0 : litterales lzma-6
                            # decisives (voir docstring).
                            pass
                        else:
                            continue
                    elif len(parts[i]) > 4194304:
                        continue
                    if best_codec == 4:
                        alt = _lzma6_solid(
                            parts[i], litctx if i == 1 else
                            litctx2 if i == 0 else False,
                            twosolid if i == 1 else False)
                        alt_codec = 9
                    else:
                        alt = _bz2.compress(parts[i], 9)
                        alt_codec = 4
                    if len(alt) < len(comps[i]):
                        comps[i] = alt
                        codecs[i] = alt_codec
            if all(parts):
                # Litterales vides : split seul saute comme
                # en v6.7 (ablation front=False exacte) ;
                # seul le front ci-dessous peut gagner.
                if len(set(codecs)) == 1:
                    # Critique v7.0 : codec homogene reel
                    # (codecs[0]), pas best_codec -- tout-lzma
                    # depuis un corps bz2 etait emis tid 28
                    # codec bz2 sur blocs lzma, indecodable.
                    cand = wrap_blocks(codecs[0], comps)
                else:
                    bitmap = sum(1 << i for i, c in
                                 enumerate(codecs) if c == 9)
                    cand = wrap_blocks(0, comps, bitmap)
                if len(cand) < len(best) and (
                        ceiling is None
                        or len(cand) < ceiling):
                    best = cand
            if front and vals[2] >= front_gate:
                # v6.8/v6.9 : dictionnaire front-code a la place
                # de la partie 0, litterales/jetons et leurs
                # solides inchanges. Porte front_gate + economie
                # brute >= 15 % : borne le paye-rejete
                # (samba mesure perdant en solide).
                pre = front_pre or _front_part()
                if pre is not None:
                    fpart, trials = pre
                    fbody = fpart + parts[1] + parts[2]
                    for fcodec, fcomp in trials:
                        fcodecs = [fcodec, codecs[1],
                                   codecs[2]]
                        fcomps = [fcomp, comps[1], comps[2]]
                        if len(set(fcodecs)) == 1:
                            fcand = wrap_blocks(
                                fcodec, fcomps, front=True)
                        else:
                            fbitmap = sum(
                                1 << i for i, c in
                                enumerate(fcodecs)
                                if c == 9)
                            fcand = wrap_blocks(
                                0, fcomps, fbitmap,
                                front=True)
                        if len(fcand) < len(best) and (
                                ceiling is None
                                or len(fcand) < ceiling):
                            best = fcand
                            best_body = fbody
    if best is None or (ceiling is not None
                        and len(best) >= ceiling):
        return None
    if _index_decode(best_body, len(data),
                     front=best[0] in (30, 31)) != data:
        return None
    if best[0] in (28, 29, 30, 31):
        # Critique v6.7 constat 6 + v7.0 : relire le blob
        # tid 28/29/30/31 reellement emis (bitmap/blocs/front),
        # pas seulement le corps.
        try:
            if mode_fast_decompress(best, len(data)) != data:
                return None
        except ValueError:
            return None
    return best


def _index_decode(body: bytes, body_len: int,
                  front: bool = False) -> bytes:
    """Inverse exact de l'index de lignes v6.3 (v6.8
    front=True : dictionnaire front-code, prefixe commun
    varint + suffixe par entree). Corps crafte rejete :
    varints bornes, comptes coherents, longueur totale
    exacte, aucune amplification (le total courant ne
    depasse jamais body_len ; dictionnaire front borne
    a body_len au total, chaque entree legitime parait
    au moins 2 fois dans l'original)."""
    pos = 0

    def read_varint():
        nonlocal pos
        n = shift = 0
        for _ in range(10):
            if pos >= len(body):
                raise ValueError("index : varint tronque")
            b = body[pos]
            pos += 1
            n |= (b & 0x7F) << shift
            if not (b & 0x80):
                return n
            shift += 7
        raise ValueError("index : varint trop long")

    n_lines = read_varint()
    n_dict = read_varint()
    dict_len = read_varint()
    lit_len = read_varint()
    if n_lines > body_len + 1 or n_dict > n_lines:
        raise ValueError("index : comptes incoherents")
    if dict_len > len(body) - pos or lit_len > len(body) - pos - dict_len:
        raise ValueError("index : flux trop longs")
    dict_blob = body[pos:pos + dict_len]
    pos += dict_len
    lit_blob = body[pos:pos + lit_len]
    pos += lit_len
    if front:
        dict_lines = []
        dpos = 0
        prev = b""
        dict_total = 0
        for _ in range(n_dict):
            vals2 = []
            for _ in range(2):
                n = shift = 0
                for _ in range(10):
                    if dpos >= len(dict_blob):
                        raise ValueError(
                            "index : front tronque")
                    b = dict_blob[dpos]
                    dpos += 1
                    n |= (b & 0x7F) << shift
                    if not (b & 0x80):
                        break
                    shift += 7
                else:
                    raise ValueError(
                        "index : front varint trop long")
                vals2.append(n)
            k, suf_len = vals2
            if k > len(prev) or suf_len < 1 \
                    or suf_len > len(dict_blob) - dpos:
                raise ValueError("index : front incoherent")
            line = prev[:k] + dict_blob[dpos:dpos + suf_len]
            dpos += suf_len
            dict_total += len(line)
            if dict_total > body_len \
                    or not line.endswith(b"\n"):
                raise ValueError("index : front incoherent")
            dict_lines.append(line)
            prev = line
        if dpos != len(dict_blob):
            raise ValueError("index : front incoherent")
    else:
        dparts = dict_blob.split(b"\n")
        if dparts[-1]:
            raise ValueError(
                "index : dictionnaire sans \n final")
        dict_lines = [part + b"\n" for part in dparts[:-1]]
        if len(dict_lines) != n_dict:
            raise ValueError(
                "index : dictionnaire incoherent")
    lparts = lit_blob.split(b"\n")
    lit_lines = [part + b"\n" for part in lparts[:-1]]
    if lparts[-1]:
        lit_lines.append(lparts[-1])
    out = []
    total = 0
    lit_i = 0
    for _ in range(n_lines):
        token = read_varint()
        if token == 0:
            if lit_i >= len(lit_lines):
                raise ValueError("index : litterales epuisees")
            line = lit_lines[lit_i]
            lit_i += 1
        else:
            if token - 1 >= n_dict:
                raise ValueError("index : id hors dictionnaire")
            line = dict_lines[token - 1]
        total += len(line)
        if total > body_len:
            raise ValueError("index : longueur depassee")
        out.append(line)
    if pos != len(body) or lit_i != len(lit_lines) \
            or total != body_len:
        raise ValueError("index : corps incoherent")
    return b"".join(out)


def compress(data: bytes, disabled_modes=frozenset(),
             effort: str = "auto", global_score: bool = True,
             fast_first: bool = True, fast_bwt: bool = True,
             bz2_candidate: bool = True,
             lzma6_candidate: bool = True,
             surf_lzma6_candidate: bool = True,
             delta_candidate: bool = True,
             tournament_budget: bool = True,
             long_repeat_candidate: bool = True,
             surf_probe: bool = True,
             bz2_probe: bool = True,
             wide_delta_candidate: bool = True,
             xwide_delta_candidate: bool = True,
             container_candidate: bool = True,
             png_candidate: bool = True,
             pdf_candidate: bool = True,
             header_candidate: bool = True,
             jpeg_candidate: bool = True,
             jpeg_prog_candidate: bool = True,
             index_candidate: bool = True,
             short_index_candidate: bool = True,
             ctx_index_candidate: bool = True,
             split_index_candidate: bool = True,
             partcodec_index_candidate: bool = True,
             front_index_candidate: bool = True,
             front128_index_candidate: bool = True,
             litlzma_index_candidate: bool = True,
             lzma_litctx_candidate: bool = True,
             lzma_litctx2_candidate: bool = False,
             lzma_twosolid_candidate: bool = False,
             columns_slope_candidate: bool = True,
             header_big_candidate: bool = True,
             fast_parse_candidate: bool = True,
             token_corr_candidate: bool = True) -> bytes:
    """v7.6 : token_corr_candidate (defaut, auto/max)
    = corrections de tokens bornees sur les flux
    deflate presque concordants (codes segment 201+,
    samba deballe) ; False = header-only v7.5 sur ces
    flux. fast_parse_candidate (defaut) = parse
    deflate a table 10 bits, meme contrat/tailles que
    le parse bit a bit v7.5 ; False reproduit v7.5
    exact (ablation). Decompression toujours rapide.
    v7.5 : header_big_candidate (defaut, auto/max)
    = budget tokens header-only v6.0 releve a 4M pour
    les flux deflate >= 1 Mio (le plafond 1M bloquait
    des flux reels a tokens identiques : ZIP Joyfun
    stocke, entrees silesia.zip litterales) ;
    header_big_candidate=False reproduit v7.4 exact.
    Jamais en rapide, decodeur inchange.
    v7.4 : columns_slope_candidate (defaut) =
    raffinement par pente de la porte colonnes sous
    budget quand le meilleur candidat fait < 2 % de la
    taille (frais fixes fenetre 4 Kio dominants) ;
    False = v7.3 exact. v7.3 REJETE en defaut (critique : gain
    calibration unique, cout temps +12,7 %) :
    lzma_twosolid_candidate=True force la
    comparaison bornee des deux solides lzma-6
    (choix v7.1 contre lc4/lp0/pb2, plus petit
    gagne au niveau solide seulement -- un plafond
    abaisse peut rejeter un meilleur candidat,
    regression finale possible) sur les sites
    litctx, solides 256 Kio..16 Mio. Defaut False
    = comportement livre v7.1 ; code garde pour
    reproduire le benchmark. Jamais en rapide.
    Attention ablation : litctx=False ne reproduit
    v7.0 que si twosolid=False aussi.
    v7.2 : lzma_litctx2_candidate (REJETE,
    defaut False = comportement livre v7.1) =
    reglage lc4/pb0 etendu aux sites index (corps
    non-split, front-code, dictionnaire split) ;
    mesure 30 corpus : 0 gain, 29 egalites,
    1 regression construite +152, donc jamais
    active par defaut ; True = candidat force pour
    reproduire le benchmark. Jamais en rapide.
    v7.1 : lzma_litctx_candidate (defaut,
    auto/max) = contexte litteral lzma lc=4/lp=0/
    pb=0 sur les solides lzma-6 deja payes quand le
    corps est du texte reconnu (upgrade v4.8, surf
    v4.9, litterales index split/litlzma ; oracle71
    Silesia entiers, echantillon non predictif,
    binaires exclus par la porte 90 % imprimable) ;
    lzma_litctx_candidate=False reproduit v7.0
    exact (ablation). Jamais en rapide.
    v7.0 : litlzma_index_candidate (defaut,
    auto/max) = litterales index > 16 Mio essayees en
    lzma-6 si corps gagnant bz2-9 et candidat a +-2 %
    du plafond (oracle70 webster -14 318 sur les
    litterales) ; litlzma_index_candidate=False
    reproduit v6.9 exact (ablation). Jamais en rapide.
    v6.9 : front128_index_candidate (defaut,
    auto/max) = porte dictionnaire front 128 Kio au
    lieu de 256 Kio (pivot oracle69, voir
    _index_candidate_payload) ;
    front128_index_candidate=False reproduit v6.8
    exact (ablation). Jamais en rapide.
    v6.8 : front_index_candidate (defaut, auto/max) =
    dictionnaire de l'index front-code en variante de la
    partie dictionnaire du split (dictionnaire >= 256 Kio,
    economie brute >= 15 %, bz2-9/lzma-6 bornes compares
    au total reel, tid 30/31, litterales vides admises,
    fenetre plafond 10 % si dict gros) ; exige
    split_index_candidate, sinon inactif ;
    front_index_candidate=False reproduit v6.7 exact
    (ablation). Jamais en rapide.
    v6.7 : partcodec_index_candidate (defaut,
    auto/max) = codec par partie (dictionnaire/jetons
    <= 4 Mio) du split index + split sous plafond
    proche (<= 2 % au-dessus), tid 29 si codecs
    mixtes ; partcodec_index_candidate=False ET
    front_index_candidate=False reproduisent v6.6 exact
    (ablation ; front actif seul essaie les deux codecs
    dictionnaire). Jamais en rapide.
    v6.6 : split_index_candidate (defaut, auto/max) =
    meilleur corps index en 3 solides separes
    (dictionnaire/litterales/jetons) compare au total
    reel ; split_index_candidate=False reproduit v6.5
    exact (ablation). Jamais en rapide.
    v6.5 : ctx_index_candidate (defaut, auto/max) =
    ordre du dictionnaire de l'index tid 28 par paliers
    de frequence (trie dans chaque palier, variante de
    corps supplementaire si economie exacte de jetons
    >= 8 192 octets, corps v6.4 toujours compares) ;
    ctx_index_candidate=False reproduit v6.4 exact
    (ablation). Jamais en rapide.
    v6.4 : short_index_candidate (defaut, auto/max) =
    lignes courtes repetees 2-8 octets admises a l'index
    tid 28 au delta exact de corps a l'id reel (variante
    de corps supplementaire si economie exacte >= 2 048
    octets, corps v6.3 toujours compare) ;
    short_index_candidate=False
    reproduit v6.3 exact (ablation). Jamais en rapide.
    v6.3 : index_candidate (defaut, auto/max) = index
    des lignes repetees (dictionnaire trie des lignes
    repetees >= 9 octets + lignes uniques en ordre + flux
    de jetons, solide bz2-9/lzma-6, tid 28), rendu
    seulement s'il bat le meilleur candidat deja calcule ;
    index_candidate=False reproduit v6.2 exact (ablation).
    Jamais en rapide.
    v6.2 : jpeg_prog_candidate (defaut, auto/max) =
    JPEG progressif deballe (scans multiples SOF2,
    symboles regroupes par composante/position +
    bits supplementaires separes, tid 27) ;
    jpeg_prog_candidate=False reproduit v6.1 exact
    (ablation). Independant de jpeg_candidate (baseline
    v6.1). Jamais en rapide.
    v6.1 : jpeg_candidate (defaut, auto/max) =
    JPEG baseline deballe (squelette verbatim +
    symboles Huffman regroupes par composante/position
    zigzag + amplitudes separees, solide lzma-6/bz2-9,
    tid 26) ; jpeg_candidate=False reproduit v6.0 exact
    (ablation). Jamais en rapide.
    v6.0 : header_candidate (defaut, auto/max) =
    en-tetes deflate seuls dans les conteneurs v5.7-v5.9
    (tokens identiques a une recompression zlib 6/9/1,
    en-tetes Huffman originaux stockes, codes segment
    101+) ; header_candidate=False reproduit v5.9 exact
    (ablation). Jamais en rapide.
    v5.9 : pdf_candidate (defaut, auto/max) = PDF
    deballe (squelette verbatim + flux FlateDecode et
    ASCII85+Flate/DCT exactement reproductibles en
    solide lzma-6/bz2-9, tid 25) ; pdf_candidate=False
    reproduit v5.8 exact (ablation). Jamais en rapide.
    v5.8 : png_candidate (defaut, auto/max) = PNG
    deballe (squelette verbatim + flux IDAT/zTXt/iCCP
    reproductibles par zlib, strategie Z_FILTERED
    libpng incluse, en solide lzma-6/bz2-9 plus petit,
    tid 24) ; png_candidate=False reproduit v5.7 exact
    (ablation). Jamais en rapide.
    v5.7 : container_candidate (defaut, auto/max) =
    conteneur ZIP/gzip deballe (squelette verbatim +
    contenus deflate reproductibles par zlib en solide
    lzma-6, tid 23) ; container_candidate=False
    reproduit v5.6 exact (ablation). Jamais en rapide.
    v5.6 : xwide_delta_candidate (defaut, auto/max) =
    distances delta 257..1024 (delta maison SWAR tid 5 +
    lzma-6, au-dela de la plage XZ 1-256), sondees
    seulement quand <= 256 echoue ;
    xwide_delta_candidate=False reproduit v5.5 exact
    (ablation). v5.5 : wide_delta_candidate (defaut, auto/max) =
    distances delta larges 65..256 sondees en deux temps
    (8 Kio puis re-score 32 Kio des 4 meilleures, pic
    relatif wide_peak admis sous la porte 0,70) ;
    wide_delta_candidate=False ET
    xwide_delta_candidate=False reproduisent v5.4
    exact (critique v5.6 : wide=False seul laisse
    xwide actif). v5.4 : bz2_probe (defaut, auto seulement) =
    arbitrage bz2-9/lzma-6 par echantillon stratifie,
    bz2 plein saute si lzma-6 gagne l'echantillon de
     >= 7 % (>= 4 Mio, tid 0/8) ; bz2_probe=False
    reproduit v5.3 exact (ablation). v5.3 : surf_probe (defaut, tous efforts) =
    arbitrage surf/plain du rapide par estimation
    stratifiee sur >= 4 Mio ; surf_probe=False
    reproduit v5.2 exact (ablation). v5.2 : long_repeat_candidate (defaut, auto/max) =
    candidat lzma-6 brut dictionnaire large sonde par
    repetitions exactes a >= 1 Mio (32 aiguilles
    bytes.find) ; long_repeat_candidate=False
    reproduit v5.1 exact (ablation). v5.1 : tournament_budget (defaut, auto seulement) =
    sur >= 1 Mio avec un candidat C fort deja calcule
    (bz2-9/lzma-6/delta+lzma-6), le tournoi Python
    (BWT/grammaire/stride) est saute et relations/
    colonnes ne sont payees que si leur estimation
    promet un gain net ; tournament_budget=False
    reproduit v5.0 exact (ablation). Jamais en max.
    v5.0 : delta_candidate (defaut, auto/max) =
    candidat delta+lzma-6 sonde (distance = periode) ;
    delta_candidate=False reproduit v4.9 exact
    (ablation). v4.9 : surf_lzma6_candidate (defaut, auto/max) =
    candidat lzma-6 brut sonde quand le rapide surfe
    (tid 8, exclu v4.8) ; surf_lzma6_candidate=False
    reproduit v4.8 exact (ablation). v4.8 : lzma6_candidate (defaut, auto/max) =
    candidat noyau lzma-6 sonde sur le corps transforme
    du rapide ; lzma6_candidate=False reproduit v4.7
    exact (ablation). v4.7 : bz2_candidate (auto
    seulement) = candidat bz2-9 entier en C avant le
    tournoi Python ; bz2_candidate=False reproduit
    v4.6 exact. fast_bwt=False reproduit le noyau
    BWT v4.5."""
    old = _set_fast_bwt(fast_bwt)
    # v7.5 critique : budget global tokens "big" par
    # fichier (24M visites, calibre pour laisser
    # silesia.zip entier passer, borne un conteneur
    # crafté multi-entrees). Restaure apres l'appel.
    _budget_tok = _BIG_TOKEN_BUDGET.set(
        24000000 if header_big_candidate else 0)
    _parse_tok = _FAST_PARSE.set(fast_parse_candidate)
    _corr_tok = _TOKEN_CORR.set(token_corr_candidate)
    try:
        return _compress_impl(data, disabled_modes, effort,
                              global_score, fast_first,
                              bz2_candidate, lzma6_candidate,
                              surf_lzma6_candidate,
                              delta_candidate,
                              tournament_budget,
                              long_repeat_candidate,
                              surf_probe, bz2_probe,
                              wide_delta_candidate,
                              xwide_delta_candidate,
                              container_candidate,
                              png_candidate,
                              pdf_candidate,
                              header_candidate,
                              jpeg_candidate, jpeg_prog_candidate,
                              index_candidate,
                              short_index_candidate,
                              ctx_index_candidate,
                              split_index_candidate,
                              partcodec_index_candidate,
                              front_index_candidate,
                              front128_index_candidate,
                              litlzma_index_candidate,
                              lzma_litctx_candidate,
                              lzma_litctx2_candidate,
                              lzma_twosolid_candidate,
                              columns_slope_candidate,
                              header_big_candidate)
    finally:
        _TOKEN_CORR.reset(_corr_tok)
        _FAST_PARSE.reset(_parse_tok)
        _BIG_TOKEN_BUDGET.reset(_budget_tok)
        _set_fast_bwt(old)


def _compress_impl(data: bytes, disabled_modes=frozenset(),
                   effort: str = "auto", global_score: bool = True,
                   fast_first: bool = True,
                   bz2_candidate: bool = True,
                   lzma6_candidate: bool = True,
                   surf_lzma6_candidate: bool = True,
                   delta_candidate: bool = True,
                   tournament_budget: bool = True,
                   long_repeat_candidate: bool = True,
                   surf_probe: bool = True,
                   bz2_probe: bool = True,
                   wide_delta_candidate: bool = True,
                   xwide_delta_candidate: bool = True,
                   container_candidate: bool = True,
                   png_candidate: bool = True,
                   pdf_candidate: bool = True,
                   header_candidate: bool = True,
                   jpeg_candidate: bool = True,
             jpeg_prog_candidate: bool = True,
             index_candidate: bool = True,
             short_index_candidate: bool = True,
             ctx_index_candidate: bool = True,
             split_index_candidate: bool = True,
             partcodec_index_candidate: bool = True,
             front_index_candidate: bool = True,
             front128_index_candidate: bool = True,
             litlzma_index_candidate: bool = True,
             lzma_litctx_candidate: bool = True,
             lzma_litctx2_candidate: bool = False,
                   lzma_twosolid_candidate: bool = False,
                   columns_slope_candidate: bool = True,
                   header_big_candidate: bool = True) -> bytes:
    """disabled_modes : ablation (retirer un mode de la sélection auto).
    effort="auto" : sonde de sélection (grammaire seulement si très
    répétitif ou petit fichier, là où elle peut gagner).
    effort="max" : compare tous les modes, grammaire comprise, et retient
    le plus petit total réel ; sert à valider que la sonde n'écarte pas
    un gagnant, au prix du temps de toutes les constructions.
    global_score (v1.3, expérience n°3) : en auto, le mode 10 n'est
    plus décidé par les seuls seuils de sonde/ratio. Les autres
    candidats sont calculés d'abord ; si la sonde historique ne
    déclenche pas mais que les taux de signatures montrent un
    potentiel (exact > 0,10 ou tronqué > 0,30), le total mode 10
    estimé sur échantillon (_estimate_relation_total) doit battre
    95 % du meilleur candidat déjà calculé pour payer la
    construction complète. Gabarits (ratés par la sonde) déclenchent
    et gagnent ; logs/col_arith8 (bloqués par la garde ratio) sont
    rejetés par l'estimation, au prix de ~0,5 s d'échantillon.
    global_score=False reproduit la sélection v1.2 exacte (ablation).
    fast_first (v4.5, priorité ultra rapide d'Eri) : en auto sur
    >= 16 Kio, le mode 12 rapide est calculé d'abord ; le tournoi
    coûteux (BWT/relations/colonnes, secondes en Python) n'est
    payé que si une sonde bz2-9 sur échantillon réparti estime
    un gain > 5 % sur le rapide. Sinon le rapide est rendu tel
    quel. Quand le tournoi tourne, le rapide y est candidat
    (l'auto n'est plus jamais plus gros que le rapide).
    fast_first=False reproduit l'auto v4.4 exact (ablation).
    bz2_candidate (v4.7, selecteur type OpenZL) : quand le
    tournoi serait paye, bz2-9 entier (C, dizaines de ms)
    est calcule d'abord ; si il bat le rapide de >= 5 % et
    que les sondes relations/colonnes/stride sont
    negatives, il est rendu sans tournoi (compromis
    taille/vitesse mesure, effort="max" garde le tournoi
    complet). Sinon il entre comme candidat du tournoi,
    jamais pire. bz2_candidate=False = v4.6 exact."""
    # Critique v5.3 : max garde le contrat "plus petit
    # total reel", la sonde (compromis taille/temps)
    # ne s'y applique pas.
    xwide_ref_ids = set()

    def _delta_cand(data_, ceiling_):
        cand = _delta_lzma_candidate_payload(
            data_, ceiling_, wide_delta_candidate,
            xwide_delta_candidate)
        # Critique v5.6 : le payload xwide [5, 9] ne
        # compte pas comme candidat fort du budget
        # tournoi (meme defaut que v5.2 corrige pour
        # les repetitions longues).
        if cand is not None and len(cand) > 1 \
                and cand[0] == 5 and cand[1] == 9:
            xwide_ref_ids.add(id(cand))
        return cand

    fast_variant = ("full" if surf_probe and effort != "max"
                    else "no_surfprobe")
    if effort not in ("auto", "max", "fast"):
        raise ValueError(f"effort inconnu {effort}")
    if effort == "fast":
        payload = mode_fast_compress(data, fast_variant)
        if 12 in disabled_modes or len(payload) >= len(data):
            mode, payload = 0, data
        else:
            mode = 12
        out = bytearray(MAGIC); out.append(mode)
        put_varint(out, len(data)); out += payload
        return bytes(out)
    candidates = [] if 0 in disabled_modes else [(0, data)]
    cont_ref_ids = set()
    pdf_pending = False
    if (effort in ("auto", "max")
            and 12 not in disabled_modes
            and len(data) >= 8192
            and ((container_candidate
                  and (data[:4] == b"PK\x03\x04"
                       or data[:3] == b"\x1f\x8b\x08"))
                 or (png_candidate
                     and data[:8] == _PNG_SIG)
                 or (pdf_candidate
                     and data[:5] == b"%PDF-")
                 or ((jpeg_candidate or jpeg_prog_candidate)
                     and data[:3] == b"\xff\xd8\xff"))):
        # v5.7 : conteneur ZIP/gzip. En auto, sortie
        # anticipee si le candidat bat nettement le
        # fichier stocke et que les sondes relations/
        # colonnes/stride rejettent (meme compromis
        # taille/temps que les autres sorties anticipees :
        # bz2/lzma bruts sur du deflate restent ~taille
        # du fichier, mesures container57_results.md).
        # Bande 0,95-0,99 : comparaison exacte au bz2-9
        # plein avant de sortir, sinon candidat du
        # tournoi. En max : candidat seulement, le
        # tournoi complet tranche.
        got_cont = (
            _png_candidate_payload(data, header_candidate,
                                   header_big_candidate)
            if data[:8] == _PNG_SIG
            else _pdf_candidate_payload(
                data, header_candidate,
                header_big_candidate)
            if data[:5] == b"%PDF-"
            else ((_jpeg_candidate_payload(data)
                   if jpeg_candidate else None)
                  or (_jpeg_prog_candidate_payload(data)
                      if jpeg_prog_candidate else None))
            if data[:3] == b"\xff\xd8\xff"
            else _container_candidate_payload(
                data, header_candidate,
                header_big_candidate))
        cont_cand = got_cont[0] if got_cont else None
        cont_literal = got_cont[1] if got_cont else 1.0
        if data[:3] == b"\xff\xd8\xff" and effort == "auto":
            # v6.1 critique constats 2-4. JPEG rejete
            # (progressif, > 32 Mio, multi-scan, gain
            # < 1 %...) : pas de tournoi aveugle sur les
            # octets Huffman (progressif reel : 21,6 s
            # pour du stocke avant correctif), meilleur
            # de stocke/bz2-9/rapide en C. Compromis
            # assume : un polyglotte a litteral structure
            # peut perdre contre le tournoi, max tranche.
            bz2_cand = _bz2_candidate_payload(data)
            if cont_cand is None:
                fast_cand = mode_fast_compress(
                    data, fast_variant)
                options = [(12, bz2_cand)]
                if jpeg_prog_candidate:
                    options.append(
                        (12, _zlib9_candidate_payload(data)))
                if len(fast_cand) < len(data):
                    options.append((12, fast_cand))
                if 0 not in disabled_modes:
                    options.append((0, data))
                mode, payload = min(
                    options, key=lambda c: len(c[1]))
                out = bytearray(MAGIC)
                out.append(mode)
                put_varint(out, len(data))
                out += payload
                return bytes(out)
            # Candidat accepte : sortie anticipee des
            # qu'il bat le bz2-9 plein et que le litteral
            # est faible, meme en bande 0,95-0,99 (le
            # tournoi en attente rendait le candidat
            # dans tous les cas photo mesures, 8,63 s
            # sur hero_378k). Discriminant periodique :
            # candidat tres petit (< 30 %) = scan
            # periodique ou le tournoi gagne (uni :
            # candidat 561, tournoi 462, zlib-9 brut
            # 508) ; exiger aussi de battre zlib-9 brut.
            periodic_ok = True
            if len(cont_cand) < 0.30 * len(data):
                periodic_ok = len(cont_cand) < len(
                    zlib.compress(data, 9))
            zlib9_cand = (_zlib9_candidate_payload(data)
                          if cont_cand[0] == 27 else None)
            if cont_literal <= 0.10 and periodic_ok \
                    and len(cont_cand) < len(bz2_cand) \
                    and (zlib9_cand is None
                         or len(cont_cand) < len(zlib9_cand)):
                out = bytearray(MAGIC)
                out.append(12)
                put_varint(out, len(data))
                out += cont_cand
                return bytes(out)
            if cont_cand[0] == 27 and cont_literal <= 0.10 \
                    and periodic_ok \
                    and (len(cont_cand) >= len(bz2_cand)
                         or len(cont_cand) >= len(zlib9_cand)):
                # v6.2 : candidat progressif battu par le
                # bz2-9 ou le zlib-9 plein (critique constat
                # 3 : gzip-9 devant sur le reel 487k rendu
                # quand meme), litteral faible : pas de
                # tournoi aveugle sur l'entropie (meme garde
                # que le JPEG rejete), meilleur des options C.
                fast_cand = mode_fast_compress(
                    data, fast_variant)
                options = [(12, cont_cand), (12, bz2_cand),
                           (12, zlib9_cand)]
                if len(fast_cand) < len(data):
                    options.append((12, fast_cand))
                if 0 not in disabled_modes:
                    options.append((0, data))
                mode, payload = min(
                    options, key=lambda c: len(c[1]))
                out = bytearray(MAGIC)
                out.append(mode)
                put_varint(out, len(data))
                out += payload
                return bytes(out)
            candidates.append((12, cont_cand))
            cont_ref_ids.add(id(cont_cand))
            if len(cont_cand) < len(bz2_cand) and (
                    cont_literal > 0.10 or not periodic_ok):
                # Litteral structure (double JPEG mesure :
                # tournoi 123 813 contre candidat
                # 235 031) ou scan periodique : attente,
                # le tournoi tranche.
                pdf_pending = True
        elif cont_cand is not None:
            # Sondes sur octets deflate : positives a tort
            # mesure (multi-membres construit : relation
            # vraie, colonnes [8,4,24], tournoi 6,3 s pour
            # rendre le candidat conteneur). Sous 0,90 le
            # tournoi, qui ne voit que le deflate, ne peut
            # pas battre le solide sur contenus bruts de
            # facon plausible ; compromis assume, une
            # entree stockee a relation affine pourrait
            # theoriquement faire mieux en tournoi.
            # Critique v5.7 V2 : part litterale forte
            # (entree stockee a relation) = pas de sortie
            # sans sondes, regression +9 a +20 % mesuree
            # par la critique sinon.
            # v5.8 PNG : scanlines periodiques -> le
            # flux deflate lui-meme est tres compressible
            # par bz2/tournoi (construit mesure : candidat
            # 11 021 contre ablation 3 153, sondes toutes
            # negatives). Sortie anticipee PNG seulement
            # si le candidat bat aussi le bz2-9 plein
            # (C, bon marche, discriminant mesure).
            png_early = (
                effort == "auto"
                and (data[:8] == _PNG_SIG
                     or data[:5] == b"%PDF-")
                and len(cont_cand) < 0.95 * len(data)
                and cont_literal <= 0.10
                and len(cont_cand) < len(
                    _bz2_candidate_payload(data)))
            if effort == "auto" \
                    and (png_early
                         or (data[:8] != _PNG_SIG
                             and data[:5] != b"%PDF-"
                             and ((len(cont_cand)
                                   < 0.90 * len(data)
                                   and cont_literal <= 0.10)
                                  or (not _probe_relation(data)
                                      and not _probe_columns(
                                          data)
                                      and not _probe_stride(
                                          data)
                                      and (len(cont_cand)
                                           < 0.95 * len(data)
                                           or len(cont_cand)
                                           < len(
                                               _bz2_candidate_payload(
                                                   data))))))):
                out = bytearray(MAGIC)
                out.append(12)
                put_varint(out, len(data))
                out += cont_cand
                return bytes(out)
            candidates.append((12, cont_cand))
            cont_ref_ids.add(id(cont_cand))
            if data[:5] == b"%PDF-" and len(cont_cand) < len(
                    _bz2_candidate_payload(data)):
                # v5.9 : le litteral PDF (dictionnaires,
                # xref) depasse souvent 10 % sans empecher
                # le candidat de gagner largement (mesure
                # _new_pages : candidat 34 k, auto rapide
                # 46 851). Sans sortie anticipee, le retour
                # rapide fast_first ecraserait le candidat
                # en attente : on le desactive pour ce cas
                # seulement (ablation pdf=False exacte,
                # ZIP/PNG inchanges), le tournoi tranche.
                # Critique v5.9 : seulement si le candidat
                # bat deja le bz2-9 plein, sinon il ne peut
                # pas gagner et le tournoi serait paye pour
                # rien.
                pdf_pending = True
    delta_tried = False
    long_tried = False
    long_ref_ids = set()
    index_tried = False
    index_ref_ids = set()

    def _index_cand(ceiling):
        cand = _index_candidate_payload(
            data, ceiling, short_index_candidate,
            ctx_index_candidate, split_index_candidate,
            partcodec_index_candidate,
            front_index_candidate,
            litlzma=litlzma_index_candidate,
            litctx=lzma_litctx_candidate,
            litctx2=lzma_litctx2_candidate,
            twosolid=lzma_twosolid_candidate,
            front_gate=131072
            if front128_index_candidate else 262144)
        if cand is not None:
            index_ref_ids.add(id(cand))
        return cand

    def _long_candidate(ceiling, existing=()):
        cand = _long_repeat_candidate_payload(
            data, ceiling, existing)
        if cand is not None:
            long_ref_ids.add(id(cand))
        return cand
    if (fast_first and effort == "auto" and 12 not in disabled_modes
            and len(data) >= 16384 and not pdf_pending):
        fast_payload = mode_fast_compress(data, fast_variant)
        if len(fast_payload) < len(data):
            candidates.append((12, fast_payload))
            # v4.8 critique : les decisions de garde/seuil
            # restent sur fast_payload (semantique v4.7) ;
            # le candidat lzma-6, calcule apres bz2 quand
            # il existe, ne sert que de candidat/valeur
            # rendue. lzma6_candidate=False = v4.7 exact.
            best_fast = fast_payload
            upgrade = None
            delta_cand = None
            # Ratio rapide <= 0,08 : structure déjà exploitée,
            # pas de sonde (elle coûterait plus que le gain).
            # Ratio > 0,30 : bz2 est aveugle aux
            # relations/colonnes (critique v4.5, x1,92 mesuré
            # sur copie affine) ; leurs sondes gardent le
            # retour anticipé.
            if len(fast_payload) <= 0.08 * len(data):
                if lzma6_candidate:
                    upgrade = _lzma6_upgrade_payload(
                        fast_payload, ceiling=len(fast_payload),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if upgrade is not None:
                        best_fast = upgrade
                if surf_lzma6_candidate:
                    surf_cand = _surf_lzma6_candidate_payload(
                        data, fast_payload, len(best_fast),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if surf_cand is not None:
                        best_fast = surf_cand
                if delta_candidate:
                    delta_tried = True
                    delta_cand = _delta_cand(
                        data, len(best_fast))
                    if delta_cand is not None:
                        best_fast = delta_cand
                # Critique v5.2 : pas de candidat long ici,
                # plafond <= 8 % par construction, sa porte
                # le rejetterait toujours (branche morte).
                long_tried = True
                if index_candidate:
                    # v6.3 : l'index peut battre un rapide
                    # deja a <= 8 % quand les lignes repetees
                    # dominent (construits texte/CRLF mesures :
                    # candidat 12 342/16 699 contre auto
                    # 21 670/31 342 avant ce correctif, bz2-9
                    # devant). La garde plafond du candidat
                    # evite le solide quand les repetitions
                    # sont moderees.
                    index_tried = True
                    index_cand = _index_cand(len(best_fast))
                    if index_cand is not None:
                        best_fast = index_cand
                out = bytearray(MAGIC)
                out.append(12)
                put_varint(out, len(data))
                out += best_fast
                return bytes(out)
            if bz2_candidate:
                # v4.7 : bz2-9 entier une seule fois (C)
                # remplace la sonde échantillon v4.5 : la
                # décision rapide/bz2/tournoi est exacte,
                # pas extrapolée de 3 fenêtres.
                # v5.4 : sauf si la sonde stratifiee dit
                # lzma-6 nettement devant bz2-9 sur
                # echantillon commun (>= 4 Mio, tid 0/8) :
                # bz2 plein saute, bz2_payload alias du
                # rapide pour les plafonds/gardes (jamais
                # candidat), repli bz2 plein ci-dessous si
                # aucun candidat ne bat le rapide.
                # Critique v5.4 : ne pas sonder si le
                # chemin lzma-6 promis est impossible ou
                # desactive (tid 0 codec hors (2,3,7) sans
                # upgrade, tid 8 sans candidat surf).
                bz2_skipped = (
                    bz2_probe
                    and ((fast_payload[0] == 0
                          and fast_payload[1] in (2, 3, 7)
                          and lzma6_candidate)
                         or (fast_payload[0] == 8
                             and surf_lzma6_candidate))
                    and _bz2_probe_skip(data))
                if bz2_skipped:
                    bz2_payload = fast_payload
                else:
                    bz2_payload = _bz2_candidate_payload(data)
                    candidates.append((12, bz2_payload))
                if lzma6_candidate:
                    upgrade = _lzma6_upgrade_payload(
                        fast_payload,
                        ceiling=min(len(fast_payload),
                                    len(bz2_payload)),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if upgrade is not None:
                        candidates.append((12, upgrade))
                        best_fast = upgrade
                surf_cand = None
                if surf_lzma6_candidate:
                    surf_cand = _surf_lzma6_candidate_payload(
                        data, fast_payload,
                        min(len(fast_payload), len(bz2_payload),
                            len(upgrade) if upgrade else len(data)),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if surf_cand is not None:
                        candidates.append((12, surf_cand))
                if delta_candidate:
                    delta_tried = True
                    delta_cand = _delta_cand(
                        data, min(len(fast_payload),
                                  len(bz2_payload),
                                  len(upgrade) if upgrade
                                  else len(data),
                                  len(surf_cand) if surf_cand
                                  else len(data)))
                    if delta_cand is not None:
                        candidates.append((12, delta_cand))
                long_cand = None
                if long_repeat_candidate:
                    long_tried = True
                    long_cand = _long_candidate(
                        min(len(fast_payload),
                                  len(bz2_payload),
                                  len(upgrade) if upgrade
                                  else len(data),
                                  len(surf_cand) if surf_cand
                                  else len(data),
                                  len(delta_cand) if delta_cand
                                  else len(data)),
                        existing=[c for c in (upgrade, surf_cand)
                                  if c is not None])
                    if long_cand is not None:
                        candidates.append((12, long_cand))
                index_cand = None
                if index_candidate:
                    index_tried = True
                    index_cand = _index_cand(
                        min(len(fast_payload),
                            len(bz2_payload),
                            len(upgrade) if upgrade
                            else len(data),
                            len(surf_cand) if surf_cand
                            else len(data),
                            len(delta_cand) if delta_cand
                            else len(data),
                            len(long_cand) if long_cand
                            else len(data)))
                    if index_cand is not None:
                        candidates.append((12, index_cand))
                _cands54 = [c for c in (upgrade, surf_cand,
                                        delta_cand, long_cand,
                                        index_cand)
                            if c is not None]
                if bz2_skipped and (
                        not _cands54
                        or min(len(c) for c in _cands54)
                        > 0.95 * len(fast_payload)
                        or (upgrade is None
                            and surf_cand is None
                            and delta_cand is None)):
                    # v5.4 repli (critique : marge et
                    # long-seul) : aucun candidat, ou
                    # meilleur candidat battant le rapide
                    # de < 5 % (la promesse de la sonde
                    # n'est pas realisee), ou long seul
                    # (exclu du budget tournoi v5.1, le
                    # tournoi complet non budgete serait
                    # paye) ; bz2 plein paye comme en v5.3.
                    bz2_payload = _bz2_candidate_payload(data)
                    candidates.append((12, bz2_payload))
                    bz2_skipped = False
                # Critique v5.4 : sous skip, l'alias
                # fabriquait la garde ratio <= 0,30 et
                # contournait relations/colonnes ; la
                # sortie anticipee exige alors les
                # sondes negatives quel que soit le ratio.
                guarded = (
                    (not _probe_relation(data)
                     and not _probe_columns(data))
                    if bz2_skipped else
                    (len(fast_payload) <= 0.30 * len(data)
                     or (not _probe_relation(data)
                         and not _probe_columns(data))))
                # Critique v7.4 : meilleur candidat < 2 %
                # et colonnes sondees positives : la
                # sortie anticipee ne doit pas contourner
                # la porte pente (records 100k rendait
                # 2 009 sans jamais consulter les
                # colonnes, mode 11 ~100). Si la porte
                # autorise, on tombe dans le tournoi.
                _early_best = min(
                    [len(c) for c in (surf_cand, delta_cand,
                                      long_cand, index_cand)
                     if c is not None]
                    + [len(best_fast), len(bz2_payload)])
                _cols_veto_early = (
                    columns_slope_candidate
                    and 11 not in disabled_modes
                    and len(data) >= 131072
                    and _early_best < 0.02 * len(data)
                    and (_cols_early := _probe_columns(data))
                    and _budget_columns_allows(
                        data, _early_best, _cols_early,
                        columns_slope_candidate))
                if len(bz2_payload) >= 0.95 * len(fast_payload) \
                        and guarded \
                        and not _cols_veto_early:
                    # v4.8 (Silesia xml mesure) : bz2 deja
                    # calcule peut etre plus petit que le
                    # candidat lzma-6 sans battre le seuil
                    # 5 % ; rendre le plus petit des deux,
                    # jamais le plus gros.
                    out = bytearray(MAGIC)
                    out.append(12)
                    put_varint(out, len(data))
                    out += (min([c for c in (surf_cand, delta_cand,
                                             long_cand, index_cand)
                                 if c is not None], key=len)
                            if (surf_cand is not None
                                or delta_cand is not None
                                or long_cand is not None
                                or index_cand is not None)
                            else min(best_fast, bz2_payload,
                                     key=len)
                            if upgrade is not None
                            else fast_payload)
                    return bytes(out)
                if (len(bz2_payload) < 0.95 * len(fast_payload)
                        and not _probe_relation(data)
                        and not _probe_columns(data)
                        and not _probe_stride(data)):
                    out = bytearray(MAGIC)
                    out.append(12)
                    put_varint(out, len(data))
                    out += (min([c for c in (surf_cand, delta_cand,
                                             long_cand, index_cand)
                                 if c is not None], key=len)
                            if (surf_cand is not None
                                or delta_cand is not None
                                or long_cand is not None
                                or index_cand is not None)
                            else min(best_fast, bz2_payload,
                                     key=len)
                            if upgrade is not None
                            else bz2_payload)
                    return bytes(out)
                # v4.9 : le candidat surf bat nettement le
                # rapide ET bz2 (proxy BWT en C) ; le
                # tournoi Python n'est evite que si les
                # gardes relations/colonnes/stride/grammaire
                # rejettent aussi (estimation reelle, pas
                # seulement la sonde). Sinon il reste un
                # candidat du tournoi, jamais pire en taille.
                early_cand = min(
                    [c for c in (surf_cand, delta_cand, long_cand,
                                 index_cand)
                     if c is not None], key=len, default=None)
                if (early_cand is not None
                        and len(data) >= 65536
                        and len(early_cand)
                        < 0.95 * len(fast_payload)
                        and len(early_cand)
                        < 0.95 * len(bz2_payload)
                        and _probe_ratio(data) >= 0.03
                        and (10 in disabled_modes
                             or not _probe_relation(data))
                        and (6 in disabled_modes
                             or not _probe_stride(data))):
                    exact_rate, trunc_rate = (
                        (0.0, 0.0) if 10 in disabled_modes
                        else _probe_relation_rates(data))
                    cols = ([] if 11 in disabled_modes
                            else _probe_columns(data))
                    # Critique v4.9 : l'estimation relations
                    # majore le reel (0,36-0,60x mesure), donc
                    # rejet seulement si 0,5x estimation bat
                    # encore le candidat ; seuil colonnes
                    # calibre contre le meilleur v4.7
                    # (min rapide/bz2), pas le candidat.
                    # Critique v5.1 : sous budget, les gardes
                    # de sortie anticipee utilisent les memes
                    # portes reparties que le tournoi, sinon
                    # stride24+patchs sort en lzma-6 sans
                    # jamais atteindre la porte colonnes
                    # corrigee (+33,4 % mesure).
                    if tournament_budget \
                            and len(data) >= 1048576:
                        early_ok = (
                            (10 in disabled_modes
                             or not _budget_relation_allows(
                                 data, len(early_cand)))
                            and (not cols
                                 or not _budget_columns_allows(
                                     data, len(early_cand),
                                     cols,
                                     columns_slope_candidate)))
                    else:
                        early_ok = (
                            ((exact_rate <= 0.10
                              and trunc_rate <= 0.30)
                             or 0.5 * _estimate_relation_total(data)
                             >= 0.95 * len(early_cand))
                            and (not cols
                                 or _column_estimate_rejects(
                                     data,
                                     min(len(fast_payload),
                                         len(bz2_payload)),
                                     cols)))
                    if early_ok:
                        out = bytearray(MAGIC)
                        out.append(12)
                        put_varint(out, len(data))
                        out += early_cand
                        return bytes(out)
                best_payload = min(
                    [best_fast, bz2_payload]
                    + [c for c in (surf_cand, delta_cand, long_cand,
                                   index_cand)
                       if c is not None], key=len)
                # Garde ELF v4.7 : meilleur candidat deja
                # <= 45 % et pas de relation sondee, mais
                # sonde colonnes positive (ELF reel :
                # tournoi 161 s, mode 12 final). Estimation
                # colonnes repartie ; si elle rejette, le
                # meilleur candidat est rendu sans tournoi.
                if (len(best_payload) <= 0.45 * len(data)
                        and len(data) >= 65536
                        and not _probe_relation(data)):
                    cols = ([] if 11 in disabled_modes
                            else _probe_columns(data))
                    if (11 in disabled_modes
                            and {1, 6, 10} <= set(disabled_modes)):
                        out = bytearray(MAGIC)
                        out.append(12)
                        put_varint(out, len(data))
                        out += best_payload
                        return bytes(out)
                    # Critique v5.0 : l'estimation colonnes
                    # (frais fixes par fenetre) comparee au
                    # candidat delta minuscule rejetait
                    # toujours et sautait le mode 11 gagnant
                    # (records purs auto 469 contre 70 en
                    # v4.9) ; reference = calibration
                    # d'origine min(rapide, bz2) quand le
                    # delta est le meilleur, sinon v4.9 exact.
                    guard_ref = (min(len(fast_payload),
                                     len(bz2_payload))
                                 if delta_cand is not None
                                 and len(delta_cand)
                                 == len(best_payload)
                                 else len(best_payload))
                    # Critique v5.1 : sous budget, porte
                    # colonnes repartie contre le meilleur
                    # candidat (meme raison que la sortie
                    # anticipee surf/delta ci-dessus).
                    if cols and (
                            not _budget_columns_allows(
                                data, len(best_payload), cols,
                                columns_slope_candidate)
                            if tournament_budget
                            and len(data) >= 1048576
                            else _column_estimate_rejects(
                                data, guard_ref, cols)):
                        out = bytearray(MAGIC)
                        out.append(12)
                        put_varint(out, len(data))
                        out += best_payload
                        return bytes(out)
            elif (_bz2_sample_ratio(data) >=
                    0.95 * len(fast_payload) / len(data)) and \
                    (len(fast_payload) <= 0.30 * len(data) or
                     (not _probe_relation(data)
                      and not _probe_columns(data))):
                if lzma6_candidate:
                    upgrade = _lzma6_upgrade_payload(
                        fast_payload, ceiling=len(fast_payload),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if upgrade is not None:
                        best_fast = upgrade
                if surf_lzma6_candidate:
                    surf_cand = _surf_lzma6_candidate_payload(
                        data, fast_payload, len(best_fast),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if surf_cand is not None:
                        best_fast = surf_cand
                if delta_candidate:
                    delta_tried = True
                    delta_cand = _delta_cand(
                        data, len(best_fast))
                    if delta_cand is not None:
                        best_fast = delta_cand
                if long_repeat_candidate:
                    long_tried = True
                    long_cand = _long_candidate(
                        len(best_fast), existing=[best_fast])
                    if long_cand is not None:
                        best_fast = long_cand
                if index_candidate:
                    index_tried = True
                    index_cand = _index_cand(len(best_fast))
                    if index_cand is not None:
                        best_fast = index_cand
                out = bytearray(MAGIC)
                out.append(12)
                put_varint(out, len(data))
                out += best_fast
                return bytes(out)
            elif (lzma6_candidate or surf_lzma6_candidate
                    or delta_candidate
                    or long_repeat_candidate):
                # Tournoi sans candidat bz2 : l'upgrade
                # entre comme candidat, gardes inchangees.
                upgrade = (_lzma6_upgrade_payload(
                    fast_payload, ceiling=len(fast_payload),
                    litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if lzma6_candidate else None)
                if upgrade is not None:
                    candidates.append((12, upgrade))
                if surf_lzma6_candidate:
                    surf_cand = _surf_lzma6_candidate_payload(
                        data, fast_payload,
                        min(len(fast_payload),
                            len(upgrade) if upgrade else len(data)),
                        litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                    if surf_cand is not None:
                        candidates.append((12, surf_cand))
                if delta_candidate:
                    delta_tried = True
                    delta_cand = _delta_cand(
                        data, min(len(fast_payload),
                                  len(upgrade) if upgrade
                                  else len(data),
                                  len(surf_cand) if surf_cand
                                  else len(data)))
                    if delta_cand is not None:
                        candidates.append((12, delta_cand))
                if long_repeat_candidate:
                    long_tried = True
                    long_cand = _long_candidate(
                        min([len(p) for _m, p in candidates]
                            or [len(data)]),
                        existing=[p for _m, p in candidates])
                    if long_cand is not None:
                        candidates.append((12, long_cand))
        elif 0 not in disabled_modes:
            # Incompressible au rapide : bz2 entier (v4.7)
            # ou la sonde échantillon (ablation) tranche
            # entre stocké, bz2 et tournoi, gardé par les
            # sondes relations/colonnes/stride.
            if bz2_candidate:
                bz2_payload = _bz2_candidate_payload(data)
                candidates.append((12, bz2_payload))
                delta_tried = True
                delta_cand = (_delta_cand(
                    data, min(len(data), len(bz2_payload)))
                    if delta_candidate else None)
                if delta_cand is not None:
                    candidates.append((12, delta_cand))
                long_cand = None
                if long_repeat_candidate:
                    long_tried = True
                    long_cand = _long_candidate(
                        min(len(data), len(bz2_payload),
                                  len(delta_cand) if delta_cand
                                  else len(data)))
                    if long_cand is not None:
                        candidates.append((12, long_cand))
                index_cand = None
                if index_candidate:
                    # Critique v6.3 constat 1 : l'index
                    # n'etait jamais essaye ici, sortie
                    # stockee perdante mesuree (40 811
                    # octets, lignes aleatoires uniques +
                    # repetees distantes).
                    index_tried = True
                    index_cand = _index_cand(
                        min(len(data), len(bz2_payload),
                            len(delta_cand) if delta_cand
                            else len(data),
                            len(long_cand) if long_cand
                            else len(data)))
                    if index_cand is not None:
                        candidates.append((12, index_cand))
                if (index_cand is not None
                        and not _probe_relation(data)
                        and not _probe_columns(data)
                        and not _probe_stride(data)):
                    out = bytearray(MAGIC)
                    out.append(12)
                    put_varint(out, len(data))
                    out += index_cand
                    return bytes(out)
                if (long_cand is not None
                        and not _probe_relation(data)
                        and not _probe_columns(data)
                        and not _probe_stride(data)):
                    out = bytearray(MAGIC)
                    out.append(12)
                    put_varint(out, len(data))
                    out += long_cand
                    return bytes(out)
                if (delta_cand is not None
                        and len(bz2_payload) >= 0.95 * len(data)
                        and not _probe_relation(data)
                        and not _probe_columns(data)
                        and not _probe_stride(data)):
                    out = bytearray(MAGIC)
                    out.append(12)
                    put_varint(out, len(data))
                    out += delta_cand
                    return bytes(out)
                if (len(bz2_payload) >= 0.95 * len(data)
                        and not _probe_relation(data)
                        and not _probe_columns(data)):
                    out = bytearray(MAGIC)
                    if index_cand is not None:
                        out.append(12)
                        put_varint(out, len(data))
                        out += index_cand
                    else:
                        out.append(0)
                        put_varint(out, len(data))
                        out += data
                    return bytes(out)
                if (len(bz2_payload) < 0.95 * len(data)
                        and not _probe_relation(data)
                        and not _probe_columns(data)
                        and not _probe_stride(data)):
                    out = bytearray(MAGIC)
                    out.append(12)
                    put_varint(out, len(data))
                    out += (delta_cand if delta_cand is not None
                            else bz2_payload)
                    return bytes(out)
            elif _bz2_sample_ratio(data) >= 0.95 and \
                    not _probe_relation(data) and \
                    not _probe_columns(data):
                index_cand = None
                if index_candidate:
                    index_tried = True
                    index_cand = _index_cand(len(data))
                out = bytearray(MAGIC)
                if index_cand is not None:
                    out.append(12)
                    put_varint(out, len(data))
                    out += index_cand
                else:
                    out.append(0)
                    put_varint(out, len(data))
                    out += data
                return bytes(out)
    if ((bz2_candidate or lzma6_candidate
            or surf_lzma6_candidate or delta_candidate
            or long_repeat_candidate)
            and effort == "max"
            and 12 not in disabled_modes and len(data) >= 16384):
        # Critique v4.7 : max ne contenait ni le rapide
        # ni bz2 (dates ISO max plus gros et 350x plus
        # lent que auto) ; les deux entrent au tournoi.
        # v4.8 : le candidat lzma-6 aussi.
        fast_payload = mode_fast_compress(data, fast_variant)
        if len(fast_payload) < len(data):
            candidates.append((12, fast_payload))
            upgrade = None
            if lzma6_candidate:
                upgrade = _lzma6_upgrade_payload(
                    fast_payload,
                    litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                if upgrade is not None:
                    candidates.append((12, upgrade))
            if surf_lzma6_candidate:
                surf_cand = _surf_lzma6_candidate_payload(
                    data, fast_payload,
                    min(len(fast_payload),
                        len(upgrade) if upgrade else len(data)),
                    litctx=lzma_litctx_candidate,
                        twosolid=lzma_twosolid_candidate)
                if surf_cand is not None:
                    candidates.append((12, surf_cand))
        if bz2_candidate:
            candidates.append((12, _bz2_candidate_payload(data)))
        if delta_candidate:
            delta_tried = True
            delta_cand = _delta_cand(
                data, min([len(p) for _m, p in candidates]
                          or [len(data)]))
            if delta_cand is not None:
                candidates.append((12, delta_cand))
        if long_repeat_candidate:
            long_tried = True
            long_cand = _long_candidate(
                min([len(p) for _m, p in candidates]
                    or [len(data)]),
                existing=[p for _m, p in candidates])
            if long_cand is not None:
                candidates.append((12, long_cand))
        if index_candidate:
            index_tried = True
            index_cand = _index_cand(
                min([len(p) for _m, p in candidates]
                    or [len(data)]))
            if index_cand is not None:
                candidates.append((12, index_cand))
    if (delta_candidate and not delta_tried
            and effort in ("auto", "max")
            and 12 not in disabled_modes and len(data) >= 16384):
        # Critique v5.0 : chemins ou le candidat etait
        # absent (fast_first=False, max avec rapide >=
        # len, incompressible sans bz2, 0 desactive) ;
        # candidat du tournoi, jamais pire en taille.
        delta_cand = _delta_cand(
            data, min([len(p) for _m, p in candidates]
                      or [len(data)]))
        if delta_cand is not None:
            candidates.append((12, delta_cand))
    if (long_repeat_candidate and not long_tried
            and effort in ("auto", "max")
            and 12 not in disabled_modes and len(data) >= 1310720):
        # Critique v5.0 meme raison : chemins ou le
        # candidat etait absent ; jamais pire en taille.
        long_cand = _long_candidate(
            min([len(p) for _m, p in candidates]
                or [len(data)]),
            existing=[p for _m, p in candidates])
        if long_cand is not None:
            candidates.append((12, long_cand))
    if (index_candidate and not index_tried
            and effort in ("auto", "max")
            and 12 not in disabled_modes and len(data) >= 65536):
        # v6.3 : chemins ou l'index etait absent (fast_first
        # desactive, incompressible tombe au tournoi, max
        # avec rapide >= len) ; candidat du tournoi, jamais
        # pire en taille, exclu du budget ci-dessous comme
        # les candidats conteneur/long (critique v5.2).
        index_cand = _index_cand(
            min([len(p) for _m, p in candidates]
                or [len(data)]))
        if index_cand is not None:
            candidates.append((12, index_cand))
    # v5.1 budget tournoi (priorite ultra rapide d'Eri) :
    # sur Silesia mr (9,9 Mo) l'auto v5.0 payait 974 s de
    # tournoi Python (relations+BWT) pour 2 361 151 contre
    # 2 441 280 en bz2-9 C (+3,3 %) ; x-ray 279 s pour
    # +0,9 %. Le mode 1 sur echantillon 64-256 Kio ne bat
    # jamais bz2-9 (mr/x-ray/dickens/xml mesures : ratio
    # 0,996-1,011), le gain entier vient du contexte
    # global et reste de quelques %. En auto sur >= 1 Mio,
    # si un candidat C fort (bz2-9 codec 4, lzma-6 codec
    # 9, delta+lzma-6 codec 10) compresse deja, on saute
    # BWT/grammaire/stride Python ; relations/colonnes
    # seulement si les portes reparties _budget_*_allows
    # promettent un gain net. Sans candidat C fort
    # (candidats C desactives, incompressible) le tournoi
    # v5.0 tourne : le budget ne doit jamais rendre du
    # stocke a la place d'un vrai gain. Critique v5.1 :
    # le candidat delta ajoute apres coup peut engager
    # le budget meme avec fast_first=False, et
    # disabled_modes ne protege pas relations/colonnes
    # du veto d'estimation (semantique assumee : le
    # budget prime en auto, max pour tout payer).
    # effort="max" garde tout (champion taille).
    # Compromis taille/temps assume : +3,4 % mr et
    # +0,9 % x-ray mesures, mais pas une borne (une
    # relation diluee vetoee peut couter bien plus).
    budget_best = None
    if tournament_budget and effort == "auto" \
            and len(data) >= 1048576:
        # Critique v5.2 : le candidat repetitions longues
        # ne compte pas comme candidat fort ; engage
        # seul, il sautait le tournoi et rendait +6,25 %
        # (prose A+B+A, fast_first=False). Le budget ne
        # s'engage que sur un fort preexistant sans lui.
        strong = [len(p) for m, p in candidates
                  if m == 12 and len(p) > 1 and p[1] in (4, 9, 10)
                  and id(p) not in long_ref_ids
                  and id(p) not in xwide_ref_ids
                  and id(p) not in cont_ref_ids
                  and id(p) not in index_ref_ids]
        if strong and min(strong) <= 0.98 * len(data):
            budget_best = min(len(p) for _m, p in candidates)
    # v1.3 : en auto avec score global, la décision mode 10 attend le
    # meilleur candidat des autres modes (voir plus bas) ; sinon
    # (effort max, ou ablation global_score=False) ordre v1.2 exact.
    defer_relation = global_score and effort == "auto"
    if budget_best is not None:
        # Critique v5.1 : colonnes d'abord, puis relations
        # contre le meilleur du moment (colonnes comprises,
        # global_score ou non : si le mode 11 rend deja
        # minuscule, payer aussi le mode 10 est du temps
        # pur). Portes reparties _budget_*_allows.
        if 11 not in disabled_modes:
            col_strides = _probe_columns(data)
            if col_strides and _budget_columns_allows(
                    data, budget_best, col_strides,
                    columns_slope_candidate):
                candidates.append((11, mode_column_compress(
                    data, "full" if global_score
                    else "full+no_global", strides=col_strides)))
        if 10 not in disabled_modes and _budget_relation_allows(
                data, min(len(p) for _m, p in candidates)):
            candidates.append((10, mode_relation_compress(data)))
    else:
        if len(data) >= 16 and 10 not in disabled_modes and \
                not defer_relation and \
                (effort == "max" or _probe_relation(data)):
            candidates.append((10, mode_relation_compress(data)))
        if len(data) >= 16 and 11 not in disabled_modes:
            col_strides = (None if effort == "max"
                           else _probe_columns(data))
            if effort == "max" or col_strides:
                candidates.append((11, mode_column_compress(
                    data, "full" if global_score or effort == "max"
                    else "full+no_global", strides=col_strides)))
    if len(data) >= 16 and budget_best is None:
        ratio = _probe_ratio(data)
        if ratio < 0.98 or effort == "max":
            if 1 not in disabled_modes:
                candidates.append((1, mode_bwt_compress(data)))
            stride = _probe_stride(data)
            if stride and 6 not in disabled_modes:
                candidates.append((6, mode_stride_compress(data, stride)))
            # Grammaire : seulement si très répétitif (là où elle gagne)
            # ou petit fichier (pas cher à essayer), sauf effort max.
            if effort == "max" or ratio < 0.03 or len(data) < 3000:
                letters = sum(1 for b in data
                              if 65 <= b <= 90 or 97 <= b <= 122 or b >= 192)
                if (effort == "max" or letters > len(data) * 0.4) \
                        and 4 not in disabled_modes:
                    candidates.append((4, mode_grammar_words_compress(data, True)))
                if 5 not in disabled_modes:
                    candidates.append((5, mode_grammar_bytes_compress(data, True)))
                if 7 not in disabled_modes:
                    candidates.append((7, mode_grammar_selective_compress(data)))
                if 8 not in disabled_modes:
                    candidates.append((8, mode_grammar_pruned_compress(data)))
                if 9 not in disabled_modes:
                    candidates.append((9, mode_grammar_combined_compress(data)))
    if defer_relation and budget_best is None \
            and len(data) >= 16 and 10 not in disabled_modes:
        if _probe_relation(data):
            candidates.append((10, mode_relation_compress(data)))
        elif len(data) >= 2048 and candidates:
            exact_rate, trunc_rate = _probe_relation_rates(data)
            if exact_rate > 0.10 or trunc_rate > 0.30:
                # Critique v4.8 : l'upgrade lzma-6 (codec 9)
                # est exclu du seuil, decision v4.7 exacte.
                best_len = min(
                    len(p) for _m, p in candidates
                    if not (_m == 12 and len(p) > 1
                            and p[1] == 9))
                if _estimate_relation_total(data) < 0.95 * best_len:
                    candidates.append((10, mode_relation_compress(data)))
    if not candidates:  # ablation : stocké désactivé sur données aléatoires
        candidates = [(1, mode_bwt_compress(data))] if 1 not in disabled_modes \
            else [(0, data)]
    mode, payload = min(candidates, key=lambda c: len(c[1]))
    out = bytearray(MAGIC)
    out.append(mode)
    put_varint(out, len(data))
    out += payload
    return bytes(out)


def compress_mode(data: bytes, mode: int, dict_codec: str = "auto") -> bytes:
    """Force un mode (benchmarks/ablation). dict_codec : modes 2-5 et 7."""
    fn = {0: lambda d: d,
          1: mode_bwt_compress,
          2: lambda d: mode_grammar_words_compress(d, False, dict_codec),
          3: lambda d: mode_grammar_bytes_compress(d, False, dict_codec),
          4: lambda d: mode_grammar_words_compress(d, True, dict_codec),
          5: lambda d: mode_grammar_bytes_compress(d, True, dict_codec),
          6: lambda d: mode_stride_compress(d, _probe_stride(d) or 16),
          7: lambda d: mode_grammar_selective_compress(d, dict_codec),
          8: lambda d: mode_grammar_pruned_compress(d, dict_codec=dict_codec),
          9: lambda d: mode_grammar_combined_compress(d, dict_codec=dict_codec),
          10: lambda d: mode_relation_compress(d, dict_codec if dict_codec != "auto" else "full"),
          11: lambda d: mode_column_compress(d, dict_codec if dict_codec != "auto" else "full"),
          12: lambda d: mode_fast_compress(d, dict_codec if dict_codec != "auto" else "full")}[mode]
    payload = fn(data)
    out = bytearray(MAGIC)
    out.append(mode)
    put_varint(out, len(data))
    out += payload
    return bytes(out)


def _blob_version(blob: bytes) -> int:
    for magic, version in ((MAGIC, 10), (MAGIC_V9, 9), (MAGIC_V8, 8), (MAGIC_V7, 7), (MAGIC_V6, 6), (MAGIC_V5, 5), (MAGIC_V4, 4),
                           (MAGIC_V3, 3),
                           (MAGIC_V2, 2), (MAGIC_V1, 1)):
        if blob.startswith(magic):
            return version
    raise ValueError("pas un fichier N3")


def decompress(blob: bytes) -> bytes:
    version = _blob_version(blob)
    mode = blob[len(MAGIC)]
    orig_len, pos = get_varint(blob, len(MAGIC) + 1)
    payload = blob[pos:]
    if mode == 0:
        result = payload
    elif mode == 1:
        result = mode_bwt_decompress(payload, orig_len, version)
    elif mode in (2, 4):
        result = mode_grammar_words_decompress(payload, version)
    elif mode in (3, 5):
        result = mode_grammar_bytes_decompress(payload, version)
    elif mode == 6:
        result = mode_stride_decompress(payload, orig_len)
    elif mode == 7:
        result = mode_grammar_selective_decompress(payload)
    elif mode in (8, 9):
        result = mode_grammar_pruned_decompress(payload)
    elif mode == 10:
        result = mode_relation_decompress(payload, orig_len)
    elif mode == 11:
        result = mode_column_decompress(payload, orig_len)
    elif mode == 12:
        result = mode_fast_decompress(payload, orig_len)
    else:
        raise ValueError(f"mode inconnu {mode}")
    if len(result) != orig_len:
        raise ValueError(f"longueur incohérente {len(result)} != {orig_len}")
    return result


def inspect(blob: bytes) -> dict:
    """Décomposition de la taille totale : en-tête de fichier, dictionnaire
    de grammaire (blob stocké, codec) et reste du payload. Sans décompresser
    la séquence. La taille totale inclut toujours tout."""
    version = _blob_version(blob)
    mode = blob[len(MAGIC)]
    orig_len, pos = get_varint(blob, len(MAGIC) + 1)
    info = {"version": version, "mode": mode, "orig_len": orig_len,
            "total": len(blob), "file_header": pos,
            "dict_codec": None, "dict_bytes": 0, "literal_bytes": 0}
    payload = blob[pos:]
    if mode == 11 and payload:
        info["column_stride"] = payload[0]
    if mode == 12 and len(payload) >= 2:
        info["fast_transform"] = _FAST_TRANSFORMS.get(payload[0], "?")
        info["fast_codec"] = _FAST_CODECS.get(payload[1], "?")
    if mode in (2, 3, 4, 5, 7, 8, 9) and version >= 3 and payload:
        offset = 1 if mode in (8, 9) else 0  # octet de genre des modes 8/9
        if mode in (8, 9):
            info["pruned_kind"] = {0: "words", 1: "bytes",
                                   2: "selective"}[payload[0]]
        codec = payload[offset]
        hlen, hpos = get_varint(payload, offset + 1)
        info["dict_codec"] = {0: "plain", 1: "bwt", 2: "front_bwt"}[codec]
        # (genre) + codec + varint(longueur) + blob du dictionnaire
        info["dict_bytes"] = hpos + hlen
        if mode == 7 or (mode in (8, 9) and payload[0] == 2):
            lit_len, lpos = get_varint(payload, hpos + hlen)
            info["literal_bytes"] = (lpos - (hpos + hlen)) + lit_len
    info["header_total"] = info["file_header"] + info["dict_bytes"]
    info["payload_rest"] = len(blob) - info["header_total"]
    return info


if __name__ == "__main__":
    cmd, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
    effort = sys.argv[4] if len(sys.argv) > 4 else "fast"
    raw = open(src, "rb").read()
    out = compress(raw, effort=effort) if cmd == "compress" else decompress(raw)
    open(dst, "wb").write(out)
    print(f"{src}: {len(raw)} -> {len(out)} octets")
