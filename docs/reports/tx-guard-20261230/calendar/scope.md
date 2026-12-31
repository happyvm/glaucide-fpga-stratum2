# Garde de fin de mois sans annonce LI

Le [pilote](replay.py) utilise le calendrier grégorien de `datetime` et ramène les secondes NTP modulo 2³². Le [banc](bench.sv) relie les modules `SyncState` et `LeapApply` du profil scindé à 25 MHz. Il présente une sélection de strate 1 en génération 1 avec LI 0 et rejoue chaque date avec le servo synchronisé puis en alarme. Il vérifie la strate complète des deux modules, le bit interne 5, les deux sorties de vote, le statut de synchronisation, la date du prochain minuit et l'absence de commande.

Les 1 633 mois complets de janvier 2000 à janvier 2136 fournissent chacun trois dates, le premier jour, l'avant-dernier et le dernier. Le passage d'ère du 7 février 2036 à 06:28:16 UTC apporte un témoin en pleine journée. Les dates incluent le 29 février en 2000, 2036 et 2104, ainsi que le 28 février en 2100, dernière journée de ce mois.

| RTL | Essais | Activations attendues et observées | Libérations attendues et observées |
|---|---:|---:|---:|
| [Référence](before.csv) | 9 800 | 0 | 0 |
| [Candidat](after.csv) | 9 800 | 6 532 | 6 532 |

À la fin de chaque mois, le bit 5 monte sur le front qui échantillonne la fraction `0xfc000000` des secondes 23:59:58 et 23:59:59. Cela réserve les dernières 15,625 ms de chacune des deux secondes. Le banc vérifie aussi le code juste inférieur, le code juste supérieur et plus de 31 fronts consécutifs dans la fenêtre. Dès le premier échantillon de la seconde suivante, il vérifie chaque front de décompte. Le bit reste haut avant chacun des 31 premiers fronts, puis retombe à l'issue du 31ᵉ. À 25 MHz, ces 31 cycles représentent 1,24 µs. Aux autres instants vérifiés, le statut interne vaut exactement 2 ou 16, sans le bit 5.

Les échantillons de temps sont synthétiques. Le banc saute les intervalles pendant lesquels la condition reste constante. Il contrôle les sorties de la discipline avant la traversée de statut, sans simuler l'accumulateur, le MAC ni les octets transmis. La durée réelle de l'interruption réseau dépend aussi des horloges et du transfert du statut.

## Limite séparée du calendrier en février 2136

Le [cas isolé](limit.sv) reproduit le même [écart](limit.csv) sur les deux versions. À partir du **6 février 2136 à 06:28:16 UTC**, la compensation de l'année non bissextile 2100 ajoute 86 400 aux secondes écoulées depuis 2000 et dépasse 32 bits. Le 6 février à 23:59:57, la sortie `leap_boundary` indique `0xbc17c200` au lieu de `0xbc176700`. Aucun essai de cette dernière journée partielle de l'intervalle de dépliage ne participe au bilan des mois complets. La garde reste inactive aux quatre instants du cas isolé. Le mode `+fixed` permet de vérifier une future correction.

## Rejeu

Définir `before` et `top` avec les chemins des Verilog compacts de référence et du candidat. Depuis ce répertoire, avec Python 3.10 ou plus récent et Icarus Verilog, exécuter les commandes suivantes.

```bash
set -euo pipefail
python3 replay.py "$before" --before | diff -u before.csv -
python3 replay.py "$top" | diff -u after.csv -
work=$(mktemp -d)
for rtl in "$before" "$top"; do
    iverilog -g2012 -s calendar_limit -o "$work/limit" "$rtl" limit.sv
    vvp -n "$work/limit" | sed '/\$finish called/d' | diff -u limit.csv -
done
```
