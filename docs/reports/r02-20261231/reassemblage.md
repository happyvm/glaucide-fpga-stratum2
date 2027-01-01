# R02 · Coût prévisionnel du réassemblage sur Arty A7-100T

**Estimation du 31 décembre 2026.** Un réassembleur commun à IPv4 et IPv6 avec quatre datagrammes simultanés semble compatible avec la capacité du FPGA. Prévoir environ **2 200 LUT, 2 200 FF, 890 slices et 3 BRAM36** supplémentaires pour la réception. Avec les réponses ICMP à expiration, le budget monte à **3 400 LUT, 3 300 FF, 1 360 slices et 4 BRAM36**. Dans ce second cas, la marge de placement est fragile.

Les résultats ci-dessous sont des projections par analogie. Les seules mesures physiques proviennent des routages existants. Aucun changement de RTL, aucune synthèse ni exécution de Vivado pour cette étude.

## Point de départ

Profil SFD du [lot 26](../store-20261231/README.md), composant `xc7a100tcsg324-1`, sources de référence `5af99c3`. Les [mesures du lot 25](../retry-20261231/metrics.csv) ont été reproduites au lot 26. Les rapports locaux utilisés sont `utilization.rpt` et `utilization_hier.rpt` dans `out/store-9cac43f/build/route/reports/`, état Routed. Le tableau conserve les nombres utilisés dans le calcul même si la précision des estimations est moindre.

| Ressource | Capacité | Occupé | Libre | Total projeté, 2 + 2 | Avec ICMP à expiration |
|---|---:|---:|---:|---:|---:|
| LUT | 63 400 | 34 358 | 29 042 | 36 559 | 37 745 |
| FF | 126 800 | 41 765 | 85 035 | 43 947 | 45 095 |
| Slices | 15 850 | 13 824 | 2 026 | 14 710 | 15 187 |
| BRAM36 équivalentes | 135 | 54 | 81 | 57 | 58 |
| Occupation des slices | 100 % | 87,22 % | 12,78 % | 92,81 % | 95,82 % |

Le dernier placement utilise 51 RAMB36 et 6 RAMB18. Le timing de référence est de +1,154 ns en setup et +16 ps en hold à 100/50/25 MHz avec 50 ps d’incertitude de hold. Ces marges ne se transposent pas au nouveau chemin.

## Hypothèses de conception

- **N contextes** pour autant de datagrammes incomplets, partagés entre les deux familles par un moteur unique à 50 MHz, avec réservation de la moitié des places à chaque famille. Recherche séquentielle des identifiants en mémoire, sans comparateur large par entrée. Le trafic non fragmenté et les fragments atomiques déjà gérés gardent leur chemin direct. Aucun gain de suppression d’un bloc actuel n’est déduit.
- **1 500 octets par datagramme reconstitué**, en-tête compris, pour les deux familles. Cela dépasse le minimum IPv4 de 576 octets de la [RFC 1122 §3.3.2](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.3.2) et atteint la cible de la [RFC 8200 §5](https://www.rfc-editor.org/rfc/rfc8200.html#section-5). Une fois toutes les entrées occupées, il faut une politique explicite d’admission et d’expiration.
- **Réception** avec validation des longueurs et de la fin de trame, placement par décalage, détection des trous et recouvrements, dernier fragment partiel, échéance et libération, relecture vers les consommateurs IP existants. Conserver l’horodatage et la génération d’horloge. Le choix du T2 de référence pour une demande fragmentée reste à définir.
- **Option ICMP** chiffrée séparément pour distinguer le coût du stockage de celui des notifications. Elle ajoute la production des messages d’expiration IPv4 et IPv6, la citation du paquet, le calcul de somme et le raccordement TX. L’expiration locale est déjà comprise dans la réception. La notification dépend notamment de la réception du fragment initial et des règles ICMP applicables. Voir [RFC 1122 §3.3.2](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.3.2) et [RFC 8200 §4.5](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.5). La réception seule ne clôt pas ces obligations.
- **Hors chiffrage** figurent les autres chantiers R02, en particulier le traitement général des options et chaînes d’extensions, la remise des erreurs entrantes à UDP et les changements du servo. Le budget ne garantit ni débit sous concurrence, ni latence NTP inchangée, ni conformité globale.

## Mémoire dimensionnée

Une [RAMB18E1 en mode simple double port de 512 × 36 bits](https://docs.amd.com/r/2024.2-English/ug953-vivado-7series-libraries/RAMB18E1) fournit 512 mots de 32 bits utiles sans compter les bits de parité.

| Poste | Organisation proposée | RAMB18 |
|---|---|---:|
| Datagrammes | 375 mots utiles au maximum sur 512, par contexte. Réserver les données fragmentables en bas et l’en-tête conservé en haut, avec contrôle de la taille cumulée. | N |
| Fragment en attente | 512 mots partagés pour différer la mise à jour jusqu’au [verdict FCS sur le dernier mot](../../../rtl/src/fcs32.rs#L104). | 1 |
| État | 64 mots par contexte pour 8 contextes au plus. Une carte de 188 unités de 8 octets tient en 6 mots. Restent 58 mots pour adresses, identifiant, longueurs exactes, échéance, métadonnées et état. | 1 |
| Notifications si retenues | Réserve d’un tampon de citation par famille pour découpler la restitution du contexte de l’émission ICMP. | 2 en option |

Ainsi, pour N pair jusqu’à 8, prévoir **(N + 2) / 2 BRAM36**, plus une BRAM36 avec notifications. Avec les mêmes banques, réduire la capacité IPv4 de 1 500 à 576 octets ne libère aucune primitive. Une allocation compacte changerait l’adressage. Le dimensionnement suppose que les deux demi-blocs peuvent être regroupés, que les ports sont ordonnancés et que les mémoires sont bien inférées en BRAM. Un deuxième tampon d’entrée coûterait encore une RAMB18. Aucun accès à la DDR externe n’est prévu.

À 50 MHz, copier 375 mots à un mot par cycle prend au mieux 7,5 µs. Écrire puis relire ces mots en deux passes prend 15 µs hors contrôles et attentes. Sur le MII à 100 Mbit/s, 1 500 octets occupent 120 µs hors en-têtes Ethernet. Ce rapport justifie d’étudier une logique mutualisée. Il ne prouve pas que le tampon unique suffit pour les petites trames successives, les arrivées en rafale ou un aval bloqué.

## Estimation de logique

Les références sont des instances routées du même profil. Les coefficients sont des hypothèses d’ingénierie. Ils représentent des fonctions de complexité voisine et n’impliquent aucune duplication littérale des blocs. Les ressources mémoire sont comptées séparément.

| Poste ajouté | Analogue du rapport hiérarchique | LUT / FF de référence | Coefficient central et motif |
|---|---|---:|---|
| Reconnaissance et admission | `ipv4_rx/core` + `ipv6_rx/core`, lignes 89 et 95 | 353 / 162 | 1 pour la nouvelle branche des deux classificateurs |
| Réception temporaire et copie | `unreachable6`, ligne 185 | 660 / 505 | 0,5 pour le stockage et le contrôle de fin, sans son émetteur |
| Recherche, échéances et accès à la table | `udp6_rx/core`, ligne 183 | 319 / 437 | 1 pour une machine séquentielle avec métadonnées |
| Carte de présence et longueurs | `ipv4_rx/core`, ligne 89 | 224 / 94 | 1 pour masques, accumulateur et prédicats |
| Relecture et arbitrage | `tx_path/store`, ligne 166 | 711 / 997 | 0,5 pour une file unique sans les fonctions de transmission MII |
| Interface large, date et génération | `u6m_chan`, ligne 172 | 523 / 706 | 1 pour un canal comparable au plus large des deux chemins |
| Option ICMP | `unreachable6` et `ic6r_chan`, lignes 185 et 82 | 660 / 505 et 196 / 390 | 1,5 générateur pour deux familles partageant la citation et 1 canal supplémentaire |

On ajoute 32 LUT par sélection binaire d’un mot de données entre banques et 8 FF de contrôle par contexte. Pour N contextes et I égal à 0 ou 1 selon l’option ICMP, les deux expressions centrales sont donc les suivantes.

- LUT = 2 104,5 + 32 × (N − 1) + 1 186 × I.
- FF = 2 150 + 8 × N + 1 147,5 × I.

Le [détail des 18 projections](reassemblage.csv) applique à ces deux valeurs un coefficient de 0,75, 1 ou 1,35 puis arrondit à l’entier supérieur. Ces hypothèses de sensibilité représentent respectivement davantage de réutilisation, le cas central et un surcoût de multiplexage ou de mise en registre. Elles ne constituent pas un intervalle de confiance.

Une [slice série 7](https://docs.amd.com/r/en-US/ug474_7Series_CLB/CLB-Overview) contient quatre LUT et huit éléments de stockage. Le placement actuel donne seulement 2,49 LUT et 3,02 FF par slice occupée en moyenne. La projection retient la plus grande des deux surfaces à cette densité, arrondie au supérieur, soit `max(ΔLUT × 13824 / 34358, ΔFF × 13824 / 41765)`. Il s’agit d’une approximation de l’ajout marginal. Les emplacements vacants dans les slices déjà utilisées, les contraintes de contrôle et les distances aux BRAM peuvent modifier ce résultat dans les deux sens.

## Comparaison des configurations

| Contextes v4 + v6 | ICMP à expiration | Δ LUT | Δ FF | Δ slices | Δ BRAM36 | Slices totales | Libres |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 + 1 | Sans | 2 137 | 2 166 | 860 | 2 | 92,64 % | 1 166 |
| 2 + 2 | Sans | 2 201 | 2 182 | 886 | 3 | 92,81 % | 1 140 |
| 4 + 4 | Sans | 2 329 | 2 214 | 938 | 5 | 93,14 % | 1 088 |
| 1 + 1 | Avec | 3 323 | 3 314 | 1 338 | 3 | 95,66 % | 688 |
| **2 + 2** | **Avec** | **3 387** | **3 330** | **1 363** | **4** | **95,82 %** | **663** |
| 4 + 4 | Avec | 3 515 | 3 362 | 1 415 | 6 | 96,15 % | 611 |

### Sensibilité du placement pour 2 + 2

Le [lot 21](../t3-path-20261231/README.md) a produit 13 899 et 13 250 slices sur le même RTL selon la directive de placement. L’écart de 649 slices est appliqué ici dans le sens défavorable à titre illustratif. Ce n’est ni une réserve obligatoire, ni une borne garantie.

| Hypothèse logique | Réception seule | Avec ICMP | Marge avec ICMP si le placement prend 649 slices de plus |
|---|---:|---:|---:|
| 75 % | 91,41 % | 93,67 % | +355 slices |
| 100 % | 92,81 % | 95,82 % | +14 slices |
| 135 % | 94,76 % | 98,83 % | −463 slices |

**Choix proposé.** Retenir 2 + 2 comme point de dimensionnement et mutualiser la citation, le calcul de somme et le chemin de sortie des notifications autant que possible. Passer à 1 + 1 n’économise que 25 slices et une BRAM36 dans le cas central avec ICMP. En revanche, un canal de métadonnées supplémentaire comparable à `u6m_chan` représenterait à lui seul environ 234 slices à densité constante. L’architecture des interfaces est donc à traiter avant de réduire le nombre de contextes. Seul un futur placement-routage sur l’implémentation réelle pourra établir la marge et le timing.
