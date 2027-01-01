# X1 et X2 · Requêtes et réponses sur MII simulé

Le [banc](top.sv) applique les trames aux entrées MII du top scindé à 100/50/25 MHz, puis observe les transferts du serveur et les broches TX simulées. Il relâche les cinq remises à zéro sans précharger l’état interne. L’horloge reste en alarme, LI = 3 et strate 16. Les essais ne sollicitent aucun équipement.

## Résultats du 1er janvier 2027

Chaque ligne du [relevé](results.csv) correspond à un redémarrage, une requête principale et un ou deux témoins de reprise. Les 20 cas sont identiques en IPv4 et IPv6 sur les trois tops. Les volumes incluent les témoins seulement dans les deux dernières colonnes.

| Top | Cas | Réponses claires | Réponses signées | Silences prévus | Témoins servis | Total requêtes |
|---|---:|---:|---:|---:|---:|---:|
| France mixte compact | 40 | 2 | 16 | 22 | 80/80 | 120 |
| France mixte diagnostic SFD | 40 | 2 | 16 | 22 | 80/80 | 120 |
| France sans clés | 40 | 12 | 0 | 28 | 40/40 | 80 |
| Ensemble | 120 | 16 | 32 | 72 | 200/200 | 320 |

Le [vérificateur](verify.py) impose le nombre et l’ordre des fins de requête par port. Les colonnes `plain` et `verify` décrivent respectivement le chemin clair avec validation de l’en-tête et le démarrage de la vérification signée. `reply_bytes` mesure la charge NTP, zéro pour un silence. Chaque requête principale est suivie d’une requête claire de 48 octets, puis d’une signée de 68 octets sur les deux tops mixtes. La simulation attend encore 2 500 cycles RX après les entrées. Seul ARP est retiré du décompte des réponses après contrôle des trames.

- À 84 octets, un champ clair de 36 octets et un champ signé de 16 octets avec suffixe de 20 octets donnent deux requêtes de même taille. À 92 octets, on compare les champs clairs de 16 et 28 octets au champ signé de 24 octets avec suffixe. Les deux profils mixtes servent les versions signées. Le profil sans clés sert les versions claires.
- Le complément de somme en clair mesure 28 octets. Le banc modifie T1 de 65 536 unités NTP après calcul de la somme UDP, puis compense dans le dernier mot de 16 bits. Le profil sans clés renvoie le T1 corrigé comme origine. Les deux profils mixtes restent silencieux.
- Les extrêmes de taille utilisent une MTU IP de 1 500 octets sans options, soit 1 472 octets NTP en IPv4 et 1 452 en IPv6. Une chaîne signée dont un champ fait 12 octets reste sans réponse. Les champs signés de 16, 20, 24 ou 28 octets donnent tous une réponse de 68 octets.
- Le type `0x2005` au début, au milieu ou à la fin de la chaîne signée empêche le démarrage de la vérification. La séquence complète de 28 octets à l’intérieur d’un champ opaque de 32 octets est acceptée. Le [banc Rust](../signe/README.md) complète ces contrôles dans les deux rôles.

## Ce que vérifie la comparaison

Sur les 248 réponses, le banc contrôle préambule, SFD, FCS, adresses, longueurs, ports et sommes IPv4 et UDP. Il reconstruit les 48 ou 68 octets NTP attendus, avec T1 fourni par le stimulus, T2 et T3 observés dans le serveur et l’étiquette calculée par le modèle existant. Les dates doivent aussi être strictement ordonnées dans cette simulation à froid. Huit contrôles négatifs modifient dans une copie du relevé soit le démarrage de la vérification, soit T3, sans changer les trames. Les huit écarts sont détectés.

Ce banc vérifie la transmission exacte des dates observées dans le serveur. Il ne mesure pas leur précision par rapport au PHY. Les silences concernent la fenêtre observée. La [preuve du chemin clair](../format/README.md) traite les pauses et la longueur indépendamment de cette fenêtre.

## Rejeu

Avec les trois tops du [rapport X1 et X2](../README.md#rejeu-local) et Verilator, lancer depuis la racine du dépôt.

```bash
bash docs/reports/r02-20270101/extensions/mii/replay.sh "$COMPACT" "$SFD" "$PLAIN"
```
