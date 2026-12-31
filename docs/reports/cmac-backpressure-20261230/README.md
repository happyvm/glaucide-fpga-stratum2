# A03 · Authentification des amonts lorsque les files se remplissent

**Aucun passage en clair sur les deux associations qui exigent AES-CMAC dans les 12 scénarios simulés.** Le [client généré](../../../rtl/src/ntp_client32.rs) a émis 32 sondages signés conformes à OpenSSL. Les huit sondages en clair sont tous partis vers le troisième amont, explicitement configuré sans clé sur le banc. Les huit sondages expirés ont chacun produit un seul événement `miss`, puis le même amont a fourni une mesure valide au sondage suivant, sans reset.

## Résultats du 30 décembre 2026

Le [banc Icarus](pressure.sv) alimente le module de 50 MHz et son canal de données RX généré. Le [pilote Python](check.py) compare le contenu intégral de chaque sondage aux octets attendus, y compris les champs entrelacés et le tag OpenSSL. Les réponses sont présentées dès que le canal le permet. Les [12 lignes du relevé](results.csv) totalisent 712 réponses et 33 824 mots de données. Tous les mots entrés ont été consommés.

| Associations | Réponses présentées | Mesures acceptées | Rejets |
|---|---:|---:|---:|
| IPv4 signée, clé publique 1, et IPv6 signée, clé publique 1 024 | 568 | 24 | 544 |
| Témoin IPv4 en clair sur le troisième emplacement | 144 | 8 | 136 |

Sur les deux associations signées, les 544 rejets se répartissent ainsi.

| Cas | Nombre |
|---|---:|
| Réponse en clair avec la bonne origine, dont huit réponses présentées à l’expiration | 136 |
| Mauvais identifiant ou signature produite avec la clé de l’autre amont | 128 |
| Tag altéré sur un message court ou à la limite de la MTU IP de 1 500 octets | 128 |
| Tag tronqué de quatre octets | 64 |
| KoD DENY au tag altéré | 64 |
| Copie immédiate d’une réponse déjà consommée | 24 |

Le troisième emplacement reçoit 128 réponses portant une signature étrangère, huit témoins en clair et huit copies. Le banc exige un unique échantillon par témoin valide, avec le bon emplacement, le RefID propre à la réponse, le décalage, le délai et T4 attendus. Il surveille aussi les décisions d’acceptation internes et interdit tout effet KoD dans ce corpus.

## Saturation et reprise

Chaque scénario est rejoué en suspendant les transferts pendant **0, 17, 257 et 4 096 cycles** par point de blocage. À 50 MHz, le dernier palier correspond à 81,92 µs par point. Les sorties bloquées sont les métadonnées de requête, le second mot du nonce, le dernier mot du tag, l’échantillon et l’indication d’expiration.

- **Scénario 0.** Deux tours de sondage sur les trois associations. Une réponse en clair pour l’amont IPv4 signé attend pendant la signature et les blocages TX du sondage IPv6. Les réponses valides arrivent dans l’ordre signé IPv4, clair IPv4, signé IPv6. Le deuxième tour propose le mode entrelacé et reçoit une réponse classique soumise à la même exigence de signature.
- **Scénarios 1 et 2.** Un seul amont signé, respectivement IPv4 et IPv6. Le premier sondage ne reçoit aucune réponse admissible. Le banc avance l’heure locale de deux secondes, maintient une réponse en attente devant la sortie `miss` bloquée, puis vérifie la reprise sur un nouveau sondage signé. Le compteur d’époque reste à zéro.

Dans chaque cas, les deux places du canal RX de 38 bits sont réellement occupées pendant la vérification. Le cumul `full_verify` atteint 259 240 cycles sur 259 520 cycles de vérification. La file est également pleine pendant les **34 960 cycles** de blocage des échantillons, et pendant les 960 cycles de signature des sondages IPv6 du scénario mixte. Les métadonnées de la réponse IPv4 attendent durant 26 220 cycles de blocage TX simultané. Les colonnes de durée se recoupent. Elles ne s’additionnent pas pour calculer une latence réseau.

## Profil complet aux broches MII avec service en clair

**Le serveur atteint la strate 2 au quatrième tour dans les deux ordres d’arrivée.** Les 16 sondages sortants sont signés. Sur 48 réponses amont, les 20 messages en clair avec la bonne origine, les huit signatures altérées et les quatre doublons sont rejetés. Les 16 réponses valides produisent chacune un échantillon transmis intact au domaine de synchronisation. Les deux registres de joignabilité passent successivement par 1, 3, 7 et 15. Dans chaque scénario, les trois demandes NTP de service du premier tour reçoivent LI 3 et strate 16. Le témoin après acquisition reçoit LI 0 et strate 2.

Le [banc MII](mii.sv) instancie `arty_top` avec ses cinq horloges, ses deux amonts signés et le serveur en clair. Le [pilote](mii.py) fournit les réponses ARP et NDP comme trames Ethernet. Il récupère pour chaque sondage le nonce et la confirmation de T1 après traversée d’horloge. Il signe alors la réponse avec OpenSSL et l’injecte par les broches MII simulées. La simulation attend le pilote pendant cette préparation. Le décodage TX vérifie le préambule, les FCS, les datagrammes UDP, les signatures et la correspondance entre nonce émis, SFD et confirmation.

Les [traces par réponse](mii.csv) couvrent les deux ordres d’arrivée IPv4 et IPv6 sur quatre tours sans reset entre les tours. Au premier tour, le client réserve les deux sondages pendant qu’un écho ICMP de 1 452 octets de données occupe TX. Le délai entre le transfert des métadonnées de requête et le SFD vaut 121,333 µs en IPv4 et 129,153 µs en IPv6. Un second écho est en cours d’émission quand le client analyse les premières réponses en clair et à tag altéré.

Le [relevé de charge](mii-load.csv) cumule les cycles réseau depuis le début de chaque scénario. Les colonnes `full_plain4` et `full_plain6` exigent simultanément une vérification AES, les deux places du canal de données occupées et les métadonnées d’une réponse en clair de 48 octets bloquées à l’entrée du client. L’état plein résulte des trames à la MTU et de celles qui suivent avec le délai intertrame de douze octets. Aucun blocage artificiel n’est appliqué aux canaux de ce second banc.

| Mesure dans chaque scénario | Résultat |
|---|---:|
| File pleine pendant la vérification au premier tour | 6 927 cycles sur 8 040 |
| Dont réponse en clair IPv4 en attente | 3 340 cycles, soit 66,8 µs |
| Dont réponse en clair IPv6 en attente | 3 220 cycles, soit 64,4 µs |
| Vérification pendant une émission MII | 400 cycles |

Sur les deux scénarios réunis, le délai entre le SFD RX et l’échantillon valide varie de 65,473 à 67,893 µs au premier tour, puis de 15,433 à 17,053 µs aux tours suivants. L’écart `(T4 − T1) − (SFD RX − SFD TX)` va de −9,13 à −8,82 ns sur les 48 réponses. La comparaison porte sur les impulsions SFD internes du MII simulé à phases fixes. Elle ne mesure pas la précision absolue de la carte. Le banc recalcule le décalage et le délai de chaque mesure à partir de T1, T4 et des deux horodatages distants injectés. Il vérifie que le résultat conservé par le filtre appartient à l’historique valide du pair.

**Accélération de l’horloge NTP.** Le banc ajoute deux fois 250 ms à l’accumulateur avant les premiers sondages pour avancer les échéances d’amorçage et de résolution. Il ajoute deux secondes entre les tours suivants après vidage des échanges. Ces avances ne passent pas par la commande de saut du servo. La génération reste à zéro. Aucune avance n’intervient entre la réservation d’un sondage et la remise de son échantillon. Les durées entre tours ne mesurent donc pas le temps réel d’acquisition.

## Profil complet avec service mixte et amonts signés

**Les huit réponses signées et les huit réponses en clair du serveur sont conformes.** Le second profil active simultanément `--cmac-upstream` et `--cmac-server-keys`. Les deux rôles utilisent les mêmes deux clés publiques de test. Le pilote vérifie sur le MII le port de destination, l’origine NTP, la longueur, LI, la strate et, pour chaque réponse signée, l’identifiant de clé et le tag OpenSSL. Dans chaque ordre d’arrivée, les trois demandes signées et les trois en clair du premier tour reçoivent LI 3 et strate 16. Après acquisition, les témoins IPv4 en clair et IPv6 signé reçoivent tous deux LI 0 et strate 2.

Le [relevé amont du profil mixte](mii-mixed.csv) reproduit les 16 sondages signés, les 16 mesures acceptées, les 20 rejets en clair, les huit signatures altérées rejetées et les quatre doublons écartés. Le premier SFD RX d’une demande de service signée se situe après les deux réservations de sondage et avant le premier SFD TX de sondage. Les deux autres demandes signées s’insèrent chacune entre la réponse amont à tag altéré à la MTU et la réponse en clair suivante. Les deux moteurs AES fonctionnent alors en parallèle.

| Mesure au premier tour dans chaque ordre | Cycles à 50 MHz | Durée |
|---|---:|---:|
| AES serveur actif avec les deux sondages en attente de confirmation TX | 240 | 4,8 µs |
| AES serveur actif pendant une vérification amont | 480 | 9,6 µs |
| File pleine pendant une vérification amont | 5 775 sur 8 040 | 115,5 µs |
| Dont réponse en clair IPv4 en attente | 2 804 | 56,08 µs |
| Dont réponse en clair IPv6 en attente | 2 604 | 52,08 µs |

Dans le [relevé de charge mixte](mii-mixed-load.csv), `signed_services` et `plain_services` dénombrent les réponses de chaque tour. Les compteurs de cycles sont cumulatifs. Le délai SFD RX vers échantillon valide vaut 53,153 à 57,173 µs au premier tour, puis 15,433 à 17,053 µs. L’écart sur les horodatages amont reste compris entre −9,13 et −8,83 ns. L’insertion des demandes signées espace davantage les réponses amont. Les différences de durée entre profils ne mesurent donc pas un gain de performance.

## Portée et suite d’A03

Le banc direct active le troisième emplacement sur les entrées du module et présente directement les métadonnées. Le banc MII conserve la configuration des deux amonts signés. La [matrice A01](../cmac-validation-20261230/README.md) couvre les tailles et les tags. Les [tests Rust d’intégration](../../../rtl/tests/support/ntp_rfc_auth.rs) couvrent aussi l’isolation des associations.

La qualification fonctionnelle en simulation couvre désormais les deux fonctions CMAC actives dans le même top. La charge reste finie. Le banc ne mesure ni la perte sous débordement de la FIFO Ethernet, ni le débit soutenu sur carte, ni la récupération d’un appareil déjà synchronisé après perte de majorité. Le profil mixte à deux clés publiques ne qualifie pas les ressources et le timing d’une implémentation physique.

Le [lot D02](../discipline-20261230/README.md) élargit la perte à 18 bits. Le pilote choisit la largeur du client généré et vérifie aussi la génération zéro sur le nouveau profil. Le rejeu des douze cas directs et des deux séries MII reproduit les cinq CSV.

## Rejeu hors ligne

Utiliser le Verilog amont à deux clés publiques et mode entrelacé produit par la [préparation A01](../cmac-validation-20261230/README.md#rejeu). Depuis la racine du dépôt, avec le même répertoire `work` et les mêmes outils.

```sh
d=docs/reports/cmac-backpressure-20261230
python3 "$d/check.py" "$work/upstream/arty_top.v" --output "$work/backpressure.csv"
diff -u "$d/results.csv" "$work/backpressure.csv"
python3 "$d/mii.py" "$work/upstream/arty_top.v" --output "$work/mii.csv"
diff -u "$d/mii.csv" "$work/mii.csv"
diff -u "$d/mii-load.csv" "$work/mii-load.csv"

# Utiliser le dernier générateur de la préparation A01, compilé avec les clés amont.
printf '%s\n' '1 AES128 HEX:2b7e151628aed2a6abf7158809cf4f3c' \
    '1024 AES128 HEX:000102030405060708090a0b0c0d0e0f' > "$work/public.keys"
target/release/top_gen "$work/mixed" --with-client --native32 --split-clocks \
    --cmac-upstream --cmac-server-keys="$work/public.keys"
python3 "$d/mii.py" "$work/mixed/arty_top.v" --mixed --output "$work/mii-mixed.csv"
diff -u "$d/mii-mixed.csv" "$work/mii-mixed.csv"
diff -u "$d/mii-mixed-load.csv" "$work/mii-mixed-load.csv"
```

Pour limiter la mémoire cumulée, le rejeu du profil mixte a séparé les deux étapes de `mii.py`. Icarus a compilé le banc avant le lancement du pilote Python.

```sh
sim=$(mktemp -d)
iverilog -g2012 -DCHECK_METADATA -DCHECK_SELECTION -s cmac_mii \
    -o "$sim/mii.vvp" "$work/mixed/arty_top.v" "$d/mii.sv"
PYTHONPATH="$d" python3 -B -c \
    'from pathlib import Path; import mii, sys; mii.run(Path(sys.argv[1]), True, Path(sys.argv[2]))' \
    "$sim" "$work/mii-mixed.csv"
```

| Module du Verilog simulé | SHA-256 |
|---|---|
| `arty_top_core_client`, échantillons sur 380 bits | `146ca85eff4e9535446043fad4db0adfb797ca805f38dd98db0deb03bfaf45c4` |
| `arty_top_core_server`, profil mixte | `97eeae0821a0d503b903ae309b1fafed15c07890126f1f84ab335f6399dc298d` |
| `arty_top_txhdl_chan`, instancié avec `W=38` | `fe8981e18f2f67da377c1fd04a54bbcd69b5f048157236c691afc5452c9233d7` |
| Fichier `arty_top.v` complet du profil amont | `9a87ad98ddeef3a073e1435e73fa57b4898d362b39d688406896c3b69ba7ea02` |
| Fichier `arty_top.v` complet du profil mixte | `b6613dd59d931c1203c0a2687781e5c15cbbd7d7ac2c87eef176ae9858ff6544` |
