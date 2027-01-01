# R02 · Du marqueur NS au délai de réponse IPv6

Le 1er janvier 2027, deux preuves locales sur le Verilog avant synthèse établissent **112 assertions par induction à profondeur 3**. Les profils compact et diagnostic SFD partagent les mêmes deux modèles après vérification des raccordements. Les 28 témoins sont atteints et les 10 modifications fautives détectées.

| Domaine | Assertions | Témoins | Contrôles négatifs |
| --- | ---: | ---: | ---: |
| [Magasin SYS](store.txt) | 22 | 4 | 4 |
| [Producteur NET](results.txt) | 90 | 24 | 6 |

## Quelle trame a démarré ?

Le [pilote du magasin](store.py) vérifie le câblage du signal qui lance le quartet `D` du délimiteur `D5`, le basculement de `t_sfd` dans le magasin TX, les deux paires de registres `ASYNC_REG` et le retour `nd_sfd` vers ICMPv6. Sur le profil diagnostic, le pilote retire de sa copie l'instance d'observation SFD et ses deux sorties, puis compare le magasin octet pour octet au profil compact.

Le [moniteur SYS](store.svh) suit les octets acceptés depuis le début de la trame Ethernet. Dans le format émis par ce top, une sollicitation occupe 90 octets avec FCS. Les champs vérifiés sont EtherType `86dd`, longueur IPv6 32, protocole 58, limite de sauts 255, type 135 et code 0. Le contrôle identifie le format de sortie connu. Il ne valide ni le contenu de la cible ni le FCS.

Un indice symbolique représente chacune des 64 cases de la file. Le moniteur reconstruit sa position et la valeur attendue à partir des transferts et des retraits. Il vérifie la mémorisation au commit et l'utilisation de la case de tête sur les deux sens du changement de niveau TX après synchronisation. Une trame abandonnée ne publie rien. Un SFD de tête non marqué laisse `nd_sfd` inchangé. Le [témoin guidé](mark.svh) enchaîne une annonce puis une sollicitation du même format, bloque le dernier mot de la sollicitation deux cycles et confirme les deux départs dans l'ordre.

La preuve autorise toute suite de blocages, de niveaux TX échantillonnés et de retraits. La mémoire des marqueurs démarre avec un contenu arbitraire. L'alignement de la file est établi tant qu'aucun retrait à vide n'a eu lieu depuis le reset. La validité physique des événements fournis par le MAC reste un contrat d'entrée.

## Quand commence le délai ?

Le [pilote NET](prove.py) lie les adresses locales du top au producteur. Le [moniteur](check.svh) reconnaît les huit mots de chaque sollicitation, vérifie la cible et suit une commande à la fois.

- Le dernier transfert met la NS en attente de confirmation. Jusqu'au retour synchronisé, le compteur reste à zéro, aucune tentative supplémentaire n'est comptée et toute nouvelle commande attend.
- Si la cible est encore en attente, le retour incrémente le nombre de départs et initialise le délai à zéro. L'échéance survient **2²⁶ fronts NET après la confirmation**, soit **1,342177280 s** à 50 MHz continus. Le compteur sature pendant une réception. Au repos, les deux premières échéances relancent la même cible et la troisième signale l'échec.
- Une annonce acceptée garde la priorité à la confirmation et à l'échéance. Si elle arrive avant le retour, le succès efface les compteurs. Le départ restant à confirmer interdit la commande suivante jusqu'à consommation du retour tardif.
- Les adresses locales sont refusées avant la première sollicitation.

L'induction utilise le compteur réel et laisse les entrées libres hors configuration statique. Les [scénarios guidés](guide.svh) couvrent douze témoins sur le compteur réel, dont l'annonce anticipée suivie d'une cible différente et l'annonce simultanée à la confirmation. Douze autres témoins utilisent un comparateur réduit à 9 dans la copie privée. Ils atteignent les trois tentatives, les blocages plus longs que l'intervalle réduit, la reprise après échec et les annonces à l'échéance.

## Contrôles et portée

Les échecs attendus dans les relevés proviennent exclusivement de copies privées modifiées. Dans SYS, les contrôles changent le type reconnu, décalent l'écriture d'une case, acceptent tout SFD ou attendent le retrait. Dans NET, ils terminent une sollicitation bloquée, démarrent le délai trop tôt, ignorent le front descendant, acceptent une nouvelle cible trop tôt, abandonnent après deux essais ou retirent la priorité à la dernière annonce.

Les preuves portent sur deux domaines séparés, sans directive `assume`. Elles ne modélisent ni la métastabilité ni les délais physiques. Elles ne garantissent pas la livraison de chaque retour à travers tout le top. Sans retour ni reset, une NS transférée reste en vol sans limite de temps. La [simulation du top](../README.md) mesure séparément les départs au MII.

## Rejeu

Depuis la racine, `ND` désigne le répertoire privé des deux profils générés. Les relevés emploient SBY 0.72, Yosys 0.66 et Z3 4.13.3, avec `smtio` accessible à Python. Le [pilote commun](../../../p02-top-20261231/check.py) contrôle les statuts, le décompte des assertions et l'emplacement des échecs attendus.

```sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
F=docs/reports/r02-nd6-20270101/confirmed/formal
WORK=$(mktemp -d out/nd-proof.XXXXXXXX)
python3 "$F/store.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$WORK/sys" > "$WORK/store.txt"
python3 "$F/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$WORK/net" > "$WORK/results.txt"
diff -u "$F/store.txt" "$WORK/store.txt"
diff -u "$F/results.txt" "$WORK/results.txt"
```
