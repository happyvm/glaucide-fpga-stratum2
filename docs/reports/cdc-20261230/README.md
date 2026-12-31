# Reprise du service après arrêt des horloges MII

30 décembre 2026 · [P0 D02, T02, X02](../../COMPLETION.md) · `opt/limiter-timing`, modifications locales sur `73712ac`

Une brève perte de verrouillage peut remettre à zéro le côté système des files pendant que le PHY ne fournit plus de fronts. Le [contrôleur de reset](../../../rtl/hdl/arty_reset.v) attend maintenant que RX et TX aient chacun échantillonné leur reset avant de libérer le cœur. Le [gestionnaire du PHY](../../../rtl/src/phy_init.rs) dispose d’un reset indépendant. Il peut donc rétablir les horloges dont dépend le reste du circuit.

## Symptôme mesuré

Les [essais précédents](../four-step-20261230/README.md#épuisement-et-reprise) conservaient les horloges. Le [nouveau banc MII](stopped.py) les arrête sur un front descendant pendant une perte de `locked` de 12,8 µs. Les 64 scénarios combinent deux familles IP, clair ou CMAC, classique ou avec amorçage d’un cookie entrelacé, reset pendant le traitement ou après la décision, et quatre arrêts. Le banc laisse passer 2 µs après la libération de la commande du PHY, puis redémarre la première horloge. Si les deux étaient arrêtées, la seconde redémarre 1 µs plus tard. Il utilise la vraie séquence de démarrage et le [moniteur de file](stopped.sv).

| Arrêt et ordre de retour | Anciens succès sur 16 | Anomalies constatées |
|---|---:|---|
| TX seule | 8 | Les 16 réponses suivantes sont valides sur le fil. Huit confirmations ne correspondent plus aux réponses. |
| RX seule | 0 | De trois à six captures internes pour deux requêtes attendues après l’éventuel amorçage. |
| Les deux, RX puis TX | 0 | De cinq à sept captures. Huit discordances de confirmation. |
| Les deux, TX puis RX | 0 | De cinq à sept captures. Huit discordances de confirmation. |

Le résultat est le même avec les [métadonnées compactes](before-compact.csv) et [complètes](before-full.csv). Le test `wire` exige une seule nouvelle réponse au bon échange, LI 3, strate 16 et un intervalle T3 − T2 strictement compris entre 9 et 19 µs. Un zéro peut correspondre à un silence, plusieurs réponses ou un contenu hors critère. Le test `exact_stamps` compare la liste des T2 reçus sur le fil à celle des confirmations. Deux listes vides concordent sans constituer un succès. Le verdict impose les deux tests, les comptes de captures, prises, décisions et commits, l’absence de sauvegarde nouvelle et la cohérence des pointeurs de file.

### Deux confirmations parasites en TX

Sur le premier scénario IPv4 en clair, le TX du premier ARP laisse `t_ok` à un. Le reset interrompt ensuite une demande NTP. Le domaine système reprend à 67 015 ns alors que TX est arrêté. Les bascules de synchronisation sont revenues à zéro. Le retour de l’ancienne valeur à un puis son effacement par le reset local produisent chacun un événement `ok_e`.

| Temps simulé | Événement | Pointeurs écriture / lecture avant événement |
|---:|---|---|
| 67 045 ns | Première fausse fin de trame | 0 / 0 |
| 68 015 ns | Commit de l’ARP de reprise | 0 / 1 |
| 69 155 ns | Deuxième fausse fin de trame | 1 / 1 |
| 75 435 ns | Fin de l’ARP | 1 / 2 |
| 142 655 ns | Commit NTP | 1 / 3 |
| 150 795 ns | Fin du NTP | 2 / 3 |

Le pointeur de lecture termine à quatre pour deux commits. Un simple contrôle de file vide au premier événement laisserait la seconde transition retirer l’ARP en avance. La [file TX](../../../rtl/src/tx_words32.rs) n’a pas été modifiée. La correction empêche les deux côtés de redémarrer à partir d’états incompatibles. En RX, les événements et les pointeurs encore présents à l’arrêt ne doivent pas être interprétés comme de nouvelles captures par le côté système.

## Condition de libération

- La perte de verrouillage mémorisée dans `u_lock` invalide les deux acquittements, même sans front MII. L’impulsion physique doit être capturée par les entrées asynchrones.
- Deux étages arment chaque domaine. La sortie du second étage libère localement l’effacement asynchrone de `seen`. Un front supplémentaire doit observer le reset local actif avant de poser `seen`. Deux étages ramènent cette information à 100 MHz. L’acquittement reste valide jusqu’à la prochaine perte de verrouillage.
- La commande du PHY suit la garde initiale de 160 cycles. Le [générateur](../../../rtl/src/bin/top_gen/board_reset.rs) relie `rst_phy` à la seule instance `arty_top_phy`. Les enveloppes [classique](../../../rtl/hdl/arty_top_board.v) et [scindée](../../../rtl/hdl/arty_top_board_split32.v) raccordent ce port. Régénérer ensemble `arty_top.v`, `arty_reset.v` et `arty_top_board.v`.
- Le reste du circuit attend aussi les deux acquittements. Tant qu’un domaine n’a pas échantillonné son reset, le cœur reste indisponible. Un arrêt ultérieur sans nouvelle perte de verrouillage peut encore suspendre la progression. Ce dispositif ne détecte pas une perte de lien générale.

## Contrôles sur le RTL corrigé

Le [test de distribution](../../../rtl/hdl/tests/arty_reset_tb.v) utilise des périodes RX et TX de 38 et 42 ns. Il couvre le démarrage sans horloge du PHY, les fronts internes décalés ou alignés, une horloge arrêtée juste après la montée du reset local et une nouvelle perte de verrouillage pendant sa libération. Les deux modes passent.

Le banc MII utilise le profil français scindé avec une clé publique de serveur. L’état initial du compteur est placé à `0x7ffc` en simulation et quatre commandes réelles de pas l’amènent à `0x8000`. Le stimulus réutilise le [pilote du seuil](../four-step-20261230/four_mii.py). Le banc vérifie que le temporisateur du gestionnaire PHY progresse déjà pendant l’attente du cœur, que chaque pointeur de confirmation suit les transferts et que leur état final est cohérent. Il observe aussi les événements système pendant la libération décalée. La sortie `rst_phy` libère l’automate interne, qui doit lui-même maintenir le reset physique du PHY pendant 10 ms. Les retours MII simulés après 2 et 3 µs sont des stimuli de test indépendants du PHY réel. La réponse après le reset commun doit rester en alarme. La resynchronisation avec les quatre amonts et la confirmation de la précision UTC ne sont pas mesurées ici.

Les [64 essais compacts](compact.csv) et les [64 essais complets](full.csv) passent sur le RTL régénéré. Les deux CSV corrigés concordent à l’octet près. Les 16 cas historiques par format avec les cinq horloges actives conservent leurs chronologies, y compris les échanges entrelacés. La [preuve du contrôleur](formal/README.md) vérifie 22 assertions sans borne et atteint quatre témoins. Les trois mutations sont détectées. Les six sorties du contrôleur restent logiquement équivalentes entre les deux variantes de l’acquittement. Une [preuve distincte du transfert TX](commit/README.md) vérifie onze assertions et deux témoins sur une période de service sans reset. Ses trois mutations sont aussi détectées. La [preuve RX](rx/README.md) couvre les 2 048 mots de 38 bits avec 23 assertions sur les pointeurs et cinq sur les données, quatre témoins et trois mutations détectées.

Le [contrôle de l’inventaire](../inventory-20261230/README.md) confirme 1 038 tests Rust ordinaires et le test long réussi séparément. Les 21 tests du générateur comprennent la détection d’une modification inattendue de l’instance PHY. Clippy signale toujours 271 emplacements avec 74 `duplicate_mod`. Les 217 tests Python du lot précédent ont été rejoués. Les profils de diagnostic `--load-test` et `--sfd-latency` passent l’élaboration du cœur par Icarus.

### Deux alertes CDC-7 levées au second routage

La première version du correctif réinitialisait directement les deux registres `seen` par `lock_reset`. Les essais logiques passaient et le routage donnait un WNS de +2,690 ns et un WHS de +19 ps. Vivado classait cependant les deux entrées `u_reset/u_rx_ack/seen_reg/CLR` et `u_reset/u_tx_ack/seen_reg/CLR` en **CDC-7**. Cette version est écartée. La version retenue fait passer la désactivation de l’effacement par les deux étages locaux `arm`. La [preuve d’équivalence](formal/README.md) porte sur les six sorties logiques. Après routage de cette version, les deux alertes CDC-7 ont disparu. Vivado reconnaît les deux retours de `seen` vers le système comme des synchroniseurs CDC-3 à deux étages.

## Traversées physiques

Vivado 2026.1 a routé les 64 825 connexions sans erreur sur Arty A7-100T. Le profil de diagnostic SFD à 1 024 clés synthétiques occupe 32 642 LUT, 41 003 registres, 13 804 slices (87,09 %), 54 BRAM et quatre DSP. À 100/50/25 MHz avec 50 ps d’incertitude additionnelle de hold, `timing_hold50.rpt` donne **WNS +2,311 ns et WHS +19 ps**, TNS et THS nuls. Aucun point interne sans contrainte. Les 3 338 extrémités analysées par `report_cdc` sont classées sûres. Les avertissements de groupes d’horloges asynchrones restent présents.

Les quatre rapports `ack_{rx,tx}_{max,min}.rpt` mesurent le chemin local de `arm_reg[1]` à `seen_reg/CLR`. Les marges de recovery sont obtenues au coin lent et celles de removal au coin rapide.

| Domaine | Recovery | Removal |
|---|---:|---:|
| RX | +37,347 ns | +0,810 ns |
| TX | +37,533 ns | +0,726 ns |

Le contrôle des entrées et sorties signale une entrée et quatre sorties sans délai avec exception de faux chemin, et une sortie portant une horloge. Les neuf avertissements DRC persistent (un CFGBVS-1, deux DPIP-1, deux DPOP-1 et quatre DPOP-2). Le signoff du candidat de livraison reste ouvert. Ce bitstream local n’a pas été chargé sur la carte.

| Fichier de cette exécution | SHA-256 |
|---|---|
| `arty_reset.v` | `67773e772953ab6c6c6fc1c53ba70cbb3a9d03979e106c0518014ec280ba3738` |
| `arty_top.v` | `32f735ab05c121fbacd1382b925dc07d0fb3dd152037b134b5afa9171725d0a9` |
| `arty_top_board.v` | `8238c74a829f798c510280e5c1cb93fae1acb763134e366dfd015533179c949c` |
| `arty_ntp_load.bit` | `1c25f6d2070242989b32b2913d5db49a49e42d6935b6bf957cb21e6224a174ec` |

Le [diagnostic de skew](gray.tcl) vérifie la présence de trois bus Gray aux premiers étages de synchronisation. Il reconstruit les sources par le cône de chaque entrée D et exige autant de sources que de destinations. La limite de contrôle de 10 ns correspond à une période du domaine interne le plus rapide. Elle est ajoutée en mémoire **après** écriture du checkpoint routé et du bitstream. Le placement et le routage n’ont pas utilisé cette limite. La campagne vise le profil SFD avec 1 024 clés synthétiques.

| Bus de pointeurs | Bits | Skew maximal avant correctif | Skew maximal avec `arm` |
|---|---:|---:|---:|
| Lecture RX, système vers RX | 12 | 1,343 ns | 1,032 ns |
| Écriture RX, RX vers système | 12 | 0,861 ns | 1,033 ns |
| Lecture TX, TX vers système | 11 | 1,176 ns | 0,940 ns |

Le [routage précédent](../upstream-step-20261230/README.md#routage-du-profil-sfd-avant-le-nouveau-reset) classait les 3 343 extrémités CDC analysées comme sûres. Les échecs du reset étaient pourtant reproductibles en simulation. Ces mesures de skew ne couvrent pas les transferts multibits par acquittement tels que le pointeur de commit TX. Les délais des broches MII et les exceptions sont dans les [contraintes carte](../../../constraints/arty_a7_100.xdc), les [contraintes du top](../../../tools/vivado/top_timing.xdc) et le [diagnostic UART](../../../tools/vivado/bringup_debug.xdc). Les décalages de piste et la latence du PHY restent à caractériser.

## Rejeu hors ligne

Depuis la racine du dépôt, avec l’historique Git du projet et le même environnement que le [lot amont](../upstream-step-20261230/README.md). L’option `--before` reprend le reset de `73712ac` et rétablit l’ancien câblage dans une copie temporaire. Elle vérifie les 56 échecs attendus. Le mode normal exige zéro échec. La comparaison des CSV vérifie aussi l’identité des cas concernés.

```sh
set -eu
d="$PWD/docs/reports/cdc-20261230"
work=$(mktemp -d)
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=4
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
gen="$PWD/target/release/top_gen"
cargo test --release --offline --locked -p ntp_fpga --bin top_gen
iverilog -g2012 -s arty_reset_tb -o "$work/reset" rtl/hdl/arty_reset.v rtl/hdl/tests/arty_reset_tb.v
vvp "$work/reset"
vvp "$work/reset" +aligned
for mode in compact full; do
    set --
    if [ "$mode" = full ]; then set -- --full; fi
    python3 "$d/stopped.py" "$gen" "$@" --before > "$work/before-$mode.csv"
    cmp "$work/before-$mode.csv" "$d/before-$mode.csv"
    python3 "$d/stopped.py" "$gen" "$@" > "$work/$mode.csv"
    cmp "$work/$mode.csv" "$d/$mode.csv"
done
```

Pour le routage local, attendre la fin des compilations et vérifier la mémoire disponible. Le [pilote Tcl](route.tcl) utilise un processus de synthèse et un plafond global de deux threads. Cette commande produit un fichier local sans programmer de carte.

```sh
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    "--cmac-server-keys=$work/synthetic.keys"
vivado -mode batch -source "$d/route.tcl" -tclargs "$work/rtl" "$work/route" --sfd-latency
```
