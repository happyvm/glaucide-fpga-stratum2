# T02 · Pointeur de commit et retour Gray de la file TX

30 décembre 2026 · [Reprise du service](../README.md) · [Stockage TX](../../../../rtl/src/tx_words32.rs)

**Onze assertions passent sans borne par ABC PDR sur le magasin TX généré.** Le [pilote](prove.py) extrait `arty_top_core_tx_path_store` du profil scindé et ajoute un [moniteur](monitor.svh). Les deux horloges évoluent librement dans le [banc multihorloge](commit.sby). La preuve commence avec les valeurs initiales déclarées, en supposant `rst` et `rst_tx` inactifs pendant tout l’intervalle. La [preuve du reset](../formal/README.md) et les simulations MII étudient la reprise séparément.

## Contrat vérifié

- La source peut offrir une nouvelle valeur lorsque l’aller et le retour sont terminés et que le pointeur a changé. Le moniteur mémorise les onze bits du pointeur publié et un bit de parité d’émission.
- Une seule transition au plus peut se trouver entre deux bascules consécutives du trajet `hreq → hq1 → hq2 → hq3 → ha1 → ha2`, sur l’ensemble des cinq intervalles. La valeur offerte `cx` reste celle qui a été mémorisée à l’émission. La réception est unique et recopie exactement ces onze bits dans `cpt`. La prochaine émission attend le retour de l’acquittement.
- À chaque front TX, le pointeur de lecture binaire progresse d’un si `snd` était actif, modulo 2 048. La sortie Gray associée est exacte et ne change que d’un bit par lecture à la source. Une horloge de destination plus lente peut sauter des valeurs.

Le script Yosys rend `cptr` et `snd` arbitraires. Le premier peut donc changer pendant une offre en cours. Les assertions internes liées aux trames et aux niveaux réels de remplissage sont désactivées pour cette abstraction. Aucun registre de la boucle de transfert n’est coupé. La preuve autorise le regroupement de plusieurs commits en une seule publication. Elle n’établit ni la livraison dans un délai borné si une horloge s’arrête, ni la validité des données RAM, ni la tenue physique de `cx` au front de capture. L’identité de la trame confirmée par le SFD reste une obligation distincte de X02.

## Contrôles de sensibilité

Les deux témoins Z3 sont atteints aux pas globaux 1 et 19. Le premier montre `cx = 2047` pendant que la source a déjà changé. Le second exige deux publications terminées avec une valeur non nulle et les deux parités revenues à zéro.

| Modification temporaire | Première violation au pas global |
|---|---:|
| Remplacer le test d’offre par la seule différence des pointeurs | 3 |
| Lire directement `cptr` au lieu de la copie stable `cx` | 6 |
| Publier le pointeur de lecture binaire au lieu du Gray | 3 |

Le rejeu vérifie un verdict `PASS` pour la preuve et les témoins, puis un verdict `FAIL` explicite pour chaque copie modifiée. Une erreur de compilation ou un délai dépassé ne valide pas ce contrôle.

```sh
python3 docs/reports/cdc-20261230/commit/prove.py out/reset-arm-20261230/rtl/arty_top.v --mutations
```
