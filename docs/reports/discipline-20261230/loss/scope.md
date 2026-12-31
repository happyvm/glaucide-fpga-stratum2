# D02 — Livraison tardive des pertes

Le client et le filtre communiquent par deux files indépendantes. La première porte les mesures et la seconde les pertes. Un créneau libre côté émetteur signifie que le pont a livré le mot à la file du domaine lent. Le filtre peut encore attendre avant de le retirer. Si les deux files sont pleines quand il redevient libre, il donne la priorité à la mesure.

## Exemple à deux sauts

Le [banc de traversée](loss.sv) fait entrer une mesure du pair 0. Le filtre est occupé lorsque les transactions suivantes arrivent. Le tableau indique le nombre de fronts lents écoulés depuis la levée du reset pour le cas `two` du pair 1, avec phase initiale nulle.

| Front | Observation |
|---:|---|
| 10 | Le producteur émet une perte du pair 1 dans la génération 1. |
| 25 | Il envoie une mesure du pair 1 dans la génération 3. |
| 45 | Le filtre accepte la mesure alors que les deux files contiennent une transaction. |
| 85 | La mesure ressort avec `reach = 1`. |
| 86 | Le filtre retire la perte. L’ancien mot de deux bits n’indique que le pair 1. |
| 127 | L’ancien filtre publie `reach = 2` pour la génération 3. Le filtre corrigé ne produit rien pour cette perte. |

La fenêtre compte huit sondages. Les sept pertes suivantes suffisaient à faire disparaître la validité de la mesure de génération 3. Il en faut désormais huit. La mesure elle-même conserve son T4. Le problème concernait son âge.

## Vérification de l’interface

Le [pilote](replay.py) extrait du profil scindé les deux files à 50 MHz et l’instance de la discipline. Il utilise les ponts, les files à 25 MHz, le filtre et ses consommateurs générés. Les deux horloges ont des périodes de 20 et 40 ns. On retarde l’horloge lente de 0 ou 15 ns. Les données sont présentées au port de sortie du client, sans forcer de registre. Les colonnes `source_*` et `sink_*` désignent l’écriture côté réseau et le retrait par le filtre. Les lectures des deux files sont vérifiées dans chaque ordre, avec comparaison de tous les bits des mots de perte. Le contrôle porte sur le nombre et l’ordre des `PeerStat`, leur génération, leur pair, leur validité, leur registre de présence et T4.

Les [80 cas avant correction](before.csv) et [80 cas corrigés](after.csv) exercent les quatre indices de pair à chaque phase.

| Cas | Essais | Résultat attendu après correction |
|---|---:|---|
| `one`, `two`, `four`, `high_bit` | 32 | La mesure du même pair double une perte plus ancienne. Les générations diffèrent respectivement de 1, 2, 4 ou 16 384. La mesure reste valide jusqu’à la huitième perte de sa génération. |
| `other` | 8 | La perte concerne un autre pair. Aucun état de cet autre pair n’est publié dans la nouvelle génération. |
| `future` | 8 | La perte de la génération suivante devance la première mesure de cette génération. Le filtre la retire sans faire avancer sa génération. |
| `same`, `after`, `before` | 24 | L’arbitrage à génération identique reste inchangé. Si la perte et la mesure attendent ensemble, la mesure passe d’abord indépendamment de l’ordre d’envoi. Une perte traitée avant le saut appartient encore à l’ancienne génération. |
| `exhausted` | 8 | Une mesure artificielle à génération épuisée vide les historiques. Les neuf pertes du même tag ne produisent aucune statistique supplémentaire. |

Les 880 transactions d’entrée sont toutes retirées dans chaque version. Parmi les 720 pertes, la correction écarte 40 anciennes, 8 en avance et 72 à génération épuisée. Le nombre de statistiques passe ainsi de 880 à 760. La priorité à la mesure est observée 64 fois dans les deux versions. Les 24 cas de référence conservent leurs résultats.

Ces séquences condensent les intervalles entre sondages au niveau de l’interface. Elles isolent une possibilité de réordonnancement entre files. Elles n’établissent pas que le planificateur du client puisse la produire sur carte après la garde de reprogrammation des échéances. En particulier, la mesure synthétique marquée comme épuisée ne peut pas être émise normalement par le client.

## Origine de la génération

Le [banc du producteur](producer.sv) exerce séparément le client généré en IPv4 clair. Il capture le port et le nonce de chaque requête, fournit la confirmation T1 puis commande une absence de réponse ou une réponse inutilisable. Le temps NTP avance artificiellement aux échéances visées. Les [84 contrôles](producer.csv) combinent sept chemins, quatre pairs et trois délais d’attente de la file. Une libération immédiate conserve la génération. Une attente d’un cycle inclut un saut et une attente de 21 cycles en inclut deux. Le mot accepté doit contenir la génération de la décision, même lorsque la remise finale voit déjà une autre valeur.

- Le délai expiré, la strate 16 et les codes RATE, DENY et RSTR produisent chacun une perte. Un code de contrôle ne doit être appliqué qu’une fois. RATE fait passer l’exposant de 4 à 5. DENY et RSTR désactivent le pair.
- Après une première perte et un changement de génération, le banc vérifie aussi le cas du pair désactivé et celui de huit tentatives de résolution infructueuses. Aucune nouvelle requête n’a été transmise. La génération de la dernière requête mémorisée serait donc erronée pour ces deux décisions.

## Contrôles de sensibilité

Le [pilote de mutation](mutate.py) modifie des copies temporaires du Verilog. Les [cinq contrôles](mutations.txt) vérifient chacun une erreur précise. Employer la génération à l’envoi de la perte substitue `4102` à `4100` en hexadécimal après RATE. Employer celle de la dernière requête produit l’inverse après huit tentatives de résolution infructueuses. Réduire la comparaison à la parité, accepter les générations en avance ou ignorer le bit d’épuisement doit reproduire la séquence erronée complète des statistiques pour chaque cas. Une autre différence ou un échec de compilation ne valide pas la mutation.

## Rejeu

Les commandes suivantes utilisent Icarus Verilog et Python 3 depuis la racine du dépôt. `top` désigne le fichier `arty_top.v` du profil scindé compact du candidat, d’empreinte SHA-256 `595cf27205f43fdcc2c7e1d249afbdeaff0481d6c8d7e0e4eff1b6e20d050fa4`. Le [pilote du producteur](producer.py) ne nécessite aucun accès au réseau.

```bash
d="$PWD/docs/reports/discipline-20261230/loss"
python3 -B "$d/replay.py" "$top" | diff -u "$d/after.csv" -
python3 -B "$d/producer.py" "$top" | diff -u "$d/producer.csv" -
python3 -B "$d/mutate.py" "$top" | diff -u "$d/mutations.txt" -
```

Le rejeu historique utilise `python3 -B "$d/replay.py" "$previous" --before`, avec le Verilog compact du huitième lot local d’empreinte SHA-256 `6d75d65a5f82af6f67620aa3ab9058102b74bcc6bd9eab8f3fae0e0fb66ff373`. Le pilote exige le port d’origine à deux bits dans cette variante et le port à 18 bits dans la variante courante.
