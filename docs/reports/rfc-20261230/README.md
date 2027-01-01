# R01 · Des exigences RFC aux résultats Rust

**Les 281 scénarios nommés sur 33 RFC ont réussi sur tous leurs bancs.** La [matrice](matrix.md) relie les paragraphes aux branches Rust, au rôle du FPGA, à l’observation attendue et au [résultat de chaque exécution](replay.txt). Le critère de traçabilité R01 est rempli. [R02](../../COMPLETION.md) reste ouvert pour établir la conformité du profil et rechercher les exigences absentes des bancs.

Le dix-huitième lot local du 30 décembre 2026 a établi ce relevé sur le [candidat v9](../tx-accuracy-20261230/README.md), avec 288 correspondances, 874 liens de code et 1 066 tests Rust. Le [dix-neuvième lot](../kod-20261230/README.md) actualise la matrice pour les corrections des KoD. Il ajoute une obligation sur les dates de RATE dans un scénario existant. Le [vingtième lot](../kod-policy-20261230/README.md) relie le scénario MII après INIT au §7.4(d), puis actualise les assertions de cadence et les liens vers le client. Les trois relevés partent de `73712ac` et des modifications locales sur `opt/limiter-timing`. Ils reposent sur des essais en simulation.

Le [lot 21](../t3-path-20261231/README.md) du 31 décembre 2026 actualise l’[empreinte](snapshot.txt) après la modification de la prédiction de T3. Les deux passages à trois puis deux fils d’exécution conservent les mêmes résultats, liens et correspondances.

Le [lot 25](../retry-20261231/README.md) actualise les références de lignes et les résultats des 12 bancs. Les 307 exécutions passent sur le nouveau candidat. Deux tests locaux supplémentaires sont filtrés dans le banc client.

Après retrait de la variante O02, les 186 fichiers retrouvent leur [empreinte de référence](snapshot.txt). Le journal des 307 exécutions du [rejeu O02](../slices-20261231/ports17/qualification/README.md) donne les mêmes résultats normalisés sur les 12 bancs. La matrice et les empreintes des RFC restent identiques.

Le [lot R02 du 1er janvier 2027](../r02-20270101/README.md) actualise les emplacements du RTL et le relevé des 187 fichiers. Il ajoute un cas de T2 réutilisé après alarme et un test de reprise du servo sélectionné par le nom de module.

Le [complément ND6](../r02-nd6-20270101/README.md) actualise les références Rust et le scénario de perte de résolution du §13.2. En IPv6, le résultat terminal du producteur commande désormais la perte. Les huit consultations bornent la première série de lectures du cache. La [confirmation au SFD](../r02-nd6-20270101/confirmed/README.md) arme le délai des sollicitations. La [garde entre commandes](../r02-nd6-20270101/guard/README.md) actualise les références du client et des bancs. Les mesures MII complètent les 309 résultats du filtre Rust.

Les [contrôles X1 et X2](../r02-20270101/extensions/README.md) ajoutent deux scénarios de la RFC 7821 §3.4 sur le client et le serveur signés. Les trois essais supplémentaires de discipline sans numéro de RFC entrent aussi dans le filtre Cargo. Les quatre tests du DAD, les huit tests du lot cache et les sept tests NUD sont hors filtre RFC.

Les [corrections de réception IPv4](../r02-20270101/ipv4/README.md) actualisent les lignes du classifieur et l’empreinte des 193 fichiers de cette étape. Les deux nouveaux tests de livraison et de masque sont exécutés dans la suite complète. Le filtre RFC reste à 314 résultats.

Le [démarrage à froid](../r02-20270101/cold/README.md) et les [retours ICMPv4](../r02-20270101/icmp4/README.md) portent l’[empreinte](snapshot.txt) à 195 fichiers. L’aiguillage par protocole, les options mal formées et les ports de destination vérifient aussi la première erreur du top scindé. Les huit nouveaux tests Rust sont hors du filtre RFC, qui conserve ses 314 résultats.

## Lire les résultats

| Relevé | Valeur | Interprétation |
|---|---:|---|
| Scénarios | 281 | Nom de fonction commençant par `rfc` puis le numéro et un souligné |
| Exécutions nommées par passage | 306 | 256 sur un seul banc et 25 compilées à la fois dans `top_native32` et `top_split32` |
| Résultats Cargo par passage | 314 | Quatre cas de `rfc_sync_matrix` et quatre de `rfc_discipline` portent le préfixe du module, sans numéro de RFC |
| Correspondances | 293 | 270 scénarios reliés une fois, dix reliés deux fois et un relié trois fois |
| Rubriques | 81 | Couples RFC et section ou annexe, y compris les rubriques historiques sans numéro |

Le dernier passage à trois fils d’exécution donne 314 succès sur 12 bancs, sans échec ni test ignoré. Le premier groupe de neuf bancs du [guide historique](../../ntp-rfc-tests.md) fournit 277 noms. Les quatre restants relèvent de la RFC 1071. Le décompte des scénarios n’élimine pas les cas où deux fonctions différentes appellent une même routine.

La matrice se lit par rubrique. Le premier lien Rust vise la logique impliquée, le nom du test mène à sa définition, chaque coche conduit à la ligne du journal pour le banc concerné. Les 889 liens vers le code peuvent viser plusieurs fois le même emplacement. Ces assertions de simulation ne remplacent ni les preuves formelles du [catalogue P01](../proof-inventory-20261230/README.md) ni les mesures sur carte.

| Domaine | Scénarios | Correspondances | Source des annotations |
|---|---:|---:|---|
| RFC 5905, client et serveur | 64 | 69 | [Échanges et paquets](rules/wire.psv) |
| RFC 5905, discipline | 77 | 78 | [Filtre, sélection, servo et état](rules/sync.psv) |
| RFC 4493, 7821, 7822, 8573, 9109 et 9769 | 76 | 81 | [Authentification, extensions, ports et mode entrelacé](rules/ntp.psv) |
| 26 autres RFC | 64 | 65 | [Réseau et exploitation](rules/other.psv) |

Les 293 lignes comprennent 43 `MUST`, 17 `MUST NOT`, 16 `SHOULD`, trois `SHOULD NOT`, six `RECOMMENDED`, deux `MAY`, 118 descriptions, 22 exemples et 66 règles locales. Ces nombres comptent des correspondances. Une même obligation peut apparaître dans plusieurs essais. Il serait incorrect d’en déduire un pourcentage de conformité.

## Méthode et limites

Les annotations partent des assertions réellement exercées et des paragraphes publiés. Elles distinguent l’obligation du client, du serveur ou de l’opérateur, les conditions d’application et les décisions du profil. Le numéro dans le nom Rust sert à l’inventaire. La rubrique retenue peut différer, par exemple pour un test de cadence qui exerce aussi RATE au [§7.4 de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4).

Les mots normatifs en capitales reprennent la force de la proposition considérée, y compris pour un rôle côté banc ou une obligation conditionnelle. `DESCRIPTION` recouvre aussi des obligations rédigées en minuscules. Leur portée se lit dans le texte de la règle. `EXEMPLE` identifie un vecteur ou un algorithme illustratif, `LOCAL` un comportement propre au profil. Les annotations tiennent compte des [errata vérifiés de la RFC 5905](https://www.rfc-editor.org/rfc/inline-errata/rfc5905.html) signalés dans la matrice, notamment EID 3007, 4121, 4504 et 5601. La [RFC 5905 §2](https://www.rfc-editor.org/rfc/rfc5905.html#section-2) impose l’identité des sorties pour les algorithmes de remplacement. Une simulation qui valide une politique locale ne suffit donc pas à établir la conformité complète à NTPv4.

La commande groupée de `spec-to-code-compliance` était indisponible sur ce poste. La lecture a été répartie par domaine, avec relecture croisée de points sensibles et contrôle automatique du rapprochement. Le travail R01 part des tests existants. Le [registre R02](../r02-20270101/registre.md) et la [relecture](../r02-20270101/relecture.md) complètent cette approche. La couverture exhaustive des obligations applicables reste à démontrer.

## Priorités de R02

Les questions ci-dessous décrivent le point de départ. Pour les décisions et résultats actuels, voir le [bilan du 1er janvier](../r02-20270101/README.md).

| Sujet | Ce que montre le candidat | Contrôle à ajouter ou décision à prendre |
|---|---|---|
| KoD sans action, [RFC 5905 §7.4](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4) | Le [client](../../../rtl/src/ntp_client32.rs#L950) laisse la sonde ouverte après un code X, INIT, STEP ou tout code autre que RATE, DENY et RSTR. Le [banc MII](../../../rtl/tests/support/ntp_rfc_wire.rs#L219) vérifie la réponse sur la même sonde après INIT. | Les [essais complémentaires](../kod-policy-20261230/README.md) couvrent aussi l’échéance sans réponse. Vérifier la composition avec les autres causes d’invalidation. |
| Portée de DENY et RSTR, plafond RATE | Le [retrait](../../../rtl/src/ntp_client32.rs#L979) et le [ralentissement](../../../rtl/src/ntp_client32.rs#L992) concernent les associations du même serveur. Le [plafond local](../kod-20261230/README.md#plafond-de-rate) reste à Poll 10. | Le [contrôle de cadence](../kod-policy-20261230/README.md) porte sur les nouvelles admissions. Le [lot 25](../retry-20261231/README.md) diffère le retrait sans confirmation. Établir la séparation sur le fil sous contre-pression durable avec TX actif. |
| Serveur entrelacé, [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) | Les champs [T2](../../../rtl/src/ntp_server32.rs#L689) et [T3](../../../rtl/src/ntp_server32.rs#L731) de RATE sont distincts et ne représentent pas l’heure. Le [test sur les paquets](../../../rtl/tests/support/ntp_rfc_wire.rs#L1182) vérifie aussi la réponse entrelacée suivante. | Lorsque la date de réception se répète, la [protection de l’historique](../../../rtl/src/ntp_server32.rs#L743) ne démontre pas la régénération du T2 transmis. Les [deux voies du cache](../r02-20270101/entrelacement/repeat/README.md) ont été vérifiées. La v1 conserve les dates mesurées pendant la seconde répétée, sans revendiquer leur unicité globale. |
| Saut et panique, [RFC 5905 §11.2.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3) | Le [client](../../../rtl/src/ntp_client32.rs#L1316) traite séparément l’historique temporel et les restrictions KoD. Le servo peut reprendre après une alarme. | Le [lot 25](../retry-20261231/README.md) vérifie la propagation de la panique et le décodage du diagnostic. La [qualification D2 et D3](../r02-20270101/discipline/README.md) confirme l’invalidation des quatre associations et acte la reprise après deux bonnes corrections. Le [saut confirmé D1](../r02-20270101/discipline/integration/README.md) est intégré. Les délais variables avant confirmation peuvent imposer le repli progressif. Le [choix de 128 ms pour la v1](../r02-20261231/README.md#seuil-de-saut-du-servo) résout la question du seuil entre les 125 ms du [§11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3) et de 128 ms de [l’annexe A](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6). |
| Réassemblage et options | Le [récepteur](../../../rtl/src/ip_rx32.rs#L197) traite UDPv6 atomique et vérifie les options IPv4 sans les remettre telles quelles au transport. | Examiner l’exigence de réassemblage jusqu’à 1 500 octets de la [RFC 8200 §5](https://www.rfc-editor.org/rfc/rfc8200.html#section-5) et la remise des options de la [RFC 1122 §3.2.1.8](https://www.rfc-editor.org/rfc/rfc1122.html#page-35). Les essais de rejet N01 ne tranchent pas ces points. |
| Voisinage et erreurs ICMPv6 | L’[apprentissage](../../../rtl/src/icmpv6_32.rs#L170) exige une annonce sollicitée et une source identique à la cible. La [limite d’erreurs](../../../rtl/src/icmp6_unreachable32.rs#L24) est fixe. | Examiner le cas non sollicité avec option d’adresse en état incomplet au regard de la [RFC 4861 §7.2.5](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5). Vérifier le réarmement et justifier le paramétrage au regard de la [RFC 4443 §2.4](https://www.rfc-editor.org/rfc/rfc4443.html#section-2.4). |
| Extensions en mode mixte | Le [serveur](../../../rtl/src/ntp_server32.rs#L541) sert le clair à 48 octets et les extensions signées. | [X1 et X2 clos pour la v1](../r02-20270101/extensions/README.md). Le serveur mixte ignore toute requête claire étendue, y compris avec un complément de somme valide. Les extensions signées sont vérifiées dans les deux rôles. |

Le [banc de cadence](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L71) compare désormais les deux chemins à Poll 6, avec et sans confirmation TX. Les essais Poll 4 sans confirmation et Poll 9 avec confirmation restent actifs, soit 2 048 séquences. Le [test de réactivation](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L122) couvre les 96 combinaisons distinctes après retrait de l’appel en double.

Le [banc du lot 22](../qualification-20261231/README.md) précise le cas des dates répétées. Dans 16 états imposés, le serveur désactive le mode entrelacé et conserve le T2 répété dans la réponse classique. Sur le MII simulé, quatre répétitions après un recul injecté de 312,32 µs confirment ce comportement en alarme. Le servo exclut un saut aussi faible. Vérifier les espacements correspondant aux commandes réelles avant de conclure sur l’unicité des dates.

## Reproduire

Depuis la racine du dépôt, sur le même état des sources, Python 3 et sa bibliothèque standard suffisent pour le rapprochement hors ligne. Le CSV est facultatif.

```bash
rapport=docs/reports/rfc-20261230
mkdir -p out/rfc-20261230
python3 "$rapport/matrix.py" --csv out/rfc-20261230/matrix.csv
python3 "$rapport/test_matrix.py"
```

Le [script](matrix.py) réutilise [l’inventaire U02](../inventory-20261230/inventory.py) pour résoudre les inclusions et modules Rust. Il rapproche chaque couple banc et nom qualifié de son bilan, vérifie les références de lignes et reconstruit la matrice. Le [relevé](replay.txt) conserve les identifiants, verdicts et nombres filtrés, triés par banc et par test. Les durées, avertissements et chemins de compilation sont retirés. Les cinq tests de contrôle couvrent les avis de durée de Cargo et incluent des essais de journal incomplet, dupliqué, ignoré ou erroné, de règle manquante, de niveau inconnu, de référence invalide et d’ordre de fin inversé.

L’[empreinte du candidat](snapshot.txt) porte sur les fichiers Rust de `rtl/src` et `rtl/tests`, les manifestes Cargo, le verrou et `tools/setup.sh` qui fixe la révision de TxHDL. Toute évolution des sources impose de revoir les références avant de renouveler cet instantané. Le contrôle de texte seul ne reconstruit pas Rust.

Pour un nouveau passage, utiliser un environnement préparé pour le projet avec TxHDL au commit `cacb24130d7a4b81234ac415b96d7ce154675f0e`. Le relevé du 30 décembre a été obtenu avec rustc et Cargo 1.100.1 sur les sources locales du dépôt.

```bash
set -e
rapport=docs/reports/rfc-20261230
travail=out/rfc-20261230
mkdir -p "$travail"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast \
  --test client_sync --test clock_filter --test csum --test ipv4_native32 \
  --test ntp_client --test ntp_server --test ntp_server_native32 --test selection \
  --test servo --test sync_state --test top_native32 --test top_split32 \
  -- rfc --test-threads=2 > "$travail/tests.log" 2>&1
python3 "$rapport/matrix.py" --log "$travail/tests.log"
```

Les [empreintes des 33 textes](sources.sha256) permettent de contrôler les éditions consultées. Pour vérifier aussi les liens, placer les fichiers officiels `rfcNNNN.txt` et `rfcNNNN.html` du [RFC Editor](https://www.rfc-editor.org/rfc/) dans les répertoires indiqués. Quelques textes anciens imposent une ancre de page ou un lien vers la RFC entière.

```bash
python3 "$rapport/matrix.py" --log "$travail/tests.log" \
  --sources "$travail/sources" --html "$travail/html"
```

Pour actualiser les résultats après revue, ajouter `--write` à cette dernière commande. Les annotations UTF-8 ont huit colonnes séparées par une barre verticale, dans l’ordre nom court, rubrique, force, exigence, applicabilité, emplacements Rust, observation, limite. Le script ne déduit ni l’obligation ni le verdict de conformité du nom Rust.
