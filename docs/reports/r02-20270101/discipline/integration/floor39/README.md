# R02 D1 · Implantation France avec diagnostic SFD et floor39

**1er janvier 2027 · 11 942 slices occupées sur les 15 850 du composant, soit 75,34 %.** Le routage final conserve 738 slices avant le seuil de 80 %. La contrainte de placement interdit 3 198 sites sur 39 rangées. Sur les 12 652 sites autorisés, 710 restent libres et 94,39 % sont occupés.

Cette mesure précède la [confirmation sous délais variables](../confirmation/floor39/README.md). Le nouveau routage dispose de ses propres empreintes et contrôles.

## Comparaison des routages

Vivado 2026.1 Linux, build 6511674, Artix-7 XC7A100T-1, quatre amonts France IPv4, serveur IPv4 et IPv6 en clair et signé, même fichier privé de 1 024 clés de test. Chaque version est synthétisée et routée séparément avec `ExploreArea`, `AltSpreadLogic_high` et `floor39`. Les horloges sont à 100/50/25 MHz avec 50 ps d’incertitude de hold. Le profil compact sert à la simulation et aux preuves. Le profil SFD est celui qui a été implanté.

| Version | LUT | FF | Slices | BRAM | DSP | WNS | WHS |
|---|---:|---:|---:|---:|---:|---:|---:|
| [ND6](../../../../r02-nd6-20270101/floor39/README.md) | 33 498 | 43 018 | 12 107 | 54 | 5 | +0,168 ns | +13 ps |
| [Saut intégré, dates tronquées](before/metrics.csv) | 34 139 | 43 256 | 11 914 | 54 | 5 | +1,215 ns | +20 ps |
| [Âge 32.32 seul](age/metrics.csv) | 34 514 | 43 255 | 11 870 | 54 | 5 | +0,135 ns | +12 ps |
| [D1 final, renouvellement à l’échéance](metrics.csv) | **34 480** | **43 256** | **11 942** | **54** | **5** | **+0,717 ns** | **+10 ps** |
| [Écart D1 final sur ND6](delta.csv) | +982 | +238 | −165 | 0 | 0 | +0,549 ns | −3 ps |

La version qui occupe 11 870 slices conserve une impulsion de 40 ns lors du renouvellement à 512 s pile. Dans quatre des 24 paires du [rejeu à l’égalité](../replay/README.md#renouvellement-sur-le-front-dexpiration), cette impulsion atteint NET et affecte la réponse. Seule la dernière ligne de mesure satisfait simultanément les deux régressions fonctionnelles et le contrôle de dépassement réel.

Les [comptages hiérarchiques ND6](blocks-nd6.csv) et [D1](blocks.csv) montrent une hausse de 492 LUT et de 230 FF dans le moteur de discipline. Le sélecteur passe de 3 014 à 3 531 LUT et le servo de 668 à 766 FF. Les trois canaux de sélection utilisent ensemble 126 FF de plus. Certaines fonctions sont absorbées ou déplacées entre blocs au cours de l’optimisation. Plusieurs blocs peuvent partager une même slice. Ces valeurs ne s’additionnent pas avec celles du moteur qui les englobe. Les [sites occupés](sites.csv) sont ceux de ce placement. Le gain en slices dépend du placement et ne constitue pas une économie garantie à la prochaine synthèse.

## Marges du candidat final

- Le [rapport par horloge](clocks.csv) donne +15,947 ns de setup et +35 ps de hold dans le domaine de discipline à 25 MHz. La [référence ND6](clocks-nd6.csv) avait +19,030 ns et +20 ps. Le [chemin global de setup](paths.csv) relie le bit 45 de l’accumulateur à `tx_path/store/expire` à 100 MHz. Il traverse 18 niveaux logiques. Le hold minimal de 10 ps, incertitude comprise, est interne à `ipv6_tx/ha` à 50 MHz. TNS et THS sont nuls.
- Les 68 762 connexions routables sont routées sans erreur. Vivado classe les 3 290 traversées d’horloge comme sûres. Les marges de capture interne des 64 bits de T3 sont de +1,696 ns en setup et +418 ps en hold. La mesure de précision physique reste dans S02.
- Le [retour SFD](sfd.csv) de SYS à NET conserve +7,145 ns en setup et +391 ps en hold. Les deux étages de chaque synchroniseur se trouvent dans une même slice avec une seule charge sur le premier étage.
- Le [contrôle R02](timing.txt) conserve l’exception documentée RTSTAT-10 pour les 642 sorties de diagnostic internes sans lecteur. Voir les [706 registres concernés](notice.csv), les [resets](resets.csv), les [coins lent et rapide](signoff.txt), les [paires de synchronisation](sync.tsv), les [bits Gray](gray.tsv) et la [levée de l’exclusion en mémoire](release.csv). Le rapport est propre à ce profil et à ce placement.
- Le [nombre de groupes de commandes](controls.txt) passe de 816 à 835. Les sept paires surveillées, quatre bits Gray et trois synchroniseurs, ont chacune leurs deux étages dans la même slice. Les trois avertissements PDRC-190 restants concernent les resets `lock`, `rx` et `tx`. Le [contrôle du placement](../../../timing.py) exige exactement ces trois avertissements sur D1 et conserve le relevé de quatre pour ND6. Les marges des resets sont positives. Le skew maximal surveillé est de 1,445 ns.

## Rejeu

Les [empreintes](inputs.sha256) identifient le diff de `rtl/src` depuis `83143b8` et les deux Verilog générés. Les captures [initiales](before/tops.sha256) et [intermédiaires](age/tops.sha256) servent uniquement à la comparaison. Le contrôle utilise la version locale de l’outil et le fichier de test privé désigné par `KEYS`. Aucun accès à la carte. Les fichiers de configuration et les images restent dans le répertoire privé.

```bash
set -euo pipefail
umask 077
R="$PWD/docs/reports"
D="$R/r02-20270101"
F="$D/discipline/integration/floor39"
W=$(mktemp -d "$PWD/out/d1-floor39.XXXXXXXX")
export CARGO_TARGET_DIR="$W/target" CARGO_NET_OFFLINE=true
git diff --binary 83143b8 -- rtl/src >"$W/rtl.patch"
bash "$D/implement.sh" "$W" "$KEYS"
bash "$D/observe.sh" "$W"
(cd "$W" && sha256sum -c "$F/inputs.sha256")
python3 "$D/timing.py" "$W" --d1
(cd "$W" && vivado -mode batch -nojournal -nolog \
    -source "$R/r02-nd6-20270101/floor39/sfd.tcl" \
    -tclargs "$W/floor39/route/post_route.dcp" "$W/nd-sfd" nd6 >nd-sfd.log 2>&1)
for name in state sfd; do cmp "$W/nd-sfd/$name.csv" "$F/$name.csv"; done
for name in paths blocks clocks; do
    python3 "$F/compare.py" "$name" final "$W/floor39/route/reports" | diff -u "$F/$name.csv" -
done
python3 "$F/compare.py" | diff -u "$F/delta.csv" -
```
