# D02 — Collision entre le calcul de fréquence et la seconde intercalaire

Le [pilote](replay.py) extrait le câblage et les modules du profil scindé à quatre amonts. Le [banc](bench.sv) fait fonctionner les trois horloges, les files et les traversées de commande, de temps et de statut. Le générateur remplace le client à l’écriture du canal `Sample` à 50 MHz. Les quatre sources synthétiques de strate 1 ont le même décalage et fournissent quatre observations chacune. T4 est lu sur l’horloge du réseau. Le reset et les échantillons sont les seules entrées pilotées en dehors des horloges. Le banc n’écrit aucun registre interne.

1. Depuis le démarrage à zéro, la première majorité provoque le saut normal de `NSET` vers une date proche du 1ᵉʳ juillet 2015 à 00 h UTC (3 644 697 600 secondes NTP).
2. À l’époque 1, une nouvelle majorité annonce LI 1 ou LI 2 et un décalage de +2 000 000 unités de 2⁻³² s (environ 466 µs). Le calendrier et `LeapApply` commandent eux-mêmes le recul d’une seconde au début du nouveau jour ou l’avance d’une seconde au début de la dernière seconde du mois. La suppression est un scénario synthétique. Un décalage de quatre ticks à 100 MHz du premier saut déplace la frontière d’un cycle à 25 MHz, sans changer le nombre de cycles de traitement.
3. À l’époque 2, le banc propose le décalage opposé et maintient l’avertissement LI. Il exige une nouvelle sélection avant la reprise de la synchronisation, une strate 2, un RefTS de la bonne seconde et aucune nouvelle annonce de la frontière consommée. Un témoin sans avertissement traverse la frontière sans saut supplémentaire.

## Résultats

La [référence avant correction](before.csv) continue d’envoyer le premier trim positif après la commande dans 28 des 36 essais avec saut. Au retour, le calcul du terme intégral franchit la discontinuité de l’horloge dans les 36 cas. Sur le [candidat](after.csv), la notification de saut parvient au servo au front suivant, même si la commande a coïncidé avec FIN2. Le trim des nouvelles commandes se rabat sur la fréquence apprise, ici nulle. Un trim déjà envoyé dans la file ou présent dans les deux étages du compteur peut encore terminer sa propagation. Le banc compte les fronts correspondants à 100 MHz.

| Cas | Essais | Ancien trim envoyé après la commande, avant puis après correction | Fréquence après reprise, avant puis après correction | Trim final, avant puis après correction |
|---|---:|---|---|---|
| Insertion, LI 1 | 18 | 10 puis 0 | −671 088 puis 0 | −1 342 176 puis −671 088 |
| Suppression, LI 2 | 18 | 18 puis 0 | −10 485 puis 0 | −681 573 puis −671 088 |
| Témoin, LI 0 | 2 | Aucun saut après acquisition | 0 puis 0 | +671 088 dans les deux versions |

Lors d’une collision exacte avec FIN2, le premier trim ne doit jamais parvenir à l’accumulateur. C’est vérifié dans les quatre cas. À l’inverse, pour les commandes décalées de +1 et +5 cycles, les quatre ou vingt fronts à 100 MHz où l’ancien trim reste visible sont attendus. La fréquence et le trim sont exprimés en unités de 2⁻⁶⁴ s par tick à 100 MHz. Pour un décalage de 2 000 000 et un exposant de sondage de 6, le terme proportionnel seul vaut ⌊2 000 000 × 720 575 940 / 2³¹⌋ = 671 088.

| Phase de 100 MHz | Application du saut | Première observation réseau de la nouvelle époque | Retour au servo à 25 MHz |
|---:|---:|---:|---:|
| 0 ns | 90 ns | 220 ns | 8 cycles |
| 3 ns | 83 ns | 200 ns | 7 cycles |

Les chronologies du saut et de la reprise du statut sont identiques dans les deux versions. Le [pilote de mutation](mutate.py) vérifie séparément la corruption de la génération notifiée au servo, un bit de la commande de saut, l’absence du contrôle d’époque réseau et la réactivation de l’annonce déjà consommée. Les [quatre mutations](mutations.txt) déclenchent le diagnostic attendu lors d’une insertion en FIN2, phase de 3 ns.

## Lecture des traces

Les 38 essais couvrent deux phases de l’horloge rapide, alignée ou retardée de 3 ns. Pour chacun des deux avertissements, les neuf positions balayant le calcul sont repérées par rapport à FIN2 théorique, 56 fronts de 25 MHz après l’admission pour un poll de 6. Le banc vérifie la position effective sur le RTL. La colonne `phase` indique l’état au front de commande, de 1 à 5 pour MUL1, SHR, MUL2, FIN et FIN2, 0 pour le repos.

- `apply_ns` et `alarm_ns` vont du front de commande à 25 MHz au front d’application dans l’accumulateur et au premier front réseau qui consomme la nouvelle époque. Le banc vérifie chaque incrément à 100 MHz, y compris les deux étages de préparation du trim et les impulsions. Dès cette nouvelle époque réseau, le statut reste en alarme jusqu’à la reprise sur mesure fraîche.
- `return_cycles` compte les fronts de 25 MHz entre la commande et la lecture de la nouvelle époque par le servo. Les `positive_cycles` comptent les fronts de 25 MHz avec le premier trim positif. Les `late_cycles` comptent ceux qui suivent strictement la commande. `fast_positive_cycles` compte le même trim sur les fronts à 100 MHz. Si la commande intervient après FIN2, la fraction antérieure ou simultanée à la commande est normale.
- `relock_ns` dépend du rythme d’injection des observations synthétiques. Cette durée ne prédit pas le temps de reprise NTP sur carte. Les compteurs de saut incluent le saut initial de `NSET`. Les tests ne couvrent ni le transport des requêtes amont ni une seconde physique entière après l’insertion. Le maintien du même vote éprouve le blocage du réarmement au retour du quorum.

## Rejeu

Depuis la racine, définir `before` et `top` avec les chemins des Verilog avant et après correction. Les deux profils compacts ont quatre amonts et 1 024 clés synthétiques. Le banc utilise Icarus Verilog et Python 3.10 ou plus récent.

```bash
set -euo pipefail
work=$(mktemp -d)
export TMPDIR="$work"
d=docs/reports/discipline-20261230/leap
python3 "$d/replay.py" "$before" "$work/before" --before | diff -u "$d/before.csv" -
python3 "$d/replay.py" "$top" "$work/after" | diff -u "$d/after.csv" -
python3 "$d/mutate.py" "$top" | diff -u "$d/mutations.txt" -
```

## Attente du saut d’acquisition

Le [second pilote](startup.py) démarre le même circuit depuis zéro, avec un décalage initial de +1 ou −1 s et dix phases de l’horloge rapide. Il compte les cycles de synchronisation entre la première décision du servo et la première correction de la génération suivante. L’instant de commande, l’application unique du saut et la reprise sur une nouvelle majorité sont également contrôlés.

Dans la [version intermédiaire](startup-before.csv), la première décision mettait le servo en FREQ et levait le masque des corrections avant le retour de l’horloge. Le signal interne `synced` était haut pendant un cycle pour +1 s et sept ou huit pour −1 s. Les vingt essais n’ont observé aucune publication réseau prématurée. Sur le [candidat](startup.csv), les deux compteurs restent à zéro. Le masque reste actif après réception de l’heure jusqu’à une correction admissible.

Le témoin intermédiaire utilise le SHA-256 `05c4e2d4303ed2db5282916065af83fe3aa2003587a4dd3f21301ac037c35071` avec `--intermediate`. Seul le registre `need_correction` du servo diffère entre ces deux Verilog compacts. Le contrôle final fait partie de [qualify.sh](../qualify.sh).

La fenêtre calendaire est une limite distincte. Un retrait de LI 1 déjà visible au dernier cycle **avant** la seconde cible annule l’insertion. À minuit, `clock_li` revient aussi à zéro à la fermeture normale de la fenêtre. Le [contrôleur](../../../../rtl/src/client_sync.rs) honore alors une insertion déjà armée. L’essai [de retrait](../../../../rtl/tests/sync_state.rs) ne distingue pas le retrait qui deviendrait visible exactement à ce front de la fermeture normale.

## Dernier instant de retrait du vote

Les [douze essais](withdraw.csv) relient la sortie de `SyncState` à `LeapApply` sur les modules générés. Le [banc](withdraw.sv) maintient une discipline fraîche en génération 1 et fournit les sélections au port du bloc de statut. Il simule une frontière au 1ᵉʳ juillet 2015. Chaque front lent avance l’heure de 172 unités de 2⁻³² s. Les commandes de saut sont observées sans les appliquer à l’horloge du banc.

| Avance de la sélection retirant le vote | Insertion LI 1 | Suppression LI 2 |
|---|---|---|
| Témoin sans retrait (`-1` dans le CSV) | Saut | Saut |
| Front cible | Saut | Saut |
| Un front avant la cible | Saut | Annulation |
| Deux, trois ou quatre fronts avant | Annulation | Annulation |

Le front cible de LI 1 tombe à minuit. Avec un cycle d’avance, `leap_vote` vaut déjà 0 à ce front. Le contrôleur voit exactement les mêmes entrées de vote que si LI 1 était resté actif jusqu’à la fermeture de la fenêtre. La suppression LI 2 se décide une seconde plus tôt, fenêtre encore ouverte. Un retrait visible à ce moment annule la commande. Le rejeu par [qualify.sh](../qualify.sh) décrit cette différence actuelle. La politique de retrait tardif reste à préciser dans D02 avant toute modification du contrôleur.
