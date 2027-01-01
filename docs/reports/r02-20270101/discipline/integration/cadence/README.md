# D1 · Cadence des quatre amonts et âge de la dernière correction

**Référence antérieure à la correction D1.** Le [banc actuel](../qualification/README.md) vérifie la confirmation et la revalidation. Le script historique retire la modification dans une copie temporaire et contrôle les empreintes des quatre sources avant le rejeu.

**Le calendrier du client diffère du [banc à rotation de 16 s](../../../../../../rtl/tests/d1_step.rs).** L’[ordonnanceur](../../../../../../rtl/src/ntp_client32.rs) applique la période de 64 s à chaque association. Les quatre premiers départs sont espacés de 250 ms. Après les quatre tours rapides à 2 s d’intervalle, chaque échéance suit son propre T1 confirmé, tronqué au 1/64 s. Les départs se concentrent donc sur environ 750 ms par tour dans les conditions de cet essai.

Le premier changement d’époque observé par le client rouvre les tours rapides. Si l’acquisition a déjà fait sauter l’horloge, un saut en service réarme les quatre échéances sur la même grille, à 64 s. Avec quatre réponses par tour et sans attente de résolution, les résultats des deux signes de l’erreur commune de 1 s sont identiques.

| Saut à l’acquisition | Premiers T1 simulés après le saut de service | Retour en strate 2, délais fixes | Retour en strate 2, délais variables |
|---|---:|---:|---:|
| Oui, +10 s | vers 63,994 s, sur 36 µs | 256,001 s | 256,001 s |
| Aucun | de 1,994 à 2,744 s | 8,501 s | 8,502 s |

Le retrait intervient à 0,356 s et l’application du saut à 640,256 s après l’échéance du premier tour décalé dans les huit scénarios. Le [relevé](cadence.csv) identifie les délais individuels. La largeur de 36 µs vient de la sérialisation des quatre T1 à 12 µs d’intervalle **imposée par le banc**. La durée de 240 s observée avec des mesures injectées toutes les 16 s dépend de cet autre calendrier.

Lorsque les [délais varient dès le début de l’écart](variable/README.md), les quatre essais avec correction de fréquence appliquée empruntent la voie progressive. Aucun ne confirme un saut en service.

## Frontière des huit périodes

Le [servo](../../../../../../rtl/src/servo.rs) retire le verrouillage à huit périodes de sondage sans nouvelle correction. À 64 s, le seuil est **512 s**, soit 2 199 023 255 552 unités de 2⁻³² s. Auparavant, le circuit tronquait séparément les deux dates à 16 bits fractionnaires avant la soustraction. Sur les cas ci-dessous, le drapeau d’expiration `x8` montait 7,320 ou 1,880 µs trop tôt. La soustraction des dates 32.32 avant troncature remet ce front exactement au seuil dans ces essais.

Les délais fixes ne produisent aucune nouvelle perte dans les fenêtres observées pendant les 1 601 s qui suivent le saut. Les vingt tours à délais variables suivis du retour aux délais fixes distinguent trois situations. Les alarmes ci-dessous mesurent le temps passé en strate 16 à la sortie de `ClientSync`.

| Saut à l’acquisition | Intervalle entre corrections moins 512 s | [Initial](before-gaps.csv) | [Âge corrigé](age-gaps.csv) | [Final, renouvellement prioritaire](gaps.csv) |
|---|---:|---:|---:|---:|
| Oui | +2 999,840 µs | 3 007,200 µs | 2 999,880 µs | **2 999,880 µs** |
| Aucun, première échéance | 0 | 1,920 µs | 0,040 µs | **Aucune alarme** |
| Aucun, deuxième échéance | +1 000,560 µs | 1 002,480 µs | 1 000,600 µs | **1 000,600 µs** |

Dans le premier cas, le dernier T4 avant la reprise arrive 2 964,920 µs après le retrait. Le client fournit la mesure à SYNC à +2 966,040 µs, le servo renouvelle sa correction à +2 999,680 µs et la strate 2 revient 200 ns plus tard. Le délai jusqu’à cette nouvelle mesure explique la majeure partie de l’alarme. Les **3,2 µs** du [scénario à rotation régulière](../../step/README.md) ne constituent donc pas une borne.

**À 512 s pile**, l’expiration de la correction précédente et son remplacement coïncident. Dans la version intermédiaire, le statut reflète l’expiration quatre fronts SYNC plus tard et le renouvellement au cinquième. La correction en place a seulement 687 unités de 2⁻³² s au retrait puis 859 au retour. Le RTL final conserve le verrouillage quand une correction est acceptée sur ce front et que le servo était encore synchronisé. **L’impulsion de 40 ns disparaît**. Les deux intervalles réellement supérieurs à 512 s conservent leur alarme. Le [rejeu sur le top](../replay/README.md) examine la visibilité jusqu’au MII dans un banc distinct.

## Méthode et limites

Le [banc Rust](cadence.rs) exerce `NtpClient32Of<true, BoardFrance>` et `ClientSync<BoardFrance, true>` sans préchargement. Il reprend les adaptateurs de [test du client](../../../../../../rtl/tests/ntp_client.rs). Chacune des trois versions exécute huit scénarios et reçoit 1 596 mesures. Le banc contrôle chaque échéance, le nombre de mesures, leur époque et leur décalage. Le client fournit les `Sample` au moteur de discipline. Le banc applique chaque commande de saut huit fronts SYNC plus tard. Les commandes de fréquence restent nulles.

- Les adresses de test sont distinctes et les résolutions réussissent aussitôt. Les T1 sont simulés 8 µs après la collecte des requêtes, avec 12 µs au minimum entre deux départs. Le banc injecte des réponses IPv4 de strate 1 après 100 µs de traitement distant et un trajet symétrique. Le délai aller-retour du trajet vaut 5, 6, 7 ou 8 ms selon le pair. Le profil variable reprend après le saut de service les minima déphasés du banc D1, de 5 à 8,5 ms.
- Pour chaque action, le banc exécute des fenêtres à pas de 20 ns côté client et 40 ns côté discipline. Il avance directement entre les fenêtres, en couvrant les échéances prévues, les transferts, la grâce de 100 ms et les deux calculs d’expiration à 512 s. Le temps local et le transfert des mesures sont simulés. Le banc n’inclut ni les files du top, ni ses traversées d’horloge, ni le MAC. L’ordre précis des départs groupés et la durée des alarmes dépendent du scénario.

Dans `cadence.csv`, les listes suivent l’ordre des pairs 0 à 3. Les premiers T1, le retrait et le retour de commande `feedback_ns` partent de l’échéance du premier tour décalé. Les T1 et T4 suivants et la reprise partent de l’application du saut. `fresh` compte les mesures de la génération courante à la reprise. Seul le nombre de rechutes change par rapport aux [deux premières versions](legacy-cadence.csv).

Dans les relevés des pertes, les colonnes `last_update_ns`, `next_update_ns` et `after_feedback_ns` partent de l’application du saut. `interval_q32` est la différence exacte entre les deux dates de correction. `x8_age_q32` et `onset_age_q32` rapportent l’âge de la correction précédente au front d’expiration puis au retrait du statut. `visible_start_q32` et `visible_end_q32` donnent l’âge de la correction effectivement en place au retrait puis au retour. Les champs d’alarme vides indiquent une continuité de la strate 2. Le dernier T4, son admission et la mise à jour sont relatifs au retrait. `publication_ns` mesure le délai de la mise à jour au statut synchronisé.

## Rejeu local

Depuis la racine, le [script](run.sh) teste la version courante dans une copie privée sous `out/`. Il compare les résultats aux CSV puis reproduit les deux expressions antérieures d’expiration dans cette copie. Les arguments facultatifs `final`, `age` ou `before` isolent une version. Les essais du 1er janvier 2027 utilisent Rust 1.100.1 et les dépendances Cargo locales.

```bash
bash docs/reports/r02-20270101/discipline/integration/cadence/run.sh
```
