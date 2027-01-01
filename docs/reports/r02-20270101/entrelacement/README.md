# E1 et E2 · T2 sauvegardé, T3 confirmé et seconde répétée

**1er janvier 2027.** Selon la [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2), il faut distinguer les dates d’un même paquet, identifier une réponse antérieure et ne consommer sa paire qu’une fois. L’unicité des dates entre paquets demande un contrôle supplémentaire quand l’heure recule.

## Défaut reproduit et corrigé

Le [test de régression](../../../../rtl/tests/support/ntp_rfc_xleave.rs#L369) fait répondre le serveur en alarme. Cette réponse a un SFD réel dans le modèle mais aucune entrée réutilisable. Après retour de la synchronisation, on propose le même T2 avec une nouvelle réponse sans confirmation. Au troisième échange le serveur seul rendait le T3 de la première réponse (4 294 967 329, indicateur 8). Le résultat attendu est le T3 classique de l’échange courant (8 589 935 592, indicateur 4). La [correction](../../../../rtl/src/ntp_server32.rs#L746) interdit de sauvegarder un nouveau contexte si la case contient déjà une confirmation non nulle de même T2. Elle couvre aussi le recouvrement lecture-écriture de la RAM et le front de sauvegarde. La réponse courante peut toujours sortir en classique. La paire suivante, correctement confirmée, reste réutilisable. Le scénario passe dans les deux familles en Rust et en [co-simulation](../cosim.csv). Le test impose les dates à l’entrée du serveur. Il ne démontre pas à lui seul cette séquence complète depuis les broches.

## Preuves composées

[Six inductions par profil](results.txt), 89 assertions par profil. Les deux Verilog sont ceux du candidat v1 après correction du voisinage.

1. Les [44 assertions P02](../../p02-cache-20261231/README.md) contrôlent les mots envoyés, l’inégalité T2/T3, les deux comparaisons enregistrées et la validité des voies. Elles reprennent les hypothèses du banc P02.
2. [La barrière](fence.svh) établit que les sauvegardes croissent strictement pour les dates inscrites dans une demi-ère commune de 2³¹ secondes. L’origine est symbolique, y compris au passage de 2036. Un même T2 ne peut donc pas être inséré deux fois entre deux resets. Un saut ou un recul observé interdit la réutilisation des dates antérieures à la barrière, borne comprise.
3. [Le suivi d’une identité symbolique](consume.svh) prend comme hypothèse cette insertion unique. Il suit une case parmi 2 048, la famille, l’adresse et T2 dans les deux voies, même après promotion ou remplacement. Toute consommation exige un T3 non nul issu de la dernière confirmation correspondante ou copié lors de la promotion. L’ancienne paire devient indisponible dès la décision, même si la publication est ensuite annulée. La date sélectionnée atteint le mot 40. Une confirmation de même case et même T2 antérieure ou simultanée exclut la sauvegarde. Ces deux derniers contrôles sont des assertions.
4. La [preuve du magasin et de la confirmation](../../s01-ntp-20270101/README.md#confirmation-gardes-et-interruptions) se place en aval. Elle suppose une trame conforme, des horloges continues et un retour ordonné. Le plafond de 57,78883 ms va de l’écriture de la métadonnée au FCS du serveur. Ajouter 20 fronts TX et 190 ns donne 57,78982 ms. Le temps entre capture de T2 et écriture de la métadonnée reste hors de ce calcul.

**Retour tardif.** La confirmation porte la case et T2. Un ancien retour survenant après une nouvelle sauvegarde de même identité serait indiscernable pour le serveur seul. En régime continu, deux calculs écartent ce chevauchement sur le profil numérique à quatre amonts. En cas d’interruptions, la [preuve en fronts actifs](active/README.md) traite l’ordre des retours.

- Pour une [seconde intercalaire annoncée](../../s01-calendar-20270101/README.md), les gardes imposent une avance de 15 613 335 ns sur le dernier mot valide de `rp`. Le FCS nécessite au plus 9 606 230 ns à partir de ce mot, puis le retour 990 ns. Il reste **6,006115 ms** avant la frontière. Les anciennes demandes encore en réception sont invalidées par l’époque.
- Lors du [STEP initial](acquisition.md), prendre comme origine le premier front NET qui voit la nouvelle génération. Toute réponse antérieure encore susceptible de sortir a déjà remis ses métadonnées. Le quorum et le réarmement imposent **484,13281 ms au moins** avant une nouvelle sauvegarde synchronisée. La marge sur le retour ancien est de **426,34299 ms**. Cet argument ne nécessite pas de borner la rétention avant métadonnée.

Ces calculs supposent les horloges continues de S01 et la purge coordonnée des files au reset. Ils excluent les injections arbitraires de retours, une suspension TX de durée libre, les changements d’époque rapprochés non couverts par ces deux cas et les topologies à moins de quatre amonts. La reprise du temps physique au PHY relève de S02. Il n’existe pas de garantie générale d’unicité du T3 entre réponses.

### Que se passe-t-il si TX s’arrête pendant le saut initial ?

Le raisonnement suivant est une **composition conditionnelle** des résultats existants. Le temps écoulé n’est plus borné. L’[expiration](../../../../rtl/src/tx_words32.rs#L445) peut retirer une trame avant départ, mais la tête déjà lancée au SFD peut encore donner une confirmation lors de la reprise.

1. Si l’ancienne réponse n’a pas encore figé son T3 au changement d’époque, le [serveur](../../../../rtl/src/ntp_server32.rs#L902) marque la réponse périmée et provoque son abandon. Si le mot 40 est déjà transféré, la demande a nécessairement franchi le routeur, puisque la file `rp` ne peut contenir onze mots.
2. À cette prise, [S01](../../s01-ntp-20270101/README.md#de-laccord-à-la-publication-udp) exclut tout prédécesseur encore en attente de fin NET. Même avec un magasin plein, la publication UDP intervient au plus tard au front +337. La réservation interdit une nouvelle admission jusqu’au front +352, sauf fin antérieure du transfert. Sur les canaux libres, la sélection IP, l’en-tête Ethernet et la sélection de trame tiennent dans les quinze fronts disponibles. L’arbitre conserve ensuite son choix. Une sonde de la nouvelle génération ne peut donc pas dépasser cette réponse sous ces hypothèses.
3. [P02](../../p02-retire-20261231/README.md#portée) conserve l’ordre dans le magasin et la file de confirmations, y compris si les fronts s’arrêtent. [Le décodeur NET](../../../../rtl/src/ntp_server32.rs#L42) distingue les retours client et serveur après cette file commune. Une ancienne réponse abandonnée ne produit rien. Un succès précède nécessairement le retour de la nouvelle sonde.
4. La [réacquisition](acquisition.md) a besoin de nouvelles mesures et donc de T1 confirmés. Un retour serveur ancien ne peut rester bloqué derrière ces T1. Si TX ne reprend jamais, cette condition de réacquisition ne se réalise pas.

La [preuve du client](pending/README.md) vérifie que le T1 appartient à la sonde encore en attente, même si deux identifiants sont identiques. La [composition avec le magasin](delayed/order.md) couvre les réponses déjà lancées et, sous les hypothèses indiquées, une pause unique contenant le STEP initial. Les [16 simulations et la preuve du cache](delayed/README.md) distinguent la réception tardive de la consommation effective. La [borne en fronts actifs](active/README.md) généralise ce résultat aux interruptions répétées avant le SFD. Le [servo et la publication du statut](epochs/README.md) excluent une nouvelle sauvegarde synchronisée sans T1 de la nouvelle époque. Les [sauts injectés](bursts/README.md) distinguent cette garantie d’une resynchronisation forcée. **E1 est établi sur ces deux profils.**

## Recul issu de la commande LI

Le [banc MII](generate.py) reprend le démarrage du [calendrier S01](../../s01-calendar-20270101/README.md) près de la frontière et rejoue les quatre requêtes après exactement 25 000 000 fronts RX. La commande effective du top vaut −1 s. Le temps de la seconde intermédiaire est simulé en continu. Le [contrôle](measure.py) compare les deux journaux, les CRC, les dates émises et confirmées, les signatures et le statut.

Dans les [huit réponses par profil](leap.csv), les quatre couples T2 et T3 émis se répètent exactement, à une seconde d’intervalle. T2 et T3 diffèrent dans chaque réponse. Au premier passage, LI=1 et strate 2, quatre sauvegardes. Au second, LI=3 et strate 16, aucune sauvegarde ni consommation. Ce second passage en alarme est distinct de la nouvelle sauvegarde synchronisée imposée dans le test du défaut. **E2 conserve un écart** à la recommandation de régénérer les dates en conflit. Le [complément E2](repeat/README.md) établit la protection des références utilisables et la garde de reprise après une vraie majorité. Le décalage artificiel des deux dates ne change pas la décision du client en alarme. **E2 clos pour la v1.** Le maintien des dates mesurées et du repli classique est acté avec cet écart explicite. Aucune garantie globale d’unicité entre réponses.

## Rejeu local

Depuis la racine, avec deux Verilog privés, un répertoire de travail neuf et les outils S01. Le script de mesure compare les données au CSV publié.

```bash
set -e
R=docs/reports
E=$R/r02-20270101/entrelacement
for profile in compact sfd; do
  top=$COMPACT
  if [ "$profile" = sfd ]; then top=$SFD; fi
  python3 "$R/p02-cache-20261231/prove.py" "$top" "$WORK/$profile/p02"
  for name in consume fence; do
    python3 "$E/prove.py" "$top" "$WORK/$profile/$name" "$name"
  done
done
python3 "$E/results.py" "$COMPACT" "$WORK/compact" "$SFD" "$WORK/sfd"
bash "$E/continuous.sh" "$COMPACT" "$SFD" "$WORK/li"
```
