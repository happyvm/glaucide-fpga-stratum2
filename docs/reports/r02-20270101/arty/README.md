# R02 · Routage du 1er janvier 2027 sur Arty A7-100T

**[Résultats sur la carte](board/README.md).** Le bitstream du banc a été chargé en JTAG volatil. Le serveur a retrouvé la strate 2 et répondu aux 2 048 requêtes du banc, dont 1 024 signées.

Vivado 2026.1 Linux a routé deux fois le profil France scindé avec diagnostic SFD, quatre amonts IPv4 et un serveur mixte IPv4 et IPv6. **12 134 slices sur 15 850 (76,56 %)**, soit 546 slices sous le seuil de 80 %. Le placement `floor39` laisse 518 sites disponibles dans la zone autorisée. La [libération des exclusions](floor39/release.csv) confirme l’occupation et les marges après retrait des 39 rangées réservées.

| Version | LUT | FF | Slices | BRAM | DSP | WNS | WHS |
|---|---:|---:|---:|---:|---:|---:|---:|
| [D1 avec confirmation sous délais variables](../discipline/integration/confirmation/floor39/README.md) | 34 571 | 43 332 | 12 150 | 54 | 5 | +1,737 ns | +10 ps |
| [R02 après démarrage à froid et ICMPv4](floor39/metrics.csv) | 36 236 | 45 103 | 12 134 | 54 | 5 | +1,319 ns | +9 ps |
| Variation depuis D1 | +1 665 | +1 771 | −16 | 0 | 0 | −0,418 ns | −1 ps |

Les [ressources logiques](floor39/blocks.csv) augmentent et les [groupes de commandes](floor39/controls.txt) passent de 845 à 967. Le [placement](floor39/sites.csv) absorbe cette hausse. L’écart de 16 slices ne garantit aucun gain sur une prochaine implantation.

## Quelle image charger

Le [banc de simulation](simulation/README.md) emploie les 1 024 clés synthétiques de la [régression R02](../icmp4/inputs.sha256). Une sonde signée avec ce jeu n’a reçu aucune réponse de l’ancienne image du banc. Le second routage conserve donc les 1 024 clés de test historiques du banc. Seule cette seconde image est destinée à l’Arty.

Le [contrôle de correspondance](identity.py) vérifie que les Verilog compact et SFD ont changé uniquement sur les 1 024 initialisations de chacune des deux mémoires de clés et de sous-clés. Le Verilog clair est identique. Les [empreintes du profil du banc](inputs.sha256) distinguent les builds. Les deux routages ont donné les mêmes mesures dans les fichiers ci-dessous. Le [SHA-256 du bitstream du banc](image.sha256) identifie le fichier produit lors de cette session. Un nouveau bitstream peut intégrer une autre date. Les fichiers de clés, Verilog, checkpoints et bitstreams restent privés.

## Vérifications physiques du routage

- [Contrôles de timing](floor39/timing.txt) sur 72 173 connexions routées sans erreur. À [100, 50 et 25 MHz](floor39/clocks.csv), TNS et THS sont nuls avec 50 ps d’incertitude de hold. Le [setup limitant](floor39/paths.csv) relie l’accumulateur d’horloge à l’expiration de la file TX dans SYS. Le hold minimal de 9 ps concerne le canal de métadonnées UDP IPv6 dans NET et reste étroit.
- Les [deux coins de fonctionnement et les contraintes E/S renforcées](floor39/signoff.txt) passent. Les [quatre domaines de reset](floor39/resets.csv) et le [retour SFD](floor39/sfd.csv) ont des marges positives. L’avertissement RTSTAT-10 couvre les 642 sorties sans lecteur déjà identifiées parmi les [706 FF de diagnostic ICMP](floor39/notice.csv).
- Vivado classe 3 292 traversées sûres. Les quatre bits [Gray](floor39/gray.tsv) et deux des trois [autres paires](floor39/sync.tsv) ont les deux étages dans la même slice. Les bascules d’acquittement du statut se trouvent en X48Y61 et X48Y62, avec +162 ps en hold et +38,902 ns en setup. Cette paire et les trois resets expliquent les quatre avertissements PDRC-190.

## Rejeu hors carte

Depuis la racine du dépôt, définir `REGRESSION_KEYS` et `BOARD_KEYS` avec les chemins des deux jeux de test privés. Exécuter `bash docs/reports/r02-20270101/arty/replay.sh` avec Vivado 2026.1 et le cache Cargo locaux. Le [script](replay.sh) fixe la date de génération au 1er janvier 2027 à 00 h UTC, compare les résultats des deux routages au même relevé et vérifie séparément les empreintes des fichiers générés. Il ne se connecte ni au JTAG ni au réseau du banc.
