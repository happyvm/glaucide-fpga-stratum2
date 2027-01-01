# ND6 · Conservation des résultats dans le client NTP

**1er janvier 2027, candidat `b`.** Les deux variantes du client passent chacune [20 assertions](check.svh) par induction temporelle, profondeur configurée à 3. Le [relevé](results.txt) donne les SHA-256 des modules extraits et des modules instrumentés. La sortie de diagnostic `debug_client_rejects` du profil SFD justifie deux exécutions séparées. La preuve porte sur `arty_top_core_client` entier avant synthèse, sans remplacement de logique, sans hypothèse sur les entrées et sans les assertions intégrées du générateur. Le comparatif des fronts successifs exclut la transition de reset.

## Ce qui est établi

- Une commande acceptée enregistre le masque des associations IPv6 partageant le prochain saut présenté en sortie. Il contient l’émetteur. Une résolution active ou le délai `nd_settle` non nul empêchent toute nouvelle commande. Un retour non nul libère le groupe actif et charge le délai à 3, puis 1 et 0 aux deux fronts suivants.
- Les intentions inscrites dans `nd_waiters` et celles déjà en échec sont disjointes. Un défaut de cache IPv6 accepté au front de retour entre dans le calcul du résultat. Un succès du cache, un retrait, une désactivation, une réaction RATE pour le serveur concerné ou un changement d’époque retirent les bits correspondants au même front.
- Un retour d’échec donne exactement une impulsion `nd_unreachable` pour chaque bit encore en attente dans le groupe actif, hors retour périmé. Le front suivant conserve dans `nd_failed` les erreurs encore dues, jusqu’au retrait ou à l’annulation de chaque bit. Un succès du producteur, un STEP simultané ou le retour différé du groupe marqué périmé ne donnent aucune impulsion.
- Lorsqu’une consultation prise en compte retrouve un verdict, une réponse positive du cache ne l’efface pas prématurément. Le client abandonne cette intention, efface le bit de sondage en attente et réancre son calendrier au tick courant. La transition prévue est `S_MISS` si l’association avait déjà émis, `S_SCAN` à froid.

## Témoins et limites

Le [guide de couverture](guide.svh) relie deux associations IPv6 à une même passerelle, avec démarrage réel du client compact. Les consultations sont servies par des défauts de cache disponibles immédiatement. Le calendrier avance artificiellement de 16 ticks au cycle 30. Le cycle 48 introduit selon le cas un STEP ou la désactivation du second pair. Le résultat est fourni au cycle 54. Les neuf témoins couvrent le groupe partagé, l’impulsion double, son maintien puis le retrait de la seconde erreur à froid, l’ancien groupe périmé et sa libération, l’erreur limitée au seul pair actif et le succès commun. Les numéros de pas de SBY incluent l’échantillonnage des propriétés.

La preuve raisonne à partir des événements internes de consultation, de retrait et de régulation, ainsi que des prochains sauts calculés par le client. Elle ne démontre ni leur cause réseau ni le routage lui-même. L’inscription commence à la consultation infructueuse acceptée. Une intention seulement programmée ne figure pas encore dans ce masque. Le retour périmé libère aussi les inscriptions récentes du même groupe sans leur attribuer d’échec. La progression jusqu’à une nouvelle consultation, la livraison finale de `PollMiss`, l’équité et les délais physiques restent hors de cette preuve. La validité du code de retour du producteur est étudiée [séparément](../formal/). Les témoins utilisent des adresses de documentation et ne décrivent pas la configuration IPv4 de la carte.

## Rejeu

Définir `ND` comme le répertoire privé du candidat comportant les deux profils. Le [pilote commun](../../p02-top-20261231/check.py) vérifie les statuts SBY, l’absence d’hypothèses et le nombre de propriétés. Le relevé utilise SBY 0.72, Yosys 0.66 et Z3 4.13.3 dans le PATH, avec `smtio` accessible à Python. Pour les témoins seulement, Yosys convertit les petites mémoires en registres avec `memory_map` avant la résolution SMT.

```sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
F=docs/reports/r02-nd6-20270101/client
WORK=$(mktemp -d out/nd-client.XXXXXXXX)
python3 "$F/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$WORK" > "$WORK/results.txt"
diff -u "$F/results.txt" "$WORK/results.txt"
```
