# Revue des pratiques Rust du 30 décembre 2026

Révision `73712ac` sur `opt/limiter-timing`. [Priorités et critères de sortie](../../feature-roadmap.md#priorités-rust) · [Audit général](README.md) · [Revue fonctionnelle](../rust-review-20261222/README.md)

Le premier risque pour la qualification est de tester une autre configuration que celle demandée. Deux expériences localisent le problème entre la ligne de commande de `top_gen`, le choix du type Rust et les destinations réellement observées en simulation. Le profil de référence a émis vers les quatre adresses prévues. Les erreurs de destination ci-dessous ont été introduites volontairement en répertoire temporaire.

## P0 — Valider les options avant de générer

[Le générateur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L160) parcourt plusieurs fois les arguments. Il rejette déjà deux profils amont différents, mais [le choix du canal](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L167) suit l’ordre des branches et [le fichier de clés](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L180) est la première valeur reconnue. Le coût des parcours est secondaire. Le problème est la différence entre les règles de sélection.

| Essai sur le profil scindé | Observation |
|---|---|
| Répertoire de sortie suivi de `--cmac-server-keys FICHIER` | Succès avec un RTL identique au témoin sans clés. |
| Deux occurrences avec `=`, fichier valide puis fichier absent | Succès identique à la première occurrence seule. Le fichier absent seul est bien rejeté. |
| `--stock-channels` et `--full-metadata` dans les deux ordres | Les deux fichiers `arty_top.v` sont identiques au témoin stock et différents du témoin à métadonnées complètes. |

Faire retourner au parseur un `Result` contenant un profil validé ou une erreur exploitable. Réutiliser [`Channels`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L136), représenter le choix de l’amont par une énumération et réserver les options du profil scindé à cette variante. Contrôler les doublons avant de perdre leur multiplicité, les options inconnues et les arguments positionnels supplémentaires. Décider si la forme avec espace est acceptée explicitement ou refusée. Traiter ces erreurs avant la création du répertoire, sans inclure les secrets dans les diagnostics.

## P0 — Vérifier les destinations indépendamment du générateur

Le [banc MII](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/tools/mixed/check_arty_channels.py#L215) compare les traces avec métadonnées complètes et réduites. Il vérifie aussi le format des sondages et les ports UDP. [Les quatre adresses attendues](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/tools/mixed/check_arty_channels.py#L226) sont extraites du dernier fichier Verilog produit. Une erreur commune aux deux variantes peut donc passer tous ces contrôles.

| Expérience | Tests Rust du binaire | Banc MII existant | [Contrôle indépendant](fr_profile.py) |
|---|---|---|---|
| Profil France intact | 17/17 | 1 104 demi-octets et cycles identiques | Les deux variantes passent. |
| Dans une copie, remplacer [`BoardFrance` par `BoardAconet`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L216) pour la branche France | 17/17 | Rejet, moins de quatre destinations distinctes | Rejet dès la première variante. |
| Après génération, remplacer seulement `up0_addr` dans les deux variantes par `192.0.2.123` | Sans objet, modification après les tests Rust | 1 104 demi-octets et cycles identiques, succès | Rejet, `82.65.124.136` manque et `192.0.2.123` apparaît. |

Le [contrôle ajouté à cet audit](fr_profile.py) réutilise la simulation et le décodage MII. Il compare le nombre de sondages par destination à une liste figée d’après [`BoardFrance`](../../../rtl/src/config.rs#L248). Cette liste est indépendante du Verilog et doit être revue lors d’un changement intentionnel d’amont. Le contrôle complète les vérifications de ports et de cycles. Il ne valide ni l’ordre des créneaux ni les associations de clés. L’intégration au banc habituel reste ouverte.

### Rejeu local

Depuis la racine, avec Cargo, Python, Icarus Verilog et `vvp` disponibles. Les deux tests par mutation restent séparés de la suite normale. Aucun paquet ne quitte la simulation.

```sh
cargo test --offline --locked --release -p ntp_fpga --bin top_gen
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
python3 -B docs/reports/audit-20261230/fr_profile.py target/release/top_gen
# Sur 73712ac, le contrôle suivant sort à 2 pour les deux ambiguïtés.
python3 -B docs/reports/audit-20261230/provision.py target/release/top_gen
```

Pour la première mutation, refaire le test et la compilation après la substitution dans une copie isolée du dépôt. Pour la seconde, enregistrer le script suivant en dehors du dépôt, le rendre exécutable et l’utiliser à la place de `target/release/top_gen` dans la commande `fr_profile.py`. Le script est prévu exclusivement pour les répertoires temporaires du banc.

```python
#!/usr/bin/env python3
from pathlib import Path
import subprocess
import sys

subprocess.run([Path("target/release/top_gen").resolve(), *sys.argv[1:]], check=True)
path = Path(sys.argv[1]) / "arty_top.v"
rtl = path.read_text()
assignment = "assign up0_addr = 128'b{:0128b};"
source = assignment.format(0x52417c88)
if rtl.count(source) != 1:
    raise SystemExit("Profil France de référence introuvable")
path.write_text(rtl.replace(source, assignment.format(0xc000027b)))
```

Comparer avec le banc d’origine en passant le même générateur ou le même script en argument.

```sh
python3 -B - target/release/top_gen <<'PY'
from pathlib import Path
import sys, tempfile
from tools.mixed.check_arty_channels import french_polls
with tempfile.TemporaryDirectory() as work:
    french_polls(Path(sys.argv[1]).resolve(), Path(work))
PY
```

## P1 — Rendre les bornes explicites dans les outils hôtes

- **Trames.** La [panique déjà reproduite](../rust-review-20261222/README.md) concerne [`parse_sent`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L305), le décodeur de sortie du simulateur. La longueur minimale de la trame et les sommes de contrôle ne garantissent pas la validité de [`ip[20..tl]`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L333). Pour ce décodeur à en-tête fixe, contrôler la version et IHL, puis exiger `28 <= tl <= ip.len()` avant de lire les huit octets UDP. Tester 19, 20, 27, 28, la longueur disponible et son successeur avec FCS et somme IPv4 recalculés. Conserver un cas valide avec bourrage Ethernet.
- **Mémoire partagée.** Dans [`chrony_bridge::Shm::w`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L417), le commentaire de sûreté suppose `i < 512` avant `self.p.add(i)`. Les [indices actuels](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L378) vont de 0 à 6. Aucun dépassement observé. Faire respecter la borne dans la méthode privée elle-même, comme le font [`Shm`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L491) et [`CShm`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L557) dans l’autre outil. Déduire la capacité des 4 096 octets et de la taille de `AtomicU64`. Vérifier en release que 511 est accepté et 512 rejeté avant toute arithmétique de pointeur. Tester ce dernier cas seulement après ajout du garde.
- **Processus enfant.** Clippy signale [la création du processus](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L980). Les chemins examinés utilisent [`try_wait`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L1099) ou [`kill` puis `wait`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L1237). Vérifier les sorties anticipées avec un enfant factice avant de conclure. Aucun processus zombie confirmé.

## Clippy

Avec Rust 1.100.1 et Clippy 0.1.100, la commande suivante sort à 101. Les tests fonctionnels réussis dans [l’audit](README.md#portée-de-la-vérification) et la vérification statique portent sur des propriétés différentes.

```sh
cargo clippy --offline --locked --release -p ntp_fpga --all-targets \
    --no-deps --keep-going --message-format=json > /tmp/glaucide-clippy.jsonl
```

Décompte des emplacements principaux distincts par fichier, ligne, colonne et code du diagnostic. Le binaire et sa cible de test peuvent répéter le même diagnostic. Un diagnostic peut aussi pointer vers plusieurs emplacements.

| Périmètre | Erreurs | Avertissements |
|---|---:|---:|
| `rtl/src/bin/` | 1 | 13 |
| `rtl/tests/` | 2 | 167 |
| Reste de `rtl/src/` | 0 | 86 |

**P1 — Trois erreurs `never_loop`.** La [sonde non bloquante](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L1216) sort immédiatement de la boucle interne ou revient à la boucle principale. Un seul appel à `recv` avec les mêmes indicateurs et un retour à `'main` si le résultat est positif suffisent. Les tests [mono-horloge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/tests/support/top_client_cases.rs#L1019) et [multihorloge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/tests/support/split_client_cases.rs#L1049) échouent dès la première trame inattendue. Examiner `b.run(100).first()` avec `if let` conserve les 100 cycles et le diagnostic de la première trame. Ces trois erreurs bloquent Clippy. Elles ne démontrent aucune perte de trame dans le FPGA.

**P2 — Avertissements.** Les 74 emplacements `duplicate_mod` renvoient à 37 paires de déclarations. Les mêmes sources sont notamment instanciées avec les alias [50 MHz](../../../rtl/src/net50.rs#L3) et [25 MHz](../../../rtl/src/sync25.rs#L3). Vérifier chaque inclusion avant une éventuelle exception ciblée. Dans les tests, commencer par les 34 emplacements `clone_on_copy` et les 21 `cloned_ref_to_slice_refs`. Garder les modifications du RTL séparées des nettoyages des outils hôtes. Aucun gain de fréquence ou de ressources FPGA ne se déduit de ces avertissements.
