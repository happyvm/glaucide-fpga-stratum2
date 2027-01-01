# D1 · Une expiration de 3,200 µs est-elle visible dans les réponses ?

**Historique.** Le [rejeu sur les deux tops intégrés](../../integration/replay/README.md) établit la cause du retrait prématuré, vérifie sa disparition et conserve un témoin avec retard réel.

**Oui, si elle recouvre la décision du serveur.** Le [prototype D1](../README.md) observe, avec des délais variables, 80 fronts SYNC en strate 16 à l’échéance de huit périodes. Le [banc de propagation](pulse.py) reproduit cette durée dans le servo de chacun des deux tops **de référence**. Il permet d’isoler l’effet sur le transport et la sortie MII avant l’intégration du prototype.

## Résultat

Les [80 paires de traces](pulse.csv) sont identiques entre compact et SFD. Une paire groupe deux simulations. Chacun des quatre formats est testé sur cinq alignements d’horloge et quatre instants de déclenchement autour de la deuxième décision du serveur.

| Instant de décision par rapport au retrait NET | Cas par profil | Réponse sur MII |
| --- | ---: | --- |
| 460 à 60 ns avant | 40 | LI 0, strate 2 |
| 20 à 420 ns après | 40 | LI 3, strate 16, sans sauvegarde du contexte |

L’inhibition sur NET dure **3,120 à 3,360 µs**. Dans les 20 cas signés décidés en alarme, le SFD sort après le retour de la synchronisation sur NET. L’en-tête conserve l’alarme. Les cinq autres requêtes de chaque simulation reçoivent toutes une réponse synchronisée. Les 40 cas sur 80 résultent du choix des instants d’injection et ne donnent aucune fréquence d’incident en exploitation.

## Portée et rejeu

Le banc reprend l’[acquisition de D3](../../publication/README.md) avec cinq mesures propres. Il impose ensuite le bit d’expiration `x8` du servo pendant 80 périodes à 25 MHz. Le [vérificateur](verify.py) contrôle la durée aux sorties du servo et du statut, la propagation à NET, la décision, les six trames et leurs dates, les contrôles d’intégrité et les signatures éventuelles. Il compare les deux tops à entrées égales.

L’essai établit la conséquence d’une expiration de cette durée sur la chaîne existante. Il ne démontre ni sa fréquence, ni la coïncidence de ces événements avec le véritable ordonnanceur des amonts. La vérification de bout en bout avec le nouveau sélecteur reste dans D1. Aucune intervention sur la carte.

Depuis la racine, avec les deux chemins Verilog privés `COMPACT` et `SFD` de la [qualification](../../README.md#preuves-et-rejeu), Python et Verilator disponibles, exécuter les commandes suivantes.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-20270101/discipline/step/holdover
W=$(mktemp -d "$PWD/out/d1-pulse.XXXXXXXX")
bash "$D/build.sh" "$COMPACT" "$W/compact"
bash "$D/build.sh" "$SFD" "$W/sfd"
PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden" python3 "$D/verify.py" "$W" "$W/pulse.csv"
diff -u "$D/pulse.csv" "$W/pulse.csv"
```
