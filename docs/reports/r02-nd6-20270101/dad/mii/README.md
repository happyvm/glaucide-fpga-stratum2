# R02 · Démarrage IPv6 avec DAD sur MII simulé

**Les 72 simulations du 1er janvier 2027 passent.** Sur les profils France compact et diagnostic SFD, le serveur attend la fin de la vérification d’unicité avant d’utiliser chaque adresse. Un doublon sur l’adresse de lien suspend les deux adresses. Un doublon sur la globale laisse le service de lien actif. Les 184 requêtes NTP IPv4 de contrôle reçoivent toutes leur réponse.

Le [relevé](results.csv) contient les mêmes 18 scénarios sur chaque top, avec deux positions de la dernière fenêtre simulée. Les adresses de lien (LL, `fe80::4e:54ff:fe50:1`) et globale (GUA, `2001:db8:0:1::50:1`) partagent le groupe `ff02::1:ff50:1`. Le DAD s’exécute d’abord sur LL, puis sur GUA. Le [banc antérieur](../../profile/dad/README.md) documente la réponse immédiate des deux adresses avant cette correction.

## Ce qui passe sur les broches simulées

- Les 112 sollicitations DAD (NS) sortent de `::`, avec la cible de 128 bits attendue, vers le groupe et sa MAC multicast. Le Hop Limit vaut 255. Le corps ICMPv6 mesure 24 octets, sans option SLLA.
- Avant affectation, NTP, l’écho et une NS de résolution ordinaire vers l’adresse provisoire restent sans réponse. Pendant le DAD de la globale, l’adresse de lien répond déjà à NTP, à l’écho et au DAD d’un tiers. Les 92 réponses NTP IPv6 se répartissent en 80 sur LL et 12 sur GUA.
- Chaque conflit est testé sur LL puis séparément sur GUA. Une NS de source nulle provenant d’un autre hôte, même avec la MAC locale, empêche l’affectation. Le profil suppose **l’absence de retour multicast local sur MII**. Il ne distingue pas un retour physique d’une NS concurrente de même MAC. Les annonces de voisin (NA) vers tous les nœuds, avec ou sans TLLA, et celles vers le groupe sollicité empêchent aussi l’affectation. Le cas `early` vérifie le conflit LL reçu avant le départ de la NS locale, pendant un arrêt de TX.
- Le scénario `ignore` conserve les deux services malgré une autre cible du même groupe, une NS de Hop Limit 254, une NS de source nulle avec SLLA et des NA multicast marquées sollicitées sur les deux groupes.

Le [pilote](run.py) compare les 1 532 entrées et les 644 sorties attendues par étape. Le [décodeur](traffic.py) vérifie le préambule, les FCS, les adresses et les sommes. Les réponses NTP reprennent le port et l’origine de la bonne requête, en alarme au démarrage (LI 3, strate 16). Les 644 sorties comprennent aussi 72 requêtes ARP, 92 réponses d’écho et 92 NA vers tous les nœuds. Les champs `active` et `conflict` utilisent le bit 0 pour LL et le bit 1 pour GUA. La date zéro marque l’absence de départ ou d’activation dans le relevé.

## Délai après le départ

Dans le cas `clear`, le signal de liaison devient actif à 377 990 ns après le reset accéléré. Le [banc](dad.sv) mesure le départ au front TX qui lance le quartet haut du SFD. Les valeurs sont en nanosecondes sur l’échelle du temporisateur DAD.

| Adresse | SFD de la NS | Retour synchronisé | Échéance | Service observé sur NET |
|---|---:|---:|---:|---:|
| LL | 379 662 | 379 750 | 1 342 557 030 | 1 342 557 050 |
| GUA | 1 342 558 662 | 1 342 558 750 | 2 684 736 030 | 2 684 736 050 |

L’échéance suit la confirmation de **67 108 864 cycles NET**, soit 1,34217728 s à 50 MHz. Le contrôle observe le nouveau statut au front NET suivant. Dans `pause`, TX reste arrêté pendant la montée de liaison puis encore 32,052 µs. Le compteur ne démarre pas pendant cet arrêt. Le SFD de la NS de lien passe à 442 902 ns.

Lorsque le traitement ICMPv6 est déjà en cours à l’échéance, le contrôleur attend sa conclusion. Les cas `edge_probe` et `edge_na` font commencer le préambule RX 6 733 ou 7 533 ns avant l’échéance selon la marge. Le report (`extra_net`) atteint respectivement 48 ou 8 cycles pour la NS et 80 ou 40 cycles pour la NA. Dans ces 16 simulations de frontière, le conflit empêche l’affectation.

## Accélération et rejeu

Le banc conserve les quatre amonts IPv4 et les paramètres des tops privés inchangés. Il pilote `mdio_i` pour les deux mots d’identification et le bit de liaison du BMSR. Il réduit à 100 cycles résiduels chacune des attentes PHY de reset, de post-reset et de première interrogation. Une fois la NS confirmée et les transferts terminés, il avance le compteur DAD d’un nombre pair de cycles jusqu’à 340 ou 380 cycles de l’échéance, à un cycle près. Le pilote contrôle les comptes, l’ordre des trames et la concordance des résultats entre les deux marges et les deux profils. Aucun signal d’affectation, de conflit ou de confirmation n’est forcé.

Les dates intègrent les cycles DAD avancés. Les autres compteurs, notamment l’horloge NTP et ceux des amonts IPv4, évoluent seulement sur les fronts réellement simulés. Ces essais couvrent un démarrage et une phase des horloges. Ils ne mesurent ni le temps de négociation physique ni la précision horaire. La carte et le réseau réel ne sont pas utilisés.

Depuis la racine du dépôt avec Python 3.10 ou plus récent et Verilator 5, renseigner `COMPACT` et `SFD` avec les deux chemins privés `arty_top.v` du candidat.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-nd6-20270101/dad/mii
WORK=$(mktemp -d "$PWD/out/dad-mii.XXXXXXXX")
python3 -B "$D/run.py" "$WORK" "$COMPACT" "$SFD" > "$WORK/results.csv"
diff -u "$D/results.csv" "$WORK/results.csv"
```
