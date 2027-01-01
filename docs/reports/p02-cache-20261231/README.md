# P02 · Comparaisons du cache entrelacé et construction des réponses

**SRV05 et SRV06 sont démontrées sur le profil numérique scindé de
`floor39`.** Ces deux obligations complètent le [catalogue v1](../p02-catalog-20261231/catalog.csv).
Les trois assertions Rust restantes passent par induction. Les 60 échanges
Icarus montrent que les cas visés se déclenchent sur le module complet.
Les six erreurs injectées dans des copies sont détectées à la ligne attendue.

Le candidat est le Verilog SFD de la [qualification locale](../slices-20261231/tx-depth/density/qualification/README.md)
sur la base `5af99c3`, avec les changements locaux déjà présents. L’audit
compare son empreinte et le corps du serveur avec le profil compact après
retrait de la seule sortie d’observation. Aucun changement de RTL, de
contrainte, de configuration de carte ou de TxHDL.

## Preuves

Le [pilote](prove.py) extrait le serveur et conserve pour chaque banc
l’assertion intégrée concernée. Les modèles formels laissent libres la
lecture du compteur de débit, l’indication de clé disponible et le résultat
de la comparaison de signature. Les instants de consultation, le séquenceur,
les six mémoires du cache et leurs écritures sont conservés. Le contenu
initial des tableaux est arbitraire. Le reset et le balayage des 2 048
cases sont ceux du module. La correction du calcul de signature et le
délai de service ne font pas partie de ces garanties.

| Banc | Profondeur d’induction | Assertions | Hypothèses locales |
|---|---:|---:|---:|
| [Comparaisons enregistrées](../../../rtl/src/ntp_server32.rs#L828) | 4 | 1 | 0 |
| [Lecture, écriture et sélection](ways.svh) | 4 | 25 | 0 |
| [Décalage des douze mots](words.svh) | 3 | 9 | 0 |
| [Choix des dates](dates.svh) | 3 | 9 | 1 |

Les [résultats SBY](../p02-catalog-20261231/results.csv) comptent 44
vérifications dans quatre bancs, avec une assertion commune aux deux
premiers. Les profondeurs indiquent les paramètres du raisonnement par
induction. Les garanties restent valables au-delà de cet horizon.

### SRV05 · Les deux voies

Une adresse arbitraire fixe de onze bits représente n’importe quelle case.
Le moniteur reconstruit son contenu après effacement, sauvegarde,
promotion, consommation et confirmation TX. Il contrôle les six données
échantillonnées avant écriture, y compris si une confirmation arrive
au même front. Le contrôle porte sur le modèle numérique de RAM à
lecture de l’ancienne valeur. Il ne caractérise pas le silicium.

À la décision, les deux comparaisons enregistrées sont confrontées aux
valeurs des entrées vivantes. Le moniteur compare aussi les deux succès
à une référence exprimée à partir du pair, de la famille et du cookie
lus. La voie principale exige une confirmation portant le même cookie
et un temps TX non nul. Si les deux voies répondent, le temps retenu
vient de la principale.

### SRV06 · De la lecture aux mots émis

La seule hypothèse du banc des dates se lit dans la dernière assertion
de [SRV05](ways.svh). Pour une décision valide utilisant la seconde
voie, son temps TX est non nul. La preuve vaut pour toute adresse fixe.
Pour un transfert donné, il suffit donc de considérer l’adresse de
lecture de ce transfert. Le choix de l’adresse du moniteur n’influence
aucune entrée ni aucun état du serveur.

L’[assertion des dates](../../../rtl/src/ntp_server32.rs#L856) compare
T2 et T3 au transfert du mot d’offset 40. Le [contrôle de l’en-tête](../../../rtl/src/ntp_server32.rs#L847)
suit les dix premiers mots depuis leur capture, puis le mot haut de T3
et son mot bas mémorisé à l’acceptation du mot haut. Une attente ne peut
pas faire changer la seconde moitié de T3. Le chemin signé entre ensuite
dans l’état de signature à l’offset 48. La preuve des dates traite le
mode classique, RATE et les deux voies entrelacées.

## Témoins et contrôles négatifs

Le [banc Icarus](cache_tb.sv) active les assertions intégrées du serveur
généré, sans abstraction des mémoires ni de la signature. Le [générateur](sim.py)
réutilise les vecteurs synthétiques du projet. Les confirmations et les
entrées de temps sont pilotées localement. Les [résultats par profil](../p02-catalog-20261231/cache.csv)
regroupent 15 échanges par combinaison IPv4 ou IPv6 et clair ou signé.

- Chaque série provoque un succès de la voie principale, deux de la
  seconde et deux recherches explicitement sans correspondance. Les
  27 promotions comprennent 15 évictions. Sur 60 réponses, 13 sont des
  RATE et 47 sont ordinaires ou entrelacées.
- Les contrôles comparent les douze mots à une image attendue indépendante
  pour chaque échange. Ils imposent des attentes à la réception, sur
  les métadonnées et entre les mots. La prédiction change après l’offset
  40 et chacune des 30 réponses signées attend 120 cycles de signature.
- Les trois derniers scénarios de chaque série fixent la prédiction
  à la dernière valeur de l’ère, à zéro puis à une date égale à T2.
  Les couples numériques attendus sont respectivement
  `(2^64 − 1, 1)`, `(1, 2)` et `(77, 78)`.
- Les deux substitutions de comparateur doivent déclencher l’assertion
  de SRV05. Une promotion avec temps nul et un incrément sans traitement
  du retour à zéro déclenchent celle des dates. Le décalage erroné d’un
  mot et l’altération du T3 mémorisé déclenchent celle de l’en-tête.
  Une erreur de compilation ou une simple expiration ne compte pas.

## Reproduction

Le [rejeu du catalogue](../p02-catalog-20261231/README.md#reproduction-hors-carte)
inclut les quatre preuves et les simulations. Pour rejouer uniquement
ce complément, définir `SFD` comme chemin du Verilog qualifié et
`WORK` comme dossier privé nouveau. Depuis la racine du dépôt, avec
SBY, Yosys, Z3 et Icarus dans le PATH, exécuter les commandes suivantes.

```bash
umask 077
mkdir "$WORK"
report=docs/reports/p02-cache-20261231
python3 "$report/prove.py" "$SFD" "$WORK/cache"
python3 "$report/sim.py" "$SFD" "$WORK/cache_bench"
```

Conserver localement les modèles de simulation, journaux et fichiers
de requêtes. Les copies complètes du serveur contiennent les tables
privées de test. Le dépôt ne reçoit que les bancs, les empreintes et
les bilans de ce rejeu.
