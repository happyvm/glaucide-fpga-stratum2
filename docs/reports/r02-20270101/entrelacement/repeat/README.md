# R02 E2 · Seconde répétée et références du mode entrelacé

**1er janvier 2027, profils France compact et SFD.** Le serveur peut émettre deux fois les mêmes dates pendant une seconde intercalaire positive. Une réponse ordinaire ne peut pas réactiver une ancienne paire en répétant son T2 ou en le recopiant dans T3 sous les conditions ci-dessous. Le client du dépôt écarte la réponse en alarme et reprend au sondage suivant. Avancer les deux dates d’une unité NTP ne change pas cette réaction.

## Quel est le risque ?

La [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) traite trois questions dans les [fiches NTP 76 à 80](../../registre.md#rfc-9769).

| Condition | Résultat pour la v1 |
|---|---|
| T2 et T3 distincts dans une même réponse | Obligatoire, vérifié par [P02](../../../p02-cache-20261231/README.md). |
| Origine d’une réponse entrelacée et consommation unique de la paire | [E1](../active/README.md) couvre les deux voies du cache et l’ordre des confirmations. |
| Comparaison de T2 et T3 aux T2 déjà sauvegardés, puis régénération en cas de conflit | Recommandation du §2, lignes 226 à 230 de l’édition du dépôt. La v1 invalide les anciennes références. Elle ne régénère pas systématiquement les dates. La fiche reste classée **écart**. |

Le risque visé est qu’une requête ultérieure désigne la mauvaise réponse. Un T3 identique à un autre T3 ne suffit pas à caractériser ce risque. Le §2 prévoit qu’une réponse classique puis une entrelacée puissent avoir le même T3. C’est pourquoi un client compatible compare les deux dates pour identifier un doublon.

## Quand les dates se répètent

Le [banc MII](../README.md#recul-issu-de-la-commande-li) fournit quatre paires IPv4 et IPv6, en clair et signées. Au second passage, les huit réponses des deux profils ont LI=3 et strate 16. Aucune ne crée ni ne consomme de paire. Les [dates de référence](../leap.csv) ont été revérifiées avec le [lecteur](../measure.py) sur trois jeux de journaux locaux archivés. Le banc précharge le statut synchronisé avant la frontière.

La [preuve de reprise après LI](relock/README.md) part du démarrage normal et d’une vraie majorité avant la commande. À quatre amonts, les majorités avant et après le saut ont au moins deux cases communes. Une case ayant fourni une mesure doit attendre au moins 128 graduations de 1/64 s à sa reprise. En comptant la fraction initiale inconnue et la vitesse maximale, **1,98338318 s** au moins séparent la nouvelle époque observée dans NET d’une nouvelle sélection exploitable. Le temps répété dure au plus **1,00050026 s**. Les réponses horaires décidées pendant cette seconde restent en alarme.

Le [minimum de 484,13281 ms](../epochs/README.md) reste valable au STEP initial. La borne renforcée après LI dépend d’un quorum antérieur. Elle ne s’applique ni au préchargement du banc MII ni à un statut imposé de l’extérieur. Une requête dont le SFD RX survient pendant la seconde répétée peut attendre avant la décision. Le verdict sur LI et la strate concerne **le moment de la décision**. La protection des références ci-dessous ne dépend pas de cet instant.

## Référence déjà sauvegardée

### T2 et T3 classique

Le [moniteur](live.svh) prolonge la [barrière temporelle](../fence.svh) du serveur généré. Il choisit une valeur arbitraire de T2. Dès qu’elle a été inscrite, il la considère comme potentiellement utilisable jusqu’au prochain franchissement de la barrière, même si sa case a été remplacée ou consommée. Il couvre donc les deux voies et toutes les adresses. Les [24 assertions par profil](live.txt), propriétés de la barrière comprises, passent par induction de profondeur 4 avec les abstractions de P02.

- Lors d’un saut ou d’une décision horaire dont le T2 n’est pas strictement supérieur au dernier T2 sauvegardé, la barrière monte au maximum sauvegardé. Une décision en recul ne peut pas consommer une paire. À la publication, toute référence antérieure de cette valeur est déjà inutilisable. Une requête qui la présente reçoit au mieux une réponse classique.
- Tant que la référence n’est pas barrée, le T2 de la nouvelle réponse dépasse le dernier T2 sauvegardé. Le T3 classique calculé au transfert des octets 40 à 43 est strictement après ce T2 dans l’ordre modulaire. Le [remplacement près du retour à zéro](../../../../../rtl/src/ntp_server32.rs#L723) conserve cette propriété.
- Les dates sauvegardées sont dans une demi-ère NTP commune, avec origine symbolique, y compris au passage de 2036. Pour conclure sur l’égalité avec le T3 classique, le moniteur vérifie aussi que le T2 courant appartient à cette demi-ère dans l’antécédent de l’assertion. Il ne suppose pas que le prédicteur soit monotone ou exact.

Les [48 scénarios Rust du serveur](server/repeat.rs) visent l’une ou l’autre des deux références d’une même case. Ils placent sa valeur dans le T2 ou le T3 classique d’une réponse, en IPv4 et IPv6, loin de zéro et au passage d’ère. Les trois régimes sont un recul sans changement d’étiquette, un saut avec statut synchronisé forcé et un saut avec alarme. Le banc injecte ces dates à l’interface du serveur, avec prédiction et confirmations synthétiques. Dans les [48 cas](server/results.csv), la référence ancienne échoue à la demande suivante, qui sauve une nouvelle paire. La demande d’après l’utilise correctement. Huit contrôles indépendants confirment qu’en l’absence de recul les deux voies sont utilisables.

### T3 entrelacé confirmé

Le T3 entrelacé provient d’une confirmation de départ. Le [contrôle de câblage](grid.py) vérifie que RX et TX lisent les mêmes 64 bits de temps issus de SYS. Le chemin RX soustrait 494 unités NTP et remplace localement zéro par un. Le chemin TX soustrait 86 unités. L’égalité entre un T2 et un T3 confirmé exigerait donc une différence brute RX moins TX de **408 unités**, ou **407** lorsque RX a corrigé zéro.

| Écart entre lectures SYS dans une même époque | Différence brute en unités de 2⁻³² s |
|---|---:|
| Même front | 0 |
| RX après TX de 1 à 9 fronts | 387 au plus |
| RX après TX d’au moins 10 fronts | 429 au moins |
| RX avant TX | Différence négative représentée modulo 2⁶⁴, dans la demi-ère considérée |

Pour neuf fronts, on arrondit vers le haut neuf fois l’incrément maximal cumulé. Pour dix fronts, on arrondit vers le bas dix fois l’incrément minimal cumulé. Ces bornes restent valables si la correction de fréquence varie à chaque front. Elles incluent la troncature des 32 bits de fraction inférieurs et le passage d’ère. La [vérification arithmétique](grid.sv) admet tous les écarts hors de l’intervalle 388 à 428. Les [résultats](grid.txt) donnent quatre assertions sur l’accumulateur, deux sur les dates, six témoins et un contrôle négatif. Remplacer la correction TX de 86 par 107 rend l’égalité possible dans le modèle.

Cette séparation suppose des captures dans une même époque. Après un saut, [la barrière](../delayed/README.md) rend les anciennes références inutilisables. Pour une ancienne trame encore en attente au saut, [l’ordre des confirmations](../active/README.md) empêche que le T3 de cette trame confirme une nouvelle paire. L’argument de discrétisation ne s’applique pas à une prédiction classique, à deux époques différentes ou à d’autres fréquences et corrections sans nouveau calcul.

## Effet sur le client et la précision

Dans les [72 cas du client Rust](client/README.md), les huit réponses à dates répétées en LI=3 et strate 16 entraînent chacune une perte de sondage, aucune mesure et une reprise au sondage suivant. Les huit contrôles qui avancent les deux dates d’une unité donnent exactement le même verdict. Dans les essais avec statut synchronisé, le doublet inchangé est ignoré. Une variation d’une unité de T3 peut suffire à en faire une mesure acceptée. Une variation de T2 seul suffit avec l’option d’entrelacement active.

En mode classique, avancer les deux dates d’une unité laisse T3 − T2 inchangé. Si la mesure était acceptée, le décalage calculé avancerait de 2⁻³² s, soit **0,233 ns** environ. Le banc de réception utilise les dates du serveur avec une origine adaptée au sondage courant. Il ne représente pas les logiciels clients tiers. En mode entrelacé, T3 décrit la transmission précédente et doit rester rattaché à cette réponse.

**Décision du 1er janvier 2027 · E2 clos pour la v1.** Le profil conserve les dates mesurées, l’alarme et le repli classique. L’écart à la recommandation de régénération est accepté. La garantie porte sur les T2 antérieurs encore utilisables au moment considéré. L’unicité globale de tous les champs sur le fil, les comparaisons avec des dates futures et les notifications KoD sont hors de ce résultat. Les dates de KoD sont [traitées séparément](../../kod/README.md).

## Rejeu hors carte

Depuis la racine, avec les deux Verilog privés du [profil France](../../../r02-nd6-20270101/floor39/README.md), les outils S01 et les dépendances Rust locales. Les deux bancs Rust ajoutent chacun un test à une copie temporaire de l’arborescence. Le [rapport de reprise](relock/README.md) contient son propre rejeu.

```bash
set -eu
umask 077
D=docs/reports/r02-20270101/entrelacement/repeat
W=$(mktemp -d "$PWD/out/e2.XXXXXXXX")
export TMPDIR="$W"
for name in live grid; do
    driver=prove
    if [ "$name" = grid ]; then driver=grid; fi
    python3 -B "$D/$driver.py" "$COMPACT" "$SFD" "$W/$name" >"$W/$name.txt"
    diff -u "$D/$name.txt" "$W/$name.txt"
done
bash "$D/server/run.sh"
bash "$D/client/run.sh"
```
