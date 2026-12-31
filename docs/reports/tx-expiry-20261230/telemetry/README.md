# Télémétrie en cas d’annulation

Le [générateur Tcl](../../../../tools/vivado/bringup_debug.tcl) compte le SFD lorsque le MAC lance le quartet D avec la sortie active. Le créneau interne d’une trame supprimée avance jusqu’à sa fin pour préserver le calendrier. Compter son seul signal de lancement ajoutait une émission fictive. La mesure de latence attend déjà la confirmation de succès.

Le [banc](check.py) appelle le générateur réel sous [tclsh](instrument.tcl) et arrête le script à la lecture des sources, avant la synthèse. Il compile les deux modes `--load-test` et `--sfd-latency` avec Icarus. Le second fournit à la fois les événements de charge et les échantillons de latence. L’oracle lit les broches MII simulées et vérifie la catégorie et la valeur de chaque échantillon à partir du cookie confirmé.

| [Cas](events.csv) | Quartets de la réponse ciblée | SFD vus aux broches | SFD comptés | Latences NTP |
|---|---:|---:|---:|---:|
| Horloges continues | 284 | 3 | 3 | 2 |
| Arrêt à la position 0 | 0 | 2 | 2 | 1 |
| Arrêt à la position 19 | 15 | 2 | 2 | 1 |
| Arrêt à la position 21 | 17 | 3 | 3 | 1 |
| Arrêt à la position 22 | 284 | 3 | 3 | 2 |
| Témoin sans qualification de la sortie, position 0 | 0 | 2 | 3 | 1 |

La suspension dure 100 µs. Les SFD incluent l’ARP de démarrage et la sonde IPv4 en clair. La cible est une réponse IPv6 signée. À la position 21, le SFD de la cible est visible avant la coupure. Seule la sonde reçoit une confirmation NTP. Le nombre de SFD peut donc dépasser le nombre de trames complètes, même après correction.

Les [positions](../stall/README.md) sont comptées depuis le premier front descendant TX après validation. Les ports 20001 et 20002 sélectionnent les deux sondes. Le format UART est inchangé. Le banc ne communique avec aucun port série.

La commande utilise le profil compact du [rejeu général](../README.md) et un dossier de travail neuf, depuis la racine du dépôt.

```sh
python3 -B "$d/telemetry/check.py" "$work/profiles/rtl" "$work/tap" | diff -u "$d/telemetry/events.csv" -
```
