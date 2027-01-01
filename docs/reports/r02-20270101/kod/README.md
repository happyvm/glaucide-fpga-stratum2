# R02 · Réactions du client aux KoD et cadence TX

**1er janvier 2027 · K1 à K4 vérifiés dans le profil v1 scindé à 100 Mbit/s, quatre amonts IPv4 en clair distincts.** Le [client](../../../../rtl/src/ntp_client32.rs#L799) corrige une admission anticipée après RATE isolé lorsque la sortie des pertes est bloquée. Le cas se reproduit sur le client seul. Les mesures de bout en bout utilisent les [deux Verilog v1](results.txt), issus de `5af99c3` avec les modifications locales de R02, y compris la temporisation commune de [résolution](../voisinage/README.md).

Les [18 scénarios MII par profil](cases.csv) donnent les mêmes événements sur les deux versions compact et SFD. Chaque série comprend 13 926 trames, 48 sondes et 22 actions KoD. Les quatre adresses du profil normal excluent la concurrence entre deux associations vers un même serveur. Dix scénarios ajoutent délibérément un second emplacement vers la même adresse dans la simulation et huit gardent une seule association active. Ce paramétrage ne constitue pas un essai du profil amont signé. Les [tests du client](../../../../rtl/tests/support/ntp_kod_policy.rs) couvrent en complément IPv4 et IPv6, les configurations signées, les groupes et la rotation de quatre emplacements.

## K1 · Décision et invalidations

Le [§7.4 de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4) et la [RFC 8633 §5.4](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.4) s’appliquent après sélection de l’association. Le [contrôle SAT](priority.svh) recalcule la décision du client généré, une fois le paquet présenté à `CHK`. Les [preuves et essais antérieurs](../../kod-policy-20261230/README.md) couvrent les ports, la validation préalable et les codes passifs. Les [84 cas sur le producteur](../../discipline-20261230/loss/producer.csv) ont été rejoués à l’identique sur les deux profils.

- La prise des métadonnées et le traitement d’une expiration ne peuvent pas écrire le même créneau au même front. Si la sonde est déjà expirée, son bit d’attente vaut zéro. Si les métadonnées gagnent, le délai est contrôlé à la date de réception, même si le traitement en aval a attendu. Une confirmation concomitante d’une requête en attente empêche une décision d’expiration périmée.
- À la strate zéro, seuls les trois codes exacts RATE, DENY et RSTR peuvent être acceptés. La décision exige une origine reconnue, le mode et la version attendus, la génération commune de la requête et de la réception, une génération non épuisée, une requête ouverte, une confirmation T1 et un âge acceptable. Les dates T2 et T3 du KoD ne conditionnent aucune de ces actions. Chaque scénario MII injecte INIT avant le KoD actif sur la même sonde, avec T2 et T3 nuls. Aucune mesure n’en résulte.
- En cas de saut avant la décision, une réponse de l’ancienne génération est ignorée. Si le client attend déjà l’acceptation d’une perte, il conserve la restriction administrative et la génération de la décision. Le [filtre](../../../../rtl/src/clock_filter.rs#L605) ignore la perte périmée. Le client ne réadmet aucune mesure au titre du KoD.

## K2 · Arrêt et paquets déjà confiés à UDP

La [preuve par induction](stop.svh) porte sur les quatre emplacements. À partir du retrait, l’interdiction persiste jusqu’à une désactivation explicite ou un reset. Une association interdite ne peut lancer ni résolution ni envoi et n’a plus de requête ouverte, de confirmation attendue ou de T1 en usage. Le client ne peut accepter un nouveau paquet ni une nouvelle sonde pendant le retrait. Le masque diminue d’un bit par transfert de `PollMiss`. Le blocage du récepteur conserve les membres restants et la génération. La sortie de perte du client est une impulsion au transfert, le maintien concerne l’état interne.

**Profil à adresses distinctes.** Pour accepter le refus, la requête visée a déjà franchi son SFD et sa confirmation a été reçue. Le client n’a qu’une requête ouverte par emplacement. Dans les quatre essais DENY ou RSTR avec une seule association, aucun autre SFD ne suit le refus.

**Extension à deux emplacements de même adresse.** La [RFC 5905 §7.4 a](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4) est appliquée à la remise par le client NTP au transport. Le paquet déjà transféré à UDP peut se terminer. Dans les quatre essais concernés, le second emplacement avait déjà transféré le mot 40 pendant que le magasin était plein. Son SFD survient **308,753 à 308,764 µs après le premier retrait**. Sa confirmation est écartée. Les 36 échéances locales des huit essais de refus ne produisent aucune nouvelle admission. Une garantie d’absence de tout nouveau SFD physique dès le refus ne s’étend donc pas aux alias. La v1 ne rappelle ni ne tronque cette trame. Conserver la [séparation par niveau de confiance](../../../security.md#refus-des-amonts-r02) et une configuration statique.

## K3 · RATE et exposant retardé

La [correction 3007](https://www.rfc-editor.org/errata/eid3007) précise le ralentissement demandé. Le plafond de [Poll 10](../../kod-20261230/README.md#plafond-de-rate) reste à 1 024 s. Une période configurée plus longue reste prioritaire.

Le registre `ptN` suit d’un front l’exposant de recul `kxN`. Si une perte RATE est enfin transférée à l’ancienne échéance, le premier calcul `SCAN` pouvait autoriser la sonde suivante sur la base de cet ancien exposant pour une association seule. Le groupe de plusieurs associations vérifiait déjà la propagation de l’exposant. Le comparateur couvre désormais aussi le cas isolé.

| Banc avec sortie de perte retenue | Avant | Après |
|---|---|---|
| [Client Rust](../../../../rtl/tests/support/ntp_kod_policy.rs#L147), trois RATE successifs, huit phases | Deux départs à 64 s au lieu de 128 s | Huit attentes jusqu’à 128 s, aucune résolution anticipée |
| [Client Verilog isolé](single.svh), premier RATE, quatre emplacements, huit phases | [8 départs sur 32 à 16 s](before.csv) | [32 départs à 32 s](after.csv) sur chaque profil |

Le [contrôle de cadence](cadence.svh) exige l’exposant à jour dès la proposition de sondage ou de nouvelle résolution. Il vérifie la comparaison de la date individuelle, le délai du groupe et l’attente des confirmations. Les [vérifications locales](proof.py) reprennent aussi la hausse plafonnée, la rotation et l’actualisation des dates. Le banc SAT de la mise à jour des dates a dépassé 60 s sur le profil compact avec une seule conjonction. Les cinq clauses sont vérifiées séparément. Le [lanceur du lot 20](../../kod-policy-20261230/proof.py) reconnaît les deux versions de la garde. Son rejeu sur le compact antérieur de S01 et sur le compact final de R02 reproduit à l’octet près le [journal historique](../../kod-policy-20261230/proof.txt), dont les sept contrôles négatifs.

**Portée du blocage.** Un maintien de `PollMiss` pendant 16 s n’est pas reproductible sous les hypothèses nominales du top. Le [décompte](budget.py) utilise le circuit généré. Les deux canaux NET et les deux canaux SYNC de mesures et pertes ont chacun une place. Les [ponts](../../../../rtl/src/split_clock.rs#L33) conservent la tête NET jusqu’à acquittement. Deux places de statistiques et trois places de sélection portent la capacité à neuf. Lorsque le client attend sa perte, il ne produit plus de mesure prioritaire. La file d’événements à servir est donc finie.

En comptant aussi le filtre, la sélection, le servo, l’état en cours et la perte en attente, on peut facturer 14 parcours en série. Un parcours prend au plus 640 cycles de [filtre](../../../../rtl/src/clock_filter.rs#L226), 545 de [sélection](../../../../rtl/src/selection.rs#L205) et 61 de [servo](../../../../rtl/src/servo.rs#L167) hors attentes. On ajoute 64 fronts SYNC pour les liaisons. Chaque traversée de requête et retour utilise au plus trois fronts de chaque domaine une fois le destinataire libre, puis les liaisons synchrones facturent leur transfert et le réarmement. La [diffusion](../../../../rtl/src/client_sync.rs#L87) exige les deux récepteurs prêts et le [statut](../../../../rtl/src/sync_state.rs#L387) retire à chaque présentation. L’enveloppe analytique vaut donc **733,600 µs** à 25 MHz sous horloges continues. Ce calcul borne le blocage de la sortie en `S_MISS`. Il exclut les arrêts SYNC et le temps déjà passé avant `CHK`. La correction est défensive pour le client réutilisé avec un autre consommateur.

## K4 · Espacement au départ

Le [budget S01](../../s01-ntp-20270101/README.md#confirmation-gardes-et-interruptions) sous horloges continues et trames valides donne 9,60722 ms du transfert du mot 40 au retour de confirmation d’une sonde IPv4 en clair, même avec le magasin initialement plein. Le [compteur et les groupes](../../s01-ntp-20270101/group.py) ont été revérifiés sur les deux entrées. L’expiration d’une confirmation manquante exige strictement plus de 524 288 fronts TX observés, soit au moins 20,97152 ms nominales. À cette échéance le paquet a quitté la file. Le client seul ne garantit pas cette conclusion avec un aval bloqué indéfiniment.

- Une association seule compte depuis le T1 confirmé. Un groupe attend aussi le retour de toute sonde antérieure et compte depuis la dernière réception locale de confirmation ou l’acceptation du RATE. En l’absence de retour, le retrait réarme les dates individuelle et collective. Un changement de génération redémarre la garde.
- Dans les dix essais RATE, le champ Poll passe de 6 à 7. Les 20 intervalles entre captures de SFD précédant et suivant les nouvelles admissions font **14 fois 8 192 graduations et six fois 8 386**. Les six retours masqués laissent le compteur de service complet tourner et donnent une expiration après 34,464 à 35,512 ms depuis le mot 40. Aucune nouvelle admission au pas 8 191 depuis la référence retenue, une au pas 8 192.
- Le pas de l’échéancier est 1/64 s. Une différence de 8 192 numéros de pas vaut 128 s nominales, avec une incertitude de quantification inférieure à un pas sur la durée. L’[accumulateur du banc](stim.svh) avance les secondes d’attente et les premières échéances de résolution. Il ne modifie ni les arbitres, ni le compteur de service, ni les horloges. Les résultats portent sur le temps NTP du modèle. La durée physique sur carte reste hors de cet essai.

## Rejeu

Les [résultats](results.txt) identifient les deux fichiers privés intégrés. Les [événements](cases.csv) sont vérifiés par [comparaison des deux profils](check.py), CRC, décodage IP et UDP, rapprochement des SFD au niveau des broches, des captures et des retours. Le [banc](build.py) limite les amonts actifs et permet de masquer une seule impulsion de retour à l’entrée du client. Les fichiers produits restent dans un dossier privé. Depuis la racine, avec Python, Cargo, Icarus, Verilator, Yosys, SBY et Z3 disponibles, fournir un nouveau chemin `WORK`. Un quatrième argument facultatif désigne le Verilog compact antérieur de [S01](../../s01-ntp-20270101/results.txt) pour reproduire les huit départs anticipés.

```bash
D=docs/reports/r02-20270101/kod
cargo test --release --offline --locked -p ntp_fpga --test ntp_client
bash "$D/verify.sh" "$COMPACT" "$SFD" "$WORK"
```
