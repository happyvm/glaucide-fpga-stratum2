# P02 · Réalisabilité des deux contre-exemples dans le top scindé

**Décision du 31 décembre 2026.** Les deux contre-exemples sont exclus pour le profil retenu avec `floor39`. Le FCS ne peut pas retirer une trame à vide. Les quatre amonts IPv4 distincts empêchent la création du groupe RATE en cause. Aucun changement de RTL, de TxHDL ou de placement. Aucun accès à la carte.

Cette conclusion porte sur les connexions et la configuration du Verilog généré. Les deux unités isolées échouent toujours à entrées libres. Le [bilan des 50 unités](../slices-20261231/tx-depth/density/qualification/units.csv) reste à 48 succès. Les [autres critères P02](../../feature-roadmap.md#p02--preuves-formelles) restent ouverts.

## Sources et méthode

Branche `opt/limiter-timing`, base `5af99c3` avec les modifications locales de la [qualification de référence](../slices-20261231/tx-depth/density/qualification/README.md). Les [résultats par entrée](results.txt) donnent le SHA-256 du [Verilog SFD fourni à la synthèse](../slices-20261231/selection/input.sha256) et de chacun des [profils régénérés](../slices-20261231/tx-depth/density/qualification/profiles.csv) `rtl`, `full` et `plain`. Les profils `server` et `native` ne possèdent pas cette composition scindée.

| Contrôle par profil | Résultat |
|---|---|
| Routeur, arbitrage et FCS | 94 assertions prouvées par induction, 8 objectifs atteints |
| Client avec la configuration du top | 26 assertions prouvées par induction, 5 objectifs atteints |
| Simulation Icarus du client | 6 scénarios réussis |
| Défauts injectés dans des copies de travail | 4 sur 4 détectés par les assertions attendues |

Le [pilote](check.py) extrait deux sous-ensembles du circuit NET. Il vérifie le câblage, neutralise les blocs conditionnels `FORMAL` des modules générés dans les copies et ajoute des observateurs indépendants. Yosys vérifie l’absence de cellules d’hypothèse. SymbiYosys et Z3 vérifient la base et le pas d’induction à profondeur 2. Une induction réussie vaut pour toute durée à partir des états initiaux du RTL. Les recherches de témoins et les simulations ont des horizons finis. Une trace dans un sous-ensemble peut inclure des entrées impossibles dans le top complet.

## Routage des réponses

**Rejeu unitaire.** Au pas 1, `track=1`, `pending=0`, aucune admission et `finished=1`. Le compteur sur huit bits produit 255. Yosys confirme les deux [assertions en échec](../../../rtl/src/ntp_reply_route32.rs#L116) aux lignes 75 et 78 du Verilog isolé.

**Origine du signal de fin.** Le [banc intégré](route.py) reprend les [contrôles de câblage](../tx-admission-20261230/credits/run.py) et le [chemin Ethernet](../tx-admission-20261230/tails/run.py). Il relie le routeur aux arbitrages UDP et IP, aux émetteurs, aux files de descripteurs à deux entrées, à l’arbitre Ethernet, au préfixe, à la limitation de longueur et au FCS. Le retour `finished` est produit par le FCS. Les admissions concurrentes et le retour `reserve` proviennent des instances d’origine.

Le banc conserve les poignées de main des descripteurs. Il laisse libres les données décodées en sortie de ces files et les flux de charge aux coupures avant l’arbitre Ethernet. Les pauses aval, les fins de charge et les erreurs peuvent donc varier indépendamment. Cette liberté élargit l’ensemble des comportements étudiés. Elle permet de prouver la sécurité du compteur sans supposer que le producteur envoie la longueur annoncée ou termine un jour sa charge.

Le [moniteur](route.svh) vérifie à chaque front que `pending` est la somme des occupations suivantes.

| Segment | Borne en trames |
|---|---:|
| IPv4, cinq files de deux places et une collecte UDP | 11 |
| IPv6, même organisation | 11 |
| En-têtes Ethernet acceptés en attente du dernier mot à l’entrée du FCS | 4 |
| Terminaison en cours dans le FCS | 1 |
| **Borne totale** | **27** |

Les compteurs auxiliaires suivent les admissions et les retraits à chaque étage. La borne de 27 est une majoration. Une fin implique un crédit antérieur, même quand une nouvelle trame est admise au même front. Le calcul du prochain compteur reste entre 0 et 27. Après un front de reset NET, les occupations et le compteur sont nuls.

Les [témoins](cover-route.svh) couvrent les deux familles et cinq admissions concurrentes au pas 1, le reset avec trames en vol et le blocage aval au pas 2, l’abandon et la fin concomitante à une admission au pas 8, puis la fin normale au pas 20. La preuve ne garantit ni l’intégrité des 12 ou 17 mots NTP, ni leur association avec le bon en-tête, ni la livraison au MAC.

## Temporisation RATE

**Rejeu unitaire.** Le [premier témoin](../slices-20261231/tx-depth/density/qualification/README.md#propriétés-du-routeur-et-du-client) déclenchait une résolution IPv6 au pas 65. Le nouveau témoin déclenche une résolution IPv4 au pas 103 avec `group_w=0b0111`, 65 513 unités écoulées pour 65 536 requises. Yosys confirme la même [assertion collective](../../../rtl/src/ntp_client32.rs#L1411), ligne 918 du Verilog isolé. Le pas et la famille varient. Le regroupement de plusieurs associations est déterminant dans les deux cas.

**Configuration.** Le [client scindé](../../../rtl/src/top_split32.rs#L127) reçoit les valeurs du module `cfg` d’origine. Les quatre amonts sont actifs, en IPv4, avec des adresses distinctes et `poll_log2=6`. Le [moniteur](client.svh) prouve qu’une source correspond à zéro ou une association. À l’application d’un RATE, une seule association est sélectionnée, `shared_set` est nul et les quatre masques collectifs restent nuls. L’antécédent collectif est donc inatteignable. La preuve est à refaire si la configuration autorise les alias ou des amonts différents.

**Décision et transfert.** L’induction laisse libres le temps, l’époque, les réponses et les attentes. Un observateur mémorise le créneau et l’époque au choix de la résolution. Un transfert ARP ou UDP exige cette même décision encore valide. Un changement d’époque annule la demande avant résolution ou avant transfert UDP. Si une réponse ARP est attendue, le client la consomme puis abandonne la demande périmée. L’observateur vérifie aussi la mise à jour de l’exposant individuel jusqu’au plafond de 10. Cette preuve s’arrête à l’acceptation par UDP. Elle ne couvre pas un saut après cette acceptation ni l’instant du SFD.

Une recherche exploratoire des témoins du client à entrées entièrement libres a dépassé 240 s. Pour les [cinq témoins](cover-client.svh) uniquement, le banc fixe un trafic calme, une résolution immédiate et des sorties disponibles, avec époque libre. Résolution et annulation avant résolution apparaissent au pas 23, annulation au retour ARP au pas 24, demande UDP et annulation avant UDP au pas 25. Ces restrictions ne sont pas présentes en induction.

Le [banc Icarus](client_tb.sv) fait avancer le temps à chaque cycle NET. Pour les sauts, il recule d’une seconde et incrémente l’époque. Les deux derniers scénarios confirment l’émission simulée avec le nonce observé, injectent une réponse RATE de 48 octets reprenant le port et l’origine de la sonde, puis accélèrent le temps entre fenêtres d’observation.

| Scénario | Cycles NET | Observation |
|---|---:|---|
| 0 | 36 | Demande normale acceptée, début de charge |
| 1 | 32 | Annulation avant la résolution ARP |
| 2 | 40 | Annulation au retour ARP après trois cycles d’attente |
| 3 | 48 | Annulation avant la demande UDP après trois cycles de blocage |
| 4 | 12 460 | RATE appliqué à la première association, exposant 6 → 7 |
| 5 | 12 462 | Même RATE suivi d’un saut signalé |

Dans les scénarios 4 et 5, aucune nouvelle résolution ni demande UDP du créneau zéro n’apparaît pendant les fenêtres observées jusqu’à 127 + 63/64 s. La demande reprend dans la fenêtre à 128 s. Ce contrôle des bornes par simulation ne constitue pas une preuve générale de la cadence individuelle.

## Contrôles négatifs et rejeu

Le pilote vérifie le code retour, le verdict et la ligne de l’assertion visée pour chaque mutation temporaire. Omettre l’admission ARP ou la fin sur abandon casse la conservation aux pas 2 et 9. Supprimer la vérification d’époque sur la demande UDP déclenche l’assertion de validité au pas 25. Dupliquer une adresse rend la correspondance multiple possible au pas 16. Ce dernier contrôle vérifie la dépendance à la configuration.

Depuis la racine du dépôt, avec Yosys 0.66, SymbiYosys 0.72, Z3 4.13.3 et Icarus 13.0, définir `top` vers un des quatre fichiers `arty_top.v` ci-dessus et utiliser un dossier privé neuf. Les modèles et traces peuvent contenir des valeurs de configuration privées.

```bash
umask 077
work=$(mktemp -d)
python3 docs/reports/p02-top-20261231/check.py "$top" "$work/profile"
```

Pour reproduire séparément les échecs à entrées libres, définir `FORMAL_GENERATOR` vers le binaire local `formal_gen`. Les deux commandes de preuve doivent renvoyer 2. La conversion et la simulation permettent de retrouver les assertions concernées même si ABC choisit d’autres témoins.

```bash
export FORMAL_WORK_DIR="$work/units"
for name in ntp_reply_route ntp_client; do
    rc=0
    bash tools/formal/prove.sh "$name" pdr 24 || rc=$?
    test "$rc" = 2 || exit 1
    (
        cd "$FORMAL_WORK_DIR/$name/$name" &&
        yosys-witness aiw2yw engine_0/trace.aiw model/design_aiger.ywa trace.yw &&
        yosys -p 'read_rtlil model/design_prep.il; sim -r trace.yw -vcd check.vcd'
    ) || exit 1
done
```
