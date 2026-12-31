# S01 — Sondes amont signées et réservation de 192 cycles

Ce complément du [banc de concurrence UDP](../up/README.md) utilise des **copies instrumentées du Verilog v3**. Le serveur, les files, les arbitres, la prédiction de T3 et le MAC restent ceux du candidat compact. Les deux configurations de simulation activent les sondages signés du client. L’une conserve la passerelle IPv4 du profil français. L’autre utilise un voisin IPv6 de lien local.

## Résultats

Les 60 scénarios à phase TX de 8 ns livrent 60 sondages signés, 60 réponses serveur et 30 échos. **Les 60 écarts absolus entre T3 et le SFD confirmé restent sous 25 ns.** Les T1 en RAM se situent de +1,709 à +1,922 ns du SFD aux broches simulées.

| Amont | Cas | T3 − SFD confirmé | Accord UDP au dernier FCS de la sonde | Cas au-delà de 192 cycles |
|---|---:|---:|---:|---:|
| [IPv4 signé](results.csv) | 30 | −16,298 à +24,214 ns | 178 cycles | 0 |
| [IPv6 signé](results6.csv) | 30 | −16,531 à +24,214 ns | 183 à 197 cycles | 2 |

Le [bilan des réservations](summary.csv) distingue les 20 sondes par famille dont l’accord précède ou coïncide avec la prise des métadonnées serveur. Dans ce sous-ensemble, le dernier mot FCS arrive en 178 cycles en IPv4 et 183 en IPv6. Il reste respectivement 14 et 9 cycles sur les 192 prévus.

**La durée de 192 cycles ne borne pas tous les sondages.** Dans les deux cas IPv6 `overtake`, la sonde obtient l’accord UDP à la libération de la réservation serveur, après le gel de T3. Le module UDPv6 transmet encore la réponse signée. Il livre son dernier mot 280 ns après l’accord et prend la requête de sonde 20 ns plus tard. Le témoin `late` prend la requête en 20 ns. Les 14 cycles supplémentaires expliquent le passage de 183 à 197. La sonde part après la réponse serveur dans ces deux cas. Le [banc de la seconde réponse](../authfollow/README.md) examine les départs les plus rapprochés dans cette situation.

Ces profils synthétiques mesurent les échanges MII simulés pour une seule sonde à la fois. Ils ne qualifient ni un bitstream, ni le comportement sous blocage arbitraire, ni la précision UTC physique.

## Construction du banc

Le [pilote](authpoll.py) vérifie par SHA-256 les deux modules `arty_top_core_client` puis compare leurs déclarations de ports complètes. Il extrait du profil public A03 les seules affectations `key_id`, `rk0`, `rk`, `subkey` et `aes_word`. La dernière active la logique AES déjà présente. Le pilote exige que son expression reste identique après remplacement du bit d’activation. Les ports source dynamiques et les règles de sondage restent ceux du profil français. Les deux premières associations utilisent les clés publiques d’identifiants 1 et 1 024 du [banc OpenSSL](../../../../tools/mixed/check_server_cmac.py). Seule la première émet pendant chaque essai.

Le [cas IPv6](ipv6.py) remplace aussi les deux constantes `up0_addr` et `up0_v6` pour désigner `fe80::99`. Le pilote vérifie la sollicitation du voisin et injecte son annonce sur les broches MII simulées. Les requêtes serveur conservent leurs deux familles ainsi que les cas en clair et signés. Les contrôles du banc d’origine restent actifs, notamment les FCS, checksums UDP, l’association entre nonce, SFD et T1 en RAM, et la comparaison de la signature serveur avec OpenSSL. Le pilote recalcule aussi les 68 octets de chaque sondage avec la clé publique amont 1. Aucun échange ne sort du simulateur.

L’arbitre doit demander exactement 192 cycles lorsqu’il accorde la sonde. Le [contrôle des durées](measure.py) mesure le nombre de fronts à 50 MHz de cet accord jusqu’au dernier mot FCS de la sonde. Il vérifie que la réservation serveur dure 24 cycles en clair ou 160 en signé, plus le solde de ces 192 cycles si le client est déjà servi. Le cas `edge` exige que l’accord client et la prise des métadonnées serveur tombent sur le même front. Avec une réponse signée, la réservation dure alors 352 cycles, soit 7,04 µs.

## Rejeu hors ligne

Définir `d` avec le répertoire de ce rapport, `top` avec le Verilog compact v3 du [banc d’origine](../up/README.md), et `donor` avec le Verilog du client A03 à deux clés publiques obtenu par la [préparation A01](../../cmac-validation-20261230/README.md#rejeu) après élargissement de la génération. Seul le module client de ce dernier est utilisé. Python 3.10 ou plus récent, Icarus Verilog et OpenSSL suffisent au rejeu avec ces deux fichiers.

```bash
set -euo pipefail
work=$(mktemp -d)
python3 -B "$d/authpoll.py" "$top" "$donor" "$work/v4" --max-error-ns 100 > "$work/v4.csv"
python3 -B "$d/authpoll.py" "$top" "$donor" "$work/v6" --ipv6 --max-error-ns 100 > "$work/v6.csv"
diff -u "$d/results.csv" "$work/v4.csv"
diff -u "$d/results6.csv" "$work/v6.csv"
python3 -B "$d/measure.py" "$work/v4" "$work/v4.csv" "$work/v6" "$work/v6.csv" | diff -u "$d/summary.csv" -
```

| Fichier ou module | SHA-256 |
|---|---|
| v3 compact | `fd07ffaf28564923782b04da85f5f154b85b54f78a65e3ae0e007c819d9618ab` |
| A03 complet utilisé comme source des constantes | `faccff53a2d2f4089560c43170660a40f6742d5658beedd4b56b9b1d401901ba` |
| Module client A03, saut de ligne final inclus | `ebe876b229ff6acded7ac22caef51a4f3f0d842d04c6f62719e6252942d537c1` |
| Copie instrumentée IPv4 | `547847b5b00af3ce8df4fcfff2a039e36d4dfa0319ea1239bc29efff872564a6` |
| Copie instrumentée IPv6 | `f43c6d4e72c73ffa4e5d80a7eb79a867e32b5210df480bba3f5573e297835730` |
