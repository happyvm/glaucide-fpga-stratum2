# C02 et N02 — Contrôle du vieillissement ARP et NDP

30 décembre 2026 · [Rejeu MII et commandes](../README.md) · [Moniteur](cache.vh) · [Pilote](prove.py)

## Résultats

Sur les unités isolées de `formal_gen` à 100 MHz, Z3 établit par induction les 45 assertions du bloc ARP à profondeur 20 et les 17 assertions NDP à profondeur six. La seule hypothèse ARP impose que le marqueur d’erreur d’un mot de charge utile valide accompagne le dernier mot. Le bloc NDP n’utilise aucune hypothèse de ce type.

Sur les modules scindés à 50 MHz, les [six contrôles SAT](results.txt) passent et les 17 témoins locaux sont atteints. Les modules avec table de clés serveur et sans table donnent exactement les mêmes empreintes et résultats. Le [pilote de mutation](mutations.py) produit [six contre-exemples](mutations.txt) sur des copies temporaires, trois par famille. Les vérifications détectent un incrément double sur la ligne 0, une ligne 1 périmée visible et la perte d’une écriture de renouvellement sur le top de la ligne 2. La deuxième mutation supprime aussi la demande de résolution ARP. Chaque échec doit être confirmé par le solveur dans l’état local recherché. Une erreur de syntaxe ou un dépassement de délai fait échouer le banc.

## Méthode

Le pilote extrait `arty_top_core_arp` et `arty_top_core_nbr`. Il ajoute
`cache.vh` comme observateur dans chaque copie, sans modifier la logique
du module. Il exige les déclarations de `age_div` sur 27 bits, des quatre
`age0` à `age3` sur huit bits et du fil `age_tick`. Le reste des noms
correspond au lot F02. Si l'émetteur change, vérifier explicitement les
points d'observation et les largeurs. Les anciens noms Rust `fl` et
`wait` se lisent `flush` et `wait_rw` dans le Verilog ARP.

## Propriétés contrôlées

1. Vérifier les valeurs d'initialisation du RTL. Supprimer ensuite ces
   contraintes pour interroger des états initiaux quelconques.
2. Sur un état libre, vérifier les ports des deux familles. La réponse
   utilise les registres avant le front, y compris si un top d'âge, un
   `flush` ou un apprentissage NDP survient ce même front. Une entrée
   dont l'âge atteint 128 devient invisible au lookup. Une absence donne
   la paire `found=0, mac=0`. La comparaison servant à l'apprentissage
   continue de trouver une entrée périmée pour la renouveler sur place.
   En ARP, la même péremption supprime l'inhibition des résolutions.
3. Sur deux états successifs, vérifier les écritures, l'invalidation
   des quatre lignes, le pointeur circulaire, la mise en attente d'une
   demande ARP et les compteurs. Le pas est libre, sauf pour la preuve
   inductive des compteurs dont la prémisse est leur plage légale.
   La date d'écriture est le front de modification effective de banque.
   ARP diffère son écriture d'un cycle via `learn_w`, bloque lookup et
   résolution lors du commit, et conserve la règle historique de `rr`
   même pendant un `flush`. NDP écrit dès la réception et remet `rr` à
   zéro au `flush`. Le reset `rst_net` efface les compteurs et les bits
   de validité. Pour les deux familles, un `flush` invalide toutes les
   lignes même avec un apprentissage simultané.

L'état légal est `age_div ∈ [0, 49 999 999]` et chaque âge dans
`[0, 128]`. Un pas légal doit donner un autre état légal. La base est
l'initialisation à zéro et la remise à zéro après `rst_net`. Le diviseur
avance de un à chaque front, même en cas de `flush` ou d'écriture. Il
revient à zéro quand sa valeur avant le front est 49 999 999. Seul ce
dernier cas produit un top. Chaque banque, occupée ou non, avance de un
par top et s'arrête à 128, sauf en cas de reset, de `flush` ou d'écriture
de cette banque. Ces trois causes remettent son âge à zéro et gagnent sur
le top.

La borne entre une écriture
et l'expiration sans reset, nouvelle écriture ni `flush` découle de
l'arithmétique. Avec `D = 50 000 000` et `a` le diviseur immédiatement
après l'écriture, la première impulsion est dans `D − a` fronts et
la 128e dans `128D − a`. La plage est **6 350 000 001 à 6 400 000 000
fronts**, soit 127,00000002 à 128 s pour une horloge réseau continue
de 50 MHz. Une lecture sur ce dernier front voit encore l'ancienne
entrée, la suivante observe sa péremption. Le délai jusqu'à la reprise
NTP dépend ensuite des sondages et de la disponibilité de la passerelle.

## Témoins locaux

Le mode de référence exige un lookup pendant un `flush` et un
remplacement, y compris la différence de comportement pendant
l'écriture ARP ou NDP. Le mode candidat exige aussi les cas suivants.

- `expire` vérifie le dernier hit avant passage de 127 à 128, puis le défaut.
- `hold` maintient l'âge saturé malgré une nouvelle impulsion.
- `renew` vérifie la priorité de l'écriture sur l'impulsion d'âge et
  la visibilité de la nouvelle MAC dès la lecture suivante.
- `learn` réapprend l'entrée 0 périmée tandis que `rr` vaut 2.
- `stall` observe la péremption pendant que le consommateur bloque la lecture.
- `idle` observe deux banques d'âges différents sans lookup ni apprentissage.
- `resolve` en ARP vérifie le lancement d'une résolution fraîche sur l'entrée expirée.

Ces témoins n'imposent pas de reconstruire les états depuis le reset.
Ces contrôles se limitent aux caches et aux signaux des requêtes ARP.
Ils ne qualifient ni la réception ICMPv6 avant NDP, ni la validation de
bout en bout d'une réponse ARP, ni la reprise des quatre associations.
