# Rejouer les tests Rust sur le Verilog généré

Le projet utilise le mécanisme de co-simulation de la révision TxHDL épinglée.
Les sources de TxHDL restent intactes. Le code de capture se trouve dans les
bancs Glaucide, et le programme `fst2tb` est compilé depuis la dépendance.

## Exécution

```sh
# Linux / WSL, après tools/setup.sh, avec Icarus Verilog et Python 3
CARGO_PROFILE_TEST_OPT_LEVEL=1 CARGO_PROFILE_TEST_DEBUG=0 \
  bash tools/cosim/run.sh --jobs 4 --timeout 1200
# Un scénario ou une suite précise
bash tools/cosim/run.sh sync_state:transient_loss_of_selection_between_peer_updates_preserves_sync
bash tools/cosim/run.sh ntp_client
# Répartition déterministe de l'inventaire en processus locaux
bash tools/cosim/run.sh --shard 0/12
```

La suite est découverte à partir des exécutables Cargo et leurs véritables
noms de tests. Chaque test s'exécute isolément, avec ses assertions Rust
originales. Les points d'entrée des bancs enregistrent les ports et les
registres du DUT, y compris les instances créées dans une simulation asynchrone.
Un callback public de trace TxHDL enregistre les valeurs après les mises à jour
et avant l'incrément du temps de simulation, ce qui préserve les impulsions de
handshake. Les horloges sont enregistrées avec leur phase et période. Les bancs
qui initialisent volontairement des registres avant le démarrage reproduisent
ces initialisations dans l'instance Verilog de test. Chaque sous-simulation
possède une trace et un rejeu indépendant.

Les bancs qui chargent des clés AES-CMAC dans les ROM du serveur déclarent
également leurs valeurs initiales au rejeu. Les mémoires ne sont pas incluses
dans les sondes de trace de TxHDL. La netlist de comparaison initialise donc
les ROM avec les mêmes clés et sous-clés que le banc Rust.

La même spécialisation Rust génère le DUT Verilog et ses métadonnées de ports.
`fst2tb` produit un banc Verilog et les vecteurs de rejeu. Icarus compare les
sorties, handshakes et registres exposés, cycle par cycle. Pour les fonctions
combinatoires `#[lower]`, les appels Rust sont enregistrés avec leur résultat,
puis rejoués dans un wrapper Verilog généré par TxHDL. Les tests qui vérifient
uniquement une génération de Verilog compilent également le résultat avec
Icarus. Pour les tests de configuration hôte, de modèles de référence ou de
calculs constants effectués avant génération, les exceptions sont énumérées
individuellement dans `host_tests.csv`.

## Résultats et diagnostics

- `PASS` : assertions Rust et tous les rejeux stricts réussis.
- `PASS_IDLE_READY` : différence de `ready` en l'absence de `valid`, avec un
  rejeu transactionnel réussi. La comparaison reste stricte si `valid` est
  haut, pour `valid` lui-même, les données valides et les registres. Les deux
  journaux sont conservés.
- `COMPILE_ONLY` : contrôle de génération, compilation Verilog réussie.
- `HOST_ONLY` : test appartenant à l'inventaire explicite de code hôte.
- `IGNORED` : test déjà ignoré par le harnais Rust.
- `NO_TRACE`, `RUST_FAIL`, `RUST_TIMEOUT`, `REPLAY_FAIL` : couverture manquante
  ou échec, et le processus retourne un code d'échec. `details` distingue les
  erreurs de génération, compilation et comparaison.

Pour les traces volumineuses, `stream_replay.py` construit les vecteurs
avec une fenêtre de quelques cycles et Icarus les lit progressivement.
La conversion a été comparée bit pour bit à `fst2tb` sur un banc NTP
monohorloge. Pour les bancs à plusieurs horloges ou à horloge décalée,
`event_replay.py` reproduit les transitions réellement enregistrées, y compris
les périodes impaires et les déphasages. Le convertisseur upstream reste
utilisé pour les petites traces monohorloges, avec une limite mémoire sous Linux.

Les testbenches de flux sont compilables une seule fois par netlist et
structure d'horloge, puis les exécutions réutilisent ce binaire. Les traces
courtes sont contrôlées avec Icarus en quatre états ; les grands rejeux
utilisent Verilator si disponible (deux états), avec repli Icarus si la
compilation Verilator échoue. Le moteur utilisé est archivé par banc.

Les sorties par scénario et `results.csv` sont archivées sous `out/cosim/full.*/`.
Par défaut les traces volumineuses et les fichiers de simulation sont
transitoires et seuls les journaux et métadonnées sont archivés. `--keep`
conserve tous les fichiers pour le diagnostic ; `GLAUCIDE_COSIM_OUTPUT` permet
de modifier le répertoire d'archivage. `--inventory` réutilise la liste JSON
Cargo d'une compilation terminée. Les sélections et exclusions puis la
répartition en fragments précèdent la reprise.

Avec `--previous`, chaque scénario sélectionné doit avoir un résultat cohérent
et la même empreinte `inputs_sha256` pour être omis. L'empreinte couvre le nom,
le statut ignoré, le binaire du test, les scripts de rejeu, la liste des
exceptions hôte et les exécutables des outils. Un ancien CSV sans empreinte
entraîne un avertissement et un rejeu. Un doublon pour le même scénario
sélectionné dans un rapport interrompt la reprise. Utiliser uniquement des
rapports locaux de confiance. Les empreintes ne certifient pas les résultats.

## Périmètre exact

Le [lot 22](../../docs/reports/qualification-20261231/README.md) vérifie
25 scénarios stricts, six avec qualification de `ready` et un test hôte.
Le contrôle de `ready` est levé uniquement lorsque `valid` vaut explicitement
zéro. Les valeurs X et Z conservent la comparaison en simulation quatre états.

L'inventaire du 19 décembre 2026 contenait 1 124 tests Glaucide actifs,
1 test Glaucide ignoré, et 355 tests actifs des crates TxHDL. Deux doctests de
la dépendance sont également ignorés. Les tests de la dépendance n'ont pas été
instrumentés. Le nombre historique de 1 479 tests Rust réussis n'est donc pas
le nombre de scénarios Glaucide à abaisser en Verilog. Les tests de génération
et de code hôte doivent rester comptabilisés séparément des rejeux matériels.

Le [rapport complet du 19 décembre 2026](../../docs/reports/cosim-local-20261219/README.md)
contient un résultat pour chacun des 1 124 tests Glaucide actifs, sans échec
restant, et le détail des six tests qualifiés en mode transactionnel.

La première campagne de généralisation a mis en évidence une différence de
publication du stratum et du RefID de `ClientSync` : en simulation Rust, les
consommateurs de fils directs étaient évalués avant les producteurs, alors que
le Verilog relie leurs sorties combinatoires. L'ordre des futures a été corrigé
et les scénarios qui reproduisaient la différence sont rejoués strictement.

Le rejeu du client complet a aussi détecté une dépendance à l'ordre de
simulation de la boucle entre l'entropie et le dernier horodatage reçu.
Le retour de l'horodatage utilise désormais un canal enregistré. Le scénario
de démarrage avec deux sources et le contrôle de l'espacement des premiers
SFD après résolution du voisin passent tous deux en rejeu strict.
Le même principe s'applique aux commandes de saut d'horloge des anciens
cœurs monohorloges. Le test de démarrage iburst suivi d'un saut de 100 s
passe en rejeu strict sur les variantes octets et UDP 32 bits.

La validation post-routage des délais réels, la synthèse Vivado et les tests
sur la carte constituent d'autres étapes de qualification. Le rejeu utilise
les netlists des spécialisations testées, y compris les bancs accélérés ; il
ne certifie pas les transformations de production appliquées ensuite par
`top_gen`.
