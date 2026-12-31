# Tests par propriétés du statut NTP

Révision `73712ac` · 30 décembre 2026 · [Roadmap](../../../feature-roadmap.md#tests-par-propriétés) · [Résultats Rust](results.txt) · [Traces du Verilog](rtl.txt)

**Trois propriétés sur onze révèlent un même décalage temporel de l’indicateur de seconde intercalaire (LI).** Le changement de pair reproduit un [écart déjà constaté en sortie MII](../../rust-review-20261222/third-pass.md#2-une-réponse-ntp-peut-mélanger-deux-sélections). Deux autres scénarios font disparaître le vote pendant deux cycles alors que le statut annonce encore une synchronisation. Ces deux cas sont reproduits sur le bloc de publication seul. Leur visibilité dans un paquet reste à établir.

## Résultats par propriété

Deux campagnes Hypothesis, graines `20261230` et `73712`, donnent les mêmes verdicts et les mêmes [contre-exemples réduits](examples.json). Les huit propriétés en succès totalisent **8 212 exécutions par graine**, exemples imposés compris. Les recherches et réductions des trois échecs sont exclues de ce total. Les deux graines peuvent produire des exemples communs. Les 38 tests habituels du fichier `sync_state.rs` passent aussi dans la copie de travail.

| Propriété | Référence et domaine | Résultat par graine |
|---|---|---:|
| [Temps et servo](run.py#L124) | Différence modulaire avec déplacement signé sur 64 bits, recul et seuils du servo calculés en entiers | 2 003 succès |
| [Distance racine](run.py#L138) | Somme en précision entière, plancher, délai signé et saturation finale comparés aux contributions saturées du [Rust](../../../../rtl/src/root_distance.rs#L26) | 2 002 succès |
| [Statut stabilisé](run.py#L163) | Sept champs comparés au [modèle Python](../../../../tools/golden/ntpclient/sync.py#L135), horodatages, âge, précision, seuil à 1 024 s et deux époques | 1 502 succès |
| [Calendrier](run.py#L188) | Dernier jour UTC, avant et après minuit, dont 2036 et 2100, votes 1 et 2 | 1 003 succès |
| [Grâce de sélection](run.py#L204) | Pertes répétées, échéance initiale non renouvelée, franchissement d’ère et retour de majorité | 601 succès |
| [Changement d’époque](run.py#L220) | Saut, arrivée de l’ancienne sélection avant et après une nouvelle sélection valide | 501 succès |
| [Vote inchangé ou hors fenêtre](run.py#L260) | Changement de pair avec même vote ou hors dernier jour UTC | 300 succès |
| [Sans perte de sélection](run.py#L299) | Même avancée du temps et même perte de verrouillage sans grâce active | 300 succès |
| [Changement de vote](run.py#L252) | À chaque cycle, les sept champs doivent correspondre à l’ancienne ou à la nouvelle sélection entière | Échec, 3 cycles |
| [Expiration de la grâce](run.py#L305) | Pendant la perte de majorité, conserver le vote jusqu’au passage en alarme | Échec, 2 cycles |
| [Perte de verrouillage](run.py#L310) | Même contrat si le servo perd le verrouillage pendant la grâce | Échec, 2 cycles |

## Contre-exemples et portée

1. **Changement de pair.** Le 31 janvier 2000 à 23 h 59 min 59 s UTC, les deux sources sont de strate 1. Le pair 0 annonce LI 0 puis le pair 1 LI 1. La sortie reste de strate 2. Pendant trois cycles le RefID est encore celui du pair 0 alors que LI vaut déjà 1. Un changement de strate n’est donc pas nécessaire.
2. **Expiration.** Le 29 février 2036 à 23 h 59 min 59 s UTC, une sélection valide avec LI 1 est suivie d’une sélection vide. L’horloge passe de 429 496 728 à 429 496 729 unités de 2⁻³² s depuis la perte, au seuil de [la grâce de 100 ms](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L128). La sortie passe de `synced=1, strate=2, LI=1` à `1, 2, 0` pendant deux cycles, puis à `0, 16, 3`.
3. **Perte de verrouillage.** Au même instant, une unité avant l’échéance, le servo perd le verrouillage. Le même état intermédiaire apparaît. Sans sélection vide préalable, les témoins passent directement à l’alarme quand le servo décroche et conservent le vote si seul le temps avance.

Le [contrat de publication](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L110) impose une image cohérente à chaque cycle. La [mise à jour du vote](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L717) suit la sélection ou la fin de la grâce. La [sortie LI](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L575) utilise directement ce registre. La validité, la strate et le RefID suivent [les étages du pipeline](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L751). Le modèle Python sert d’oracle après stabilisation. La vérification des cycles intermédiaires s’appuie sur le contrat Rust et les deux états autorisés.

Le [banc Verilog](replay.sv) instancie uniquement `arty_top_core_sync_engine_state` extrait par élaboration du profil France scindé. Il pilote les entrées, avec deux RefID de test, à 25 MHz. Les modes 0 à 4 correspondent respectivement au changement de pair, à l’expiration, à la perte de verrouillage, puis aux deux témoins sans perte de sélection. Les deux séries emploient LI 1 avec l’époque 0 puis LI 2 avec l’époque 1. Sur dix cas, les six transitions visées échouent et les quatre témoins passent. Les durées observées sont **120 ns** et **80 ns**.

Les temps sont synthétiques. Le banc accélère l’attente de 100 ms en positionnant l’entrée près de l’échéance. Le second rejeu avance de 172 unités de 2⁻³² s par cycle autour de cette limite, soit environ 40 ns. Il redonne les mêmes 80 échantillons de statut. Le banc ne simule ni toute la boucle de discipline ni la transmission réseau. L’origine des cycles diffère entre la file d’entrée Rust et la prise directe au port Verilog. Les durées sont comparées en cycles consécutifs.

## Reproduction locale

Prérequis utilisés — Rust 1.100.1, Python 3.14.8, Hypothesis 6.179.0, Icarus Verilog 13.0, TxHDL épinglé et dépendances Cargo disponibles en local. Depuis la racine du dépôt, le [constructeur](build.py) lie la bibliothèque du projet et ajoute [la sonde](probe.rs) à une copie du banc existant en répertoire temporaire.

```sh
d="$PWD/docs/reports/audit-20261230/property"
work=$(mktemp -d)
uv venv --python /usr/bin/python3 "$work/env"
uv pip install --python "$work/env/bin/python" hypothesis==6.179.0 sortedcontainers==2.4.0
export HYPOTHESIS_STORAGE_DIRECTORY="$work/hypothesis"
python3 -B "$d/build.py" "$work"
"$work/probe" --skip generated_probe
```

Les trois commandes suivantes sortent à **1** sur la révision examinée. Les lignes `FAIL` des deux campagnes et du rejeu ciblé sont identiques. Une propriété qui réussit après correction doit rester active.

```sh
"$work/env/bin/python" -B "$d/run.py" "$work/probe"
GLAUCIDE_PBT_SEED=73712 "$work/env/bin/python" -B "$d/run.py" "$work/probe"
"$work/env/bin/python" -B "$d/run.py" "$work/probe" --replay
```

Dans `examples.json`, les deux premiers nombres désignent le nombre de jours depuis le 1er janvier 2000 jusqu’au début du mois suivant, puis le décalage en secondes depuis ce début. Pour `atomic_vote` suivent les deux votes et la strate du nouveau pair. Pour les deux retraits suivent le vote et l’époque. Les lignes `FAIL` donnent le cas réduit, les indices des états incohérents et les échantillons. Les indices du changement de pair commencent à 0 après l’envoi, ceux du retrait à 1 après le changement d’entrée.

Les deux simulations ci-dessous terminent sur `6 non-atomic transitions` avant correction. Dans [la trace](rtl.txt), chaque ligne `SAMPLE` donne vote, mode, cycle, synchronisation, strate, RefID hexadécimal et LI. Une ligne `CASE` indique vote, mode et nombre de cycles incohérents.

```sh
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
target/release/top_gen "$work/fr" --with-client --native32 --split-clocks --fr-upstream
iverilog -g2012 -s replay -o "$work/sim" "$work/fr/arty_top.v" "$d/replay.sv"
vvp "$work/sim"
vvp "$work/sim" +advance
```

**Critère de clôture** — les onze propriétés et les dix cas Verilog passent pour les deux rythmes. Rejouer les neuf phases du [banc MII](../../rust-review-20261222/third-pass.md#2-une-réponse-ntp-peut-mélanger-deux-sélections), examiner la visibilité des deux retraits à l’interface réseau et vérifier séparément que la commande de seconde intercalaire reste unique.
