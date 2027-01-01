# D1 · Implantation après confirmation sous délais variables

**1er janvier 2027 · Vivado 2026.1 Linux, build 6511674.** Profil France à quatre amonts IPv4, serveur mixte IPv4 et IPv6 avec diagnostic SFD et 1 024 clés synthétiques privées. Le routage `floor39` occupe **12 150 slices sur 15 850**. La marge par rapport à 80 % est de 530 slices. La zone de placement en laisse 502 utilisables avant libération des 39 rangées réservées. Les [69 020 connexions](metrics.csv) sont routées sans erreur.

| Version | LUT | FF | Slices | BRAM | DSP | WNS | WHS |
|---|---:|---:|---:|---:|---:|---:|---:|
| [D1 avant confirmation variable](../../floor39/README.md) | 34 480 | 43 256 | 11 942 | 54 | 5 | +0,717 ns | +10 ps |
| [D1 avec réponses récentes](metrics.csv) | 34 571 | 43 332 | 12 150 | 54 | 5 | +1,737 ns | +10 ps |
| Variation | +91 | +76 | +208 | 0 | 0 | +1,020 ns | 0 ps |

La hausse de 1,31 point d’occupation dépend du placement. Les [comptages hiérarchiques](blocks.csv) du moteur de discipline passent de 8 450 à 8 937 LUT et de 7 894 à 7 966 FF. Les variations des autres blocs compensent une partie de cette hausse. Le nombre de [groupes de commandes](controls.txt) passe de 835 à 845.

## Contrôles de routage

- Fréquences de [100, 50 et 25 MHz](clocks.csv) et incertitude de hold de 50 ps. TNS et THS nuls. Le [chemin de setup limitant](paths.csv) relie le FCS Ethernet au registre de T3 dans NET. Le hold minimal de 10 ps concerne la lecture de la file de transfert de l’heure vers NET. La marge de hold reste faible.
- Le [contrôle R02](timing.txt) couvre 3 291 traversées classées sûres, huit horloges, neuf chemins de hold et les [resets](resets.csv). Le rapport conserve l’exception documentée RTSTAT-10 sur 642 sorties sans lecteur parmi les [706 FF de diagnostic ICMP](notice.csv).
- Les quatre bits [Gray](gray.tsv) et deux des trois [paires de synchronisation](sync.tsv) ont leurs deux étages dans la même slice. Les bascules d’acquittement du statut se trouvent dans deux slices voisines, X89Y123 et X89Y124. Cette quatrième alerte PDRC-190 s’ajoute aux trois resets. Marges de +164 ps en hold et +38,862 ns en setup sur la paire.
- Le [retour SFD](sfd.csv) tient ses contraintes. La [libération des exclusions de placement](release.csv) retrouve les mêmes 12 150 slices et les mêmes marges. La [validation locale](signoff.txt) ne programme pas la carte.

## Rejeu

Les [empreintes](inputs.sha256) rattachent le diff RTL depuis `83143b8` aux Verilog compact et diagnostic. Les sorties privées, dont les clés et le bitstream, restent hors du dépôt. Utiliser le même jeu de clés de test via `KEYS` et les outils locaux.

```bash
set -euo pipefail
umask 077
R="$PWD/docs/reports"
D="$R/r02-20270101"
I="$D/discipline/integration"
F="$I/confirmation/floor39"
W=$(mktemp -d "$PWD/out/d1-floor39.XXXXXXXX")
export CARGO_TARGET_DIR="$W/target" CARGO_NET_OFFLINE=true
git diff --binary 83143b8 -- rtl/src >"$W/rtl.patch"
bash "$D/implement.sh" "$W" "$KEYS"
bash "$D/observe.sh" "$W"
(cd "$W" && sha256sum -c "$F/inputs.sha256")
python3 "$D/timing.py" "$W" --witness | diff -u "$F/timing.txt" -
(cd "$W" && vivado -mode batch -nojournal -nolog \
    -source "$R/r02-nd6-20270101/floor39/sfd.tcl" \
    -tclargs "$W/floor39/route/post_route.dcp" "$W/nd-sfd" nd6 >nd-sfd.log 2>&1)
diff -u "$F/sfd.csv" "$W/nd-sfd/sfd.csv"
for name in paths blocks clocks; do
    python3 "$I/floor39/compare.py" "$name" witness "$W/floor39/route/reports" | diff -u "$F/$name.csv" -
done
```
