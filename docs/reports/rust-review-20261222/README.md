# Revue Rust du 22 décembre 2026

La [troisième passe](third-pass.md) reproduit une sous-estimation de la gigue et une réponse NTP qui mélange deux sélections. Elle couvre aussi le redémarrage du client, le PHY et la télémétrie. La [deuxième passe](second-pass.md) examine les sauts d’horloge, le cache entrelacé, IPv6 et la fin d’émission MII.

Branche `opt/limiter-timing`, révision `73712ac`. Revue ciblée de la discipline, du client NTP, de la fin d’émission, de la génération et des bancs. Les résultats proviennent de simulations locales et de la lecture du code. Aucun trafic sur le réseau réel, aucune programmation de la carte.

## Priorité 1 — Perte de synchronisation avec deux sources encore valides

Le banc `ClientSync<BoardFrance, true>` fixe la génération d’horloge à 1, comme après un premier saut. Les amonts sont en strate 1 avec le même décalage nul. Après huit tours, seuls deux des quatre amonts répondent. La seule différence entre les essais est la réponse du quatrième amont au premier tour.

| Amonts qui répondent au premier tour | Tours 2 à 8 | Tours 9 à 20 | Strate au tour 4 | Strate aux tours 14 à 20 |
|---|---|---|---|---|
| A, B, C, D | A, B, C | A, B | 2 | 2 |
| A, B, C | A, B, C | A, B | 2 | **16** |

Le résultat est identique avec la période de 16 s du banc et à 64 s en partant de la seconde NTP 3 990 000 000, loin du passage d’ère. La réponse unique de D est déjà sortie de sa fenêtre de huit événements quand les deux essais divergent.

- Un échec de sondage transporte uniquement l’indice du pair. Au premier échec, le [filtre](../../../rtl/src/clock_filter.rs#L1071) initialise sa génération à zéro. Les échecs suivants [renvoient toujours cette valeur](../../../rtl/src/clock_filter.rs#L723).
- La [sélection](../../../rtl/src/selection.rs#L1119) prend cette valeur pour la génération globale et efface `ever` et `prev_v`. Le prochain événement d’un amont actif ramène la génération à 1 et efface à nouveau cet état.
- La [majorité de démarrage](../../../rtl/src/selection.rs#L735) exige alors trois sources sur quatre. Les deux sources valides ne peuvent plus entretenir la synchronisation.

**Correction proposée.** Donner à la sélection une référence fiable de la génération courante. Porter cette information sur les échecs de sondage et écarter les événements périmés avant toute réinitialisation de la majorité. Conserver le seuil de démarrage pour un vrai changement de génération.

## Autres défauts reproduits

| Périmètre | Observation et cause | Correction proposée |
|---|---|---|
| [Générateur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L180) | Avec le répertoire de sortie en premier, `--cmac-server-keys FILE` termine avec le code 0 et produit un `arty_top.v` identique octet pour octet à celui sans clés. Vérifié sur le profil français avec une clé publique de test. La [forme documentée](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/docs/server-cmac.md#L27) `--cmac-server-keys=FILE` produit bien un fichier différent. | Rejeter les arguments inconnus et les positionnels en trop. Tester les deux écritures, y compris le code de sortie. |
| [Client français, temporisation RATE](../../../rtl/src/ntp_client32.rs#L679) | Après acquisition, le client reçoit RATE à mi-seconde. Avec une seconde intercalaire positive simulée, il renvoie un sondage environ **0,5 s** plus tard avec Poll = 7. Le témoin attend **128 s**. La soustraction non signée interprète le recul comme un long délai. Le [recalage](../../../rtl/src/ntp_client32.rs#L700) ne couvre que le premier saut. | Mesurer les intervalles sur une base monotone ou conserver le délai restant à chaque saut, y compris pour les relances. |
| [Client xleave, historique](../../../rtl/src/ntp_client32.rs#L1010) | Après changement de génération, si la première réponse classique se perd, la requête suivante réutilise l’ancien T2. Le banc voit ressortir le même T4 sous la nouvelle génération. [L’émission](../../../rtl/src/ntp_client32.rs#L1380) actualise la génération de la requête alors que T1, T2 et T4 restent ceux du dernier succès. | Lier la génération à l’historique accepté, ou invalider cet historique dès la transition. |
| [Client xleave, repli classique](../../../rtl/src/ntp_client32.rs#L848) | Une réponse classique avec le bon Origin, un nouveau T2 et le T3 précédent produit un second échantillon. Le décalage vaut −1 s et le délai 2,002 s. Le test utilise l’option `xleave` au lieu du mode réellement reçu. | Limiter l’exception de doublon à une [vraie réponse entrelacée](../../../rtl/tests/support/ntp_rfc_client.rs#L639). Maintenir le [contrôle classique de T3](../../../rtl/tests/support/ntp_rfc_client.rs#L705). |

Les deux cas xleave concernent le **client amont optionnel**, vérifié en IPv4 et IPv6 sur le banc. [BoardFrance](../../../rtl/src/config.rs#L239) conserve [la valeur par défaut désactivée](../../../rtl/src/config.rs#L98). Le décalage de −1 s est celui d’un échantillon client. Son acceptation par la discipline complète reste à vérifier.

## Confirmation TX et résolution de voisinage

Le [magasin TX](../../../rtl/src/tx_words32.rs#L570) démarre sa garde après remise du dernier mot au [canal de dépaquetage](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/native_transport32.rs#L251). Le MII émet encore des octets lorsque la confirmation franchit le domaine réseau. Sur les quatre requêtes amont de la simulation Verilog `BoardFrance` à 100/50/25 MHz, les intervalles sont identiques.

| Événement | Temps depuis la remise du dernier mot |
|---|---:|
| Décision `store.ok` | 640 ns |
| Transfert `store.send` | 677 ns |
| Confirmation client acceptée sur `net_st_rx` | 767 ns |
| Désactivation de `TX_EN` | 960 ns |

L’avance de **193 ns** sur la fin d’émission contredit la [chronologie annoncée](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/docs/server-cmac.md#L166). Aucun underrun ni horodatage SFD incorrect observé dans cet essai. Pour évaluer le risque, vérifier que toute interruption encore possible est signalée avant `ok`, ou faire remonter explicitement la fin du MII. Cette avance ne rend pas compte des [attentes sous charge ICMP](../tx-wait-20261222/README.md).

Le [délai de résolution](../../../rtl/src/arp.rs#L19) reste fixé à 2²⁶ cycles. Les comparateurs ARP et NDP du Verilog multihorloge valent tous deux `0x3ffffff`. À [50 MHz](../../../rtl/src/net50.rs#L5), cela représente **1,342 s** sans relance, contre 0,671 s à 100 MHz. Le [guide](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/docs/config-guide.md#L223) donne seulement la seconde valeur. Clarifier la durée visée avant de modifier le compteur.

## Variantes et bancs

- **Native32 mono-horloge.** [Le client et la discipline](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_native32.rs#L61) ne marquent pas les changements de génération. Après un saut initial simulé de −300 000 000 s, le [filtre](../../../rtl/src/clock_filter.rs#L686) et le [servo](../../../rtl/src/servo.rs#L547) jugent les T4 suivants trop anciens. Sur le banc `Board` à deux amonts, période de 64 s, la référence se fige et la strate repasse à 16 au tour 12. Avec la génération activée, la référence progresse à nouveau. Par ailleurs, [l’alias du client](../../../rtl/src/ntp_client32.rs#L250) impose `Board` même si le cœur générique reçoit `BoardFrance`. Le Verilog généré fixe alors le port à 123. Le [profil multihorloge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L82) propage bien la configuration.
- **Banc Chrony.** Avec une attente simulée à 8 s et `--duration 1`, [le saut de temps](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L753) atteint 8 s. Borner le saut à la fin demandée. [La limite de temps réel](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L634) permet aussi une sortie 0 après zéro cycle avec `--max-wall 0`. Signaler un essai incomplet. Enfin, [le décodeur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L333) panique sur une longueur IP incohérente. Vérifier les bornes avant de découper les données UDP.
- **Clippy.** La commande ci-dessous échoue sur `clippy::never_loop` dans [ntpperf_bridge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L1216). La boucle sort par `break` ou revient à la boucle principale. Un test simple suffit.

## Vérification et reproduction

Les huit suites existantes totalisent **313 réussites**. Les [quatre tests supplémentaires](regressions.patch) expriment le comportement attendu et échouent sur `73712ac`. Le patch ne touche que deux bancs. Les commandes suivantes s’exécutent depuis la racine du dépôt avec TxHDL et les dépendances Cargo disponibles localement.

```sh
cargo test --offline --locked --release -p ntp_fpga --test arp --test client_sync \
  --test clock_filter --test ntp_client --test ntp_server_native32 --test selection \
  --test tx_transport32 --test tx_words32
cargo clippy --offline --locked --release -p ntp_fpga --lib --bins --no-deps
```

Pour isoler les quatre échecs dans une copie temporaire, exécuter ce bloc séparément.

```sh
d=$(mktemp -d)
cp -R Cargo.toml Cargo.lock rtl "$d/"
ln -s "$PWD/tools" "$d/tools"
ln -s "$PWD/third_party" "$d/third_party"
patch -d "$d" -p1 < docs/reports/rust-review-20261222/regressions.patch
cargo test --manifest-path "$d/Cargo.toml" --offline --locked --release \
  -p ntp_fpga --no-fail-fast --test client_sync --test ntp_client review_ -- --nocapture
```
