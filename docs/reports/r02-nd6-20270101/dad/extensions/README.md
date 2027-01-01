# R02 · Extensions NTP après le démarrage IPv6

**Le [CSV X1 de référence](../../../r02-20270101/extensions/mii/results.csv) est reproduit octet pour octet après les 120 démarrages DAD simulés.** Le 1er janvier 2027, les trois tops privés du candidat ont traité 320 requêtes NTP. Les 248 réponses attendues incluent les 200 témoins de reprise. Les 72 autres requêtes sont restées sans réponse comme prévu. Le serveur mixte conserve le clair à 48 octets et accepte les extensions signées.

| Top | Démarrages | NS de DAD | Requêtes NTP | Réponses NTP | Témoins servis |
|---|---:|---:|---:|---:|---:|
| Compact mixte | 40 | 80 | 120 | 98 | 80/80 |
| SFD mixte | 40 | 80 | 120 | 98 | 80/80 |
| Sans clés | 40 | 80 | 80 | 52 | 40/40 |

Le [bilan](startup.csv) relie les dates des deux sollicitations et des ouvertures de service au nombre de requêtes par profil. Pour chaque cas IPv4 et IPv6, le [générateur du banc](startup.py) combine en privé le [démarrage MDIO et DAD](../mii/dad.sv) avec le [banc X1](../../../r02-20270101/extensions/mii/top.sv). Les phases des horloges restent celles du banc X1. Le [contrôle DAD](../mii/run.py) vérifie avant chaque série la trame ARP et les deux NS, les confirmations SFD, les échéances et les deux activations sans doublon. Le [vérificateur X1 inchangé](../../../r02-20270101/extensions/mii/verify.py) contrôle les chemins de réception et les réponses NTP.

Les périodes inactives du PHY et du compteur DAD sont accélérées suivant la [méthode du banc de démarrage](../mii/README.md#accélération-et-rejeu), avec 340 cycles NET de marge. Ce banc conserve l’état d’alarme du démarrage. L’identité du CSV porte sur les entrées, les chemins, les tailles et les témoins. Les horodatages T2 et T3, contrôlés à chaque exécution, varient avec la durée du démarrage. Les conflits et les arrêts TX sont couverts séparément par le banc de démarrage.

## Rejeu local

Utiliser Python 3.10 ou plus récent et Verilator 5 depuis la racine du dépôt. `PROFILS` désigne le dossier contenant les [trois Verilog identifiés](inputs.sha256). Le script vérifie les empreintes, construit les bancs et compare les deux CSV sans lancer Vivado ni accéder à la carte.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-nd6-20270101/dad/extensions
WORK=$(mktemp -d "$PWD/out/dad-extensions.XXXXXXXX")
bash "$D/replay.sh" "$PROFILS" "$WORK"
```
