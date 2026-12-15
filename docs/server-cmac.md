# Clients NTP avec ou sans AES-CMAC

Le profil mixte du serveur natif accepte les requêtes NTP classiques de 48 octets et les requêtes AES-CMAC de 68 octets, en IPv4 et IPv6. Il applique le même limiteur par source aux deux formats. Une requête signée doit porter un identifiant provisionné et un tag valide pour atteindre le limiteur. Le serveur signe la réponse, y compris un éventuel KoD `RATE`, avec la clé de la requête.

Le profil couvre les 48 octets de l’en-tête NTP. Les paquets avec champs d’extension sont hors du profil. Côté client authentifié, configurer explicitement la clé pour que le client exige une réponse signée.

## Provisionnement

Le fichier de clés suit la syntaxe chrony. Chaque identifiant de 1 à 1 024 correspond à un emplacement de la ROM. Choisir une clé AES-128 aléatoire, distincte et non nulle pour chaque client. Les emplacements absents restent désactivés.

```text
42 AES128 HEX:<32 chiffres hexadécimaux>
```

```sh
cargo run --release -p ntp_fpga --bin top_gen -- out/cmac-server \
  --with-client --native32 --split-clocks --aconet-upstream \
  --cmac-server-keys=/chemin/prive/client.keys
```

Le fichier de clés, le Verilog généré, les checkpoints Vivado et le bitstream contiennent les clés. Les conserver dans un emplacement privé. Une rotation de clé demande de régénérer et de charger le bitstream. Distribuer à chaque client sa propre clé. Sur un client chrony, le fichier désigné par `keyfile` doit contenir sa clé et la directive `server <adresse-FPGA> key 42` la sélectionne.

## Latence

À 50 MHz, le moteur dérive la sous-clé de CMAC et vérifie l’en-tête en 160 cycles. Il signe l’en-tête de réponse en 120 cycles. Ces 280 cycles représentent 5,60 µs de calcul. À 100 Mbit/s, les 20 octets supplémentaires en réception prennent 1,60 µs sur le lien. Le traitement des mots et les traversées d’horloge contribuent également au délai de retournement observé.

Dans la simulation MII à 100 Mbit/s sans trafic concurrent, le temps du SFD de la requête au SFD de la réponse augmente de **7,40 à 7,44 µs** en IPv4 et en IPv6. Pour la réception de la réponse complète, les 20 octets supplémentaires en émission ajoutent encore 1,60 µs.

Le serveur compense le coût déterministe de signature dans T3. L’erreur absolue de T3 signé par rapport au SFD émis reste au plus à **31 ns** sur les deux paires de phases testées par famille. Les mesures sont prises à l’interface MII. Sous charge, l’attente derrière une autre trame reste possible. Le débit soutenu avec authentification doit être mesuré séparément.

## Mode entrelacé `xleave`

Le serveur NTPv4 à horloges séparées peut fournir l’horodatage du SFD TX
de l’échange précédent. Dans Chrony, ajouter `xleave` à la directive
`server`. Les clients authentifiés ajoutent aussi `key <identifiant>`.
Les deux formats fonctionnent en IPv4 et en IPv6. [RFC 9769, §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

Le T2 de la réponse précédente sert de cookie. Le serveur l’associe à
l’adresse du client et à son mode d’authentification, puis complète
l’entrée avec le SFD d’une trame confirmée en émission. Le port UDP du
client peut changer entre deux requêtes. Le cache de 256 emplacements
écarte les cookies consommés, remplacés, invalidés par un saut d’horloge
ou âgés d’au moins 1 024 secondes. En l’absence d’une entrée utilisable,
le serveur répond en mode classique. Une réponse signée couvre le T3
entrelacé dans son tag AES-CMAC.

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
