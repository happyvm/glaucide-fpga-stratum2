# R02 · Détection d’adresse dupliquée sur le serveur IPv6

**1er janvier 2027 · DAD qualifié hors carte pour le profil France scindé à 100 Mbit/s.** Le [diagnostic précédent](../profile/README.md) observait deux adresses actives dès le démarrage. Le serveur vérifie maintenant l’adresse de lien, puis la globale si elle est configurée. Chaque adresse devient utilisable après sa propre vérification. IPv4 reste disponible pendant les deux phases.

| Événement | Adresse de lien | Adresse globale |
|---|---|---|
| Lien non confirmé ou première vérification en cours | Indisponible | Indisponible |
| Aucune réponse à la première sonde après le délai complet | Active | En vérification si configurée |
| Deux vérifications sans conflit | Active | Active |
| Doublon sur l’adresse de lien en cours de vérification | Bloquée | Bloquée |
| Doublon sur la globale en cours de vérification | Active après son propre DAD | Bloquée |

## De la montée du lien au service NTP

Le [profil](../../../../rtl/src/config.rs) fixe `DAD_TRANSMITS=1` à la construction. Le [top scindé](../../../../rtl/src/top_split32.rs) transmet l’indication `ready & link` du PHY au [contrôleur ICMPv6](../../../../rtl/src/icmpv6_32.rs). Deux registres la synchronisent sur NET. Les deux adresses partagent le même groupe sollicité. La comparaison porte sur les 128 bits de la cible. Les [admissions unicast](../../../../rtl/src/ip_rx32.rs) et les réponses aux sollicitations dépendent de deux bits d’affectation distincts.

Chaque sollicitation de voisin (NS) part de `::`, sans option d’adresse de liaison source. Les [trois files compactées](metadata/README.md) conservent cette troisième source possible pour six bits logiques supplémentaires au total. Le [magasin TX](store/README.md) reconnaît les NS de 24 octets et les NS ordinaires de 32 octets. L’attente commence à la confirmation du délimiteur de début de trame (SFD). Elle dure **2²⁶ fronts à 50 MHz, soit 1,34217728 s**. Avec TX libre, les ouvertures interviennent environ 1,34 s et 2,68 s après la montée du lien sur l’échelle simulée. La latence de négociation du PHY s’ajoute à ces délais. Un traitement ICMPv6 en cours à l’échéance retarde la décision.

Une perte de lien observée ferme les nouvelles admissions. Une sonde déjà engagée termine son cycle sans autoriser l’adresse. La vérification reprend au retour du lien. Un conflit détecté reste mémorisé jusqu’au reset. Aucun signal d’alarme externe n’a été ajouté. Le rejeu ne démontre ni l’annulation de toutes les réponses déjà en file TX ni le traitement avant échéance d’une trame encore en amont d’ICMPv6. Une annonce tardive ne retire pas une adresse déjà affectée.

## Résultats

- [72 simulations sur les broches MII](mii/README.md) sur les deux tops, avec liaison MDIO simulée, arrêt TX et conflits en fin de fenêtre. Les 112 NS et les 184 réponses NTP IPv4 de contrôle sont vérifiées. Les phases inactives du PHY et du compteur sont accélérées.
- [50 assertions sur NET](formal/README.md) par induction avec le compteur réel, [24 sur SYS](store/README.md) et [33 comparaisons séquentielles de files par profil mixte](metadata/README.md). Les preuves sont locales.
- [21 tests Rust/Verilog sur 175 bancs](cosim.csv), dont [quatre tests DAD](../../../../rtl/tests/support/dad.rs) sur neuf traces. Ils couvrent aussi la globale désactivée, une interruption de liaison, le blocage du dernier mot, l’attente du SFD et les contrôles de cible et de somme. Les 1 127 tests Rust du lot DAD passent, dont 314 sélectionnés par le filtre RFC.
- [120 scénarios d’extensions NTP rejoués après DAD](extensions/README.md) sur les deux serveurs mixtes et le témoin sans clés. Le CSV est identique à la référence X1. La [preuve des 48 octets](../../r02-20270101/extensions/format/README.md) passe également sur ces Verilog.

## Périmètre v1

La [RFC 4862 §5.4](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4) décrit la vérification d’unicité avant affectation. Les tests distinguent la réception d’une [annonce valide](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.1.2) pour le DAD de l’apprentissage de la MAC d’un voisin. L’option d’adresse de liaison cible et l’égalité source-cible ne sont pas exigées pour constater un conflit.

- Le lien doit acheminer `ff02::1` et le groupe sollicité jusqu’au FPGA. Les filtres sont permanents. Il n’y a ni rapport MLD pour un commutateur qui en dépend, ni temporisation initiale aléatoire.
- Le profil suppose l’absence de retour local des NS multicast émises. Une sonde concurrente de même MAC est retenue. Un retour local serait donc interprété comme un conflit. La [variante avec nonce](https://www.rfc-editor.org/rfc/rfc7527.html#section-4) est absente.
- La qualification porte sur une sonde par adresse et quatre amonts IPv4. La valeur zéro désactive le DAD. Elle reste la valeur par défaut des autres configurations. Le générateur interdit d’activer simultanément le DAD et un amont IPv6. Les autres architectures de test n’implémentent pas ce démarrage.
- Le [traitement du cache](../cache/README.md) a suivi cette qualification. La [vérification de joignabilité du client IPv6](../nud/README.md) a été menée avec des amonts IPv6 simulés et le DAD désactivé. Le routage D1 est antérieur à cette évolution. Aucune nouvelle mesure de slices, de timing ou de traversées d’horloge sur le placement. Aucune intervention sur carte.

## Rejeu local

Depuis la racine du dépôt avec TxHDL inchangé et les outils locaux Cargo, Tcl, Python, Icarus, Verilator, SBY, Z3 et `fst2tb`. Définir `KEYS` avec le fichier privé des 1 024 identifiants de test de la campagne. Les [empreintes](inputs.sha256) dépendent de ce jeu. Le [générateur](generate.sh) s’arrête aux sources Verilog. Conserver les fichiers générés dans `out/`.

```bash
set -euo pipefail
umask 077
A="$PWD/docs/reports/r02-nd6-20270101/dad"
R="$PWD/docs/reports/r02-20270101"
mkdir -p out
W=$(mktemp -d "$PWD/out/dad.XXXXXXXX")
export TMPDIR="$W" CARGO_TARGET_DIR="$W/target" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
bash "$A/generate.sh" "$W" "$KEYS"
C="$W/rtl/arty_top.v"
S="$W/synth/rtl/arty_top.v"
P="$W/plain/arty_top.v"
python3 "$A/formal/prove.py" "$W/check" "$C" "$S" "$P" | diff -u "$A/formal/results.txt" -
bash "$A/store/replay.sh" "$C" "$S"
bash "$A/metadata/replay.sh" "$C" "$S"
python3 "$PWD/tools/formal/arty_metadata.py" --require-dad "$P"
python3 "$A/mii/run.py" "$W/mii" "$C" "$S" > "$W/results.csv"
diff -u "$A/mii/results.csv" "$W/results.csv"
bash "$R/extensions/format/replay.sh" "$C" "$S" "$P"
mkdir "$W/extensions"
bash "$A/extensions/replay.sh" "$W" "$W/extensions"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test control32 --test nd_client --test icmpv6 --test phy_init > "$W/benches.jsonl"
python3 "$A/cosim.py" "$W" | diff -u "$A/cosim.csv" -
bash "$R/test.sh" "$W"
python3 "$R/tests.py" "$W/all.log" "$W/rfc.log" | diff -u "$R/tests.csv" -
```
