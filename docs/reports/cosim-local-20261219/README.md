# Campagne locale Rust / Verilog du 19 décembre 2026

L'inventaire Cargo Glaucide a été rapproché du [rapport détaillé](results.csv)
par nom de suite et de test. Chaque scénario a exécuté ses assertions Rust.
Les résultats sont consolidés entre les campagnes successives de révisions
compatibles. Les architectures complètes touchées par les corrections ont
été rejouées avec leurs corrections, ainsi que les bancs modifiés.

| Résultat | Tests Glaucide |
| --- | ---: |
| Rejeu strict réussi (`PASS`) | 1 042 |
| Rejeu transactionnel réussi (`PASS_IDLE_READY`) | 6 |
| Génération et compilation Verilog (`COMPILE_ONLY`) | 27 |
| Code hôte ou préparation des données (`HOST_ONLY`) | 49 |
| Total actif | 1 124 |
| Test déjà ignoré | 1 |
| Test manquant ou en échec dans le rapport consolidé | 0 |

Les tests stricts regroupent 37 123 bancs. Les six tests qualifiés regroupent
517 bancs. Leurs seules différences autorisées concernent `ready` lorsque
`valid` est bas. Les données valides, le transfert et les registres restent
comparés. Les traces courtes sont simulées avec Icarus et les grandes traces
peuvent utiliser Verilator. Le périmètre et les statuts sont décrits dans le
[guide de rejeu](../../../tools/cosim/README.md).

Les 355 tests actifs des trois crates TxHDL ont également réussi localement
dans leur harnais Rust. Les deux doctests préalablement ignorés restent en
dehors de ce total. Cela donne 1 479 tests Rust actifs réussis, avec 1 048
scénarios Glaucide ayant un rejeu matériel et 27 contrôles de génération.

Les campagnes couvrent notamment les 5 040 permutations du filtre, les 1 024
emplacements AES-CMAC en IPv4 et IPv6, la sélection et la reprise des amonts,
les sauts d'horloge, les secondes intercalaires et le xleave sous charge ICMP.
Les divergences identifiées et les corrections des bancs sont décrites dans
le guide de rejeu et l'historique Git.

La campagne est réalisée sur le Verilog généré pour les bancs. Le timing
Vivado post-routage et le fonctionnement sur carte restent à mesurer après
les changements matériels de cette campagne.
