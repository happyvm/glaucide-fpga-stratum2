# R02 · Cadence du client après une réponse KoD

Pour reproduire les empreintes du lot 20, utiliser la révision `ef82662`. Le [lot 21](../t3-path-20261231/README.md) modifie la conversion de l’attente dans les profils scindés.

**Les deux écarts du [lot 19](../kod-20261230/README.md#deux-écarts-encore-ouverts) sont corrigés en simulation.** Après un KoD sans action, le client accepte encore une réponse horaire à la requête d’origine. Après un RATE validé, il espace les nouvelles sondes de toutes les associations actives du même serveur. La [qualification RFC](../rfc-20261230/README.md#priorités-de-r02) reste ouverte, notamment pour le délai sur le fil après un arrêt prolongé de TX.

Vingtième lot du 30 décembre 2026 sur `opt/limiter-timing`, à partir de `73712ac`. Les essais utilisent les [profils générés](profiles.csv) et des clés de test synthétiques. Le [routage Vivado](../vivado-20261230/README.md) porte sur le profil SFD. Aucun essai sur le réseau ni chargement de carte.

## Avant et après

Le [même banc](../kod-20261230/policy.rs) enregistre [36 cas avant](../kod-20261230/policy.csv) et [36 après](policy.csv), en IPv4 et IPv6, en clair et avec CMAC. Les valeurs `RATE0` et `RATE1` du champ `code` identifient l’association visée parmi deux ports locaux. Une cellule vide pour les nouveaux départs indique que le banc ne les compte pas dans ce cas.

| Cas | Avant | Après |
|---|---|---|
| 12 réponses valides après INIT, STEP ou ZZZZ | 12 échecs immédiats et aucune mesure | 12 mesures et aucun échec immédiat |
| 8 RATE avec deux sondes ouvertes vers la même adresse | 8 nouvelles sondes sous deux secondes | Aucune nouvelle sonde sous deux secondes. Les huit mesures de l’autre association restent exploitables. |
| 16 témoins XENY, RATE isolé, DENY, RSTR | Comportement du lot 19 | Identiques, y compris les retraits |

Le [§7.4(c) et (d) de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4) conduit à [écarter](../../../rtl/src/ntp_client32.rs#L933) les KoD autres que RATE, DENY et RSTR avant toute consommation de la sonde. Cette branche ne valide aucune signature. Une réponse de strate non nulle avec un RefID identique suit le traitement horaire ordinaire. Une vraie réponse inutilisable, par exemple de strate 16, reste distincte du silence.

## Temporisation partagée

L’[erratum vérifié 3007](https://www.rfc-editor.org/rfc/inline-errata/rfc5905.html) précise le sens du ralentissement au §7.4(b). La [RFC 8633 §5.4](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.4) prévoit une borne raisonnable. La [limite locale de Poll 10](../kod-20261230/README.md#plafond-de-rate) permet d’atteindre 1 024 secondes entre sondes. Une configuration plus lente reste prioritaire.

1. Le [masque du serveur](../../../rtl/src/ntp_client32.rs#L826) regroupe les lignes actives de même famille et de même adresse. L’origine, le port, la fenêtre et le CMAC éventuel sont contrôlés pour la sonde visée. À port fixe, le premier indice **avec une sonde ouverte** est prioritaire. Un indice inférieur inactif masquait auparavant la réponse après rotation. Plusieurs sondes simultanées du même point de terminaison restent ambiguës en port fixe.
2. L’[acceptation de la perte](../../../rtl/src/ntp_client32.rs#L960) déclenche une seule hausse de l’exposant partagé. Une seconde sonde déjà partie peut encore donner une mesure ou un second RATE distinct. L’association seule conserve son rythme référencé à T1. Pour un groupe, le premier délai part de l’acceptation du RATE.
3. Le [contrôle d’admission](../../../rtl/src/ntp_client32.rs#L742) couvre aussi les reprises de résolution ARP et NDP. Il retient le groupe pendant une confirmation TX en attente, respecte la durée et passe au membre suivant dans l’ordre circulaire. Après épuisement des tentatives de résolution, le membre cède son tour. Les autres adresses restent indépendantes.
4. Le [début de l’intervalle](../../../rtl/src/ntp_client32.rs#L1563) est actualisé à l’admission de la sonde, puis à la réception de la confirmation du SFD. Ce second point est conservateur. L’horodatage de la mesure reste celui du SFD. Un saut d’horloge redémarre la temporisation et préserve le recul acquis.

Le pas est de 1/64 s. Une trame déjà remise à UDP peut encore sortir. Si TX reste arrêté au-delà de l’échéance, le client peut libérer une confirmation manquante alors qu’une trame est encore en file. La preuve de la séparation des SFD après reprise relève de S01 et D02. La configuration doit rester stable. Vider les échanges et désactiver le groupe avant de modifier ses membres. Une ligne réactivée isolément n’hérite pas du groupe avant un nouveau RATE. Un RATE accepté en clair affecte aussi les associations signées du même serveur. [Séparer les amonts de niveaux de confiance différents](../../security.md#refus-des-amonts-r02).

## Contrôles locaux

Le [rapprochement par nom](../inventory-20261230/README.md) retrouve **1 086 succès Rust**, dont 1 085 ordinaires avec 149 sur le banc multihorloge, puis la correction de 500 ppm sur une seconde. Les cinq suites Python totalisent 226 succès. La [matrice RFC](../rfc-20261230/README.md) distingue les 303 exécutions nommées des quatre cas supplémentaires retenus par le filtre Cargo.

- Les [neuf nouveaux tests](../../../rtl/tests/support/ntp_kod_policy.rs) couvrent le mode classique et entrelacé, les mauvais tags, le blocage de la sortie des pertes, le passage d’ère, les confirmations tardives ou absentes, la rotation entre quatre associations, les résolutions et deux groupes indépendants. Un [dixième contrôle](../../../rtl/tests/security_client.rs#L518) vérifie que six codes sans action avec une origine correcte laissent passer la réponse attendue. Le [rejeu Rust et Verilog](cosim.sh) retrouve les [130 traces concordantes](cosim.csv). Les [essais de cadence](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L5) vérifient que le silence et INIT entraînent exactement un échec à l’échéance initiale. Le [banc MII](../../../rtl/tests/support/ntp_rfc_wire.rs#L219) vérifie la réception sur la même sonde avant le deuxième départ.
- Les [contrôles SAT](proof.py) sur le Verilog du [profil France](proof.txt) et du [profil à port fixe](fixed.txt) vérifient localement le filtrage, la prise en compte du RATE, le tour du groupe et la mise à jour des références. Le profil fixe ajoute la priorité aux sondes ouvertes. Les sept mutations communes et la mutation de priorité sont détectées. Ces propriétés sur deux pas supposent des registres initiaux libres. La rotation exacte suppose zéro ou un prédécesseur dans le groupe. L’équivalence complète de la porte suppose l’exposant propagé. La sûreté des admissions est vérifiée aussi en cas de retard de propagation. La vivacité du chemin complet reste à démontrer.
- Le rejeu des contrôles du [lot 19](../kod-20261230/proof.py) retrouve les mêmes décisions et rejette ses quatre mutations. Les [96 traversées](../kod-20261230/loss.csv), les [84 cas du producteur](../discipline-20261230/loss/producer.csv) et les cinq mutations du banc des pertes donnent leurs résultats de référence. Le filtre traite 1 100 événements. Le banc de sélection retrouve 432 résultats, dont 324 utilisables.
- Les 32 codecs de métadonnées passent. Les deux comparaisons de canaux donnent 3 388 et 1 104 demi-octets identiques aux mêmes cycles. Les [dix scénarios mixtes](../kod-20261230/mix.csv) reproduisent les [368 lignes de mesures](../network-20261230/mix/frames.csv), dont 22 réponses RATE. Le maximum NTP simulé reste à 123,059 µs.

## Rejeu depuis la racine

Le [guide RFC](../../ntp-rfc-tests.md#kod-et-retrait-des-associations-du-30-décembre-2026) donne les filtres ciblés. Le [lot 19](../kod-20261230/README.md#rejeu-local) donne les commandes communes pour le filtre, les pertes et les trames mixtes. Le banc d’observation construit une copie de travail et laisse l’inventaire Rust intact.

```bash
set -eu
r=docs/reports
d="$r/kod-policy-20261230"
work=$(mktemp -d)
export CARGO_BUILD_JOBS=2 PYTHONPATH="$PWD"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/all.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/long.log" 2>&1
python3 "$r/inventory-20261230/inventory.py" --candidate "$work/all.log" "$work/long.log"
bash "$r/kod-20261230/policy.sh" "$work/policy" > "$work/policy.csv"
bash "$d/cosim.sh" "$work/co" > "$work/cosim.csv"
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
exe="${CARGO_TARGET_DIR:-target}/release/top_gen"
python3 "$r/tx-expiry-20261230/profiles.py" "$exe" "$work/profiles" > "$work/profiles.csv"
"$exe" "$work/fixed" --with-client --native32 --split-clocks
python3 "$d/proof.py" "$work/profiles/rtl/arty_top.v" > "$work/proof.txt"
python3 "$d/proof.py" "$work/fixed/arty_top.v" --fixed > "$work/fixed.txt"
for f in policy.csv cosim.csv profiles.csv proof.txt fixed.txt
do
  diff -u "$d/$f" "$work/$f"
done
```
