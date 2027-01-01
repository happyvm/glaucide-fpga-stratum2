# R02 E2 · Réaction du client à la seconde répétée

**Les 72 scénarios Rust passent.** Dans les huit cas qui reprennent le doublet T2/T3 et le statut LI=3, strate 16 de la seconde répétée, le client signale une perte de sondage unique. Il ne remet aucune mesure au filtre. Une réponse fraîche à ce sondage arrive trop tard, car l'alarme l'a clos. Le sondage suivant produit une mesure valide. Avancer les deux dates d'une unité NTP, environ 0,233 ns, donne le même résultat dans les huit cas de contrôle.

## Résultats du 1er janvier 2027

Chaque ligne à huit cas couvre IPv4 et IPv6, en clair et avec CMAC, avec et sans l'option d'entrelacement. Les réponses utilisent l'origine classique, sauf les deux dernières lignes où le serveur recopie le jeton de réception de la requête. Chaque expérience part d'une nouvelle instance du client.

| Deuxième réponse | Cas | Décision |
|---|---:|---|
| LI=3, strate 16, mêmes dates | 8 | Une perte |
| LI=3, strate 16, deux dates avancées d'une unité | 8 | Une perte |
| LI=3 seul ou strate 16 seule, mêmes dates | 16 | Une perte |
| Synchronisée, mêmes dates | 8 | Ignorée |
| Synchronisée, T2 seul avancé d'une unité | 8 | Ignorée en classique. Mesure si l'option d'entrelacement est active |
| Synchronisée, T3 seul ou les deux dates avancées d'une unité | 16 | Mesure |
| Entrelacée, mêmes dates | 4 | Ignorée |
| Entrelacée, nouveau T2 et même T3 | 4 | Mesure de l'échange précédent, avec son T4 |

Les 32 pertes et 24 mesures ferment le sondage. Les 16 réponses ignorées laissent le sondage ouvert. Le banc confirme alors la réception d'une réponse fraîche sur ce même sondage. Dans les 72 cas, la réponse fraîche du sondage suivant fournit exactement une mesure, sans retrait du pair. L'oracle de test vérifie les dates de réception, le décalage, le délai et la dispersion de cette mesure.

**Conséquence pour E2.** Sur ce client, le statut d'alarme suffit à écarter la mesure. Modifier une date ne rétablit pas le sondage. Hors alarme, une modification minime peut changer le verdict du filtre de doublons. Le test ne tranche pas le choix d'unicité sur le serveur ni le risque d'ambiguïté d'une ancienne paire encore utilisable.

## Périmètre et rejeu

Le [banc Rust](repeat.rs) reprend les champs LI, strate, T2 et T3 émis des [huit lignes MII](../../leap.csv). Chaque scénario démarre avec une première réponse LI=1, strate 2. Le client écrit une vraie requête, puis reçoit sa confirmation T1. Pour la réponse suivante, le banc réutilise la paire mesurée et reconstruit l'origine à partir du sondage courant. Les contrôles modifient ensuite le statut ou les dates dans des exécutions indépendantes. Les [fonctions de test existantes](../../../../../../rtl/tests/support/ntp_kod.rs#L69) contrôlent la requête et signent à nouveau les réponses du profil CMAC.

Cette expérience isole le [client natif](../../../../../../rtl/src/ntp_client32.rs#L1031). L'horloge du client garde la même époque et avance de deux secondes entre sondes, selon la cadence initiale du banc. Les T1 et T4 sont synthétiques. Le [scénario serveur](../../README.md#recul-issu-de-la-commande-li) espace ses deux séries d'une seconde. Le test client ne prétend donc pas reproduire la chronologie complète entre deux cartes. Il contrôle la remise au filtre, sans extrapolation au comportement du servo ou d'un autre logiciel NTP.

Depuis la racine du dépôt avec Cargo, TxHDL et les dépendances disponibles localement. Le script crée une copie temporaire de `rtl/` dans `out/`, ajoute le test à la copie et compare les 72 lignes au [CSV de référence](results.csv).

```bash
bash docs/reports/r02-20270101/entrelacement/repeat/client/run.sh
```
