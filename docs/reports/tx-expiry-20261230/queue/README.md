# T3 avant validation de la trame

**Deux attentes différentes traversent la reprise de TX.** La première concerne une réponse dont T3 est déjà fixé lorsque TX s’arrête. Le [magasin](../store/README.md) peut la supprimer à la validation. La seconde concerne une réponse préparée après la reprise alors que le dernier mot d’une trame précédente attend encore. Dans ce cas il manque du temps de transmission dans le calcul de T3.

## S02 · Durée de reprise

Le [banc de rafales](train.py) décode séparément les octets livrés au MAC, les quartets sur les broches MII et les confirmations. Il compare le contenu, le FCS, le checksum UDP, la signature, les identifiants retirés et l’intervalle entre créneaux. Chaque série comprend un témoin et quatre suspensions de 10, 40, 75 et 100 µs. Les deux premières commencent par un écho IPv4 ou IPv6 et comportent douze réponses NTP et deux échos. La troisième commence par du NTP et comporte seize réponses et un écho. Le trafic est local au simulateur.

| 15 essais, 240 créneaux | NTP complets | NTP annulés | Confirmations avec 25 échos et 15 ARP | Pire écart absolu des réponses émises |
|---|---:|---:|---:|---:|
| [Sans délai de reprise](v5.csv) | 137 | 63 | 177 | 636,559 ns |
| [Avec 400 cycles SYS](v6.csv) | 133 | 67 | 173 | 25,379 ns |

L’ancien prototype v5 et le témoin v6 avec le délai désactivé sur une copie de simulation donnent le même CSV. Le [rapprochement](recovery.py) vérifie que les 200 réponses préparées restent identiques entre v6 et ce témoin, jusqu’au contenu du paquet, aux dates et à l’écart interne. Seules [quatre décisions](recovery.csv) changent.

| Série, pause et requête | Profil | T3 figé par rapport à la reprise | Validation par rapport à la reprise | Erreur sans délai |
|---|---|---:|---:|---:|
| echo6, 40 µs, 6 | IPv4 signé | −573 ns | +2 867 ns | −636,559 ns |
| ntp, 100 µs, 10 | IPv6 signé | −353 ns | +3 187 ns | −415,836 ns |
| echo4, 40 µs, 6 | IPv4 clair | +2 007 ns | +2 847 ns | +3,492 ns |
| ntp, 40 µs, 5 | IPv4 clair | +2 007 ns | +2 847 ns | +4,424 ns |

Les deux premières réponses ont traversé la suspension entre T3 et la validation. Les 4 µs retenues couvrent les 3,54 µs observées entre ces deux événements sur la réponse IPv6 signée. Ce choix conservateur écarte aussi deux réponses précises. Aucun délai fixe observé ici ne borne une attente arbitraire en aval. Le délai démarre sur la détection dans SYS, quelques fronts après le retour de l’horloge TX.

## S01 · Trame précédente absente du calcul

Le [banc de saturation](backlog.py) suspend TX de 72 368 à 497 368 ns, après validation d’une réponse IPv4 en clair. Cette réponse est annulée. Trois échos ICMP de 1 452 octets de données, IPv4, IPv6 et IPv4, précèdent les demandes 5 à 8. Les quatre réponses sont intactes et confirmées. La simulation sans pause donne au pire 23,982 ns d’écart. Après les 425 µs d’arrêt, les quatre T3 du candidat ont plus de 9 µs d’avance.

| Événement du [candidat scindé](backlog.csv) | Date en ns |
|---|---:|
| Fin de la pause | 497 368 |
| Acceptation des métadonnées de la réponse 5 | 531 055 |
| Échantillonnage de la prédiction de T3 | 531 235 |
| Transfert du mot à l’octet 40 | 531 255 |
| Acceptation du dernier mot FCS du troisième écho | 533 875 |
| Acceptation du dernier mot FCS de la réponse 5 | 544 755 |
| Validation dans le magasin | 551 065 |
| Lancement du SFD de la réponse 5 | 873 228 |

Le [serveur](../../../../rtl/src/ntp_server32.rs) utilise la prédiction enregistrée au front NET qui précède le transfert. Le [calendrier](../../../../rtl/src/tx_schedule.rs) ajoute le temps fil seulement quand le bloc Ethernet présente une longueur non nulle à la fin de la trame. Le troisième écho arrive 2 640 ns après le calcul. Ses 1 494 octets avant FCS, quatre de FCS, huit de préambule et SFD et douze d’intervalle représentent 1 518 × 80 ns, soit 121 440 ns. Cela explique les 121 417,223 ns d’avance à 22,777 ns près.

Dans les CSV, `queued_net` est une observation au transfert du mot 40, un cycle après le calcul. `full_sys` cumule les fronts système où le magasin était plein depuis le début de la simulation. Les 13 379 observations à la réponse 5 ne représentent pas nécessairement une attente continue. `missing_fcs` compte les fins des trames antérieures arrivées au front du transfert ou plus tard. `slot_ns` date le lancement interne, y compris pour la réponse annulée. Une erreur négative indique un T3 en avance sur la date du SFD confirmée.

## S01 · Comparaison des admissions

Toutes les variantes ci-dessous, sauf la première, sont des modifications sur des copies temporaires du Verilog. Les quatre colonnes indiquent l’écart T3 moins SFD confirmé en nanosecondes après les 425 µs d’arrêt.

| Admission | 5 · IPv6 signé | 6 · IPv4 clair | 7 · IPv4 signé | 8 · IPv6 clair |
|---|---:|---:|---:|---:|
| [Candidat](backlog.csv) | −121 417,223 | −12 318,604 | −9 098,323 | −19 838,335 |
| File sous 16 384 cycles | −121 417,223 | +1,630 | +21,653 | −10 718,126 |
| File sous 12 288 cycles | −121 417,223 | +2,328 | +22,352 | −10 717,195 |
| File sous 8 192 cycles | +23,516 | −12 316,741 | +23,283 | −10 716,496 |
| [Attente de 48 cycles seule](spacing.csv) | −121 417,223 | −12 318,604 | −9 098,323 | −19 838,335 |
| Sous 8 192 cycles et attente de 48 cycles | +23,516 | +3,260 | +23,283 | +3,492 |
| [Suivi des fins de trame](feedback.csv) | +21,653 | +1,397 | +21,420 | +1,630 |

Le seuil s’applique à `lat.remaining` lors de la prise des métadonnées. L’attente supplémentaire de 48 cycles NET, soit 960 ns, démarre au dernier mot de charge utile de la réponse précédente. Le seuil seul laisse passer des réponses en cours de sérialisation vers le bloc Ethernet. L’attente seule ignore les échos engagés. La combinaison des deux réussit sur ce stimulus, au prix d’une prise retardée de 177,44 µs pour la demande 5.

Le [modèle expérimental](feedback.py) compte en NET les trames engagées à cinq entrées en plus de la réponse locale. Il incrémente le compteur à la prise d’une réponse, aux accords UDP pour les deux sondes amont, aux accords IP des deux flux de contrôle et à la prise ARP par l’arbitre Ethernet. Les accords simultanés sont additionnés. Il décrémente au dernier mot accepté en sortie FCS, abandon compris. Le calendrier du candidat reste inchangé. Le modèle autorise une nouvelle réponse lorsque le compteur est nul et qu’aucun autre flux ne prend un accord au même front.

La première admission se décale de 2,84 µs à 533 895 ns, un cycle après le FCS du troisième écho. Les quatre créneaux de départ et les quatre validations restent aux mêmes dates. La comparaison sans suspension reproduit toutes les dates et erreurs du candidat.

Le balayage de six autres durées confirme la différence entre le [candidat](sweep-baseline.csv) et la [copie avec suivi](sweep-feedback.csv). À 250 et 300 µs, le magasin ne se remplit pas et les deux profils restent sous 23 ns. À 350, 400, 500 et 550 µs, les 16 réponses émises du candidat dépassent 100 ns. Avec le suivi, les 16 restent à 21,653 ns au plus. Les dates de validation et de lancement concordent entre les deux séries.

Les [95 trames mixtes et 32 cas de concurrence avec une sonde](deltas.csv) gardent les mêmes latences SFD à SFD et les mêmes dates de départ des sondes relativement à la réception. Les erreurs de T3 des 104 réponses NTP restent sous 26 ns. Le [rejeu](traffic.sh) utilise le même stimulus. Dans les quatre cas de simultanéité, le banc d’origine exige que les deux accords soient simultanés. Il échoue dès la première comparaison, à 73 575 ns pour le serveur contre 72 595 ns pour la sonde. Le [contrôle expérimental](edge.py) vérifie que les deux offres coïncident et que les métadonnées sont acceptées exactement un cycle après le dernier mot FCS de la sonde. Les autres contrôles sont conservés. Les 15 rafales de reprise reproduisent [le même CSV](v6.csv). Les [57 essais d’entrée en garde de fin de mois](../../tx-guard-20261230/entry.csv) sur le compact reproduisent aussi le CSV de référence, y compris les annulations lors du transfert du corps et de la signature.

**Limites avant intégration.** Le compteur suppose que chaque accord aboutit à exactement une fin de trame, y compris si le paquet est rejeté en amont du FCS. Vérifier ce contrat ou ajouter une restitution lors de chaque abandon. L’absence de compte en souffrance à la fin de ces traces ne démontre ni l’équité sous trafic continu, ni l’absence de dépassement par une trame accordée après la prise, notamment ARP. La réservation existante reste bornée. Évaluer les flux en attente, l’entrelacement, les cas de reset et les collisions avec des sondes signées avant de modifier le routeur.

## Rejeu

Utiliser les variables du [rejeu du lot](../README.md) et le dossier `$work/traffic` produit par le rejeu ordinaire. Chaque commande utilise un dossier distinct. `--recheck` permet ensuite de relire les journaux d’une série avec les mêmes arguments. Les essais de seuil et d’espacement ne modifient jamais le Verilog source.

```bash
q="$d/queue"
python3 "$q/train.py" "$top" "$work/trains" | diff -u "$q/v6.csv" -
python3 "$q/train.py" "$top" "$work/control" --disable-recovery | diff -u "$q/v5.csv" -
python3 "$q/recovery.py" "$work/control" "$work/trains" | diff -u "$q/recovery.csv" -
python3 "$q/backlog.py" "$top" "$work/load" | diff -u "$q/backlog.csv" -
python3 "$q/backlog.py" "$top" "$work/gap" --guard 48 --thresholds 0 8192 | diff -u "$q/spacing.csv" -
trial="$work/trial.v"
python3 "$q/feedback.py" "$top" "$trial"
python3 "$q/backlog.py" "$trial" "$work/feedback" --thresholds 0 | diff -u "$q/feedback.csv" -
holds=(250000 300000 350000 400000 500000 550000)
python3 "$q/backlog.py" "$top" "$work/sweep" --thresholds 0 --holds "${holds[@]}" | diff -u "$q/sweep-baseline.csv" -
python3 "$q/backlog.py" "$trial" "$work/sweep-trial" --thresholds 0 --holds "${holds[@]}" | diff -u "$q/sweep-feedback.csv" -
python3 "$q/train.py" "$trial" "$work/trial-trains" | diff -u "$q/v6.csv" -
bash "$q/traffic.sh" "$trial" "$work/trial-traffic"
python3 "$q/compare.py" "$work/traffic" "$work/trial-traffic" | diff -u "$q/deltas.csv" -
python3 "$work/trial-traffic/docs/reports/tx-guard-20261230/entry.py" "$trial" "$work/trial-entry" | diff -u "$d/../tx-guard-20261230/entry.csv" -
```
