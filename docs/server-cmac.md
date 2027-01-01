# Clients NTP avec ou sans AES-CMAC

Le profil mixte du serveur natif accepte les requêtes NTP classiques et les requêtes AES-CMAC en IPv4 et IPv6. Sans extension, elles occupent respectivement 48 et 68 octets. Il applique le même limiteur par source aux deux formats. Une requête signée doit porter un identifiant provisionné et un tag valide pour atteindre le limiteur. Le serveur signe la réponse, y compris un éventuel KoD `RATE`, avec la clé de la requête.

**Compatibilité du clair.** Le serveur mixte attend exactement 48 octets de charge NTP en clair. Une requête de 76 octets avec le complément de somme `0x2005` reste sans réponse, même avec une somme UDP correcte. En signé, ce type est exclu à chaque début de champ. Les mêmes octets sont autorisés dans le corps d’un champ opaque. Un amont configuré en clair peut fournir des extensions valides. Voir les [formats vérifiés en IPv4 et IPv6](reports/r02-20270101/extensions/README.md).

Le serveur et le client FPGA vérifient le tag sur l’en-tête NTP de 48 octets
et chaque octet des extensions reçues, après validation de leurs longueurs.
La requête émise par le client et la réponse signée émise par le serveur
contiennent l’en-tête et son MAC.
[RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3)

Le client traite un bloc de 16 octets en 40 cycles, soit 0,80 µs à 50 MHz.
Une réponse sans extension utilise 120 cycles de calcul. À MTU IP de
1 500 octets, la vérification utilise 3 640 cycles en IPv4 et 3 600
cycles en IPv6. T4 reste capturé au SFD de réception.

## Provisionnement

Le fichier de clés suit la syntaxe chrony. Chaque identifiant de 1 à 1 024 correspond à un emplacement de la ROM. Choisir une clé AES-128 aléatoire, distincte et non nulle pour chaque client. Les emplacements absents restent désactivés.

```text
42 AES128 HEX:<32 chiffres hexadécimaux>
```

```sh
cargo run --release -p ntp_fpga --bin top_gen -- out/cmac-server \
  --with-client --native32 --split-clocks --fr-upstream \
  --cmac-server-keys=/chemin/prive/client.keys
```

**Contrôle de génération.** Passer une seule fois `--cmac-server-keys=FICHIER`.
Le générateur refuse la forme séparée par une espace et les doublons avant toute
écriture. Sur `73712ac`, ces erreurs pouvaient laisser une table inattendue.
Contrôler le code de sortie et vérifier une réponse signée sur le candidat.
Une réponse en clair ne valide pas le provisionnement. [Résultats locaux](reports/roadmap-20261230/README.md)

Le fichier de clés, le Verilog généré, les checkpoints Vivado et le bitstream contiennent les clés. Les conserver dans un emplacement privé. Une rotation de clé demande de régénérer et de charger le bitstream. Distribuer à chaque client sa propre clé. Sur un client chrony, le fichier désigné par `keyfile` doit contenir sa clé et la directive `server <adresse-FPGA> key 42` la sélectionne.

## Latence

Le générateur calcule K1 au provisionnement de chaque clé. Une seconde ROM de 16 Kio fournit K1 en parallèle de la clé. Un emplacement désactivé reste nul dans les deux tables. À 50 MHz, sans extension, la vérification prend 120 cycles et la signature en prend 120, soit **4,80 µs** de calcul par échange signé. Chaque bloc supplémentaire de 16 octets, même partiel, ajoute 40 cycles de vérification. À 100 Mbit/s, les 20 octets supplémentaires en réception prennent 1,60 µs sur le lien. Le traitement des mots et les traversées d’horloge contribuent également au délai de retournement observé.

Dans la simulation MII à 100 Mbit/s sans trafic concurrent, le surcoût entre le SFD de la requête et le SFD de la réponse passe de 7,40–7,44 µs à **6,60–6,64 µs** en IPv4 et IPv6. Pour la réception de la réponse complète, les 20 octets supplémentaires en émission ajoutent encore 1,60 µs.

Le serveur compense le coût déterministe de signature dans T3. L’erreur absolue de T3 signé par rapport au SFD émis reste au plus à **31 ns** sur les deux paires de phases testées par famille. Les mesures sont prises à l’interface MII. Sous charge, l’attente derrière une autre trame reste possible.

Le banc suivant génère un serveur avec deux clés publiques de test.
Icarus Verilog simule les requêtes et OpenSSL calcule les signatures
indépendamment du code Rust. Le banc vérifie le rejet d’une signature
invalide, les identifiants 1 et 1 024 et le nombre de cycles AES.
Il rejoue les quatre premières requêtes pendant puis après la purge des
2 048 ensembles. Seul le cache initialisé permet de réutiliser le SFD
confirmé du premier échange valide. La suite alterne IPv4 et IPv6 avec
les mêmes 128 bits d’adresse, puis redémarre le serveur. La clé 1 024
vise le dernier ensemble au premier cycle de décision après la purge.
Cette réponse doit rester classique et la suivante doit pouvoir utiliser
le nouveau SFD.

```sh
cargo build --release -p ntp_fpga --bin top_gen
python3 tools/mixed/check_server_cmac.py target/release/top_gen
```

## Signature du client amont

Le client conserve le nonce complet dès que le mot à l’octet 40 est
accepté. Il relit cette même entrée pour l’octet 44 et pour le dernier
bloc AES-CMAC. En réception, les deux mots de l’origine doivent
correspondre entièrement au nonce ou entièrement au jeton entrelacé.

Le banc suivant utilise deux clés publiques réservées à la simulation.
Il interrompt l’émission pendant 17 cycles entre les mots du nonce et
change les entrées de temps et d’aléa pendant la pause. OpenSSL fournit
la requête signée attendue et trois réponses signées avec extension.
Deux réponses ont une origine incorrecte. Seule la troisième doit
produire un échantillon, avec le T1 confirmé. Le scénario est rejoué
en IPv4 et IPv6.

```sh
GLAUCIDE_CMAC_ID_0=00000001 GLAUCIDE_CMAC_KEY_0=2b7e151628aed2a6abf7158809cf4f3c \
GLAUCIDE_CMAC_ID_1=00000400 GLAUCIDE_CMAC_KEY_1=000102030405060708090a0b0c0d0e0f \
GLAUCIDE_CMAC_PEER6=20010db8000000000000000000000099 GLAUCIDE_UPSTREAM_XLEAVE=1 \
cargo run --release -p ntp_fpga --bin top_gen -- out/opt-diagnostics/rtl-cmac \
  --with-client --native32 --split-clocks --cmac-upstream
python3 tools/mixed/check_client_cmac.py out/opt-diagnostics/rtl-cmac/arty_top.v
```

## Mode entrelacé `xleave`

Le serveur NTPv4 à horloges séparées peut fournir l’horodatage du SFD TX
de l’échange précédent. Dans Chrony, ajouter `xleave` à la directive
`server`. Les clients authentifiés ajoutent aussi `key <identifiant>`.
Les deux formats fonctionnent en IPv4 et en IPv6. [RFC 9769, §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

Le T2 de la réponse précédente sert de cookie. Le serveur l’associe à
l’adresse du client et à son mode d’authentification, puis complète
l’entrée avec le SFD d’une trame confirmée en émission. Le port UDP du
client peut changer entre deux requêtes. Le cache écarte les cookies
consommés, remplacés, invalidés par un saut d’horloge ou âgés d’au moins
2 048 secondes. Cette limite laisse de la marge pour la gigue d’un sondage
toutes les 1 024 secondes. En l’absence d’une entrée utilisable,
le serveur répond en mode classique. Une réponse signée couvre le T3
entrelacé dans son tag AES-CMAC.

Sur un FPGA avec client amont, les requêtes reçues avant la synchronisation
obtiennent une réponse classique de stratum 16, LI 3. Elles ne fixent aucun
seuil d’horodatage dans le cache. Une requête traversant un saut d’horloge
ne peut pas non plus alimenter le cache. Le premier échange synchronisé
fournit le cookie utilisable dès l’échange suivant. Après une correction
arrière, le serveur conserve le seuil atteint avant le saut pour empêcher
la réutilisation d’anciens cookies.

Le [contrôle de génération](reports/clock-step-20261230/README.md) s’applique aux réponses classiques et entrelacées, en clair et signées. Si le serveur observe un saut entre le prélèvement de T2 et le transfert du premier mot de T3 inclus, le client ne reçoit pas cette réponse. Une fois T3 figé, la réponse reste éligible à l’émission. Un saut ultérieur invalide les cookies précédents. Les essais avec [deux sauts](reports/double-step-20261230/two-bit-xleave.csv) et [quatre sauts](reports/four-step-20261230/guarded-xleave.csv) vérifient le rejet même si les corrections s’annulent avant la prise de la requête et qu’un cookie est confirmé.

Au [32 768ᵉ saut cumulé](reports/four-step-20261230/README.md) depuis le reset commun, le serveur scindé cesse de produire de nouvelles réponses jusqu’au prochain reset commun. Cette limite s’applique aux demandes en clair et signées.

Sur le profil discipliné, la perte de synchronisation empêche d’utiliser un cookie à la décision et interdit toute nouvelle sauvegarde pour cet échange, même après retour du verrou. Le serveur écrit le contexte au transfert du dernier mot NTP. La confirmation TX reste nécessaire pour pouvoir le réutiliser. Le mode de simulation sans amont conserve sa politique d’horloge libre.

Le cache comporte deux partitions indépendantes. Chacune comporte 1 024
ensembles de deux entrées. L’une utilise un hachage de l’adresse IP, l’autre
l’identifiant de la clé validée. Chaque ensemble conserve la requête la
plus récente et, si possible, une réponse antérieure confirmée et non
consommée. La comparaison porte sur le cookie complet, l’adresse, la
famille IP, le mode d’authentification et l’identifiant de clé. Au-delà
de deux requêtes concurrentes dans le même ensemble, un échange peut
revenir au mode classique. Une clé partagée et les clients derrière une
même adresse publique peuvent provoquer ce cas.

L’adresse en BRAM code la partition sur un bit et l’index sur dix bits.
Dans la partition signée, l’index vaut l’identifiant de clé moins un.
Chaque entrée conserve 66 bits de contexte (validité, famille IP, T2)
et les 128 bits de l’adresse. Le serveur compare les deux entrées
pendant la fin de la réception ou la vérification CMAC. Il vérifie encore
la validité et la confirmation TX au moment de décider. Une confirmation
arrivée après cette décision peut servir au sondage suivant si la réponse
attend encore son transfert et si la paire a pu être conservée.

La purge invalide les contextes et met les SFD à zéro. Elle ne constitue
pas un effacement intégral des données en mémoire. Le serveur ignore
la dernière lecture simultanée à la purge, qui peut encore présenter
les données antérieures au reset.

Sur le banc IPv4 initial, chaque client envoie une requête classique
puis une requête entrelacée avec le T2 reçu. Les clients reviennent
dans le même ordre et conservent leur port. Les deux versions rendent
une réponse par requête. Le tableau compte uniquement les réponses du
second passage qui réutilisent le SFD du premier.

| Clients sans CMAC | Cache de 256 entrées (`cbf2045`) | Nouveau cache |
|---:|---:|---:|
| 16 | 14 | 16 |
| 64 | 49 | 64 |
| 256 | 95 | 256 |
| 1 024 | 28 | 1 024 |

Le test ci-dessous envoie deux vagues de 1 024 clients IPv4 classiques
puis 1 024 signés, à intervalle intertrame minimal, limiteur désactivé.
Il utilise les mêmes 1 024 adresses consécutives dans les deux partitions
et change de port UDP entre les vagues. En simulation à 100 Mbit/s,
les 4 096 réponses sont arrivées. Les 2 048 réponses du second passage
sont entrelacées, avec au plus **5,12 ns** d’écart absolu par rapport
au SFD du bon client. Les 1 023 intervalles du premier train signé durent
11,0484 ms au total, soit environ 92 600 réponses/s sur cette rafale.
Une autre distribution d’adresses ou une charge prolongée peut donner
des résultats différents.

```sh
NTP_XLEAVE_CLIENTS=1024 cargo test --release -p ntp_fpga --test top_split32 \
  xleave_separate_client_sets_at_minimum_mii_gap -- --nocapture
```

Le test `server_xleave_uses_confirmed_tx_sfd_under_icmp_load` contrôle ce
T3 par rapport au SFD MII de la réponse précédente, sous rafale ICMP avec
et sans CMAC. Le test `server_t3_error_during_mixed_icmp_burst_at_mii_100mbit`
mesure l’écart du mode classique par rapport au SFD de la réponse courante.

## T1 des requêtes vers l’amont

Sur le cœur 32 bits à horloges séparées, le client utilise le SFD TX de
sa propre requête pour calculer le délai et le décalage. Le port MII
signale le départ, puis la logique TX confirme l’horodatage après la fin
de l’émission. Le client conserve séparément les 64 bits du nonce envoyé
pour vérifier le champ Origin, même si la file TX a fait franchir une
seconde ou une limite d’ère. L’amont peut répondre en mode NTP classique.

Une confirmation doit correspondre à un seul des quatre sondages en attente.
Si la réponse est déjà prête, le client attend au plus 31 cycles réseau
(620 ns à 50 MHz) pour obtenir T1. Sans confirmation, il écarte cette
réponse et laisse le sondage ouvert jusqu’à son échéance. Une trame
interrompue ne fournit aucun T1. Le profil à horloge unique conserve
l’estimation de départ.

Le test `client_t1_uses_confirmed_sfd_during_icmp_bursts` contrôle les
requêtes IPv4 et IPv6 avec et sans CMAC sur le modèle MII à 100 Mbit/s.
Deux paires de phases et un ou deux grands échos ICMP donnent 16 mesures.
Avec l’estimation, l’écart entre T1 et le SFD observé allait de −98,77
à −67,62 µs. Avec la confirmation, il se situe entre **+4,89 et +5,12 ns**. Le test exige
une erreur absolue au plus égale à 45 ns. Ces chiffres mesurent le départ
à l’interface MII en simulation. La précision de l’horloge asservie sur
carte reste à mesurer.
