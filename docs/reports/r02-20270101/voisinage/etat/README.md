# R02 · Première utilisation d’un voisin IPv6 provisoire

Preuves sur `83143b8`. Le [nouveau producteur ICMPv6](../../../r02-nd6-20270101/confirmed/formal/README.md) conserve la décision sur les annonces et modifie l’armement du délai.

Le [rejeu sur le producteur actuel](../../../r02-nd6-20270101/profile/README.md#vérification-et-rejeu) utilise [le contrat avec retour SFD](wait_sfd.svh). Pour reproduire les résultats ci-dessous sur l’ancien producteur, le pilote insère [le contrat initial](wait.svh) dans le même moniteur d’apprentissage.

**1er janvier 2027.** Une annonce valide pour la cible en résolution fournit sa MAC au prochain accès au cache. Avec S=0, l’entrée est provisoire. Sa première utilisation laisse **au plus six ticks** avant expiration, sans renouvellement par les consultations suivantes. Avec S=1, l’annonce doit viser une adresse unicast et le délai ordinaire s’applique.

## Du groupe IPv6 à la consultation

Le [pilote](prove.py) extrait quatre modèles du Verilog généré. Il exige leur identité sur les deux profils avant de les vérifier une seule fois. Les [résultats](results.txt) identifient les deux entrées et les modèles par SHA-256. Les quatre inductions à profondeur 3 utilisent les compteurs d’origine, sans instruction `assume`.

| Vérification locale | Assertions | Témoins | Résultat |
|---|---:|---:|---|
| [Classification et compression](codecs.svh) | 12 | 4 | L’encodage du préfixe sur trois bits préserve les deux unicast, le groupe sollicité et `ff02::1`. Une destination étrangère reste hors de ces classes. Le second encodage `i6m` restitue les 417 bits du descripteur ICMP admis, avec le sélecteur dépendant du drapeau multicast. |
| [Décision ICMPv6](na.svh) | 17 | 4 | En INCOMPLETE, l’annonce validée à CK1 exige une cible encore attendue, identique à la source, et une option d’adresse de liaison reconnue. S=0 vers une unicast ou tous les nœuds donne STALE. S=1 vers une unicast donne REACHABLE. R est mémorisé séparément. |
| [Canal d’apprentissage](channel.svh) | 3 | 1 | Le cache prend toute offre. Hors reset, les 178 bits de chaque transfert parviennent à son entrée au front NET suivant, y compris pour deux offres consécutives. |
| [Cache](cache.svh) et [quatre banques](bank.svh) | 63 | 5 | Adresses valides distinctes, mise à jour sur place ou remplacement cyclique, transmission de la MAC, premier accès, blocage, expiration et priorités d’écriture. |

Dans la première version du Verilog, `h` confondait tous les nœuds et une destination étrangère, et `i6m` reconstruisait systématiquement le groupe sollicité en multicast. Les [deux corrections](../../../../../rtl/src/bin/top_gen/metadata.rs) sont contrôlées ici sur les données indépendamment du délai des files. Pour `ff02::1` et la MAC `33:33:00:00:00:01`, le classificateur accepte ICMPv6 direct valide, sans livraison UDP ni réponse Echo de groupe.

## Calcul du délai

- Le [producteur](../../../../../rtl/src/icmpv6_32.rs) referme l’attente après apprentissage ou après 2²⁶ fronts NET depuis sa dernière activation, soit 1,34217728 s à 50 MHz. Une nouvelle résolution peut réarmer cette attente. Une annonce seule ne remet pas à jour une résolution terminée.
- Si l’annonce est transférée au front N, le [cache](../../../../../rtl/src/nbr_cache.rs) l’écrit au front N+1. Une consultation simultanée lit les anciennes données. La nouvelle adresse est visible dès N+2 en l’absence de reset, de purge ou de remplacement. Une consultation bloquée par la sortie ne consomme pas STALE.
- Le diviseur fournit un tick tous les 50 000 000 fronts NET. L’âge commence à zéro et sature à 128, seuil qui exclut toute nouvelle correspondance. Au premier succès STALE, le cache efface le drapeau et porte l’âge au maximum entre 122 et l’âge courant augmenté du tick éventuel. Le nouvel âge appartient donc à [122, 128]. Les lectures suivantes ne le rajeunissent pas.
- Si l’âge obtenu vaut 122, les six ticks restants prennent plus de cinq secondes et au plus six secondes à 50 MHz continus. Une entrée déjà âgée peut expirer plus tôt, y compris au front du premier accès. Le front d’expiration lit encore l’état antérieur. Dès le front suivant, une nouvelle consultation échoue sans réapprentissage. L’écriture d’une nouvelle annonce prime sur le vieillissement et une purge prime sur l’écriture.

## Portée et rejeu

Les [règles de voisinage](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5) distinguent l’apprentissage et la confirmation de joignabilité. Ici, effacer STALE à la première lecture déclenche un délai local. Cela ne confirme pas la joignabilité du voisin. Il n’y a ni sonde NUD autonome, ni choix de routeur par R. La [cadence des résolutions](../README.md) reste une question distincte. Les preuves commencent aux interfaces des blocs et au verdict de validation pour la décision NA. Elles ne couvrent pas toute la chaîne depuis les broches, les opérations du client après consultation ou une limite de temps si NET est suspendue.

La recherche libre des témoins NA a été interrompue au profit d’un [stimulus guidé](guide.svh) réservé aux couvertures et au contrôle négatif NA. Le solveur choisit somme, destination et drapeaux. Le groupe tous les nœuds est couvert avec S=0 et R=1, puis en rejet avec S=1. Les quatre mentions `FAIL expected` correspondent aux copies dégradées dans le répertoire privé. Les contrôles détectent la perte de la classe tous les nœuds, la confusion des groupes, une expiration allongée d’un tick et l’inversion de S.

Depuis la racine, définir `ND` comme le répertoire privé contenant les deux profils. Le relevé utilise SBY 0.72, Yosys 0.66 et Z3 4.13.3 dans le PATH avec le module Python `smtio` accessible.

```sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
E=docs/reports/r02-20270101/voisinage/etat
WORK=$(mktemp -d out/nd-etat.XXXXXXXX)
python3 "$E/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$WORK" > "$WORK/results.txt"
diff -u "$E/results.txt" "$WORK/results.txt"
```
