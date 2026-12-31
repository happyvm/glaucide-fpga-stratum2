# État du projet

Serveur NTP **stratum 2, IPv4 + IPv6**, entièrement en logique, sur Arty A7-100T, écrit en TxHDL (Rust → Verilog).

## Second routage et contrôles du lot 26

Le [lot 26](reports/store-20261231/README.md) retrouve les mêmes 3 825 788 octets de configuration que le lot 25, avec 87,22 % des slices et des marges de +1,154 ns en setup et +16 ps en hold. Les [80 simulations MII à mémoire pleine](reports/store-20261231/wire.csv) contrôlent le contenu de chaque trame jusqu’au FCS. Le délai maximal de 424,920 µs du commit au SFD est propre au banc synthétique. La carte reste inchangée.

## Reprise TX et routage du lot 25

Le [lot 25](reports/retry-20261231/README.md) supprime en simulation la double sonde à la reprise TX. Le [routage local](reports/retry-20261231/metrics.csv) occupe 34 358 LUT, 41 765 FF, 13 824 slices (87,22 %), 54 BRAM et 5 DSP. WNS +1,154 ns et WHS +16 ps avec 50 ps d’incertitude de hold. Les quatre nouveaux avertissements de placement ont été examinés sur le DCP. Le bitstream est resté local. La dernière référence sur carte est `73712ac`.

## Qualification hors carte du lot 24

Le [lot 24](reports/offline-20261231/README.md) rapproche les 1 086 cas Rust du rejeu Verilog et vérifie la cadence après reprise. Le nouveau routage confirme 88,39 % des slices, WNS +951 ps et WHS +12 ps. La simulation reproduit deux sondes vers le même amont à 18,24 µs d’intervalle. Les deux variantes restent expérimentales. Le profil de production et la carte sont inchangés.

## Qualification locale du lot 23

Le [routage SFD du 31 décembre](reports/local-20261231/README.md) utilise 88,39 % des slices. Les deux modèles de délai passent. La simulation Rust respecte désormais le cycle de fin FCS et les accords simultanés du routeur. Les deux cas gigabit et le sondage concurrent en MII concordent avec le Verilog. La carte conserve `73712ac`.

## Qualification locale du lot 22

Le [31 décembre](reports/qualification-20261231/README.md), les cinq profils du lot 21 ont été régénérés à l’identique et leurs trois routages de référence vérifiés sur rapports. Les 233 tests Python et 32 scénarios ciblés de co-simulation passent, dont six avec comparaison transactionnelle et un test hôte. Un recul injecté de 312,32 µs permet de répéter T2 sur le MII simulé avec LI 3 et strate 16. Ce recul est inférieur au seuil minimal des commandes du servo. Les sauts accessibles au profil restent à qualifier. La carte et le profil LAN restent inchangés.

## Candidat routé du lot 21

Le [lot 21](reports/t3-path-20261231/README.md) anticipe la conversion de l’attente dans la prédiction de T3. Le bitstream SFD avec quatre amonts et 1 024 clés synthétiques passe à 100/50/25 MHz avec 50 ps d’incertitude de hold. **WNS +1,117 ns, WHS +17 ps**, TNS et THS nuls. Le candidat occupe 34 429 LUT, 41 793 FF, 13 899 slices (87,69 %), 54 BRAM et cinq DSP. À profil identique, la marge de setup gagne 1,010 ns et celle de hold 13 ps par rapport au [lot 20](reports/vivado-20261230/README.md). La variante de placement à 83,60 % des slices donne +1,241 ns et +11 ps. Seul le placement par défaut a produit un bitstream. Il n’a pas été chargé. Les [mesures sur carte](#dernières-images-qualifiées-sur-le-banc) restent celles du 19 décembre.

## Progression des lots

Le [lot local du 30 décembre](reports/roadmap-20261230/README.md) aligne le vote LI et les champs de la sélection, valide les options de génération et contrôle les destinations en simulation. Le [correctif T2/T3](reports/clock-step-20261230/README.md) transporte l’époque avec T2 et annule les réponses devenues incohérentes. Après le [double saut](reports/double-step-20261230/README.md), les [essais de quatre sauts](reports/four-step-20261230/README.md) confirment que les 96 demandes périmées sont écartées. Au 32 768ᵉ saut cumulé, le serveur cesse de produire de nouvelles réponses jusqu’au reset commun. Le routage SFD du quatrième lot à clés synthétiques a donné un WNS de +2,735 ns et un WHS de +8 ps.

Le [cinquième lot](reports/upstream-step-20261230/README.md) protège les mesures amont pendant les sauts, corrige le décompte de la dernière sonde et rafraîchit la gigue du filtre. Les 368 scénarios MII passent dans chacun des deux formats de métadonnées. Le [banc de reprise](reports/client-recovery-20261230/README.md) montre qu’après remplacement de la passerelle, les sondages conservent son ancienne adresse MAC en IPv4 et en IPv6. La dernière image documentée sur carte reste le diagnostic SFD `73712ac`.

Le [sixième lot](reports/cdc-20261230/README.md) sépare l’initialisation du PHY de la libération du cœur. L’ancien câblage échoue dans 112 des 128 essais après arrêt des horloges MII. Avec le nouveau contrôleur, les 128 essais passent. Le [routage SFD à clés synthétiques](reports/cdc-20261230/README.md#traversées-physiques) lève les deux alertes CDC-7 du premier essai et conserve un WNS de +2,311 ns et un WHS de +19 ps avec 50 ps d’incertitude de hold.

Le [septième lot](reports/refid-20261230/README.md) supprime les commandes de saut de ±1 s dues à une boucle de références entre amonts. Le filtre purge également les anciennes mesures des descendants. Les témoins indépendants commandent toujours un saut du signe attendu. Les résultats Vivado ci-dessus concernent le sixième lot.

Le [huitième lot](reports/neighbor-20261230/README.md) rétablit les mesures NTP via une nouvelle MAC de passerelle sans reset. Sur ce candidat, les [172 horodatages historiques](reports/xleave-20261230/README.md) correspondent au bon SFD dans les 83 essais de provenance. La confirmation est remise au réseau entre 190 et 198 ns avant la fin de la trame. La [preuve de continuité](reports/xleave-20261230/tail/scope.md) exclut une interruption après succès hors reset, avec des mots valides et une horloge TX active. Les 24 essais de reset, dont 16 interrompent le FCS, rejettent les 48 anciens cookies et confirment les 24 nouvelles paires.

Le [neuvième lot](reports/discipline-20261230/README.md) protège le servo et la livraison des pertes au filtre. Le [dixième lot](reports/tx-guard-20261230/README.md) protège les réponses avant une seconde intercalaire programmée. Sur les 92 scénarios TX, les 48 réponses décalées et les 16 confirmations ambiguës disparaissent. Les demandes dans les deux gardes de 15,625 ms par fin de mois restent sans réponse, y compris sans vote. La latence T3 sous contention ordinaire, les sauts imprévus et la qualification sur carte restent ouverts.

Le [onzième lot](reports/tx-latency-20261230/README.md) réserve le chemin TX pendant la préparation de la réponse et ajuste T3 à la file MII. Il corrige également la [dernière journée du calendrier déplié](reports/tx-latency-20261230/calendar/README.md). Les mesures sur carte restent celles des images de décembre déjà qualifiées.

## Ce qui existe

À la révision `73712ac`, [top_gen](../rtl/src/bin/top_gen.rs#L170) produit 69 modules pour le serveur seul, 81 avec le client mono-horloge et 102 pour le profil français scindé sans table serveur. Le nombre varie avec les options. [Choisir le profil](user-guide.md#3-quelle-carte-construire).

| Domaine | Points d’entrée du profil scindé |
|---|---|
| MII, passages d’horloge et trames | `phy_init`, `mii_rx`, `mii_tx`, `native_transport32`, `rx_word_fifo`, `tx_words32`, `split_clock` |
| Ethernet, ARP et voisins | `eth_rx32`, `eth_tx32`, `tx_arb32`, `arp32`, `icmpv6_32`, `control32` |
| IPv4, IPv6 et UDP | `ip_rx32`, `ipv4_tx32`, `ipv6_tx32`, `udp_rx32`, `udp4_tx32`, `udp6_tx32`, `ip_arb32`, `udp_arb32` |
| NTP | `ntp_server32`, `ntp_demux32`, `ntp_reply_route32`, `ntp_client32` |
| Discipline | `client_sync`, `clock_filter`, `selection`, `servo`, `sync_state`, `clock` |
| Intégration | `config`, `top`, `top_split32`, `bin/top_gen` |

**Vérification**
- Les tests Rust couvrent les unités, les échanges de bout en bout et le MII simulé. La [matrice RFC](reports/rfc-20261230/matrix.md) relie les 278 scénarios du [guide des bancs](ntp-rfc-tests.md) aux paragraphes de 33 RFC, au code et aux résultats. Les modèles Python se trouvent dans `tools/golden/` et `tools/golden/ntpclient/`.
- Le [suivi des preuves formelles](formal-report.md) couvre notamment la validation du checksum, la capture du cookie TX et l’équivalence des canaux Arty avec ceux de TxHDL.
- Le [bilan initial](reports/audit-20261230/README.md) recense 996 tests Rust et 208 tests Python sur `73712ac`. Sur le candidat des lots 16 à 18, [1 066 tests Rust](reports/inventory-20261230/README.md) dont 149 multihorloges et 226 tests Python passent. Les [tests supplémentaires de revue](reports/rust-review-20261222/third-pass.md) portent sur des cas absents de ces suites.

Le [dix-septième lot](reports/network-20261230/README.md) vérifie la pile réseau du même candidat sur 2 309 trames au MII simulé. Il donne 1 119 réponses, 1 190 silences conformes à la politique du profil et aucun crédit RX manquant à la fin des 95 simulations. Les 22 KoD RATE de la [charge mixte](reports/network-20261230/mix/README.md) sont comptés séparément des réponses horaires.

Le [dix-huitième lot](reports/rfc-20261230/README.md) confirme les 303 exécutions nommées sur deux passages. R01 est terminé. Les [questions de conformité](reports/rfc-20261230/README.md#priorités-de-r02) restent en R02.

Le [dix-neuvième lot](reports/kod-20261230/README.md) passe 1 076 tests Rust dont 149 multihorloges et le test long, ainsi que 226 tests Python. Il protège la sonde après un code X inconnu, retire les associations et leurs mesures après un refus validé et distingue T2 et T3 dans RATE sur le serveur entrelacé. Les 22 RATE du banc mixte conservent leurs délais. Ce lot intermédiaire n’a pas été routé séparément.

Le [vingtième lot](reports/kod-policy-20261230/README.md) passe 1 086 tests Rust dont 149 multihorloges et le test long, ainsi que 226 tests Python. Il préserve les sondes en attente après un KoD sans action et partage la temporisation de RATE entre les associations d’une même adresse amont.

## Dernières images qualifiées sur le banc

Les mesures du 19 décembre portent sur quatre amonts français et 1 024 clés de test. Chaque routage Vivado 2026.1 utilise 100/50/25 MHz et 50 ps d’incertitude de hold. Les deux images utilisent 54 BRAM et 4 DSP.

| Version et instrumentation | LUT | FF | Slices | WNS | WHS |
|---|---:|---:|---:|---:|---:|
| [Réseau a230cc8, charge](reports/ipv6-prefix-chain-20261219/README.md) | 31 552 | 38 695 | 13 143 (82,92 %) | +2,289 ns | +9 ps |
| [Diagnostic 73712ac, SFD](reports/sfd-latency-20261219/README.md) | 31 790 | 40 110 | 13 384 (84,44 %) | +1,940 ns | +11 ps |

La [régression matérielle](reports/board-regression-a230cc8/README.md) précède le chargement JTAG volatil du diagnostic SFD. Celui-ci est le dernier chargement documenté. L’état présent de la carte n’a pas été interrogé le 30 décembre.

Les quatre profils totalisent 2 048 sondes reçues sur 2 048. Sous ICMP à 89,92 Mbit/s, les p50 vont de 122,805 à 123,035 µs. Les p95 signés montent à 253,605 µs en IPv4 et 255,195 µs en IPv6. La [simulation des attentes](reports/tx-wait-20261222/README.md) sépare l’accès au chemin TX et la sérialisation MII. L’écart de T3 au SFD reste un critère distinct.

## Mesuré en simulation
- Sur le MII simulé à 100 Mbit/s, les [quatre essais Rust](reports/tx-launch-20261230/latency.csv) donnent au plus 20,03 ns d’écart absolu à vide, 88,9 ns en rafale ICMP et 5,13 ns en entrelacé par rapport au SFD précédent. L’[ancien maximum en rafale](reports/tx-guard-20261230/latency.csv) était de 240,02 µs. Ces essais excluent le PHY et supposent des horloges continues. La [prise au lancement](reports/tx-launch-20261230/README.md) préserve T1 et le T3 entrelacé si TX s’arrête juste après le SFD. Le [treizième lot](reports/tx-expiry-20261230/README.md) annule les 22 réponses périmées quand TX s’arrête 100 µs entre validation et lancement. Un préfixe peut rester visible sur les broches.
- Le [suivi des engagements TX](reports/tx-admission-20261230/README.md) corrige les 121,417 µs d’avance après saturation. Les 20 réponses de reprise après trois échos sont à 21,653 ns du SFD au plus. Les 14 dépassements dus aux résolutions ARP disparaissent. La [progression en charge durable](reports/tx-admission-20261230/proof/README.md) dépend encore du service de l’aval.
- La [comparaison du T3 classique au départ](reports/tx-accuracy-20261230/README.md) corrige les huit dépassements et les cinq suppressions injustifiées du [compteur de cadence](reports/tx-deadline-20261230/README.md). Sur 360 réponses en simulation, 305 passent avec une erreur interne de 94,995 ns au plus et 55 sont retirées sans confirmation. Une coupure peut laisser 18 quartets visibles. Sur [24 sauts de ±1 seconde](reports/tx-accuracy-20261230/jump/README.md), aucune confirmation décalée n’est publiée. Huit réponses au T3 correct ont été coupées à cause d’un saut entre le départ et la capture. Le comportement physique reste à mesurer.
- Le [banc Gigabit](reports/tx-admission-20261230/README.md#profils-de-simulation) utilise un chemin sans attente de la fin de trame précédente. Le profil de carte garde cette attente et sa cible de 100 Mbit/s.
- Servo (modèle fermé, poll 64 s, bruit 100 µs) : décalage de 50 ms absorbé sans saut, de 500 ms par un saut, dérive de 50 ppm apprise à 0,3 ppm, résiduel < 1 ms.
- Synchronisation de bout en bout : après 4 réponses d'amont, le servo saute l'horloge réelle du montant commandé, et le serveur répond en stratum amont + 1, LI 0.
- Débit : une requête de 48 octets traitée en 98 cycles, contre ≈ 917 disponibles au débit ligne.

## Hypothèses et limites connues
- **Configuration statique uniquement** (pas de DHCP/BOOTP/DHCPv6), adresse IPv6 globale statique, pas de SLAAC.
- Le profil mixte accepte des clients sans clé et des clients AES-CMAC avec une table de 1 024 clés. Le serveur prend en charge xleave. Le mode entrelacé client est disponible dans le profil Chrony. La seconde intercalaire est implémentée dans le profil scindé et sa mesure physique reste à qualifier. NTS et les modes symétrique et diffusion restent hors du profil implémenté.
- Le [contrôle de péremption](reports/neighbor-20261230/README.md) fait expirer chaque entrée des caches ARP et NDP après 128 tops d’une seconde. Les douze cas de reprise passent sur MII simulé. Le profil scindé maintient `flush` inactif.
- Le client du profil scindé utilise le T1 confirmé au SFD TX. Le profil français choisit un port local dans la plage dynamique à la première émission de chaque association et le conserve pour les sondages suivants. Le port distant reste 123.
- Le client écarte les réponses horaires dont la date de référence est postérieure à T3. La sélection et l’état publié prennent en compte le signe du délai racine.
- Le chemin natif 32 bits valide les longueurs des champs d’extension. Le client amont avec clé vérifie le tag AES-CMAC sur l’en-tête et les extensions en IPv4 et IPv6. Le serveur mixte vérifie également les extensions signées en IPv4 et IPv6 et émet des réponses de 48 ou 68 octets. Les régressions et les limites sont consignées dans [l’inventaire RFC](ntp-rfc-tests.md).
- Le profil scindé a été placé, routé et chargé en SRAM sur l'Arty A7-100T. Les marges dépendent de l’image, du profil d’instrumentation et des contraintes. Voir [les rapports Vivado](timing.md) et [la mise en service](bringup-debug.md).

## Historique du 18 décembre, image 343bee0

Le 18 décembre 2026, le bitstream du commit `343bee0` a été chargé par JTAG avec quatre amonts français et 1 024 clés de banc. La carte fonctionnait alors en strate 2. Les extensions signées en IPv4 et IPv6, y compris les paquets de taille MTU et les échanges xleave, ont été validées avant et après la campagne. Celle-ci totalise 2 363 392 réponses sur autant de requêtes et atteint 99,14 Mbit/s avec 16 384 clients. Les 1 181 696 tags de réponse signée sont valides. [Mesures détaillées](timing.md#image-française-et-charge-avec-extensions-signées-18-décembre-2026)

## Image avec validation des extensions et ports amont dynamiques

Vivado 2026.1 a placé et routé le commit `98f3c31` pour l’Arty A7-100T,
avec quatre amonts français, 1 024 clés de test et l’instrumentation de charge.
Le budget de hold est de 50 ps pour chacune des trois horloges.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,242 ns | +30 ps |
| Réseau, 50 MHz | +2,071 ns | +24 ps |
| Synchronisation, 25 MHz | +19,000 ns | +19 ps |
| Ensemble du design, traversées incluses | **+1,070 ns** | **+5 ps** |

Le routage se termine sans erreur. Le design occupe 38 334 LUT sur 63 400
(60,46 %), 43 477 bascules, 52,5 tuiles BRAM et 4 DSP. La suite Rust compte
1 353 succès, 0 échec et 3 tests ignorés. Les 109 tests Python passent.

Le bitstream `arty_ntp_load.bit` a été chargé en SRAM par JTAG le
16 décembre 2026. La carte a retrouvé la strate 2. Les modes classique et
xleave ont fonctionné en IPv4 et IPv6, sans clé et avec les clés de test
1 et 1 024. Rapports et journaux locaux dans `out/vivado_ntp_ports_t1/`.

## Image des corrections RFC

Vivado 2026.1 a placé et routé le commit `3ab7015` pour l’Arty A7-100T,
avec quatre amonts français, 1 024 clés de test et l’instrumentation de charge.
Le flux applique 50 ps d’incertitude de hold aux trois horloges. Le routage
se termine sans erreur et aucun endpoint interne n’est dépourvu de contrainte.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,395 ns | +27 ps |
| Réseau, 50 MHz | +2,011 ns | +6 ps |
| Synchronisation, 25 MHz | +16,913 ns | +44 ps |
| Ensemble du design, traversées incluses | **+1,064 ns** | **+6 ps** |

L’image utilise 37 998 LUT sur 63 400 (59,93 %), 43 091 bascules
(33,98 %), 52,5 tuiles BRAM sur 135 et 4 DSP. Le bitstream
`arty_ntp_load.bit` a été chargé en SRAM par JTAG le 16 décembre 2026.
La carte a retrouvé la strate 2 après redémarrage. Les échanges classiques
et xleave ont réussi en IPv4 et en IPv6, sans clé et avec les clés de test
1 et 1 024. Les rapports et les journaux locaux sont dans
`out/vivado_rfc_corrections/`.

## Validation des corrections RFC en copie de travail

Vivado 2026.1 a placé et routé le profil français scindé sur l’Arty A7-100T,
avec 1 024 clés synthétiques et l’UART de diagnostic. Le flux applique
50 ps d’incertitude de hold à chacune des trois horloges internes.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,232 ns | +25 ps |
| Réseau, 50 MHz | +2,175 ns | +24 ps |
| Discipline, 25 MHz | +10,979 ns | +32 ps |
| Ensemble du design, traversées incluses | **+1,185 ns** | **+15 ps** |

Le rapport indique 37 315 LUT sur 63 400 (58,86 %), 41 261 bascules,
52,5 tuiles BRAM et 4 DSP. Les 67 987 nets à router sont tous routés.
Le bitstream de diagnostic a été généré sans erreur DRC. Il contient
des clés synthétiques et reste un artefact local de validation.
Rapports dans `out/rfc-regression-timing/vivado/reports/`.

## Constats de la rédaction du guide de mise en service (T5.4)
- **L'asymétrie de latence du PHY est invisible à NTP** : une carte à la fois client et serveur du même hôte ramène l'offset vu par l'hôte à environ 0 quel que soit le biais d'horodatage. Seule la somme des latences RX + TX est observable ; les biais ne peuvent pas être réglés par le seul offset. `docs/bringup.md` §5.3 donne le raisonnement (à confirmer) ; le design n'a pas de sortie PPS.
- **Le servo ne saute l'horloge qu'à l'état initial.** Ensuite un grand décalage est résorbé en glissement (500 ppm au plus, soit 0,5 ms par seconde) ; pendant ce temps `synced = 0`. Un nouveau saut demande un reset.
- La politique serveur permet les réponses RATE ou le rejet silencieux. Le client applique un recul borné pour RATE et suspend l’association concernée pour DENY ou RSTR.
- Les requêtes de contrôle `ntpq` (mode 6) ne reçoivent pas de réponse : le serveur ne traite que le mode 3.
- Avec la config `Board`, l'amont IPv6 passe par `fe80::1` : `2001:db8::1` n'est pas dans le /64 de la carte.
- Le script `build.tcl` écrit le bitstream avant le verdict de timing : un échec laisse quand même un `arty_ntp.bit`.

## Interopérabilité avec un vrai client (chrony 4.9)
Voir `docs/chrony-interop.md` : le design simulé cycle par cycle, branché à un vrai `chronyd` (temps virtuel couplé à la simulation), est **sélectionné par chrony** en stratum 2 (reach 377, aucune ligne Invalid/Unacceptable), toutes les réponses sont exactes à l'octet, les champs vus par chrony (stratum, précision −24, dispersion racine, Reference ID) sont ceux attendus ; en stratum 16 chrony ne le sélectionne pas. L'offset résiduel mesuré par chrony (+4 ns, σ 0) correspond aux erreurs de timestamp de la simulation. **Limites : IPv4 seulement** (le conteneur n'a pas de sockets IPv6), une seule paire de phases MII, ni latence du PHY ni pile de l'hôte, la carte avec client non testée avec chrony. Reproduction : `tools/chrony/build.sh && tools/chrony/run.sh` (environ 5 minutes).

## Reste à faire

La [feuille de route](feature-roadmap.md) ordonne les prochains travaux et leurs critères de sortie. Le [plan de qualification](COMPLETION.md) conserve les identifiants des lots et les exigences d’endurance, de métrologie et de sécurité.
