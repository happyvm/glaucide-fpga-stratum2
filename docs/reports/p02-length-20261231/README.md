# P02 · Des charges NTP aux datagrammes UDP

**Résultat du 31 décembre 2026.** Sur les quatre profils scindés étudiés, une réponse de 48 ou 68 octets fournit respectivement 12 ou 17 mots de 32 bits. Les sondes configurées dans ces tops utilisent IPv4 en clair et fournissent 12 mots. Après ajout des deux mots d’en-tête UDP, les longueurs sont de **56 ou 76 octets**, soit **14 ou 19 mots**. Les ports, la longueur, l’ordre des mots et le marquage de fin sont conservés jusqu’à l’écriture dans les files qui précèdent IP.

Cette conclusion concerne la forme des transferts acceptés. Une attente aval de durée arbitraire conserve la position. Une attente infinie peut empêcher la fin. Un reset NET interrompt le travail en cours et vide les files. Une réponse annulée avant admission ne crée aucun descripteur. Après admission, le signal `tx_guard` du serveur marque le dernier mot en erreur, même après une seule impulsion en cours de blocage. Le retrait effectif de cette trame et les confirmations au MAC restent à composer en [P02](../../feature-roadmap.md#p02--preuves-formelles).

## Périmètre et résultats

Branche `opt/limiter-timing`, base `5af99c3` avec les changements locaux de la [qualification de référence](../slices-20261231/tx-depth/density/qualification/README.md). Les [résultats du pilote](results.txt) identifient le [Verilog SFD fourni à la synthèse](../slices-20261231/selection/input.sha256) et les [profils régénérés](../slices-20261231/tx-depth/density/qualification/profiles.csv). Le placement `floor39` est appliqué après synthèse. Aucun accès à la carte ni nouvelle implémentation Vivado.

| Profil | Propriétés du trajet intégré | Assertions locales UDPv4 + UDPv6 | Simulations |
|---|---:|---:|---:|
| SFD instrumenté | 109/109 | 15 + 15 | 31/31 |
| `rtl` | 109/109 | 15 + 15 | 31/31 |
| `full`, descripteurs sans compactage | 109/109 | 15 + 15 | 31/31 |
| `plain`, serveur en clair | 109/109 | 15 + 15 | 15/15 |

## Preuve par composition

Le [générateur du banc](model.py) contrôle les connexions du top et assemble les instances extraites du Verilog. Les deux producteurs, le routeur, les deux arbitres UDP, les deux émetteurs UDP et les quatorze files partagent le même domaine NET. Les codecs utilisés par le profil restent en place. Le client conserve la configuration des amonts. Les autres entrées externes restent libres, y compris les blocages et les retours du chemin Ethernet.

Le [script SAT](proof.ys) vérifie la conjonction des 109 prédicats à l’initialisation, puis sur une transition à partir de tout état satisfaisant la conjonction, sans initialisation imposée au pas inductif. Il n’ajoute aucune hypothèse de longueur ou d’équité. Les contrôles conditionnels `FORMAL` des unités sont désactivés dans cette copie. La décision d’admission du serveur, certains résultats internes de calcul et les lectures mémoire sont rendus libres pour élargir les comportements explorés. Cette abstraction ne vérifie ni la décision d’accepter une requête ni la valeur calculée de la signature.

| Frontière | Garantie établie | Utilisation |
|---|---|---|
| [Serveur et client](sources.svh) | La longueur annoncée correspond au compteur restant. Le serveur suspend la réponse signée pendant 120 cycles NET après le douzième mot, hors reset. Le treizième mot attend aussi la disponibilité aval. | Ouverture de `rm/rp` et de `cq4/cy4`. Aucune sonde IPv6 ou signée sur les configurations testées. |
| [Sept paires de files](link.svh) | Les observations de métadonnées conservent les deux ports et la longueur. La famille est suivie sur `rm`. Une file de référence compare les 38 bits de chaque mot, données et indicateurs compris. | Le routeur sélectionne `q4/y4` ou `q6/y6`. Chaque arbitre conserve la source sélectionnée vers `uq/uy` jusqu’à la fin. |
| [Collecte UDP](udp.svh) | Chaque mot accepté a `keep=1111`. Le marqueur `last` équivaut à `n + 4 == len`. Seul le dernier mot peut porter une erreur. | Ces garanties établissent le [contrat des descripteurs](../store-20261231/descriptors.py) et les trois hypothèses de forme des émetteurs UDP. |
| [Mémoires UDP](../retry-20261231/udp.svh) | Le [banc local](../retry-20261231/udp.py) rejoué sur les mêmes modules avec leurs mémoires suit un indice arbitraire, l’écriture et la relecture du mot. Les 15 assertions par famille passent par induction et les quatre objectifs de couverture sont atteints. | La preuve intégrée vérifie simultanément le nombre de mots émis, les ports, les longueurs et la propagation de l’erreur à l’entrée de `ut4r/ut4p` ou `ut6r/ut6p`. |

Sur chaque paire, le [compteur](count.svh) est chargé lors du transfert du descripteur. La conservation se vérifie en mots, avec l’égalité suivante.

```text
reste à produire + mots déjà en file
    = reste à consommer + longueur du descripteur en attente
```

La file de données peut contenir le dernier mot d’une charge suivi du premier de la suivante. Les deux emplacements ont donc des contrôles de fin distincts. La vérification des adresses complètes et de l’association jusqu’au MAC demeure séparée. Les propriétés présentes complètent la [conservation des crédits au FCS](../p02-top-20261231/README.md).

## Simulations et contrôles négatifs

Le [banc Icarus](path_tb.sv) utilise les mémoires et calculs du Verilog généré, sans les coupures de la preuve SAT. Le [pilote de simulation](sim.py) reprend les vecteurs synthétiques locaux. Le banc compare les mots issus du producteur à ceux de la sortie UDP et contrôle les ports et les deux indications de longueur. Il rend l’interface de descripteur IP disponible un cycle sur neuf et celle des données un cycle sur quatre. Les signaux de fin des trames concurrentes sont pilotés par le banc.

Les [108 exécutions](simulation.csv) comprennent quatre sondes IPv4, 56 réponses en clair et 48 réponses signées. Dans les scénarios avec reset, les colonnes de comptage portent sur la trame de reprise. Les cycles de blocage comptés concernent la sortie des données UDP.

| Cas | Situation |
|---|---|
| 0 | Première sonde amont après résolution ARP simulée |
| 1 | Réponse normale |
| 2 | Garde TX active après le onzième mot |
| 3 | Annulation avant ouverture, puis nouvelle requête |
| 4 | Reset après sept mots de réponse |
| 5 | Reset pendant la signature, après 40 cycles de pause |
| 6 | Reset après six mots transmis à IP |
| 7 | Admission concurrente, blocage du routeur et remplissage des deux places de la file serveur |
| 8 | Même blocage avec impulsion de garde TX d’un cycle |

Sur SFD, cinq changements temporaires invalident le pas inductif comme attendu. Ils avancent la fin de réponse ou de sonde, suppriment la marque d’abandon, altèrent un bit de réponse IPv6 ou inversent la priorité de lecture de la FIFO. Un échec du pas inductif indique que la variante ne conserve plus l’invariant. Les bancs locaux UDP rejettent aussi quatre variantes par famille et profil portant sur l’écriture, la lecture, le blocage et l’attente.

## Rejeu

Utiliser Python, les dépendances des bancs du dépôt, Yosys 0.66, SymbiYosys 0.72, Z3 4.13.3 et Icarus Verilog 13.0. Depuis la racine du dépôt, définir `sfd` et `profiles` vers les entrées de la qualification de référence. Le [pilote](check.py) exige des dossiers de sortie neufs. Garder les modèles, images de simulation et traces dans un répertoire privé.

```bash
set -e
umask 077
work=$(mktemp -d)
check=docs/reports/p02-length-20261231/check.py
python3 "$check" "$sfd" "$work/sfd" --controls
for name in rtl full plain; do
    python3 "$check" "$profiles/$name/arty_top.v" "$work/$name"
done
```
