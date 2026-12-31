# S01 — Concurrence entre sondage amont et réponse du serveur

**Sur 32 scénarios identiques, le nombre de réponses dont T3 s’écarte de plus de 100 ns du SFD confirmé passe de 16 à zéro.** Les deux versions livrent chacune 32 sondes, 32 réponses de service et 16 échos intacts. Dans quatre cas, la réponse passe désormais avant la sonde, ce qui décale son départ de 12,32 à 14,68 µs. Les 28 autres cas conservent leurs deux instants de départ.

| Profil compact | T3 − SFD TX confirmé | T3 − SFD aux broches | T1 − SFD aux broches |
|---|---:|---:|---:|
| v2, réservation des réponses signées vis-à-vis du trafic de contrôle | −9 145,821 à +25,146 ns | −9 145,003 à +26,906 ns | +0,772 à +1,922 ns |
| v3, prise en compte des sondes UDP | −25,844 à +25,146 ns | −25,003 à +26,906 ns | +0,744 à +1,922 ns |

Les deux versions donnent un écart de T2 au SFD RX de −7,235 à −7,032 ns. Le champ Transmit de la sonde est un nonce. Le T1 utilisé pour la comparaison est celui effectivement inscrit en RAM après confirmation du départ.

## Pourquoi la prédiction manquait la sonde

Le serveur émet le mot de l’octet 40 de la réponse à partir de la prédiction du cycle précédent. À 50 MHz, ce calcul précède le gel de T3 de 20 ns. La file estimée prend en compte une trame dès la production du dernier mot de son FCS. Dans v2, la réservation du serveur signé bloque les nouvelles demandes de contrôle aux deux arbitres IP. Les deux flux NTP restent admissibles côté UDP.

**Sonde déjà engagée.** Dans `duel` en IPv4 clair, v2 accorde la sonde 960 ns avant le gel de T3. Le dernier mot FCS de cette sonde tombe sur le front du gel, 20 ns après la prédiction. Avec un écho en cours, l’écart de T3 atteint −9 136,274 ns. Dans v3, le routeur retarde le corps de la réponse en fonction du temps restant sur un délai de 64 cycles pour une sonde en clair. Son dernier mot FCS précède désormais la prédiction de 500 ns. L’écart tombe à −16,298 ns pour la même latence de 132,166 µs.

**Dépassement entre familles.** Dans `overtake` à la phase TX de 8 ns, la réponse IPv6 signée a obtenu l’arbitre UDP 180 ns avant le gel. En v2, l’arbitre IPv4 accorde la sonde 180 ns après le gel pendant la réservation. Son dernier mot FCS arrive 1 160 ns après le calcul de T3. Le MAC valide la sonde 2 340 ns avant la réponse dont le serveur termine la signature. En v3, le client attend la fin de la réservation de 160 cycles. Le MAC valide la sonde 500 ns après la réponse serveur.

| Trafic | Latence SFD RX vers SFD TX v2 → v3 | Erreur T3 v2 → v3 | Retard supplémentaire du SFD de la sonde |
|---|---:|---:|---:|
| Sans écho | 25,206 → 18,446 µs | −6 754,650 → +5,355 ns | 14,680 µs |
| Avec écho | 132,166 → 123,046 µs | −9 095,762 → +24,214 ns | 12,320 µs |

Avec l’écho, le gain de 9,12 µs pour le serveur correspond aux 114 octets de la sonde sur le fil. Le retard de 12,32 µs pour le client correspond aux 154 octets de la réponse IPv6 signée. Chaque durée inclut le FCS, le préambule avec SFD et l’intervalle intertrame.

## Corpus et portée

- Les 26 cas de base [v2](v2.csv) et [v3](v3.csv) combinent dix collisions et seize témoins. Dans `early`, la sonde est déjà prise en compte lors de la prédiction. Dans `late`, la réponse du serveur atteint le MAC en premier.
- Les quatre cas `edge` [v2](v2-edge.csv) et [v3](v3-edge.csv) vérifient que l’accord UDP client et la prise des métadonnées serveur tombent exactement sur le même front, en IPv4 signé et en IPv6 clair, avec et sans écho.
- Les deux cas `overtake` à phase TX de 19 ns [v2](v2-phase19.csv) et [v3](v3-phase19.csv) reproduisent le changement d’ordre. L’écart avec écho passe de −9 145,821 à −25,844 ns.
- Hors de ces 32 comparaisons, le [profil complet v2](v2-full.csv) reproduit les dix collisions de base à l’identique.

Ces instants ont été choisis pour déclencher la concurrence. Ils ne donnent ni une fréquence de défaut ni une borne générale. Le sondage sort en IPv4 clair. L’essai couvre un seul sondage à la fois, sans réponse de l’amont, arrêt du PHY, saut d’horloge pendant la mesure ni changement de génération. Restent à vérifier les sondages signés et IPv6, les accords multiples, la progression sous demandes continues et la tenue du délai prévu quand une trame déjà engagée bloque longtemps le chemin TX.

## Banc

Le [pilote](collision.py) complète le banc MII Arty avec une [séquence de résolution et de mesure](collision.svh). Chaque essai redémarre avec la strate 2 préchargée, LI 0 et une date hors fin de mois. Le client trouve la table ARP vide et émet une requête Ethernet pour la passerelle. Le banc lui répond par les broches MII simulées. Il avance une seule fois l’accumulateur avant la salve mesurée pour placer l’échéance du prochain essai de résolution à `countdown` cycles de 100 MHz. Cette avance synthétique raccourcit le délai d’amorçage. Ensuite, le client déclenche lui-même le nouvel accès ARP puis le sondage du premier amont français. L’accumulateur et les cinq horloges progressent à cadence normale pendant les mesures. Le banc n’impose aucune requête interne, décision d’arbitrage ou confirmation.

Les modes `n4`, `s4`, `n6` et `s6` correspondent aux réponses serveur en clair ou signées sur les deux familles. Quand `echo` vaut 1, une requête ICMPv6 de 1 452 octets de données précède immédiatement la requête NTP. Le banc ajoute alors 12 304 cycles au délai initial pour conserver le décalage relatif du sondage. Il vérifie les FCS, les checksums UDP, l’écho complet, le nonce du client, l’origine NTP, la signature CMAC recalculée par OpenSSL, l’association de chaque confirmation à sa trame et la vidange du chemin TX. Aucun paquet ne quitte le simulateur.

Les colonnes `*_grant_minus_t3_ns` comparent les accords UDP au gel de T3. `reserved_at_poll` et `reserved_at_t3` relèvent le signal de réservation sur ces deux instants. `queued_cycles` donne la file estimée au cycle de prédiction. `poll_body_minus_prediction_ns` rapporte la date du dernier mot FCS de la sonde à ce même cycle. `poll_commit_minus_server_ns` est négatif si la sonde entre la première dans le MAC.

La colonne `latency_ns` relie les SFD RX et TX de la requête de service en décomposant le délai autour du commit. `poll_sfd_minus_rx_ns` rapporte le SFD de la sonde au même SFD RX. `confirm_minus_poll_sfd_ns` mesure le retour de la confirmation vers le client. `t3_error_ns` soustrait à T3 le SFD TX confirmé et corrigé. Les colonnes `*_pin_ns` comparent les horodatages à l’heure extrapolée depuis le dernier préchargement de l’accumulateur aux fronts SFD lus sur les broches simulées.

## Rejeu

Définir `d` avec le répertoire de ce rapport et `top` avec le Verilog compact v3 du profil Arty France à quatre amonts et 1 024 clés synthétiques. Le pilote utilise Python 3.10 ou plus récent, OpenSSL et Icarus Verilog.

```bash
set -euo pipefail
work=$(mktemp -d)
python3 -B "$d/collision.py" "$top" "$work/base" --max-error-ns 100 | diff -u "$d/v3.csv" -
python3 -B "$d/collision.py" "$top" "$work/edge" --cases edge --max-error-ns 100 | diff -u "$d/v3-edge.csv" -
python3 -B "$d/collision.py" "$top" "$work/shift" --phase 19 --cases overtake --max-error-ns 100 | diff -u "$d/v3-phase19.csv" -
```

Pour une référence v2 conservée localement, retirer `--max-error-ns 100` et comparer aux trois fichiers `v2*.csv` correspondants. Le profil complet v2 se rejoue avec `--cases duel overtake`. Pour tester une future correction au seuil de 100 ns, retirer les comparaisons aux CSV.

| Verilog testé | SHA-256 de `arty_top.v` |
|---|---|
| v2 compact | `d0b30a9687b251ed47cb7984bcaa006bd7043a61345982476453042e46e91add` |
| v2 complet | `c87e6c9074344c32eea3ea48471ba0224b4b1c4ee7f577665b8f55895ec0c6ba` |
| v3 compact | `fd07ffaf28564923782b04da85f5f154b85b54f78a65e3ae0e007c819d9618ab` |
