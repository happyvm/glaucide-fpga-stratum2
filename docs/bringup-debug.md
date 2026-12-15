# Diagnostic USB-série sur Arty A7-100T

Cette variante du cœur 100/50/25 MHz ajoute une sortie de diagnostic sur le
pont USB-série de la carte. Le lien du PHY intégré se teste à 100 Mbit/s.

## Construire et charger

Depuis la racine du dépôt, avec Vivado dans le PATH.

```sh
cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 --split-clocks out/bringup-rtl
vivado -mode batch -source tools/vivado/bringup_debug.tcl -tclargs out/bringup-rtl out/vivado_bringup_uart
```

Le script génère `arty_ntp_debug.bit` après validation du setup et du hold,
avec 50 ps d'incertitude de hold sur les trois horloges internes. Le rapport
est dans `reports/timing_hold50.rpt`.

Dans **Vivado Hardware Manager**, utilisez **Open Target → Auto Connect**,
puis **Program Device** avec `arty_ntp_debug.bit`. Ouvrez ensuite le port
COM du pont FTDI à **115200 bauds, 8N1, sans contrôle de flux**. La carte
émet une ligne par seconde, même en l'absence de trafic Ethernet.
Le signal FPGA TX est câblé sur D10. [Contraintes de référence Digilent](https://github.com/Digilent/digilent-xdc/blob/master/Arty-A7-100-Master.xdc).

## Lire le diagnostic

```text
D 7 00000002 00000001 00000001 00000000 00000000 00000000 00000000 00000000 00000001 00000000
```

Le premier chiffre regroupe l'état PHY. Le bit 2 indique le lien, le bit 1
l'identifiant PHY reconnu et le bit 0 l'initialisation terminée. Les dix
compteurs hexadécimaux qui suivent sont cumulatifs depuis le dernier reset,
avec retour à zéro après `FFFFFFFF`.

| Champ | Mesure |
|---|---|
| 1 | Fins de trames livrées par RX au contrôle FCS |
| 2 | Fins de trames signalées en erreur à la sortie du contrôle FCS, y compris les erreurs propagées depuis MII |
| 3 | En-têtes ARP livrés au moteur ARP |
| 4–5 | En-têtes ICMPv4 et ICMPv6 livrés à leur moteur |
| 6–7 | En-têtes de requêtes NTP IPv4 et IPv6 livrés au serveur |
| 8 | En-têtes de réponses produits par le serveur NTP |
| 9 | Fins de trames remises au chemin TX par le réseau |
| 10 | Cycles réseau où le chemin TX a bloqué une donnée valide |

Un en-tête peut être livré avant le verdict de fin de trame. Le compteur TX
inclut tout le trafic remis au chemin d'émission interne, y compris les
trames de démarrage du client. Faites un relevé avant chaque essai et
confirmez la transmission sur le câble avec la capture de l'hôte.

Pour le premier essai, notez l'état PHY au démarrage puis après montée du
lien. Envoyez ensuite un ARP, un ping IPv4, un ping IPv6 et une requête NTP
sur chaque famille, en relevant les compteurs avant et après chaque cas.
Utilisez les adresses et les commandes de [la procédure de mise en service](bringup.md#4-vérifications-fonctionnelles-carte-artyboard-adresses-de-board).
