# S01 · Contrôles différés pendant la préparation des gardes LI

**1er janvier 2027 · Les 88 réponses signées valides ayant quitté le serveur avant la fermeture finissent toutes sur le MII simulé pendant la garde.** Sur chaque profil, la marge minimale observée entre le dernier quartet du FCS et la frontière SYS vaut **15,228127 ms**. Ces scénarios complètent la [preuve du préavis](../README.md) et le [budget de vidage](../../s01-ntp-20270101/bounds.csv).

Le [banc généré](generate.py) reprend le [calendrier continu](../top.sv) et les [contrôles de transfert et de broches](../../s01-turn-20270101/monitor.svh). Après apprentissage et 770 sollicitations de voisinage, il présente quatre demandes signées, une ARP et deux échos courts, puis quatre autres demandes signées. Il ajoute deux demandes signées et deux échos pendant la fermeture puis répète cette paire de chaque type après réouverture. SYS, NET, SYNC, RX et TX tournent sans pause. La fermeture est déterminée par l’accumulateur et la date. Le [moniteur](tap.svh) observe les accords sans les forcer.

Les [16 scénarios](results.csv) par profil combinent les deux signes de saut, une série initiale IPv4 ou IPv6, deux combinaisons de phases et deux dates de démarrage. Chacun impose un vrai accord différé ARP et un vrai accord différé ICMP de la famille chargée, pendant le vidage réservé. L’offre doit être restée présente depuis une ouverture et son autorisation doit encore être active. Les deux contrôles terminent avant la frontière.

| Mesure par profil | Minimum | Maximum |
|---|---:|---:|
| Franchissement du seuil SYS → garde NET | 393 ns | 630 ns |
| Accord différé ARP → garde NET | 3,620 µs | 89,940 µs |
| Accord différé ICMP → garde NET | 5,500 µs | 97,420 µs |
| Accord différé ARP → fin FCS | 407,433 µs | 408,881 µs |
| Accord différé ICMP → fin FCS | 422,273 µs | 423,721 µs |

Les deux tops produisent les mêmes événements sur **12 584 trames chacun**. Les 192 demandes signées de chaque profil se répartissent ainsi.

- 88 réponses de strate 2 avec le signe LI annoncé. Le maximum depuis le dernier mot `rp` jusqu’au dernier quartet du FCS vaut **409,261 µs**. Le plafond calculé est de **9,606230 ms** et la marge calculée de **6,007105 ms**.
- 64 demandes prises sous garde et inhibées. Huit autres, déjà engagées, se terminent avec le bit d’abandon sur `rp`. Le premier essai du banc comptait toutes les métadonnées comme des réponses valides. La vérification finale exige une fin valide ou un abandon pour chaque descripteur et contrôle les huit abandons individuellement.
- 32 réponses à la reprise, dont 25 de strate 16 et sept RATE. Le serveur ne considère pas l’ancienne génération comme synchronisée après le saut.

Le [contrôle](check.py) rapproche chaque demande de son port, de sa fin `rp` et de la réponse observée. Il vérifie le préambule, les FCS, les datagrammes UDP, les signatures, les horodatages et les statuts. Chaque trame complète a un commit, une capture et un retour de même valeur. Les contrôles et les sondes sont comptés séparément. Aucune trame n’enjambe la frontière. Les délais de commit, de SFD, de fin FCS et de retour sont confrontés aux bornes par famille. Hors RATE, l’écart absolu maximal de T3 à la capture retournée est de **35,157 ns**. Ces résultats portent sur le modèle numérique, avec un état de synchronisation préchargé et des profils privés de test.

## Rejeu

Avec le même environnement que pour le [banc de garde](../README.md), définir les chemins des deux Verilog et un dossier privé neuf. Aucune carte ni émission réseau.

```sh
set -euo pipefail
umask 077
ulimit -c 0
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
D=docs/reports/s01-calendar-20270101/mixed
mkdir "$WORK"
bash "$D/build.sh" "$COMPACT" "$WORK/compact"
bash "$D/build.sh" "$SFD" "$WORK/sfd"
python3 "$D/run.py" "$WORK"
python3 "$D/check.py" "$WORK" | diff -u "$D/results.csv" -
```
