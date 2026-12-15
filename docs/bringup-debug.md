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
D 7 00000002 00000001 00000001 00000000 00000000 00000000 00000000 00000000 00000001 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000
```

Le premier chiffre regroupe l'état PHY. Le bit 2 indique le lien, le bit 1
l'identifiant PHY reconnu et le bit 0 l'initialisation terminée. Les seize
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
| 11–12 | Résolutions ARP du client NTP, trouvées et non trouvées |
| 13 | Requêtes NTP IPv4 remises au chemin d'émission |
| 14 | En-têtes de réponses NTP IPv4 remis au client |
| 15 | Échantillons NTP validés et remis au filtre |
| 16 | Interrogations signalées manquées par le client |

Le dernier champ décrit la discipline. Les bits 0 à 11 indiquent la dernière
dispersion d'un pair valide publiée par le filtre, en unités de 1/256 s.
Les bits suivants mémorisent les événements depuis le reset.

| Bit | Observation |
|---|---|
| 12–15 | Publication du filtre, pair valide, changement de son horodatage après la première publication valide, dispersion publiée sous 1,5 s |
| 16–18 | Sélection valide, sélection valide livrée au servo, commande de saut émise par le servo |
| 19–20 | État courant de synchronisation du servo et du serveur à 25 MHz |
| 21–23 | État courant du servo |
| 31 | Saut appliqué par l'horloge à 100 MHz |

Un en-tête peut être livré avant le verdict de fin de trame. Le compteur TX
inclut tout le trafic remis au chemin d'émission interne, y compris les
trames de démarrage du client. Faites un relevé avant chaque essai et
confirmez la transmission sur le câble avec la capture de l'hôte.

Pour le premier essai, notez l'état PHY au démarrage puis après montée du
lien. Envoyez ensuite un ARP, un ping IPv4, un ping IPv6 et une requête NTP
sur chaque famille, en relevant les compteurs avant et après chaque cas.
Utilisez les adresses et les commandes de [la procédure de mise en service](bringup.md#4-vérifications-fonctionnelles-carte-artyboard-adresses-de-board).

## Vérifier le stratum 2 avec un amont fixe

Le bitstream interroge déjà `192.0.2.1` en IPv4. Sur le lien Ethernet
isolé, donnez cette adresse à l'hôte Linux qui sert d'amont, puis lancez
Chrony à partir de la racine du dépôt. Remplacez `eth0` par l'interface
de banc.

```sh
sudo ip addr add 192.0.2.1/24 dev eth0
sudo chronyd -n -x -f tools/chrony/bringup-stratum1.conf
```

Le profil répond à la carte `192.0.2.10` avec l'heure locale de l'hôte
annoncée en stratum 1. L'option `-x` désactive le réglage de l'horloge de
l'hôte. Ce montage vérifie le protocole et la discipline sur le banc.
Pour mesurer la précision UTC, il faut un amont de référence. [Documentation Chrony](https://chrony-project.org/doc/latest/chrony.conf.html#local)

Démarrez l'amont avant de programmer ou redémarrer la carte. Observez les
échanges avec `sudo tcpdump -ni eth0 -vv 'arp or udp port 123'`. Après la
salve initiale et la discipline, une requête `ntpdate -qu 192.0.2.10` doit
recevoir une réponse avec stratum 2, LI 0 et RefID `192.0.2.1`.

## Utiliser le serveur stratum 1 public d'ACOnet

L'option `--aconet-upstream` compile un seul amont IPv4, `193.171.23.163`
(`ts1.aco.net`), le serveur public GPS/Galileo d'ACOnet. C'est l'adresse
résolue lors de la préparation de cet essai. Elle est intégrée au bitstream
et utilisée directement, sans résolution DNS sur la carte.
[Service NTP public d'ACOnet](https://www.aco.net/en/services/timeserver/)

```sh
cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 --split-clocks --aconet-upstream out/aconet_rtl
vivado -mode batch -source tools/vivado/bringup_debug.tcl -tclargs out/aconet_rtl out/vivado_bringup_aconet
```

Ce profil fixe l'adresse de l'Arty à `192.168.0.250/24` et la passerelle
à `192.168.0.1`, sur le même LAN que le PC. Vérifiez que l'adresse de la
carte reste libre dans le plan DHCP du routeur si vous gardez ce profil.
La capture réseau doit montrer un ARP pour la passerelle et des requêtes
NTP adressées à `193.171.23.163` sur UDP 123. Interrogez la carte avec
`ntpdate -qu 192.168.0.250`. Après synchronisation, le résultat attendu
est stratum 2, LI 0 et RefID `193.171.23.163`.

## Identifier un stratum 16 après acquisition

Sur l'Arty du banc ACOnet, les compteurs série ont confirmé douze réponses
acceptées sans timeout après résolution de la passerelle. L'heure de
transmission de la carte est passée du compteur de démarrage à l'heure
civile, alors même que la carte continuait d'annoncer le stratum 16.

Le filtre ne recevait aucun signal de saut de l'horloge. Une reproduction
avec l'époque réelle du banc montre qu'après le premier saut depuis un
compteur proche de zéro, le test modulo 64 bits considère les nouveaux
horodatages comme antérieurs à l'ancienne époque. Le filtre continue de
publier le résultat d'avant le saut, même après remplacement des huit
échantillons. Pour la sélection, la contribution de l'âge de cet ancien
résultat atteint alors environ 3,93 s, au-dessus du seuil de 1,5 s à elle
seule. Le diagnostic distingue cette situation d'une absence de réponse
NTP ou d'une commande de saut jamais appliquée.

Avec la correction, le chemin 100/50/25 MHz transporte l'époque avec
l'heure locale. Après un saut, le filtre ouvre une nouvelle fenêtre et
les sélections issues de l'ancienne époque ne disciplinent plus l'horloge.
Le filtre actualise aussi la dispersion quand de nouveaux échantillons
arrivent et que le meilleur délai reste le même. Avec un poll de 64 s, le
remplissage de la fenêtre après le saut peut prendre plusieurs minutes.
La suite normale vérifie ces deux régressions et le retour en stratum 2.

```sh
cargo test --release -p ntp_fpga --test clock_filter
cargo test --release -p ntp_fpga --test top_split32 cold_aconet_upstream_through_gateway_recovers_to_stratum_2_after_step
```

Une seconde reproduction concerne l'attente avant le saut. Si le premier
aller-retour est le plus court, la version actuelle conserve aussi sa
dispersion initiale de 7,9375 s jusqu'à ce qu'une mesure de délai
inférieur soit retenue ou que ce premier échantillon quitte la fenêtre.
Le seuil d'éligibilité de la sélection est à 1,5 s.

Le correctif doit séparer les échantillons des deux époques au moment où
le saut est appliqué à 100 MHz. Il faut vider l'historique du filtre et
écarter les mesures et sélections encore en file qui portent l'ancienne
époque. Le servo doit conserver la correction déjà appliquée et reprendre
sur les mesures acquises après le saut.
