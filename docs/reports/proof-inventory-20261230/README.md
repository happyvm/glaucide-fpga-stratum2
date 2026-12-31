# P01 — Inventaire des preuves au 30 décembre 2026

**854 déclarations Rust dans 58 unités de 46 fichiers** se répartissent en
635 assertions, 48 hypothèses et 171 témoins. Ces nombres décrivent le code
source. Une assertion devient une garantie pour un profil donné après preuve
sur le circuit correspondant et justification de ses hypothèses. Les témoins
vérifient qu’un scénario est atteignable.

Le point de départ est la [migration 32 bits](../word-formal-migration/README.md)
du 19 décembre (`b9d9c52`). Le diagnostic SFD (`73712ac`) sépare les
changements versionnés des lots locaux du 30 décembre. Les changements
locaux incluent la génération des échantillons amont. L’inventaire porte
sur l’arbre de travail, y compris les fichiers sources ajoutés.

| Fichier | Utilisation |
|---|---|
| [properties.csv](properties.csv) | Filtrer `kind` par `assume` pour retrouver le consommateur, sa condition, tous les garants possibles hors unité, les correspondances internes et la justification d’environnement. `check` et `cover` donnent le détail des assertions et témoins. |
| [targets.csv](targets.csv) | Trouver les 50 sélecteurs de [formal_gen](../../../rtl/src/bin/formal_gen.rs), leurs sources directes et sous-unités porteuses de propriétés, les modifications et les résultats de la campagne du 19 décembre. Une case vide indique l’absence de résultat dans cette campagne. |
| [sources.csv](sources.csv) | Comparer les sources Rust, les modules Verilog écrits à la main et les outils de preuve, même sans assertion. Chaque ligne donne les deux indicateurs de différence Git, les comptes Rust et l’empreinte locale SHA-256. |
| [changes.csv](changes.csv) | Lire les retraits `-` et ajouts `+` par période. Une condition ou un message modifié apparaît deux fois. Les numéros de ligne désignent le côté correspondant de la comparaison. |
| [rtl-delta.csv](rtl-delta.csv) | Identifier les modules modifiés entre le RTL du lot quatre sauts et le candidat du lot 21, avec leurs deux empreintes SHA-256. |
| [rtl-profile.csv](rtl-profile.csv) | Retrouver les déclarations émises sous `FORMAL` par instance sur le candidat du lot 21. Les contrôles de simulation `CHECK_METADATA` ont leur propre colonne. |
| [Bancs et périmètre](campaigns.md) | Retrouver les moniteurs indépendants, leurs hypothèses, les garanties recherchées, les dates de référence et les limites de chaque méthode. |

## Quelle preuve faut-il rejouer ?

Le [CSV de migration](../word-formal-migration/proofs.csv) contient 25 succès
non bornés (22 PDR et trois inductions), 7 succès bornés et
un dépassement de délai. Les anciennes coches du [tableau historique](../../formal-report.md)
peuvent concerner les moteurs à octets ou un format antérieur. En particulier
`ntp_server` est passé en recherche bornée à 32 cycles lors de la migration.

1. **Réexaminer les huit résultats incomplets de la migration.** Après le délai
   de 90 s sur `crc_word32`, une [preuve symbolique indépendante](../crc-word32-20261230/README.md)
   vérifie le circuit courant pour les quatre longueurs utiles. Les BMC portent sur `tx_path` (13 cycles), `ipv6_tx` (15),
   `ipv4_tx` (18), `csum`, `udp4_rx` et `udp6_rx` (20), `ntp_server` (32).
   Le rejeu à la même profondeur mesure la régression. P02 doit traiter
   la partie non couverte.
2. **Rejouer les unités touchées.** Pour 18 des 33 entrées du CSV, au moins
   un fichier direct ou porteur de propriétés a changé depuis la migration.
   `arp`, `eth_rx`, `eth_tx`, `fcs_check`, `ip_arb4`, `ip_arb6`, `ipv4_rx`, `ipv6_rx`, `meta_arb`,
   `ntp_client`, `ntp_reply_route`, `rx_egress`, `udp_arb4` et `udp_arb6` s’ajoutent aux quatre
   BMC touchés (`ntp_server`, `tx_path`, `udp4_rx` et `udp6_rx`). Ce filtre par fichier
   est conservateur pour les types partageant une source. Il ignore les
   dépendances transitives, notamment les types de flux et la configuration.
   Pour une qualification, régénérer chaque cible et figer son RTL, son
   banc, ses options et ses journaux.
3. **Séparer les variantes.** Les 17 noms absents du CSV incluent `csum32`
   et `udp_rx32`, alias de `csum` et `udp6_rx`. Le [rejeu par induction](../upstream-step-20261230/README.md#renforcement-de-linduction)
   valide `clock_filter`, `servo`, `servo_thresholds` et `sync_state` à profondeur
   trois et `selection` à profondeur cinq avec `FORMAL_STATIC_PEER_IDS=1`.
   Les [cinq contrôles SAT](../upstream-step-20261230/check.py) portent sur le profil
   scindé. Le [lot N02](../neighbor-20261230/README.md) rejoue aussi `arp` et `nbr_cache` par induction.
4. **Couvrir les absences de sélecteur.** Treize assertions de neuf unités
   demandent une extraction ou un banc spécifique. [Unpack32](../../../rtl/src/stream32.rs#L157)
   et [Icmp6Unreachable32](../../../rtl/src/icmp6_unreachable32.rs#L126)
   en portent trois chacune. [split_clock.rs](../../../rtl/src/split_clock.rs)
   en porte cinq, pour `CommandReceiver`, `CommandSend`, `FastCommandSend`,
   `TimeSend` et `EventCross`. Le profil scindé retenu utilise `CommandSend`.
   Il faut un profil distinct pour `FastCommandSend`. Les bancs du récepteur
   et de la confirmation TX ne couvrent pas tous les autres passages.
   Le [banc de notification](../discipline-20261230/proof/notice.py) vérifie
   l’assertion de `LeapApply` avec son canal et le servo du profil scindé.
   Le [contrat des fronts MII](../tx-latency-20261230/clock/README.md) couvre
   `TxSchedule` sous une hypothèse de fréquence et de reset.
5. **Contrôler la portée.** Sur les 58 unités, 18 n’ont aucun `cover!` en
   Rust. Prioriser les cas conditionnels et les mutations dans les décisions
   de sécurité, le contrôle des époques et les flux. Les équivalences
   combinatoires totales peuvent être contrôlées par mutation indépendante.

### Évolutions observées

Entre `b9d9c52` et `73712ac`, six ajouts et quatre retraits de déclarations
concernent le filtre et le pont d’événements. Depuis `73712ac`, 85 ajouts
et 35 retraits concernent le filtre, la réception, le client, le serveur,
la sélection, le statut, les deux caches, le servo, la commande LI, les arbitres IP, UDP et Ethernet, le routeur, le prédicteur, le MAC et le magasin TX. Le renommage de `NbrCache` en
`NbrCacheWith` explique à lui seul vingt paires de retrait et d’ajout.
Les quatre nouvelles assertions de N02 bornent les compteurs. Le différentiel textuel ne détecte pas un
changement de la logique alimentant une condition inchangée.

Entre le lot quatre sauts et le [lot de conversion de T3](../t3-path-20261231/README.md),
**29 modules sur 102** changent. Le lot amont modifie les dix modules
ci-dessous. Le [lot reset](../cdc-20261230/README.md) change uniquement `arty_top` dans le Verilog
généré. Le [lot RefID](../refid-20261230/README.md) modifie à nouveau `sync_engine_filter` et `sync_engine_selection`. Le lot N02 modifie `arp` et `nbr`.
Le lot D02 modifie également `sync_misses` et `sync_engine_leap_apply`. La garde ajoute `server` et `sync_status_receive` à cette liste et retouche le calendrier et la commande LI. La réservation et le prédicteur du lot suivant ajoutent huit modules à contrôler, dont les quatre arbitres. La prise du SFD au lancement ajoute `arty_top_mii_tx` et `arty_top_core_tx_path_store`. La coupure de sortie ajoute `arty_top_core_tx_path` pour conduire le signal `mute` jusqu’au MAC. Le suivi des trames engagées ajoute `tx_arb` et modifie également le cœur, le routeur, les deux arbitres IP, l’émetteur Ethernet et la sortie FCS. La détection du retard par trame modifie uniquement le magasin TX. Le contrôle direct de T3 modifie le cœur, le serveur, l’émetteur Ethernet, le bloc FCS et le magasin. Les deux lots KoD modifient encore sept des 29 modules, soit le cœur, le client, le serveur, la synchronisation, son moteur, le filtre et la file des pertes. Le lot 21 ne modifie que la conversion du prédicteur `lat`, sans changer le nombre de déclarations. Le câblage et la synchronisation du reset dans les fichiers
externes sont suivis séparément dans [sources.csv](sources.csv). Les deux fichiers sont pris avant instrumentation SFD, avec
quatre amonts français, les métadonnées compactes et 1 024 clés synthétiques.

| Modules sous `arty_top_core` | Sources et contrôles à associer |
|---|---|
| Racine, `sync`, `sync_samples` | [Assemblage](../../../rtl/src/top_split32.rs), [domaines et transferts](../../../rtl/src/split_clock.rs), [canaux](../../../rtl/src/bin/top_gen/channel.rs). Reprendre les largeurs émises, le maintien sous blocage et le reset des files. |
| `tx_path`, `tx_path_store` et `arty_top_mii_tx` à la racine | [Comparaison au SFD](../tx-accuracy-20261230/README.md), [retard par trame](../tx-deadline-20261230/README.md), [ordre des confirmations et annulations](../tx-expiry-20261230/store/README.md), [broches du MAC](../tx-expiry-20261230/mac/README.md). [Front de lancement](../tx-launch-20261230/mac/README.md), délai de capture et [horodatage client](../tx-launch-20261230/t1/README.md). |
| `route`, `uarb4`, `uarb6`, `arb4`, `arb6` | [Réservation](../tx-latency-20261230/proof/README.md). Vérifier les délais, la non-préemption et le maintien sous blocage. |
| `tx_arb`, `arb4`, `arb6`, `route` | [Crédits et fin de trame](../tx-admission-20261230/credits/README.md), [compteur et progression](../tx-admission-20261230/proof/README.md). |
| `eth_tx`, `eth_tx_fcs`, `lat` | [Prédiction du créneau](../tx-latency-20261230/clock/README.md). Rejouer le comptage des octets et des fronts MII. |
| `arp`, `nbr` | [ARP](../../../rtl/src/arp32.rs) et [NDP](../../../rtl/src/nbr_cache.rs). Rejouer le vieillissement par banque et la reprise des sondages après renouvellement. |
| `sync_misses`, `sync_engine_leap_apply` | [Discipline](../discipline-20261230/README.md). Vérifier la génération et le retrait dans les pertes sur 19 bits et la livraison de l’avis de saut au servo. |
| `server`, `sync_status_receive` | [Garde TX](../tx-guard-20261230/README.md). Vérifier que le bit 5 survit à la traversée et au changement de génération, que le serveur annule la trame et que le cache reste intact. |
| `client` | [Client](../../../rtl/src/ntp_client32.rs), [types](../../../rtl/src/ntp_types.rs). Vérifier l’association T1/T4 sur la variante avec époque. |
| `sync_engine`, `sync_engine_fork` | [Distribution](../../../rtl/src/client_sync.rs). Comparer la fourche et les consommateurs avec la sélection sur 509 bits. |
| `sync_engine_filter`, `sync_engine_selection` | [Filtre](../../../rtl/src/clock_filter.rs) et [sélection](../../../rtl/src/selection.rs). Reprendre le rejet des générations anciennes, le premier événement et les métadonnées des quatre pairs. |
| `sync_engine_servo`, `sync_engine_state` | [Servo](../../../rtl/src/servo.rs) et [statut](../../../rtl/src/sync_state.rs). Rejouer l’admission par époque, l’induction LI et le moniteur de statut en mode `FULL_SELECTION_EPOCH`. |

Le [RTL quatre sauts](../four-step-20261230/README.md#routage-local)
a pour empreinte `9a82355674eea0eb5a61dcfcf06a69d2b4c82b23cea50453ebcecc5e0ee28373`.
L’empreinte du candidat du lot 21 est `4c1691985496f801bf43dbfb66a284b28d93bc2f584a6d4cbcfedb026e7c23b1`. Les comparaisons portent
sur les octets de chaque définition de `module` à `endmodule`, commentaires
inclus. Un module inchangé peut recevoir de nouvelles entrées ou une
nouvelle largeur à l’instanciation.

| Canaux émis | Instances | Largeurs distinctes | Évolution mesurée |
|---|---:|---:|---|
| Standard | 113 | 32 | 438 → 453 bits et un canal LI de 16 bits en plus |
| Événement | 8 | 4 | 365 → 380 bits pour les mesures et 2 → 19 bits pour les pertes, retrait compris |
| Sélection | 3 | 1 | 494 → 509 bits |
| Chaîne | 3 | 2 | 184 et 282 bits, inchangés |

Dans le candidat du lot 21, 49 des 58 unités Rust correspondent à 59 modules
porteurs de **628 assertions, 60 hypothèses et 180 témoins**. Les deux
autres modules du [relevé RTL](rtl-profile.csv) contiennent les 35 contrôles
de simulation des codecs et du préfixe IPv6. Les neuf unités absentes
du profil sont les six bancs d’équivalence, `Digit`, `FrameCrc` et
`FastCommandSend`. Les occurrences multiples viennent des instances
distinctes d’un même bloc, dont quatre `EventCross`.

## Vérification de l’inventaire

Depuis la racine, Python 3.9 ou plus récent et les deux révisions Git
suffisent pour le volet sources. Aucune compilation ou preuve n’est lancée.

```sh
d=docs/reports/proof-inventory-20261230
python3 -B tools/formal/contracts.py
python3 -B "$d/inventory.py" --check
```

Pour vérifier aussi les deux CSV RTL, fournir les deux artefacts locaux
dans cet ordre. Ils sont conservés hors Git. Le script affiche les
largeurs de canaux et compare les deux empreintes du rapport. Le [générateur des profils](../tx-expiry-20261230/profiles.py) produit le deuxième fichier à partir des sources publiées, avant instrumentation SFD. Sans
`--check`, il régénère les CSV correspondant aux entrées fournies.

```sh
python3 -B "$d/inventory.py" --check --rtl \
  out/four-step-20261230/rtl/arty_top.v \
  out/t3-path-20261231/profiles/rtl/arty_top.v
```

Le script utilise le lecteur lexical de [contracts.py](../../../tools/formal/contracts.py)
sur `rtl/src/**/*.rs` hors code de test détecté. Il conserve les répétitions
et normalise les jetons avant comparaison. Une macro présente dans plusieurs
instances compte une fois en Rust. Les noms de cible sont reliés aux unités
par la table relue `TARGETS`. Le contrôle facultatif du RTL rapproche, pour
chaque instance, la liste complète des couples type et message en respectant
les multiplicités. Les cinq arbitres au même libellé sont distingués par
[leur câblage](../../../rtl/src/top_split32.rs#L81). Cette comparaison ne
démontre pas l’équivalence des prédicats.
