# Deuxième revue Rust — Horodatage, changements d’heure et IPv6

Revue de `73712ac` sur `opt/limiter-timing`. Tous les essais sont locaux, sans configuration réseau ni accès à la carte. Le [premier rapport](README.md) couvre notamment la perte de majorité sur un échec de sondage. Cette passe vérifie les changements de génération pendant une transaction et après une longue absence d’un amont.

## 1. Une réponse de strate 2 peut mélanger deux bases de temps

Le serveur enregistre le T2 de réception, fixe le [statut annoncé](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L590) lors de la décision, puis [choisit T3 au mot 40](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L693) à partir de [l’heure en cours](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L868). Il n’annule pas une réponse classique quand l’horloge change entre ces étapes. Le [temps et le statut](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L398) passent par deux chemins différents. Le [statut](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/split_clock.rs#L145) ne porte aucune génération.

**Reproduction sur le Verilog généré du profil français à 100/50/25 MHz.** Le banc précharge une seule fois après reset l’heure, l’état synchronisé du servo, la dernière sélection et le vote intercalaire. Le calendrier, la commande de saut, l’accumulateur, les traversées d’horloge et la réponse MII s’exécutent ensuite librement. Le stimulus est une requête IPv4 classique de 48 octets. Le décodeur vérifie le FCS, l’en-tête IP, la somme UDP et l’Origin NTP. Les votes sont synthétiques. Le banc ne rejoue ni l’acquisition des amonts ni une mesure physique.

| Vote et phase du banc | LI et strate sur le fil | T3 − T2 décodé |
|---|---|---:|
| Aucun saut, 5 970 ticks | 0 et 2 | 10,099960 µs |
| Suppression d’une seconde, 5 950 ticks | 0 et 2 | **1 000 010,099960 µs** |
| Suppression d’une seconde, 5 970 ticks | 2 et 2 | **1 000 010,099960 µs** |
| Insertion d’une seconde, 5 970 ticks | 1 et 2 | **1 tick NTP**, soit 0,233 ns |
| Suppression d’une seconde, 6 030 ticks | 2 et 2 | 10,099960 µs |

À 5 970 ticks, le SFD RX est observé à 52 302 ns. Le serveur fixe l’en-tête à 60 455 ns, l’horloge saute à 60 525 ns et le réseau voit la nouvelle génération à 60 655 ns. Le serveur émet le mot contenant le haut de T3 à 60 695 ns. La perte de synchronisation lui parvient à 61 115 ns. Pour un saut arrière, le [plancher de T3](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L701) ramène T3 à T2 + 1 tick. Ces nombres décrivent le contenu de la réponse. Le délai physique du FPGA n’a pas augmenté d’une seconde.

**Piste prioritaire.** Associer au SFD RX la génération qui a produit T2. Contrôler sa cohérence avec le statut et l’heure de T3 jusqu’à la validation de la réponse. Si l’en-tête est déjà parti vers les étages suivants, prévoir un abandon de la trame avant son engagement définitif. Couvrir les chemins classique, signé et entrelacé.

## 2. Le cache xleave peut conserver une réponse en alarme

Le [registre de validité](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L840) retient l’état au début du traitement des métadonnées. Le [choix du mode](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L657) et [l’écriture du contexte](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L678) réutilisent cet état même si la synchronisation a disparu.

- À 5 580 ticks avec LI = 2, le réseau observe le changement de génération à 56 735 ns. Le serveur accepte les métadonnées à 57 015 ns, perd la synchronisation à 57 275 ns, décide une réponse de strate 16 à 60 455 ns et active `save_ctx` à 60 475 ns. La requête était déjà en cours avant le saut. Ce résultat contredit la [règle du cache](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/docs/server-cmac.md#L98).
- Le test Rust `review_leap_cross_before_meta` confirme la réutilisation de ce cookie par un échange simulé 100 s plus tard. Le test `review_lose_sync_before_decision` montre aussi qu’une perte de verrou en cours de requête peut consommer le cookie précédent et en produire un autre. Le rejeu MII s’arrête à l’écriture du contexte.

Le contrôle doit couvrir à la fois l’identité de la génération et l’état de synchronisation lors de la décision et de l’écriture. Rééchantillonner uniquement le statut à l’arrivée des métadonnées laisse subsister la fenêtre entre le SFD et ces métadonnées.

## 3. Un amont revenu après deux sauts peut rester inutilisable

Après l’acquisition puis une insertion de seconde, [le bit de génération](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/split_clock.rs#L131) suit 0 → 1 → 0. Si D a répondu une fois au démarrage puis a manqué toute la génération 1, [son ancienne génération](../../../rtl/src/clock_filter.rs#L1071) coïncide à nouveau avec celle des nouvelles réponses. Huit échecs vident le registre de présence, mais [la dernière estimation](../../../rtl/src/clock_filter.rs#L1206) reste mémorisée. [La comparaison temporelle](../../../rtl/src/clock_filter.rs#L686) interprète le passage de 0,875 s à une date NTP supérieure à la demi-ère comme un recul.

Deux essais complémentaires isolent la cause et l’effet.

- **Filtre isolé.** Après huit nouvelles réponses, `reach = 255` et `valid = 1`. Le T4 publié est toujours 0,875 s, celui du démarrage.
- **Discipline avec le profil français.** A, B et C permettent l’acquisition. Après la seconde intercalaire, A, B et D répondent tous les 64 s, C se tait. Si D n’a jamais répondu au démarrage, retour en strate 2 au quatrième tour. Avec une seule réponse initiale de D, la strate reste à 16 pendant les 16 tours observés. Les deux commandes de saut sont effectivement émises et vérifiées par le banc.

**Piste de correction.** Invalider tous les historiques de pairs lors de chaque saut, y compris ceux des amonts absents. Préserver la distinction entre un saut et le passage naturel d’ère. Faire fonctionner ensemble ce test et celui de la [première passe](README.md) où un échec de sondage réinitialise à tort la majorité.

## 4. IPv6

- [Apprentissage du voisin](../../../rtl/src/icmpv6_32.rs#L171). Le contrôle porte sur la présence et la taille de l’option d’adresse Ethernet. Une adresse nulle, de groupe ou de diffusion est acceptée. Le banc observe un succès de recherche avec chacune de ces valeurs, encore présent après une annonce correcte. La première annonce clôt l’attente. Appliquer avant `learn_go` la vérification d’adresse individuelle non nulle déjà utilisée en [ARP](../../../rtl/src/arp32.rs#L181), et maintenir la résolution en cours si elle échoue. Le profil français actuel utilise des amonts IPv4.
- [Echo ICMPv6](../../../rtl/src/icmpv6_32.rs#L115). Le [filtre IPv6](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ip_rx32.rs#L201) réserve le contrôle de source `usrc` à UDP. Le banc Ethernet de la chaîne ICMPv6 produit des réponses à destination de `::` et `::1`. Ces destinations ne doivent pas sortir sur le lien selon la [RFC 4291, sections 2.5.2 et 2.5.3](https://www.rfc-editor.org/rfc/rfc4291.html#section-2.5.2). Filtrer les sources d’Echo en préservant la détection d’adresse dupliquée, qui utilise légitimement une source indéterminée.

## 5. Confirmation TX et troncature

Ce test complète [la mesure des 193 ns](README.md). Il injecte directement dans le transport une trame dépassant sa limite, entre deux trames valides. À 1 519 octets FCS inclus, la confirmation de la trame tronquée remplace celle de la suivante. À 1 521 octets, les trois trames sont confirmées. Le [témoin historique à 1 600 octets](../../../rtl/tests/support/tx_path_cases.rs#L529) passe.

La [garde de résolution](../../../rtl/src/tx_words32.rs#L570) peut expirer avant le signal de troncature du MII. Un balayage indépendant sur huit phases avec trois identifiants retrouve les séquences 1, 2 pour 1 519–1 520 octets, puis 1, 2, 3 pour 1 521–1 524, au lieu de 1, 3. **La pile complète limite les trames en amont** avec [FrameBound32](../../../rtl/src/eth_tx32.rs#L86). Cet essai démontre une limite du transport isolé. Aucun cas de perte de confirmation sur trame normale n’a été observé.

## Reproduction hors ligne

Les 21 suites supplémentaires totalisent **242 tests existants réussis**, en incluant le test long de réglage à ±500 ppm exécuté séparément. Dans la copie avec le patch, les 138 tests préexistants des six bancs concernés passent également.

Les [onze chronologies](leap.csv) sont issues du [pilote Python](leap.py) et du [banc Verilog](leap.sv). La colonne `ticks` règle la distance initiale au déclenchement en périodes de 10 ns. La colonne `delta_ticks` exprime T3 − T2 en unités de 2⁻³² s. Les autres instants sont absolus depuis le départ du simulateur. Depuis la racine, avec Icarus Verilog et les dépendances Cargo disponibles localement, exécuter les commandes suivantes.

```sh
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
PYTHONPATH=. python3 docs/reports/rust-review-20261222/leap.py target/release/top_gen
```

Le [patch de neuf tests](net-regressions.patch) s’applique aux bancs de `73712ac`. Les neuf assertions échouent sur la révision examinée. Les deux essais de troncature dépassent volontairement la limite d’entrée du transport.

```sh
d=$(mktemp -d)
cp -R Cargo.toml Cargo.lock rtl "$d/"
ln -s "$PWD/tools" "$d/tools"
ln -s "$PWD/third_party" "$d/third_party"
patch -d "$d" -p1 < docs/reports/rust-review-20261222/net-regressions.patch
cargo test --manifest-path "$d/Cargo.toml" --offline --locked --release \
  -p ntp_fpga --no-fail-fast --test client_sync --test clock_filter \
  --test icmpv6 --test nd_client --test ntp_server_native32 --test tx_transport32 \
  review_ -- --nocapture
```
