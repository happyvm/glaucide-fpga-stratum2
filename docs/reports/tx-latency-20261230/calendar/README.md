# D02 — Calcul du prochain minuit en février 2136

Le [calendrier de SyncState](../../../../rtl/src/sync_state.rs) déplie les secondes NTP dans l’intervalle de 2³² secondes qui commence le 1ᵉʳ janvier 2000 à 00 h 00 UTC. Sa dernière seconde commence le 7 février 2136 à 06 h 28 min 15 s UTC. Le code suivant, `0xbc17c200`, désigne de nouveau le début de l’intervalle.

## Correction

Le diviseur ramène le temps à sa position dans un cycle de 1 461 jours. Pour traiter l’absence de 29 février en 2100, le calendrier avance d’un jour dès le **28 février 2100 à minuit**. Ainsi, le 28 occupe la position de fin de mois dans la table des années bissextiles.

L’ancienne addition de 86 400 secondes débordait dès le 6 février 2136 à 06 h 28 min 16 s UTC. [Quatre instants](../../tx-guard-20261230/calendar/scope.md) avaient permis d’isoler le défaut. La nouvelle soustraction de 1 460 jours conserve la même position dans le cycle puisque `126 144 000 + 86 400 = 126 230 400` secondes. Elle s’applique à partir de la seconde 3 160 771 200 du dépliage. Le résultat reste donc compris entre 3 034 627 200 et 4 168 823 295, dans les 32 bits du diviseur existant.

## Vérification

Le [banc Icarus](limit.sv) fait avancer les secondes une à une sur les dernières 24 heures du dépliage. Deux témoins encadrent la plage, la seconde précédant l’ancien débordement et le code du 1ᵉʳ janvier 2000. Le banc tient chaque échantillon 24 fronts avec la fraction `0xfc000000`, sans sélection ni synchronisation. Il exige la strate interne 16, garde inactive. Le prochain minuit attendu passe de `0xbc176700` à `0xbc18b880` lorsque les secondes atteignent le 7 février à minuit.

| Module généré | Limites erronées sur 86 400 | Témoins conformes | SHA-256 du module avec saut de ligne final |
|---|---:|---:|---|
| [Référence compacte du lot 10](before.csv) | 86 400 | 2 | `27f7cef9f437629cd396dc2cfe928202f99c803a59d79e2ccb162d16aff43f10` |
| [Candidat, profils compact et complet](after.csv) | 0 par profil | 2 par profil | `191c33ed4b1e62b491cf2b4e939617a67a4c2be788989ec193ba246853cb4145` |

La référence produit `0xbc17c200` aux 86 400 instants fautifs. Dans le module testé, seule l’affectation de `calendar_input` change. Le [test Rust](../../../../rtl/tests/sync_state.rs) contrôle cinq instants autour de l’ancien débordement, du dernier minuit et de la borne haute. Le candidat réussit les quatre contrôles du [banc initial](../../tx-guard-20261230/calendar/limit.sv) en mode `+fixed`. Le [balayage grégorien](../../tx-guard-20261230/calendar/replay.py) retrouve les [9 800 essais](../../tx-guard-20261230/calendar/after.csv) sur les 1 633 mois complets et le passage d’ère de 2036, avec 6 532 activations de la garde et autant de libérations.

La correction conserve le domaine de dépliage initial. Le banc vérifie les sorties du calendrier sur des échantillons synthétiques. La justesse UTC de l’horloge physique et la reprise après une annonce manquée relèvent des autres essais de D02.

## Rejeu

Depuis la racine du dépôt, définir `before` et `top` avec les chemins des Verilog compacts de référence et du candidat. Définir `full` avec le Verilog du candidat à métadonnées complètes.

```bash
set -euo pipefail
d=docs/reports/tx-latency-20261230/calendar
prev=docs/reports/tx-guard-20261230/calendar
work=$(mktemp -d)
sed -n '/^module arty_top_core_sync_engine_state(/,/^endmodule/p' "$before" | sha256sum
iverilog -g2012 -s calendar_limit -o "$work/before" "$before" "$d/limit.sv"
vvp -n "$work/before" +before | sed '/\$finish called/d' | diff -u "$d/before.csv" -
for rtl in "$top" "$full"; do
    sed -n '/^module arty_top_core_sync_engine_state(/,/^endmodule/p' "$rtl" | sha256sum
    iverilog -g2012 -s calendar_limit -o "$work/after" "$rtl" "$d/limit.sv"
    vvp -n "$work/after" | sed '/\$finish called/d' | diff -u "$d/after.csv" -
done
iverilog -g2012 -s calendar_limit -o "$work/four" "$top" "$prev/limit.sv"
vvp -n "$work/four" +fixed
python3 "$prev/replay.py" "$top" | diff -u "$prev/after.csv" -
cargo test --release --offline --locked -p ntp_fpga --test sync_state \
    calendar_finds_next_midnight_through_last_second_of_2136_unfolding -- --exact
```
