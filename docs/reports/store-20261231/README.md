# Lot 26 · Attente TX, métadonnées et extensions NTP

Le candidat est le RTL de `9cac43f` sur `opt/limiter-timing`. Ce lot ajoute des contrôles et de la documentation. Aucune modification du circuit, de TxHDL ou de la configuration de la carte. Les bancs utilisent uniquement le simulateur local.

**La publication du commit prend au plus six fronts TX et trois fronts SYS.** Aux fréquences nominales continues, cela donne 270 ns. Dans le banc Ethernet à mémoire pleine, le délai mesuré entre commit et SFD atteint **424,920 µs** après déduction de l’arrêt forcé. Le transfert du pointeur explique donc au plus une petite partie de cette attente. Les trames déjà en file défilent à la cadence du MAC. Il reste à établir la part de chaque attente pour des réponses NTP réelles, avec les réservations et les annulations activées.

## S01 · De l’arbitre au dernier quartet

Le [banc MII](wire.sv) instancie les [dix instances générées](wire.py) depuis l’arbitre Ethernet jusqu’aux broches simulées. Les trois sources actives proposent chacune 32 trames de type expérimental. La quatrième reste inactive comme dans le [top scindé](../../../rtl/src/top_split32.rs#L692). Les sources tiennent leurs offres, le masque de réservation est bas et la consommation des confirmations est toujours autorisée. SYS tourne à 100 MHz, NET à 50 MHz et TX à 25 MHz.

TX s’arrête après reset. Les 64 premières trames remplissent les 1 024 mots du magasin et les 64 entrées de suivi. Le banc exige une écriture bloquée avant de relancer TX. Il mêle ensuite des charges de longueurs différentes jusqu’à 1 500 octets, trois abandons explicites et deux dépassements de taille. Le contrôle indépendant recalcule chaque octet, le bourrage et le FCS avec `zlib.crc32`. Les valeurs ci-dessous sont les extrêmes des [40 déphasages](wire.csv), espacés de 1 ns. Les versions compacte et instrumentée donnent le même tableau.

| Contrôle par exécution | Résultat |
|---|---:|
| Ordre des accords de l’arbitre | 32 tours des entrées 1, 2, 0 |
| Trames complètes, confirmations, abandons | 91, 91, 5 |
| Intervalles entre trames | 90 de 24 fronts TX chacun |
| Maximum de l’accord au commit | 171,995 à 172,005 µs |
| Maximum du commit au dernier quartet du SFD | 424,901 à 424,920 µs |
| Maximum du commit au dernier quartet du FCS | 430,021 à 430,040 µs |
| Maximum de l’accord au dernier quartet du FCS | 553,061 à 553,080 µs |

Les intervalles commencent au plus tôt à la commande de reprise. Les accords et commits sont relevés aux fronts montants NET et SYS. Les quartets sont échantillonnés au front descendant TX. Les maxima ne sont pas cumulables. Le banc mesure la file Ethernet et ne fournit ni T3, ni une distribution de RTT, ni une mesure au PHY. Les 24 fronts entre trames indiquent que la sortie ne manque pas de données dans ce scénario. La suspension imposée n’est soumise à aucune borne en temps réel.

Le [second banc](full.sv) isole le magasin. Il provoque un abandon à plein, retarde le premier SFD artificiel puis ralentit périodiquement les lectures et la prise des confirmations. Par exécution, 4 313 mots sont comparés, avec 173 fins de trame, 173 confirmations et 13 retours à la dernière frontière engagée. Les [40 phases](full.csv) donnent les mêmes comptes sur les deux profils. Ce banc compte les confirmations sans certifier leurs dates.

## S01 et P02 · Propriétés locales

Les [preuves du magasin](store.py) et de la [traversée NET vers SYS](cross.py) emploient un pas commun et deux autorisations indépendantes. Les deux fronts peuvent se produire ensemble, séparément ou rester absents. En reset, les deux domaines sont remis à zéro ensemble sur des fronts effectifs. Les conditions de reprise dissociée relèvent des [contrôles précédents](../offline-20261231/README.md). Ces preuves numériques ne modélisent pas la métastabilité.

- Le [moniteur de traversée](cross.svh) suit une adresse arbitraire dans les 16 mots de 38 bits, les deux retards de synchronisation des pointeurs Gray, la place disponible et la restitution exacte à la lecture. Le rapport 2:1 et les délais imposés pour atteindre les témoins ne contraignent pas l’induction.
- Le [moniteur du magasin](store.svh) ordonne les pointeurs modulo 2 048 sur une fenêtre de 1 024 mots. La RAM de 1 024 × 35 bits reste présente. Son contenu initial et la valeur lue lors d’une collision simultanée sont libres. Pour tout emplacement, un mot accepté respecte les masques contigus, avec un mot plein avant la fin. La preuve vérifie le compactage, la relecture des 38 bits, la frontière des trames terminées et le retour arrière. Les autorisations liées au suivi de trame et aux confirmations sont libres, ce qui élargit l’ensemble des blocages possibles.
- Pour chaque commit choisi arbitrairement, le rang décroît aux seuls fronts utiles. Une publication antérieure peut prendre trois fronts TX, son retour et l’offre suivante trois SYS, puis la publication choisie trois TX. Le témoin à neuf étapes existe même si plusieurs commits sont regroupés. Un crédit lu revient après trois échantillonnages SYS du pointeur avancé. Un front simultané avec la lecture voit encore l’ancienne valeur. Publication et départ physique sont deux événements distincts.
- Les [trois étages Ethernet](ethernet.py) ont chacun une induction de profondeur 3. Le [préfixe](prefix.svh) vérifie les adresses, le type et le décalage de deux octets. La [limite de taille](bound.svh) vérifie la troncature après 1 514 octets de corps, l’abandon et le vidage du reste. Le [dernier étage](fcs.svh) contrôle le nombre de mots, la fin et le bourrage. Après acceptation du dernier mot de corps, le coût restant est d’au plus 15 occasions de sortie, dont deux pour un corps d’au moins 60 octets sans abandon. L’arithmétique du CRC est contrôlée séparément sur les trames simulées.

L’induction de profondeur 2 suffit pour les deux mémoires et la publication. La comparaison directe par différences de pointeurs avait atteint le délai de 180 s. Le classement sur l’anneau permet de conclure. Les cinq groupes de couvertures donnent 26 témoins, dont la collision, le regroupement, la reprise après remplissage de la petite FIFO et le dépassement Ethernet. La profondeur de recherche de témoins ne limite pas la portée des inductions.

### S01 · Borne conditionnelle après commit

Le [contrôle de continuité](continuity.py) réutilise la propriété du dernier mot à la frontière publiée. Après un mot non terminal, le magasin conserve un mot disponible et peut l’émettre à chaque accord du consommateur. L’attente d’une confirmation peut donc retarder la première lecture de la trame suivante.

Le [banc de vidage](drain.py) relie les deux files générées, le dépaqueteur et le MAC. Son [moniteur](drain.svh) accepte des pauses entre trames et une décision de masquage arbitraire. Dès la première lecture, chaque mot suivant est présenté dès que la file l’accepte. Un premier contrôle couvre les trames de 1 à 1 518 octets, puis un second impose le minimum Ethernet de 64 octets avec FCS. L’induction vérifie l’absence de sous-alimentation et le décompte des SFD internes, y compris si la sortie est masquée.

Le travail restant est compté en fronts TX. Il inclut deux fronts par octet encore en file, les préambules à venir, les intervalles de fin et le reste du transfert actif au MAC. Le délai de lecture des files recouvre une partie de ce travail. Quand le compteur est positif, il diminue d’au moins un par front, hors coût des nouvelles entrées. Quand il est nul, les files et le dépaqueteur sont vides, le MAC est disponible et aucun SFD interne ne reste attendu. Dans le profil Ethernet, son maximum prouvé est de 88 fronts. Chaque trame ajoutée coûte au plus deux fronts par octet, 18 pour le démarrage avec la lecture, 24 en fin de trame et un front supplémentaire si le premier mot arrive au repos.

Le [retour de confirmation](feedback.py) part du dernier des deux événements internes, prise du mot terminal et observation du SFD. Le [rang](feedback.svh) suit les 16 fronts TX de résolution, trois fronts SYS de traversée, au plus un front SYS de remise de la confirmation et deux fronts TX de retour. Si la consommation est suspendue, le décompte attend sa reprise. Une annulation saute la remise. Le calcul arrondit à 20 fronts TX par résolution aux fréquences nominales.

Le [calcul rejouable](budget.py) porte sur le préfixe déjà engagé, jusqu’à la trame choisie. Les suivantes sont omises, puisqu’elles ne peuvent dépasser son dernier octet. Les 1 024 mots peuvent contenir au plus 64 fins, même si la première trame est entamée. On ajoute une confirmation antérieure, sans déduire le travail effectué simultanément.

| Poste | Coût maximal |
|---|---:|
| Reste en aval du magasin | 88 fronts TX |
| 1 024 mots de quatre octets | 8 192 fronts TX |
| 64 démarrages et fins | 2 752 fronts TX |
| 65 retours de confirmation | 1 300 fronts TX |
| Total après publication | 12 332 fronts TX |
| Avec la publication à 100/25 MHz | **493,550 µs** |

Les 80 exécutions restent sous cette borne pour le délai du commit au dernier quartet du FCS, avec un maximum de 430,040 µs hors suspension. Cette [borne calculée](budget.csv) suppose des horloges continues, l’absence de reset, des trames complètes correctement formées et une sortie de confirmations toujours disponible. Elle s’applique au service interne à partir du commit. Un masquage peut empêcher l’émission effective. Elle résulte de la composition manuelle de propriétés locales. La durée avant le commit, les gels de TX en temps réel, les réservations entre sources et la disponibilité effective des confirmations dans le top restent à qualifier. Les bancs supplémentaires donnent neuf témoins en comptant la continuité, le vidage et le retour de confirmation.

## P02 · Équivalence des canaux

Le [comparateur séquentiel](channels.py) confronte les codecs réels à des files non compactées. Il contrôle l’initialisation, puis un pas depuis tout état satisfaisant l’invariant. Les entrées appartiennent aux [domaines de métadonnées](../../../tools/formal/arty_metadata.py#L45). Trente canaux ont deux places et trois chaînes de quatre places conservent aussi le transfert intermédiaire. Les contrôles portent sur l’ordre, la disponibilité, les données valides, la valeur à vide, les blocages et les échanges simultanés.

Les 32 canaux ordinaires font également l’objet d’un contrôle de représentabilité à l’émission. Les valeurs d’entrée sont supposées représentables lorsqu’elles sont valides. Les valeurs locales correspondent aux constantes du profil généré.

| Sorties | Justification locale |
|---|---|
| `h0 h1 h2 ie4r s4m c4m s6m c6m cm q4 q6 uq4 uq6 a4r a6r cq4 cq6` | [Producteurs et arbitres](producers.py). Vérification SAT sur états arbitraires. La restriction des ports en entrée des démultiplexeurs est démontrée par induction dans les deux récepteurs UDP avec écoute sur 123. |
| `rm ut4r ut6r` | [Descripteurs enregistrés](descriptors.py). La famille et la destination persistent côté serveur. Les deux producteurs UDP supposent une charge NTP de 48 ou 68 octets, pleine et terminée à la longueur déclarée. |
| `ic6r open6m n4m n6m` | [Réception](receive.py). Maintien de la métadonnée en tête en attendant le premier mot, vérification des longueurs UDP et des adresses transmises aux étages suivants. |
| `arpm v4m v6m i4m u4m i6m u6m ie6r` | [Classement Ethernet et IP](classifiers.py), avec l’état mémorisé par le générateur ICMPv6. |

Le canal supplémentaire `h` réduit le préfixe IPv6 de 418 à 292 bits. Il conserve les trois destinations reconnues et représente les autres par zéro. Le [comparateur du consommateur](destination.py) confronte les deux versions de l’en-tête dans deux copies du cœur IPv6. À état identique et entrées communes, les 15 registres restent identiques. Les validations, les acquittements et les données valides sont égaux, y compris pour une destination inconnue. Ce résultat porte sur le profil d’adresses fixe.

Ces vérifications sont locales. Pour composer les preuves, il reste notamment à démontrer que les producteurs NTP respectent le contrat de longueur dans toutes les séquences d’interruption et à relier la disponibilité des confirmations au débit réel. Les données de mémoires sans rapport avec le contrôle sont rendues libres dans les bancs de descripteurs. Une offre satisfaisant les prédicats locaux n’établit pas à elle seule son accessibilité depuis le reset du système complet.

## R02 · Extensions NTP

Le [§3 de la RFC 7822](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) prévoit d’ignorer en général les types inconnus et autorise un rejet selon la politique du récepteur. Chaque champ est aligné sur quatre octets et mesure au moins 16 octets. Sans MAC, le dernier doit mesurer au moins 28 octets, y compris s’il est seul. [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3) inclut les extensions dans les données à authentifier. Le [complément de somme de contrôle](https://www.rfc-editor.org/rfc/rfc7821.html) de type `0x2005` est incompatible avec l’authentification.

| Profil reçu | Politique observée |
|---|---|
| Serveur sans clé ou client en clair | Après les 48 octets de base, vérifier les longueurs et ignorer la valeur des champs inconnus de structure correcte. |
| Serveur mixte | La voie en clair s’arrête à 48 octets. Une requête plus longue passe par la voie authentifiée. Cette politique évite d’interpréter un suffixe ambigu comme une simple extension en clair. Elle exclut les clients qui ajoutent des extensions non signées. |
| Réception authentifiée | La longueur annoncée délimite les 20 octets finaux. Le corps comprend l’en-tête et les extensions. Le type `0x2005` est testé au début d’un champ. Le dernier champ peut mesurer 16 octets. |

Le [banc SAT](extensions.py) compare les mises à jour du [parseur](../../../rtl/src/ntp_types.rs#L60) à une [référence en octets](extensions.svh) pour tout état initial sur deux pas. Il exerce le client avec sélection de profil libre mais constante, le serveur mixte et le serveur sans clé. Le curseur, la fin du corps, les masques et les erreurs mémorisées sont vérifiés en présence de pauses. Des entrées libres remplacent les décisions externes et les données de clé. Le contrôle porte sur le découpage des champs. Les [essais Rust documentés](../../../rtl/tests/support/ntp_rfc_auth.rs#L141) complètent cette vérification sur les messages entiers.

Les scénarios de reprise de [sondes et d’alarmes](../retry-20261231/README.md) restent acquis. L’inventaire par obligation, les écarts du servo et les questions de [réassemblage et de voisinage](../rfc-20261230/README.md#priorités-de-r02) restent ouverts. La vérification locale des extensions ne clôt pas R02.

## U01 et T02 · Reproduction locale

Les cinq [profils](../retry-20261231/profiles.csv) sont inchangés. Vivado 2026.1 a refait le placement-routage SFD à 100/50/25 MHz avec 50 ps d’incertitude de hold. Le contrôle des [mesures](../retry-20261231/metrics.csv) retrouve 67 009 connexions, 34 358 LUT, 41 765 FF, 13 824 slices sur 15 850 (87,22 %), 54 BRAM et 5 DSP. WNS +1,154 ns, WHS +16 ps, TNS et THS nuls. Les 3 369 traversées classées sûres et les contrôles Gray concordent. Les 12 avertissements DRC et 71 avertissements de méthodologie restent suivis.

Les [empreintes de cette exécution](images.sha256) distinguent le DCP et l’image du lot 25. Seuls quatre octets de l’heure de création diffèrent entre les deux fichiers bitstream. Le [lecteur](image.py) valide les 3 825 788 octets de configuration après l’en-tête. Le [pilote](../../../tools/qualify-local.sh) route par défaut et accepte aussi les deux paires locales identifiées avec `SFD_REFERENCE`. Aucun artefact privé n’est inclus.

Les 245 tests Python passent, dont cinq contrôles de la matrice RFC. Les 61 variantes incorrectes du lot sont détectées. Les 1 087 tests Rust ordinaires, dont 149 multihorloges, et le test long de dérive passent. Le rapprochement des journaux bruts avec le nouvel inventaire et les empreintes des binaires retrouve les [mêmes verdicts par suite](../retry-20261231/suites.csv). Les 42 983 bancs stricts et les 517 bancs avec exception de disponibilité à vide sont réutilisés. Les 29 compilations sans comparaison restent distinctes. Les nouveaux bancs Icarus du présent lot et la régression MII du lot 22 ont été exécutés séparément.

Pour rejouer ce lot seul, partir de la racine du dépôt avec les [outils locaux](../offline-20261231/README.md#u01--reproduction-locale), les cinq profils générés et le répertoire du routage SFD. Le troisième argument du pilote de preuves désigne un nouveau dossier.

```bash
lot=docs/reports/store-20261231
python3 "$lot/image.py" "$base" --reference
bash docs/reports/qualification-20261231/run.sh timing "$base"
bash "$lot/run.sh" "$base/profiles/rtl/arty_top.v" "$base/route/rtl/arty_top.v" "$base/proof26"
```

Pour une nouvelle qualification complète, lancer `bash tools/qualify-local.sh`. Les étapes du présent lot ont été lancées séparément. Les deux fichiers CSV des bancs servent de résultats attendus. Les variantes incorrectes sont produites dans le dossier de travail, jamais dans les sources du circuit.
