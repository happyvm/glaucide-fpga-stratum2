# Audit local de sécurité et de performance du 30 décembre 2026

Branche `opt/limiter-timing`, révision `73712ac4dc1038a2d74992bff7aec6bbcdb9bad9`. TxHDL est resté à la révision `cacb24130d7a4b81234ac415b96d7ce154675f0e` épinglée par le projet. L’audit porte sur la configuration, les interfaces de flux, la chaîne temporelle et la reproductibilité des résultats. Aucune charge réseau, programmation, consultation de l’exporteur actif ou nouvelle exécution de Vivado. La [roadmap](../../feature-roadmap.md) décrit les critères proposés pour le prochain candidat.

**Décision proposée.** Garder le profil en laboratoire. Les contrôles de transport passent, mais ils ne garantissent pas la cohérence du statut NTP à la source. Il reste à fiabiliser la génération de l’image, à traiter les changements d’époque et à borner l’erreur de T3 sous charge.

La [revue des pratiques Rust](rust.md) complète cet audit avec les conflits d’options, deux tests par mutation du profil français, les bornes des accès mémoire et les diagnostics Clippy. Les [priorités Rust](../../feature-roadmap.md#priorités-rust) précisent les critères de sortie.

La [grille de maturité](maturity.md) évalue neuf axes sur pièces. Le [modèle de menaces](glaucide-fpga-stratum2-threat-model.md) compare neuf scénarios pour le LAN et une éventuelle exposition Internet du service mixte. Les [cinq passes de qualification](../../feature-roadmap.md#campagne-daudit-en-cinq-passes) relient les actions restantes aux preuves attendues.

La [mesure de couverture LLVM](coverage.md) porte sur les 996 tests Rust et huit générations supplémentaires. Le [dossier de contexte](audit-context/DOSSIER.md) suit huit fonctions jusqu’au SFD et à sa confirmation. Un observateur passif distingue les demandes simultanées des attentes derrière une voie déjà attribuée sur [62 simulations TX](tx-grants.csv), dont 12 nouvelles.

Les [tests par propriétés](property/README.md) comparent la simulation Rust au modèle Python et vérifient les transitions cycle par cycle. Trois contre-exemples réduits reproduisent un décalage de LI sur le bloc Verilog à 25 MHz. Les essais génératifs sont comptés séparément des 996 tests de référence.

Les [tests par mutation](mutation/mutation-testing-report.md) mesurent les écarts détectés par les suites Rust ciblées (17/67), puis avec les contrôles complémentaires (66/67, un témoin équivalent). Les [traces](mutation/traces.txt) montrent pourquoi la fermeture de la fenêtre LI exige une horloge qui franchit minuit sans réinitialiser le bloc. Les [priorités](../../feature-roadmap.md#tests-par-mutation) distinguent cette régression simulée du délai d’ouverture observé sur le Verilog d’origine.

**Suivi après correction.** Le [premier lot de la roadmap](../roadmap-20261230/README.md) fournit le nouveau bilan, les preuves et les traces MII. Cet audit conserve les constats et les bancs de la référence `73712ac`. La comparaison historique de mutations utilise le générateur, les sources et le banc MII de cette révision.

## Sécurité et configuration

| Priorité | Preuve locale | Conséquence et action |
|---|---|---|
| P0 | [top_gen.rs](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L180) utilise `find_map` avec le préfixe `--cmac-server-keys=`. Le [banc de provisionnement](provision.py) compare le Verilog de cinq générations. | Avec le dossier de sortie en premier, une option séparée de son argument produit exactement le serveur sans table active. Une option répétée conserve la première table même quand le second fichier est absent. Refuser les arguments ambigus et vérifier le profil effectif sans journaliser les clés. |
| P0 | [Le profil français](../../../rtl/src/config.rs#L254) hérite du quota et des constantes publiques de développement. Le Verilog scindé donne 8 pour `rate_limit`, 1 pour `kod_enable` et 4 096 pour `leak` en Q16. | Le quota s’applique aux compteurs partagés. Une fois atteint, l’[admission probabiliste](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L581) et les KoD produisent encore du trafic. Aucun plafond global de huit réponses par source et par seconde n’est démontré. Inclure les deux types de réponse dans les futurs budgets. |
| P0 | Les [trois passes de revue](../rust-review-20261222/README.md) livrent 20 tests supplémentaires, dont des cas où la date et le statut publiés ne sont plus cohérents. | Les 20 écarts ont été reproduits le 22 décembre dans une copie de travail. Certains portent sur des choix de politique ou des entrées hors contrat. Les trier individuellement. Les 996 tests de ce jour ne les incluent pas. |
| P1 | [Les workflows](../../../.github/workflows/ci.yml#L5) et [la matrice formelle](../../../.github/workflows/formal.yml#L12) déclarent toujours des déclencheurs. | Vérifier le réglage distant avant publication. Aucun workflow déclenché ni modifié par cette revue. |

Le témoin sans fichier, la table de test correctement provisionnée et le rejet d’un fichier inexistant passé seul sont vérifiés par le banc. Une signature serveur ne configure pas les amonts et ne force pas tous les clients à s’authentifier. Les clés des tests sont synthétiques. Le [modèle de menace](../../security.md) détaille les limites concernant le réseau de voisinage, la télémétrie, les secrets et la chaîne de construction. Cette revue fonctionnelle ne vaut ni analyse des avis de sécurité des dépendances ni qualification pour une exposition publique.

## Performance et précision

Les [relevés physiques du 19 décembre](../sfd-latency-20261219/README.md) proviennent de l’image SFD. [Le vérificateur](check.py) relit les huit séries de 256 mesures et contrôle les profils, les séquences, la conversion des ticks 32.32 en microsecondes et les statistiques publiées. Il calcule la médiane des deux valeurs centrales et utilise le rang supérieur pour p95 et p99. Il ne fait aucun arrondi avant la comparaison des résumés à trois décimales.

| Profil | P50 à vide (µs) | P50 sous ICMP (µs) | P95 sous ICMP (µs) | Au-dessus de 200 µs en charge |
|---|---:|---:|---:|---:|
| IPv4 clair | 10,105 | 122,810 | 123,125 | 0/256 |
| IPv4 CMAC | 16,735 | 123,035 | 253,605 | 29/256 |
| IPv6 clair | 11,825 | 123,035 | 123,125 | 0/256 |
| IPv6 CMAC | 18,445 | 122,805 | 255,195 | 32/256 |

Les captures à 89,92 Mbit/s contiennent **61 dépassements sur 512 sondes signées** (11,9 %) et aucun sur 512 sondes en clair. Cette proportion dépend du trafic et de sa phase. Elle ne constitue pas un taux prédit.

Le [rejeu sur MII simulé](../tx-wait-20261222/README.md) reproduit à l’octet près le CSV de 50 scénarios. Il utilise `Board`, une clé publique de test et la strate 16. Le banc physique utilisait le profil français synchronisé. Les étapes internes suivantes concernent le rejeu, à intervalle minimal avec un écho IPv6 avant et un écho IPv4 après la requête signée.

| Phase ou erreur | IPv4 CMAC | IPv6 CMAC |
|---|---:|---:|
| Attente dominante avant commit | 116,000 µs devant IPv4 | 115,980 µs devant Ethernet |
| Commit → SFD TX | 121,693 µs | 121,593 µs |
| Publication du pointeur, incluse dans l’attente précédente | 93 ns | 113 ns |
| T3 − SFD TX confirmé | −236,835 µs | −236,715 µs |
| Premier intervalle supplémentaire testé supprimant le pic | 320 ns | 360 ns |

L’écho suivant a déjà obtenu la voie quand le descripteur NTP signé devient disponible. À ces phases, changer uniquement l’ordre de priorité des demandes simultanées laisserait subsister le retard. Comparer une réservation bornée au moment des métadonnées NTP aux [arbitres IP](../../../rtl/src/ip_arb32.rs) et [Ethernet](../../../rtl/src/tx_arb32.rs). Une trame déjà sur le lien impose encore un délai. Mesurer séparément la progression des autres sources, le SFD RX → SFD TX et T3 − SFD TX. Le RTT NTP soustrait T3 − T2.

## Portée de la vérification

- **Rust** — 995 réussites et un test ignoré par défaut, rejoué avec succès à part. Les 996 réussites comprennent les 148 scénarios de `top_split32` et les 30 régressions des trois bancs `security_*`. Les 278 noms de tests RFC distincts donnent 303 exécutions sur 33 RFC avec les réutilisations de bancs.
- **Python** — 65 tests du protocole, 111 du client, 12 du diagnostic et 20 des contrats. Le contrôleur de contrats annonce zéro erreur et 18 avertissements. La construction Rust émet aussi des avertissements.
- **Équivalence des flux** — les [canaux Arty](../../../tools/formal/arty_channel.sh) correspondent à la référence sur les 31 largeurs générées. La [file fusionnée](../../../tools/formal/arty_metadata_chain.sh) reproduit deux étages enregistrés sous blocages et resets arbitraires, par PDR sur deux bits indépendants. Les tests comparent les transferts TxHDL et les mots enregistrés. Les ports transactionnels internes ne sont pas déclarés compatibles AXI-Stream.
- **Comparaison MII** — 3 388 demi-octets identiques en valeur et en cycle sur le trafic mixte, puis 1 104 pour les quatre sondages français. Le [banc](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/tools/mixed/check_arty_channels.py#L242) contrôle aussi les réponses décodées.
- **Pont de confirmation TX** — [PDR sans borne](../../../tools/formal/event_cross_harness.v) sur le module émis avec horloges liées 100/50 MHz et deux ordres de sortie de reset. L’entrée reste stable jusqu’à acquittement. Les données de 140 bits et la disponibilité du consommateur sont libres. Le témoin de trois livraisons acquittées est atteint au pas 59. Aucune borne de latence sans hypothèse de progression.
- **Nouvelle preuve du récepteur SFD** — [ring.v](ring.v) et [ring.sby](ring.sby) comparent le [récepteur réel](../../../rtl/hdl/arty_debug_sfd.v#L68) à une référence indépendante. Après deux cycles de reset, les événements sont arbitraires et espacés d’au moins trois fronts de destination. La preuve par induction contrôle les deux compteurs modulo 2³² et les 16 mots, y compris les emplacements qui doivent rester inchangés. Le témoin de deux acceptations et d’un rejet est atteint au pas 13. Le modèle abstrait l’échantillonnage à 50 MHz. Il ne vérifie ni la production de l’intervalle entre événements, ni la métastabilité, ni la capacité de lecture UART. Le banc à deux horloges de `tools/ntpperf` complète cette preuve.

**Contrôle négatif du banc.** Sur une copie temporaire de [ring.v](ring.v), le délai minimal entre deux lancements a été réduit de trois à deux fronts. Après retrait des trois assertions auxiliaires reliant le mot maintenu aux étages de référence, une recherche bornée à dix pas échoue au pas 7 sur les sorties du récepteur. Ce résultat justifie l’hypothèse de maintien. Il ne démontre pas qu’un tel espacement existe sur la carte.

## Reproduire localement

Depuis la racine du dépôt, après installation des dépendances. Versions du rejeu local — Cargo 1.100.1, Icarus Verilog 13.0, Yosys 0.66 avec ABC, SBY 0.72 et Z3 4.13.3. Les commandes de [tests Rust et Python](../../user-guide.md#4-tests) sont communes aux profils.

```sh
d=docs/reports/audit-20261230
t=$(mktemp -d)
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
target/release/top_gen "$t/fr" --with-client --native32 --split-clocks --fr-upstream
bash tools/formal/arty_channel.sh "$t/fr/arty_top.v"
bash tools/formal/arty_metadata_chain.sh "$t/fr/arty_top.v" "$t/chain"
bash tools/formal/event_cross.sh "$t/fr/arty_top.v" "$t/event"
sby --prefix "$t/ring" "$d/ring.sby"
PYTHONPATH=. python3 -B tools/mixed/check_arty_channels.py target/release/top_gen
PYTHONPATH=. python3 -B docs/reports/tx-wait-20261222/measure.py > "$t/results.csv"
python3 -B "$d/check.py" "$t/results.csv"
```

Le contrôle suivant est séparé car il retourne **2** sur `73712ac`, une erreur pour chaque forme ambiguë acceptée. Après correction, le résultat attendu est zéro.

```sh
python3 -B docs/reports/audit-20261230/provision.py target/release/top_gen
```
