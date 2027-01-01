# R02 · Admission IPv4 locale sur le Verilog généré

**Les six assertions du [banc](admission.sv) passent sur 22 pas. Les douze témoins sont atteints.** Les [résultats](results.txt) du 1er janvier 2027 incluent deux contrôles négatifs. Restaurer le rejet du TTL nul ou retirer l’exclusion de la diffusion dirigée sur deux copies temporaires distinctes fait échouer le contrôle attendu. Le [lanceur](prove.py) exige dans chaque cas l’échec d’une assertion du banc et une trace VCD.

## Contrat vérifié

Le banc présente à `ipv4_rx` un datagramme de 28 octets destiné à l’adresse locale, avec cinq mots d’en-tête et deux mots de charge. Il fixe le bit DF, le format Ethernet unicast et une trame sans erreur de liaison. Les adresses IPv4 source et locale, les 256 valeurs du TTL, le champ de somme d’en-tête, le protocole ICMP ou UDP et les 33 longueurs de préfixe de /0 à /32 sont symboliques. Le modèle calcule la somme de contrôle à partir des champs du paquet. Il compare séparément les identifiants réseau et les bits d’hôte pour la diffusion dirigée. Sur /31 et /32, cette exclusion ne s’applique pas.

Le récepteur doit consommer les sept mots et les métadonnées Ethernet. Il doit ensuite avoir transmis exactement une métadonnée et les deux mots intacts sur la voie attendue pour une admission, ou aucun pour un rejet. Le banc contrôle notamment le TTL reçu, l’horodatage et la génération d’horloge. Une somme fausse reste éliminatoire même à TTL nul.

Après le reset au cycle 0, l’entrée maintient chaque mot jusqu’au transfert. Les quatre sorties peuvent être bloquées indépendamment jusqu’au cycle 12 inclus. Elles sont ensuite prêtes. Le bilan au cycle 20 porte sur une seule trame. Les [tâches SBY](admission.sby) gardent les assertions natives du récepteur. Les objectifs de couverture sont ceux du banc, dont les TTL zéro et un, les diffusions locales /24, /25 et /30, une adresse distante en .255, une adresse locale en .255 sous /23, un pair en /31 et une somme incorrecte.

## Rattachement au top

Sur chacune des versions compacte, SFD et en clair, le lanceur suit le masque /24 depuis la configuration jusqu’au client et au classifieur de réception. Il compare intégralement les modules de collecte du préfixe et de classification au Verilog de l’unité testée après normalisation des noms et des ports d’horloge et de reset. Il vérifie que le reset supplémentaire du top scindé reste inutilisé par ces deux modules.

La preuve s’arrête aux sorties IP. Elle ne porte pas sur le traitement ultérieur des huit octets de charge par UDP ou ICMP, les options IP, plusieurs datagrammes successifs, un blocage prolongé ou le comportement sur carte.

## Rejeu local

Depuis la racine du dépôt, après génération des trois tops et de `formal_gen`, définir `TOPS` sur le répertoire contenant `rtl`, `synth/rtl` et `plain`. Les versions utilisées sont SBY 0.72, Yosys 0.66 avec ABC et Z3 4.13.3. Les traces restent dans un répertoire temporaire.

```sh
set -eo pipefail
D=docs/reports/r02-20270101/ipv4/formal
W=$(mktemp -d "$PWD/out/v4-formal.XXXXXXXX")
python3 "$D/prove.py" "${CARGO_TARGET_DIR:-target}/release/formal_gen" "$TOPS" "$W" |
    diff -u "$D/results.txt" -
```
