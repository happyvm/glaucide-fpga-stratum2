# Rejouer les tests Rust sur le Verilog généré

Le projet utilise le mécanisme de co-simulation déjà fourni par la révision
TxHDL épinglée. Aucun fichier de TxHDL ni aucun Verilog de production n'est
modifié.

```sh
# Linux / WSL, après tools/setup.sh
# Icarus Verilog (iverilog et vvp) et Python 3 doivent être installés.
bash tools/cosim/run.sh
# Un scénario précis :
bash tools/cosim/run.sh sync_state:transient_loss_of_selection_between_peer_updates_preserves_sync
```

Le pilote réexécute les tests d'intégration existants et conserve leurs
assertions Rust. Le banc enregistre ses signaux, canaux et registres au format
FST via l'API publique de TxHDL. La même spécialisation Rust génère le DUT
Verilog et ses métadonnées de ports. Le programme `fst2tb`, compilé à partir du
code de la dépendance épinglée, produit un banc Verilog et des vecteurs de
rejeu. Icarus compare les réponses et les registres, cycle par cycle.

Chaque scénario tourne dans un processus de test indépendant. Un résultat
`PASS` exige la réussite des assertions Rust, la présence de la trace, la
compilation du Verilog et le succès de la comparaison stricte. `PASS_IDLE_READY`
indique que la comparaison stricte a échoué mais que le rejeu avec comparaison
transactionnelle réussit : `ready` d'un récepteur peut différer lorsque son
entrée `valid` est basse (aucun transfert n'est alors possible). La comparaison
reste stricte quand `valid` est haut, pour `valid` lui-même, pour tous les
registres et pour les données valides. Les deux journaux sont conservés.

Les sorties sont dans `out/cosim/run.*/` (trace, ports, DUT, banc, vecteurs,
journaux, `results.csv`). Le script échoue si un scénario sélectionné ne
produit pas de trace, ne correspond pas exactement à un test ou échoue au
rejeu. Les tests Rust normaux restent sans production d'artefacts.

## Validation du pilote

Les 16 scénarios existants sélectionnés ont été exécutés en Rust et sous
Icarus : 12 comparaisons strictes de `SyncState` réussies, dont les trois
régressions sur la perte transitoire de majorité, et quatre comparaisons
transactionnelles du CRC Ethernet réussies. Les quatre rejeux stricts du CRC
signalent uniquement `bytes_ready` haut au repos, alors que le simulateur Rust
ne signale aucune prise en l'absence de donnée. Une inversion volontaire du
bit `residue_ok` dans une copie du Verilog CRC a bien fait échouer le rejeu
transactionnel. Les 45 tests Rust des deux suites passent également en mode
ordinaire, sans capture.

## Étendre au reste de la suite

- Mutualiser la capture dans les bancs existants en priorité (`ntp_client`,
  serveur NTP natif 32 bits, sélection, filtre, servo, IPv4/IPv6, CMAC).
- Enregistrer tous les ports du DUT et ses horloges. Pour un assemblage de
  plusieurs composants, abaisser le véritable assemblage ou vérifier chaque
  interface interne avec des traces distinctes. Les horloges séparées exigent
  un rejeu qui conserve leur phase et période.
- Traiter les tests qui créent plusieurs DUT dans une même fonction. Le pilote
  refuse volontairement d'écraser une trace existante. Il faudra enregistrer
  chaque simulation séparément, avec son origine temporelle, et vérifier que
  toutes les sous-simulations ont été rejouées.
- Les tests Rust purement algorithmiques ont besoin, lorsqu'ils portent sur une
  fonction `#[lower]`, d'un petit wrapper synthétisable qui expose cette
  fonction. Les tests de génération, de configuration hôte ou de modèles
  exclusivement logiciels restent inventoriés comme tels.
- Pour les très longs tests, employer Verilator (également pris en charge par
  le générateur upstream) et limiter les traces aux ports et aux états
  pertinents. Mesurer la mémoire et le temps avant de généraliser.

Il faut tenir un inventaire par nom de test, compter chaque scénario et chaque
sous-simulation, et faire échouer la CI si un cas déclaré couvert ne produit
aucun rejeu. Ce pilote couvre seulement les scénarios explicitement listés
dans `run.sh`. Le nombre de tests Rust réussis ne constitue pas un nombre de
rejeux Verilog réussis. La vérification temporelle des netlists après routage
reste une autre étape de validation.
