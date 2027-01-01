# R02 · Première mise à l’heure du profil France

**Le premier réglage ne peut plus accepter une date antérieure à celle de la génération du Verilog.** Le [servo](../../../../rtl/src/servo.rs#L638) reste en acquisition et le serveur reste en strate 16 tant que la date ne convient pas. Le refus ne consomme ni la première correction ni son T4. Le client reprend seul lorsque les conditions ordinaires de sélection et de synchronisation sont satisfaites.

## Contrat et portée

- [Génération](../../../../rtl/src/bin/top_gen.rs#L204) avec `--with-client --native32 --split-clocks --fr-upstream`. Le plancher est la seconde UTC à laquelle `top_gen` élabore l’image. Une valeur décimale `SOURCE_DATE_EPOCH` en secondes Unix permet de reproduire une génération. Une chaîne invalide interrompt la génération France. Les [configurations](../../../../rtl/src/config.rs#L251) avec et sans serveur signé utilisent le même plancher. La simulation Rust du profil France utilise le 1er janvier 2025 pour conserver ses séquences historiques. Les autres profils conservent leur réglage antérieur.
- **Saut initial.** Le servo additionne l’offset à la date locale en 32.32 avant de tester les secondes. La retenue fractionnaire compte. L’intervalle admis va de la date de l’image incluse à une demi-ère plus tard exclue, soit environ 68 ans. Le passage par zéro en 2036 est normal dans cet intervalle. Une date 32.32 ne distingue pas deux époques éloignées d’une ère entière. Voir la [RFC 5905 §8](https://www.rfc-editor.org/rfc/rfc5905.html#section-8).
- **Correction progressive.** À 128 ms ou moins en valeur absolue, la date locale doit aussi être admissible puisqu’elle ne saute pas. Le servo laisse passer le temps jusqu’à une nouvelle correction recevable.
- **Après acquisition.** Le contrôle initial ne remplace ni la confirmation D1 ni le seuil PANIC et sa reprise D3. Une date plausible supérieure au plancher peut rester fausse. Le circuit ne mémorise pas la dernière date avant coupure. Un horodatage de génération dans le futur peut retarder la synchronisation, un horodatage ancien élargit la plage acceptée. Vérifier la date de construction et les amonts lors du déploiement.

La [RFC 8633 §5.2](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.2) recommande un plancher et déconseille d’ignorer systématiquement PANIC sans supervision suffisante. La [fiche 57](../ntp.psv#L57) distingue le correctif initial, l’absence de RefID INIT et l’exploitation. La supervision du site reste à vérifier. Un saut D1 confirmé après acquisition peut encore ramener l’horloge sous ce plancher. La [valeur au reset](../../../../rtl/tests/sync_state.rs#L158) et la [sélection du RefID](../../../../rtl/src/ntp_server32.rs#L624) font l’objet de contrôles distincts.

## Vérification hors carte

| Contrôle | Résultat |
|---|---|
| [Servo Rust](../../../../rtl/tests/servo.rs) et [référence Python](../../../../tools/golden/ntpclient/servo.py) | Comparaison modulaire, voisinage du plancher à une unité 32.32, limite de demi-ère, corrections progressives et reprise. |
| [Client France mixte](../../../../rtl/tests/client_sync.rs#L189) | Quatre sources concordantes. Neuf tours en strate 16 avec horodatage de référence nul puis neuf en strate 2 au franchissement de l’ère. |
| [Preuve locale](results.txt) | Les trois [images](../icmp4/inputs.sha256) du 1er janvier 2027 contiennent le même servo. Sept assertions par induction, sept témoins et deux contre-épreuves détectées, suppression du filtre et oubli de la date locale en correction progressive. |
| [Régression D1](confirmation.txt) | Les 22 assertions du filtre, de la sélection et des fenêtres passent. Le témoin de confirmation avec minimum inchangé reste atteignable et la contre-épreuve échoue comme attendu. |
| [Co-simulation](../icmp4/cosim.csv) | Comparaison des sorties Rust et Verilog des bancs du servo, de la synchronisation et du top scindé. |

Le [moniteur](acquisition.svh) recalcule la distance sur 64 bits, la taille du décalage et la commande enregistrée. Il réutilise les conditions existantes de génération et de fraîcheur du servo. Sa preuve s’arrête à la commande du servo. Les tests de synchronisation couvrent la remontée en strate 2. Le banc historique avec indisponibilité du PHY de sept secondes utilise une configuration accélérée sans plancher. Il ne valide pas cette règle.

## Rejeu

Préparer les trois profils selon la [procédure commune](../icmp4/README.md#rejeu-hors-carte). Avec les mêmes variables et un répertoire de résultats neuf, exécuter depuis la racine du dépôt.

```bash
C=docs/reports/r02-20270101/cold
python3 "$C/prove.py" "$TOPS" "$W/cold" | diff -u "$C/results.txt" -
python3 "$C/../discipline/integration/confirmation/prove.py" \
    "$TOPS/rtl/arty_top.v" "$TOPS/synth/rtl/arty_top.v" "$W/confirmation" |
    diff -u "$C/confirmation.txt" -
```
