# Retrait des anciens chemins réseau 8 bits

Le générateur `top_gen` conserve trois constructions du cœur NTP, toutes
avec un réseau natif 32 bits :

- serveur autonome, utilisé aussi avec une source de synchronisation
  injectée dans les bancs de sécurité et les ponts Chrony et ntpperf ;
- client/serveur à une horloge système (`--with-client`) ;
- client/serveur à horloges séparées (`--with-client --native32 --split-clocks`),
  le profil de production de l'Arty.

Les options intermédiaires `--transport32` et `--udp32` sont supprimées
et provoquent une erreur explicite. L'ancien cœur client octet
`ArtyCoreClient`, ses adaptateurs UDP et le transport hybride ne sont
plus utilisables par le générateur. Les petits blocs de métadonnées UDP
restent dans `udp_meta32`, et les sources d'horloge communes dans
`top_client.rs`.

Les trois suites top-level qui réutilisaient exactement les mêmes
scénarios que `top_native32` ont été retirées, ainsi que six points
d'entrée redondants pour Ethernet, IP et UDP. Les définitions de
scénarios partagés sont conservées. Les suites `rx_transport32` et
`tx_transport32` testent directement le transport natif à travers leur
adaptateur de test octet/mot.

Le serveur autonome utilise désormais les moteurs 32 bits et le
validateur d'extensions NTP. Le test d'amplification exerce des
extensions valides jusqu'à la MTU et exige le silence
pour les longueurs invalides. La calibration du T3 autonome utilise
le même ajustement de latence de 10 ns que le cœur natif mono-horloge.

## Références encore présentes

Les anciennes unités indépendantes de protocole (`arp`, `icmp_echo`,
`icmpv6`, `eth_rx`, `eth_tx`, `ipv4_rx`, `ipv4_tx`, `ipv6_rx`, `ipv6_tx`,
`udp4_rx`, `udp4_tx`, `udp6_rx`, `udp6_tx`, `ntp_client`, `ntp_server`,
`ntp_demux`, arbitres, CRC et transport) gardent des dépendances de
vérification : génération unitaire `gen_all`, génération des preuves
`formal_gen`, contrats formels ou anciens bancs de référence.
Leur retrait complet demande de convertir ces contrats/bancs à
l'interface 32 bits et de préserver les cas de régression propres à
ces unités. Les types de métadonnées et fonctions partagées doivent
également être conservés. Le MII nécessite toujours des conversions
en entrée et en sortie.

## Identité du profil de production

La régénération du profil français avec 1 024 clés de test a produit
100 modules, 22 796 lignes. Le fichier `arty_top.v` est strictement
identique au fichier généré et routé de la qualification
[native-control32](../native-control32-20261219/README.md).
SHA-256 : `4ea346426b5cde672899e2ce44f16b8a865f002178c3333d7b477cc50e3278d3`.
Le wrapper, le reset et la liste des fichiers sont aussi identiques.

## Régressions

- Compilation `cargo check -p ntp_fpga --all-targets` réussie avant les
  derniers ajustements ; compilation optimisée des bancs modifiés réussie.
- 69 tests Rust ciblés (serveur autonome, transport RX/TX, amplification,
  client sécurité et robustesse réseau) réussissent après les corrections.
- 63 tests du cœur natif mono-horloge réussissent.
- [Rejeu Verilog strict](replay.csv) : quatre scénarios, onze bancs réussis,
  notamment le débordement RX, la cadence TX et huit phases de timestamp.
- `--with-client` et `--with-client --native32` produisent le même Verilog.
  Le profil serveur autonome génère 69 modules ; les anciens paramètres
  intermédiaires sont rejetés.
- Suite finale des variantes natives : 300 tests réussis, comprenant
  63 tests mono-horloge, 148 tests à horloges séparées et 89 tests
  Ethernet/IPv4/IPv6/UDP. Avec les 69 régressions ciblées, cela donne
  369 tests distincts réussis, zéro échec restant.

Le profil de production est identique bit pour bit au Verilog déjà
routé. Il conserve donc le résultat Vivado 100/50/25 MHz avec son
budget de hold de 50 ps ; aucun nouveau placement-routage ni chargement
sur la carte n'a été nécessaire pour cette révision.
