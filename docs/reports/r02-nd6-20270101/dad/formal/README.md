# R02 · DAD du serveur et admission unicast sur NET

**50 assertions passent par induction sur le Verilog généré.** Le [pilote](prove.py) vérifie que les trois tops France donnent les mêmes deux modèles locaux. Il contrôle les raccordements du lien, du nombre de sondes et des bits d’affectation. Le [résultat](results.txt) inclut deux contrôles négatifs.

Sur le [RTL avec NUD](../../nud/control/dad.txt), le pilote vérifie une assertion supplémentaire qui exclut le lancement, la génération et le départ en attente d’une sonde unicast pendant le DAD. L’induction conserve les entrées libres du modèle. La recherche d’une contre-épreuve de départ prématuré dépassait 180 s sur la copie altérée. Le banc guide désormais cette seule copie avec le lien actif, TX disponible, RX vide et le retour SFD retenu. La violation apparaît au pas 16.

| Modèle | Assertions | Profondeur | Modification refusée par le banc |
|---|---:|---:|---|
| [Réception IPv6](admission.svh) | 8 | 2 | Autoriser l’adresse de lien indépendamment de son affectation |
| [ICMPv6 et DAD](dad.svh) | 42 | 3 | Décompter dès la mise en file sans attendre le retour SFD |

La réception conditionne le chemin UDP direct, le fragment atomique et l’ICMP unicast à l’affectation de la destination. Elle conserve l’accès ICMP aux groupes multicast. Le moniteur ICMP reconstruit le départ d’une sonde à partir de la requête IP de source nulle, des six mots transférés, puis du changement de `nd_sfd` synchronisé sur NET. Il suit les 67 108 864 fronts sans raccourcir le compteur. Une affectation exige le délai complet, le lien et un retour au repos sans métadonnées entrantes. La globale exige aussi l’affectation de l’adresse de lien.

Le contrôle de conflit commence à l’état de validation ICMPv6. Une NS de source nulle vers le groupe sollicité sans option d’adresse source ou une NA recevable doit viser exactement l’adresse en cours de vérification. Pour une destination multicast, la NA doit avoir S à zéro. Un conflit rend l’adresse indisponible jusqu’au reset. Une NS ne produit une annonce que pour une adresse attribuée. Les [essais sur MII](../mii/README.md) contrôlent séparément le décodage, les sommes et la frontière de fin de délai.

## Portée

Les adresses et la présence de la globale proviennent du module de configuration. Le pilote vérifie que les quatre amonts sont IPv4 et fixe `resolve_valid=0` pour cette preuve locale, avec `DAD_TRANSMITS=1`. La preuve ne remonte pas au producteur de cette commande. Elle laisse libres le lien, les échanges de données et la confirmation. Le [magasin SYS](../store/README.md) et les [files compactées](../metadata/README.md) font l’objet de vérifications distinctes. L’induction établit les conditions nécessaires à l’ouverture du service. Le progrès dépend du lien, du départ effectif et de la disponibilité du traitement ICMP. Elle ne modélise ni la métastabilité ni les paquets encore en amont du bloc ICMP.

Le [rejeu local](../README.md#rejeu-local) utilise SBY, Yosys et Z3. Les modèles et contre-exemples restent dans le répertoire privé du rejeu.
