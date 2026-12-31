# S02 — T1 de la sonde amont après suspension de TX

**Avec la v4, T1 en RAM reste identique bit pour bit à celui du témoin sans pause, à phase TX égale.** La confirmation de la sonde attend toujours la fin de la transmission. Avec la v3, T1 se décale de la durée de l’arrêt à la quantification NTP près.

Le [pilote](t1.py) compare les profils France compacts [v3](v3.csv) et [v4](v4.csv) sur une sonde IPv4 en clair. Il teste deux phases TX et quatre durées de pause à chaque phase. Le tableau donne T1 lu en RAM moins l’heure de départ du SFD aux broches simulées, en nanosecondes.

| Pause TX | v3 à 8 ns | v4 à 8 ns | v3 à 21 ns | v4 à 21 ns |
|---|---:|---:|---:|---:|
| Aucune | +1,760 | +1,760 | −1,228 | −1,228 |
| 40 ns | +41,807 | +1,760 | +38,819 | −1,228 |
| 10 µs | +10 001,837 | +1,760 | +9 998,848 | −1,228 |
| 100 µs | +100 001,823 | +1,760 | +99 998,835 | −1,228 |

## Mesure

Le banc reprend la [résolution ARP du voisin](../../tx-latency-20261230/up/README.md) et avance une fois l’accumulateur avant la relance de la sonde. Aucune requête serveur ne concurrence cette sonde. Les horloges SYS, NET, SYNC et RX continuent de tourner.

Le générateur d’horloge TX compte les quartets sur `TX_EN` et vérifie `TXD = 0xD` au seizième quartet de la seconde trame. Il suspend TX au front descendant suivant, 20 ns après le lancement de ce quartet. Le déclencheur ignore les signaux internes de datation. Le [moniteur](../../xleave-20261230/watch.sv) observe aussi `dut.mii_tx.o_sfd` pour vérifier la position de cette marque par rapport au préambule décodé.

La colonne `t1_wall_ns` mesure l’écart à une référence indépendante de la capture. Le pilote ajoute à l’heure préchargée le temps de simulation écoulé jusqu’au front MII qui lance le quartet D. La colonne `t1_pin_acc_ns` compare T1 à l’accumulateur système échantillonné sur ce front, à une unité NTP près en v4. L’arrêt est retiré uniquement pour reconstruire les symboles MII à cadence régulière et vérifier les trames.

En v3, `take_sfd` survient 40 ns après le lancement, plus la durée de la pause. La compensation de 258 unités NTP absorbe le délai fixe. En v4, `take_sfd` coïncide avec le lancement. La capture SYS intervient 27 ou 24 ns plus tard, selon la phase, avec une compensation de 86 unités. La confirmation client arrive après 7 367 ou 7 354 ns, plus la pause dans les deux versions.

Le pilote contrôle les octets entre commit et broches, les FCS, les sommes IPv4 et UDP, le nonce sur le fil, l’identité de chaque événement jusqu’au domaine réseau et la paire nonce/T1 dans la case 0 du client. Au début et à la fin de la pause, la sonde doit rester en attente avec T1 encore nul en RAM. La confirmation doit ensuite arriver une seule fois et libérer la case en attente.

Ces simulations complètent le [banc serveur](../stall/README.md). Elles couvrent une pause finie après le SFD, pour une sonde unique. Elles ne mesurent ni la précision UTC sur carte, ni le comportement du PHY physique.

## Balayage des phases TX en v4

Les [80 mesures](sweep.csv) couvrent chacun des 40 décalages entiers de 0 à 39 ns sur une période TX, avec et sans arrêt de 100 µs. Les 40 paires conservent exactement le même T1 en RAM. La confirmation est retardée de 100 µs. L’écart à l’horloge murale du simulateur reste compris entre −4,240 et +4,807 ns. Le banc exige une valeur absolue strictement inférieure à 5 ns avant arrondi.

### Fronts TX et SYS simultanés

Les phases 5, 15, 25 et 35 ns alignent le lancement du quartet D sur un front montant SYS. Le changement de la bascule TX devient visible après le front en simulation. La capture a donc lieu au troisième front SYS strictement postérieur, 30 ns après le lancement, contre 21 à 29 ns pour les autres phases.

Le moniteur des broches lit l’accumulateur avant les mises à jour non bloquantes du même instant. Lorsque les fronts coïncident, `t1_pin_acc_ns` inclut un pas SYS. Le pas vaut 42 ou 43 unités NTP après troncature, soit +9,779 ou +10,012 ns. Cette colonne conserve la valeur brute pour rendre l’effet observable. La référence murale `t1_wall_ns` repose sur le temps écoulé depuis le préchargement. Sa définition reste identique pour toutes les phases.

Le banc modélise le pas système à partir du préchargement `A` sur un front descendant. Pour `d` nanosecondes écoulées au lancement, le nombre de fronts montants strictement antérieurs vaut `(d + 4) // 10`. En comptant aussi le front simultané éventuel, `sys_ticks = (d + 5) // 10`. La fonction `F(n) = (A + n × 0x2af31dc461) >> 32` donne la valeur NTP après `n` pas, à fréquence nominale.

Le moniteur enregistre aussi la valeur à la fin du même instant avec `$strobe`, après toutes les affectations non bloquantes. Le pilote vérifie les trois lectures de l’accumulateur bit pour bit.

| Instant de lecture | Valeur attendue |
|---|---|
| Lancement, avant les mises à jour | `F((d + 4) // 10)` |
| Fin du même instant de simulation | `F(sys_ticks)` |
| Capture SYS, avant mises à jour | `F(sys_ticks + 2)` |

La soustraction de 86 unités laisse T1 à une unité NTP près de `F(sys_ticks)`. La colonne `t1_post_acc_ns` mesure ce dernier écart par rapport à la lecture de fin d’instant. Les 80 écarts vont de −0,233 à 0 ns. Le modèle ne corrige ni T1 ni le temps simulé. Le contrôle historique à moins de 0,5 ns de la lecture brute reste actif pour tous les fronts distincts.

Cet alignement exact dans Icarus décrit la simulation numérique. Il ne caractérise pas la métastabilité du circuit après placement et routage.

## Rejeu hors ligne

Depuis la racine du dépôt avec Icarus Verilog et Python 3.10 ou plus récent, conserver les assertions Python actives. Les deux fichiers Verilog sont ceux de la génération compacte, sans modification du RTL par le pilote.

```bash
set -euo pipefail
d=docs/reports/tx-launch-20261230/t1
v3=out/tx-latency-20261230/v3/rtl/arty_top.v
v4=out/tx-launch-20261230/rtl/arty_top.v
work=$(mktemp -d)
sha256sum "$v3" "$v4"
python3 -B "$d/t1.py" "$v3" "$work/legacy" --legacy | diff -u "$d/v3.csv" -
python3 -B "$d/t1.py" "$v4" "$work/current" | diff -u "$d/v4.csv" -
python3 -B "$d/t1.py" "$v4" "$work/sweep" --sweep | diff -u "$d/sweep.csv" -
```

| Profil | SHA-256 |
|---|---|
| v3 | `fd07ffaf28564923782b04da85f5f154b85b54f78a65e3ae0e007c819d9618ab` |
| v4 | `955c1c1f6e1d9a747a4f085e4a3b71052e69db8713d7e08532e997ede8870c9f` |
