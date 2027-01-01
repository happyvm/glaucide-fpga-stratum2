# R02 · Livraison IPv4 locale du 1er janvier 2027

**Les deux réserves de réception sont levées hors carte pour le profil France v1.** Les fiches [18](../ipv4.psv#L18) et [77](../ipv4.psv#L77) couvrent le TTL. Les fiches [73](../ipv4.psv#L73) et [135](../ipv4.psv#L135) couvrent le même contrôle d’adresse en IP, en amont d’ICMP et d’UDP. Les [autres décisions de R02](../../../feature-roadmap.md#suites-de-la-relecture-normative) restent ouvertes.

## Comportement retenu

- Le [classifieur](../../../../rtl/src/ip_rx32.rs#L130) ne rejette plus un datagramme destiné à l’hôte au seul motif que le TTL vaut zéro. Il conserve le champ reçu dans les métadonnées. Le contrôle de somme couvre toujours le TTL. La [RFC 1122 §3.2.1.7](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.1.7) précise ainsi la livraison finale par rapport à la règle générale de la RFC 791. Le FPGA ne relaie pas les paquets. Le [TTL émis](../../../../rtl/src/ipv4_tx32.rs#L13) reste à 64.
- Les trois tops fournissent au [récepteur](../../../../rtl/src/rx_layers32.rs) le masque de la configuration. Le [top scindé](../../../../rtl/src/top_split32.rs#L269) partage le signal avec le client. Pour un préfixe contigu de /0 à /30, l’adresse de diffusion dirigée s’obtient en mettant tous les bits hôte de l’adresse locale à un. Une telle source est rejetée silencieusement, même si la destination est individuelle. La [RFC 1122 §3.2.1.3](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.1.3) et le [§4.1.3.6](https://www.rfc-editor.org/rfc/rfc1122.html#section-4.1.3.6) permettent un seul contrôle en IP. Aucun nouvel état de réception, aucune étape supplémentaire dans le chemin de données.
- Le masque local n’identifie aucune diffusion d’un réseau distant. Une source distante terminée en `.255` reste admissible. Sur /31 les deux extrémités d’un lien point à point sont individuelles. Sur /32 il n’y a aucun bit hôte. Ces cas ne désactivent pas les autres exclusions, notamment l’adresse propre, la boucle locale et les groupes.

La [RFC 3021 §3.1](https://www.rfc-editor.org/rfc/rfc3021.html#section-3.1) complète la lecture des 33 RFC figées. Elle distingue la diffusion haute et le numéro du sous-réseau dont les bits hôte sont tous nuls. La recommandation de ne pas utiliser ce dernier comme source concerne l’émetteur. Elle ne prescrit pas son rejet général à la réception. Le profil France émet avec son adresse individuelle sur /24. Les essais /31 et /32 vérifient la logique du filtre sans qualifier un déploiement point à point. La continuité du masque reste une hypothèse de configuration.

## Vérifications

| Banc | Résultat et portée |
|---|---|
| [Récepteur Rust](../../../../rtl/tests/support/ipv4_cases.rs#L669) | Neuf couples d’adresses et préfixes, ICMP et UDP, TTL 0, 1, 64 et 255. Les 216 entrées incluent une mauvaise somme et un témoin valide pour chaque combinaison. Vérification des horodatages, des métadonnées et du contenu avec attentes indépendantes des sorties. |
| [Client NTP du top scindé](../../../../rtl/tests/support/ipv4_client_delivery.rs) | Même amont configuré et même origine valide, TTL 1 puis 0 contrôlés séparément. L’adresse finissant par `.127` fournit une mesure sur /24. Sur /25, la sonde reste en attente, sans T4 ni mise à jour de la strate. Les quatre cas contrôlent le TTL émis. |
| [Serveur](../../../../rtl/tests/security_amplification.rs#L573) et [vecteurs](../../../../tools/golden/vectors/README.md) | Silence pour la diffusion locale, puis réponses aux deux clients individuels local et distant. Vecteurs positifs à TTL 1 et 0. Le précédent vecteur de rejet à TTL nul a été remplacé par la diffusion locale. |
| [Modèle de référence](../../../../tools/golden/tests/test_responder.py#L57) | 69 tests Python du modèle et 126 de la suite client. Vérification des sommes avec Scapy. Le modèle reste limité aux en-têtes IPv4 sans options. |
| [Co-simulation](cosim.csv) | 11 tests, 215 bancs Rust/Verilog. Les comparaisons portent sur les interfaces exposées. Les assertions sur la sélection de l’amont et les registres du client sont vérifiées dans la simulation Rust. |
| [Preuve bornée](formal/README.md) | Six assertions sur 22 pas, 12 témoins atteints. Les 256 TTL et les 33 longueurs de préfixe sont symboliques pour un datagramme sans options de 28 octets, sous disponibilité finale des sorties. Les deux contrôles négatifs détectent chacun la réintroduction du comportement précédent. Câblage du masque vérifié sur trois tops. |

## Serveur au MII simulé

Le [banc](mii.py) vérifie [96 entrées](mii.csv) sur les deux profils scindés à 100 Mbit/s, compact et diagnostic SFD. Les 24 sources de diffusion locale et les 12 en-têtes à somme fausse restent sans réponse. Les 60 autres entrées produisent 24 réponses NTP claires, 24 signées et 12 Echo, toutes à TTL 64. Les témoins valides encadrent chaque série. Le contrôle vérifie aussi le contenu, les sommes, les signatures, les confirmations TX et le FCS.

| Délai RX SFD → TX SFD | En-tête IPv4 de 20 octets | En-tête IPv4 de 24 octets |
|---|---:|---:|
| NTP clair | 10,086 µs | 10,406 µs |
| NTP signé | 16,726 µs | 17,046 µs |
| Echo | 6,686 µs | 6,846 µs |

À format et phase d’horloge identiques, les trois TTL reçus 0, 1 et 64 donnent le même délai. Les profils donnent les mêmes lignes, sauf leur nom. Les 79 lignes IPv4 du [banc N01](../../network-20261230/ip/results.csv) ont aussi été reproduites à l’identique sur le compact, délais compris. Ces mesures concernent des trames espacées en simulation. Elles ne donnent aucune nouvelle mesure de placement, de timing ou de latence physique.

## Rejeu hors carte

Base `83143b8` sur `opt/limiter-timing` avec les modifications locales jusqu’aux corrections IPv4. L’[empreinte R01](../../rfc-20261230/snapshot.txt) couvre 193 fichiers. Les [empreintes Verilog](inputs.sha256) distinguent le compact, le SFD et le profil en clair. Le [rapport principal](../README.md#vérifications-et-rejeu) donne les commandes de la suite Rust et de R01. Pour les contrôles ci-dessous, partir de la racine avec les dépendances locales du projet, Python et Scapy, Tcl, OpenSSL, Icarus, Verilator, `fst2tb`, SBY, Yosys et Z3. La variable `KEYS` désigne le fichier privé des 1 024 identifiants de simulation.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-20270101/ipv4
mkdir -p out
W=$(mktemp -d "$PWD/out/r02-v4.XXXXXXXX")
export TMPDIR="$W" CARGO_TARGET_DIR="$W/target" CARGO_NET_OFFLINE=true
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}" PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
python3 -m unittest discover tools/golden
python3 -m unittest discover tools/golden/ntpclient
cargo build --offline --locked --release -p ntp_fpga --bin formal_gen --bin top_gen
bash docs/reports/r02-nd6-20270101/dad/generate.sh "$W" "$KEYS" "$D/inputs.sha256"
python3 "$D/formal/prove.py" "$CARGO_TARGET_DIR/release/formal_gen" "$W" "$W/proof" |
    diff -u "$D/formal/results.txt" -
cargo test --release --offline --locked -p ntp_fpga -j 9 --no-run --message-format=json-render-diagnostics \
    --test top_split32 --test ipv4_native32 --test security_amplification \
    --test top --test ping4 --test udp4_tx_native32 >"$W/benches.jsonl"
python3 "$D/cosim.py" "$W" | diff -u "$D/cosim.csv" -
python3 "$D/mii.py" "$W" "$W/mii" | diff -u "$D/mii.csv" -
python3 "$D/mii.py" "$W" "$W/mii" --recheck | diff -u "$D/mii.csv" -
```
