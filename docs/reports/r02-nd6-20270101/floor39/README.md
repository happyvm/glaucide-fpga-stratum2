# R02 · Routage ND6 avec `floor39`

**1er janvier 2027 · Le profil France respecte les trois fréquences et reste sous les 80 %.** Le RTL avec [confirmation au SFD](../confirmed/README.md) et [garde par voisin](../guard/README.md) occupe 158 slices de plus que [`83143b8`](../../r02-20270101/README.md#routage-du-candidat-sfd). La marge de setup se réduit de 793 ps. Le premier chemin à surveiller reste celui de l’état ICMPv6 vers les diagnostics IPv6. [R02 reste ouvert](../../../feature-roadmap.md#reste-à-clore-en-r02).

## Comparaison à configuration identique

Vivado 2026.1 (6511674), Artix-7 XC7A100T-1, diagnostic SFD, quatre amonts IPv4, serveur IPv4 et IPv6 en clair et signé, 1 024 clés de test. Synthèse sérielle neuve, `ExploreArea`, `AltSpreadLogic_high`, reset `net_auto`, `phys_opt_design -directive Explore`. Le placement `floor39` exclut les 39 rangées basses. Horloges à 100/50/25 MHz avec 50 ps d’incertitude de hold. La référence provient du checkpoint archivé dont les empreintes et contrôles ont été revérifiés.

| Mesure après routage | `83143b8` | RTL ND6 | Écart |
|---|---:|---:|---:|
| LUT | 33 362 | 33 498 | +136 |
| FF | 42 858 | 43 018 | +160 |
| Slices sur 15 850 | 11 949 | **12 107** | **+158** |
| Occupation totale | 75,39 % | **76,38 %** | +1,00 point¹ |
| Slices avant 80 % | 731 | **573** | −158 |
| Slices libres dans `floor39` | 703 | **545** | −158 |
| Tuiles BRAM | 54 | 54 | 0 |
| DSP | 5 | 5 | 0 |
| Setup (WNS) | +961 ps | **+168 ps** | −793 ps |
| Hold (WHS) | +17 ps | **+13 ps** | −4 ps |
| TNS et THS | 0 ns | 0 ns | 0 ns |
| Setup vers T3 | +1,992 ns | +2,321 ns | +329 ps |
| Hold vers T3 | +502 ps | +412 ps | −90 ps |

¹ Écart calculé avant arrondi, 158 / 15 850. Vivado rapporte aussi 95,69 % sur les seuls 12 652 sites autorisés. La [levée de l’exclusion](release.csv) en mémoire conserve les 12 107 sites occupés et les marges. La cible de 80 % représente 12 680 sites. Les 28 derniers restent inaccessibles avec ce placement.

Les [mesures](metrics.csv) et le [comparatif](delta.csv) couvrent l’ensemble des changements de `rtl/src` depuis `83143b8`, ainsi que l’effet du nouveau placement. Dans la hiérarchie [avant](blocks-83143b8.csv) et [après](blocks.csv), `icmp6` gagne 113 LUT et 170 FF, `tx_path/store` 2 LUT et 3 FF, et le client 23 LUT à nombre de FF constant. Des blocs peuvent partager une slice. Le gain ou le coût en slices d’un registre isolé ne se déduit donc pas de ces chiffres.

## Chemins à surveiller

- **Setup NET à 50 MHz.** Le [chemin précédent](paths-83143b8.csv) aboutissait à `errors6/last_local[93]`. Le [nouveau](paths.csv) va de `icmp6/st[1]` à l’activation de `errors6/error_count[10]`. Le trajet passe de 19 à 22 niveaux logiques. Sur les 793 ps de marge perdus, 115 ps viennent du délai logique, 520 ps du routage et 158 ps du décalage d’horloge. Les deux chemins ont des extrémités différentes. Une seule implantation par version ne permet pas d’attribuer cet écart à la seule logique ND6.
- **Hold à 25 MHz.** La marge minimale de 13 ps concerne la sortie de mémoire de `time_sync/cdc` vers `time_sync/c_chan/head[60]`. L’incertitude de 50 ps est déjà prise en compte.
- **Confirmation SFD.** Le [relevé sur le checkpoint routé](sfd.csv) vérifie que les deux paires `sf1 → sf2` et `sfd1 → sfd2` sont chacune dans une même slice, avec une seule charge sur le premier étage. Le trajet direct `nd_toggle → sfd1` entre SYS et NET, horloges liées, garde +7,828 ns de setup et +120 ps de hold. Le premier étage asynchrone côté MAC relève du contrôle CDC. Les marges vers les 64 bits de T3 évaluent la capture interne. La précision T3 sur le lien relève de S02.

## Contrôles du profil France

- Les **68 118** connexions routables sont routées sans erreur. Vivado classe les **3 290** traversées d’horloge comme sûres. Les marges des [resets](resets.csv) sont positives sur les quatre domaines. Les groupes de commandes des registres passent de 841 à 816. Le [relevé par groupe](sites.csv) répartit les sites partagés.
- Les [vérifications aux coins lent et rapide](signoff.txt) passent, ainsi que l’essai avec des contraintes d’entrée et de sortie renforcées. Le skew maximal surveillé est de 1,347 ns. Les quatre avertissements PDRC-190 concernent les trois paires de reset et [`status_cross/ack`](sync.tsv), avec +38,889 ns en setup et +189 ps en hold pour cette dernière. Les quatre paires [Gray](gray.tsv) surveillées restent chacune sur un même site.
- **Réserve connue.** Le contrôle standard refuse toujours RTSTAT-10. Le [contrôle R02](timing.txt) accepte uniquement les 642 sorties sans lecteur des diagnostics ICMP déjà recensées. L’[inventaire](notice.csv) retrouve 706 FF pour les deux familles. Les trois contrôles qui altèrent le diagnostic sont bien rejetés. Aucun avertissement supplémentaire dans les inventaires DRC et méthodologie du profil France.
- Le checkpoint et le bitstream de test restent locaux. Leurs [empreintes](images.sha256) ont été vérifiées. Aucune programmation de la carte.

## Profil mixte

Le [checkpoint France](state.csv) conserve l’émetteur ICMPv6 et le retour SFD. Ses quatre amonts IPv4 rendent inutiles les registres de la garde du client. L’[ancien checkpoint](state-83143b8.csv) permet aussi de vérifier la différence sur le [chemin SFD existant](sfd-83143b8.csv).

Un second routage du même RTL avec le profil `Board` du dépôt active un amont IPv4 et un IPv6. Les deux autres sont désactivés. Le [relevé des registres](state-mixed.csv) retrouve les **quatre bascules `client/nd_held`**. Le [retour SYS vers NET](sfd-mixed.csv) conserve +7,480 ns en setup et +185 ps en hold.

Les [mesures du profil mixte](metrics-mixed.csv) donnent **12 238 slices (77,21 %)**, 35 103 LUT, 44 441 FF, 54 BRAM et 5 DSP. Les 69 957 connexions sont routées. WNS +1,319 ns et WHS +13 ps, TNS et THS nuls. Vivado classe les 3 281 traversées comme sûres. Ce contrôle complémentaire se limite au routage et aux rapports statiques, sans génération d’image ni qualification complète aux différents coins. Les deux configurations diffèrent par le nombre et la famille des amonts. La comparaison chiffrée à `83143b8` utilise exclusivement le profil France.

## Rejeu local

Le point de départ est `83143b8c1853a40efdb3e4beb8a80641e3727f00` avec les huit fichiers de `rtl/src` modifiés dans l’arbre de travail. Les [empreintes d’entrée](inputs.sha256) distinguent ce RTL du commit. Les deux Verilog France régénérés sont identiques à ceux des [vérifications fonctionnelles précédentes](../guard/README.md). Les tests Rust, co-simulations et preuves n’ont pas été relancés pendant cette mesure. Aucun changement de RTL ni de contraintes, aucun accès matériel ou trafic réseau.

Depuis la racine du dépôt, utiliser le même environnement Vivado, les dépendances Rust locales et `KEYS`, chemin absolu du même fichier privé de test. Conserver les sorties dans un espace privé. La branche de comparaison n’a pas besoin d’être extraite si son checkpoint archivé est disponible.

```bash
set -euo pipefail
umask 077
R="$PWD/docs/reports"
D="$R/r02-20270101"
F="$R/r02-nd6-20270101/floor39"
W=$(mktemp -d "$PWD/out/nd-floor39.XXXXXXXX")
export CARGO_TARGET_DIR="$W/tool" CARGO_NET_OFFLINE=true
git diff --binary 83143b8 -- rtl/src >"$W/rtl.patch"
bash "$D/implement.sh" "$W" "$KEYS"
bash "$D/observe.sh" "$W"
python3 "$D/timing.py" "$W" --nd6
(cd "$W" && vivado -mode batch -nojournal -nolog -source "$F/sfd.tcl" \
    -tclargs "$W/floor39/route/post_route.dcp" "$W/nd-sfd" nd6 >nd-sfd.log 2>&1)
for name in state sfd; do cmp "$W/nd-sfd/$name.csv" "$F/$name.csv"; done
for name in paths blocks; do
    python3 "$F/compare.py" "$name" nd6 "$W/floor39/route/reports" | diff -u "$F/$name.csv" -
done
python3 "$F/compare.py" | diff -u "$F/delta.csv" -
```

Le [contrôle R02](../../r02-20270101/timing.py) garde ses valeurs historiques par défaut. L’option `--nd6` compare les sorties à cette capture et exige 816 groupes de commandes. Un autre placement impose une nouvelle revue. Le [comparateur](compare.py) utilise les CSV des deux versions pour calculer les écarts. Pour extraire les anciens trajets et la hiérarchie depuis l’archive, utiliser le sélecteur `83143b8` et le répertoire de rapports correspondant. Le [relevé SFD](sfd.tcl) prend le sélecteur `baseline` sur cet ancien checkpoint.

Pour le profil complémentaire, réutiliser le générateur et les clés du premier bloc. L’absence de `--fr-upstream` sélectionne [Board](../../../../rtl/src/config.rs).

```bash
ROOT=$PWD
M="$W/mixed"
mkdir "$M"
"$CARGO_TARGET_DIR/release/top_gen" "$M/rtl" --with-client --native32 --split-clocks \
    --cmac-server-keys="$KEYS" >"$M/gen.log" 2>&1
(
    cd "$M"
    GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
        -source "$ROOT/tools/vivado/bringup_debug.tcl" -tclargs "$M/rtl" "$M/synth" \
        --sfd-latency >synth.log 2>&1
    mkdir floor39
    cd floor39
    vivado -mode batch -nojournal -nolog -source "$R/slices-20261231/route.tcl" \
        -tclargs "$M/synth/post_synth.dcp" "$PWD/route" ExploreArea AltSpreadLogic_high \
        floor39 >route.log 2>&1
    vivado -mode batch -nojournal -nolog -source "$F/sfd.tcl" \
        -tclargs "$PWD/route/post_route.dcp" "$M/nd-sfd" nd6 >"$M/nd-sfd.log" 2>&1
    vivado -mode batch -nojournal -nolog -source "$R/vivado-20261230/paths.tcl" \
        -tclargs "$PWD/route/post_route.dcp" "$PWD/paths" >paths.log 2>&1
    python3 "$R/t3-path-20261231/measure.py" route paths >metrics.csv
    diff -u "$F/metrics-mixed.csv" metrics.csv
)
for name in state sfd; do cmp "$M/nd-sfd/$name.csv" "$F/$name-mixed.csv"; done
(cd "$W" && sha256sum -c "$F/inputs.sha256")
```
