# X1 · Longueur des requêtes en clair du serveur mixte

Le 1er janvier 2027, les deux serveurs D1, compact et diagnostic SFD, appliquent la même règle en IPv4 et en IPv6. **Le dernier transfert mène directement à l’état d’attente en clair si et seulement si la requête compte douze mots complets sans erreur, soit 48 octets.** L’état `WAIT` précède la décision de répondre. Un en-tête invalide ou les règles d’admission peuvent encore empêcher la réponse.

## Portée de la preuve

Le [moniteur](format.svh) compte les transferts `valid && ready` sur les ports du serveur depuis la prise des métadonnées. Le compteur distingue douze mots de tout dépassement. Il vérifie la famille IP sélectionnée, les quatre octets valides de chaque mot, le signal d’erreur et le dernier transfert. Il contrôle ensuite le choix du chemin et la longueur annoncée par les métadonnées de toute réponse en clair à la sortie du serveur.

Les [12 assertions](results.txt) passent par induction sur chacun des deux modules Verilog générés avec SBY et Z3, profondeur 3. Le [banc](prove.py) conserve les valeurs initiales des registres et la remise à zéro du serveur. Il retire les initialisations des mémoires et désactive les propriétés préexistantes. L’induction laisse les entrées libres, y compris les pauses, les masques d’octets, la longueur annoncée et les remises à zéro. Un décalage artificiel du test du dernier mot dans chaque copie privée fait échouer la propriété de format.

**Limites.** La longueur de 48 octets est celle des données effectivement transférées. La cohérence entre la longueur annoncée par UDP et les données remises appartient à l’étage précédent. La preuve porte sur la réception et la sortie du serveur NTP. Elle ne démontre ni l’émission sur le fil ni la validité d’un message signé.

## Témoins et rejeu

Les [huit exemples Icarus](example.sv) présentent des requêtes NTPv4 en mode client, avec une longueur annoncée conforme aux transferts. Sur chaque serveur et chaque famille IP, 48 octets mènent à `WAIT`. L’ajout d’un champ `0x2005` de 28 octets mène à `IDLE`. Cette seconde observation concerne cet exemple précis. La propriété générale exclut le chemin clair pour toute requête étendue. Le rejeu utilise Icarus pour ces exemples car la recherche automatique des témoins longs par SBY a dépassé les 180 secondes sans guidage de l’état du récepteur. L’induction est indépendante de ces témoins.

Le [contrôle SAT sur deux transitions](../../../store-20261231/extensions.py) retrouve aussi les [trois résultats de référence et les treize contrôles négatifs](../../extensions.txt) du client, du serveur mixte et du serveur sans clés. Il vérifie notamment les bornes, l’alignement et la frontière des champs.

Depuis la racine, avec Yosys, SBY, Z3 et Icarus dans le chemin de recherche, fournir les deux Verilog privés [identifiés pour D1](../../discipline/integration/confirmation/floor39/inputs.sha256) et le top sans clés. Le script crée un répertoire privé sous `TMPDIR` ou `out` et compare les deux sorties aux résultats archivés.

```bash
bash docs/reports/r02-20270101/extensions/format/replay.sh "$COMPACT" "$SFD" "$PLAIN"
```
