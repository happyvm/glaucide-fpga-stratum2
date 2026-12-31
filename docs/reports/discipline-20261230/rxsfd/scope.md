# Du SFD reçu à la capture de T2 pendant une seconde intercalaire

**Un saut pendant la traversée du SFD peut décaler T2 d’une seconde par rapport à l’horloge qui prévalait à la réception.** Dans les 48 observations de ce cas, T2 et T3 appartiennent tous deux à la nouvelle génération et le serveur répond avec LI 3, strate 16. Un client doit écarter ces réponses. Aucune paire de générations différentes ni réponse annoncée synchronisée après le saut n’a été observée sur cette grille.

## À quelle date T2 est-il lu ?

Le [pilote MII](../../../../rtl/hdl/tests/arty_channels_tb.sv) présente le dernier demi-octet `D` du SFD au front descendant RX (`launch`). Le front montant suivant (`sample`) le prélève 20 ns plus tard. Ce front est la référence de la [compensation de réception](../../../../rtl/src/rx_path.rs#L15). Les [sondes](watch.sv) reconnaissent les quinze demi-octets `5` puis `D`, et comparent le front de réception à `rsfd`.

| Événement | Depuis `sample` | Observation |
|---|---:|---|
| `ingress` | 40 ns | [Décodage des entrées enregistrées](../../../../rtl/src/mii_rx.rs#L299) puis admission de l’événement |
| `push` | 80 ns | Écriture dans la FIFO de traversée |
| `pop` | 100 ns + δ | Lecture après synchronisation du pointeur |
| `capture` | 110 ns + δ | [Lecture de l’heure et de la génération](../../../../rtl/src/native_transport32.rs#L100) |

δ est le temps jusqu’au premier front à 100 MHz strictement postérieur à `push`. Les dix phases entières modulo 10 ns donnent 1 à 10 ns pour δ, soit **111 à 120 ns de `sample` à `capture`** et **131 à 140 ns de `launch` à `capture`**. Lors de fronts simultanés, les processus du simulateur lisent les valeurs précédant les mises à jour des registres. Ces mesures concernent des événements acceptés et une FIFO initialement vide.

À `capture`, le circuit prélève les 64 bits de poids fort de l’heure rapide et retranche 494 unités de 2⁻³² s, soit environ 115,02 ns. Il prélève au même instant les 16 bits de génération. Cette compensation fixe couvre le délai moyen de traversée. Un saut de l’horloge dans l’intervalle se retrouve intégralement dans T2. Le [pilote](replay.py) recalcule l’heure à partir du compteur observé à `sample`, du nombre de fronts à 100 MHz et du saut. Il vérifie la compensation, l’étiquette, la sortie de file, la prise des métadonnées et les dates sur le fil. La colonne `error_ticks` compare T2 à la valeur obtenue au même front de capture en prolongeant l’horloge présente à `sample` sans nouveau saut. Elle ne mesure pas l’erreur par rapport à UTC.

## Résultats

Les [96 simulations](results.csv) envoient chacune deux requêtes classiques. Les phases RX 2 et 25 ns couvrent IPv4 et IPv6, en clair et avec AES-CMAC. Chacun de ces huit profils reçoit un témoin sans saut et cinq positions du saut pour chacun des votes LI 1 et LI 2. Huit témoins IPv4 en clair complètent les phases.

| Position de l’application du saut | Cas | Première requête |
|---|---:|---|
| `control`, sans saut | 16 | LI 0, strate 2 |
| `prior`, avant `sample` | 16 | Nouvelle génération dès `sample`, LI 3, strate 16 |
| `shift`, de `sample` inclus à `capture` exclu | 48 | Nouvelle génération à `capture`, LI 3, strate 16 |
| `drop`, à `capture` ou après, avant la prise des métadonnées | 16 | Ancienne génération à `capture`, silence du serveur |

Huit sauts précèdent `launch`, huit tombent entre `launch` et `sample`, huit sur `sample`, quarante strictement entre `sample` et `capture`, huit sur `capture` et huit après. Les 48 cas `shift` donnent 24 décalages de −2³² unités et 24 de +2³² unités. T3 − T2 reste compris entre 43 336 et 79 286 unités, soit environ 10,09 à 18,46 µs. Cette différence ne révèle donc pas le décalage de T2.

Les 96 secondes requêtes reçoivent une réponse. Sur les 176 réponses, 80 sont signées et 144 portent l’alarme. Le [décodeur](../../clock-step-20261230/step_mii.py) vérifie trames, FCS, adresses, ports, somme UDP, authentification éventuelle et confirmations TX. Le [serveur](../../../../rtl/src/ntp_server32.rs#L461) rejette les 16 anciennes générations à la prise des métadonnées. Les scénarios avec saut ne valident ni ne consomment de contexte entrelacé. La RAM de confirmations TX `xl_stamps` peut tout de même être écrite.

### Exemple IPv4 en clair

Avec `phase=2`, `li=1` et `ticks=5150`, la discipline émet −1 s à 52 235 ns. Le banc présente `D` à 52 282 ns et le circuit le prélève à 52 302 ns. L’horloge rapide applique le saut à 52 325 ns. Le circuit capture T2 à 52 415 ns avec la génération 2. La synchronisation tombe à 52 435 ns et le serveur observe le changement de génération au front réseau de 52 455 ns, soit 130 ns après application. Il prend les métadonnées à 57 015 ns, puis transfère le premier mot de T3 à 60 695 ns. La réponse annonce LI 3, strate 16 et T3 − T2 vaut 43 379 unités.

## Portée et reproduction

Le [préchargement](../../rust-review-20261222/leap.sv) place l’horloge près de la frontière et simule une sélection récente en génération 1. Le banc vérifie l’amorçage avant la première commande. Le calendrier, le vote armé, l’application du saut et les traversées d’horloge fonctionnent ensuite sans intervention. Le réglage de fréquence reste nominal. Cette qualification numérique sans contention laisse ouverts les effets du PHY, la métastabilité, la gigue, les sauts multiples dans la traversée RX, le mode entrelacé et la précision sur carte.

Depuis la racine du dépôt, définir `top` avec le chemin du profil compact à quatre amonts et 1 024 clés synthétiques. Le SHA-256 du Verilog testé est `595cf27205f43fdcc2c7e1d249afbdeaff0481d6c8d7e0e4eff1b6e20d050fa4`. Utiliser Python 3.10 ou plus récent, Icarus Verilog et OpenSSL.

```bash
set -euo pipefail
d="$PWD/docs/reports/discipline-20261230/rxsfd"
work=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
python3 "$d/replay.py" "$top" "$work/sim" | diff -u "$d/results.csv" -
python3 "$d/mutate.py" "$top" | diff -u "$d/mutations.txt" -
```

Les [quatre mutations](mutate.py) sur copies temporaires décalent la compensation d’une unité, inversent un bit de T2 à la prise des métadonnées, retirent la comparaison des générations ou masquent LI 3. Chaque essai doit produire le [diagnostic attendu](mutations.txt) sur IPv6 signé. Les journaux du banc principal restent sous `$work/sim`.
