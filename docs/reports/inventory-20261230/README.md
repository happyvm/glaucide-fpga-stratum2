# Inventaire des tests Rust de Glaucide

30 décembre 2026 · [P0 U02](../../COMPLETION.md) · branche `opt/limiter-timing`

**Les sources du 16 décembre permettent de reconstituer le total de 1 315 avec 960 tests Glaucide et 355 tests TxHDL.** Le rapport du 18 décembre compte 1 120 tests Glaucide et indique séparément les 355 tests TxHDL. À périmètre Glaucide constant, le solde de ces deux dates est donc **+160**. Le passage de 1 120 à 996 s’explique ensuite par neuf ajouts nets et le retrait de 133 exécutions sur d’anciens bancs. Les quatre premiers lots locaux ajoutent 27 cas, soit **1 023**. Avec les 15 ajouts du lot amont, le total atteint **1 038**. Le contrôle `--candidate` des deux journaux de ce lot donne 1 037 réussites ordinaires, le test long réussi séparément et aucun retrait. La séparation du reset du PHY ajoute un contrôle au générateur, soit **1 039** tests réussis, dont 1 038 ordinaires et le test long. Le contrôle des références entre amonts ajoute cinq cas, soit **1 044** réussites avec le test long. Les quatre cas de renouvellement ARP et NDP portent le total à **1 048**, soit 1 047 tests ordinaires et le test long. Les cinq essais du filtre, du client et du servo portent le total à **1 053**, dont 1 052 ordinaires et le test long. Les deux tests de garde et de commande LI portent ce total à **1 055**, dont 1 054 ordinaires et le test long. Les deux essais du routeur et du calendrier portent le total à **1 057**, dont 1 056 ordinaires et le test long. Les deux tests de la marque de lancement et de la compensation portent le total à **1 059**, dont 1 058 ordinaires et le test long. Les deux tests d’annulation dans le MAC et le magasin TX portent le total à **1 061**, dont 1 060 ordinaires et le test long. Les deux tests d’admission et de débit MII portent le total à **1 063**, dont 1 062 ordinaires et le test long.

Le contrôle du retard cumulé ajoute un cas. Le contrôle de T3 au départ ajoute deux cas. Le lot 16 passe **1 066 tests Glaucide**, dont 1 065 ordinaires et le test long. Le rapprochement par nom donne 43 ajouts et aucun retrait depuis le lot des quatre sauts.

Les corrections KoD des lots 19 et 20 ajoutent chacune dix cas. **Le lot 20 passe 1 086 tests Glaucide**, dont 1 085 ordinaires et le test long. Depuis le lot des quatre sauts, le rapprochement des journaux avec les sources donne 65 nouvelles identités et deux anciennes absentes. Le scénario de réception d’un code sans action a changé de nom sur deux bancs, `top_native32` et `top_split32`, pour refléter le maintien de la sonde ouverte. Le solde est de 63 cas.

Le critère U02 est satisfait pour ces inventaires. Chaque écart de périmètre est chiffré, les cas exclus sont identifiés et les changements par suite sont [reproductibles](inventory.py). Les validations d’équivalence et les contrôles de livraison de U01 restent distincts.

## Unité de compte et niveau de preuve

On compte une fois chaque couple **cible Cargo et nom de test qualifié** de `ntp_fpga`, y compris les modules Rust du générateur et des ponts. Un fichier de scénarios partagé crée une instance dans chaque banc qui l’inclut. Le test long `clock_disc::trim_500_ppm_over_one_second`, ignoré par défaut, compte une fois après son exécution séparée. Les tests `should_panic` réussis restent inclus.

- Le [rapport du 16 décembre](../../timing.md#date-de-référence-et-rafale-icmp-16-décembre-2026) donne le total de 1 315 sans détailler la commande. À `babda83`, 799 déclarations `#[test]` donnent 960 instances dans Glaucide, dont quatre pour `top_gen`. Les trois autres membres du [workspace](../../../Cargo.toml) apportent 78 tests `txhdl`, 12 `txhdl_macros` et 265 `txhdl_parts`. Les manifestes et la [révision épinglée](../../../tools/setup.sh) de TxHDL sont identiques entre `babda83` et `b0fab50`. La décomposition du total est reconstruite à partir du dépôt. Le journal brut du 16 décembre ne fait pas partie des preuves disponibles.
- Le [rapport du 18 décembre](../../timing.md#vérifications-fonctionnelles-et-reproduction) distingue les 1 120 tests Rust de Glaucide, les 355 tests actifs de TxHDL et les 183 tests Python. Les deux exemples de documentation TxHDL marqués `ignore` restent hors des 355. Sur cette révision, le total comparable à 1 315 vaut **1 475**.
- Au 19 décembre, les **1 125** couples de `29099c5` correspondent exactement au [CSV de co-simulation](../cosim-local-20261219/results.csv). Les 1 124 actifs se répartissent en 1 042 `PASS`, six `PASS_IDLE_READY`, 27 `COMPILE_ONLY` et 49 `HOST_ONLY`. Le dernier cas est le test long ignoré. Les 1 479 tests actifs du [rapport consolidé](../cosim-local-20261219/README.md) comprennent 1 124 Glaucide et 355 TxHDL.
- À `73712ac`, les 995 réussites ordinaires et le test long ont été rapprochés des sources par nom. Pour les quatre lots locaux, les deux journaux de chaque lot ont été vérifiés par nom et par bilan libtest. Le [détail des ajouts](local.csv) permet de retrouver les quatre inventaires à partir de `73712ac` sans conserver les journaux dans Git.

Le comptage exclut les réexécutions d’un même cas, les permutations et les traces internes, les essais Python, les profils générés, les simulations MII indépendantes, les mutations, les preuves formelles et les sondes physiques. Les scénarios RFC constituent un sous-ensemble. Les 165 cas des neuf suites NTP de `babda83` excluent un exemple RFC 1071 dans `csum`. À `73712ac`, les [274 cas ciblés](../../ntp-rfc-tests.md) et quatre tests RFC 1071 donnent 278 noms sur 33 RFC. Dans l’inventaire par cible, 25 de ces noms figurent à la fois dans `top_native32` et `top_split32`, soit 303 instances.

## Passage d’un inventaire à l’autre

Le [tableau par suite](suites.csv) inclut les suites supprimées et les ajouts locaux. Les totaux historiques décrivent les instances définies dans chaque révision. Ils ne constituent pas une nouvelle exécution des versions anciennes.

| Révision ou lot local | Instances Glaucide | Solde | Explication |
|---|---:|---:|---|
| `babda83` | 960 | | Référence du 16 décembre hors TxHDL |
| `b0fab50` | 1 120 | +160 | 163 identifiants ajoutés, trois remplacés dans `clock_filter` et les extensions signées de `top_split32` |
| `29099c5` | 1 125 | +5 | Trois cas de statut, un de sélection et un de servo |
| `755b714` | 1 128 | +3 | Contrôles natifs ARP et ICMP sur 32 bits |
| `d9a9db8` | 1 016 | −112 | Retrait de neuf points d’entrée de test |
| `b9d9c52` | 995 | −21 | Retrait de deux bancs de transport octet |
| `871f744` | 996 | +1 | Transfert de mots larges sous blocage dans `split_clock` |
| [`73712ac`](../audit-20261230/coverage.md) | 996 | 0 | Un test des canaux de `top_gen` change de nom dans `f68daa4` |
| [`roadmap`](../roadmap-20261230/README.md) | 1 008 | +12 | Quatre cas de pont Chrony, trois du générateur, cinq du statut |
| [`step`](../clock-step-20261230/README.md) | 1 014 | +6 | Cinq cas du serveur et un du statut multihorloge |
| [`double-step`](../double-step-20261230/README.md) | 1 017 | +3 | Serveur, statut multihorloge et sélection mémorisée |
| [`four-step`](../four-step-20261230/README.md) | 1 023 | +6 | Deux cas du serveur, trois de l’horloge et un de la sélection mémorisée |
| [`upstream-step`](../upstream-step-20261230/README.md) | 1 038 | +15 | Mesures amont, sondages, gigue et discipline, vérifiés avec `--candidate` |
| [`reset`](../cdc-20261230/README.md) | 1 039 | +1 | Le générateur détecte un changement imprévu de l’instance PHY. Contrôle `--candidate` des deux journaux. |
| [`RefID`](../refid-20261230/README.md) | 1 044 | +5 | Deux cas client, deux du filtre et un de sélection. Contrôle `--candidate` des deux journaux. |
| [`ARP et NDP`](../neighbor-20261230/README.md) | 1 048 | +4 | Deux cas par cache. Contrôle `--candidate` des deux journaux. Les [26 cas X01](../xleave-20261230/x01.csv) et [38 cas C02](../neighbor-20261230/tests.csv) sont inclus dans le total. |
| [Discipline](../discipline-20261230/README.md) | 1 053 | +5 | Un essai du filtre, un du client et trois du servo. Les [cinq noms](../discipline-20261230/cosim.csv) concordent en co-simulation. Contrôle `--candidate` des deux journaux. |
| [Garde TX](../tx-guard-20261230/README.md) | 1 055 | +2 | Une garde transitoire dans le serveur et une commande LI à la frontière. Les [huit contrôles en co-simulation](../tx-guard-20261230/cosim.csv) incluent six tests existants. Contrôle `--candidate` des deux journaux. |
| [Latence TX](../tx-latency-20261230/README.md) | 1 057 | +2 | Expiration de la réservation et fin du dépliage en 2136. Les [cinq contrôles en co-simulation](../tx-latency-20261230/cosim.csv) incluent trois tests existants. Contrôle `--candidate` des deux journaux. |
| [Prise du SFD](../tx-launch-20261230/README.md) | 1 059 | +2 | Séquence de sortie du MAC et correction temporelle du magasin au passage par zéro. Les [quatre tests en co-simulation](../tx-launch-20261230/cosim.csv) couvrent sept traces. Contrôle `--candidate` des deux journaux. |
| [Annulation après arrêt TX](../tx-expiry-20261230/README.md) | 1 061 | +2 | Coupure des broches jusqu’au prochain créneau et retraits lors du passage par zéro de l’indice. Les [six tests en co-simulation](../tx-expiry-20261230/cosim.csv) couvrent 19 traces. Contrôle `--candidate` des deux journaux. |
| [Admission après saturation](../tx-admission-20261230/README.md) | 1 063 | +2 | Comptage des accords et débit du chemin scindé à 100 Mbit/s. Les [sept tests en co-simulation](../tx-admission-20261230/cosim.csv) couvrent 15 traces. Contrôle `--candidate` des deux journaux. |
| [Retard cumulé par trame](../tx-deadline-20261230/README.md) | 1 064 | +1 | Seuil de retard au lancement. Les [sept tests en co-simulation](../tx-deadline-20261230/cosim.csv) couvrent 21 traces. |
| [Comparaison de T3 au départ](../tx-accuracy-20261230/README.md) | 1 066 | +2 | Marquage du FCS et décision selon le mode de la réponse. Les [13 tests en co-simulation](../tx-accuracy-20261230/cosim.csv) couvrent 47 traces. Contrôle `--candidate` des deux journaux. |
| [KoD et retrait des associations](../kod-20261230/README.md) | 1 076 | +10 | Gestion des refus, invalidation des mesures et basculement de la discipline. |
| [Cadence du client](../kod-policy-20261230/README.md) | 1 086 | +10 | Neuf essais du client et un contrôle dans `security_client` donnent [130 traces concordantes](../kod-policy-20261230/cosim.csv). Deux changements de nom à effectif constant. |

### Les 133 exécutions retirées

Pour chaque identité disparue dans les deux migrations, le vérificateur retrouve le même nom de test dans le même fichier source inclus par une cible conservée. Le [rapport de migration](../cleanup32-20261219/README.md) décrit les architectures concernées. Les 941 déclarations restent présentes entre `755b714` et `b9d9c52`. La présence du même scénario sur le chemin natif ne démontre pas à elle seule une équivalence fonctionnelle entre deux architectures.

| Révision | Cibles retirées | Instances retirées | Cibles conservées |
|---|---|---:|---|
| `d9a9db8` | `eth_rx`, `eth_tx` | 11 + 14 | `eth_rx_native32`, `eth_tx_native32` |
| `d9a9db8` | `ipv4`, `ipv6` | 11 + 17 | `ipv4_native32`, `ipv6_native32` |
| `d9a9db8` | `udp4`, `udp6` | 16 + 19 | `udp4_tx_native32`, `udp6_tx_native32` |
| `d9a9db8` | `top_client`, `top_transport32`, `top_udp32` | 3 × 8 | `top_native32` |
| `b9d9c52` | `rx_path`, `tx_path` | 9 + 12 | `rx_transport32`, `tx_transport32` |

## Vérifier hors ligne

Depuis la racine du dépôt, avec Python 3.10 ou plus récent, l’historique Git accessible et le dépôt TxHDL épinglé déjà présent sous `third_party/hdl-txhdl`.

```sh
d=docs/reports/inventory-20261230
python3 -B "$d/inventory.py"
```

Le script lit les arbres Git en mémoire, suit les inclusions `include!` et `#[path]` de ces révisions, vérifie le rapport de co-simulation et compare le tableau par suite aux inventaires reconstruits. Il est spécialisé pour l’organisation de ces bancs. Une nouvelle macro générant des tests ou une nouvelle convention de modules nécessiterait de comparer à nouveau les noms à ceux de libtest.

Avec les journaux locaux de cette campagne, la commande suivante vérifie aussi les résultats de `out/{audit,roadmap,step,double-step,four-step}-20261230`. Les journaux ordinaires sont `cargo.log` pour l’audit et `tests.log` pour les quatre lots, auxquels s’ajoute chaque `slow.log`. Les fichiers de reprise ou de ciblage restent hors calcul.

```sh
python3 -B "$d/inventory.py" --logs
```

Pour une nouvelle révision, conserver séparément la sortie complète de `cargo test --release --offline --locked -p ntp_fpga` et celle du test long lancé avec `--test clock_disc -- --ignored`. Fournir ces deux journaux permet de repérer une suite manquante, un cas ignoré de plus ou un changement d’identifiant, même à total inchangé.

```sh
python3 -B "$d/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
```

Cette comparaison vérifie les noms et les résultats déclarés dans les journaux. La provenance du binaire doit être vérifiée séparément.
