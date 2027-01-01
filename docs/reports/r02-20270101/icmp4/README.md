# R02 · Émission d’erreurs ICMPv4 sur le top scindé

**Le profil France peut répondre à un protocole inconnu, à un port UDP fermé et à certaines erreurs de format des options IPv4.** La [réception des diagnostics par NTP](../icmp/README.md) et le retour d’une erreur à l’expéditeur sont deux fonctions distinctes. Les tops historiques à horloge unique conservent leur comportement.

| Situation après vérification | Réponse si disponible | Fiches IPv4 |
|---|---|---|
| Protocole autre que ICMP ou UDP | Destination inaccessible, type 3 code 2 | [88](../ipv4.psv#L88) |
| Port UDP fermé | Destination inaccessible, type 3 code 3 | [88](../ipv4.psv#L88), [125](../ipv4.psv#L125), [127](../ipv4.psv#L127) |
| Longueur d’option absente, inférieure à deux ou débordant de l’en-tête, bourrage non nul après la fin des options | Problème de paramètre, type 12 code 0. Le pointeur indique la première anomalie localisable depuis le début de l’en-tête IP. | [95](../ipv4.psv#L95) |

Les [codes de destination inaccessible](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.2.1), le [port UDP fermé](https://www.rfc-editor.org/rfc/rfc1122.html#section-4.1.3.1) et le [problème de paramètre](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.2.5) suivent les recommandations de la RFC 1122. Le [pointeur de la RFC 792](https://www.rfc-editor.org/rfc/rfc792.html) vise le type s’il manque son octet de longueur, la longueur si elle est incorrecte, ou le premier octet de bourrage fautif. Le traitement complet des options reste en R05.

## Conditions et limites

- Le [classifieur](../../../../rtl/src/ip_rx32.rs) partage le contrôle de livraison locale. Uniquement unicast, sans fragmentation, jusqu’à 1 500 octets, en-tête valide pour sa somme et au moins huit octets de données IP. Aucune erreur en réponse à ICMP, à une diffusion Ethernet, à une adresse de groupe ou à une source rejetée par le [filtre IPv4](../ipv4/README.md). La diffusion dirigée est connue sur le seul préfixe local. Les datagrammes trop courts pour une citation complète et le routage par source bien formé restent silencieux.
- Le [module de retour](../../../../rtl/src/icmp4_unreachable32.rs) attend le verdict de fin de trame et vérifie la longueur UDP et sa somme si elle est présente. Un rejet du contenu NTP sur un port ouvert ne produit pas d’erreur de port. L’écoute fixe couvre la destination 123 et les réponses de source 123 vers les ports 49 152 à 65 535. Un défaut d’option localisé prime sur le diagnostic de port ou de protocole.
- Chaque erreur comporte l’en-tête reçu entier, options incluses, et les huit premiers octets de données, soit 28 à 68 octets cités inchangés. La destination citée équivaut à l’adresse locale fixe vérifiée à la réception. Le bourrage Ethernet est exclu. TOS externe nul, TTL 64. La MAC de retour est celle du dernier saut. Voir les [restrictions et citations](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.2) et les fiches [85 à 87](../ipv4.psv#L85).
- Une seule erreur peut attendre le TX. Les trois diagnostics partagent un délai de 100 ms entre admissions, toutes sources confondues. Une occupation ou un délai actif entraîne le silence sans retenir le flux RX. Echo et erreur alternent au niveau des paquets lorsqu’ils sont en concurrence. Le compteur part de l’admission après validation, sans attendre le départ physique. Deux départs peuvent donc être plus rapprochés si la première erreur a attendu.
- La [fiche 123](../ipv4.psv#L123) limite le [retour quand il est praticable](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.3.8) à ces situations. La fonction UDP de port fermé est intégrée, sans [interface générale de commande ICMP](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.4). Aucun compteur global de rejets IP ni journal des contenus n’a été ajouté. Le demandeur peut encore attendre son échéance.

## Vérification hors carte

Les [200 entrées MII](mii.md) donnent 40 erreurs avec citation et sommes exactes, 86 silences attendus, 72 réponses NTP et deux Echo. Les 74 témoins conservent les délais du candidat précédent dans les scénarios mesurés. L’ajout de l’arbitre et de la file ICMPv4 dans le [top](../../../../rtl/src/top_split32.rs) impose de revalider les bornes S01 sous concurrence avant toute extrapolation. Il n’y a pas de nouvelle mesure d’occupation ni de timing après routage.

La [preuve locale](formal/README.md) couvre le délai de 5 000 000 cycles à 50 MHz et la conservation de la réponse en attente. Le [rejeu d’admission IPv4](admission.txt) conserve les six assertions bornées, les douze témoins et les deux contre-épreuves de [TTL et masque](../ipv4/formal/README.md). Les [tests du top](../../../../rtl/tests/support/icmp4_errors.rs) et la [co-simulation ciblée](cosim.csv) vérifient les données effectivement émises. Les [résultats du servo](../cold/README.md) utilisent les mêmes trois images.

## Régression réseau N01

Le [rejeu des 175 entrées](network.csv) sur le compact retrouve **173 lignes identiques** au [corpus antérieur](../../network-20261230/ip/results.csv), délais compris. Deux changements attendus sur les 79 entrées IPv4, `closed_options` donne le type 3 code 3 et `length_zero` le type 12 code 0 avec pointeur 21. Les 103 contrôles sur des observations modifiées sont tous rejetés.

Le banc de 2026 envoyait ses requêtes IPv6 dès le démarrage. Sur le profil France actuel, les onze premiers paquets IPv6 restent silencieux avant l’attribution de l’adresse. Le [pilote](network.py) l’exige sur le top inchangé. Pour comparer ensuite les 96 entrées IPv6 du corpus historique en régime établi, le [banc de simulation](assigned.sv) désactive uniquement la vérification d’adresse DAD en passant son nombre de sondes à zéro. Les 79 entrées IPv4 utilisent le réglage de production. Les [72 simulations DAD séparées](dad.csv) utilisent les deux tops sans ce forçage, avec le raccourcissement des attentes du [banc DAD](../../r02-nd6-20270101/dad/mii/README.md). Hors empreinte du Verilog, les résultats sont identiques aux [mesures précédentes](../../r02-nd6-20270101/dad/mii/results.csv).

## Arbitrage et régressions TX

- Les [69 assertions de remise des erreurs reçues](receive.txt) passent toujours. Le nouveau chemin en émission n’interrompt pas la transmission des notifications à NTP sur les scénarios vérifiés.
- Le [contrôle de raccordement](../../tx-admission-20261230/credits/run.py) suit désormais les deux canaux successifs depuis Echo jusqu’à l’arbitre IP. Le [modèle local IPv4](source4.txt) est identique sur les trois profils. Ses 27 assertions, trois témoins et deux contre-épreuves vérifient notamment qu’un manque de données Echo remonte sur deux cycles NET, comme en IPv6. L’ancien décalage d’un cycle échoue. Le recul de sept fronts retenu par ce [lemme S01](../../s01-source-20270101/README.md) reste suffisant.
- Le [rejeu S01](service.txt) retrouve les 172 prédicats sur chacun des deux profils mixtes, 41 assertions sur les files IPv4 et 40 sur les files IPv6. La première recherche d’un témoin IPv6 a atteint la limite de 180 s. Le [guide de recherche](../../s01-ntp-20270101/queues.py) fixe une source Echo unicast et désactive la concurrence DAD et NUD uniquement pour les témoins locaux et la contre-épreuve. L’induction précède cette spécialisation.
- Le [banc P02 MAC](../../p02-mac-20261231/bench.py) injecte les paquets de contrôle à l’entrée de l’arbitre IP. Une référence au numéro fixe d’un signal de génération laissait l’entrée `real_time` sans pilote. Le scénario d’expiration échouait aussi sur le compact IPv4 précédent. Le [raccordement](../../store-20261231/wire.py) retrouve désormais le pilote effectif et vérifie sa constante. Sur le compact précédent et le nouveau, les [200 lignes de mesures](mac.csv) sont identiques, avec [6 800 trames complètes, 400 expirations et 800 retraits](mac.txt). La référence de cette comparaison est le [lot IPv4](../ipv4/inputs.sha256). Les délais historiques de décembre relèvent d’un autre câblage.

## Rejeu hors carte

Depuis la racine du dépôt, `KEYS` désigne le fichier privé des clés de test du serveur mixte. Les [empreintes](inputs.sha256) correspondent à la date fixée ci-dessous. Le répertoire de travail doit rester privé. Les commandes de [simulation MII](mii.md#rejeu-hors-ligne) et de [preuve du servo](../cold/README.md#rejeu) utilisent les mêmes images. Le [script de co-simulation](cosim.py) utilise `fst2tb` dans le PATH.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/reports/r02-20270101/icmp4"
mkdir -p out
W=$(mktemp -d "$PWD/out/r02-start-icmp.XXXXXXXX")
export TOPS="$W" SOURCE_DATE_EPOCH=1798761600
export TMPDIR="$W" CARGO_TARGET_DIR="$W/target" CARGO_NET_OFFLINE=true
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden" PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
cargo build --offline --locked --release -p ntp_fpga --bin formal_gen --bin top_gen
bash docs/reports/r02-nd6-20270101/dad/generate.sh "$TOPS" "$KEYS" "$D/inputs.sha256"
python3 "$D/formal/check.py" "$TOPS" "$W/errors" | diff -u "$D/formal/results.txt" -
python3 "$D/../ipv4/formal/prove.py" "$CARGO_TARGET_DIR/release/formal_gen" "$TOPS" "$W/rx" |
    diff -u "$D/admission.txt" -
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json-render-diagnostics \
    --test top_split32 --test top_native32 --test client_sync --test servo >"$W/benches.jsonl"
python3 "$D/cosim.py" "$W" | diff -u "$D/cosim.csv" -
python3 -m unittest discover tools/golden
python3 -m unittest discover tools/golden/ntpclient
R="$PWD/docs/reports"
python3 "$D/network.py" "$TOPS/rtl/arty_top.v" "$W/n01" | diff -u "$D/network.csv" -
python3 "$R/network-20261230/ip/check.py" "$TOPS/rtl/arty_top.v" "$W/n01" --icmp4-errors --recheck |
    diff -u "$D/network.csv" -
python3 "$R/network-20261230/ip/controls.py" "$W/n01" --icmp4-errors
python3 "$R/r02-nd6-20270101/dad/mii/run.py" "$W/dad" "$TOPS/rtl/arty_top.v" "$TOPS/synth/rtl/arty_top.v" |
    diff -u "$D/dad.csv" -
python3 "$D/../icmp/prove.py" "$TOPS/rtl/arty_top.v" "$TOPS/synth/rtl/arty_top.v" "$W/receive" |
    diff -u "$D/receive.txt" -
python3 "$R/s01-source-20270101/prove.py" --ipv4-only --ipv4-plain "$TOPS/plain/arty_top.v" \
    "$TOPS/rtl/arty_top.v" "$TOPS/synth/rtl/arty_top.v" "$W/source4" | diff -u "$D/source4.txt" -
for name in path queues tail; do
    python3 "$R/s01-ntp-20270101/$name.py" "$TOPS/rtl/arty_top.v" "$TOPS/synth/rtl/arty_top.v" "$W/$name"
done | diff -u "$D/service.txt" -
python3 "$R/p02-mac-20261231/replay.py" "$TOPS/rtl/arty_top.v" "$W/mac" >"$W/mac.csv"
diff -u "$D/mac.csv" "$W/mac.csv"
python3 "$R/p02-mac-20261231/verify.py" "$TOPS/rtl/arty_top.v" "$TOPS/synth/rtl/arty_top.v" \
    "$W/mac" "$W/mac.csv" | diff -u "$D/mac.txt" -
```
