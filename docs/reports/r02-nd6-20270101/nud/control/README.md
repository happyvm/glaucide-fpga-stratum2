# R02 · Propriétaire de la sollicitation et cadence

Le [pilote](prove.py) extrait le générateur ICMPv6 et les deux clients des Verilog France. Le modèle d’amont IPv6 désactive DAD. Les adresses locales du générateur restent fixes, les demandes, les files et le retour SFD sont libres. Les [résultats](results.txt) séparent les modèles et leurs empreintes. L’induction ne contient aucune directive `assume`.

| Modèle | Assertions | Profondeur | Périmètre |
|---|---:|---:|---|
| ICMPv6 avec concurrence | 42 | 3 | Choix de la demande, contenu unicast, propriété du SFD, garde entre modes |
| ICMPv6 sans demande NUD | 107 | 3 | Régression de la résolution multicast et des actualisations |
| Client par profil | 29 | 3 | Rôle du prochain saut, remise à UDP, intentions en attente |
| Garde du client par profil | 13 | 3 | Résolutions indépendantes d’un même voisin |
| Client, canal de commande et ICMPv6 par profil | 35 | 2 | Résolution multicast avec sondes NUD concurrentes |

## Ordonnancement

Le [moniteur mixte](probes.svh) observe indépendamment le dernier mot accepté de chaque sollicitation et les trois étages de détection du retour. Il reconstruit deux indicateurs exclusifs. Seul un retour attribué à une sonde unicast produit le bit 1 de `nud_status`. Le bit 0 désigne une nouvelle prise en charge et le bit 2 indique une frontière de réception. Le [cache](../formal/README.md) reçoit cet échantillon un cycle plus tard.

Après un départ confirmé, une nouvelle sonde unicast attend au moins 2²⁶ fronts à 50 MHz. Après une sonde unicast, cette même garde s’applique aussi à la résolution multicast. Elle reste en place si une annonce a déjà actualisé la MAC pendant l’attente du SFD. Deux résolutions multicast indépendantes restent soumises à la [garde par prochain saut](../../guard/formal/README.md). Lorsque les deux types de commande persistent, le dernier servi cède la prochaine prise à l’autre dès que la garde le permet. Une résolution déjà acceptée va à son terme.

## Portée

Le [contrôle multicast](producer.svh) reprend les assertions de résolution et d’actualisation avec `nud_valid=0`. Dans le modèle relié, les offres NUD sont libres. Les [invariants de propriété](ownership.svh) distinguent une réservation unicast de l’engagement envers le client. Les cinq témoins et les quatre contrôles négatifs de la garde utilisent les traces multicast d’origine. Une ligne `FAIL expected` concerne la copie volontairement modifiée.

Le modèle local ne promet aucun délai de retour du SFD et ne vérifie pas la propagation physique. Le [banc MII](../mii/README.md) vérifie séparément les octets, les sommes de contrôle, le retour au bon propriétaire et les temps de départ. Le [contrôle DAD](dad.txt) porte sur les trois profils à quatre amonts IPv4 et vérifie aussi l’inactivité de NUD dans ce mode.
