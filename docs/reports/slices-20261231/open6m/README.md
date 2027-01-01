# O02 · Pourquoi conserver deux entrées dans open6m

**Décision du 31 décembre 2026.** La réduction à une entrée change le cycle d’acceptation du descripteur suivant. Les deux entrées restent dans le RTL. Aucun gain compté sur les [36 slices](../area/tails.csv) exclusivement occupées par les registres de la deuxième entrée sur area. Aucun nouveau placement Vivado.

## Vérification du chemin local

Le [banc SymbiYosys](prove.py) extrait du Verilog généré le producteur `unreachable6`, le récepteur UDP avec son calcul de somme, les canaux `open6m` et `open6p`, le codage des métadonnées et les connexions réelles. Les entrées aux frontières de cet ensemble restent libres, y compris les disponibilités en aval et le reset. Les assertions portent sur les transferts hors reset. Le Verilog extrait et le moniteur sont identiques à l’octet près sur les profils clair, mixte et SFD du lot 26.

| Tâche | Résultat |
|---|---|
| `bound` | ABC PDR démontre que chaque écriture du descripteur s’accompagne d’un transfert de données. Si une nouvelle écriture arrive alors que la tête attend, le premier mot associé au descripteur précédent portait déjà la fin et le mot en tête de la file de données est valide avec fin. |
| `reach` | Z3 atteint à l’étape 9 l’écriture en seconde case, y compris lorsque le nouveau datagramme continue après son premier mot. |
| `single` | L’assertion « aucune seconde écriture sous blocage » échoue à l’étape 9 sur les trois profils. Une file à une entrée ne peut accepter cette écriture sans libérer la tête. |

Le [producteur](../../../../rtl/src/icmp6_unreachable32.rs#L122) attend la disponibilité des deux files pour transférer le premier mot. Le [récepteur](../../../../rtl/src/udp_rx32.rs#L170) peut encore attendre de rendre son verdict sur le paquet précédent. Pendant cette attente, un paquet terminé dès le premier mot laisse une place libre dans la file de données. La seconde case de métadonnées permet de recevoir le descripteur suivant au même front que son premier mot.

## Rejeu sur le circuit complet simulé

Le [banc Icarus](replay.py) utilise uniquement les entrées MII simulées et la précharge de synchronisation habituelle du projet. Il ne force aucun signal de disponibilité. La copie de comparaison remplace uniquement `open6m` par un registre qui autorise la lecture et l’écriture simultanées. Les phases TX sont de 8 et 21 ns. Le cas avec pause suspend l’horloge TX de 50 à 700 µs. Les autres horloges progressent. La séquence mélange IPv4 et IPv6.

| Phase TX | Admission avec deux cases | Avec une case | Retard de l’écriture |
|---|---:|---:|---:|
| 8 ns | 451,615 µs | 703,775 µs | 12 608 cycles NET, soit 252,160 µs |
| 21 ns | 451,615 µs | 703,735 µs | 12 606 cycles NET, soit 252,120 µs |

Ces valeurs concernent la ligne avec pause et une fin anticipée. Le cinquième descripteur arrive alors que le quatrième attend. À 8 ns, le récepteur lit le quatrième à 703,775 µs et le cinquième à 703,815 µs dans les deux réalisations. Le décalage d’admission est absorbé sur ce scénario. Les lectures UDP et les quartets MII transmis conservent leurs cycles. Le critère O02 inclut le cycle d’acceptation en amont. L’essai suffit donc à écarter la réduction sans conclure à un supplément de latence NTP sur le fil.

Les [résultats en clair](plain.csv) et [mixtes](rtl.csv) regroupent chacun huit paires de simulations. Chaque paire utilise les mêmes entrées et les mêmes horloges. Le banc contrôle les 433 bits de chaque descripteur lu par rapport à celui écrit, l’ordre, les cycles de lecture et les quartets transmis avec leur numéro de cycle. Les requêtes NTP de ce banc sont en clair dans les deux profils. Le profil mixte dispose aussi de la logique de signature.

- Sans pause, ou avec pause mais sans fin anticipée, aucune différence d’admission n’apparaît.
- Avec trois fins anticipées successives, l’écriture du cinquième descripteur se décale de 12 609 ou 12 607 cycles. Le cinquième décrit alors un autre paquet court. Les écritures suivantes retrouvent les mêmes cycles.
- Les colonnes `ref_*_tail` dénombrent les écritures dans les secondes cases des trois files voisines sur le circuit de référence. `s6m` utilise sa seconde entrée pendant la pause, `n6m` dans le profil clair avec pause sans fin anticipée, et `u6m` avec trois fins anticipées. Ces observations suffisent à exclure une réduction directe de profondeur à contrat inchangé. Elles ne constituent pas une preuve d’équivalence sur les autres scénarios.

## Rejeu local

Depuis la racine du dépôt, avec les outils de qualification du projet dans le PATH, Icarus Verilog 13, Yosys 0.66, SymbiYosys 0.72 et Z3 4.13.3. Les sources générées restent dans le répertoire temporaire. Le test `single` vérifie la présence du contre-exemple et distingue le verdict `FAIL` d’une erreur de l’outil.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE
r=$PWD/docs/reports
study=$r/slices-20261231/open6m
mkdir -p out
work=$(mktemp -d "$PWD/out/open6m.XXXXXXXX")
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
python3 "$r/tx-expiry-20261230/profiles.py" "${CARGO_TARGET_DIR:-target}/release/top_gen" \
    "$work/profiles" > "$work/profiles.csv"
diff -u "$r/retry-20261231/profiles.csv" "$work/profiles.csv"
for profile in plain rtl; do
    top="$work/profiles/$profile/arty_top.v"
    python3 "$study/prove.py" "$top" "$work/proof-$profile"
    python3 "$study/replay.py" "$top" "$work/sim-$profile" > "$work/$profile.csv"
    diff -u "$study/$profile.csv" "$work/$profile.csv"
done
```

Le contrôle SFD supplémentaire utilise le Verilog archivé du [lot 26](../../store-20261231/README.md) comme premier argument de `prove.py`. Seul le sous-ensemble extrait a été comparé pour ce profil.
