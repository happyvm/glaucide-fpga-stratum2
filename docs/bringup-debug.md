# Diagnostic USB-série sur Arty A7-100T

Cette variante du cœur 100/50/25 MHz ajoute une sortie de diagnostic sur le
pont USB-série de la carte. Le lien du PHY intégré se teste à 100 Mbit/s.

Le [diagnostic SFD](reports/sfd-latency-20261219/README.md) utilise des rapports de 77 mots.
Les ports de sonde 20000 à 20255 sélectionnent les réponses classiques mesurées.
Séparer les sessions à chaque reset et écarter toute ligne incomplète. Les
[limites de l’exporteur et du décodage](reports/rust-review-20261222/third-pass.md)
peuvent fausser les indications de synchronisation et de perte.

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

Le profil normal transmet 16 compteurs et un mot d’état après le chiffre
PHY. Le profil `--load-test` transmet 32 compteurs et 27 mots d’état.
L’UART enregistre les mots d’état dans le registre d’émission un cycle
avant la capture des compteurs. Une ligne en cours reste figée même si
les entrées changent. Si une échéance survient pendant l’émission, elle
est ignorée et les compteurs continuent de progresser. Le test
`python3 -m unittest discover tools/ntpperf` vérifie le flux série avec
Icarus, y compris un reset en pleine ligne.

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
| 16–18 | Sélection valide, sélection valide livrée au servo, commande de saut en sortie de `LeapApply` (servo ou seconde intercalaire) |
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

## Quatre sources françaises de stratum 1

L'option `--fr-upstream` sélectionne le profil `BoardFrance` pour l'Arty du
banc. La carte conserve `192.168.0.250/24` et la passerelle `192.168.0.1`.
Les quatre adresses IPv4 sont câblées à la synthèse dans
[`rtl/src/config.rs`](../rtl/src/config.rs). Le FPGA ne résout aucun nom DNS.

| Serveur | IPv4 câblée | RefID reçu | Réseau |
|---|---|---|---|
| `ntp-0-hq.rdem-systems.com` | `82.65.124.136` | GNSS | AS12322 |
| `ntp.maison.bitschine.fr` | `176.137.36.37` | GPS | AS5410 |
| `time1.fwwhub.fr` | `109.190.177.203` | PPS | AS35540 |
| `time.kuro-home.net` | `82.64.171.216` | GPS | AS12322 |

Le 15 décembre 2026, les quatre serveurs du
[relevé français](https://ntp.rdem-systems.com/serveur-ntp-france.php)
ont répondu au PC du banc en stratum 1 avec LI 0. Une panne du réseau
AS12322 peut affecter deux sources à la fois. Ce profil est destiné au
prototype individuel. Revérifier les enregistrements DNS et les conditions
d'accès avant réutilisation. Si une adresse change, il faut régénérer le
bitstream.

Le client échelonne les départs de 250 ms par source. Tant que le lien
est indisponible, il autorise au plus sept tentatives rapprochées de
résolution du prochain saut, toutes les deux secondes, puis revient à
l’intervalle normal de 64 secondes. Une tentative comporte au plus huit
recherches ARP ou ND. La première émission NTP ouvre la salve initiale
de quatre requêtes espacées de deux secondes.

Le premier saut d’horloge invalide les demandes en vol et remet les
temporisateurs à l’heure. Les sources déjà interrogées attendent deux
secondes plus leur décalage de départ avant la seconde salve de quatre
requêtes. Celle-ci remplit la nouvelle fenêtre du filtre. Les sauts
suivants ne relancent plus de salve. Un KoD `RATE` fait passer la période
nominale de ce profil de 64 à 128 secondes au premier recul, puis au plus
à 1 024 secondes. Les associations de même famille et de même adresse
se partagent cette cadence, même sur des ports locaux distincts.
`DENY` et `RSTR` retirent ces associations. Les autres codes de strate zéro,
dont `INIT` et `STEP`, laissent le sondage ouvert jusqu’à une réponse valide
ou à son échéance.

Les échanges amont utilisent NTP sans authentification. L'option de clés
ci-dessous active le service mixte pour les clients du FPGA.
Voir le [format des clés](server-cmac.md).

```sh
cargo run --release -p ntp_fpga --bin top_gen -- out/fr4/rtl \
  --with-client --native32 --split-clocks --fr-upstream \
  --cmac-server-keys=/chemin/prive/client.keys
vivado -mode batch -source tools/vivado/bringup_debug.tcl -tclargs out/fr4/rtl out/vivado_fr4_load --load-test
```

Au démarrage, trois sources sur quatre doivent concorder. Après la première
sélection, la majorité se calcule sur les sources encore éligibles.
Une fois l'horloge synchronisée, `ntpdate -qu 192.168.0.250` doit indiquer
stratum 2 et LI 0, avec l'IPv4 du serveur retenu comme RefID.
Les simulations couvrent les quatre sources actives avec le serveur mixte,
une source muette, une avance erronée de 30 secondes et un démarrage avec
deux sources sur quatre. Elles utilisent des serveurs simulés derrière
une passerelle MII. Un essai retarde les réponses ARP de sept secondes
et vérifie que le serveur passe en stratum 2 en moins de 30 secondes
simulées. Cette borne suppose des amonts disponibles et concordants.

```sh
cargo test --release -p ntp_fpga --test top_split32 cold_france
```

### Mesure du démarrage sur Arty A7-100T

Le 15 décembre 2026, sur le même LAN et avec les mêmes quatre amonts,
le temps d’acquisition mesuré par UART est passé de 455 à 24 secondes.
La capture série à 1 Hz date le premier relevé qui signale chaque événement.
L’origine des temps est estimée à partir des réponses NTP du compteur
de démarrage. Chaque colonne décrit un démarrage avec trafic client
précoce. Ces valeurs dépendent du lien et des réponses des amonts.

| Événement | Avant (`9248664`) | Après |
|---|---:|---:|
| Premiers sondages amont observés par UART | 71 s | 9 s |
| Saut appliqué à 100 MHz | 263 s | 15 s |
| Synchronisation du serveur à 25 MHz | 455 s | 24 s |
| Essais `xleave` après acquisition, clair et clés 1 et 1 024 sur les deux familles | 0/6 | 6/6 |

Lors de l’essai corrigé, 21 requêtes ont obtenu une réponse avant le saut.
Le premier paquet en stratum 2, LI 0 est arrivé à 23,1 secondes. Les 31
premières mesures amont avaient été acceptées au relevé de synchronisation.
Sur 315 secondes, les 47 sondages amont ont fourni 47 mesures. Le RefID
est passé de `109.190.177.203` à `82.65.124.136` sans perte de synchronisation
observée. Aucun défaut FCS ni manque de données MII en émission n’a été relevé.

Les 1 024 clés ont chacune fourni une réponse de stratum 2 correctement
authentifiée en IPv4 et en IPv6. Ce parcours séquentiel contrôle la table de
clés. Les quatre tags altérés ont été rejetés. Une rafale de 16 demandes
par famille a produit sept KoD `RATE` en IPv4 et huit en IPv6. La requête
signée suivante a obtenu le stratum 2 après une seconde d’attente.

Le compteur `xleave` a enregistré 50 succès sur 50 demandes valides, dont
les six essais du tableau, 40 mesures et quatre contrôles après changement
d’amont. Les 50 retours au mode classique correspondent aux 44 demandes
avec cookie d’acquisition et aux six réutilisations de cookie consommé.

| Durée médiane entre SFD RX et TX sur MII à 100 Mbit/s | Clair | AES-CMAC |
|---|---:|---:|
| IPv4, dix paires | 10,105 µs | 16,735 µs |
| IPv6, dix paires | 11,805 µs | 18,430 µs |

Ces durées mesurent le traitement sur la carte à faible charge. Voir les
[marges après routage](timing.md) pour le même profil.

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
arrivent et que le meilleur délai reste le même. La seconde salve évite
d’attendre plusieurs minutes pour remplir la fenêtre après le premier
saut. La suite normale vérifie ces régressions et le retour en stratum 2.

```sh
cargo test --release -p ntp_fpga --test clock_filter
cargo test --release -p ntp_fpga --test top_split32 cold_aconet_upstream_through_gateway_recovers_to_stratum_2_after_step
```

## Banc de charge IPv4 à 16 384 clients

Le bitstream `arty_ntp_load.bit` ci-dessous utilise les quatre sources françaises.
L'Arty conserve `192.168.0.250/24`, le limiteur et ses réponses `RATE`. Les
réponses IPv4 du serveur reprennent la MAC source de la requête comme
MAC de destination. Les IP synthétiques peuvent donc être hors du
sous-réseau de la carte. Le générateur reçoit les réponses directement
sur son interface Ethernet.

```sh
cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 --split-clocks --fr-upstream out/load16k_rtl
vivado -mode batch -source tools/vivado/bringup_debug.tcl -tclargs out/load16k_rtl out/vivado_load16k --load-test
```

Branchez un générateur Ethernet natif sur le même segment que la carte.
Utilisez une plage privée réservée à l'essai, par exemple `10.77.0.0/18`
si elle est libre. Les trames vont en unicast directement à l'Arty.
Avec la version native de ntpperf liée à libpcap, sur l'interface
physique du générateur, un premier palier se lance ainsi.

```sh
sudo ./ntpperf -B -i eth0 -m 02:4e:54:50:00:01 -d 192.168.0.250 -s 10.77.0.0/18 -r 10000 -t 10
```

Dans cette version de ntpperf, le nombre de clients vaut le débit demandé
divisé par dix, avec un plafond de 16 384. À `-r 163840`, on atteint les
16 384 clients mais on dépasse la capacité du lien de l'Arty. Une
requête NTP IPv4 minimale de 48 octets occupe 114 octets sur le fil avec
les en-têtes Ethernet, le FCS, le préambule et l'intervalle entre trames.
Le plafond est donc d'environ 109 600 requêtes/s à 100 Mbit/s. Pour
tester les 16 384 IP sous ce plafond, utilisez un générateur qui règle
indépendamment le nombre de sources et le débit, par exemple 10 000
requêtes/s réparties sur les 16 384 IP.

Le limiteur utilise 4 096 cases de hachage. Plusieurs IP peuvent partager
une case et recevoir des `RATE` même si chacune émet à un rythme modéré.
Le profil conserve ce comportement pour le mesurer sur le banc.

Sur le [candidat avec expiration TX](reports/tx-expiry-20261230/telemetry/README.md), le compteur 18 suit le lancement effectif du quartet `0xD` aux broches. Une coupure avant ce front laisse le compteur inchangé. Une coupure juste après peut produire un SFD sans trame complète. Le compteur 19 reste réservé aux sous-alimentations. Les champs 20 à 22 comptent les réponses au serveur, avant le magasin TX. Seuls les succès contribuent aux mesures de latence SFD des ports de sonde. Le format UART est inchangé.

Le bitstream de charge ajoute dix compteurs après les seize compteurs
historiques. Les six premiers sont communs avec la version antérieure.

| Champ | Mesure |
|---|---|
| 17 | Débuts de trames détectés côté MII RX |
| 18 | Débuts de trames émis côté MII TX |
| 19 | Sous-alimentations du MII TX |
| 20 | Réponses NTP avec heure synchronisée (stratum 1 à 15) |
| 21 | Réponses `RATE` |
| 22 | Réponses NTP non synchronisées (stratum 16) |
| 23 | Réponses entrelacées décidées avec un SFD TX confirmé |
| 24 | Tentatives entrelacées revenues au mode classique |
| 25 | Évictions d’une ancienne entrée par un autre échange confirmé |
| 26 | Tentatives revenues au mode classique avec un cookie correspondant âgé d’au moins 2 048 s |

Une tentative est une requête NTPv4 admise par le serveur avec des champs
Origin et Receive non nuls, et un Receive différent du Transmit. Le compteur
26 est inclus dans le 24. Les compteurs de décision du serveur peuvent
précéder les compteurs d’émission MII.

Le reste du relevé de charge contient 17 mots de mesures, puis le mot de
discipline historique. À 115 200 bauds, les 400 octets par seconde occupent
environ 35 ms de liaison série. Le profil de débogage sans `--load-test`
garde son format initial. Le décodeur reconnaît aussi les anciens relevés
de charge à 22 compteurs.

Enregistrez le port série à 115200 bauds, 8N1, par exemple dans
`uart.log`. Le premier relevé sert de référence pour calculer les
écarts. Enregistrez une capture séparée après chaque redémarrage.

```sh
python3 tools/ntpperf/uart_load.py uart.log > counters.csv
python3 tools/ntpperf/uart_load.py --summary uart.log > jitter.csv
NTP_LOAD_CLIENTS=16384 cargo test --release -p ntp_fpga --test top_split32 split_clock_preserves_distinct_off_subnet_ipv4_load_clients
```

### Mesurer le décalage et la gigue

Les trois points de mesure capturent les transactions acceptées à 25 MHz.
Les durées sont des entiers NTP 32.32 sur deux mots, poids fort en premier.
Seuls les décalages sont signés. Les valeurs du CSV sont en nanosecondes.

| Mots UART | Étape | Mesures après le mot de contrôle |
|---|---|---|
| 27–31 | `raw` | Décalage et délai aller-retour calculés par le client |
| 32–38 | `filtered` | Décalage, délai et gigue du pair après le filtre |
| 39–43 | `servo` | Décalage et gigue de la sélection remise au servo |
| 44 | État | Mot de discipline historique |

Le mot de contrôle de chaque étape contient le bit d’époque en bit 31,
la validité en bit 30, le numéro du pair en bits 29–28 et un compteur
sur 28 bits. Les colonnes `*_new` indiquent le nombre de transactions
depuis la ligne précédente. Si cette valeur dépasse un, seule la dernière
mesure est disponible. Les mesures invalides et celles qui n’ont pas changé
de numéro de séquence sont laissées vides.

Pour comparer deux paliers, enregistrer séparément une période calme et
une période chargée, une fois le serveur synchronisé. Attendre plusieurs
sondages amont par palier. Le résumé regroupe les observations par étape,
pair et bit d’époque. Il donne la médiane signée et les percentiles 95 et 99
de la valeur absolue. Un saut d’horloge change le bit d’époque. Découper
la capture avant un deuxième saut pour ne pas regrouper deux périodes.
Les trois étapes peuvent se mettre à jour à des instants différents.
Les mesures du servo décrivent sa consigne. Il faut une référence externe
pour mesurer l’erreur absolue de l’horloge physique.

Le test suivant utilise Icarus Verilog si disponible pour vérifier les
octets émis, les compteurs, les signes et les conversions du CSV.

```sh
python3 -m unittest discover tools/ntpperf -v
```

Sur un palier, comparez le nombre de trames envoyées par le générateur
aux débuts MII RX, puis aux fins RX et aux requêtes remises au serveur.
Comparez les réponses NTP utiles, `RATE` et stratum 16 aux trames remises
au TX et à celles capturées en retour. Les compteurs MII englobent les
autres protocoles, y compris les échanges avec les serveurs amont. Pour attribuer une
perte à un étage précis, relevez les compteurs avant le palier puis
après le drainage des files et filtrez la capture sur les requêtes du banc.

## Chrony local comme amont AES-CMAC

L'option `--cmac-upstream` sélectionne le client 32 bits authentifié sur
le cœur 100/50/25 MHz. La carte utilise `192.168.0.250` et interroge
l'amont IPv4 indiqué par `GLAUCIDE_CMAC_PEER4` (huit chiffres
hexadécimaux en ordre réseau, `c0a80020` pour `192.168.0.32`).
Pour ajouter un amont IPv6 qui partage la clé du profil, renseigner
`GLAUCIDE_CMAC_PEER6` avec 32 chiffres hexadécimaux en ordre réseau.
Le client émet une requête de 68 octets. En réception, il vérifie
l'en-tête de 48 octets et les extensions éventuelles avec l'identifiant
de clé de 4 octets et le tag de 16 octets qui terminent le datagramme.
Une mesure ou un KoD exige une authentification valide.

Générez une clé AES-128 propre au banc et stockez-la dans un fichier
privé. Le RTL généré et le bitstream contiennent cette clé.

```sh
umask 077
openssl rand -hex 16 > /chemin/prive/glaucide-cmac.hex
export GLAUCIDE_CMAC_KEY="$(cat /chemin/prive/glaucide-cmac.hex)"
export GLAUCIDE_CMAC_ID=0000001e
export GLAUCIDE_CMAC_PEER4=c0a80020
cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 --split-clocks --cmac-upstream out/cmac_rtl
unset GLAUCIDE_CMAC_KEY
vivado -mode batch -source tools/vivado/bringup_debug.tcl -tclargs out/cmac_rtl out/vivado_cmac
```

Le profil accepte aussi une configuration distincte pour chaque association.
Les slots 0 et 1 correspondent à `GLAUCIDE_CMAC_PEER4` et
`GLAUCIDE_CMAC_PEER6`. Les slots 2 et 3 sont ajoutés avec
`GLAUCIDE_UPSTREAM_ADDR2` et `GLAUCIDE_UPSTREAM_ADDR3` (8 chiffres
hexadécimaux pour IPv4, 32 pour IPv6). Pour chaque slot `n`, définir
`GLAUCIDE_CMAC_ID_n` et `GLAUCIDE_CMAC_KEY_n` pour provisionner une
clé indépendante. Un identifiant `00000000` et une clé nulle sélectionnent
le mode classique. Les deux premiers slots héritent des paramètres
historiques `GLAUCIDE_CMAC_ID` et `GLAUCIDE_CMAC_KEY` s’ils sont
omis. Les slots supplémentaires démarrent en mode classique.

Pour tester le client entrelacé, définir `GLAUCIDE_UPSTREAM_XLEAVE=1`
avant la compilation de ce profil. Pour le désactiver, supprimer la variable de
l’environnement et recompiler. Même `0` ou une valeur vide l’activent sur
`73712ac`. Le client démarre en classique,
puis propose l’entrelacement avec le cookie de la dernière réponse valide.
Il accepte une réponse classique si l’amont a perdu ce cookie. Après deux
tentatives entrelacées sans réponse exploitable, il repart en classique.
En entrelacé, le calcul associe le T3 fourni par l’amont aux T1, T2 et T4
de l’échange précédent. Le SFD TX confirmé reste la source de T1.
[RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

Le fichier de clés Chrony contient une ligne `30 AES128 HEX:<clé>` avec
la même clé et un identifiant décimal égal à celui compilé dans le FPGA.
Sur un serveur de banc, la directive `local stratum 1` permet de vérifier
le protocole avec l'horloge de l'hôte. Démarrez Chrony avec `-x` pour
préserver le réglage de cette horloge. Après acquisition, la carte répond
sur UDP 123 en stratum 2 et les compteurs UART permettent de suivre les
réponses amont et les échantillons acceptés.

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


## Diagnostic par association et export Prometheus

Le profil `--load-test` émet désormais 59 mots hexadécimaux par ligne
UART à 115 200 bauds, une fois par seconde. Le décodeur
`tools/ntpperf/uart_load.py` accepte les captures historiques de 23 et 44
mots ainsi que le nouveau format. Les six compteurs supplémentaires
sont insérés après les compteurs xleave.

| Compteur | Événement |
|---|---|
| `upstream_rx_reject` | Réponse rejetée au décodage (format, source, longueur ou intégrité du datagramme). |
| `upstream_cmac_reject` | Échec de la comparaison du tag AES-CMAC après calcul. |
| `upstream_candidate_reject` | Réponse écartée au contrôle du sondage (origine, mode, version, époque, horodatages) ou KoD passif, dont `INIT`, `STEP` et les codes inconnus. |
| `upstream_stamp_reject` | Confirmation du SFD TX manquante après le délai d’attente. |
| `upstream_late_reject` | Réponse reçue après la limite temporelle du sondage. |
| `upstream_unusable` | Réponse corrélée à temps avec une strate ou un LI inutilisable, dont les KoD `RATE`, `DENY` et `RSTR` acceptés. |

Cette lecture des [signaux UART](../tools/vivado/bringup_debug.tcl#L206) concerne les
images générées avec la [politique du lot 20](reports/kod-policy-20261230/README.md).
Au lot 19, seuls les KoD commençant par `X` étaient ignorés par principe.
Un KoD passif qui atteint le contrôle de candidature incrémente
`upstream_candidate_reject` sans compter une perte. Un CMAC incorrect
arrête le traitement avant ce contrôle. Un seul `DENY` accepté peut
retirer plusieurs associations et produire plusieurs notifications de perte.
Les compteurs de réponses ne donnent donc pas le nombre de sondages perdus.

Les neuf mots d’état supplémentaires sont placés après les trois
enregistrements de mesure et avant les drapeaux de discipline.
Chaque pair possède un mot contenant l’époque (bit 19), la validité
(bit 18), le reach (bits 17–10), la strate (bits 9–2) et le LI (bits 1–0),
puis un mot d’âge en secondes. L’âge est mesuré depuis la dernière
transaction de mesure acceptée, avec une résolution d’une seconde.
La valeur `ffffffff` indique l’absence de mesure. Le neuvième mot
indique le pair sélectionné (bits 1–0), sa validité (bit 2) et son époque
(bit 3). Le monitor invalide cet état au changement d’époque.

Le collecteur HTTP peut être exécuté sur le PC relié à l’UART avec
Python et pyserial. Le port série ne peut être ouvert que par un lecteur
à la fois.

```sh
python tools/ntpperf/uart_exporter.py --port COM4 --listen 9812
```

Le collecteur expose `/metrics` sur 127.0.0.1:9812 par défaut. Pour
le serveur Prometheus de lab1, utiliser `--bind` avec l’adresse
du PC accessible depuis lab1. Exemple de configuration Prometheus :

```yaml
scrape_configs:
  - job_name: glaucide
    scrape_interval: 1s
    static_configs:
      - targets: ["192.168.0.32:9812"]
```

Les métriques `glaucide_peer_reach`, `glaucide_peer_age_seconds`,
`glaucide_peer_valid`, `glaucide_selected_peer`, les compteurs de rejet,
les compteurs MII et les dernières mesures d’offset, de délai et de jitter
peuvent être corrélés avec les métriques Chrony. `glaucide_uart_up` tombe
à zéro si aucune capture valide n’a été reçue depuis cinq secondes.

Importer le tableau `tools/ntpperf/grafana-peer-diagnostics.json` dans
Grafana et choisir la source Prometheus qui collecte le FPGA. Les panneaux
présentent les quatre associations, la sélection, les rejets, le trafic,
les erreurs MII/FCS, l’offset, le délai et la gigue.
