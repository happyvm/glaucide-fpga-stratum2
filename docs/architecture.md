# Architecture

Le [profil scindé](../rtl/src/top_split32.rs) intègre un client et un serveur NTP sur Arty A7-100T. Le client discipline une horloge locale à partir de quatre amonts au maximum. Le serveur répond en IPv4 et IPv6 sur UDP/123. Il annonce la strate de la source sélectionnée plus un, ou la strate 16 et LI 3 en l’absence de synchronisation.

## Chaîne de données

```mermaid
flowchart LR
  RX[MII RX] --> Capture[Réception et SFD] --> Net[Ethernet et IP]
  Net --> ICMP[ICMP] --> IP[Arbitrage IP]
  Net --> UDP[UDP] --> Demux[Démultiplexage NTP]
  Demux --> Serveur
  Demux --> Client
  Client --> Filtre --> Sélection
  Sélection --> Servo --> Horloge
  Sélection --> Statut --> Serveur
  Servo --> Statut
  Horloge --> Capture
  Serveur --> Somme[UDP et checksum]
  Client --> Somme
  Somme --> IP --> Eth[Arbitrage Ethernet] --> Stock[Stockage de trame] --> TX[MII TX]
  TX --> SFD[Confirmation SFD TX] --> Client
  SFD --> Serveur
```

Le schéma regroupe les deux familles IP et omet les voies de résolution ARP et NDP. Les canaux de transaction TxHDL relient les unités. Les variantes de génération Arty utilisent des files enregistrées et des métadonnées compactées. La [comparaison sur MII](reports/audit-20261230/README.md) contrôle la valeur des données et le cycle de transfert.

### Admission des trames sur le profil scindé

Le [banc N01](reports/network-20261230/README.md) vérifie le contrat réseau sur le MII simulé à 100 Mbit/s. La MTU IP est de 1 500 octets, soit 1 518 octets avec en-tête Ethernet et FCS. Le [récepteur](../rtl/src/mii_rx.rs) marque la fin en erreur si la trame dépasse cette limite. Le [contrôle du FCS](../rtl/src/fcs32.rs) propage aussi une erreur reçue du PHY. Un écho déjà en préparation peut alors être abandonné avant validation.

Le [filtre IP](../rtl/src/ip_rx32.rs) accepte des options IPv4 valides, exclut le routage par source et rejette MF ou un décalage non nul. En IPv6, le chemin natif traite UDP et ICMPv6 directs ainsi que les fragments atomiques suivis immédiatement d’UDP. Il ne fait aucun réassemblage. Le filtre ignore le bourrage au-delà de la longueur IP, tout en attendant la fin Ethernet pour rendre le verdict final. La [longueur UDP](../rtl/src/udp_rx32.rs) doit correspondre à la charge IP après retrait des en-têtes admis. Une somme UDP absente est acceptée uniquement en IPv4. Un zéro calculé se code `0xffff` dans les deux familles.

## Horloges et contrats

| Domaine | Responsabilité | Source |
|---|---|---|
| 100 MHz | Accumulateur de 96 bits, 32 bits de secondes entières et 64 bits fractionnaires. La conversion NTP 32.32 conserve les 64 bits de poids fort. Horodatage des événements MII. | [Horloge](../rtl/src/clock.rs#L355), [transport](../rtl/src/native_transport32.rs) |
| 50 MHz | Chemin réseau de 32 bits, contrôle des paquets, client et serveur NTP, files et arbitrages. | [Assemblage](../rtl/src/top_split32.rs), [modules](status.md#ce-qui-existe) |
| 25 MHz interne | Filtre par amont sur huit échantillons, sélection, servo, calendrier UTC et statut. | [Discipline](../rtl/src/client_sync.rs) |
| RX et TX à 25 MHz | Deux horloges distinctes issues du PHY en MII à 100 Mbit/s. Transfert de quatre bits par cycle sur les broches. | [Enveloppe](../rtl/hdl/arty_top_board_split32.v) |

Le [circuit de reset](../rtl/hdl/arty_reset.v) libère le gestionnaire du PHY sur `rst_phy` après les 160 cycles de garde. Les domaines du cœur attendent également la confirmation que chaque domaine MII a échantillonné son propre reset. Une perte de verrouillage capturée efface les confirmations même sans front RX ou TX. Si une horloge MII reste arrêtée, le gestionnaire du PHY peut démarrer et le service NTP reste suspendu. Cette séparation empêche un ancien événement de fin de trame de vider une nouvelle file de confirmations. Voir le [banc de reprise](reports/cdc-20261230/README.md).

Le statut et les commandes de correction empruntent des chemins séparés. Un pont qui transmet les bits sans erreur peut recevoir un statut déjà incohérent. Les [tests de transition](reports/rust-review-20261222/third-pass.md) vérifient donc aussi les champs émis dans la réponse.

## Publication du statut

Le [vote LI](../rtl/src/sync_state.rs) emprunte les trois étages de publication de la strate et du RefID. Le [contrôleur de saut](../rtl/src/client_sync.rs) reçoit le vote enregistré le plus récent sur un fil distinct. Au premier front qui voit minuit, la fenêtre publique se ferme. Le contrôleur voit encore LI 1 si la sélection maintient ce vote. Les [essais à la frontière](reports/tx-guard-20261230/late/scope.md) donnent la même échéance pour les deux signes. Il faut une sélection au moins deux fronts avant la cible pour armer le saut et un retrait au front précédent l’annule encore. Une commande manquée ne peut pas se déclencher en milieu de seconde. Les [essais de transition](reports/roadmap-20261230/README.md) couvrent le changement de pair, l’expiration de la grâce et la perte de verrouillage.

La [publication du statut](../rtl/src/split_clock.rs#L255) retarde les 16 bits de génération de trois cycles à 25 MHz. Les étages avancent à chaque cycle, même si le canal attend. À 50 MHz, un instantané dont la génération diffère de celle de l’heure réseau ou dont la génération est épuisée force `synced=0` et la strate 16. L’octet interne contient LI dans les bits 7 et 6, la garde TX dans le bit 5 et la strate dans les bits 4 à 0. Le masquage d’une génération conserve le bit de garde. Ce bit ne fait jamais partie d’une strate publiée sur le réseau.

## Mesures amont

Le [client](../rtl/src/ntp_client32.rs) mémorise la génération à l’octroi des métadonnées UDP. Il exige un T1 confirmé et vérifie que la génération de la demande, celle de T4 et celle de l’heure courante concordent. Il contrôle de nouveau la génération lors du transfert de l’échantillon. Les [messages de la discipline](../rtl/src/ntp_types.rs) conservent les 16 bits jusqu’au servo et à la publication du statut.

Au premier échantillon d’une nouvelle génération, le filtre invalide les quatre historiques. La sélection fait de même à la première statistique de cette génération et exige une nouvelle majorité. Les deux blocs consomment les entrées périmées sans les publier. Le servo compare T4 seulement aux corrections de la même génération.

Chaque perte passe du domaine réseau à 50 MHz au filtre à 25 MHz sur un [canal distinct des mesures](../rtl/src/split_clock.rs). Le mot interne [PollMiss](../rtl/src/ntp_types.rs) fait 19 bits. Les bits 1 à 0 désignent le pair, les bits 17 à 2 conservent la génération de la décision et le bit 18 (`demobilize`) demande le retrait de l’association. Le [filtre](../rtl/src/clock_filter.rs) traite les mesures en priorité. Seule une mesure fait avancer sa génération. Il consomme sans effet les pertes et retraits d’une génération différente ou épuisée.

Le [servo scindé](../rtl/src/servo.rs) conserve la dernière fréquence validée pendant une interruption. Il prépare la nouvelle fréquence en `FIN` et la publie avec le trim en `FIN2`. La commande LI transmet sa génération au cycle suivant, sur un canal enregistré consommé même si le calcul est occupé. Si la commande coïncide avec `FIN2`, le servo rétablit la fréquence précédente et masque le résultat avant son prélèvement. Après le saut d’acquisition, `synced` reste bas jusqu’à une correction admissible dans la nouvelle génération. Le [banc de discipline](reports/discipline-20261230/README.md) distingue les consignes déjà en transit et le calcul interrompu.

Quand le même point reste premier par délai, le [filtre](../rtl/src/clock_filter.rs) actualise la dispersion et la gigue de la fenêtre sans modifier T4. Ce rafraîchissement exige que T4, décalage et délai soient identiques au point retenu. Les [essais amont](reports/upstream-step-20261230/README.md) décrivent ce rafraîchissement et la validation à l’admission.

### Traitement des KoD

À la réception des métadonnées, le [client](../rtl/src/ntp_client32.rs#L826) mémorise les emplacements actifs et non interdits de même famille et de même adresse source. Il vérifie la réponse sur une seule association. Un port dynamique identifie l’emplacement. Avec UDP/123 partagé, il choisit le plus petit indice qui attend une réponse de ce serveur. Un emplacement inoccupé ne masque plus les suivants. Si plusieurs sondes attendent, un échec de validation ne déclenche aucun essai sur un autre indice.

En strate zéro, seuls les [trois codes exacts](../rtl/src/ntp_client32.rs#L924) `RATE`, `DENY` et `RSTR` peuvent agir. Ils doivent reprendre dans `Origin` le nonce de la sonde en cours, même en mode entrelacé. Le chemin scindé exige aussi les bons ports, la version et le mode attendus, la même génération, un T1 confirmé, une arrivée avant l’échéance et un CMAC valide si configuré. Les dates T2 et T3 du KoD ne servent pas à mesurer l’heure.

- Les autres codes sont passifs, y compris `INIT`, `STEP`, les codes privés et les identifiants inconnus. Le client les écarte sans attendre T1. Il conserve la sonde, son échéance et l’historique. Une réponse valide peut encore aboutir. En l’absence de réponse, seule l’expiration produit une perte.
- `RATE` clôt la sonde visée, termine sa rafale, compte une perte ordinaire et invalide son cookie entrelacé. Les autres sondes déjà en vol peuvent encore produire une mesure ou expirer. Le ralentissement des **prochaines admissions** s’applique à tout le groupe.
- `DENY` et `RSTR` retirent d’abord l’association visée, puis les autres membres du groupe par indice croissant, même ceux qui n’ont pas encore émis. Le client reste dans `S_MISS` jusqu’à l’acceptation d’un `PollMiss` par membre, avec le bit 18 à un et la même génération. Chaque transfert interdit les prochains sondages du membre et invalide sa requête en attente. Les échéances suivantes produisent des pertes locales ordinaires, sans résolution de voisin ni émission NTP.

Lorsqu’il accepte un retrait, le filtre invalide la fenêtre de huit mesures, la joignabilité et l’estimation retenue du pair en une seule opération. La [sélection peut basculer](../rtl/tests/client_sync.rs) sur un autre amont. Si elle reste vide, le statut peut subsister pendant la [grâce de 100 ms](../rtl/src/sync_state.rs). Le retrait ne rappelle pas les trames ni les mesures déjà transférées.

#### Cadence après RATE

Chaque `RATE` accepté pour une sonde distincte augmente l’exposant du groupe d’une unité jusqu’à Poll 10, soit 1 024 s. Un doublon ne le modifie pas. Le client conserve une période nominale plus longue le cas échéant et ignore l’exposant du paquet reçu. Une association seule conserve son échéancier fondé sur le SFD confirmé.

Pour plusieurs associations, la [garde commune](../rtl/src/ntp_client32.rs#L742) s’ajoute aux échéances individuelles. Son premier intervalle commence au transfert de la perte `RATE`. Une nouvelle sonde ou la reprise d’une résolution ARP ou NDP attend l’échéance du groupe, la fin des confirmations TX en attente et son tour. Les membres se succèdent par indice croissant, en revenant au premier après le dernier. L’épuisement des essais de résolution cède aussi le tour.

Le [délai commun](../rtl/src/ntp_client32.rs#L1292) est compté par pas de 1/64 s. Il repart au transfert du mot commençant à l’octet 40 de la requête, puis à la réception locale de la confirmation du SFD. Cette confirmation doit correspondre à un seul nonce en attente. Le client garde le vrai T1 pour la mesure. À l’expiration de la sonde, la confirmation cesse de bloquer le groupe et son arrivée tardive ne relance pas le délai. Un changement de génération relance l’intervalle partagé sans supprimer le recul. La [vérification du lot 20](reports/kod-policy-20261230/README.md) porte sur les admissions du client à configuration stable. Les trames déjà admises en aval peuvent encore sortir. L’écart entre deux SFD dépend aussi de l’attente dans la voie TX.

#### Réponses du serveur

Côté [serveur scindé](../rtl/src/ntp_server32.rs), une réponse `RATE` conserve le nonce de la requête dans `Origin`. Les champs T2 et T3 reprennent les 62 bits de poids fort du nonce et se terminent respectivement par `10` et `11` en binaire. Ces valeurs distinctes et non nulles ne fournissent aucune mesure de temps. La réponse ne consomme ni ne remplace le [cookie entrelacé confirmé](../rtl/tests/support/ntp_rfc_wire.rs).

### Dépendances entre amonts

[ClientSync](../rtl/src/client_sync.rs) fournit au filtre et au sélecteur les identifiants des quatre amonts. Chaque créneau inactif reprend l’un des identifiants actifs, pour éviter de confondre une adresse désactivée avec une référence externe. Les identifiants IPv6 sont calculés à la génération. Une strate 1 indique une horloge primaire et termine la chaîne, même si les octets de son code correspondent à une adresse.

Une mesure de strate 2 à 15 peut désigner un autre pair configuré. Le [calcul partagé](../rtl/src/ntp_types.rs) suit ces dépendances sur quatre cycles. Le filtre efface les historiques concernés au transfert de la statistique. La sélection recalcule les exclusions dans les quatre premiers cycles de distance et invalide les lignes correspondantes à la fin de cette phase. Le flux conserve une statistique par événement et aucune dépendance de retour entre les deux blocs.

Le [banc RefID](reports/refid-20261230/README.md) vérifie que les créneaux touchés par un cycle ou dépendant d’un parent interne absent retrouvent leur droit de vote uniquement avec des mesures fraîches. Cette règle complète l’exclusion temporaire d’un secondaire qui suit le dernier pair système. Deux sources peuvent toujours dépendre d’une même horloge externe.

## Horodatage et attente TX

Le client scindé utilise le SFD TX confirmé de sa requête comme T1. Pour le serveur, T2 correspond à la réception. Le serveur classique construit T3 avant le départ effectif. La signature et le checksum imposent de connaître les octets de la réponse avant certaines décisions d’émission. Le mode entrelacé peut utiliser l’horodatage confirmé de l’échange précédent.

Le [MAC scindé](../rtl/src/mii_tx.rs) présente au magasin TX la condition de lancement du dernier quartet du SFD. Le [magasin](../rtl/src/tx_words32.rs) la prélève au même front 25 MHz que les registres de sortie. Seule sa bascule enregistrée traverse vers 100 MHz. La compensation fixe de deux cycles système vaut 20 ns, soit 86 unités de fraction NTP. Les profils qui utilisent la marque enregistrée au front TX suivant conservent 60 ns. Le contrat de type `TopCore` lie le choix de la marque au profil. Une [pause après le SFD](reports/tx-launch-20261230/README.md) retarde encore la confirmation de fin de trame. Elle ne modifie plus la date capturée dans les scénarios mesurés.

Le [treizième lot](reports/tx-expiry-20261230/README.md) distingue le SFD interne du SFD aux broches. Un compteur de Johnson à deux bits avance à chaque front TX. Deux étages de synchronisation alimentent un détecteur à 100 MHz. Huit échantillons consécutifs sans changement marquent les entrées de la file déjà validées. Le marquage inclut les validations des 400 cycles suivants et recommence à chaque nouvel arrêt.

Le magasin [annule](reports/tx-expiry-20261230/store/README.md) une réponse serveur de ce préfixe si elle n’a pas encore franchi son SFD. Le [MAC](reports/tx-expiry-20261230/mac/README.md) coupe les sorties enregistrées, tout en consommant les octets et le temps prévu jusqu’au prochain créneau. La résolution en échec retire un seul identifiant sans publier d’horodatage. L’ARP, les échos, les sondes amont et les réponses RATE gardent leur fonctionnement normal. Un préfixe peut avoir quitté les broches avant que la coupure ne les atteigne.

Sur le profil MII à vitesse réelle, le [serveur](../rtl/src/ntp_server32.rs) mémorise le mode au transfert du mot contenant la première moitié de T3. Le routeur attend le dernier mot FCS de la réponse avant d’admettre la suivante. Le [bloc FCS](../rtl/src/fcs32.rs) insère le droit de comparer T3 dans le bit de données 0 d’un dernier mot à deux octets valides. Ce bit est exclu du fil et accompagne le mot à travers la file et le changement d’horloge. Les autres trames au même alignement peuvent le transporter. Seule une réponse NTP serveur hors KoD peut l’utiliser.

Le [magasin](../rtl/src/tx_words32.rs) recompose le T3 transmis indépendamment du cookie T2. Il enregistre la borne basse et le bit de mode dans une mémoire de 64 entrées indexée comme les cookies. À la prise du SFD, le [comparateur classique](reports/tx-accuracy-20261230/queue/README.md) tolère ±429 unités NTP autour de la marque compensée. Il travaille modulo 2⁶⁴, y compris au changement d’ère. Les réponses entrelacées contiennent un horodatage historique. Elles conservent le [suivi de cadence](reports/tx-deadline-20261230/README.md), qui détecte un retard d’au moins neuf cycles SYS entre premier mot et SFD. La quarantaine après arrêt long reste prioritaire dans les deux modes.

Au [prélèvement RX](../rtl/src/native_transport32.rs#L110), les 64 bits de T2 et les 16 bits de génération partagent une entrée de 80 bits. Le [compteur](../rtl/src/split_clock.rs#L115) avance à chaque saut appliqué à 100 MHz. Sa valeur accompagne les métadonnées Ethernet, IP et UDP. Le [serveur](../rtl/src/ntp_server32.rs#L457) compare cette génération à l’heure réseau, puis mémorise tout changement pendant la transaction. Un passage naturel d’ère conserve la génération.

Les bits 0 à 14 comptent les sauts. Le bit 15 mémorise le premier débordement. Le serveur peut ainsi distinguer [quatre sauts](reports/four-step-20261230/README.md) sans avoir reçu les instantanés intermédiaires. Dès que le domaine réseau observe le 32 768ᵉ saut cumulé, il masque le statut et le serveur ne produit plus de nouvelle réponse, même si les générations comparées sont égales. Seul un reset commun qui purge aussi les files permet de réutiliser une génération. Le bit 0 continue d’alterner pour le client amont.

Les 64 bits de poids fort utilisés sur le fil restent intacts. Le [générateur pseudo-aléatoire](../rtl/src/entropy.rs#L151) mélange les bits bas du temps interne. La suite des valeurs qu’il produit peut donc changer entre versions.

Avant transfert des métadonnées de réponse, une transaction périmée est abandonnée après consommation de la requête. Ensuite, le serveur fige les deux moitiés de T3 au transfert du mot à l’octet 40. Une génération périmée détectée au plus tard à ce front annule la réponse. La garde calendaire peut encore l’annuler jusqu’au dernier mot, y compris pendant une signature ou un blocage. Le serveur vide alors tout le flux, avec `err` uniquement sur le dernier mot. Le [magasin revient au début de la trame](reports/tx-guard-20261230/entry.csv) sans validation ni confirmation.

Le [magasin TX](../rtl/src/tx_words32.rs) libère une trame après validation de son dernier mot. Le [pont de confirmation](../rtl/src/split_clock.rs) renvoie le résultat au domaine réseau. Il faut distinguer le temps de préparation, l’attente des arbitres, puis le délai entre validation et SFD sur le lien. Les [traces sous ICMP](reports/tx-wait-20261222/README.md) isolent ces durées.

Sur la carte scindée à 100 Mbit/s, [le routeur](../rtl/src/ntp_reply_route32.rs) tient un compteur des engagements en cours à 50 MHz. Chaque en-tête serveur, sonde UDP, contrôle IP ou ARP admis ajoute une unité, y compris les accords simultanés. Le dernier mot accepté en sortie FCS rend une unité, même en cas d’abandon. Seules les fins valides ajoutent du temps au calendrier. La validation ultérieure dans le magasin et la confirmation du SFD restent des événements distincts.

Le serveur prend les métadonnées quand la sortie est disponible, le compteur nul et aucun concurrent admis au même front. Sinon, une demande éligible bloque les nouveaux accords concurrents pendant le vidage, au plus 16 383 cycles. Les propriétaires actuels continuent. Dès la prise, la réservation dure jusqu’à la fin FCS ou 352 cycles. Le délai résiduel d’un sondage antérieur peut encore retarder le premier mot, sur un budget de 64 cycles en clair ou 192 avec CMAC. La [borne continue](reports/tx-admission-20261230/proof/README.md) est de 334,70 µs. Une expiration rouvre les accords sans effacer le compteur. Le banc de débit Gigabit sur octets utilise une spécialisation sans cette attente de fin de trame.

La sortie du [calcul du FCS](../rtl/src/fcs32.rs) indique la taille du corps de chaque trame acceptée sans erreur, bourrage compris. Le [prédicteur](../rtl/src/tx_schedule.rs) ajoute le coût sur le fil et décompte les fronts MII TX observés via deux registres à 50 MHz. Au calcul de T3, seul le temps excédant la construction normale allonge le délai prévu à vide. La [conversion du lot 21](reports/t3-path-20261231/README.md#modification-du-calcul) multiplie la somme brute en parallèle du calcul du coût à déduire, avec saturation avant déduction. Le CMAC et le checksum UDP portent donc sur le T3 corrigé. Les [essais de contention](reports/tx-latency-20261230/README.md) séparent l’écart de prédiction, le temps de résidence de la réponse et le délai supplémentaire des sondages.

Un [saut entre le SFD RX et la capture](reports/discipline-20261230/rxsfd/scope.md) peut déplacer T2 de ±1 s pendant les 111 à 120 ns de traversée simulée. À l’émission, un saut après le mot 40 peut rendre T3 inexact ou déplacer la [confirmation prélevée après le SFD](reports/tx-launch-20261230/jump/README.md). Le [comparateur classique](reports/tx-accuracy-20261230/jump/README.md) écarte les réponses dont la capture sort de la fenêtre. Un saut entre le départ et la capture peut donc supprimer une réponse dont le T3 était correct. Le profil scindé laisse aussi la file TX se vider avant les deux échéances LI possibles de chaque fin de mois. La [garde](reports/tx-guard-20261230/README.md) commence au dernier 1/64 s de 23 h 59 min 58 s et de 23 h 59 min 59 s UTC, même sans vote. Elle se prolonge de 31 fronts à 25 MHz. Les réponses déjà remises au transport finissent normalement. Le [budget de vidage](reports/tx-guard-20261230/bound/README.md) suppose la progression des horloges et des producteurs. Il reste à qualifier les sauts imprévus, T1 et la reprise après une suspension MII.

Le [retour de 140 bits](reports/xleave-20261230/README.md#traversée-de-la-confirmation) distingue le rôle, l’indice de 11 bits et le couple de 128 bits. Il traverse deux files d’une entrée et un pont avec acquittement. Pour une réponse serveur, le réseau observe cette confirmation de 190 à 198 ns avant la fin de `TX_EN` dans les phases simulées. Les [24 essais de reset commun](reports/xleave-20261230/README.md#reset-pendant-la-confirmation-anticipée) vérifient le refus des anciens cookies après une interruption, même lorsque le FCS n’a pas fini de sortir.

## Configuration et limites

- La [configuration réseau](config-guide.md) est statique, sans DHCP, BOOTP ni SLAAC. Les adresses, la passerelle, les amonts et la politique NTP sont fixés à la construction. L’administrateur vérifie l’unicité des adresses.
- ARP résout le prochain saut IPv4. En IPv6, la carte utilise une adresse lien-local dérivée de la MAC et éventuellement une adresse globale statique. NDP résout les voisins. Les deux caches du [lot N02](reports/neighbor-20261230/README.md) font vieillir leurs quatre entrées indépendamment sur l’horloge réseau. Après 128 tops d’une seconde, la prochaine recherche échoue et le client doit solliciter de nouveau le prochain saut. Un changement d’heure NTP ne prolonge ni ne raccourcit cette durée. Depuis [R02](reports/r02-20270101/voisinage/etat/README.md), la première lecture d’une entrée IPv6 provisoire ramène sa durée de vie restante à six tops au maximum.
- Le serveur traite le mode 3 et renvoie le mode 4. Le [profil mixte](server-cmac.md) accepte aussi les extensions signées. Les réponses font 48 ou 68 octets de charge NTP. La configuration des amonts est indépendante.
- Les [résultats par version](status.md) distinguent les mesures sur carte des simulations et des preuves locales. La [feuille de route](feature-roadmap.md) décrit les critères de qualification ouverts.
