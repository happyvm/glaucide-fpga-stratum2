# KoD RATE à la frontière mensuelle

Le [banc MII](rate.py) vérifie le limiteur du profil scindé à 1 024 clés synthétiques, avec LI 0 et strate 2. Il envoie des rafales de 16 demandes NTPv4 sans cookie depuis une même adresse. Seuls le port source, le timestamp client et les champs qui en dépendent varient dans une rafale. Les quatre profils combinent IPv4 et IPv6 avec le service en clair ou signé.

Le [stimulus](rate.svh) reprend le [préchargement initial](../../rust-review-20261222/leap.sv) à 30 ms de minuit pour le témoin et à 350 µs pour l’essai sous garde. Dans le second essai, le passage au 1er juillet 2015 se fait naturellement. La rafale suivante commence six microsecondes après minuit. L’accumulateur et le limiteur fonctionnent sans intervention entre les paquets. Aucune commande de saut ni modification de génération ne doit se produire.

| Phase | Demandes | En dessous du seuil | Fuites au-delà du seuil | Candidats RATE | Réponses normales | KoD RATE | Silences |
|---|---:|---:|---:|---:|---:|---:|---:|
| Témoin à 30 ms | 64 | 32 | 1 | 31 | 33 | 31 | 0 |
| Sous garde | 64 | 32 | 3 | 29 | 0 | 0 | 64 |
| Après minuit | 64 | 32 | 3 | 29 | 35 | 29 | 0 |

Les [résultats par profil](results.csv) distinguent les décisions du limiteur des réponses réellement émises. La même entrée du limiteur reçoit toutes les demandes d’un essai. Les huit premières consomment le quota, y compris sous garde. La neuvième et les suivantes rencontrent le seuil. Le banc vérifie l’activation de KoD et la comparaison de fuite à 4 096 sur 65 536 lors de chaque décision. Les nombres de fuites observés correspondent à ces séquences déterministes. Ils ne constituent pas une estimation statistique du taux.

Sous garde, la décision de silence s’applique aussi aux trois fuites et aux 29 demandes qui auraient produit RATE. Le serveur ne transmet aucun mot de réponse et n’enregistre aucune paire. Au passage à la seconde suivante, le compteur effectif repart à zéro. Les huit premières demandes de chaque client sont à nouveau servies normalement.

Le [contrôle de transport](../../xleave-20261230/score.py) compare les requêtes MII, les décisions, les octets engagés, les trames TX et leurs confirmations. Les 128 réponses passent les contrôles d’adresse, de port, de FCS, de somme UDP et d’en-tête IPv4 le cas échéant. OpenSSL vérifie les 64 signatures CMAC, dont 30 sur RATE. Les 60 RATE annoncent LI 3, strate 0, RefID RATE, un temps de référence nul et le timestamp client dans les trois autres champs. Les 68 réponses normales indiquent LI 0 et strate 2.

Dans le CSV, les deux colonnes d’écart donnent le temps réseau à la décision par rapport à minuit. Les SFD sont datés depuis le début de la simulation. Les quatre colonnes sont en nanosecondes.

## Rejeu

Avec Python 3.10 ou plus récent, Icarus Verilog et OpenSSL 3, depuis la racine du dépôt. La variable `top` désigne le fichier Verilog du profil scindé à clés synthétiques.

```bash
set -euo pipefail
d="$PWD/docs/reports/tx-guard-20261230/kod"
work=$(mktemp -d)
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
python3 "$d/rate.py" "$top" "$work" --jobs 2 | diff -u "$d/results.csv" -
```
