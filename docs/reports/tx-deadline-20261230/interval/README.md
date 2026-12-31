# Intervalle entre le calcul de T3 et le premier mot

Sur v8, **six réponses complètes ont une erreur de 115,251 à 165,310 ns** malgré la détection du retard au magasin. Les pauses se terminent toutes avant l’acceptation du premier mot. Le serveur a déjà figé T3. Une autre trame occupe le MAC et le ralentissement décale la fin de son créneau.

Les [injections](window.py) visent l’ARP précédant une réponse IPv4 signée ou une annonce de voisinage IPv6 précédant une réponse en clair. Le temps est mesuré depuis le début de la simulation. Les indices correspondent à ceux de la [rafale mixte](../repeated/README.md).

| Réponse | Sortie T3 | Premier mot | Pauses | Erreur à 8 ns | Erreur à 21 ns |
|---|---:|---:|---:|---:|---:|
| IPv4 signée nº 8 | 138 395 ns | 141 255 ns | 8 × 20 ns | −155,065 ns | −165,077 ns |
| IPv4 claire nº 11 | 160 615 ns | 160 975 ns | 3 × 40 ns | −115,251 ns | −165,310 ns |
| IPv6 claire nº 4 | 100 955 ns | 101 315 ns | 3 × 40 ns | −135,042 ns | −145,053 ns |

Dans cinq [traces](v8.csv), le magasin mesure zéro cycle de retard. Dans la sixième, il en mesure quatre. Le dernier front TX retardé atteint les synchroniseurs après le premier mot. Aucune pause isolée ne déclenche la quarantaine.

## Comparaison expérimentale

Le [prototype sur copie du Verilog](compare.py) compare la fraction de seconde effectivement envoyée à celle de la marque de départ corrigée. Les 36 essais utilisent exclusivement des réponses classiques et des écarts inférieurs à une demi-seconde. La [série](compare.csv) couvre les 26 scénarios principaux, quatre essais aux limites et les six injections ci-dessus. Sur 360 réponses, le prototype en écarte 55, toutes au-delà de 100 ns. Les 305 autres restent à 94,995 ns au plus de la référence simulée.

Cette expérience ignorerait un décalage d’une seconde entière et confondrait un ancien T3 entrelacé avec un retard. Le [circuit suivant](../../tx-accuracy-20261230/README.md) utilise les 64 bits du temps et transporte le mode avec la trame.

## Rejeu historique

Avec les [variables du lot](../README.md#rejeu), la seconde commande nécessite aussi le RTL compact v7.

```bash
python3 -B "$d/interval/window.py" "$top" "$work/window" | diff -u "$d/interval/v8.csv" -
python3 -B "$d/interval/compare.py" out/tx-admission-20261230/v7/rtl/arty_top.v "$top" "$work/compare" | diff -u "$d/interval/compare.csv" -
```
