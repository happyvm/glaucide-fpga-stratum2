# R02 X2 · Messages NTP signés complets

Le 1er janvier 2027, [20 tests Rust ciblés](rust.txt) ont réussi sur
`top_split32`. Cette simulation du client et du serveur complète la
[vérification séparée du découpage](../../../store-20261231/README.md#r02--extensions-ntp).
Le banc utilise des correspondants et des clés de test, sans accès
à la carte ni au réseau. La politique du clair relève de [X1](../../README.md#extensions-ntp).

## Complément de somme et signature

La [RFC 7821 §3.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.4)
exclut le complément de somme avec authentification. Le banc signe l’en-tête de
48 octets et les trois champs de 28 octets, puis ajoute un suffixe de
20 octets. Le message atteint 152 octets. Le banc place `0x2005` successivement en
première, deuxième et troisième position. Le témoin porte les mêmes octets
`20 05 00 1c` dans la valeur de chaque champ opaque `0xf914`.

| Cas simulé en IPv4 puis IPv6 | Résultat par famille |
| --- | --- |
| [Serveur mixte](../../../../../rtl/tests/support/ntp_rfc_auth.rs#L578) | Trois requêtes écartées. Seul le témoin reçoit une réponse signée de 68 octets. Le port, l’origine, l’identifiant et l’étiquette correspondent. |
| [Client avec amont signé](../../../../../rtl/tests/support/ntp_rfc_auth.rs#L611) | Trois réponses horaires et trois refus `DENY` laissent la même sonde en attente, sans T4 enregistré. Le témoin clôt la sonde et la sélection reçoit la référence et un T4 non nul. |

## Autres cas rejoués

Le [serveur](../../../../../rtl/tests/support/ntp_rfc_auth.rs#L141) et le
[client](../../../../../rtl/tests/support/ntp_rfc_auth.rs#L280) traitent des
champs de 16, 20, 24 ou 28 octets et des chaînes dans des paquets IP
allant jusqu’à 1 500 octets.
Les essais distinguent une longueur incohérente, une valeur modifiée,
une signature limitée à l’en-tête et une chaîne valide. Les
[vecteurs indépendants sur en-tête seul](../../../../../rtl/tests/support/ntp_rfc_wire.rs#L34)
vérifient séparément la frontière du suffixe. L’identifiant de quatre
octets précède l’étiquette de seize octets et reste hors du calcul décrit
par la [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3).

## Rejeu à la racine du dépôt

```sh
mkdir -p out
export CARGO_TARGET_DIR="$(mktemp -d "$PWD/out/x2-rust.XXXXXXXX")"
cargo test --release --offline --locked -p ntp_fpga --test top_split32 -- \
  rfc7821_s3_4 rfc7822_s3_mixed_server rfc8573_s3 \
  rfc9769_s2_upstream_interleaved_cmac rfc4493_ --test-threads=4
```
