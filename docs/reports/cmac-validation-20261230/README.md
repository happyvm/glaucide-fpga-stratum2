# A01 · Interopérabilité AES-CMAC du client et du serveur

Le [pilote Python](check.py) envoie des paquets signés par OpenSSL aux deux cœurs générés par TxHDL. Le [banc Icarus](matrix.sv) travaille directement sur leurs canaux UDP à 50 MHz. Les clés de test publiques, d’identifiants 1 et 1 024, viennent du [banc OpenSSL du projet](../../../tools/mixed/check_server_cmac.py).

## Résultats du 30 décembre 2026

| Module généré | Rejets attendus | Reprises valides | Tags TX conformes à OpenSSL | SHA-256 du module |
|---|---:|---:|---:|---|
| [Serveur](server.csv) | 388 / 388 | 388 / 388 | 388 / 388 | `97eeae0821a0d503b903ae309b1fafed15c07890126f1f84ab335f6399dc298d` |
| [Client, échantillons de 380 bits](client.csv) | 388 / 388 | 388 / 388 | 388 / 388 | `146ca85eff4e9535446043fad4db0adfb797ca805f38dd98db0deb03bfaf45c4` |

**Les 776 paquets invalides ont été rejetés et les 776 témoins suivants ont réussi.** OpenSSL 4.0.3 a également reproduit les 38 vecteurs du dépôt. Le serveur a été rejoué en 3 min 36 s et le client en 2 min 42 s sur le poste local, un module à la fois.

Le pilote écrit une ligne de CSV par paire une fois l’ensemble des assertions du module vérifié. Chaque famille compte 194 paires par module. Les deux CSV concordent, car ils consignent les mêmes tailles, altérations, durées de vérification et verdicts pour deux échanges de sens opposés. Les durées excluent la signature et totalisent 1 467 120 cycles de vérification pour chaque cœur. La position 0 désigne le bit de poids faible du premier octet du tag.

## Étendue du contrôle

La partie couverte par le tag comprend les 48 octets de l’en-tête NTP et toutes les extensions. Les quatre octets d’identifiant et les seize octets du tag restent hors de ce calcul. Le [serveur](../../../rtl/src/ntp_server32.rs) et le [client](../../../rtl/src/ntp_client32.rs) admettent une longueur utile UDP alignée sur quatre octets, jusqu’à 1 518 inclus. La dernière valeur alignée est donc **1 516 octets**, dont 1 448 d’extensions. Un champ occupe au minimum seize octets.

Le balayage couvre **360 longueurs par cœur**. Il comprend l’absence d’extension, puis un champ de 16 à 1 448 octets par pas de quatre. Des groupes de quatre tailles alternent entre IPv4 et IPv6 afin de couvrir les quatre fins de bloc AES dans chaque famille. Les tailles 0, 16, 20, 24, 28, 1 384, 1 404 et 1 448 sont jouées sur les deux familles. Les deux limites pour une MTU IP de 1 500 sans option sont 1 404 octets en IPv4 et 1 384 en IPv6. Les valeurs au-dessus de ces seuils testent le parseur isolé.

| Stimulus par cœur | Paires | Contrôle |
|---|---:|---|
| Un bit du tag inversé | 368 | Les 128 positions sont toutes exercées dans chaque famille, réparties sur les tailles. |
| Dernier octet d’extension modifié après signature | 4 | Deux champs à la limite MTU de chaque famille, puis 90 champs à la limite du parseur. |
| Forme invalide avec tag OpenSSL correct sur les octets fournis | 12 | Champs de 4, 8 et 12 octets, longueur annoncée de 17 ou 20 pour 16 octets fournis, datagramme utile de 1 520 octets. |
| Mauvaise plage de signature | 4 | Inclusion de l’identifiant ou omission de l’extension de 28 octets. |

Chaque paire commence par un paquet invalide. Le même module reçoit ensuite le paquet valide sans reset intermédiaire. Les erreurs de forme doivent être éliminées avant le moteur AES. Un tag altéré exige la vérification complète du message. Le banc compte 40 cycles actifs par bloc, puis 120 pour signer une réponse du serveur. Ces nombres excluent la file, les transferts et les attentes externes.

- Côté serveur, le rejet doit rester silencieux, y compris sur le canal de métadonnées. Le témoin doit produire exactement une réponse de 68 octets. Le pilote vérifie l’origine, T2, l’identifiant et le tag OpenSSL de la réponse.
- Côté client, le banc réinitialise le module avant chaque sondage et suspend TX pendant 17 cycles entre les mots du nonce. Le pilote compare les 68 octets de la requête à la [référence indépendante](../../../tools/mixed/check_client_cmac.py). La réponse invalide ne doit produire ni échantillon ni échec de sondage. La réponse correcte au même sondage doit fournir un seul échantillon avec le pair, le décalage, le délai et T4 attendus.

Avant la simulation, le pilote compare OpenSSL aux quatre exemples RFC 4493 de 0, 16, 40 et 64 octets du dépôt, aux 33 [vecteurs de bourrage](../../../rtl/tests/support/ntp_rfc_auth.rs) et au [vecteur NTP de 48 octets](../../../rtl/tests/support/ntp_rfc_wire.rs). Seul ce dernier format passe directement dans le serveur. Les exemples de longueur arbitraire servent à vérifier la référence OpenSSL. Les tests Rust des primitives restent distincts.

La régénération des profils publics après le [correctif de gigue](../upstream-step-20261230/README.md) donne les deux empreintes du tableau à l’identique. Le test d’intégration du client avec OpenSSL passe aussi sur ce profil.

## Rejeu

Depuis la racine du dépôt, avec Python 3, OpenSSL proposant `openssl mac`, Icarus Verilog et `vvp` dans le PATH. La préparation utilise les deux clés publiques et le profil amont entrelacé du banc existant. Le générateur lit les clés amont à la compilation. Utiliser un environnement de test sans provisionnement privé.

```sh
d=docs/reports/cmac-validation-20261230
work=$(mktemp -d)
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
cp target/release/top_gen "$work/top_gen"
GLAUCIDE_CMAC_ID_0=00000001 GLAUCIDE_CMAC_KEY_0=2b7e151628aed2a6abf7158809cf4f3c \
GLAUCIDE_CMAC_ID_1=00000400 GLAUCIDE_CMAC_KEY_1=000102030405060708090a0b0c0d0e0f \
GLAUCIDE_CMAC_PEER6=20010db8000000000000000000000099 GLAUCIDE_UPSTREAM_XLEAVE=1 \
cargo run --offline --locked --release -p ntp_fpga --bin top_gen -- \
    "$work/upstream" --with-client --native32 --split-clocks --cmac-upstream

python3 "$d/check.py" --server "$work/top_gen" \
    --client "$work/upstream/arty_top.v" --output "$work"
```

Le pilote accepte chaque rôle séparément. `--smoke` limite le balayage aux huit tailles communes. `--both` teste chacune des 360 longueurs dans les deux familles. `--hash-only` donne les empreintes des modules sans simulation. Chaque empreinte SHA-256 couvre le bloc Verilog du mot `module` au saut de ligne suivant `endmodule`.

Ce contrôle fonctionnel traite deux clés publiques, à charge séquentielle. Il ne qualifie ni l’ensemble des 1 024 clés, ni le provisionnement, ni le comportement sous saturation, ni le trajet MII sur carte. Le [rapport matériel précédent](../lab1-20261218/README.md) couvre séparément une sélection de tailles sur le réseau.
