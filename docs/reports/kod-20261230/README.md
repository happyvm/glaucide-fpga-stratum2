# R02 · Réponses de refus et de limitation NTP

Le dix-neuvième lot local du 30 décembre 2026 corrige trois comportements. Un code expérimental inconnu laisse la sonde en cours utilisable. Un refus validé retire les associations de ce serveur et leurs mesures. Les réponses de limitation du serveur entrelacé portent deux dates distinctes. **R02 reste ouvert** pour les [autres exigences du profil](../rfc-20261230/README.md#priorités-de-r02).

Les essais partent de `73712ac` et des modifications locales de la branche `opt/limiter-timing`. Ils utilisent les [cinq profils générés](profiles.csv), des clés synthétiques et des simulations locales. Aucune charge sur le LAN, aucune programmation de carte et aucun nouveau résultat de routage. Les chiffres de timing des lots précédents concernent d’autres versions du circuit.

Le [lot 20](../kod-policy-20261230/README.md) corrige les deux écarts observés en fin de ce lot et affine la sélection à port fixe. Les chiffres et les fichiers de référence ci-dessous décrivent le lot 19. Les liens de code visent la version publiée.

## Écarts reproduits

| Cas | Observation avant correction sur v9 | Résultat actuel |
|---|---|---|
| Code X inconnu puis réponse horaire correcte à la même requête | Avec `XENY`, zéro mesure et un échec | Une mesure et aucun échec. Sans réponse valide, une seule expiration à l’échéance d’origine. |
| Quatre sondes IPv6 vers une même adresse, ports locaux distincts, DENY sur la quatrième | Trois réponses tardives acceptées et un échec | Zéro mesure et quatre retraits. Le canal bloqué retarde les retraits sans en perdre ni en répéter. |
| RATE en mode entrelacé | T2 et T3 identiques à l’origine. Le contrôle historique du banc gigabit imposait cette égalité. | Origine inchangée, T2 et T3 distincts. La réponse entrelacée suivante reprend la paire confirmée. |

Le [§7.4 de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4) définit la portée de DENY et RSTR, le traitement des codes X non reconnus et la valeur indéfinie des dates de réception et d’émission d’un KoD. La [RFC 9748 §4.2](https://www.rfc-editor.org/rfc/rfc9748.html#section-4.2) réserve le préfixe X à l’expérimentation. L’interdiction d’émettre deux dates égales avec le mode entrelacé vient de la [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2). Le codage précis des deux bits de poids faible est un choix local.

## Effet sur le circuit

- Le [client](../../../rtl/src/ntp_client32.rs#L933) reconnaît X seulement à la strate zéro. Il écarte le paquet avant la décision d’accepter la réponse. Il conserve la sonde, la minuterie, la détection des doublons et la référence entrelacée. Ce rejet ne valide aucune signature.
- À la [prise des métadonnées](../../../rtl/src/ntp_client32.rs#L826), le client mémorise les associations actives de même famille et de même adresse, sur 32 bits en IPv4 et 128 en IPv6. Le port distant 123, le port local, l’origine, la validité de la requête et la signature éventuelle restent vérifiés pour l’association destinataire.
- Après validation de DENY ou RSTR, le [retrait](../../../rtl/src/ntp_client32.rs#L962) commence par cette association et poursuit par indice croissant. Le client ne réutilise le port mémoire qu’après acceptation de chaque événement. Il attend la fin de la série avant de traiter de nouvelles demandes. Il invalide les confirmations TX, le port aléatoire, les références temporelles et la possibilité de sonder le serveur. Les pertes périodiques ultérieures n’émettent aucun paquet vers cet amont.
- `PollMiss` occupe désormais 19 bits. Le bit 18 distingue le retrait, les bits 17 à 2 portent la génération d’horloge et les deux derniers identifient le pair. Le [filtre](../../../rtl/src/clock_filter.rs#L638) invalide les huit mesures et le gagnant retenu au premier retrait de la génération courante. Une mesure disponible garde la priorité sur la file des pertes. Les retraits anciens restent sans effet. Le [banc de discipline](../../../rtl/tests/client_sync.rs#L630) vérifie le basculement, la perte de synchronisation après le délai de grâce et la réacquisition.
- Sur le serveur entrelacé, le [champ T2](../../../rtl/src/ntp_server32.rs#L689) de RATE reprend les 62 bits de poids fort du nonce suivis de `10`, le [champ T3](../../../rtl/src/ntp_server32.rs#L731) les mêmes bits suivis de `11`. Ils ne constituent pas une mesure horaire. Le serveur classique conserve son codage antérieur. Les [attentes des bancs gigabit](../../../rtl/tests/support/native_gigabit_cases.rs#L265) distinguent explicitement ces profils.

## Portée opérationnelle

Une réponse acceptée sur une association en clair peut **aussi retirer une association signée vers la même adresse**. Le banc couvre les deux directions avec des ports locaux distincts et vérifie le rejet d’un mauvais tag sur la ligne signée. Réserver une adresse amont à un seul niveau de confiance. Cette recommandation concerne les serveurs interrogés par le FPGA. Les clients en clair et signés qui interrogent le FPGA peuvent toujours coexister. Voir les [précautions de configuration](../../security.md#refus-des-amonts-r02).

À port fixe partagé, le lot 19 donnait la priorité au premier indice actif correspondant. Le [client actuel](../../../rtl/src/ntp_client32.rs#L831) exige aussi une sonde en attente. Le [test du même point de terminaison](../../../rtl/tests/support/ntp_rfc_client.rs#L410) vérifie le rejet d’un refus portant l’origine de la seconde ligne. Un refus sur la première peut retirer un autre emplacement encore sans sonde. Une trame déjà remise au chemin TX peut finir son émission.

La configuration de carte est statique. Le groupe capturé doit rester stable pendant le retrait. Une désactivation administrative puis une réactivation permet de redémarrer les sondes. Vider les deux files avant cette réactivation. La génération d’horloge ne distingue pas deux utilisations successives d’un même emplacement sans saut. Une nouvelle mesure prioritaire pourrait donc être effacée par un retrait encore en file. La perte du dernier pair conserve le délai de grâce existant de 100 ms.

## Plafond de RATE

L’[erratum vérifié 3007](https://www.rfc-editor.org/rfc/inline-errata/rfc5905.html) corrige le sens du changement de cadence au §7.4. Il faut augmenter l’intervalle entre deux sondes après RATE. La [RFC 8633 §5.4](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.4) prévoit une limite raisonnable, laissée à l’implémentation, avec 13 comme borne supérieure conseillée de l’exposant.

Nous conservons le [plafond local de 10](../../../rtl/src/ntp_client32.rs#L46) pour la hausse provoquée par RATE. Il permet de ralentir de 16 à 1 024 secondes tout en bornant le retard de la prochaine tentative. Les [256 valeurs du champ Poll reçu](../../../rtl/tests/support/ntp_rfc_client.rs#L1011) laissent la première hausse inchangée. À partir de Poll 4, le [test de passage d’ère](../../../rtl/tests/support/ntp_rfc_client.rs#L1032) vérifie sept refus successifs et un succès. Les huit intervalles sont 32, 64, 128, 256, 512, 1 024, 1 024 et 1 024 secondes. Les doublons ne comptent pas deux fois. Une cadence configurée plus lente reste prioritaire. Cette justification porte sur la limite de chaque association. Le [lot suivant](../kod-policy-20261230/README.md) étend cette règle aux associations de même adresse.

## Deux écarts encore ouverts

Le [banc d’observation](policy.rs) a produit [36 relevés](policy.csv) sur une copie de travail, hors de l’inventaire Rust. Il couvre IPv4 et IPv6, en clair et avec CMAC, avec confirmation de T1. Ce relevé sert de témoin avant correction.

1. **Codes sans action.** Après `INIT`, `STEP` ou le code témoin `ZZZZ`, les 12 essais donnent un échec immédiat et aucune mesure quand la réponse valide suit sur la même sonde. Avec `XENY`, les quatre essais donnent zéro échec et une mesure. Le [§7.4(d) de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4) prévoit l’abandon des autres KoD après inspection. Étendre l’essai sur la même sonde et à son échéance aux codes sans action. Conserver des témoins distincts pour une véritable réponse non synchronisée.
2. **RATE sur plusieurs associations.** Les lignes `RATE0` et `RATE1` désignent l’indice ciblé parmi deux sondes visant une même adresse sur des ports locaux distincts. La réponse horaire de l’autre association reste exploitable, mais une nouvelle sonde part dans les deux secondes dans les huit essais. Dans cette version, le client augmentait uniquement l’exposant de l’indice ciblé. Vérifier la cadence cumulée du serveur, y compris les rafales, les résolutions déjà engagées et l’alternance des indices. Conserver les mesures légitimes déjà en vol et isoler les autres adresses.

## Éléments de vérification

| Contrôle | Résultat et portée |
|---|---|
| Rust | 1 075 succès ordinaires dont 149 sur le banc multihorloge, puis le test long de correction à 500 ppm. L’[inventaire par nom](../inventory-20261230/inventory.py) confirme 1 076 succès. Dix nouveaux tests, sept dans le [client](../../../rtl/tests/support/ntp_kod.rs), deux dans le [filtre](../../../rtl/tests/clock_filter.rs#L1131) et un dans la discipline. Les [cas RATE](../../../rtl/tests/support/ntp_rfc_wire.rs#L1166) couvrent zéro, le maximum et un nonce ordinaire, sur les deux familles en clair et avec CMAC. |
| Python | 226 tests sur les cinq suites locales. Les quatre contrôles du générateur de matrice sont comptés séparément. |
| Co-simulation | Les [dix nouveaux tests](cosim.csv) rejoués par le [pilote](cosim.sh) donnent 198 traces concordantes entre Rust et Verilog, dont 64 sur les refus signés et mixtes. |
| Correspondance RFC | 289 correspondances au lot 19, puis [290 au lot suivant](../rfc-20261230/matrix.md) pour 278 scénarios inchangés en nombre. Le [banc Poll](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L76) compare aussi les deux chemins à Poll 6. Il parcourt 2 048 séquences et 96 réactivations distinctes. |
| Traversée des files | [96 essais](loss.csv) dont 16 sur le retrait courant ou périmé, pour quatre pairs et deux phases. Les [84 contrôles du producteur](../discipline-20261230/loss/producer.csv) et les [cinq mutations](../discipline-20261230/loss/mutations.txt) reproduisent leurs résultats. |
| Client CMAC | Les [12 résultats de référence](../cmac-backpressure-20261230/results.csv) coïncident pour les blocages de 0, 17, 257 et 4 096 cycles. Le banc consomme les 33 824 mots de 712 réponses, y compris les témoins d’expiration. |
| Simulation Verilog | Le filtre retrouve les 1 100 résultats des vecteurs de référence. Le banc indique maintenant la même génération `0x4005` pour les mesures et les pertes ordinaires. Le banc de sélection reproduit 1 994 événements sur 473 scénarios. La comparaison des moteurs de discipline couvre 191 824 cycles et 432 résultats. |
| Canaux du profil scindé | Les 32 codecs de métadonnées et le contrôle de préfixe IPv6 passent. Avec les différentes variantes des files et des métadonnées, les données MII et les cycles coïncident sur 3 388 demi-octets. Les quatre sondes françaises ajoutent 1 104 demi-octets identiques entre profils complet et compact. |
| Trafic mixte | [Dix simulations MII](mix.csv) avec 288 trames de charge puis 80 sondes au total, dont 22 RATE, douze en clair et dix signés. Les [mesures par trame](../network-20261230/mix/frames.csv) sont identiques à v9. Le maximum NTP sous charge atteint 123,059 µs. Les vérificateurs de dates ancien et nouveau rejettent chacun les journaux de l’autre version. |

La [preuve locale](proof.py), rejouée sur les profils scindés `plain`, `rtl` et `full`, vérifie la capture du masque, le rejet des codes X et la transition lors du retrait. La progression d’un cran suppose que l’indice courant figure dans le masque et que la sortie accepte le message. En cas de blocage, le client conserve son état. La preuve serveur traite séparément la décision et la sélection des champs, avec sorties de registres arbitraires. La simulation vérifie la continuité du nonce entre ces étapes. Les [quatre mutations détectées](proof.txt) suppriment respectivement le traitement de X, les autres associations, la poursuite du retrait et la distinction des deux dates. Ces propriétés locales ne démontrent ni un délai de service absolu, ni l’intégralité du trajet sur carte.

## Rejeu local

Depuis la racine, dans un environnement sans clés privées, avec Rust, Python 3, Icarus, Yosys et les [outils de co-simulation](../../../tools/cosim/README.md). Utiliser un répertoire neuf et laisser les clés synthétiques dans ce répertoire.

```bash
set -euo pipefail
d=docs/reports/kod-20261230
r=docs/reports
work=$(mktemp -d)
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast > "$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored > "$work/slow.log" 2>&1
python3 "$r/inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
for suite in golden golden/ntpclient formal ntpperf mixed
do
  python3 -m unittest discover "tools/$suite"
done
python3 tools/formal/contracts.py
bash "$d/policy.sh" "$work/policy" > "$work/policy.csv"
diff -u "$r/kod-policy-20261230/policy.csv" "$work/policy.csv"
bash "$d/cosim.sh" "$work/co" > "$work/cosim.csv"
diff -u "$d/cosim.csv" "$work/cosim.csv"
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
python3 "$r/tx-expiry-20261230/profiles.py" target/release/top_gen "$work/profiles" > "$work/profiles.csv"
diff -u "$r/kod-policy-20261230/profiles.csv" "$work/profiles.csv"
rtl="$work/profiles/rtl/arty_top.v"
python3 tools/formal/arty_metadata.py "$rtl"
python3 tools/mixed/check_arty_channels.py target/release/top_gen
for profile in plain rtl full
do
  python3 "$d/proof.py" "$work/profiles/$profile/arty_top.v" > "$work/$profile.proof"
  diff -u "$d/proof.txt" "$work/$profile.proof"
done
bash tools/formal/selected_stages.sh "$rtl"
bash tools/formal/filter_restart.sh "$rtl"
bash tools/formal/filter_client.sh "$rtl"
bash tools/mixed/check_selected.sh "$rtl"
bash "$r/upstream-step-20261230/vectors.sh" "$rtl"
python3 "$r/upstream-step-20261230/check.py" "$rtl" --mutations
python3 "$r/discipline-20261230/proof/loss.py" "$rtl"
loss="$r/discipline-20261230/loss"
python3 "$loss/replay.py" "$rtl" > "$work/loss.csv"
diff -u "$d/loss.csv" "$work/loss.csv"
python3 "$loss/producer.py" "$rtl" > "$work/producer.csv"
diff -u "$loss/producer.csv" "$work/producer.csv"
python3 "$loss/mutate.py" "$rtl" > "$work/mutations.txt"
diff -u "$loss/mutations.txt" "$work/mutations.txt"
mix="$r/network-20261230/mix"
python3 "$mix/traffic.py" "$rtl" "$work/mix" --distinct-kod > "$work/mix.csv"
diff -u "$d/mix.csv" "$work/mix.csv"
diff -u "$mix/frames.csv" "$work/mix/frames.csv"
```

Pour reproduire le contrôle des blocages CMAC, suivre la [préparation amont avec les deux clés publiques](../cmac-validation-20261230/README.md#rejeu), puis lancer [le banc de pression](../cmac-backpressure-20261230/check.py) avec le fichier `upstream/arty_top.v` de cette génération. Le contrôle ci-dessus concerne le module client et ses canaux. Le trafic MII signé utilise séparément le profil serveur à clés synthétiques.

Le [rejeu RFC](../rfc-20261230/README.md#reproduire) contrôle séparément les résultats nommés. Le paramètre `--distinct-kod` sélectionne le codage actuel de RATE. L’omettre pour rejouer les anciens journaux du lot 17.
