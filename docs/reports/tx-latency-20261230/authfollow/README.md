# S01 — Réponse suivante après une sonde IPv6 de 197 cycles

Le [cas IPv6 signé](../authpoll/README.md) dépasse de cinq cycles le budget de 192 cycles de l’arbitre. **La décision de servir la requête suivante peut tomber dans ces cinq cycles. Dans les 40 essais, sa prédiction de T3 intervient au moins quatre cycles après la fin du FCS de la sonde**, soit 80 ns de marge à 50 MHz.

## Chronologie

Le [pilote](follow.py) reprend le profil public IPv6 signé du banc précédent et reproduit le cas `overtake`. La première requête, en IPv6 avec CMAC, occupe 130 octets Ethernet avant FCS. À 100 Mbit/s, les 4 octets de FCS, les 12 octets d’intervalle et les 8 octets de préambule et SFD suivants portent l’écart minimal entre SFD RX à 12 320 ns. Le banc vérifie cet écart sur les broches MII simulées. Il ajoute au besoin des demi-octets d’attente de 40 ns chacun.

Le cycle zéro est l’accord UDP de la sonde amont signée. UDPv6 termine la première réponse au cycle 14 et prend la sonde au cycle 15. Son dernier mot FCS atteint la file TX au cycle 197. Les trames sortent dans l’ordre première réponse, sonde, seconde réponse.

| Seconde requête à intervalle minimal | Décision | Métadonnées | Attente restante | Prédiction T3 | Marge après FCS |
|---|---:|---:|---:|---:|---:|
| IPv4 clair `n4` | 171 | 173 | 19 | 201 | 4 |
| IPv6 clair `n6` | 252 | 254 | 0 | 263 | 66 |
| IPv4 signé `s4` | 372 | 374 | 0 | 383 | 186 |
| IPv6 signé `s6` | 453 | 455 | 0 | 464 | 267 |

Les [traces](timeline.txt) comparent deux cas IPv4 en clair. Avec 11 demi-octets supplémentaires, la décision arrive au cycle 193 et les métadonnées au cycle 195. Le budget est épuisé. La préparation des dix premiers mots NTP laisse encore neuf cycles avant l’enregistrement de T3 au cycle 204. Le premier mot de T3 apparaît au cycle 205, à l’octet 40 de la réponse (`COL FREEZE`). Dans toutes les traces à budget inchangé, le cycle de prédiction vaut `max(192, meta_cycle) + 9`.

## Résultats et limites

Chaque phase TX ([8 ns](results.csv) et [19 ns](shifted.csv)) comporte les quatre modes à intervalle minimal, puis six écarts supplémentaires de 8 à 13 demi-octets pour le mode IPv4 clair. Chaque essai est rejoué avec et sans écho ICMPv6 préalable de 1 452 octets utiles. Le banc contrôle les trames, FCS, sommes UDP, signatures avec OpenSSL, T1 en RAM associé au bon nonce, T2 des deux réponses et leurs T3. Le T3 de la seconde réponse s’écarte de −46,333 à +25,146 ns du SFD confirmé et de −45,490 à +26,879 ns du SFD sur les broches simulées. T1 se situe de +0,744 à +1,831 ns du SFD de la sonde. À intervalle minimal et phase 8 ns, la latence de la seconde réponse passe de 30,766 à 135,366 µs avec l’écho.

Les [témoins](controls.csv) modifient seulement le budget de sonde signée IPv6 dans deux copies du Verilog simulé et adaptent le contrôle associé. À 188 cycles, la prédiction au cycle 197 tient compte de la sonde. À 187, la prédiction au cycle 196 omet sa durée complète et T3 est en avance de 12,315 à 12,316 µs. La latence sur les broches reste identique. Ce contrôle vérifie la sensibilité du banc. Il ne justifie aucune réduction du budget de 192 cycles.

La mesure concerne une sonde isolée, deux phases TX et les intervalles indiqués. Elle ne borne ni un blocage arbitraire du chemin TX, ni plusieurs sondes simultanées. Aucun trafic physique ni bitstream n’intervient.

## Rejeu hors ligne

Depuis la racine du dépôt, définir `top` et `donor` comme dans la [procédure du profil public](../authpoll/README.md#rejeu-hors-ligne). Le pilote vérifie le SHA-256 du profil IPv6 instrumenté avant tout changement de budget. Utiliser Python sans optimisation pour conserver les assertions.

```bash
set -euo pipefail
d=docs/reports/tx-latency-20261230/authfollow
work=$(mktemp -d)
python3 -B "$d/follow.py" "$top" "$donor" "$work/base" | diff -u "$d/results.csv" -
python3 -B "$d/follow.py" "$top" "$donor" "$work/phase" --phase 19 | diff -u "$d/shifted.csv" -
python3 -B "$d/follow.py" "$top" "$donor" "$work/controls" --controls | diff -u "$d/controls.csv" -
for n in 0 11; do
    echo "extra_nibbles=$n"
    grep -E '^(EV [0-9]+ (rx_sfd|tx_sfd|done)|COL (POLL|UDP6|LAST6|BODY|FREEZE|AHEAD))' "$work/base/192/n4-0-$n.log"
done | diff -u "$d/timeline.txt" -
```
