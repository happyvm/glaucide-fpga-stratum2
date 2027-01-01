# E1 · Attribution de la confirmation T1

**Sur les profils France compact et SFD du 1er janvier 2027, une sonde encore en attente conserve son identifiant.** Si sa confirmation revient pendant cette attente, elle ne peut écrire T1 que dans cet emplacement. La présence d’un autre emplacement en attente avec le même identifiant bloque l’écriture de T1. Le résultat ne suppose aucune unicité des valeurs produites.

## Preuve locale

Les [résultats](results.txt) donnent **33 assertions par induction à profondeur 3 pour chaque profil** avec SBY et Z3. Le [pilote](verify.py) extrait le client NET complet du Verilog et vérifie le câblage de ses entrées de confirmation et de progression. Il fixe les douze entrées de configuration des quatre amonts aux valeurs du top, quatre adresses IPv4 distinctes et actives. Les amonts sont en clair. Les autres entrées restent libres, y compris les dates, les impulsions de service, les retours, la disponibilité des sorties et le reset NET.

Le [moniteur](pending.svh) suit un emplacement arbitraire. Il établit les propriétés suivantes entre deux resets.

1. Au transfert des octets 40 à 43, le client enregistre les 64 bits du nonce dans `m_org` et ouvre l’attente. Les deux mots transmis reprennent ses moitiés haute et basse. L’attente couvre aussi la fin de construction du paquet. Aucune nouvelle commande ni écriture du nonce du même emplacement ne peut la devancer.
2. Le [comparateur](../../../../../rtl/src/ntp_client32.rs#L710) retrouve tous les emplacements encore en attente de cet identifiant. Une écriture exige une confirmation présente et une seule correspondance. La case écrite et la valeur de `m_t1` sont contrôlées au front suivant, y compris quand une autre association occupe le séquenceur. La validation d’une réponse exige une ancre active et la date lue dans cette mémoire.
3. En l’absence de cette confirmation unique, seuls l’expiration et le réarmement après changement d’époque peuvent lever l’attente. Ils exigent deux impulsions `tx_period` observées pendant l’attente, sans compter le front d’armement. La [preuve du compteur](../../../retry-20261231/README.md#s01-et-r02--retrait-dune-sonde-sans-confirmation) relie ces impulsions à plus de 524 288 transitions TX observées.

**Limite de composition.** L’implication exige que la sonde d’origine soit encore en attente lors du retour. Le client isolé accepterait un retour externe tardif portant le même identifiant qu’une nouvelle sonde après retrait de l’ancienne. Pour exclure une première attribution incorrecte, il faut joindre [l’ordre des confirmations](../../../p02-retire-20261231/README.md), l’identité [extraite des trames](../../../p02-wire-20261231/README.md#des-mots-au-cookie) et une borne de service jusqu’au retour inférieure au seuil de retrait. Cette preuve locale ne garantit ni la livraison ni une reprise après reset dissocié. La [composition en fronts actifs](../active/README.md) établit la condition de maintien pour les sondes du profil France, y compris avec des arrêts successifs de TX.

## Témoins et rejeu

Le [banc Icarus](guide.svh) observe sur chaque profil une confirmation unique au front NET 37, un doublon ignoré au front 60 et un réarmement après changement d’époque au front 71, en trois scénarios distincts. Il accélère le temps et les impulsions de progression. Deux recherches exploratoires de couverture SMT ont atteint la limite de 180 s. Le temps simulé restait figé après le premier envoi et le second emplacement ne devenait jamais éligible. Le banc avance aussi la fraction de seconde pour le second emplacement. Les trois modifications de contrôle, inversion de l’identifiant enregistré, acceptation d’un doublon et retrait dès la première impulsion, déclenchent chacune une assertion. Les stimuli et mutations sont réservés aux simulations locales.

Le rejeu depuis la racine exige les deux Verilog privés, les [outils du lot](../../README.md#vérifications-et-rejeu) et un répertoire de travail neuf sous `out/`.

```bash
umask 077
D=docs/reports/r02-20270101/entrelacement/pending
W=$(mktemp -d "$PWD/out/e1-pending.XXXXXXXX")
python3 -B "$D/verify.py" "$COMPACT" "$SFD" "$W" > "$W/results.txt"
diff -u "$D/results.txt" "$W/results.txt"
```
