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
