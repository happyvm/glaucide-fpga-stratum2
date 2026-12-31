# Couverture Rust et scénarios TX du 30 décembre 2026

Révision `73712ac` · [Dossier de contexte TX](audit-context/DOSSIER.md) · [Détail par fichier](coverage-counts.csv) · [Feuille de route](../../feature-roadmap.md#campagne-daudit-en-cinq-passes)

**Les 996 tests Rust instrumentés passent.** La bibliothèque atteint **97,12 % des lignes** et **92,86 % des issues de branche** mesurées. L’ensemble de `rtl/src`, outils compris, atteint respectivement **84,63 % et 43,14 %**. Ces taux décrivent les positions Rust que le compilateur expose. Ils ne donnent pas la couverture des transitions matérielles ni celle d’un bitstream.

**L’observation des attributions change l’interprétation du taux de couverture.** Les tests multihorloges atteignent 8/8 issues Rust de `ip_arb32.rs` et 4/4 de `tx_arb32.rs`. Sur les 62 scénarios MII examinés séparément, une seule attribution se fait avec plusieurs demandes présentes. Aucune des 23 réponses dépassant 200 µs ne présente cette situation. Modifier uniquement le départage des demandes simultanées ne changerait donc pas la première décision à l’origine de ces 23 attentes dans les traces observées.

## Quatre groupes de mesure

Les deux premiers groupes font partie des 996 tests. Le dernier ajoute huit générations locales avec un fichier synthétique pour les variantes signées. Les comparaisons portent sur le même ensemble de positions par périmètre.

| Groupe | Périmètre | Lignes atteintes | Issues de branche atteintes |
|---|---|---:|---:|
| 4 campagnes déterministes de trames | Bibliothèque | 5 662 / 11 197 · 50,57 % | 205 / 378 · 54,23 % |
| 148 tests `top_split32` | Bibliothèque | 9 711 / 11 197 · 86,73 % | 313 / 378 · 82,80 % |
| 996 tests | Bibliothèque | 10 874 / 11 197 · 97,12 % | 351 / 378 · 92,86 % |
| 996 tests | Générateur `top_gen` et ses modules | 599 / 693 · 86,44 % | 39 / 90 · 43,33 % |
| 996 tests et 8 générations | Générateur `top_gen` et ses modules | 683 / 693 · 98,56 % | 74 / 90 · 82,22 % |
| 996 tests | Tout `rtl/src` | 11 473 / 13 556 · 84,63 % | 390 / 904 · 43,14 % |
| 996 tests et 8 générations | Tout `rtl/src` | 11 557 / 13 556 · 85,25 % | 425 / 904 · 47,01 % |

- Les [quatre campagnes](../../../rtl/tests/security_robustness.rs#L554) emploient des graines fixes et le [serveur seul en simulation](../../../rtl/tests/security_common/mod.rs#L393). Elles ne constituent pas une campagne adaptative guidée par la couverture.
- Les [tests multihorloges](../../../rtl/tests/top_split32.rs#L6) réutilisent des scénarios et plusieurs configurations. Une position atteinte avec un paramétrage peut rester absente d’un autre.
- Les 58 exécutables de test incluent six cibles sans cas enregistré. Les six binaires hôtes de livraison sont aussi pris en compte pour construire le dénominateur. Parmi les 87 fichiers Rust suivis sous `rtl/src`, 71 ont au moins un point exporté, dont 62 hors `bin`. Les 16 autres n’ont pas de pourcentage attribuable dans cette mesure.
- La [liste des huit invocations](coverage.py#L39) couvre serveur seul, client, profil scindé, ACOnet et les quatre modes de canaux du profil France mixte. Elle vérifie la génération d’un fichier non vide. La [validation indépendante du contenu](fr_profile.py) et les [cas de provisionnement ambigu](provision.py) restent des contrôles distincts.

## Ce qui reste à couvrir

| Constat | Interprétation et contrôle à distinguer |
|---|---|
| Les cinq autres binaires représentent 1 666 lignes et 436 issues sans exécution dans ces groupes. | [chrony_bridge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L305) et [ntpperf_bridge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L875) concentrent 1 547 de ces lignes et 434 issues. Priorité aux tests locaux du décodage, du temps virtuel et de la sortie des processus. Les campagnes antérieures hors Cargo ne contribuent pas à cette mesure. |
| Dix lignes du générateur restent absentes après les huit invocations. | Elles portent sur [la validation des amonts Chrony](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L186) et [le choix du profil](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L218). Distinguer une compilation Chrony avec données synthétiques des profils France signés côté serveur. Les [constantes de compilation](../../../rtl/src/config.rs#L266) demandent une matrice de builds. |
| Le [serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L669) atteint 520/520 lignes dans `top_split32`, mais 20/26 issues. | Les six issues manquantes correspondent à la variante `XL == false` sur les lectures conditionnelles. La suite globale couvre les 26 issues, sans attribution à une image précise. |
| [CommandSend](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/split_clock.rs#L363) et [FastCommandSend](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/split_clock.rs#L389) restent sans observation de la sortie indisponible à cet endroit. | Établir pour chaque instance si le contrat aval rend ce cas possible. Séparer blocage d’un mot ordinaire et impulsion de saut. |
| [MiiTxG](../../../rtl/src/mii_tx.rs#L314) et [TxWords32G](../../../rtl/src/tx_words32.rs#L620) ont chacun une issue manquante dans un contrôle d’invariant. | Vérifier le sens de l’assertion avant de fixer un objectif de couverture. L’échec d’une condition de sûreté n’est pas un cas nominal à exiger. |
| 165 lignes sans exécution dans quatre fichiers dédiés au formel. | [CRC octet](../../../rtl/src/crc_equiv.rs#L2), [CRC mot](../../../rtl/src/crc_word_equiv32.rs#L2), [en-tête IPv4](../../../rtl/src/ipv4_hdr_equiv.rs#L2) et [test de la chaîne formelle](../../../rtl/src/formal_smoke.rs#L2). Les conserver dans le dénominateur publié et suivre leurs preuves séparément. |
| [Servo](../../../rtl/src/servo.rs#L227) atteint 436/446 lignes et n’a aucune branche exportée. | Les dix lignes restantes appartiennent au banc d’équivalence des seuils. Zéro branche exportée ne signifie pas que tous les états ont été visités. Les multiplexeurs, expressions sur `Bit` et macros TxHDL appellent des témoins matériels. |

## Couverture fonctionnelle des attributions TX

Ce rejeu utilise le profil de simulation `Board`, la strate 16 et une association synthétique. Le [banc d’origine](../tx-wait-20261222/measure.py#L51) fournissait 24 combinaisons à intervalle minimal et 26 variantes de taille ou d’espacement. Les [12 nouveaux scénarios](tx-neighbours.csv) ajoutent, pour chaque famille et chaque mode NTP, les voisins manquants (aucun puis ICMPv6, ICMPv4 puis ICMPv4, ICMPv6 puis ICMPv6). La grille comporte désormais **36/36 combinaisons** de deux familles, deux modes et trois choix avant et après la requête. Chaque écho de la grille transporte 1 452 octets de données. Le balayage de phase et de taille reste partiel.

Le [moniteur passif](grant_watch.sv) relève les requêtes à l’entrée des arbitres sur les fronts réseau à 50 MHz. Une concurrence au moment du choix exige plusieurs entrées valides **et** une prise effective. Un cycle d’attente correspond à une entrée valide dont le consommateur n’accepte pas le transfert. Les colonnes `wait_eth` incluent les en-têtes IP des échos aussi bien que ceux du NTP. Les [62 lignes de résultats](tx-grants.csv) reprennent à l’identique les colonnes communes des 50 essais d’origine et des 12 ajouts.

| Observation | IP v4 | IP v6 | Ethernet |
|---|---:|---:|---:|
| Scénarios avec concurrence au moment d’une attribution | 1 | 0 | 0 |
| Scénarios avec au moins un cycle d’attente UDP vers IP ou IP vers Ethernet | 13 | 0 | 16 |
| Réponses NTP dont la prise du descripteur dépasse les 20 ns ordinaires à cet étage | 13 | 0 | 14 |
| Parmi ces réponses, nombre de durées SFD RX → SFD TX supérieures à 200 µs | 11 | 0 | 12 |

Le seul choix simultané a lieu en IPv4 signé, avec un écho IPv6 avant, un écho IPv4 après et 320 ns d’espacement supplémentaire. Le SFD TX NTP arrive à 123,046 µs. Les délais des deux cas supplémentaires avec deux échos IPv4 encadrant une demande signée atteignent **253,566 µs en IPv4** et **255,166 µs en IPv6**. L’attente du descripteur NTP vaut respectivement 116,000 µs à IP et 115,980 µs à Ethernet, délai ordinaire inclus.

Le maximum observé sur les 62 scénarios est de 255,486 µs entre SFD. L’écart T3 − SFD TX le plus négatif vaut −237,115 µs. Ces valeurs proviennent du profil scindé de simulation. Elles ne constituent ni un plafond garanti ni une mesure physique. Les [contrats locaux](audit-context/DOSSIER.md#invariants-entre-fonctions) expliquent pourquoi la présence d’une demande plus tôt dans la chaîne ne réserve pas la prochaine attribution.

Le prochain objectif de couverture fonctionnelle est de distinguer, pour les deux familles, une prise en concurrence, un descripteur retardé par une trame déjà attribuée et une réponse en mémoire derrière une émission en cours. Les [attentes des files et confirmations](audit-context/DOSSIER.md#hypothèses-et-questions-ouvertes) restent à examiner avec les hypothèses de progression de l’aval.

## Méthode et reproduction

Le [script de collecte](coverage.py) utilise l’inventaire JSON de Cargo. Le [filtre rustc](coverage-rustc.sh) active les compteurs uniquement pour les cibles de Glaucide. TxHDL reste intact et ses dépendances ne sont pas instrumentées. Les exécutions sont isolées par test, y compris [le test long](../../../rtl/tests/clock_disc.rs#L290). Chaque fichier de profil est relié à son exécutable. Les sorties de `--list` restent hors mesure.

La fusion directe de profils d’exécutables différents a produit des avertissements LLVM sur des fonctions incompatibles. Le rapport fusionne les profils **par exécutable**, puis fait l’union des positions source après export. Une ligne LCOV compte une fois par fichier et numéro de ligne. Pour chaque condition exportée en JSON, les issues vraie et fausse comptent séparément avec leurs positions de début et de fin. Une issue vue dans plusieurs instanciations reste comptée une seule fois. Un diagnostic de l’export arrête la mesure.

Les quatre groupes ont un dénominateur commun. Les points des binaires non exécutés sont conservés à zéro avec `-empty-profile`. Les pourcentages utilisent la somme des points, sans moyenne par fichier. Les bibliothèques et outils sont séparés. Le code de test inclus dans un fichier de production peut figurer dans son décompte. Les fichiers de tests externes, dépendances, scripts Python et HDL généré sont exclus des taux Rust.

Depuis la racine, avec le cache Cargo du dépôt, Rust nightly du 21 août 2026 pour les branches et les outils LLVM 23.1.5 de Rust stable 1.100.1. Les répertoires de résultats doivent être neufs.

```sh
set -eu
d="$PWD/docs/reports/audit-20261230"
work=$(mktemp -d)
host=$(rustc +stable -vV | sed -n 's/^host: //p')
export PATH="$(rustc +stable --print sysroot)/lib/rustlib/$host/bin:$PATH"
CARGO_TARGET_DIR="$work/build" RUSTC_WRAPPER="$d/coverage-rustc.sh" \
  LLVM_PROFILE_FILE="$work/init/%m-%p.profraw" \
  cargo +nightly-2026-08-21 test -j 12 --target "$host" --release --offline \
  --locked --no-run -p ntp_fpga --message-format=json > "$work/artifacts.jsonl"
python3 -B "$d/coverage.py" "$work" run > "$work/test.log"
python3 -B "$d/coverage.py" "$work" report
cmp "$work/results/counts.csv" "$d/coverage-counts.csv"
```

Le répertoire `results` conserve les positions absentes dans `*.missing`. Les compteurs peuvent changer avec le compilateur. Pour le rejeu RTL, ajouter Icarus Verilog et `vvp` au chemin de recherche, puis utiliser le générateur courant en mode release.

```sh
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
python3 -B "$d/tx_matrix.py" > "$work/extra.csv"
cmp "$work/extra.csv" "$d/tx-neighbours.csv"
python3 -B "$d/tx_matrix.py" --grants > "$work/grants.csv"
cmp "$work/grants.csv" "$d/tx-grants.csv"
```
