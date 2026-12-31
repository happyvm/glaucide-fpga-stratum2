# Sauts d’horloge pendant une réponse NTP

30 décembre 2026 · [P0 D02/S02](../../feature-roadmap.md) · `opt/limiter-timing` · candidat local après le [lot LI](../roadmap-20261230/README.md).

**Le serveur écarte la réponse si l’époque de l’horloge change entre la capture interne de T2 et le transfert du premier mot de T3 inclus.** Sur la même grille de 68 échanges classiques, le nombre de réponses présentant un écart anormal passe de 46 à zéro. Cette politique sacrifie la réponse en cours. Dans les 112 scénarios du banc, le client reçoit une réponse à la demande suivante. Après un saut, elle annonce LI 3 et stratum 16. Ce résultat montre que le serveur progresse. La resynchronisation avec les amonts reste à mesurer.

## Diagnostic et correction

Sur [`73712ac`](73712ac.csv), la date de réception traversait les files sans son bit d’époque. Le serveur pouvait décider de répondre avant le saut puis construire T3 avec l’heure corrigée. Lors d’une insertion, la protection de monotonie ramenait 23 écarts à une unité de 2⁻³² s. Lors d’une suppression, 23 écarts dépassaient une seconde. Le contexte entrelacé pouvait déjà avoir été enregistré lors de l’envoi des métadonnées.

1. Le [récepteur](../../../rtl/src/native_transport32.rs) capture le bit d’époque avec T2 au traitement du SFD. Les deux valeurs circulent ensemble dans la FIFO et les métadonnées Ethernet, IP et UDP. Le champ NTP sur le fil reste sur 64 bits.
2. Le [serveur](../../../rtl/src/ntp_server32.rs#L457) compare ce bit à celui de l’horloge réseau à la prise des métadonnées. Il mémorise ensuite tout changement observé, même si le bit revient à sa valeur initiale. Avant le transfert des métadonnées de réponse, il finit de consommer la demande et reste silencieux, y compris pour un KoD.
3. Après ce transfert, le serveur arrête sa décision en même temps que les deux moitiés de T3, au transfert du mot à l’octet 40. Il termine le flux, signature comprise. En cas d’annulation, seul le dernier mot porte `err`, à l’octet 44 ou 64. Le magasin TX revient au début de la trame, sans commit ni confirmation. Un saut plus tardif laisse partir la réponse déjà datée. L’arbitrage TX reste inchangé.
4. Le [statut multihorloge](../../../rtl/src/split_clock.rs#L255) suit les trois étages de sélection. Le domaine réseau masque tout instantané d’une ancienne époque. Sur le serveur discipliné, la consommation d’un contexte entrelacé exige une horloge valide à la décision. La sauvegarde attend le dernier mot accepté et exige une horloge restée valide. Un saut pendant la signature empêche donc la sauvegarde même si T3 était déjà figé. Les profils autonomes sans amont conservent leur mode libre.

## Résultats sur MII simulé

Chaque série couvre IPv4 et IPv6, en clair et avec AES-CMAC. Les formats compact et complet donnent des CSV identiques. Les totaux comptent une seule fois chaque scénario. Les colonnes décrivent la requête examinée, indépendamment de l’amorçage du cache et de la requête suivante.

| Série | Cas | Silence avant métadonnées | Retour arrière TX | Réponses émises |
|---|---:|---:|---:|---:|
| [Classique](classic.csv) | 68 | 30 | 20 | 18 |
| [Entrelacé](xleave.csv) | 20 | 0 | 8 | 12 |
| [Pendant un écho ICMPv4 ou ICMPv6](contention.csv) | 24 | 0 | 16 | 8 |
| Total | 112 | 30 | 44 | 38 |

- **Pourquoi 50 retraits pour 46 anomalies classiques** — quatre sauts tombent au cycle exact du premier mot de T3. Le calcul anticipé du cycle précédent donnait encore une paire cohérente sur la référence. Le correctif écarte aussi ces quatre cas limites. Les 18 transmissions classiques comprennent quatre témoins sans saut et quatorze sauts tardifs.
- **Exemple IPv4 en clair** — avec `vote=2` et `ticks=5970`, T2 est prélevé à 52 415 ns. Le serveur transfère les métadonnées à 60 475 ns, voit la nouvelle époque à 60 655 ns et transfère le premier mot de T3 à 60 695 ns. La référence émettait un écart de 4 295 010 675 unités. Le candidat signale l’erreur à 60 715 ns et le magasin revient en arrière à 61 755 ns. La réponse suivante donne 43 379 unités, soit environ 10,10 µs.
- **Entrelacé** — le banc rejoue un véritable cookie T2 confirmé par la première émission. Il vérifie la consommation de la paire, l’origine renvoyée et le T3 de l’émission précédente pour les réponses conservées. La différence T3 − T2 du paquet entrelacé ne mesure pas sa durée de traitement.
- **Contention** — un écho de 1 452 octets utiles occupe déjà le MII lors du transfert de T3. Les 24 réponses ICMP sont intactes, y compris les 16 cas de retour arrière NTP pendant leur émission. Ce test ne couvre pas une file saturée.
- **Observation** — le [banc Python](step_mii.py) vérifie trames, FCS, adresses, sommes de contrôle UDP non nulles, signatures et confirmations TX. Le [préchargement](../rust-review-20261222/leap.sv) place une seule fois l’horloge près de la frontière UTC et initialise la sélection. Le calendrier et l’application du saut s’exécutent ensuite librement. Le [moniteur complémentaire](step_mii.sv) est passif. Les instants sont en ns, les écarts NTP en unités de 2⁻³² s. `epoch` désigne le front réseau qui échantillonne le changement. `unsync` peut le précéder de 20 ns car le banc observe aussi la sortie combinatoire. `nominal_t3` provient du témoin sans saut.

## Vérification indépendante

- Les **1 014 tests Rust** passent, dont 148 dans `top_split32` et un test long lancé séparément. Les [cinq nouveaux tests du serveur](../../../rtl/tests/ntp_server_native32.rs#L1143) couvrent notamment le blocage des métadonnées, deux sauts pendant l’attente de T3 et la perte de synchronisation. Le [test du statut](../../../rtl/tests/split_clock.rs#L371) vérifie le masquage pendant la propagation. Sept tests rejoués avec `tools.cosim.replay` et Icarus donnent 38 traces conformes. Les 212 tests Python passent. Clippy termine sans erreur avec 272 emplacements signalés, dont 74 pour `duplicate_mod`.
- Les [9 phases de sélection](../roadmap-20261230/selection.csv), les [36 phases de grâce](../roadmap-20261230/grace.csv) et les [62 chronologies TX](../audit-20261230/tx-grants.csv) sont identiques aux CSV précédents.
- Le [moniteur indépendant](epoch_monitor.sv) vérifie le serveur extrait du Verilog généré. ABC PDR démontre huit assertions sans borne de profondeur. Elles portent sur l’ordre des transferts, l’absence de métadonnées périmées, la position et la valeur de l’erreur terminale et les accès au cache. Z3 atteint les cinq témoins, le dernier au pas 40. La [configuration](epoch.sby) laisse libres certaines décisions de validation, de limitation, de correspondance et de fin de calcul. La preuve porte sur le contrôle. Elle ne garantit ni la valeur des données, ni la durée des calculs, ni la progression avec blocage permanent.
- Les vérifications des 32 codecs de métadonnées et du préfixe IPv6, des 32 largeurs de canaux et de la chaîne de métadonnées passent. La preuve du franchissement des événements passe également, avec trois transactions atteintes au pas 59.

## Routage et limites

Vivado 2026.1, Arty A7-100T, diagnostic SFD, quatre amonts français, métadonnées compactes et 1 024 clés synthétiques. À 100/50/25 MHz avec 50 ps d’incertitude de hold, **WNS +2,174 ns, WHS +11 ps, TNS et THS nuls**. Les 62 882 réseaux sont routés sans erreur. Aucune extrémité interne sans contrainte. Le rapport CDC classe 3 249 chemins sûrs, aucun dangereux ou inconnu. Restent quatre avertissements de groupes asynchrones MII et neuf avertissements DRC liés à la configuration de la carte et aux pipelines DSP.

| LUT | Registres | Slices | BRAM | DSP |
|---:|---:|---:|---:|---:|
| 31 976 | 40 099 | 13 216 (83,38 %) | 54 | 4 |

Empreintes SHA-256 des fichiers locaux de cette exécution, hors dépôt.

- `arty_top.v` — `1c6dac22595ce87d62bbfd21c4bdd45af7a4563afcfc3830d45d9fe9ab0d0b1d`
- `arty_ntp_load.bit` — `15a44535b47938f2e64e209a287fa553564e80ef99c0bafe781201eeef8b13c9`

**Suivi du P0.** Le [lot suivant](../double-step-20261230/README.md) traite deux sauts avant la prise des métadonnées. Les limites ci-dessous et le moniteur formel de ce rapport décrivent le candidat à un bit. Un seul bit ne distingue pas deux sauts avant la prise des métadonnées. Le [compteur actuel](../four-step-20261230/README.md) protège aussi contre quatre sauts sans supposer de borne d’attente. Une fois la transaction prise, le serveur mémorise chaque changement visible. Il reste à caractériser les intervalles entre le SFD RX physique et la capture interne, puis entre T3 figé et le SFD TX. Aucun chargement de carte ni essai sur le réseau réel. La dernière image documentée sur carte reste `73712ac`.

## Reproduction locale

Pour le candidat à deux bits, utiliser le [nouveau moniteur](../double-step-20261230/epoch.sh) à la place du `epoch.sh` de ce lot. Depuis la racine du dépôt, avec les dépendances Rust disponibles localement, Python, OpenSSL, Icarus, Yosys, SymbiYosys, ABC et Z3. Le [premier lot](../roadmap-20261230/README.md) donne les commandes de rejeu des phases LI. Pour la référence historique, utiliser séparément `python3 "$d/step_mii.py" /chemin/vers/top_gen-73712ac --reference` et comparer sa sortie à [73712ac.csv](73712ac.csv).

```sh
set -eu
d="$PWD/docs/reports/clock-step-20261230"
work=$(mktemp -d)
export PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1
cargo test --release --offline --locked -p ntp_fpga
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored
cargo clippy --release --offline --locked -p ntp_fpga --all-targets --no-deps
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
gen="$PWD/target/release/top_gen"
for mode in compact full; do
    flag=
    if [ "$mode" = full ]; then flag=--full; fi
    python3 "$d/step_mii.py" "$gen" $flag > "$work/classic.csv"
    python3 "$d/step_mii.py" "$gen" $flag --xleave > "$work/xleave.csv"
    python3 "$d/step_mii.py" "$gen" $flag --contention > "$work/contention.csv"
    for test in classic xleave contention; do
        cmp "$d/$test.csv" "$work/$test.csv"
    done
done
python3 "$d/../audit-20261230/tx_matrix.py" --grants > "$work/grants.csv"
cmp "$d/../audit-20261230/tx-grants.csv" "$work/grants.csv"
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    "--cmac-server-keys=$work/synthetic.keys"
rtl="$work/rtl/arty_top.v"
python3 tools/formal/arty_metadata.py "$rtl"
bash "$d/epoch.sh" "$rtl"
bash tools/formal/arty_channel.sh "$rtl"
bash tools/formal/arty_metadata_chain.sh "$rtl" "$work/chain"
bash tools/formal/event_cross.sh "$rtl" "$work/event"
```

Le routage local utilise Vivado sans accès à la carte.

```sh
tcl="$PWD/tools/vivado/bringup_debug.tcl"
(cd "$work" && vivado -mode batch -source "$tcl" -tclargs "$work/rtl" "$work/route" --sfd-latency)
```
