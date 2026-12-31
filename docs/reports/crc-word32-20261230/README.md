# P02 — Équivalence du CRC Ethernet sur un mot de 32 bits

Le 30 décembre 2026, la [vérification symbolique](prove.py) du
[Verilog émis](crc_word32.v) confirme que les 32 bits du CRC parallèle et
du CRC série coïncident avec la récurrence bit à bit pour les quatre longueurs.
Les 32 bits du registre initial et les 32 bits du mot sont libres, y compris
les octets inutilisés. Cela couvre les 2⁶⁶ entrées possibles au chargement.
Le [journal](results.txt) donne les résultats par longueur et le contrôle
négatif. Le [dépassement de délai historique](../word-formal-migration/proofs.csv)
reste le résultat de la tentative Bitwuzla à profondeur 12.

| Octets | `keep` observé | Bits du mot traités, par octet | Front de comparaison |
|---:|:---:|---|---:|
| 1 | `1000` | 31…24 | 2 |
| 2 | `1100` | 31…24, 23…16 | 3 |
| 3 | `1110` | 31…24, 23…16, 15…8 | 4 |
| 4 | `1111` | 31…24, 23…16, 15…8, 7…0 | 5 |

Le front 1 charge la transaction et traite le premier octet côté série.
Dans chaque octet, le bit de poids faible entre en premier. La référence
calcule à chaque bit le XOR entre ce bit et le bit 0 du registre, décale le
registre à droite et applique le polynôme réfléchi `0xEDB88320` si le XOR
vaut 1. Elle compare les registres avant complément final.

## Ce que vérifie le script

Yosys 0.66 lit le [banc généré](../../../rtl/src/crc_word_equiv32.rs) avec
`FORMAL` actif, conserve le fil `keep` pour observer ses quatre bits et
décompose le circuit en portes et bascules. Le script contrôle les 100
bascules, leur horloge, leur initialisation et l'unique assertion sur front
montant. Il évalue directement les connexions du fichier JSON de Yosys.

Chaque entrée binaire libre reçoit un coefficient distinct dans une forme
affine sur les bits. Le XOR additionne les coefficients modulo deux.
Pour un multiplexeur, le script prend la branche sélectionnée si la commande
est connue. Si les branches sont complémentaires, il combine la première et
la commande par XOR. Une opération non représentable donne une valeur inconnue.
Elle peut disparaître si une porte la masque pour toutes les entrées. Toute
valeur inconnue sur un bit à vérifier fait échouer la comparaison. L'égalité
des coefficients prouve l'égalité pour toutes les affectations.

Le reset synchrone doit ramener tout état à zéro et désactiver l'assertion.
Depuis `active=0`, les 99 autres bits de registre sont arbitraires. Pour
chaque longueur, le vérificateur suit le compteur, les données décalées, le
CRC série après chaque octet, le CRC parallèle conservé et les signaux
`step` et `done`. Il vérifie l'activation et la vérité de l'assertion à
chaque front hors reset. Les entrées des fronts suivants sont libres et
indépendantes. Le front de comparaison ramène `active` à zéro. Cette
propriété de retour permet de répéter le raisonnement pour chaque transaction
du banc, y compris après un reset en cours de traitement.

Le contrôle négatif remplace temporairement `initial_rw[1]` par
`initial_rw[2]` dans un XOR du bit 0 de la branche quatre octets. La
vérification symbolique rejette cette copie dès le chargement. Le moteur
SAT de Yosys confirme indépendamment la violation de l'assertion au front 5
pour un registre initial égal à 2 et un mot nul. Le CRC parallèle modifié
vaut `AA09C88A`, le CRC série `AA09C88B`.

## Rejeu depuis la racine

Le rejeu archivé utilise Python 3.10 ou supérieur, avec ses assertions
activées, et la version de Yosys du [journal](results.txt). Il n'exige
aucune compilation.

```bash
d=docs/reports/crc-word32-20261230
export PATH="$PWD/out/tx-analysis/usr/bin:$PWD/out/audit-20261230/usr/bin:$PATH"
sha256sum -c "$d/SHA256SUMS"
timeout -k 2 45 python3 "$d/prove.py"
```

Avec le générateur local déjà compilé, l'option `--current` exige aussi que
`target/release/formal_gen crc_word32` restitue l'archive octet pour octet.
La vérification locale a utilisé cette option puis le rejeu archivé. Les
deux journaux concordent.

```bash
timeout -k 2 45 python3 docs/reports/crc-word32-20261230/prove.py --current
```

Les [empreintes](SHA256SUMS) identifient le circuit, le vérificateur, le
résultat et les sources Rust pertinentes présentes lors de la validation.
Le résultat porte sur le circuit archivé et dépend de la traduction Yosys
et du vérificateur Python. Il ne certifie ni la compilation Rust vers
Verilog, ni les masques `keep` invalides, ni les flux de trames, le
bourrage, l'insertion ou le retrait du FCS, le routage ou la carte.
