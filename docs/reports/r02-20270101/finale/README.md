# R02 · Relecture normative finale du 1er janvier 2027

**R02 reste ouvert après la relecture.** La [livraison IPv4 locale](../ipv4/README.md), le [premier réglage France](../cold/README.md) et les [retours ICMPv4](../icmp4/README.md) ont été vérifiés hors carte. Le bilan ci-dessous intègre ces changements et les relectures fonctionnelles. Les décisions de portée restantes sont détaillées [plus bas](#portée-à-arrêter-avant-clôture).

Le service examiné est le client et serveur NTP unicast scindé à 100 Mbit/s. Le serveur mixte traite IPv4 et IPv6. Le client de la configuration France interroge quatre adresses IPv4 distinctes en clair. Les essais du client IPv6 et du client signé ont leur propre périmètre.

## Résultat de la relecture

Trois agents Codex distincts ont relu les fiches par domaine, indépendamment de la rédaction des correctifs. Les avis confrontent les clauses, y compris les conditions sans mot clé, au code, aux décisions et aux résultats archivés. Cet avis interne porte sur le corpus du projet. Il ne certifie pas l’exhaustivité des obligations au-delà des fiches relues.

| Avis et fiches | Établi | Limité | Écart | P2 | Hors rôle | Total |
|---|---:|---:|---:|---:|---:|---:|
| [IPv4 et UDP](ipv4.md) | 83 | 28 | 18 | 20 | 26 | 175 |
| [IPv6 et voisinage](ipv6.md) | 80 | 19 | 15 | 13 | 24 | 151 |
| [NTP](ntp.md) | 46 | 23 | 5 | 0 | 17 | 91 |
| **Ensemble** | **209** | **70** | **38** | **33** | **67** | **417** |

Toutes les fiches ont un verdict. L’[index par force normative](../registre.md#fiches-à-rapprocher-du-profil-v1) classe 19 écarts et 36 limites sous une obligation ou une interdiction, 19 écarts et 26 limites sous une recommandation, et 8 limites sous une description. Il inclut les fonctions d’un hôte généraliste et plusieurs renvois à un même comportement. Le nombre de fiches ne mesure donc ni la conformité ni le nombre de correctifs.

**Historique de la relecture avant correction IPv4.** Douze verdicts avaient changé par rapport au bilan NUD, pour un premier total de 202 établis, 68 limites et 46 écarts. Les numéros restent ceux des fichiers sources du registre.

- Six limites sont levées. En IPv4, [45](../ipv4.psv#L45) établit la réception de 1 500 octets et [81](../ipv4.psv#L81) le traitement sans effet de l’option obsolète. En IPv6, [1](../ipv6.psv#L1), [60](../ipv6.psv#L60) et [85](../ipv6.psv#L85) établissent les rejets requis. Le filtre ignore aussi des annonces et redirections valides, toujours suivies en 62 et 86. En NTP, [85](../ntp.psv#L85) établit le choix des quatre dates du client entrelacé.
- Quatre limites deviennent des écarts explicites. Deux concernent la même adresse source IPv4, [73](../ipv4.psv#L73) et [135](../ipv4.psv#L135). Les deux autres portent sur la création d’une entrée à réception d’une sollicitation [IPv6 75](../ipv6.psv#L75) et le plancher de date [NTP 57](../ntp.psv#L57).
- [IPv4 109](../ipv4.psv#L109) sort du rôle avec une seule passerelle connue. L’écart 107 sur la gestion de plusieurs passerelles demeure. [NTP 56](../ntp.psv#L56) devient une limite à la charge de l’exploitant.

## Réception IPv4 corrigée

| Contrôle | Constat initial | Résultat après correction |
|---|---|---|
| TTL reçu · [18 et 77](ipv4.md) | Le filtre éliminait le TTL nul et les anciens témoins attendaient ce rejet. | Le [client](../../../../rtl/tests/support/ipv4_client_delivery.rs) et le [serveur](../ipv4/mii.csv) acceptent les TTL zéro et un quand le reste du datagramme est valide. TTL émis de 64. [RFC 1122 §3.2.1.7](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.1.7). |
| Source IPv4 · [73 et 135](ipv4.md) | Le masque manquait au récepteur pour reconnaître la diffusion dirigée locale. | Rejet silencieux par le [filtre commun](../../../../rtl/src/ip_rx32.rs#L150) avant ICMP et UDP. Les sources individuelles locales et distantes restent admissibles. [RFC 1122 §3.2.1.3](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.1.3) et [§4.1.3.6](https://www.rfc-editor.org/rfc/rfc1122.html#section-4.1.3.6) complétés par la [RFC 3021 §3.1](https://www.rfc-editor.org/rfc/rfc3021.html#section-3.1). |

La [qualification hors carte](../ipv4/README.md) établit ces quatre fiches, auparavant une limite et trois écarts. La portée du masque reste locale. Aucun changement de R04 à R06.

**Complément de qualification.** Le [premier réglage](../cold/README.md) ferme le point technique du démarrage France. La fiche NTP 57 devient limitée. En [ICMPv4](../icmp4/README.md), la citation (85) devient applicable et établie, les interdictions (87) restent établies. Les deux renvois sur les destinations inaccessibles (88 et 127) sont établis dans le profil. Le problème de paramètre (95) et l’interface de commande (125) deviennent limités. Le retour quand praticable (123) reste limité.

## Décisions de conformité

| Sujet | Conclusion et conséquence pour la v1 |
|---|---|
| [K1 à K4](../kod/README.md), [E1 et E2](ntp.md#entrelacement) | Clôtures maintenues dans le profil à adresses distinctes et sous les hypothèses de progression TX. Les dates mesurées sont conservées. Pendant une seconde répétée, le repli classique évite de promettre une unicité globale. |
| [D1 à D3](ntp.md#heure-discipline-et-démarrage) | Clôture fonctionnelle maintenue. Seuil de 128 ms, saut en service après confirmation, invalidation des mesures et revalidation. Après PANIC, deux corrections admissibles consécutives de même génération permettent la reprise autonome. Les restrictions DENY, RSTR et RATE survivent au saut. L’arrêt avec journal et le redémarrage identique à froid ne sont pas établis. |
| [X1 et X2](../extensions/README.md) | Clôture maintenue. En clair, la charge NTP du serveur mixte doit faire exactement 48 octets. Les extensions signées sont traitées dans les formats qualifiés. Une extension en clair, même valide, peut donc rester sans réponse. |
| [ICMP](../icmp/README.md), [DAD](../../r02-nd6-20270101/dad/README.md), [cache](../../r02-nd6-20270101/cache/README.md) et [NUD](../../r02-nd6-20270101/nud/README.md) | Clôtures fonctionnelles maintenues. La réception des erreurs est vérifiée jusqu’aux registres internes. Le DAD est qualifié avec des amonts IPv4. Le cache et la joignabilité du client sont vérifiés avec des amonts IPv6 et le DAD désactivé. La combinaison est interdite à la génération. |
| [R04 à R06](../../r02-20261231/README.md#limites-de-la-v1) | Les 33 fiches P2 restent publiées. Réassemblage et expirations, options IPv4 avancées et parcours des extensions IPv6 sont différés. AH et ESP restent hors périmètre. Aucun report supplémentaire. |

### Portée à arrêter avant clôture

1. **Discipline NTP.** Le choix fonctionnel de D1 ne règle pas [NTP 9](../ntp.psv#L9). La [RFC 5905 §2](https://www.rfc-editor.org/rfc/rfc5905.html#section-2) exige l’identité des sorties si les algorithmes sont remplacés. La sélection, le filtre et le servo spécialisés produisent des trajectoires différentes. Pour conserver ces choix, limiter explicitement la revendication aux échanges et au comportement du profil publié, avec cet écart visible. Si l’identité reste requise dans le profil, corriger la discipline et démontrer l’équivalence. Pour [NTP 19](../ntp.psv#L19), distinguer aussi les mesures invalidées après saut des restrictions KoD conservées. Justifier leur maintien dans la portée retenue ou démontrer le redémarrage complet.
2. **Réseau administré.** Statuer sur les [limites IPv4](ipv4.md#limites-nécessitant-une-décision-de-portée) et les [hypothèses IPv6](ipv6.md). Adresse et MAC uniques gérées sur site, absence de détection locale des conflits IPv4, passerelle statique sans redirection, diagnostics et émission d’erreurs ICMP restreints, multicast livré sans rapport MLD, aucun retour local des sondes DAD et MAC du dernier saut utilisable en retour. Pour [IPv4 123](../ipv4.psv#L123), établir quand le retour d’une erreur est praticable et permis. La seule absence d’émetteur ne justifie pas le silence. Le maintien d’IPv4 en cas de doublon IPv6 et l’absence de journal restent à justifier selon l’origine de la MAC. Toute obligation qui s’applique encore au service retenu exige une preuve ou une correction.
3. **Ports et exploitation NTP.** [NTP 21](../ntp.psv#L21) réserve 4 096 valeurs de port par association pour obtenir quatre ensembles disjoints sans allocateur partagé, au prix d’une plage réduite. Valider cette portée. Pour [NTP 57](../ntp.psv#L57), confirmer la date de génération et la supervision des amonts. Le plancher s’applique à l’acquisition et ne contraint pas le saut confirmé D1.

Les [conditions d’exploitation](ntp.md#exploitation-et-rôles-restants) restent à confirmer par site. Quatre adresses différentes ne garantissent ni quatre références indépendantes ni une politique UTC commune. Le dépôt ne démontre pas les autorisations d’usage, la supervision, les restrictions d’accès, la rotation des clés ou les procédures de mise à jour.

## Traçabilité

Base Git `83143b8` sur `opt/limiter-timing` avec les modifications locales. La revue initiale s’appuyait sur les [empreintes NUD](../../r02-nd6-20270101/nud/inputs.sha256), 1 142 tests Rust et les [64 comparaisons sur 974 bancs](../../r02-nd6-20270101/nud/cosim.csv). Les [215 bancs IPv4](../ipv4/cosim.csv) concernent la correction du TTL et du masque. Les [nouvelles empreintes](../icmp4/inputs.sha256), le [relevé R01 de 195 fichiers](../../rfc-20261230/snapshot.txt), les [1 152 tests Rust dont 314 résultats RFC](../tests.csv), les [33 bancs ciblés](../icmp4/cosim.csv) et les [200 entrées MII](../icmp4/mii.csv) concernent la date initiale et les erreurs ICMPv4.

La relecture initiale a réutilisé les résultats existants. La correction IPv4 a donné lieu à une [campagne distincte](../ipv4/README.md#rejeu-hors-carte). Les [33 textes figés](../../rfc-20261230/sources.sha256) permettent la vérification locale depuis la racine du dépôt.

```sh
python3 docs/reports/r02-20270101/registre.py out/rfc-20261230/sources
python3 docs/reports/rfc-20261230/matrix.py --sources out/rfc-20261230/sources --html out/rfc-20261230/html
```

Pour clore le P0, faire relire les preuves et les décisions modifiées contre les fiches concernées. Les mesures physiques restent séparées dans la [roadmap](../../../feature-roadmap.md#reste-à-clore-en-r02).
