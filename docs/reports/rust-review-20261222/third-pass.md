# Troisième revue Rust — Qualification des amonts, publication NTP et redémarrage

Branche `opt/limiter-timing`, révision `73712ac`. Les [deux premières passes](README.md) restent applicables. Tous les essais ci-dessous sont locaux. Les jeux de données sont synthétiques. Aucun changement de la logique Rust, de TxHDL ou de la carte.

**À traiter en premier sur le profil français** — La gigue peut rester nulle pendant que la dispersion diminue, jusqu’à rendre quatre amonts instables admissibles. Indépendamment, le serveur peut combiner le nouveau vote de seconde intercalaire avec l’ancienne strate. Le second défaut est visible dans les octets NTP transmis en simulation.

## 1. La gigue du premier échantillon peut rester à zéro

**Risque de qualification erronée.** Le banc `ClientSync<BoardFrance, true>` injecte quatre tours à 64 s d’intervalle, sans saut d’horloge. Les quatre amonts de strate 1 reçoivent chacun les mêmes couples de délai et de décalage. Le point à 1 ms est le seul à décalage nul. Les trois autres ont un décalage de +1 s.

| Ordre des délais au cours des quatre tours | Meilleur point reçu | État après le quatrième tour |
|---|---|---|
| 1, 2, 3, 4 ms | En premier | Synchronisé, strate 2 |
| 2, 3, 4, 1 ms | En dernier | En alarme, strate 16 |

Le [filtre](../../../rtl/src/clock_filter.rs#L688) lance le calcul final de gigue seulement si le meilleur T4 progresse. Quand le même point reste premier, il [publie la dispersion recalculée et la gigue mémorisée](../../../rtl/src/clock_filter.rs#L721). Sur le banc isolé à 16 s, la quatrième sortie donne `reach = 15`, un décalage nul, une dispersion de 4 028 722 530 unités de 2⁻³² s (0,938 s) et une gigue nulle.

Pourtant la racine de la moyenne des trois écarts quadratiques au meilleur point vaut 1 s. Les quatre places encore vides de la fenêtre apportent à elles seules 0,9375 s de dispersion. La [distance de sélection](../../../rtl/src/selection.rs#L579) dépasserait donc le [seuil de 1,5 s](../../../rtl/src/selection.rs#L606) si elle utilisait la gigue de la fenêtre courante.

**Décision à prendre.** La conservation du dernier résultat accepté est [documentée](../../../rtl/src/clock_filter.rs#L119) et le [modèle Python](../../../tools/golden/ntpclient/filter.py#L232) applique la même règle. Les deux tests proposent de rafraîchir ensemble gigue et dispersion pour qualifier le meilleur point conservé, sans avancer T4 ni effectuer une nouvelle correction du servo. Si cette règle est retenue, vérifier aussi les bornes de cycles du diviseur et de la racine carrée. La séquence démontre un risque lié à la politique du filtre. Elle ne permet pas de déduire une erreur d’heure de 1 s sur la carte.

## 2. Une réponse NTP peut mélanger deux sélections

Le [contrat de publication](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L109) prévoit des champs issus du même instant. Le [vote LI](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L717) est copié à la consommation de la sélection, puis [lu directement](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L575). La strate et l’identifiant de référence suivent [trois étages de registres](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L751). Le banc Rust observe trois cycles avec le nouveau vote et les anciennes valeurs, soit 120 ns à 25 MHz.

**Vérification en sortie MII.** Le [banc](status.sv) initialise un état récent et synchronisé, dix secondes avant une fin de mois. Il injecte une nouvelle sélection pendant un seul transfert à l’entrée commune du servo et de `SyncState`. Le calendrier, [LeapApply](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/client_sync.rs#L54), la [traversée d’horloge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/split_clock.rs#L533), le serveur et le TX fonctionnent ensuite librement. L’époque reste à 1. La transition est étudiée indépendamment du [cas de saut entre T2 et T3](second-pass.md).

| Cycle choisi pour l’injection | LI dans la réponse | Strate | RefID en hexadécimal | Lecture |
|---|---|---|---|---|
| 1 487 à 1 489 | 1 | 3 | b0892425 | Nouvelle sélection |
| 1 490 à 1 492 | 1 | 2 | 52417c88 | Nouveau vote, ancienne sélection |
| 1 493 à 1 495 | 0 | 2 | 52417c88 | Ancienne sélection |

Au cycle 1 490, le domaine à 25 MHz montre l’état intermédiaire de 60 195 à 60 315 ns. Le réseau à 50 MHz le conserve de **60 415 à 60 655 ns**, soit 240 ns. Le serveur fixe sa réponse à 60 455 ns. Le [décodeur](status.py) vérifie le FCS, IPv4, UDP et l’Origin NTP. Les [neuf traces](status.csv) ciblent la fenêtre de décision. Leur répartition ne mesure aucune fréquence en exploitation. L’essai part d’une sélection injectée et n’établit aucun saut d’horloge induit.

**Piste de correction.** Aligner le vote publié avec la strate et le RefID. Garder les règles de calendrier et de perte de synchronisation, puis vérifier séparément l’armement de la seconde intercalaire au changement de jour. Le critère de régression est une trame entièrement ancienne ou entièrement nouvelle pour chacune des phases.

## 3. Au reset à chaud, le client mono-horloge oublie la rafale initiale

Sur le banc du [client à 100 MHz](../../../rtl/src/ntp_client32.rs#L250), un amont répond à toutes les requêtes. Après huit secondes, le banc maintient le reset pendant 16 cycles sans désactiver l’amont, puis remet l’heure à zéro.

| Départ | Secondes des requêtes dans les huit premières secondes |
|---|---|
| À froid | 0, 2, 4, 6 |
| Après reset | 0 |

La [RAM des états de sondage](../../../rtl/src/ntp_client32.rs#L245) conserve le compteur de rafale à 4. Le [client mono-horloge](../../../rtl/src/ntp_client32.rs#L507) réactive immédiatement les amonts. Le [nettoyage](../../../rtl/src/ntp_client32.rs#L692) exige un amont désactivé. L’acquisition peut donc attendre la période ordinaire après la première requête.

Le [contrôle sur Verilog généré](warm.sv) précharge les RAM avec une rafale achevée et observe le démarrage des deux profils. En mono-horloge, le premier sondage part avec `f_burst = 4`. **Le profil français multihorloge efface les quatre entrées** à 535, 615, 695 et 775 ns, avant l’activation à 815 ns. Son premier sondage part avec `f_burst = 0`. La comparaison porte sur la décision de sondage interne. Le test Rust mesure les requêtes. Reprendre le nettoyage de démarrage pour le profil mono-horloge ou invalider explicitement les quatre états au reset.

## 4. Deux indications PHY trompeuses

Le modèle de PHY du projet termine correctement les lectures d’identification et l’écriture BMCR. Les deux essais portent sur le statut BMSR lu ensuite.

| Situation simulée | Observation | Cause et piste |
|---|---|---|
| Le PHY cesse de répondre sur MDIO, lien toujours bas | `link_up = 1` dès le cycle 26 300 du profil Sim | [L’échantillonnage](../../../rtl/src/phy_init.rs#L304) commence au bit 48. Faute de contrôler le bit de retournement, le maître accepte `0xffff`. Vérifier l’acquittement et signaler une lecture invalide. |
| Le lien tombe puis revient avant le sondage | Indication basse pendant 6 500 cycles, soit 65 µs à 100 MHz | [La première lecture](../../../rtl/src/phy_init.rs#L417) efface déjà `link` avant la seconde, qui indique le lien courant. Conserver l’ancienne valeur pendant la relecture prévue par le [contrat du module](../../../rtl/src/phy_init.rs#L35). |

Ces deux défauts concernent [l’indication UART](../../../tools/vivado/bringup_debug.tcl#L49). Une absence de réponse MDIO est distincte d’un débranchement du câble Ethernet. Aucun blocage TX n’a été observé dans ces essais de PHY isolé.

## 5. Deux limites de configuration

- **Période maximale.** Le [paramètre de sondage](../../../rtl/src/config.rs#L421) autorise 2¹⁰ s. La [fraîcheur de la dernière correction](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L385) expire dès que son âge dépasse 1 024 s. Sur `ClientSync` avec l’unique amont de `BoardAconet`, le banc impose cette période et ajoute 1 ms au T4 de la treizième réponse. Il observe 719 cycles sans synchronisation pendant le traitement, puis un retour en strate 2. Les témoins à 64 et 512 s et à 1 024 s sans variation restent synchronisés. L’heure simulée est fixe durant le traitement. L’expiration est [testée explicitement](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/tests/sync_state.rs#L492). Il faut décider de la marge à réserver entre sondage et expiration. Le profil français utilise 64 s par défaut.
- **Option xleave de Chrony.** La [configuration de compilation](../../../rtl/src/config.rs#L302) teste la présence de la variable. Une compilation isolée de ce module confirme que `GLAUCIDE_UPSTREAM_XLEAVE=0`, `false`, `1` et la chaîne vide activent toutes le mode entrelacé. Seule l’absence de la variable le désactive. Préciser cette convention dans le [guide](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/docs/bringup-debug.md#L419) ou accepter explicitement 0 et 1.

## 6. Limites du diagnostic UART et des mesures SFD

Ces écarts touchent les outils de diagnostic. Leur reproduction n’établit aucune erreur dans les campagnes physiques précédentes.

| Cas | Observation vérifiée hors ligne | Piste |
|---|---|---|
| Trame SFD de 77 mots interrompue sans fin de ligne | [L’exporteur](../../../tools/ntpperf/uart_exporter.py#L105) accepte les préfixes de 23, 44 ou 59 mots comme d’anciens formats. À 59 mots, il interprète le mot de sélection comme des drapeaux, laisse `uart_up = 1`, fait tomber `synced` et perd la séquence SFD. | Exiger la fin de ligne sur la lecture série. Conserver la longueur attendue pendant la session. [La garde](../../../tools/ntpperf/uart_load.py#L73) est réinitialisée à chaque [appel unitaire](../../../tools/ntpperf/uart_exporter.py#L19). |
| Passage de l’époque 0 à 1 | Le [banc de diagnostic](epoch.sv) laisse les [dernières mesures](../../../rtl/hdl/arty_debug_samples.v#L17) à +1 s tandis que [les pairs et la sélection](../../../rtl/hdl/arty_debug_peers.v#L22) sont invalidés. L’exporteur présente les trois décalages comme valides, sans leur époque. | Exposer [l’époque déjà décodée](../../../tools/ntpperf/uart_load.py#L84) ou masquer les anciennes mesures. Conserver la distinction entre dernier échantillon valide et état courant. |
| Reset entre deux lectures SFD, séquence 256 → 0 et anneau remis à zéro | [Le décodeur](../../../tools/ntpperf/sfd_latency.py#L13) déduit 16 sondes IPv4 à 0 µs et 4 294 967 024 pertes. Le vrai rebouclage `0xffffffff → 1` donne les deux bonnes mesures. | Réinitialiser la référence en cas de redémarrage ou de discontinuité incompatible avec l’intervalle d’observation. Le compteur seul ne suffit pas toujours à distinguer les deux situations. |
| Seconde intercalaire sans commande du servo | Le [bit 18](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/docs/bringup-debug.md#L68) se lève pour LI = 1 et 2, alors que `servo_pulse` reste bas. Le [câblage](../../../tools/vivado/bringup_debug.tcl#L128) observe [la sortie combinée](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/client_sync.rs#L53) de `LeapApply`. | Décrire ce bit comme une commande de saut toutes origines confondues ou observer seulement `servo_pulse`. |

## Reproduction hors ligne

Les 16 suites Rust supplémentaires totalisent **165 tests existants réussis**. Les 12 tests existants de `tools/ntpperf` passent également avec Icarus. Le [patch de cette passe](timing-regressions.patch) touche exclusivement cinq bancs de tests. Les **sept tests** expriment les comportements proposés, dont deux pour la gigue et un pour la limite de période. Ils échouent sur la révision examinée. Les trois patchs réunis sur une copie de travail donnent **325 tests existants réussis et 20 nouveaux tests en échec** sur neuf bancs. Ces totaux se recouvrent.

Depuis la racine du dépôt, avec les dépendances du projet déjà installées, copier les bancs avant d’appliquer le patch. La sortie 101 de Cargo est attendue sur `73712ac`.

```sh
d=docs/reports/rust-review-20261222
t=$(mktemp -d)
cp -R Cargo.toml Cargo.lock rtl "$t/"
ln -s "$PWD/tools" "$t/tools"
ln -s "$PWD/third_party" "$t/third_party"
patch -F0 -d "$t" -p1 < "$d/timing-regressions.patch"
cargo test --manifest-path "$t/Cargo.toml" --offline --locked --release \
  -p ntp_fpga --no-fail-fast --test clock_filter --test client_sync \
  --test sync_state --test ntp_client --test phy_init review_ -- --nocapture
```

Pour rejouer le statut, le redémarrage et les diagnostics, installer Icarus Verilog et Tcl dans le chemin de recherche. Le [test du bit 18](step_flag.py) ne reprend que la préparation du câblage de diagnostic sous Tcl, sans lancer Vivado. Les deux dernières commandes ci-dessous exhibent volontairement les écarts de diagnostic et renvoient un code non nul.

```sh
d=docs/reports/rust-review-20261222
t=$(mktemp -d)
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
PYTHONPATH=. python3 -B "$d/status.py" target/release/top_gen > "$t/status.csv"
diff -u "$d/status.csv" "$t/status.csv"
target/release/top_gen "$t/fr" --native32 --with-client --split-clocks --fr-upstream
target/release/top_gen "$t/mono" --native32 --with-client
iverilog -g2012 -s warm -o "$t/warm" "$t/mono/arty_top.v" "$d/warm.sv"
vvp "$t/warm"
iverilog -g2012 -DSPLIT -s warm -o "$t/warm" "$t/fr/arty_top.v" "$d/warm.sv"
vvp "$t/warm"
python3 -B "$d/diagnostics.py"
python3 -B "$d/step_flag.py" "$t/fr"
```

Le [banc Python](diagnostics.py) doit indiquer sept écarts répartis sur trois longueurs de ligne, trois étages d’échantillonnage et un redémarrage, avec succès du témoin de rebouclage. Pour le bit 18, les drapeaux observés valent `04980000` sans saut et `858c0000` pour chacune des deux directions de saut.
