# Arrêt TX à chaque front entre commit et début de trame

Le [banc](positions.py) décale une suspension de 100 µs d’un cycle MII TX
à la fois. Il distingue les quartets calculés par le MAC de ceux présentés
aux broches avec TX_EN actif. L’objectif est de vérifier simultanément la
validité de la réponse déjà construite, le retrait de son cookie et la
réponse à une nouvelle requête.

## Résultats après invalidation

Sur le [RTL v5](v5.csv) compact `6bdcf3b3`, les 22 suspensions de 100 µs
avant le SFD empêchent toutes la sortie d’une trame valide. Le signal
`expire` s’active 97 ns après le début de la pause. Chaque cookie ciblé
est retiré en échec, sans confirmation vers le domaine réseau. Le témoin
sans pause et les deux suspensions après lancement restent valides, avec
un T3 à +5,122 ns. Les 25 sondes de reprise passent toutes, à +4,889 ns.

| Position de l’arrêt de 100 µs | Quartets avec TX_EN actif | Sortie observée |
|---|---:|---|
| 0 à 4 | 0 | Aucune activité pour la cible |
| 5 à 19 | 1 à 15 | Uniquement des quartets 0x5 |
| 20 | 16 | Préambule et SFD |
| 21 | 17 | Préambule, SFD et un quartet de destination |
| 22 et 23 | 284 | Réponse signée complète |

La coupure peut donc laisser sur le lien le début d’une trame. La
présence du SFD à elle seule ne garantit pas une émission réussie.

## Rejeu sur v6

Le candidat compact v6 `f7d9e371` utilise un compteur de phase TX sur deux
bits et maintient la surveillance des commits pendant 4 µs après reprise.
Ses deux CSV sont identiques octet pour octet à ceux de v5 pour les
[25 essais de position](v5.csv) et les [huit durées proches du seuil](boundary-v5.csv).
Les quatre contrôles négatifs passent aussi. Les 33 sondes de reprise
sont valides. Elles arrivent après la fenêtre de 4 µs, dont le comportement
interne demande un essai distinct.

### Coïncidence à 47 ns

Un essai supplémentaire v6 en position 21 donne un front TX simultané
avec SYS à 81 595 ns. Dans Icarus, la capture et la demande d’annulation
se produisent toutes deux à 81 625 ns. La cible émet 18 quartets,
puis son cookie est retiré en échec sans confirmation. La sonde de reprise
est complète à 10 093 ns de latence, avec un écart de −4,889 ns sur T3.

Ce cas est distinct des deux CSV. Sur ces fronts simultanés, l’oracle
historique lit l’accumulateur avant l’écriture SYS. Son assertion à une
unité près échoue avec un écart de 43 unités NTP sur la cible et de 42
sur la sonde, soit environ un cycle système. Un second rejeu décale
uniquement la lecture de `pin_time` de 1 ps pour observer l’écriture
effectuée au même front. Les deux écarts tombent à zéro et les autres
lignes des journaux restent identiques. La limite physique de détection
près de cette coïncidence dépend du transfert entre horloges.

## Référence avant invalidation

Sur le [RTL v4](v4.csv) compact `955c1c1f`, toutes les réponses restent
complètes. Le témoin sans pause donne un T3 à +5,122 ns du SFD TX.
Aux 22 positions antérieures au lancement du dernier quartet du SFD,
la réponse IPv6 signée part avec un T3 en avance de 99 994,708 ns.
Une pause 20 ou 60 ns après ce lancement conserve l’écart du témoin.
Les 25 sondes de reprise IPv4 en clair obtiennent une réponse avec un
écart de +4,889 ns et une latence SFD RX → SFD TX de 10 086 ns.

## Positions d’arrêt

Le premier front descendant TX après le commit porte l’indice 0. Le
commit de la réponse signée intervient à 80 675 ns, le premier front
à 80 688 ns et le lancement nominal du quartet 0xD à 81 548 ns. La
phase TX est de 8 ns et sa période de 40 ns. Le banc vérifie aussi le
niveau de TX_EN et le quartet observé au moment de la suspension.

| Position | Écart au SFD nominal | État au début de la pause |
|---|---:|---|
| 0 à 6 | −860 à −620 ns | Après commit, avant TX_EN |
| 7 à 20 | −580 à −60 ns | Chacun des 14 quartets 0x5 du préambule |
| 21 | −20 ns | Premier quartet du SFD, 0x5 |
| 22 | +20 ns | Second quartet du SFD, 0xD |
| 23 | +60 ns | Premier quartet de l’adresse MAC de destination |

L’essai d’indice 0 avec `hold_ns=0` sert de témoin. Les 24 autres essais
prolongent le niveau bas de TX uniquement. SYS, NET, SYNC et RX continuent.
Le stimulus reste le même dans chaque simulation. Une requête IPv6 signée
est suivie d’une sonde IPv4 en clair après 160 µs supplémentaires de silence
RX. La réponse cible et la réponse à la sonde utilisent des ports et des
champs Origin distincts.

## Durées proches du seuil

Le second balayage prolonge le niveau bas juste avant 0xD, à la position
21. Le dernier front montant TX avant l’arrêt est à 81 508 ns. Le
domaine système l’observe à 81 535 ns. Après huit fronts à 100 MHz sans
nouvelle transition, à 81 615 ns, le contrôleur marque les cookies en
attente. Il demande ensuite l’annulation de la tête si elle correspond à
une réponse NTP concernée dont le lancement n’a pas encore été enregistré.

À cette phase, une prolongation de 46 ns place le front TX suivant à
81 594 ns. Sa transition est observée à 81 615 ns. Avec 48 ns, la
transition suivante est observée à 81 625 ns. Les essais encadrent la
coïncidence exacte de fronts à 47 ns. Cette frontière dépend de la phase
et du transfert entre domaines.

La [référence v4](boundary-v4.csv) laisse passer les huit réponses.
Le [candidat v5](boundary-v5.csv) en conserve deux, pour 40 et 46 ns de
pause, toutes deux à −34,692 ns. Il retire les six autres en échec sans
confirmation. Pour 48, 50 et 60 ns, le préfixe compte 18 quartets,
jusqu’au premier octet de destination compris. Pour 80, 100 et 120 ns,
il en compte 17. Les huit sondes de reprise passent sur les deux versions
avec une erreur maximale absolue de 14,901 ns.

Ce choix conservateur peut sacrifier une réponse encore assez précise.
Par exemple, la réponse émise par v4 pour 48 ns de pause est à −44,703 ns,
sous le seuil de 100 ns, alors que v5 l’annule. Le critère de décision est
l’interruption détectée de l’horloge TX.

## Oracle

Les sources du [diagnostic de suspension](../../tx-latency-20261230/stall/stall.py)
et du [banc de lancement](../../tx-launch-20261230/stall/launch.py) servent
de base au stimulus et au contrôle des horodatages. Le banc lit le TX
physique au milieu de chaque quartet. Il compare tous les couples
(numéro de cycle, quartet) à la suite attendue. Il contrôle la trame
de démarrage et la reprise en entier, avec leur position exacte.
Sur v5, le moniteur enregistre les octets acceptés en entrée du MAC,
y compris quand TX_EN est coupé. Il contrôle leur cadence et leur
identité avec les octets du commit, le FCS, le checksum UDP et le CMAC.
Le préfixe éventuellement transmis doit coïncider exactement avec les
premiers quartets attendus, sans reprise partielle ultérieure.

Pour une annulation, le moniteur exige une seule transition de `t_bad`,
le retrait de l’identité exacte de la cible au troisième front système,
et seulement deux confirmations jusqu’au domaine réseau, celles de l’ARP
de démarrage et de la sonde de reprise. Chaque autre essai exige les
trois confirmations et l’absence de retrait en échec.

La colonne `mac_error_ns` compare le T3 programmé à l’échantillon de
l’accumulateur système au SFD interne. La colonne `pin_nibbles` dénombre
seulement les quartets effectivement présentés sous TX_EN. Un préfixe
contenant le SFD peut avoir une date `pin_sfd_ns` sans constituer une
réponse valide. La latence et l’erreur de la cible ne sont renseignées
que pour une trame complète. Les latences incluent la pause.
Les décimales reflètent la conversion de l’unité NTP. La référence
système est quantifiée à 100 MHz.

La simulation utilise le profil France compact avec 1 024 clés synthétiques,
une strate 2 préchargée, LI=0 et un jour ordinaire. Elle ne modélise ni
la métastabilité ni le comportement d’un PHY ou d’un commutateur réel.
L’éventuelle réception d’un fragment et les effets physiques d’une
suspension du lien restent à caractériser.

## Rejeu

Depuis ce dossier, définir `V4` et `V5` sur les deux fichiers Verilog du
profil France compact, avec Icarus, Python et OpenSSL disponibles dans le
PATH. Les processus de simulation se succèdent dans les commandes suivantes.

```sh
python3 -B positions.py "$V4" /tmp/expiry-v4 --version v4 > /tmp/expiry-v4.csv
python3 -B positions.py "$V5" /tmp/expiry-v5 --version v5 > /tmp/expiry-v5.csv
python3 -B positions.py "$V4" /tmp/short-v4 --version v4 --boundary > /tmp/short-v4.csv
python3 -B positions.py "$V5" /tmp/short-v5 --version v5 --boundary > /tmp/short-v5.csv
python3 -B controls.py /tmp/expiry-v4 /tmp/expiry-v5
diff -u v4.csv /tmp/expiry-v4.csv
diff -u v5.csv /tmp/expiry-v5.csv
diff -u boundary-v4.csv /tmp/short-v4.csv
diff -u boundary-v5.csv /tmp/short-v5.csv
```

Pour v6, définir `V6` sur le Verilog correspondant et conserver la sélection
`--version v5`, qui active les mêmes contrôles d’invalidation.

```sh
python3 -B positions.py "$V6" /tmp/expiry-v6 --version v5 > /tmp/expiry-v6.csv
python3 -B positions.py "$V6" /tmp/short-v6 --version v5 --boundary > /tmp/short-v6.csv
python3 -B controls.py /tmp/expiry-v4 /tmp/expiry-v6
cmp v5.csv /tmp/expiry-v6.csv
cmp boundary-v5.csv /tmp/short-v6.csv
```

Le cas à 47 ns se rejoue séparément, sans modifier les sources du banc.

```sh
python3 -B - "$V6" <<'PYTHON'
from pathlib import Path
import sys
import positions as p

top = Path(sys.argv[1]).resolve()
folder = Path('/tmp/expiry-v6-tie')
p.build(top, folder, True)
before = p.simulate(folder, 21, 47)
p.stall.CLOCK = p.replace_one(p.stall.CLOCK, 'pin_time = dut.core.clock.acc[95:32];',
                              '#0.001 pin_time = dut.core.clock.acc[95:32];')
p.build(top, folder, True)
after = p.simulate(folder, 21, 47)
assert [s for s in before if not s.startswith('PIN ')] == [
    s for s in after if not s.startswith('PIN ')]
for (t, a), (_, b) in zip(p.samples(before, 'PIN'), p.samples(after, 'PIN'), strict=True):
    print(t, int(b, 16)-int(a, 16))
print(p.validate(after, 21, 47, True))
PYTHON
```

L’option `--recheck` relit les journaux du dossier correspondant sans
lancer de simulation. Les [contrôles négatifs](controls.py) copient en
mémoire les traces de la dernière position avant lancement. Les quatre contrôles ont vérifié
le rejet d’une trame complète périmée, de la sonde amputée d’un quartet,
d’un mauvais cookie au retrait et d’une confirmation surnuméraire.
