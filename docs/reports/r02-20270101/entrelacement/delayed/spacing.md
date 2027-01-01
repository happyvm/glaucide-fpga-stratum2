# E1 · Confirmation précédente et départ au SFD

**1er janvier 2027, profils France compact et SFD.** À la prise interne du SFD d’une réponse, le domaine NET a déjà reçu toute confirmation T1 antérieure. La conclusion suppose SYS et NET continus à 100 et 50 MHz, des fronts TX espacés d’au moins 40 ns et les transferts numériques du modèle. Une pause TX après ce départ peut retarder la confirmation T3 de la réponse en cours.

## Mesure en fronts actifs

Le [pilote](spacing.py) reprend le [compteur de S01](../../../s01-service-20270101/spacing.svh). Chaque pas représente zéro, un ou deux fronts, avec une activation libre de SYS et de TX. Une acceptation SYS, `f_w && send`, remet `age` à zéro. Un éventuel front TX simultané ne compte pas. La valeur sature à 20. Avant la première acceptation, il n’y a pas de retour antérieur à dater.

À chaque prise `f_r && take_sfd`, deux assertions excluent une acceptation SYS simultanée et imposent `age >= 3` avant le front courant. Deux fronts acquittent le retour précédent et un troisième peut commencer la trame suivante. **Le SFD est donc pris au plus tôt au quatrième front TX strictement suivant.** Les trois intervalles complets entre ces quatre fronts durent au moins 120 ns. Le premier front survient strictement après la remise SYS.

Le [modèle de livraison P02](../../../p02-retire-20261231/delivery.sv) laisse au plus un front SYS puis quatre fronts NET jusqu’à la consommation, soit **10 + 4 × 20 = 90 ns**. Il reste donc plus de 30 ns de marge. Cette comparaison inclut les phases d’horloge libres. Elle porte sur l’événement interne du magasin. [Le MAC](../../../../../rtl/src/mii_tx.rs) peut conserver le créneau du SFD quand une réponse est masquée sur les broches.

## Portée

Les [hypothèses du magasin](../../../store-20261231/feedback.svh) imposent un reset commun avec les deux fronts effectifs lors du reset et l’absence de sous-alimentation du MAC. Le premier mot, la fin de trame, l’annulation et la disponibilité du destinataire restent libres. L’ordre des départs et des retraits relève de [P02](../../../p02-retire-20261231/README.md#comment-les-preuves-se-composent). Dans ce cadre, si le départ précède le changement d’époque, une confirmation T1 antérieure est déjà livrée. Une sonde postérieure ne peut pas faire passer sa confirmation devant le retour de la réponse encore en vol.

Le cas où seule la demande est en file au changement d’époque reste distinct. Ce lemme ne borne ni l’attente avant le SFD, ni le temps réel avant reprise, ni le comportement électrique du PHY. Il n’établit pas à lui seul la [provenance d’un T1 après retrait de son attente](../pending/README.md).

## Résultats et rejeu

Le premier essai sur le magasin SFD isolé ne chargeait pas le module de diagnostic. Le [comparateur P02](../../../p02-mac-20261231/verify.py) vérifie désormais au début de ce rejeu les 16 modules retenus sur les [deux Verilog de référence](../../../r02-nd6-20270101/floor39/inputs.sha256). Ils coïncident après exclusion des ports et de l’instance [d’observation SFD](../../../../../rtl/hdl/arty_debug_sfd.v). Ses deux sorties alimentent le diagnostic seulement. Le pilote prouve une fois le magasin commun sur le compact. Il vérifie séparément l’identité du circuit de livraison extrait des deux profils.

| Modèle | Induction de profondeur 2 | Témoins atteints | Contrôles négatifs rejetés |
|---|---:|---:|---:|
| Magasin avec compteur de fronts | 19 assertions, dont 9 du magasin, 8 de S01 et 2 nouvelles | 7, dont 4 du magasin | 4, dont 3 du magasin |
| De SYS aux entrées NTP | 15 assertions | 3 | 3 |

Le témoin du quatrième front est atteint au pas 26. Exiger un cinquième front échoue sur cette même assertion au pas 26 dans le modèle à entrée SFD libre. Cela vérifie la précision de la borne locale. Une trame Ethernet réelle passe également par le préambule du MAC.

Depuis la racine du dépôt avec SBY 0.72, Yosys 0.66 et Z3 4.13.3, utiliser les deux fichiers privés `arty_top.v` dans l’ordre compact puis SFD.

```bash
umask 077
D=docs/reports/r02-20270101/entrelacement/delayed
W=$(mktemp -d "$PWD/out/e1-spacing.XXXXXXXX")
python3 -B "$D/spacing.py" "$COMPACT" "$SFD" "$W"
```
