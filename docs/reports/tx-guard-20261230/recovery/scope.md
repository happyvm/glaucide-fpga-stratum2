# Reprise NTP au MII après la garde mensuelle

Le [banc](recover.py) envoie huit requêtes NTP par scénario. Les quatre profils associent IPv4 ou IPv6 au service en clair ou signé. Chacun couvre LI 0, LI 1, LI 2 et le retrait de chacun des deux votes à environ 61 µs de sa cible. Les deux cibles sont le 1er juillet 2015 à 00 h 00 pour LI 1 et une seconde plus tôt pour LI 2. LI 0 sert de témoin au passage à minuit.

| Requête | Vérification |
|---|---|
| 1 | Une réponse classique à environ 20,2 ms de la cible confirme une paire T2 et SFD avant la garde. |
| 2 et 3 | Pendant un écho ICMPv4 long, le client présente le T2 reçu puis demande une réponse classique. Les deux décisions précèdent le saut. |
| 4 | Après le retour de la génération réseau, un autre client vérifie le statut sans écraser la première paire. Un saut doit produire LI 3 et strate 16. Sans saut, on attend LI 0 et strate 2. |
| 5 | Le premier client présente à nouveau le T2 initial. Après un saut, le serveur doit revenir au mode classique à la strate 2. Sans saut, la garde doit avoir préservé la première paire. |
| 6 | Le client présente le T2 de la cinquième réponse. Le recul LI 1 maintient le plancher temporel et impose une réponse classique. Les autres cas exigent le SFD confirmé de la cinquième réponse. |
| 7 et 8 | Deux secondes plus tard, une dernière tentative avec le premier T2 doit revenir au mode classique. Le T2 de la septième réponse doit ensuite restituer son propre SFD confirmé. |

Le [stimulus](recovery.svh) reprend le préchargement initial de la [simulation LI](../../rust-review-20261222/leap.sv). L’accumulateur est avancé à vide avant les requêtes 2 et 7. Le retrait d’un vote modifie le registre de vote avant la cible. Quand le vote subsiste, le matériel commande et applique le saut pendant la transmission de l’écho. Après la requête 4, le banc injecte des mesures synthétiques sur le canal Sample, au rythme des transferts acceptés. Chaque groupe donne quatre mesures à chacun des quatre pairs. Les 16 mesures retardées de la génération 1 doivent laisser le serveur en alarme. Les 16 mesures de la génération 2 doivent produire une seule mise à jour à décalage nul et le retour à la strate 2. La reprise n’écrit aucun état du servo.

Le [contrôle des trames et des confirmations](../../xleave-20261230/score.py) compare les octets MII, les engagements TX, les captures SFD, leur retour au serveur et la provenance des horodatages. Le banc contrôle aussi les sommes IP et UDP applicables, l’écho intégral, les signatures CMAC par OpenSSL, les destinataires, les champs NTP et l’ordre des réponses. Les temps des CSV sont en nanosecondes de simulation. Le décalage T3 moins SFD de la troisième réponse est exprimé en unités de 2⁻³² s. Les temps de reprise dépendent de la cadence artificielle des mesures. Le banc ne modélise ni les échanges amont réels ni le délai de reprise physique.

## Observation avant correction

Le [témoin initial](before.csv) produit 160 réponses pour 160 demandes. Dans les huit scénarios avec saut, la deuxième demande utilise une paire historique confirmée. Sa réponse quitte le MII 82,943 µs après le saut. La réponse classique suivante quitte le MII entre 92,063 et 95,263 µs après le saut avec un T3 décalé de près d’une seconde. Les deux réponses indiquent encore la strate 2. Leurs décisions précèdent le saut de 12,350 à 30,310 µs. Les mesures de la génération 2 rétablissent ensuite la synchronisation dans les huit cas.

## Observation avec la garde

Le [rejeu des vingt scénarios](after.csv) donne 40 demandes inhibées, toutes admissibles et sous le seuil du limiteur. Le bit 5 du statut est actif aux deux décisions. Aucune ne consomme une paire, ne produit de mot de réponse ni de confirmation. Les vingt échos arrivent intacts. Sur les 120 réponses vérifiées, 60 portent une signature CMAC et 48 restituent une confirmation historique.

- Les huit sauts produisent chacun l’alarme à la requête 4, puis une seule mise à jour et un retour à la strate 2 après les mesures de la génération 2. La requête 5 reçoit une réponse classique. Pour les quatre reculs LI 1, la demande 6 reste classique.
- Dans les douze cas sans saut, la requête 5 retrouve toujours le SFD de la première réponse. Les demandes 8 retrouvent le SFD de la réponse 7 dans les vingt cas.
- Les [quatre essais supplémentaires de réouverture](release.csv) déplacent la fin de la garde au milieu du traitement de la demande 3, avec LI 0 et sans saut. À la prise des métadonnées le bit 5 vaut 1. Il retombe 1,400 à 3,360 µs avant la décision. Le serveur conserve la marque de péremption, inhibe cette réponse et sert la demande 4. Ces quatre essais ajoutent 32 demandes, huit inhibitions et 24 réponses.

## Rejeu

Avec le profil scindé à 1 024 clés synthétiques, Icarus Verilog, Python 3.10 ou plus récent et OpenSSL 3. Le chemin `top` désigne le fichier Verilog candidat et `previous` le fichier du [neuvième lot](../../discipline-20261230/README.md). Depuis la racine du dépôt, un répertoire temporaire permet de conserver les traces détaillées. L’option `--jobs 4` lance quatre simulations en parallèle.

```bash
set -euo pipefail
d="$PWD/docs/reports/tx-guard-20261230/recovery"
work=$(mktemp -d)
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
python3 "$d/recover.py" "$top" "$work/current" | diff -u "$d/after.csv" -
python3 "$d/recover.py" "$top" "$work/release" --release | diff -u "$d/release.csv" -
python3 "$d/recover.py" "$previous" "$work/previous" --before | diff -u "$d/before.csv" -
```
