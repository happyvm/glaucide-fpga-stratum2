# C02 et N02 — Reprise après remplacement de la passerelle

30 décembre 2026 · [Plan de qualification](../../COMPLETION.md) · `opt/limiter-timing` sur `73712ac`, modifications locales

**Les douze scénarios MII passent.** En IPv4 et en IPv6, le premier sondage échu après péremption déclenche une nouvelle résolution. Le client apprend la MAC de la passerelle de remplacement et accepte une mesure NTP sans reset. Le [banc initial](../client-recovery-20261230/README.md) montrait huit sondages envoyés à l’ancienne adresse sans nouvelle résolution.

## Durée de validité

Chaque cache possède un diviseur indépendant du temps NTP et quatre compteurs d’âge saturant à 128. Le [calcul commun](../../../rtl/src/arp.rs) utilise la période de l’horloge du domaine, 50 MHz en profil scindé et 100 MHz sur les unités isolées. La période de 128 tops d’une seconde permet de garder une entrée partagée pendant les salves de démarrage de quatre amonts. Un budget décrémenté à chaque consultation dépendrait du nombre de pairs et du rythme des requêtes. Les lectures ne renouvellent jamais une entrée.

- Les [caches ARP](../../../rtl/src/arp32.rs) et [NDP](../../../rtl/src/nbr_cache.rs) invalident la MAC pour les recherches au 128ᵉ top après écriture. Une lecture acceptée sur ce front voit encore l’ancienne valeur. Une nouvelle écriture l’emporte sur le top et remet l’âge de cette seule entrée à zéro.
- Le cache conserve l’emplacement de l’adresse IP expirée pour le renouvellement sur place. L’écriture ne déplace donc pas le pointeur de remplacement. Une entrée ARP périmée ne peut plus supprimer la demande de résolution.
- Le [délai calculé](proof/README.md) est compris entre **127,00000002 s et 128 s** à 50 MHz continus depuis la dernière écriture. La phase du diviseur explique la différence. Ce délai borne la visibilité de l’ancienne entrée. Le sondage suivant, une réponse de voisinage sollicitée et une réponse NTP restent nécessaires pour obtenir une mesure. Aucune trame n’est générée à la seule expiration du délai.
- Une annonce spontanée de B, avant ou après expiration, reste sans effet. Une réponse reçue pendant une résolution n’authentifie pas la passerelle. Le risque lié à un tiers actif sur le lien subsiste.

## Rejeu MII

Le [pilote](replay.py) utilise le [banc](recovery.sv) avec un amont IPv4 routé puis un amont IPv6 routé. L’adresse IP de la passerelle reste constante. Après huit sollicitations initiales sans réponse, A répond et le client obtient une mesure. B se présente sans sollicitation, tandis que quatre sondages restent sans réponse chez A. Le banc observe les trames MII, les écritures de cache, les limites de réessai, les pertes et les mesures livrées par le client. Le pilote lit le port et la valeur d’origine dans la requête réellement émise pour construire chaque réponse.

| Cas dans les deux familles | Dernier sondage avant le reset de contrôle |
|---|---|
| `ntp_only` | L’heure NTP seule avance. A reste la destination et aucune résolution n’est émise. |
| `edge127` | Après 127 tops réseau, A reste la destination. |
| `edge128` | Après exactement 128 tops, le client sollicite la passerelle et obtient une mesure via B. |
| `renew` | Le sondage dû 134 s après le premier envoi à A déclenche la résolution. L’envoi à B suit deux ticks de 1/64 s plus tard. |
| `retry` | La première sollicitation reste sans réponse. La seconde permet de reprendre deux ticks plus tard que dans `renew`. |
| `outage` | Huit sollicitations infructueuses produisent une seule perte. Le sondage suivant, 64 s après le début du précédent, résout B et livre une mesure. |

Chaque cas se termine par un reset et une résolution à froid avec B. Les [254 relevés](results.csv) distinguent le compteur de temps NTP en ticks de 1/64 s et les secondes réseau comptées depuis le démarrage. Pour le contrôle `ntp_only`, le relevé est identique à celui du générateur F02. Les horloges sont accélérées en avançant l’accumulateur du temps et en plaçant les diviseurs juste avant leur dernière incrémentation. Le banc ne modifie ni les âges, ni les MAC, ni les événements d’apprentissage. Les transitions du diviseur complet sont vérifiées séparément.

## Autres contrôles

- La [matrice C02](matrix.md) distingue les garanties du client, de la réception des réponses et du chemin MII par famille d’amont.
- Les 1 048 tests Rust, dont le test long, et les 226 tests Python passent. Les 29 tests ARP et 25 tests NDP font partie des résultats Rust. Les [quatre nouvelles traces Rust et Verilog](cosim.csv) concordent. Les compteurs de simulation utilisent 128 cycles par top en ARP et 16 en NDP.
- Les [preuves et témoins](proof/README.md) portent sur les modules générés pour quatre amonts français, avec ou sans table serveur. Depuis le [lot RefID](../refid-20261230/README.md), seuls `arty_top_core_arp` et `arty_top_core_nbr` changent sur 102 modules. Les [empreintes par module](../proof-inventory-20261230/rtl-delta.csv) permettent de retrouver les deux caches.
- Les empreintes SHA-256 du Verilog scindé avant instrumentation SFD sont `6d75d65a5f82af6f67620aa3ab9058102b74bcc6bd9eab8f3fae0e0fb66ff373` pour le profil français à 1 024 clés synthétiques et `7944dbda1fb51f1b8236c908c990a68d757ba8b83fa37576d3ef17cf3147899f` sans table serveur.

Le banc de reprise est une simulation locale. Il n’établit ni la disponibilité d’une passerelle réelle, ni le délai jusqu’à la resynchronisation du servo avec quatre amonts, ni le comportement au niveau du PHY sur carte. La qualification physique reste suivie en C01 et E02.

## Commandes de reproduction

Depuis la racine dans l’[environnement du lot amont](../upstream-step-20261230/README.md#rejeu-local). Les clés sont synthétiques. Le rejeu MII utilise des profils distincts des profils français de la preuve.

```bash
set -euo pipefail
d="$PWD/docs/reports/neighbor-20261230"
work=$(mktemp -d)
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3
cargo build --offline --locked --release -p ntp_fpga --bin top_gen --bin formal_gen
gen="$PWD/target/release/top_gen"
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream "--cmac-server-keys=$work/synthetic.keys"
"$gen" "$work/plain" --with-client --native32 --split-clocks --fr-upstream
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/slow.log" 2>&1
python3 "$d/../inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
python3 "$d/tests.py" "$work/tests.log"
bash "$d/cosim.sh" "$work/cosim" | diff -u "$d/cosim.csv" -
python3 "$d/replay.py" "$gen" | diff -u "$d/results.csv" -
export FORMAL_GENERATOR="$PWD/target/release/formal_gen" FORMAL_WORK_DIR="$work/prove"
bash tools/formal/prove.sh arp prove 20
bash tools/formal/prove.sh nbr_cache prove 6
for variant in rtl plain; do
    python3 "$d/proof/prove.py" "$work/$variant/arty_top.v" | diff -u "$d/proof/results.txt" -
done
python3 "$d/proof/mutations.py" "$work/rtl/arty_top.v" | diff -u "$d/proof/mutations.txt" -
```
