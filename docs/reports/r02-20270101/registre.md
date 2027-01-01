# R02 · Registre de qualification du 1er janvier 2027

**417 fiches sur 33 RFC** en complément des [293 correspondances R01](../rfc-20261230/matrix.md). Décompte par verdict sur le périmètre indiqué dans chaque fiche, 209 « établi », 70 « limité », 38 « écart », 0 « ouvert », 33 « P2 », 67 « hors rôle ».

La [relecture finale](finale/README.md) distingue les corrections nécessaires et les décisions de profil. Voir les avis [IPv4 et UDP](finale/ipv4.md), [IPv6 et voisinage](finale/ipv6.md) et [NTP](finale/ntp.md).

Le verdict « établi » vise la condition et le banc cités. « Limité » précise une hypothèse ou une restriction de portée. « Écart » identifie une différence avec le texte. « Ouvert » demande un résultat supplémentaire. P2 suit les reports explicites R04 à R06. « Hors rôle » inclut aussi les conditions absentes. Une fiche peut regrouper des clauses indissociables ou isoler un cas particulier. Les obligations d’exploitation et celles de l’hôte IP complet ne deviennent pas toutes des critères du service NTP v1.

Le [relevé des termes](reperes.csv) retrouve 2131 occurrences, dont 794 dans les intervalles annotés. Un recoupement de lignes indique un passage à lire, sans établir le respect de toutes ses clauses. Les occurrences restantes incluent notamment des définitions, des exemples et des rôles étrangers au profil. Les formulations sans mot clé exigent aussi une lecture du texte. Cette indexation ne certifie pas l’exhaustivité normative. Les lignes comptent les sauts LF des [éditions figées](../rfc-20261230/sources.sha256). Les titres de section du CSV sont indicatifs.

[768](#rfc-768) · [791](#rfc-791) · [826](#rfc-826) · [894](#rfc-894) · [1071](#rfc-1071) · [1122](#rfc-1122) · [1305](#rfc-1305) · [1321](#rfc-1321) · [1624](#rfc-1624) · [2464](#rfc-2464) · [2474](#rfc-2474) · [3168](#rfc-3168) · [4291](#rfc-4291) · [4330](#rfc-4330) · [4443](#rfc-4443) · [4493](#rfc-4493) · [4861](#rfc-4861) · [4862](#rfc-4862) · [5227](#rfc-5227) · [5905](#rfc-5905) · [6056](#rfc-6056) · [6437](#rfc-6437) · [6724](#rfc-6724) · [6864](#rfc-6864) · [6946](#rfc-6946) · [7821](#rfc-7821) · [7822](#rfc-7822) · [8200](#rfc-8200) · [8573](#rfc-8573) · [8633](#rfc-8633) · [9109](#rfc-9109) · [9748](#rfc-9748) · [9769](#rfc-9769)

## Fiches à rapprocher du profil v1

Les numéros renvoient à la ligne du fichier de chaque domaine. La catégorie reprend la force annotée la plus élevée de la fiche. Une restriction peut concerner un autre rôle ou une configuration absente. La [relecture](relecture.md) doit aussi examiner les formulations sans mot clé et vérifier les preuves des fiches établies.

| Force | Verdict | Nombre | IPv4 | IPv6 | NTP |
|---|---|---:|---|---|---|
| Obligation ou interdiction | écart | 19 | [64](ipv4.psv#L64) [74](ipv4.psv#L74) [78](ipv4.psv#L78) [92](ipv4.psv#L92) [107](ipv4.psv#L107) [116](ipv4.psv#L116) [119](ipv4.psv#L119) [124](ipv4.psv#L124) [138](ipv4.psv#L138) [155](ipv4.psv#L155) [157](ipv4.psv#L157) [159](ipv4.psv#L159) [162](ipv4.psv#L162) [163](ipv4.psv#L163) | [22](ipv6.psv#L22) [62](ipv6.psv#L62) [86](ipv6.psv#L86) [99](ipv6.psv#L99) | [9](ntp.psv#L9) |
| Obligation ou interdiction | limité | 36 | [22](ipv4.psv#L22) [27](ipv4.psv#L27) [28](ipv4.psv#L28) [33](ipv4.psv#L33) [66](ipv4.psv#L66) [72](ipv4.psv#L72) [104](ipv4.psv#L104) [108](ipv4.psv#L108) [110](ipv4.psv#L110) [114](ipv4.psv#L114) [123](ipv4.psv#L123) [125](ipv4.psv#L125) [134](ipv4.psv#L134) [137](ipv4.psv#L137) | [9](ipv6.psv#L9) [10](ipv6.psv#L10) [20](ipv6.psv#L20) [21](ipv6.psv#L21) [42](ipv6.psv#L42) [58](ipv6.psv#L58) [68](ipv6.psv#L68) [71](ipv6.psv#L71) [88](ipv6.psv#L88) [95](ipv6.psv#L95) [96](ipv6.psv#L96) [115](ipv6.psv#L115) [121](ipv6.psv#L121) [140](ipv6.psv#L140) | [7](ntp.psv#L7) [12](ntp.psv#L12) [19](ntp.psv#L19) [44](ntp.psv#L44) [49](ntp.psv#L49) [52](ntp.psv#L52) [53](ntp.psv#L53) [64](ntp.psv#L64) |
| Recommandation | écart | 19 | [61](ipv4.psv#L61) [67](ipv4.psv#L67) [158](ipv4.psv#L158) [160](ipv4.psv#L160) | [32](ipv6.psv#L32) [36](ipv6.psv#L36) [43](ipv6.psv#L43) [46](ipv6.psv#L46) [48](ipv6.psv#L48) [64](ipv6.psv#L64) [75](ipv6.psv#L75) [102](ipv6.psv#L102) [105](ipv6.psv#L105) [110](ipv6.psv#L110) [148](ipv6.psv#L148) | [8](ntp.psv#L8) [17](ntp.psv#L17) [21](ntp.psv#L21) [76](ntp.psv#L76) |
| Recommandation | limité | 26 | [3](ipv4.psv#L3) [9](ipv4.psv#L9) [57](ipv4.psv#L57) [59](ipv4.psv#L59) [75](ipv4.psv#L75) [95](ipv4.psv#L95) [99](ipv4.psv#L99) [142](ipv4.psv#L142) [174](ipv4.psv#L174) | [3](ipv6.psv#L3) [69](ipv6.psv#L69) [141](ipv6.psv#L141) | [22](ntp.psv#L22) [27](ntp.psv#L27) [28](ntp.psv#L28) [30](ntp.psv#L30) [46](ntp.psv#L46) [48](ntp.psv#L48) [54](ntp.psv#L54) [56](ntp.psv#L56) [57](ntp.psv#L57) [58](ntp.psv#L58) [63](ntp.psv#L63) [82](ntp.psv#L82) [89](ntp.psv#L89) [90](ntp.psv#L90) |
| Description | écart | 0 | — | — | — |
| Description | limité | 8 | [5](ipv4.psv#L5) [13](ipv4.psv#L13) [19](ipv4.psv#L19) [40](ipv4.psv#L40) [53](ipv4.psv#L53) | [14](ipv6.psv#L14) [59](ipv6.psv#L59) | [3](ntp.psv#L3) |

## RFC 768

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc768.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-768)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-1](ipv4.psv#L1) | Introduction | 21-25 | DESCRIPTION | Service de datagrammes sans garantie de livraison | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Les échéances et confirmations des sondes relèvent du client NTP. Aucun flux ordonné attendu. |
| [ipv4-2](ipv4.psv#L2) | Format | 31-43 | DESCRIPTION | Émission de l’en-tête UDP | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Les deux ports complets, la longueur et la somme occupent quatre champs de seize bits dans cet ordre. |
| [ipv4-3](ipv4.psv#L3) | Fields | 48-51,66-67 | should | Retour au port source indiqué | **limité** | [ntp_server32.rs](../../../rtl/src/ntp_server32.rs) · Les réponses NTP visent le port du demandeur. Le profil écarte les sources 0, 7, 13, 17, 19 et 37. |
| [ipv4-4](ipv4.psv#L4) | Fields | 69-71 | DESCRIPTION | Émission de la longueur incluant huit octets | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · La longueur envoyée compte aussi l’en-tête et dépend du nombre réel d’octets. |
| [ipv4-5](ipv4.psv#L5) | Fields | 69-71 | DESCRIPTION | Réception des longueurs UDP | **limité** | [udp_rx32.rs](../../../rtl/src/udp_rx32.rs) · La longueur doit correspondre à la charge IP. Le datagramme vide de longueur huit est valide en UDP mais ne livre aucun message NTP. |
| [ipv4-6](ipv4.psv#L6) | Fields | 73-90 | DESCRIPTION | Somme avec pseudo-en-tête et dernier octet impair | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Les adresses, le protocole et la longueur complètent les mots UDP. Les octets absents du dernier mot valent zéro. |
| [ipv4-7](ipv4.psv#L7) | Fields | 92-95 | DESCRIPTION | Zéro calculé en émission | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · La conversion finale réserve 0xffff au résultat nul. Aucune émission sans somme. |
| [ipv4-8](ipv4.psv#L8) | Fields | 92-95 | DESCRIPTION | Zéro reçu en IPv4 | **établi** | [README.md](../../../docs/reports/network-20261230/README.md) · Le banc distingue somme absente autorisée et somme présente de valeur 0xffff soumise à vérification. |
| [ipv4-9](ipv4.psv#L9) | User Interface | 100-108 | should | Ouverture et choix des ports et adresses | **limité** | [udp_rx32.rs](../../../rtl/src/udp_rx32.rs) · Écoute spécialisée sur le port configuré et les retours des sondes. Aucune interface générale de création de ports. |
| [ipv4-10](ipv4.psv#L10) | IP Interface | 127-130 | must | Identification des deux adresses et du protocole | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le descripteur conserve les deux adresses et le protocole. Le chemin UDP reçoit les datagrammes classés comme tels. |
| [ipv4-11](ipv4.psv#L11) | Protocol Number | 141-145 | DESCRIPTION | Numéro de protocole UDP | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Le protocole IPv4 porté par les demandes d’émission UDP vaut 17. |

## RFC 791

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc791.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-791)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-12](ipv4.psv#L12) | 3.1 | 858-866 | DESCRIPTION | Version et longueur en mots | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Version 4 et IHL de 5 à 15. Le début de charge tient compte des mots supplémentaires. |
| [ipv4-13](ipv4.psv#L13) | 3.1 | 889-895,929 | DESCRIPTION | Octet de service | **limité** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Émission à zéro. Lecture actuelle selon 2474 et 3168, sans service différencié annoncé. |
| [ipv4-14](ipv4.psv#L14) | 3.1 | 956-960 | DESCRIPTION | Longueur totale | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Vingt octets fixes ajoutés à la charge. Le bourrage Ethernet reste extérieur. |
| [ipv4-15](ipv4.psv#L15) | 3.1 | 961-968 | must | Réception de 576 octets même en fragments | **P2** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · R04 couvre le réassemblage absent. Une capacité de trame suffisante ne couvre pas les fragments. |
| [ipv4-16](ipv4.psv#L16) | 3.1 | 974-991 | must | Identification et drapeaux à l’émission | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Le bit réservé et MF sont nuls, DF vaut un. Identifiant constant autorisé par 6864 pour ce format atomique. |
| [ipv4-17](ipv4.psv#L17) | 3.1 | 993-998 | DESCRIPTION | Décalage des fragments | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Un décalage non nul ou MF exclut la livraison. Réassemblage reporté en R04. |
| [ipv4-18](ipv4.psv#L18) | 3.1 | 1010-1018 | must | Durée de vie à la destination finale | **établi** | [README.md](../../../docs/reports/r02-20270101/ipv4/README.md) · Règle particulière de livraison locale de la RFC 1122 §3.2.1.7 appliquée au destinataire final. Aucune fonction de transit. Voir ipv4-77. |
| [ipv4-19](ipv4.psv#L19) | 3.1 | 1023-1027 | DESCRIPTION | Aiguillage par protocole | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Seuls ICMP et UDP ont un consommateur IPv4. |
| [ipv4-20](ipv4.psv#L20) | 3.1 | 1029-1043 | DESCRIPTION | Complément de la somme des mots de l’en-tête | **établi** | [ipv4_hdr_equiv.rs](../../../rtl/src/ipv4_hdr_equiv.rs) · La construction de l’en-tête fixe est confrontée à la forme de vérification, champ de somme inclus. |
| [ipv4-21](ipv4.psv#L21) | 3.1 | 1045-1054 | DESCRIPTION | Adresses source et destination | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · La source locale et la destination fournie à la demande sont codées sur 32 bits. |
| [ipv4-22](ipv4.psv#L22) | 3.1 | 1066-1089 | must | Forme des options et longueur des données | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le parseur vérifie la structure et les bornes. Il ne valide pas toute la sémantique propre à chaque type. |
| [ipv4-23](ipv4.psv#L23) | 3.1 | 1157-1169,1183-1193,1555-1558 | DESCRIPTION | Fin, absence d’opération et remplissage | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-791) · Les cas NOP et fin de liste conservent la livraison. Un octet non nul après la fin entraîne le rejet. |
| [ipv4-24](ipv4.psv#L24) | 3.1 | 1195-1205,1262 | DESCRIPTION | Ancienne option de sécurité IPv4 | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. Aucune interprétation de ses champs de classification. Cette option est distincte d’IPsec. |
| [ipv4-25](ipv4.psv#L25) | 3.1 | 1313,1322,1375,1381,1386 | must | Routage par source lâche ou strict | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. Rejet explicite des deux types, aucune réponse sur route inverse. |
| [ipv4-26](ipv4.psv#L26) | 3.1 | 1421-1424,1455,1524,1539 | must | Création des options route enregistrée et date | **P2** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · R05. Aucun en-tête émis ne porte ces options. |
| [ipv4-27](ipv4.psv#L27) | 3.2 | 1562-1569 | must | Interopérabilité en réception | **limité** | [README.md](../../../docs/reports/network-20261230/README.md) · Scénarios d’admission, de rejet et de reprise. Les exclusions de fragments et options restent visibles. |
| [ipv4-28](ipv4.psv#L28) | 3.2 | 1623-1629 | must | Correspondance entre hôte et interface | **limité** | [config.rs](../../../rtl/src/config.rs) · Une seule interface Ethernet et une adresse IPv4 statique dans la configuration retenue. |
| [ipv4-29](ipv4.psv#L29) | 3.2 | 1658-1675 | must | Fragmentation en transit et livraison à destination | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · Pas de transit. À destination les messages doivent parvenir en une seule pièce, y compris sous 576 octets. |
| [ipv4-30](ipv4.psv#L30) | 3.2 | 1902-1908 | must | Unicité pour le réassemblage | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · 6864 restreint cette règle au non atomique. DF fixé, aucun fragment émis. |
| [ipv4-31](ipv4.psv#L31) | 3.2 | 1979-1989 | must | Décrément lors du transit | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le terminal ne relaie aucun paquet IPv4. |
| [ipv4-32](ipv4.psv#L32) | 3.2 | 2014-2024 | must | Traitement complet des options | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · R05 conserve l’écart entre validation structurelle et mise en œuvre de chaque option. |
| [ipv4-33](ipv4.psv#L33) | 3.3 | 2048-2054,2134-2138 | must | Interface locale et compte rendu des échecs | **limité** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Canaux spécialisés et échéances NTP. Aucune interface IP générale de retour d’erreur d’envoi. |
| [ipv4-34](ipv4.psv#L34) | 3.3 | 2155-2159 | must | Contrôle de la source à l’émission | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · La source vient directement de la configuration locale. |

## RFC 826

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc826.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-826)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-35](ipv4.psv#L35) | Notes | 63-66,122-126 | must | Ordre des octets et codes ARP | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Lecture et production en ordre réseau, requête 1 et réponse 2. |
| [ipv4-36](ipv4.psv#L36) | Packet format | 137-155 | DESCRIPTION | ARP Ethernet et IPv4 | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Sept mots complets avec contrôles des types et longueurs matérielle et protocolaire. |
| [ipv4-37](ipv4.psv#L37) | Packet Generation | 161-175 | must | Recherche de la MAC du prochain saut | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Selon le masque le client résout l’amont ou la passerelle. Une entrée utilisable évite la résolution. |
| [ipv4-38](ipv4.psv#L38) | Packet Generation | 176-190 | DESCRIPTION | Demande ARP sur échec de consultation | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Diffusion du couple local et de la cible demandée. |
| [ipv4-39](ipv4.psv#L39) | Packet Reception | 197-208 | DESCRIPTION | Validation avant livraison | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-826) · Les réponses ARP invalides exercées ne libèrent pas la sonde amont. |
| [ipv4-40](ipv4.psv#L40) | Packet Reception | 209-218,227-234 | DESCRIPTION | Fusion de l’adresse de l’expéditeur | **limité** | [arp32.rs](../../../rtl/src/arp32.rs) · Seule une réponse sollicitée met à jour le cache. Un changement spontané de MAC peut attendre la prochaine résolution. |
| [ipv4-41](ipv4.psv#L41) | Packet Reception | 219-225 | DESCRIPTION | Réponse aux requêtes locales | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · La réponse prend les coordonnées locales pour source et celles du demandeur pour cible. |

## RFC 894

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc894.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-894)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-42](ipv4.psv#L42) | Frame Format | 25-28 | must | EtherType IPv4 en émission | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Émission du type 0x0800 avant l’en-tête. Le contrôle en réception est distinct. |
| [ipv4-43](ipv4.psv#L43) | Frame Format | 25-28 | must | Reconnaissance du type en réception | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-894) · Le scénario NTP compare le type IPv4 aux types écartés. |
| [ipv4-44](ipv4.psv#L44) | Frame Format | 30-34 | should | Bourrage minimal Ethernet hors longueur IP | **établi** | [eth_tx32.rs](../../../rtl/src/eth_tx32.rs) · Le remplissage à zéro intervient après encapsulation IP et avant le FCS. |
| [ipv4-45](ipv4.psv#L45) | Frame Format | 36-43 | DESCRIPTION | Charge Ethernet de 1 500 octets | **établi** | [README.md](../../../docs/reports/network-20261230/length/README.md) · Réception de datagrammes complets de 1 500 octets établie sur les séries cmac_mtu et echo_mtu. La fragmentation par une passerelle ne concerne pas cet hôte. |
| [ipv4-46](ipv4.psv#L46) | Frame Format | 45-50 | should | Taille vers réseau distant | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Les envois NTP sont bornés par 128 octets de données UDP, sous le seuil de 576 octets avec en-têtes. |
| [ipv4-47](ipv4.psv#L47) | Address Mappings | 76-82,90-91 | must | Adresse locale et résolution dynamique | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Le bloc répond pour l’adresse configurée et traduit les prochains sauts par ARP. |
| [ipv4-48](ipv4.psv#L48) | Broadcast Address | 86-88 | should | Correspondance de diffusion IP | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Le service n’émet pas de diffusion IPv4. La diffusion d’une demande ARP est indépendante. |
| [ipv4-49](ipv4.psv#L49) | Trailer Formats | 96-103 | should | Encapsulation alternative négociée | **hors rôle** | [eth_tx32.rs](../../../rtl/src/eth_tx32.rs) · Aucune émission dans ce format. |

## RFC 1071

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc1071.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-1071)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-50](ipv4.psv#L50) | 1 | 40-48 | DESCRIPTION | Somme en complément à un et insertion | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Le générateur omet le champ nul de la somme avant pliage et complément. |
| [ipv4-51](ipv4.psv#L51) | 1 | 50-53 | DESCRIPTION | Vérification champ inclus | **établi** | [ipv4_native32.rs](../../../rtl/tests/ipv4_native32.rs) · Le banc parcourt aussi les longueurs d’options avec attentes pour UDP et ICMP. |
| [ipv4-52](ipv4.psv#L52) | 1 | 65-78 | DESCRIPTION | Dernier octet impair et report circulaire | **établi** | [csum32.rs](../../../rtl/src/csum32.rs) · Les masques conservent la position des octets significatifs avant le pliage. |
| [ipv4-53](ipv4.psv#L53) | 2 | 100-109,123-132,154-169 | DESCRIPTION | Composition des sommes partielles et parité | **limité** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-1071) · Les découpages et permutations exercés valident les exemples choisis. |
| [ipv4-54](ipv4.psv#L54) | 3 | 246-264 | EXEMPLE | Vecteur numérique de référence | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-1071) · Le vecteur publié fournit 0x220d après complément. |

## RFC 1122

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc1122.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-1122)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-55](ipv4.psv#L55) | 2.3.1 | 1209,1218 | MUST | Encapsulation à remorque si activée | **hors rôle** | [eth_tx32.rs](../../../rtl/src/eth_tx32.rs) · Aucune négociation ni activation de ce format. |
| [ipv4-56](ipv4.psv#L56) | 2.3.2.1 | 1287-1289 | MUST | Éviction ARP | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Grâce au compteur d’âge saturant, une entrée expirée ne bloque plus une nouvelle résolution. |
| [ipv4-57](ipv4.psv#L57) | 2.3.2.1 | 1288-1289 | SHOULD | Délai ARP configurable | **limité** | [arp.rs](../../../rtl/src/arp.rs) · La durée de vie des entrées est fixée par le diviseur et le bit 7 de l’âge. Le délai de résolution ne règle pas cette expiration. |
| [ipv4-58](ipv4.psv#L58) | 2.3.2.1 | 1291-1294,1305 | MUST | Limiter les demandes répétées pour une même cible | **établi** | [README.md](../../../docs/reports/r02-20270101/voisinage/README.md) · Garde partagée par prochain saut. Pour quatre amonts sur la même passerelle, 8 ARP sur 8 fenêtres et 256 consultations. La seconde recommandée est vérifiée aux admissions NET, sans garantie entre départs SFD après suspension. |
| [ipv4-59](ipv4.psv#L59) | 2.3.2.2 | 1375-1378 | SHOULD | Conserver un paquet en attente de résolution | **limité** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · La sonde est construite après résolution. Aucune file générique de datagrammes par cible. |
| [ipv4-60](ipv4.psv#L60) | 2.3.3 | 1399-1401,1430-1433 | MUST | Ethernet RFC 894 et résolution ARP | **établi** | [README.md](../../../docs/reports/network-20261230/README.md) · Les campagnes associent requêtes et réponses IPv4 aux échanges ARP sur Ethernet. |
| [ipv4-61](ipv4.psv#L61) | 2.3.3 | 1402-1403 | SHOULD | Réception mixte avec encapsulation 1042 | **écart** | [eth_rx32.rs](../../../rtl/src/eth_rx32.rs) · Ethernet II seul. Les trames LLC/SNAP ne livrent pas de datagramme au service. |
| [ipv4-62](ipv4.psv#L62) | 2.3.3 | 1409-1411,1427 | MUST | Sélection entre deux encapsulations et paramètres 802 | **hors rôle** | [eth_tx32.rs](../../../rtl/src/eth_tx32.rs) · Aucun émetteur alternatif. |
| [ipv4-63](ipv4.psv#L63) | 2.4 | 1469-1470 | MUST | Indication de diffusion à la couche IP | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · La destination Ethernet et l’indication de groupe sont disponibles avant admission. |
| [ipv4-64](ipv4.psv#L64) | 2.4 | 1490-1491 | MUST | Service demandé transmis à la liaison | **écart** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Le descripteur Ethernet ne porte pas le TOS, fixé à zéro dans le datagramme. |
| [ipv4-65](ipv4.psv#L65) | 2.4 | 1493-1494 | MUST NOT | Échec ARP sans destination inaccessible immédiate | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Une consultation infructueuse permet la résolution. Elle ne produit aucune erreur ICMP. |
| [ipv4-66](ipv4.psv#L66) | 3 | 1578-1580,1662-1664 | MUST | Hôte terminal IP et ICMP | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Les chemins UDP et ICMP existent, sans fonction de relais. Voir les limites ICMP par type. |
| [ipv4-67](ipv4.psv#L67) | 3 | 1671-1674 | SHOULD | Diagnostic des rejets silencieux | **écart** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le filtre vide les paquets rejetés. Aucun journal de leur contenu ni compteur agrégé de rejets IP dans la télémétrie. Cela limite le diagnostic opérateur. |
| [ipv4-68](ipv4.psv#L68) | 3.2.1.1 | 1686-1687 | MUST | Version autre que quatre | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Une version incorrecte empêche la livraison sans réponse. |
| [ipv4-69](ipv4.psv#L69) | 3.2.1.2 | 1691-1693 | MUST | Somme IP de chaque paquet reçu | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · La validation couvre aussi tous les mots d’options avant admission. |
| [ipv4-70](ipv4.psv#L70) | 3.2.1.3 | 1736,1744,1750,1759,1764,1780,1786,1805 | MUST NOT | Sources spéciales sur le réseau | **établi** | [config.rs](../../../rtl/src/config.rs) · Dans le profil retenu l’adresse statique est une adresse individuelle du LAN. Ne pas extrapoler à une configuration arbitraire. |
| [ipv4-71](ipv4.psv#L71) | 3.2.1.3 | 1800-1803 | MUST | Sous-réseau local | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · L’adresse et le masque déterminent le prochain saut des sondes. |
| [ipv4-72](ipv4.psv#L72) | 3.2.1.3 | 1809-1819 | MUST | Destination locale | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · L’unicast exige la destination configurée. Le profil exclut la diffusion et ne rejoint aucun groupe multicast IPv4. |
| [ipv4-73](ipv4.psv#L73) | 3.2.1.3 | 1757-1765,1791-1795,1843-1846 | MUST | Rejet des sources interdites | **établi** | [README.md](../../../docs/reports/r02-20270101/ipv4/README.md) · Au filtre commun ICMP et UDP, sources spéciales, adresse propre et diffusion dirigée du sous-réseau local exclues. Masque configuré partagé avec le client. Aucune inférence de préfixe distant. Voir RFC 3021 §3.1 pour la portée. |
| [ipv4-74](ipv4.psv#L74) | 3.2.1.6 | 1940-1943 | MUST | Choix du TOS à l’émission | **écart** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Valeur par défaut zéro respectée, sans sélection par datagramme. |
| [ipv4-75](ipv4.psv#L75) | 3.2.1.6 | 1942,1954,1956-1957 | SHOULD | Traitement du TOS reçu | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Pas de conversion historique selon la RFC 795, comme recommandé. Le transport ne reçoit pas le champ. |
| [ipv4-76](ipv4.psv#L76) | 3.2.1.7 | 1977-1978 | MUST NOT | TTL nul en émission | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · TTL fixé à 64. |
| [ipv4-77](ipv4.psv#L77) | 3.2.1.7 | 1980-1981 | MUST NOT | Livraison finale avec TTL inférieur à deux | **établi** | [README.md](../../../docs/reports/r02-20270101/ipv4/README.md) · Le filtre préserve le TTL sans seuil, y compris zéro. Livraison au client et au serveur vérifiée pour zéro et un. TTL émis de 64, distinct de la réception. |
| [ipv4-78](ipv4.psv#L78) | 3.2.1.7 | 1983-1986 | MUST | Réglage du TTL | **écart** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Constante commune sans commande du transport. |
| [ipv4-79](ipv4.psv#L79) | 3.2.1.8 | 2029-2031 | MUST | Options choisies par le transport | **P2** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · R05. L’en-tête émis a cinq mots. |
| [ipv4-80](ipv4.psv#L80) | 3.2.1.8 | 2033-2038 | MUST | Interprétation et remise des options hors NOP et fin | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. L’analyse structurelle ne livre pas les options au transport ni à ICMP. |
| [ipv4-81](ipv4.psv#L81) | 3.2.1.8 | 2089-2092 | MUST | Option obsolète de flux | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · L’option de flux bien formée de type 136 et de longueur 4 suit le parcours TLV sans effet et sans signalement. L’en-tête émis a un IHL de cinq mots. |
| [ipv4-82](ipv4.psv#L82) | 3.2.1.8 | 2097-2115 | MUST | Route source en émission et en retour | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. Les deux options de routage par source sont écartées. |
| [ipv4-83](ipv4.psv#L83) | 3.2.1.8 | 2174-2177,2190-2196 | MUST | Inscription et format d’horodatage IP | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. Aucune date inscrite dans une option IP. |
| [ipv4-84](ipv4.psv#L84) | 3.2.2 | 2222-2223 | MUST | Type ICMP inconnu | **établi** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Aucune réponse hors demande Echo valide. Le flux diagnostique reste interne. |
| [ipv4-85](ipv4.psv#L85) | 3.2.2 | 2225-2228,2236-2237 | MUST | Contenu des citations en erreur ICMPv4 émise | **établi** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Chaque erreur IPv4 cite l’en-tête complet inchangé et les huit premiers octets de données. Le TOS externe est nul. Citations de 28 à 68 octets vérifiées au MII. |
| [ipv4-86](ipv4.psv#L86) | 3.2.2 | 2230-2234 | MUST | Aiguillage des erreurs vers UDP | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · La citation identifie le protocole 17 et les adresses des paquets produits par le service. |
| [ipv4-87](ipv4.psv#L87) | 3.2.2 | 2249-2264 | MUST NOT | Interdictions d’émission d’erreur | **établi** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Sur le profil unicast scindé, exclusion de tout ICMP, des diffusions IP et Ethernet, des groupes, des fragments et des sources interdites de la fiche 73. Aucune inférence de diffusion d’un préfixe distant. |
| [ipv4-88](ipv4.psv#L88) | 3.2.2.1 | 2322-2331 | SHOULD | Protocole ou port inaccessible | **établi** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Le top scindé produit le type 3 code 2 ou 3 pour les datagrammes vérifiés et citables dans la MTU locale. Une seule place et 100 ms entre admissions, communes aux trois diagnostics. |
| [ipv4-89](ipv4.psv#L89) | 3.2.2.1 | 2333-2339 | MUST | IC4 remise des destinations inaccessibles | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Le type 3 est présenté à l’application pour les citations UDP identifiables du profil, y compris le port inaccessible. |
| [ipv4-90](ipv4.psv#L90) | 3.2.2.1 | 2344-2347 | MUST NOT | Interprétation des indications transitoires | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Les diagnostics ne condamnent pas un amont et ne changent pas les états de sondage. |
| [ipv4-91](ipv4.psv#L91) | 3.2.2.2 | 2351-2352 | SHOULD NOT | Émission de Redirect | **établi** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Aucune redirection émise. |
| [ipv4-92](ipv4.psv#L92) | 3.2.2.2 | 2354-2357,2370-2374 | MUST | Mise à jour des routes sur Redirect | **écart** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Une redirection peut être signalée. La passerelle statique ne change pas. |
| [ipv4-93](ipv4.psv#L93) | 3.2.2.3 | 2385-2389 | MUST | Source Quench dans le texte historique | **hors rôle** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · La [RFC 6633 §5](https://www.rfc-editor.org/rfc/rfc6633.html#section-5) précise la règle pour UDP. UDP doit ignorer ces messages. Le type 4 ne produit aucune notification. |
| [ipv4-94](ipv4.psv#L94) | 3.2.2.4 | 2413-2415 | MUST | Remise de Time Exceeded | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Type 11 transmis pour les citations UDP du profil. |
| [ipv4-95](ipv4.psv#L95) | 3.2.2.5 | 2442-2444 | SHOULD | Émission de Parameter Problem | **limité** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Type 12 code 0 sur longueur d’option absente ou invalide et bourrage non nul après la fin des options. Pointeur au premier défaut localisé. Les autres défauts d’en-tête peuvent rester silencieux. |
| [ipv4-96](ipv4.psv#L96) | 3.2.2.5 | 2443-2445 | MUST | Remise de Parameter Problem | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Type 12 transmis pour les citations UDP du profil. |
| [ipv4-97](ipv4.psv#L97) | 3.2.2.6 | 2463-2465,2492-2494 | MUST | Serveur Echo et adresse de réponse | **établi** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Réponse unicast à la source. Une seule destination locale IPv4 est admise. |
| [ipv4-98](ipv4.psv#L98) | 3.2.2.6 | 2496-2500 | MUST | Retour des données Echo | **établi** | [README.md](../../../docs/reports/network-20261230/length/README.md) · Échos vérifiés jusqu’à la MTU sans fragmentation. |
| [ipv4-99](ipv4.psv#L99) | 3.2.2.6 | 2465-2467,2502-2504 | SHOULD | Interface utilisateur des demandes et retours Echo | **limité** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Aucun demandeur Echo local ni interface de ping sortant. |
| [ipv4-100](ipv4.psv#L100) | 3.2.2.6 | 2507-2511 | SHOULD | Restitution des options de date et route enregistrée dans Echo | **P2** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · R05. Aucune option en retour. |
| [ipv4-101](ipv4.psv#L101) | 3.2.2.6 | 2513-2515 | MUST | Route inverse Echo | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. Route source rejetée. |
| [ipv4-102](ipv4.psv#L102) | 3.2.2.7 | 2518 | SHOULD NOT | Messages Information | **établi** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Aucun traitement de ces messages. |
| [ipv4-103](ipv4.psv#L103) | 3.2.2.8 | 2531,2556,2561,2569,2580,2584 | MUST | Si ICMP Timestamp est offert | **hors rôle** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Cette fonction facultative est absente. La datation NTP est indépendante. |
| [ipv4-104](ipv4.psv#L104) | 3.2.2.9 | 2605-2619 | MUST | Masque statique et choix du mode | **limité** | [config.rs](../../../rtl/src/config.rs) · Masque configuré à la génération, aucun choix de découverte dynamique. |
| [ipv4-105](ipv4.psv#L105) | 3.2.2.9 | 2624,2626,2635,2642,2647,2664,2666,2678 | MUST | Demande dynamique ou agent de masque | **hors rôle** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Aucun mode de découverte ni agent. Aucune réponse de masque émise. |
| [ipv4-106](ipv4.psv#L106) | 3.3.1.1 | 2747-2754,2783-2785 | MUST | Choix local ou distant | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Pour une sonde locale le client résout la destination directement. Sinon il résout la passerelle. |
| [ipv4-107](ipv4.psv#L107) | 3.3.1.2 | 2792-2795,2839-2842 | MUST | Cache de routes et passerelles multiples | **écart** | [config.rs](../../../rtl/src/config.rs) · Une passerelle statique. Le cache ARP ne constitue pas un cache de routes. |
| [ipv4-108](ipv4.psv#L108) | 3.3.1.4 | 2999-3002,3019,3025,3030,3036 | MUST | Détection de panne du prochain saut | **limité** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Les échecs de résolution ou de sondage ne diagnostiquent pas isolément la panne d’une passerelle. |
| [ipv4-109](ipv4.psv#L109) | 3.3.1.5 | 3212-3215 | MUST | Bascule vers une autre passerelle | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · La bascule suppose plusieurs passerelles par défaut connues. BoardFrance en configure une seule. Le manque de prise en charge de plusieurs passerelles reste en ipv4-107. |
| [ipv4-110](ipv4.psv#L110) | 3.3.1.6 | 3260-3269 | MUST | Saisie des paramètres réseau | **limité** | [config.rs](../../../rtl/src/config.rs) · Adresse, masque et passerelle configurables à la génération. Pas de liste ordonnée de passerelles. |
| [ipv4-111](ipv4.psv#L111) | 3.3.2 | 3281-3288 | MUST | IP4-1 réassemblage et capacité minimale | **P2** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · R04. Les fragments sont ignorés dans les deux ordres, sans perturber le datagramme suivant. |
| [ipv4-112](ipv4.psv#L112) | 3.3.2 | 3327-3329 | MUST | Capacité de réception fournie au transport | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · R04. Aucune capacité de réassemblage à communiquer. |
| [ipv4-113](ipv4.psv#L113) | 3.3.2 | 3337-3344 | MUST | IP4-2 expiration et notification si fragment initial reçu | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · R04. Ni état de réassemblage ni notification d’expiration. |
| [ipv4-114](ipv4.psv#L114) | 3.3.3 | 3393-3403,3407-3410 | MUST | Taille admissible à l’émission sans fragmentation locale | **limité** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Le plafond de données est fixe. Aucune interrogation de taille par destination. |
| [ipv4-115](ipv4.psv#L115) | 3.3.3 | 3415-3417 | SHOULD | Destination distante sans MTU connue | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Les datagrammes NTP produits restent sous 576 octets. |
| [ipv4-116](ipv4.psv#L116) | 3.3.3 | 3431-3433 | MUST | MTU réglable | **écart** | [eth_tx32.rs](../../../rtl/src/eth_tx32.rs) · MTU Ethernet fixe du profil. |
| [ipv4-117](ipv4.psv#L117) | 3.3.4.2 | 3609,3617,3622 | MUST | Choix de la source parmi plusieurs interfaces | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Une seule adresse IPv4 et un seul lien. |
| [ipv4-118](ipv4.psv#L118) | 3.3.5 | 3792,3799,3804,3825,3842,3855-3859 | MUST | Acheminement des routes par source | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R05. Rejet avant livraison. Aucun relais assuré par le terminal. |
| [ipv4-119](ipv4.psv#L119) | 3.3.6 | 3882-3886,3901-3902 | MUST | Reconnaissance des formes de diffusion IPv4 | **écart** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le profil unicast écarte les diffusions au lieu de les livrer. |
| [ipv4-120](ipv4.psv#L120) | 3.3.6 | 3908-3910 | MUST | Diffusion Ethernet à destination IP de groupe | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Pas d’émission IPv4 en diffusion dans le profil. |
| [ipv4-121](ipv4.psv#L121) | 3.3.6 | 3912-3914 | SHOULD | Unicast IP reçu en diffusion Ethernet | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le filtre de groupe élimine ces datagrammes. |
| [ipv4-122](ipv4.psv#L122) | 3.3.7 | 3939,3977,4002 | SHOULD | Multicast IPv4 local | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Service limité à l’unicast IPv4. |
| [ipv4-123](ipv4.psv#L123) | 3.3.8 | 4021-4023 | MUST | Renvoi d’erreurs quand praticable | **limité** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Le retour couvre les protocoles non pris en charge, les ports UDP fermés et certains défauts d’options sur paquets vérifiés et citables. Les autres rejets et la saturation du créneau commun peuvent rester silencieux. |
| [ipv4-124](ipv4.psv#L124) | 3.4 | 4033-4039,4085-4087 | MUST | Interface IP complète | **écart** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · La destination est conservée. L’accès aux paramètres par paquet et aux options reste incomplet. |
| [ipv4-125](ipv4.psv#L125) | 3.4 | 4140-4143 | MUST | Demande ICMP depuis le transport | **limité** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Détection du port fermé et génération automatique depuis le décodeur UDP passif. Le transport ne dispose pas d’une interface générale d’émission de requêtes ICMP. |
| [ipv4-126](ipv4.psv#L126) | 3.4 | 4153-4161 | MUST | IC4 remise de la citation complète au transport | **établi** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Chaque mot accepté, son masque d’octets et le verdict final restent disponibles. La synthèse diagnostique intervient après cette interface. |
| [ipv4-127](ipv4.psv#L127) | 4.1.3.1 | 4526-4529 | SHOULD | Port UDPv4 fermé | **établi** | [README.md](../../../docs/reports/r02-20270101/icmp4/README.md) · Type 3 code 3 si la longueur et la somme UDP sont recevables, hors port 123 et réponses de source 123 vers 49 152 à 65 535. Même limite de débit et de disponibilité que la fiche 88. |
| [ipv4-128](ipv4.psv#L128) | 4.1.3.2 | 4533-4534 | MUST | IP4-3 remise des options à l’application | **P2** | [udp_rx32.rs](../../../rtl/src/udp_rx32.rs) · R05. Les options IP ne traversent pas UDP en réception. |
| [ipv4-129](ipv4.psv#L129) | 4.1.3.2 | 4536-4539 | MUST | IP4-4 sélection et transmission des options | **P2** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · R05. Aucun choix d’option par l’application à l’émission. |
| [ipv4-130](ipv4.psv#L130) | 4.1.3.3 | 4565-4568 | MUST | IC4 notification à l’application | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Les erreurs identifiables passent à l’application par un canal indépendant. Une citation tardive ne modifie pas une association. |
| [ipv4-131](ipv4.psv#L131) | 4.1.3.4 | 4584-4587 | MUST | Génération par défaut | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · La somme est systématique. |
| [ipv4-132](ipv4.psv#L132) | 4.1.3.4 | 4589-4593 | MUST | Élimination des sommes présentes incorrectes | **établi** | [README.md](../../../docs/reports/network-20261230/README.md) · Le banc isole l’erreur UDP d’une erreur de FCS. L’absence de somme reste admise en IPv4. |
| [ipv4-133](ipv4.psv#L133) | 4.1.3.4 | 4617-4622 | must | Encodage de zéro calculé | **établi** | [udp4_tx32.rs](../../../rtl/src/udp4_tx32.rs) · Le résultat nul est émis sous forme de seize bits à un. |
| [ipv4-134](ipv4.psv#L134) | 4.1.3.5 | 4626-4635,4639-4641 | MUST | Destination précise et sélection de source | **limité** | [udp_rx32.rs](../../../rtl/src/udp_rx32.rs) · Destination disponible à la réception. Le profil n’offre pas d’adresse IPv4 alternative. |
| [ipv4-135](ipv4.psv#L135) | 4.1.3.6 | 4646-4648 | must | Sources UDP invalides | **établi** | [README.md](../../../docs/reports/r02-20270101/ipv4/README.md) · Rejet silencieux en IP, avant remise à UDP. Même règle que pour ICMP en ipv4-73. Un même amont passe sur /24 et reste sans effet sur /25 quand il est la diffusion locale. |
| [ipv4-136](ipv4.psv#L136) | 4.1.3.6 | 4650-4651 | MUST | Adresse source locale | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Tous les datagrammes émis utilisent l’adresse de l’interface. |
| [ipv4-137](ipv4.psv#L137) | 4.1.4 | 4655-4656,4668-4673 | MUST | Services de l’interface UDP générale | **limité** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Le canal d’erreur dessert NTP. Pas d’interface générale de consultation des tailles et routes. |
| [ipv4-138](ipv4.psv#L138) | 4.1.4 | 4675-4678 | MUST | Sélection du TTL, TOS et options UDP | **écart** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Valeurs fixes. La partie options est suivie en R05. |
| [ipv4-139](ipv4.psv#L139) | 4.2 | 4846,4852 | DESCRIPTION | Connexions TCP | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Aucun chemin TCP dans le service UDP. |

## RFC 1305

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc1305.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-1305)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-1](ntp.psv#L1) | 3.2.1 | 1002-1006 | DESCRIPTION | Client et serveur, délai racine signé | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-1305) · Les deux essais de compatibilité conservent les petits délais négatifs. Le reste de la discipline relève de 5905. |

## RFC 1321

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc1321.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-1321)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-2](ntp.psv#L2) | 3.1 | 132-143 | DESCRIPTION | Identifiant secondaire IPv6, bloc de 16 octets | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-1321) · Bourrage et vecteurs de référence sur un bloc puis ordre des octets du RefID vérifié sous 5905 §7.3. Ce calcul ne sert pas de signature. |

## RFC 1624

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc1624.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-1624)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-140](ipv4.psv#L140) | 3 | 119-132 | DESCRIPTION | Correction incrémentale après transformation IP | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Aucun transfert IP. La somme de chaque en-tête émis est calculée entièrement. |
| [ipv4-141](ipv4.psv#L141) | 5 | 184-194 | DESCRIPTION | Contrôle des deux représentations de zéro | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-1624) · Le banc après modification de TTL vérifie les deux représentations valides et le rejet de la somme périmée. |
| [ipv4-142](ipv4.psv#L142) | 9 | 254-256 | recommended | Mise à jour incrémentale de la somme Internet | **limité** | [icmp_echo32.rs](../../../rtl/src/icmp_echo32.rs) · Pour Echo la correction est spécialisée au changement de type. Le témoin IPv4 du §5 ne prouve pas tous les cas de cette opération ICMP. |

## RFC 2464

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc2464.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-2464)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-1](ipv6.psv#L1) | 2 | 46-52 | must | Hôte Ethernet, MTU annoncé hors plage | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Le filtre écarte les RA. Une option supérieure à 1500 ne change donc jamais le MTU. La prise en compte d’une valeur valide est distincte (ipv6-62). |
| [ipv6-2](ipv6.psv#L2) | 3 | 70-74 | must | Réception Ethernet IPv6 | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-2464) · Le type 0x86DD est distingué des cinq types témoins. |
| [ipv6-3](ipv6.psv#L3) | 4 | 121-141,152-155 | should not | Construction de l’identifiant d’interface | **limité** | [config.rs](../../../rtl/src/config.rs) · EUI-64 dérivé de la MAC configurée avec inversion du bit U/L. Pas de garantie de MAC d’usine. Le site doit assurer unicité et portée du bit U/L. |
| [ipv6-4](ipv6.psv#L4) | 4 | 157-158 | must | Préfixe fourni par autoconfiguration | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucun préfixe appris. Le générateur statique de l’adresse globale prend 64 bits. |
| [ipv6-5](ipv6.psv#L5) | 5 | 177-179 | DESCRIPTION | Adresse locale au lien | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-2464) · Préfixe fe80::/64 et identifiant dérivé vérifiés avec les deux valeurs du bit local. |
| [ipv6-6](ipv6.psv#L6) | 6 | 208-218 | DESCRIPTION | Source ou cible des options ND Ethernet | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Types 1 et 2, longueur unité et adresse matérielle de 48 bits. |
| [ipv6-7](ipv6.psv#L7) | 7 | 233-236 | DESCRIPTION | NS et réponse à la détection de doublon | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · La destination Ethernet reprend les 32 bits inférieurs du groupe après 33:33. |

## RFC 2474

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc2474.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-2474)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-143](ipv4.psv#L143) | 3 | 365-376,404-408 | MUST | Classement par DSCP complet sans les deux autres bits | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Aucun classement pour relais différencié. Le terminal livre indépendamment du DSCP. |
| [ipv4-144](ipv4.psv#L144) | 3 | 413-417 | MUST | Table configurable du traitement par saut | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Aucune fonction de nœud DiffServ revendiquée. |
| [ipv4-145](ipv4.psv#L145) | 3 | 429-432 | MUST NOT | Code inconnu en entrée | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-2474) · Les 64 DSCP permettent la livraison NTP IPv4. Aucune conclusion sur un relais. |
| [ipv4-146](ipv4.psv#L146) | 4.1 | 482-484,501-503 | RECOMMENDED | Marquage par défaut | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · DSCP émis égal à zéro. Aucune garantie de traitement par les nœuds traversés. |
| [ipv4-147](ipv4.psv#L147) | 4.2.2.1 | 597-604 | MUST | Classes de priorité historiques | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Aucun transfert avec sélection de classe. |

## RFC 3168

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc3168.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-3168)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-148](ipv4.psv#L148) | 5 | 325-333,356-358 | DESCRIPTION | Signalement ECN en émission | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Les deux bits émis valent zéro, service sans ECN. |
| [ipv4-149](ipv4.psv#L149) | 5.2 | 578-585 | MUST NOT | Marquage ECT sans réponse aux pertes | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Le service ne positionne aucun des deux codes ECT. |
| [ipv4-150](ipv4.psv#L150) | 5.3 | 611-616,624-633 | MUST NOT | Conservation des indications de congestion au réassemblage | **P2** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · R04. Aucun paquet recomposé. Garder la distinction entre rejet complet et perte des indications à la recomposition. |
| [ipv4-151](ipv4.psv#L151) | 6.1 | 693-696,847-849 | MUST NOT | Négociation ECN pour TCP | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Aucun transport TCP. |
| [ipv4-152](ipv4.psv#L152) | 9.1.1 | 1519,1537-1538 | MUST | Encapsulation en tunnel | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Aucun tunnel IP ni IPsec. |
| [ipv4-153](ipv4.psv#L153) | 17 | 2480-2493 | DESCRIPTION | Somme IPv4 après marquage | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-3168) · Le banc joue le rôle du routeur. Le terminal accepte le passage à CE avec somme mise à jour et rejette la somme périmée. |

## RFC 4291

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc4291.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-4291)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-8](ipv6.psv#L8) | 2.1 | 151-152 | required | Interface unique | **établi** | [config.rs](../../../rtl/src/config.rs) · L’adresse locale au lien est dérivée de la MAC même sans adresse globale. |
| [ipv6-9](ipv6.psv#L9) | 2.4 | 319-320 | must | Classification IPv6 | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · La classe multicast est reconnue par ff. Les exclusions du service unicast ne constituent pas une classification exhaustive. |
| [ipv6-10](ipv6.psv#L10) | 2.5.1 | 378-381,399-401 | required | Identifiant par sous-réseau | **limité** | [config.rs](../../../rtl/src/config.rs) · Longueur 64 bits, unicité des adresses statiques à garantir sur le site. |
| [ipv6-11](ipv6.psv#L11) | 2.5.2 | 461-469 | must not | Service UDP, adresse non spécifiée | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Ni destination de service ni source admise pour une réponse UDP. La source nulle en NS suit la règle DAD. |
| [ipv6-12](ipv6.psv#L12) | 2.5.3 | 474-486 | must not | Service UDP, bouclage | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4291) · La destination ::1 reçue sur le lien est écartée. La source ::1 ne déclenche pas de réponse UDP. |
| [ipv6-13](ipv6.psv#L13) | 2.5.2–2.5.3 | 467-469,481-486 | must not | Echo, adresse de retour | **établi** | [icmpv6.rs](../../../rtl/tests/icmpv6.rs) · Le chemin Echo ignore les sources :: et ::1 avant émission, y compris si la destination est unicast. Une NS de détection de doublon peut encore venir de ::. |
| [ipv6-14](ipv6.psv#L14) | 2.5.5.2 | 548-553 | DESCRIPTION | Adresse IPv4 représentée en IPv6 | **limité** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4291) · Le service ne la reconnaît pas comme destination locale. La définition du format ne prescrit pas ce choix. |
| [ipv6-15](ipv6.psv#L15) | 2.5.6 | 576-591 | DESCRIPTION | Portée locale | **établi** | [config.rs](../../../rtl/src/config.rs) · Préfixe de lien et bits intermédiaires nuls, aucune fonction de routage. |
| [ipv6-16](ipv6.psv#L16) | 2.5.7 | 608-610 | must | Ancienne portée site | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Aucun traitement de site particulier, seules les destinations de lien ont une sélection dédiée. |
| [ipv6-17](ipv6.psv#L17) | 2.6 | 635-637 | must | Configuration anycast | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune adresse anycast locale. |
| [ipv6-18](ipv6.psv#L18) | 2.7 | 718,815-816 | must not | Origine IPv6 et groupes émis | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4291) · Les 256 octets de drapeaux et portée multicast échouent comme source UDP. Les groupes ND produits ont les drapeaux à zéro. |
| [ipv6-19](ipv6.psv#L19) | 2.7 | 821-826 | must not | Portées réservées | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le groupe sollicité et ff02::1 reçus par le filtre ND sont de portée lien. Aucun groupe de portée zéro ou quinze émis. |
| [ipv6-20](ipv6.psv#L20) | 2.7.1 | 910-913 | required | Groupe sollicité par adresse | **limité** | [config.rs](../../../rtl/src/config.rs) · Le contrôle des 24 bits communs permet un groupe unique. L’adhésion dynamique sur le lien reste hors preuve. |
| [ipv6-21](ipv6.psv#L21) | 2.8 | 917-935 | required | Adresses à reconnaître par un hôte complet | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le filtre ICMP admet les unicast configurées, le groupe sollicité et ff02::1 lié à sa MAC. Pas de service de bouclage ni de gestion de tous les groupes d’un hôte généraliste. |

## RFC 4330

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc4330.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-4330)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-3](ntp.psv#L3) | 5 | 679-691 | DESCRIPTION | Interopérabilité unicast minimale | **limité** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4330) · Demandes v3 et v4 prises en charge. La v1 ne revendique aucun mode client SNTP autonome. |

## RFC 4443

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc4443.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-4443)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-22](ipv6.psv#L22) | 2 | 130-132 | MUST | Nœud IPv6 complet | **écart** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Le profil se limite à Echo, voisinage et erreurs nécessaires au service. Aucune revendication globale ICMPv6. |
| [ipv6-23](ipv6.psv#L23) | 2.2 | 241-245 | MUST | Réponse à une unicast locale | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4443) · La source de la réponse reprend la destination sollicitée pour Echo et l’erreur de port fermé. |
| [ipv6-24](ipv6.psv#L24) | 2.2 | 247-261 | MUST | Annonce en réponse au groupe sollicité | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · La cible locale sert de source unicast, y compris pour la défense d’adresse. |
| [ipv6-25](ipv6.psv#L25) | 2.3 | 264-270 | DESCRIPTION | Echo et voisinage | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Pseudo-en-tête avec protocole 58 et somme du message. La validation se termine au dernier mot. |
| [ipv6-26](ipv6.psv#L26) | 2.4 | 287-290 | MUST | Erreur de type inconnu identifiable | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Tout type inférieur à 128 suit la remise vers UDP si la citation unicast permet d’identifier le service. |
| [ipv6-27](ipv6.psv#L27) | 2.4 | 292-293 | MUST | Information inconnue | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Les types informatifs non reconnus sont drainés sans réponse. |
| [ipv6-28](ipv6.psv#L28) | 2.4 | 295-298 | MUST | Émission d’une erreur de port fermé | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4443) · La citation s’arrête à 1232 octets afin de respecter 1280 octets, en conservant le fragment atomique éventuel. |
| [ipv6-29](ipv6.psv#L29) | 2.4 | 300-315 | DESCRIPTION | Identification du processus destinataire | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · En-tête IPv6 direct et ports UDP de la citation requis. Le masque complet conserve le dernier mot partiel. Les citations non identifiables restent sans notification NTP. |
| [ipv6-30](ipv6.psv#L30) | 2.4 | 317-349 | MUST NOT | Interdictions de réponse par erreur | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Seul UDP unicast admis peut déclencher une erreur. Les erreurs, Redirect, diffusions, groupes et sources non spécifiées sont exclus. Aucun anycast configuré. |
| [ipv6-31](ipv6.psv#L31) | 2.4 | 351-355 | MUST | Débit des erreurs et réarmement | **établi** | [results.txt](../../../docs/reports/r02-20270101/icmp/results.txt) · Le contrôle limit couvre le rechargement et la décroissance de la temporisation logique après transfert final. Aucune garantie d’intervalle entre SFD. |
| [ipv6-32](ipv6.psv#L32) | 2.4 | 360-375 | SHOULD | Réglage de la limitation | **écart** | [icmp6_unreachable32.rs](../../../rtl/src/icmp6_unreachable32.rs) · Temporisation fixe commune à une interface pour borner les ressources. Aucun réglage en service ni rafale de diagnostic. |
| [ipv6-33](ipv6.psv#L33) | 3.1 | 435-436 | must | Construction de l’erreur de destination | **établi** | [icmp6_unreachable32.rs](../../../rtl/src/icmp6_unreachable32.rs) · Champ inutilisé à zéro. |
| [ipv6-34](ipv6.psv#L34) | 3.1 | 439-443 | MUST NOT | Perte par congestion | **établi** | [icmp6_unreachable32.rs](../../../rtl/src/icmp6_unreachable32.rs) · Le déclenchement exige un port fermé valide. La saturation seule ne génère pas d’erreur. |
| [ipv6-35](ipv6.psv#L35) | 3.1 | 481-484 | SHOULD | UDP sans écouteur | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4443) · Type 1 code 4 sur port fermé valide avec port source non nul, sous réserve de la limitation. |
| [ipv6-36](ipv6.psv#L36) | 3.1 | 497-499 | SHOULD | Gestion de l’interface | **écart** | [icmp6_unreachable32.rs](../../../rtl/src/icmp6_unreachable32.rs) · Émission fixe sur le profil qualifié. Aucun interrupteur d’exploitation indépendant. |
| [ipv6-37](ipv6.psv#L37) | 3.1 | 513-515 | MUST | Destination inaccessible reçue | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Une erreur valide et attribuable est signalée à NTP sans modifier une association à partir des seuls ports. |
| [ipv6-38](ipv6.psv#L38) | 3.2 | 548-550 | MUST | Émission Packet Too Big | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Interface terminale sans transit. |
| [ipv6-39](ipv6.psv#L39) | 3.2 | 569-571 | MUST | Réception Packet Too Big | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Remise au processus identifiable avec information MTU. Aucun apprentissage de MTU déduit de cette preuve. |
| [ipv6-40](ipv6.psv#L40) | 3.3 | 606-609 | MUST | Durée de vie épuisée en transit | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucun paquet relayé. |
| [ipv6-41](ipv6.psv#L41) | 3.3 | 625-627 | MUST | Réception Time Exceeded | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · La notification de type 3 est conservée pour les citations UDP attribuables. |
| [ipv6-42](ipv6.psv#L42) | 3.4 | 666-670 | MUST | En-tête IPv6 inexploitable | **limité** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · La chaîne non reconnue ne livre rien à NTP. Le traitement complet des extensions relève de R06. |
| [ipv6-43](ipv6.psv#L43) | 3.4 | 668-670 | SHOULD | Erreur Parameter Problem à produire | **écart** | [icmp6_unreachable32.rs](../../../rtl/src/icmp6_unreachable32.rs) · Le profil répond au port fermé uniquement. Les erreurs de champ sont silencieuses pour l’émetteur. |
| [ipv6-44](ipv6.psv#L44) | 3.4 | 689-691 | MUST | Réception Parameter Problem | **établi** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Le type 4 et son pointeur sont transmis au processus identifiable. |
| [ipv6-45](ipv6.psv#L45) | 4.1–4.2 | 744-745,800-801 | MUST | Répondeur Echo | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4443) · Réponse unicast vérifiée en présence du service NTP. |
| [ipv6-46](ipv6.psv#L46) | 4.1–4.2 | 746-748,802-804 | SHOULD | Initiateur Echo | **écart** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Aucune interface de diagnostic pour initier des requêtes. Le service reste répondeur. |
| [ipv6-47](ipv6.psv#L47) | 4.2 | 806-808,815-817 | MUST | Echo unicast, source et restitution | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4443) · Les huit tailles testées conservent les données et l’adresse locale visée. |
| [ipv6-48](ipv6.psv#L48) | 4.2 | 810-813 | SHOULD | Echo multicast ou anycast | **écart** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Réponse limitée à l’unicast pour conserver le périmètre du service. Pas de diagnostic de groupe. |
| [ipv6-49](ipv6.psv#L49) | 4.2 | 820-822 | MUST | Réception de réponses Echo | **hors rôle** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Aucun processus local à l’origine d’une requête Echo. |

## RFC 4493

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc4493.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-4493)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-4](ntp.psv#L4) | 2.3 | 264-290 | DESCRIPTION | Génération des sous-clés du composant | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4493) · Sous-clés comparées aux vecteurs de référence. Les clés des bancs sont synthétiques. |
| [ntp-5](ntp.psv#L5) | 2.4 | 346-418 | DESCRIPTION | Fin de message complète ou partielle | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4493) · Longueurs de 0 à 32 octets dans le modèle, complétées par les longueurs réelles NTP sous 8573. |
| [ntp-6](ntp.psv#L6) | 4 | 570-617 | EXEMPLE | Vecteurs de comparaison | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-4493) · Les quatre exemples vérifient la primitive de référence. La réception des messages entiers est vérifiée séparément. |

## RFC 4861

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc4861.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-4861)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-50](ipv6.psv#L50) | 2.3 | 498-500 | MUST | Interface Ethernet | **établi** | [config.rs](../../../rtl/src/config.rs) · Adresse locale au lien fournie par configuration. |
| [ipv6-51](ipv6.psv#L51) | 4.1–4.2 | 1023-1032,1107-1109 | MUST | Format des RS et RA émises | **hors rôle** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Aucune émission de sollicitations ou annonces de routeur. Réception en ipv6-60 et ipv6-62. |
| [ipv6-52](ipv6.psv#L52) | 4.3 | 1241-1246 | MUST | NS unicast ou multicast | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Réservé émis à zéro, ignoré en réception. Une cible multicast ne peut pas produire de réponse. |
| [ipv6-53](ipv6.psv#L53) | 4.3 | 1251-1256 | MUST | NS de résolution multicast | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/nud/mii/README.md) · SLLA présente dans les NS de résolution multicast et de joignabilité unicast. Les NS du DAD émises depuis :: n’en contiennent pas (ipv6-96). |
| [ipv6-54](ipv6.psv#L54) | 4.4 | 1328-1329,1351-1361 | MUST | NA émises | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Cible locale unicast et bits réservés nuls. Le bit sollicité reste nul vers tous les nœuds. |
| [ipv6-55](ipv6.psv#L55) | 4.4 | 1338-1342,1367-1374 | MUST | NA en réponse à une NS | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Adresse de liaison cible toujours fournie et remplacement autorisé pour la cible locale. |
| [ipv6-56](ipv6.psv#L56) | 4.6 | 1549-1551 | MUST | NS et NA, longueur d’option | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Longueur nulle ou option incomplète invalide le message à la fin de la trame. |
| [ipv6-57](ipv6.psv#L57) | 4.6.1 | 1599-1600 | MUST | Option de liaison hors contexte | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Seule la source pour NS et la cible pour NA sont interprétées. |
| [ipv6-58](ipv6.psv#L58) | 4.6.2–4.6.4 | 1651-1654,1701-1702,1754-1755,1786-1787 | MUST | Autres options ND | **limité** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Les options de préfixe, redirection et MTU ne changent pas les états NS ou NA. Aucun apprentissage depuis RA. |
| [ipv6-59](ipv6.psv#L59) | 5.2 et 7.3 | 1967-1992,3803-3806,3827-3829 | DESCRIPTION | Hôte, prochain saut | **limité** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Client en direct pour la portée lien et le même /64, sinon passerelle statique. Le serveur réutilise la MAC du dernier saut, sans détermination de route ni suivi de joignabilité propre aux réponses. |
| [ipv6-60](ipv6.psv#L60) | 6.1.1–6.1.2 | 2139-2140,2174-2201 | MUST | RS reçue et RA invalide | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Les types 133 et 134 ne déclenchent ni réponse ni apprentissage. Le traitement des annonces valides manque en ipv6-62. |
| [ipv6-61](ipv6.psv#L61) | 6.2 | 2263-2265,2674-2679 | MUST | Routeur annonçant des préfixes | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune fonction de routeur. |
| [ipv6-62](ipv6.psv#L62) | 6.3.2 et 6.3.4 | 2886-2893,2925-2966,2979-3035 | MUST et SHOULD | Apprentissage des paramètres et routeurs | **écart** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Aucune liste conservant au moins deux routeurs découverts. Ni mise à jour obligatoire du rôle IsRouter ou état STALE par RA, ni adaptation recommandée des temporisations et du MTU. La durée de joignabilité est tirée à la confirmation. |
| [ipv6-63](ipv6.psv#L63) | 6.3.5–6.3.6 | 3107-3109,3129-3131,3144-3146 | MUST | Expiration et choix de routeur appris | **hors rôle** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Aucune liste dynamique et un seul prochain saut configuré. |
| [ipv6-64](ipv6.psv#L64) | 6.3.7 | 3161-3164,3184-3190,3223-3228 | SHOULD | Recherche d’un routeur | **écart** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Pas de RS. Une passerelle doit être configurée pour sortir du lien. |
| [ipv6-65](ipv6.psv#L65) | 7.1.1 | 3274-3294 | MUST | Validation NS | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Contrôles de la limite de sauts à 255, de la somme, du code, de la longueur et de la cible. La source nulle impose le groupe sollicité sans adresse de liaison source. |
| [ipv6-66](ipv6.psv#L66) | 7.1.2 | 3321-3339 | MUST | Validation NA | **établi** | [ntp_rfc_wire.rs](../../../rtl/tests/support/ntp_rfc_wire.rs) · Rejet des annonces invalides et de toute annonce sollicitée à destination multicast dans le chemin de résolution des amonts. |
| [ipv6-67](ipv6.psv#L67) | 4.3–4.4 et 7.1.1–7.1.2 | 1259-1260,1389-1390,3296-3298,3312-3313,3341-3347 | MUST | Réservés et options étrangères | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Les réservés restent sans effet. Une option étrangère complète est franchie selon sa longueur. |
| [ipv6-68](ipv6.psv#L68) | 7.2.1 | 3383-3397 | MUST | Initialisation des groupes | **limité** | [README.md](../../../docs/reports/r02-20270101/voisinage/etat/README.md) · Le groupe sollicité et ff02::1 sont conservés par le filtre Ethernet et IP pour ICMP. L’adhésion dynamique sur le lien n’est pas établie. |
| [ipv6-69](ipv6.psv#L69) | 7.2.2 | 3409-3414,3423-3425 | SHOULD | Source de la NS | **limité** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Le choix dépend de la portée de la cible. Une passerelle locale au lien peut donc utiliser une autre source que la sonde globale. |
| [ipv6-70](ipv6.psv#L70) | 7.2.2 | 3427-3435 | MUST et SHOULD | Résolution Ethernet | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · L’option source est présente dans les NS de résolution multicast et de joignabilité unicast. Le DAD suit une autre règle (ipv6-96). |
| [ipv6-71](ipv6.psv#L71) | 7.2.2 | 3440-3446 | MUST | Sondes en attente | **limité** | [README.md](../../../docs/reports/r02-nd6-20270101/README.md) · Une intention de sondage par association et génération. Le succès libère les demandes du même prochain saut. Le client ne stocke pas de datagrammes arbitraires. |
| [ipv6-72](ipv6.psv#L72) | 7.2.2 et 7.3.3 | 3448-3452,4010-4013,4377 | MUST NOT | Cadence des sollicitations par voisin | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/nud/control/README.md) · À 50 MHz, hors reset et à configuration fixe, la garde par voisin entre résolutions multicast indépendantes impose au moins 7 × 2²³ fronts. Une relance ou une transition vers ou depuis une NS unicast attend au moins 2²⁶ fronts après confirmation du SFD. |
| [ipv6-73](ipv6.psv#L73) | 7.2.2 | 3454-3457,4360 | MUST | Résolution épuisée | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/confirmed/README.md) · Trois départs confirmés et dernier délai complet sans réponse avant le résultat local de type 1, code 3 par sonde encore en attente. Reprise avec un et quatre amonts après suspension TX. Une annonce validée à l’échéance prime. |
| [ipv6-74](ipv6.psv#L74) | 7.2.3 | 3461-3478 | MUST | NS de cible étrangère | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Seule une cible locale attribuée peut déclencher une réponse. Aucun rôle proxy. |
| [ipv6-75](ipv6.psv#L75) | 7.2.3 | 3484-3490,3496-3500 | SHOULD | Création sur NS avec option source | **écart** | [README.md](../../../docs/reports/r02-nd6-20270101/cache/README.md) · Une NS seule ne crée aucune entrée. Le cache est réservé aux résolutions du client. Une nouvelle résolution peut donc être nécessaire en sens inverse. |
| [ipv6-76](ipv6.psv#L76) | 7.2 et 7.2.3 | 3370-3376,3490-3494,3502-3506 | MUST et MUST NOT | Actualisation sur NS | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/cache/control/README.md) · Sans option source ou avec source non spécifiée, aucune création ni mise à jour. Pour une entrée vivante, une nouvelle MAC validée donne STALE et préserve IsRouter. |
| [ipv6-77](ipv6.psv#L77) | 7.2.4 | 3521-3523,3537-3539 | MUST | NA du détenteur | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Adresse cible incluse, drapeau routeur nul et remplacement autorisé. |
| [ipv6-78](ipv6.psv#L78) | 7.2.4 | 3545-3549 | MUST | Réponse au DAD d’un tiers | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/dad/mii/README.md) · Sur les deux adresses attribuées, une NS de source nulle reçoit une NA vers tous les nœuds, S=0, O=1 et R=0. Aucun apprentissage. |
| [ipv6-79](ipv6.psv#L79) | 7.2.5 | 3564-3568,3576-3580 | SHOULD | NA sans entrée ou résolution incomplète sans option cible | **établi** | [nd_refresh.rs](../../../rtl/tests/support/nd_refresh.rs) · Sans entrée ni demande, aucune création. Une NA sans TLLA ne termine pas une résolution. Sur une entrée encore valide elle peut confirmer la joignabilité et modifier le rôle. |
| [ipv6-80](ipv6.psv#L80) | 7.2.5 | 3591-3600 | DESCRIPTION | NA non sollicitée pendant résolution | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/cache/formal/README.md) · En état INCOMPLETE pour la bonne cible, S=0 avec TLLA valide donne STALE. S=1 exige une destination unicast. Le rôle suit R. Une destination hors lien exige un routeur. |
| [ipv6-81](ipv6.psv#L81) | 7.2.5 et 7.3.3 | 3605-3630,3654-3660,4039-4051 | MUST | Actualisation d’une entrée complète et perte du rôle de routeur | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/cache/mii/README.md) · Profil statique sans liste de routeurs dynamique. Mise à jour selon O, S et TLLA. R=0 réévalue tous les prochains sauts partagés, sans supprimer l’accès direct. Reprise hors lien après R=1. Source égale à la cible, annonces locales unicast ou tous les nœuds. |
| [ipv6-82](ipv6.psv#L82) | 7.2.6–7.2.8 | 3679-3687,3744-3748,3772-3778 | MUST | Annonces spontanées, anycast et proxy | **hors rôle** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Aucun de ces modes d’émission. |
| [ipv6-83](ipv6.psv#L83) | 7.3.1 et 7.3.3 | 3850-3861,3872-3875,4053-4059 | MUST NOT | Confirmation de joignabilité | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/nud/formal/README.md) · Une NA sollicitée acceptée confirme la joignabilité. Ni indication de liaison, ni annonce spontanée, ni nouvel envoi ne la confirment. Aucune indication de progression issue d’UDP utilisée. |
| [ipv6-84](ipv6.psv#L84) | 7.3 et 7.3.3 | 3803-3806,3827-3829,3952-3965,3967-3971,3983-4008,4362,4375-4379 | DESCRIPTION | Détection d’inaccessibilité des voisins du client NTP | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/nud/README.md) · Amonts IPv6 simulés sur routes statiques. Au premier envoi sur entrée STALE, attente de 5 s puis trois NS unicast au maximum. Après le troisième délai complet, le prochain sondage relance la résolution multicast. La garde commune peut espacer davantage les sondes concurrentes. Le serveur répond directement à la MAC du dernier saut. |
| [ipv6-85](ipv6.psv#L85) | 8.1 | 4097-4126 | MUST | Redirect invalide | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Le type 137 est ignoré silencieusement, indépendamment de la cible. Les redirections valides restent sans effet (ipv6-86). |
| [ipv6-86](ipv6.psv#L86) | 8.1 et 8.3 | 4136-4139,4209-4240 | MUST et SHOULD | Redirect valide | **écart** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Aucune mise à jour du trajet recommandée. Ni reconnaissance obligatoire de la cible directe, ni marquage du routeur, ni passage à STALE sur création ou changement de MAC. Le trajet reste statique. |
| [ipv6-87](ipv6.psv#L87) | 8.3 | 4242 | MUST NOT | Hôte terminal | **établi** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Aucun Redirect généré. |
| [ipv6-88](ipv6.psv#L88) | 9 | 4252-4264,4299-4301,4333-4334 | MUST | Extensibilité des options | **limité** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Les options étrangères sont sautées. Les doubles options d’adresse recherchées entraînent un rejet local. Pas de prise en charge universelle des types ND. |
| [ipv6-89](ipv6.psv#L89) | 9 | 4329-4331 | MUST NOT | Taille des NS et NA produites | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/nud/mii/README.md) · NS DAD de 24 octets (ipv6-96), NS de résolution et de joignabilité et NA de 32 octets. Tous ces messages restent sous la MTU. |
| [ipv6-90](ipv6.psv#L90) | 11.2 | 4513-4515 | MUST | ND avec AH ou ESP | **hors rôle** | [README.md](../../../docs/reports/r02-20261231/README.md) · IPsec exclu du profil v1. |
| [ipv6-151](ipv6.psv#L151) | 7.2.5 | 3591-3600 | DESCRIPTION | État et rôle du voisin, émission en attente | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/cache/mii/README.md) · Le client utilise la MAC apprise à la prochaine consultation. La route est statique. R=1 est indispensable pour joindre une destination hors lien via cette passerelle. Une destination directe reste accessible même avec R=0. |

## RFC 4862

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc4862.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-4862)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-91](ipv6.psv#L91) | 5.1 | 552-554,567-576 | MUST | Interface multicast, DupAddrDetectTransmits | **établi** | [config.rs](../../../rtl/src/config.rs) · DAD_TRANSMITS par interface à la construction. Une NS par adresse sur BoardFrance scindé, zéro pour désactiver. Les autres profils conservent zéro par défaut. |
| [ipv6-92](ipv6.psv#L92) | 5.3 | 597-610,623-646 | DESCRIPTION | Création de l’adresse de lien | **établi** | [config.rs](../../../rtl/src/config.rs) · Préfixe de lien et EUI-64 modifié de la MAC. |
| [ipv6-93](ipv6.psv#L93) | 5.4 | 653-659,665-667,679-680,701-709 | MUST | Vérification avant affectation unicast | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/dad/README.md) · Sur BoardFrance scindé, LL puis globale si activée. Aucune admission unicast avant confirmation SFD et délai complet par adresse. Hypothèses multicast en ipv6-96. |
| [ipv6-94](ipv6.psv#L94) | 5.4 | 661-663 | MUST NOT | Adresses anycast | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune adresse anycast. |
| [ipv6-95](ipv6.psv#L95) | 5.4.1 | 744-748 | MUST | NS et NA invalides | **limité** | [README.md](../../../docs/reports/r02-nd6-20270101/dad/mii/README.md) · Silence et absence de conflit induit vérifiés notamment sur Hop Limit incorrect, NS de source nulle avec SLLA et NA multicast avec S=1. Les variantes d’options ne sont pas exhaustives. |
| [ipv6-96](ipv6.psv#L96) | 5.4.2 | 752-779,791-817 | MUST et SHOULD | Préparation et émission du DAD local | **limité** | [README.md](../../../docs/reports/r02-nd6-20270101/dad/README.md) · NS depuis :: vers le groupe sollicité, sans SLLA. Délai de 2²⁶ fronts après confirmation. Filtres permanents, sans rapport MLD ni attente initiale aléatoire. Livraison multicast requise. |
| [ipv6-97](ipv6.psv#L97) | 5.4.3 | 821-835,853-868 | MUST NOT | Réponse pour une adresse provisoire | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/dad/formal/README.md) · Une NS ne déclenche de réponse que pour une cible déjà attribuée. Une sonde concurrente sur la même cible provisoire bloque son affectation. Pas de retour multicast local sur le lien supposé. |
| [ipv6-98](ipv6.psv#L98) | 5.4.4–5.4.5 | 874-886,905-906 | MUST NOT | Non-affectation de l’adresse dupliquée | **établi** | [README.md](../../../docs/reports/r02-nd6-20270101/dad/mii/README.md) · Un conflit pendant DAD interdit l’affectation jusqu’au reset. Sur LL, les deux adresses restent indisponibles. Les recommandations de journalisation et d’arrêt IP sont traitées séparément dans finale/ipv6.md. |
| [ipv6-99](ipv6.psv#L99) | 5.5 | 942-947 | MUST | Création automatique d’adresses globales | **écart** | [config.rs](../../../rtl/src/config.rs) · Adresse globale statique facultative. Pas de traitement SLAAC activé par défaut ni de renumérotation dynamique. |
| [ipv6-100](ipv6.psv#L100) | 5.5.3 | 980-995,1015-1018 | MUST | Préfixe de routeur appris | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune création d’adresse à partir des annonces. Les règles de longueur et de durée des préfixes ne sont pas exercées. |
| [ipv6-101](ipv6.psv#L101) | 5.5.4 | 1110-1113,1134-1136,1143-1145,1155-1157 | MUST | Dépréciation et expiration | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Les adresses statiques n’ont pas de durée de validité annoncée. |

## RFC 5227

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc5227.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-5227)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-154](ipv4.psv#L154) | 1.3 | 365-374 | DESCRIPTION | Applicabilité sur Ethernet | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Le profil associe IPv4 et ARP sur Ethernet. L’adresse statique ne prouve aucune procédure de détection de conflit. |
| [ipv4-155](ipv4.psv#L155) | 2.1 | 513-522 | MUST | Test de l’adresse avant usage et à la reconnexion pour un hôte ACD | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucune vérification locale préalable par sonde. L’unicité de l’adresse configurée reste à assurer au déploiement. |
| [ipv4-156](ipv4.psv#L156) | 2.1 | 524-527 | MUST NOT | Sondage périodique de sa propre adresse | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucun sondage ACD périodique. Les résolutions des prochains sauts ont un autre objet. |
| [ipv4-157](ipv4.psv#L157) | 2.1.1 | 532-541 | MUST | Format des sondes ACD locales | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · L’émetteur de résolution emploie son adresse locale. Aucune séquence de sondes avec source IPv4 nulle. |
| [ipv4-158](ipv4.psv#L158) | 2.1.1 | 543-549 | should | Temporisation et répétition des sondes ACD | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucune attente aléatoire ni série de sondes de l’adresse candidate. |
| [ipv4-159](ipv4.psv#L159) | 2.1.1 | 551-558 | MUST | Détection d’une adresse déjà utilisée pendant le sondage | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucun état de vérification préalable ni rejet de la configuration sur ce critère. |
| [ipv4-160](ipv4.psv#L160) | 2.1.1 | 567-572 | SHOULD | Détection de sonde concurrente avant usage | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · Le répondant en service ne départage pas deux adresses candidates lors du démarrage. |
| [ipv4-161](ipv4.psv#L161) | 2.1.1 | 586-592 | MUST | Limitation des essais après conflits répétés | **hors rôle** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucune boucle de choix automatique d’une autre adresse. |
| [ipv4-162](ipv4.psv#L162) | 2.3 | 636-646 | MUST | Annonce de prise d’adresse | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucune annonce ACD en début de service. Les voisins peuvent conserver une ancienne correspondance. |
| [ipv4-163](ipv4.psv#L163) | 2.4 | 655-666,692-694,709-724 | MUST | Conflit en cours de service et défense | **écart** | [arp32.rs](../../../rtl/src/arp32.rs) · Aucune stratégie ACD d’abandon ou de défense temporisée. Une réponse à une demande ARP ne démontre pas cette fonction. |
| [ipv4-164](ipv4.psv#L164) | 2.5 | 757-767 | MUST | Répondre aux requêtes ordinaires pour une adresse déjà en service | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Une requête valide pour l’adresse locale déclenche une réponse au demandeur. |
| [ipv4-165](ipv4.psv#L165) | 2.5 | 757-767 | MUST | Répondre aux sondes de tiers à source IPv4 nulle | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-5227) · Le scénario classé en 2.1.1 teste le tiers qui découvre l’adresse occupée. La preuve du répondant relève de 2.5. |
| [ipv4-166](ipv4.psv#L166) | 2.6 | 823-826 | SHOULD NOT | Diffusion systématique des réponses | **établi** | [arp32.rs](../../../rtl/src/arp32.rs) · Une réponse vise la MAC du demandeur. |

## RFC 5905

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc5905.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-5905)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-7](ntp.psv#L7) | 2 | 295-296 | MUST | Serveur et client, déclaration intégrale NTPv4 | **limité** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-5905) · Formats et échanges unicast testés, sans certification de tous les algorithmes ni modes. |
| [ntp-8](ntp.psv#L8) | 2 | 297-298 | SHOULD | Secondaire, discipline complète | **écart** | [README.md](../../../docs/reports/r02-20270101/discipline/README.md) · Le filtre, la sélection et la boucle PI spécialisés privilégient la continuité après acquisition. Le rattrapage peut prendre plus de temps. |
| [ntp-9](ntp.psv#L9) | 2 | 298-300 | MUST | D1, substitution d’algorithmes à résultats identiques | **écart** | [README.md](../../../docs/reports/r02-20270101/discipline/integration/confirmation/README.md) · D1 clos pour le profil v1 hors carte. Seuil de 128 ms, deux groupes de mesures disjoints, saut en strate 16 et revalidation. Délai variable sous dérive et repli progressif sans confirmation. Les sorties ne sont pas identiques. |
| [ntp-10](ntp.psv#L10) | 7.4 | 1308-1309,1323-1324 | MUST | K1, inspection après validation du KoD | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Le client distingue les codes actifs, les codes passifs et les messages hors association. Aucun KoD ne donne une mesure. |
| [ntp-11](ntp.psv#L11) | 7.4 | 1311-1313 | MUST | K2, DENY ou RSTR validé, arrêt des associations concernées | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Invalidation des quatre emplacements éligibles et de leurs mesures. Aucune nouvelle admission vers cette destination. |
| [ntp-12](ntp.psv#L12) | 7.4 | 1311-1313 | MUST | K2, arrêt physique si plusieurs associations partagent une destination | **limité** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Avec alias une sonde déjà remise à UDP peut encore partir. Les quatre adresses du profil matériel sont distinctes. |
| [ntp-13](ntp.psv#L13) | 7.4 | 1315-1317 | MUST | K3 et K4, RATE validé et erratum 3007 | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Recul à jour avant toute admission dans le groupe. Limite Poll 10 et perte de confirmation simulée. La borne au SFD suppose les horloges et le service S01. |
| [ntp-14](ntp.psv#L14) | 7.4 | 1319-1321 | MUST | K1, code expérimental X | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-5905) · Ignoré sans consommer la sonde, la réponse valable peut suivre. |
| [ntp-15](ntp.psv#L15) | 7.4 | 1377-1379 | MUST NOT et MUST | K1, dates du KoD | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Les actions ignorent les dates de réception et d’émission du KoD. L’origine doit correspondre à la sonde. |
| [ntp-16](ntp.psv#L16) | 9.2 | 1926-1928 | SHOULD | Initialisation après réception en diffusion | **hors rôle** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-5905) · Associations unicast statiques, aucune diffusion. |
| [ntp-17](ntp.psv#L17) | 11.2.3 | 2516-2518,2527 | SHOULD | D3, PANIC après acquisition | **écart** | [README.md](../../../docs/reports/r02-20270101/discipline/README.md) · D3 clos pour la v1 avec écart accepté. Reprise autonome sur deux corrections admissibles consécutives de même génération, sans journal persistant. Une réponse déjà décidée peut conserver son statut. |
| [ntp-18](ntp.psv#L18) | 11.2.3 | 2527-2531 | MUST | D2, invalider l’état temporel des quatre associations après STEP | **établi** | [README.md](../../../docs/reports/r02-20270101/discipline/README.md) · Générations, sondes et filtres empêchent le réemploi des anciennes dates au retour de la synchronisation. |
| [ntp-19](ntp.psv#L19) | 11.2.3 | 2529-2531 | MUST | D2, redémarrage identique au démarrage initial | **limité** | [README.md](../../../docs/reports/r02-20270101/discipline/README.md) · L’invalidation est logique. Les interdictions et le recul de cadence persistent volontairement pour respecter K2 et K3. |

## RFC 6056

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc6056.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-6056)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-20](ntp.psv#L20) | 3.2 | 549-553 | SHOULD NOT | Ports réservés aux services locaux | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Le client BoardFrance utilise la plage dynamique, disjointe du service local 123. |
| [ntp-21](ntp.psv#L21) | 3.2 | 569-576 | SHOULD | Choix de la plus grande plage disponible | **écart** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · La v1 réserve 4 096 valeurs par association pour assurer la séparation des quatre ports sans table d’allocation générale. |
| [ntp-22](ntp.psv#L22) | 3.3 | 580-582 | SHOULD | Sélection par association | **limité** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-6056) · Dépendance à la graine testée. Aucune assurance statistique déduite des essais de ports. |
| [ntp-23](ntp.psv#L23) | 4 | 1200-1209 | SHOULD | Traduction de port | **hors rôle** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Le FPGA est un hôte sans NAPT. |
| [ntp-24](ntp.psv#L24) | 5 | 1273-1276 | MUST NOT | Algorithme 1 avec exclusions massives | **hors rôle** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Construction directe dans quatre sous-ensembles disjoints sans parcours d’une liste. |

## RFC 6437

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc6437.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-6437)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-102](ipv6.psv#L102) | 1 | 177-180 | SHOULD | Source capable de marquer les flux | **écart** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Marquage actif absent. Pas de répartition par étiquette émise. |
| [ipv6-103](ipv6.psv#L103) | 2 | 202-219 | DESCRIPTION | Réception IPv6 | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-6437) · Le service accepte des étiquettes distinctes de la classe de trafic. |
| [ipv6-104](ipv6.psv#L104) | 2 | 233-235,245-250 | MUST | Transit ou répartition de charge | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucun transfert d’un paquet reçu vers un autre lien. |
| [ipv6-105](ipv6.psv#L105) | 3 | 271-275,288-295 | SHOULD | Attribution et distribution des étiquettes | **écart** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Le chemin unicast ne distingue pas les flux par étiquette afin de conserver un en-tête fixe. |
| [ipv6-106](ipv6.psv#L106) | 3 | 318-319 | MUST | Source sans attribution de flux | **établi** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Les vingt bits de l’étiquette émise sont nuls. |
| [ipv6-107](ipv6.psv#L107) | 3 | 322-324,362-363 | MUST | Réécriture en transit | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune fonction de transfert. |
| [ipv6-108](ipv6.psv#L108) | 4 | 373-377 | MUST | Établissement d’état par flux | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune signalisation de flux. |

## RFC 6724

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc6724.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-6724)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-109](ipv6.psv#L109) | 2 | 253-260 | DESCRIPTION | Répondant unicast | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-6724) · L’adresse locale sollicitée est réutilisée comme source de la réponse. |
| [ipv6-110](ipv6.psv#L110) | 2.1 | 322-331 | SHOULD | Sélection configurable | **écart** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Profil spécialisé à interface unique sans table de politiques configurable. Aucune préférence générale entre préfixes. |
| [ipv6-111](ipv6.psv#L111) | 2.1 | 358-363 | MUST NOT | Ajout automatique de préfixes | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune acquisition dynamique de lignes. |
| [ipv6-112](ipv6.psv#L112) | 3.2–3.4 | 439-441,461-462,469-472,477-484 | MUST | Classement de familles mixtes | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Les destinations d’amont sont explicites, sans comparaison de résultats DNS ni bouclage. |
| [ipv6-113](ipv6.psv#L113) | 4 | 520-522,539-551 | MUST NOT | Sources candidates pour NTP | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Une seule interface, source locale au lien ou globale configurée active. La configuration doit fournir des adresses unicast valides. |
| [ipv6-114](ipv6.psv#L114) | 4 | 554-555,570-575 | MUST | Traduction ou choix applicatif de source | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucun traducteur ni interface de sélection explicite par application. |
| [ipv6-115](ipv6.psv#L115) | 5 | 600-608,630-635 | MUST | Choix de source amont | **limité** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-6724) · Les cas de portée lien et globale couvrent la règle 2 avec deux adresses statiques. Aucun classement général à huit règles revendiqué. |
| [ipv6-116](ipv6.psv#L116) | 5 | 653-657,695-710 | MUST | Mobilité et sources temporaires | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune adresse temporaire ou mobile à départager. |
| [ipv6-117](ipv6.psv#L117) | 6 | 744-745,756-758 | MUST | Ordonnancement de destinations possibles | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Chaque association possède une adresse unique. Aucune liste de destinations d’un même nom à classer. |

## RFC 6864

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc6864.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-6864)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv4-167](ipv4.psv#L167) | 4.1 | 354-355 | MUST NOT | Usage de l’identifiant pour dédoublonner | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-6864) · Des identifiants atomiques répétés ne suppriment pas les requêtes NTP. |
| [ipv4-168](ipv4.psv#L168) | 4.1 | 375-376 | MUST | Ignorer l’identifiant atomique | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le champ contribue à la somme d’en-tête sans déterminer l’admission ni l’association. |
| [ipv4-169](ipv4.psv#L169) | 4.2 | 421-423 | MUST NOT | Réutilisation à la retransmission non atomique | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Seuls des datagrammes atomiques sont émis. |
| [ipv4-170](ipv4.psv#L170) | 4.3 | 438-441 | MUST NOT | Répétition d’identifiant pour un flux non atomique | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · DF vaut un, MF et décalage sont nuls. L’identifiant zéro peut être commun aux paquets émis. |
| [ipv4-171](ipv4.psv#L171) | 4.3 | 458 | MUST NOT | Fragmentation lorsque DF vaut un | **établi** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Le générateur n’émet aucun fragment. |
| [ipv4-172](ipv4.psv#L172) | 4.3 | 460 | MUST NOT | Suppression de DF en transit | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Le terminal ne relaie aucun paquet. |
| [ipv4-173](ipv4.psv#L173) | 5.2 | 542-546 | MUST | Cadence permettant l’unicité des identifiants non atomiques | **hors rôle** | [ipv4_tx32.rs](../../../rtl/src/ipv4_tx32.rs) · Aucune source non atomique. La limitation NTP répond à un autre besoin. |
| [ipv4-174](ipv4.psv#L174) | 5.2 | 550-553 | SHOULD | Intégrité au-dessus d’IPv4 | **limité** | [README.md](../../../docs/reports/network-20261230/README.md) · Contrôle UDP lorsqu’une somme est présente. Le service mixte admet les messages clairs sans somme UDP en IPv4. |
| [ipv4-175](ipv4.psv#L175) | 5.3.1 | 625-628 | MUST | Réécriture des adresses en transit | **hors rôle** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Aucun mécanisme de traduction d’adresses. |

## RFC 6946

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc6946.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-6946)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-118](ipv6.psv#L118) | 4 | 261-268 | MUST | Fragment atomique UDPv6 direct | **établi** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · Décalage nul et bit M nul. N01 établit l’indépendance avant et après d’autres fragments du même identifiant et la reprise. |
| [ipv6-119](ipv6.psv#L119) | 4 | 261-268 | MUST | Atomique avec autres chaînes | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · Le chemin spécial couvre UDP direct. Les autres chaînes restent une limite de R06. |
| [ipv6-120](ipv6.psv#L120) | 4 | 292-296 | MUST NOT | Maintien de fragments ordinaires en attente | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · Aucun contexte de réassemblage à conserver. La garantie inverse sera à établir en R04. |

## RFC 7821

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc7821.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-7821)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-25](ntp.psv#L25) | 3.2.1 | 415-416 | MUST | Émetteur du complément, champ réservé nul | **hors rôle** | [README.md](../../../docs/reports/store-20261231/README.md) · La v1 ne produit pas ce champ. |
| [ntp-26](ntp.psv#L26) | 3.2.1 | 415-416 | MUST | Destinataire du complément, ignorer MBZ | **établi** | [README.md](../../../docs/reports/store-20261231/README.md) · Les champs admis en clair sont parcourus selon leur longueur. Le récepteur n’interprète pas les octets réservés. |
| [ntp-27](ntp.psv#L27) | 3.2.4 | 442-443 | SHOULD | Réception en clair après somme UDP | **limité** | [README.md](../../../docs/reports/r02-20270101/extensions/mii/README.md) · Le témoin sans clés sert le T1 corrigé après vérification UDP. Le serveur mixte v1 limite le clair à 48 octets et ignore la même requête valide de 76 octets. |
| [ntp-28](ntp.psv#L28) | 3.3 | 460-462 | SHOULD | Champ non reconnu à réception | **limité** | [README.md](../../../docs/reports/r02-20270101/extensions/README.md) · Saut par longueur dans les profils qui acceptent les extensions. En mode mixte, la v1 écarte toute requête claire étendue (X1). |
| [ntp-29](ntp.psv#L29) | 3.4 | 479-480 | MUST NOT | X2, complément et signature | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/signe/README.md) · Les deux rôles excluent 0x2005 aux trois positions d’une chaîne signée. Les mêmes octets dans le corps opaque sont acceptés. La v1 n’émet aucun champ de ce type. |

## RFC 7822

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc7822.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-7822)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-30](ntp.psv#L30) | 3 | 212-213 | SHOULD et MAY | X1, type inconnu en réception | **limité** | [README.md](../../../docs/reports/r02-20270101/extensions/README.md) · La décision X1 conserve le clair à 48 octets sur le serveur mixte v1 et exclut les requêtes claires étendues, même valides. La permission de rejet des types inconnus ne couvre pas à elle seule le complément de somme connu. |
| [ntp-31](ntp.psv#L31) | 3 | 214-218 | DESCRIPTION | X1, taille minimale et alignement | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/format/README.md) · Quatre mots au moins par champ, alignement, reste et fin exacte contrôlés. Le datagramme limite la longueur admise. |
| [ntp-32](ntp.psv#L32) | 3 | 237-243 | MUST | Définir un nouveau type et ses exigences de MAC | **hors rôle** | [README.md](../../../docs/reports/store-20261231/README.md) · Aucun nouveau type d’extension défini par ce projet. |
| [ntp-33](ntp.psv#L33) | 3 | 247-249 | MUST | X2, champs imposant un MAC commun | **hors rôle** | [README.md](../../../docs/reports/store-20261231/README.md) · Aucun ensemble de types pris en charge n’impose plusieurs MAC. Un seul algorithme local et une seule longueur. |
| [ntp-34](ntp.psv#L34) | 3 | 252-253 | MUST NOT | X2, émettre des champs imposant des algorithmes incompatibles | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/mii/README.md) · Aucune extension émise. L’en-tête signé porte un seul suffixe de 20 octets. |
| [ntp-35](ntp.psv#L35) | 3 | 255-257 | MUST | X1, champs reconnus exigeant des algorithmes incompatibles | **hors rôle** | [README.md](../../../docs/reports/store-20261231/README.md) · Aucun tel couple reconnu. Réévaluer le rejet explicite avant d’ajouter un type imposant un MAC. |
| [ntp-36](ntp.psv#L36) | 3 | 261-263 | MUST NOT | X2, taille du MAC seul | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/README.md) · Identifiant de 4 octets et étiquette de 16 octets. Pas de négociation de MAC long. |
| [ntp-37](ntp.psv#L37) | 3 | 289-294 | MUST | X1, champ unique sans MAC | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/mii/README.md) · Au moins 28 octets quand les extensions claires sont admises. |
| [ntp-38](ntp.psv#L38) | 3 | 296-299 | MUST | X1, plusieurs champs sans MAC | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/mii/README.md) · Dernier champ de 28 octets au moins, précédents de 16 au moins. Essais de trames complètes et de reprise. |
| [ntp-39](ntp.psv#L39) | 4 | 320-322 | MUST NOT | Filtrage par équipement intermédiaire | **hors rôle** | [README.md](../../../docs/reports/store-20261231/README.md) · Le FPGA termine le trafic. |

## RFC 8200

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc8200.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-8200)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ipv6-121](ipv6.psv#L121) | 1 | 221-223 | required | Terminal IPv6 | **limité** | [icmpv6_32.rs](../../../rtl/src/icmpv6_32.rs) · Sous-ensemble ICMPv6 détaillé dans les lignes 4443. |
| [ipv6-122](ipv6.psv#L122) | 3 | 320-331,344-347 | DESCRIPTION | En-tête IPv6 reçu | **établi** | [ip_rx32.rs](../../../rtl/src/ip_rx32.rs) · Version 6, longueur de charge et protocole déterminent la livraison. Huit octets retirés pour UDP atomique. |
| [ipv6-123](ipv6.psv#L123) | 3 | 353-355 | should not | Destinataire final | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8200) · Une limite de sauts nulle ne suffit pas à rejeter UDPv6 local. ND impose sa propre valeur. |
| [ipv6-124](ipv6.psv#L124) | 4 | 434-439,460-463 | must | Parcours sans réordonnancement | **P2** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · Le filtre ne saute aucun en-tête inconnu. Traitement complet des chaînes et placement Hop-by-Hop reportés en R06. |
| [ipv6-125](ipv6.psv#L125) | 4 | 466-474 | should | Protocole suivant inconnu ou mal placé | **P2** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · Le filtre bloque la livraison. Aucune émission de Parameter Problem code 1. R06 pour les chaînes. |
| [ipv6-126](ipv6.psv#L126) | 4.1 | 514-539 | should | Ordre des extensions émises | **hors rôle** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Aucune extension IPv6 construite sur le chemin sortant. |
| [ipv6-127](ipv6.psv#L127) | 4.1 | 549-554 | must | Ordre et répétition à la réception | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · IP6-2 en R06. Les chaînes non couvertes sont refusées même si valides. |
| [ipv6-128](ipv6.psv#L128) | 4.2 | 586-613 | must | Options reconnues et actions des types inconnus | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · R06 pour le parcours séquentiel, les actions de rejet et les notifications. |
| [ipv6-129](ipv6.psv#L129) | 4.2 | 624-625 | must | Authentification IP | **hors rôle** | [README.md](../../../docs/reports/r02-20261231/README.md) · AH et ESP exclus de la v1 indépendamment du report R06. |
| [ipv6-130](ipv6.psv#L130) | 4.2 | 654-655 | must | Pad1 et PadN IPv6 | **P2** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · Les options de bourrage ne rendent pas la chaîne acceptable avant R06. |
| [ipv6-131](ipv6.psv#L131) | 4.4 | 792-803 | must | Type de routage inconnu | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · Aucune distinction selon Segments Left et aucune notification associée avant R06. |
| [ipv6-132](ipv6.psv#L132) | 4.5 | 865-867,934-936,1019-1021,1050-1051 | must | Fragmentation à la source | **hors rôle** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Aucun fragment créé. La taille est plafonnée avant émission. |
| [ipv6-133](ipv6.psv#L133) | 4.5 | 1133-1140 | should | Datagramme atomique UDPv6 direct | **établi** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · Décapsulation et traitement indépendant, y compris les identifiants extrêmes et les champs réservés non nuls. |
| [ipv6-134](ipv6.psv#L134) | 4.5 | 1146-1152 | must | Expiration du réassemblage | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · R04 pour la destruction après 60 secondes et l’erreur Time Exceeded si le premier fragment est disponible. |
| [ipv6-135](ipv6.psv#L135) | 4.5 | 1154-1166 | must | Longueur de fragment incorrecte ou excessive | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · Le rejet général des fragments ne prouve pas les diagnostics spécifiques prévus en R04. |
| [ipv6-136](ipv6.psv#L136) | 4.5 | 1168-1172 | should | Premier fragment sans en-tête complet | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · Aucune erreur Parameter Problem code 3 avant R04. |
| [ipv6-137](ipv6.psv#L137) | 4.5 | 1183-1187 | must | Fragments en chevauchement | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · R04 pour l’abandon silencieux de tout le contexte. |
| [ipv6-138](ipv6.psv#L138) | 4.7 | 1305-1312 | must | Aucun protocole suivant | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8200) · La valeur 59 termine le traitement. Les octets restants n’atteignent pas UDP. |
| [ipv6-139](ipv6.psv#L139) | 5 | 1378-1388 | must | Lien Ethernet | **établi** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Le plafond émis de 1460 octets de charge donne 1500 octets avec l’en-tête. |
| [ipv6-140](ipv6.psv#L140) | 5 | 1390-1391 | must | Réception au MTU du lien | **limité** | [README.md](../../../docs/reports/network-20261230/ip/README.md) · Les exemples à 1500 octets couvrent UDPv6 et sa citation. Ils ne démontrent pas le traitement universel de tout protocole. |
| [ipv6-141](ipv6.psv#L141) | 5 | 1393-1398 | recommended | Découverte du MTU de chemin | **limité** | [ntp_icmp.rs](../../../rtl/src/ntp_icmp.rs) · Les sondes et réponses NTP tiennent sous 1280 octets. La remontée Packet Too Big ne prouve pas une adaptation de taille pour Echo. |
| [ipv6-142](ipv6.psv#L142) | 5 | 1414-1416 | must | Réception après réassemblage jusqu’à 1500 octets | **P2** | [README.md](../../../docs/reports/r02-20261231/README.md) · IP6-1 en R04. Les fragments non atomiques ne livrent aucune requête NTP. |
| [ipv6-143](ipv6.psv#L143) | 6 | 1425-1430 | DESCRIPTION | Étiquette de flux | **établi** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Valeur nulle conforme au cas sans attribution de la RFC 6437. |
| [ipv6-144](ipv6.psv#L144) | 7 | 1434-1441 | DESCRIPTION | Classe de trafic | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8200) · Traitement distinct de l’étiquette de flux. Les règles DS et ECN relèvent des RFC 2474 et 3168. |
| [ipv6-145](ipv6.psv#L145) | 8.1 | 1467-1471,1500-1526 | must | Somme transport | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8200) · Adresses IPv6, longueur de couche supérieure et numéro de protocole sont inclus. Une somme modifiée échoue malgré une signature valide. |
| [ipv6-146](ipv6.psv#L146) | 8.1 | 1533-1536 | must | Émission UDPv6 | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8200) · Calcul obligatoire et représentation du résultat nul par 0xffff. |
| [ipv6-147](ipv6.psv#L147) | 8.1 | 1536-1537 | must | Réception UDPv6 | **établi** | [udp_rx32.rs](../../../rtl/src/udp_rx32.rs) · Une somme absente interdit la livraison. Aucune exemption de tunnel. |
| [ipv6-148](ipv6.psv#L148) | 8.1 | 1537 | should | Journalisation d’une somme absente | **écart** | [udp_rx32.rs](../../../rtl/src/udp_rx32.rs) · Rejet vérifié sur port ouvert et fermé. Aucune journalisation de l’événement distincte des erreurs d’en-tête. Le diagnostic reste incomplet. |
| [ipv6-149](ipv6.psv#L149) | 8.3 | 1577-1581 | must | Budget de taille | **établi** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · Le plafond soustrait les quarante octets de l’en-tête IPv6. |
| [ipv6-150](ipv6.psv#L150) | 8.4 | 1592-1598 | must not | Réponse sans reprise automatique du routage reçu | **établi** | [ipv6_tx32.rs](../../../rtl/src/ipv6_tx32.rs) · L’émetteur ne fabrique pas d’en-tête Routing. |

## RFC 8573

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc8573.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-8573)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-40](ntp.psv#L40) | 2 | 100-101 | MUST | X2, abandon de l’ancien MAC | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8573) · Seul AES-CMAC est configuré pour NTP signé. Le calcul du RefID ne participe pas au MAC. |
| [ntp-41](ntp.psv#L41) | 3 | 106-108 | MUST | X2, couverture intégrale de l’en-tête et des extensions | **établi** | [README.md](../../../docs/reports/r02-20270101/extensions/signe/README.md) · Vérification du message complet dans les deux rôles et familles, y compris les extensions en chaîne et à la MTU. L’identifiant de clé est hors calcul. |
| [ntp-42](ntp.psv#L42) | 3 | 108-109 | MUST | X2, clé AES-128 | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8573) · Les configurations signées et vecteurs de référence utilisent 128 bits. |
| [ntp-43](ntp.psv#L43) | 3 | 119-120 | MUST | X2, longueur de l’étiquette | **établi** | [ntp_rfc_auth.rs](../../../rtl/tests/support/ntp_rfc_auth.rs) · Étiquette de 16 octets, les suffixes incomplets sont écartés. |
| [ntp-44](ntp.psv#L44) | 3 | 124-128 | MUST | X2, accord des correspondants sur la clé et son identifiant | **limité** | [ntp_rfc_auth.rs](../../../rtl/tests/support/ntp_rfc_auth.rs) · Correspondants synthétiques appariés et cas de désaccord vérifiés. La distribution hors bande relève de l’exploitation. |

## RFC 8633

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc8633.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-8633)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-45](ntp.psv#L45) | 2.1 | 222-226 | RECOMMENDED | Opérateur du réseau de transit | **hors rôle** | [security.md](../../../docs/security.md) · Le FPGA ne met pas en œuvre la politique de routage de l’opérateur. |
| [ntp-46](ntp.psv#L46) | 3.2 | 298-300 | SHOULD | Diversité de quatre sources | **limité** | [config.rs](../../../rtl/src/config.rs) · Quatre adresses distinctes, sélection et perte d’une source vérifiées. L’indépendance réelle des références reste une condition d’exploitation. |
| [ntp-47](ntp.psv#L47) | 3.4 | 363-369 | RECOMMENDED et SHOULD | Services de contrôle NTP | **hors rôle** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8633) · Le profil unicast ne propose pas de protocole de contrôle distant. |
| [ntp-48](ntp.psv#L48) | 3.5 | 380-384 | SHOULD | Surveillance des sources et de l’horloge | **limité** | [security.md](../../../docs/security.md) · Télémétrie locale disponible. L’existence d’alertes opérateur n’est pas inférée. |
| [ntp-49](ntp.psv#L49) | 3.6 | 419-420 | MUST | Autorisation des serveurs utilisés | **limité** | [config.rs](../../../rtl/src/config.rs) · Les adresses configurées sont connues. L’autorisation et les conditions du fournisseur restent à vérifier au déploiement. |
| [ntp-50](ntp.psv#L50) | 3.7 | 477-480 | RECOMMENDED | Date de publication de l’annonce de saut | **établi** | [README.md](../../../docs/reports/s01-calendar-20270101/README.md) · Annonce au dernier jour UTC du mois, selon calendrier et vote, sous les limites du balayage calendaire. |
| [ntp-51](ntp.psv#L51) | 3.7.1 | 527-528,531-534,537-539 | SHOULD NOT et MUST NOT | Lissage et correction conventionnelle simultanés | **hors rôle** | [README.md](../../../docs/reports/s01-calendar-20270101/README.md) · Le profil UTC n’utilise aucun lissage. Ne pas configurer un fournisseur qui l’applique. |
| [ntp-52](ntp.psv#L52) | 3.7.1 | 545-549 | MUST NOT | Mélange de politiques de temps | **limité** | [config.rs](../../../rtl/src/config.rs) · Configurer uniquement des sources UTC de même politique. Les adresses seules ne prouvent pas la pratique des fournisseurs. |
| [ntp-53](ntp.psv#L53) | 4.1 | 579-580,594-596 | MUST | Accord et protection des clés en exploitation | **limité** | [security.md](../../../docs/security.md) · Données synthétiques uniquement pour la qualification. Les conditions de gestion en production sont indépendantes de la preuve de format. |
| [ntp-54](ntp.psv#L54) | 4.1 | 580-583,591-592 | RECOMMENDED et SHOULD | Clés par association, renouvellement et choix du MAC | **limité** | [security.md](../../../docs/security.md) · La v1 implémente AES-CMAC. La gestion par association et la rotation nécessitent des procédures de déploiement. |
| [ntp-55](ntp.psv#L55) | 4.2 | 609 | SHOULD NOT | Autokey | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-8633) · Ce mode n’est pas implémenté. |
| [ntp-56](ntp.psv#L56) | 5.1 | 659-663,665-671,679-691 | SHOULD | Portée du service et filtrage extérieur | **limité** | [security.md](../../../docs/security.md) · Le secondaire sert l’heure et ne propose aucun protocole de contrôle. La règle du client terminal est hors rôle. Les restrictions d’accès de l’exploitant restent à documenter. |
| [ntp-57](ntp.psv#L57) | 5.2 | 698-702,735-737,749-754,756-764 | SHOULD et SHOULD NOT | Seuil PANIC et démarrage à froid | **limité** | [README.md](../../../docs/reports/r02-20270101/cold/README.md) · Sur le profil France, la première correction respecte la date de génération, y compris au passage d’ère. Pas de RefID INIT. Le plancher est propre à l’acquisition. Après celle-ci, la règle de saut D1 et la reprise D3 subsistent. La supervision reste à vérifier sur site. |
| [ntp-58](ntp.psv#L58) | 5.3 | 768-769 | SHOULD | Supervision | **limité** | [security.md](../../../docs/security.md) · La télémétrie ne démontre aucune supervision extérieure. |
| [ntp-59](ntp.psv#L59) | 5.4 | 796-798 | RECOMMENDED | Prise en charge des KoD | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Client avec gestion des trois codes actifs et codes passifs. |
| [ntp-60](ntp.psv#L60) | 5.4 | 801-803 | MUST | Valider l’origine avant action | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Sonde, port, origine et confirmation concordants avant la décision. Dans le profil signé, signature préalable. |
| [ntp-61](ntp.psv#L61) | 5.4 | 801-811 | MUST NOT | Limite du recul RATE | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · L’exposant est calculé localement avec limite à 10. Le Poll reçu n’est pas copié. |
| [ntp-62](ntp.psv#L62) | 5.5 et 5.6 | 848,864-868 | SHOULD | Diffusion et symétrique | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Quatre associations client unicast, sans pair symétrique. |
| [ntp-63](ntp.psv#L63) | 6.1 | 891-892 | SHOULD | Mise à jour de la liste des amonts | **limité** | [security.md](../../../docs/security.md) · Les adresses sont configurables à la reconstruction de l’image. Le changement en exploitation demande une nouvelle image et une interruption. |
| [ntp-64](ntp.psv#L64) | 6.2 | 912-913 | MUST | Autorisation des serveurs préconfigurés lors de la distribution | **limité** | [config.rs](../../../rtl/src/config.rs) · Réexaminer les destinations avant toute distribution. Le banc local ne sollicite aucun amont. |
| [ntp-65](ntp.psv#L65) | 7 | 967-980 | RECOMMENDED | Exploitation anycast | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Service unicast fixe. |

## RFC 9109

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc9109.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-9109)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-66](ntp.psv#L66) | 4 | 228-229 | SHOULD | Port des modes diffusion ou symétrique | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune association de ces modes. |
| [ntp-67](ntp.psv#L67) | 4 | 230-232 | SHOULD | Mode 3, port source variable | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · BoardFrance choisit une valeur dynamique par association. Le port 123 fixe reste configurable dans d’autres profils. |
| [ntp-68](ntp.psv#L68) | 4 | 233-235 | SHOULD NOT | Séparer les ports des associations | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Les deux bits faibles codent l’emplacement. Les sondes concurrentes ne partagent pas de port dynamique. |
| [ntp-69](ntp.psv#L69) | 4 | 237-244,253-255 | SHOULD | Fermer un port choisi par requête | **hors rôle** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Le port reste stable pendant l’association. Une réactivation entraîne un nouveau tirage. |

## RFC 9748

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc9748.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-9748)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-70](ntp.psv#L70) | 4.1 | 222-228 | DESCRIPTION | RefID primaire expérimental | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-9748) · Le préfixe X n’est pas interprété comme un code expérimental pour une référence secondaire qui représente une adresse. |
| [ntp-71](ntp.psv#L71) | 4.2 | 242-247 | DESCRIPTION | KoD expérimental | **établi** | [README.md](../../../docs/reports/r02-20270101/kod/README.md) · Le client ignore X et garde la sonde ouverte. L’enregistrement de codes relève de l’IANA. |

## RFC 9769

[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc9769.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-9769)

| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |
|---|---|---|---|---|---|---|
| [ntp-72](ntp.psv#L72) | 2 | 202-204 | SHOULD | Supprimer les anciennes paires | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · Deux voies par case. Le contrôle de fraîcheur limite à moins de 2 048 s et le remplacement évince les anciennes paires. |
| [ntp-73](ntp.psv#L73) | 2 | 206-208 | SHOULD NOT | Séparer les clients par port | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-9769) · L’adresse et la famille sont vérifiées. Un changement de port conserve la paire dans les essais. |
| [ntp-74](ntp.psv#L74) | 2 | 213-215 | MUST NOT | Serveur, égalité T2 et T3 dans un paquet | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · Induction sur l’émission, y compris RATE et passage de l’ère. |
| [ntp-75](ntp.psv#L75) | 2 | 213-215 | MUST NOT | Client entrelacé, égalité des dates dans la demande | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Le jeton est non nul et corrigé en cas de collision avec la date de réception. La première demande utilise zéro en réception. |
| [ntp-76](ntp.psv#L76) | 2 | 226-230 | SHOULD | E2, dates de réponse déjà sauvegardées | **écart** | [README.md](../../../docs/reports/r02-20270101/entrelacement/repeat/README.md) · E2 clos pour la v1 avec écart accepté. Maintien des dates mesurées, de la barrière et du repli classique en alarme. Références antérieures protégées sous les hypothèses du profil France. 48 scénarios serveur et 72 client. |
| [ntp-77](ntp.psv#L77) | 2 | 232-240 | MUST NOT | E1, dates distinctes de la demande et origine reconnue | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · La décision recoupe les deux voies, la famille, l’adresse, la fraîcheur, le T2 et le T3 présent. |
| [ntp-78](ntp.psv#L78) | 2 | 242-244 | MUST | E1, rattacher T3 à la publication de la réponse antérieure | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · Quatre amonts et horloges continues de S01, avec purge commune au reset. Induction sur la paire et bornes de retour lors du saut initial et de la seconde intercalaire. |
| [ntp-79](ntp.psv#L79) | 2 | 242-244 | MUST | E1, identité de la confirmation après interruption ou changements rapprochés | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/active/README.md) · France v1, même demi-ère, reset commun, RX sans perte et fronts TX espacés d’au moins 40 ns. Marge de 90 991 transitions. La réacquisition exige un T1 de la nouvelle époque. Hors reprise forcée. |
| [ntp-80](ntp.psv#L80) | 2 | 246-247 | MUST NOT | E1, nouvelle consommation d’un T2 | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · Identité quelconque sur les deux voies entre resets. Unicité d’insertion prouvée dans une demi-ère commune. |
| [ntp-81](ntp.psv#L81) | 2 | 250-251 | MUST NOT et MUST | Repli si les gardes ne sont pas toutes satisfaites | **établi** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · Origine classique, choix du T3 et cas RATE contrôlés. Le repli ne consomme aucune paire. |
| [ntp-82](ntp.psv#L82) | 2 | 252-254 | SHOULD | Sauvegarder la nouvelle paire | **limité** | [README.md](../../../docs/reports/r02-20270101/entrelacement/README.md) · L’alarme, le recul de l’heure, une ambiguïté ou une absence de confirmation peuvent imposer un nouvel échange classique. |
| [ntp-83](ntp.psv#L83) | 2 | 270-273 | SHOULD | Client, limiter les tentatives après perte | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-9769) · Retour au mode de base après deux échecs dans la configuration entrelacée. |
| [ntp-84](ntp.psv#L84) | 2 | 303-321 | SHOULD NOT | Client, conserver l’historique en cas de réponse invalide | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-9769) · Le scénario d’origine erronée laisse ensuite réussir l’échange valable. Le délai normal de perte reste actif. |
| [ntp-85](ntp.psv#L85) | 2 | 326-338 | RECOMMENDED | Mesure avec l’échange précédent et le nouveau T3 | **établi** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · En mode entrelacé, le client sélectionne les anciens T1, T2 et T4 avec le T3 reçu. Le scénario R01 contrôle la mesure et le retour classique. Le choix de chaque opérande est vérifié par lecture de la logique. |
| [ntp-86](ntp.psv#L86) | 2 | 352-355 | SHOULD | Limiter les mesures classiques abandonnées | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-9769) · Retour classique accepté sur une demande entrelacée. |
| [ntp-87](ntp.psv#L87) | 3 | 390,408 | SHOULD et MUST NOT | Mode symétrique | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune association symétrique. |
| [ntp-88](ntp.psv#L88) | 4 | 496-506 | MUST et SHOULD | Mode diffusion | **hors rôle** | [config.rs](../../../rtl/src/config.rs) · Aucune association de diffusion. |
| [ntp-89](ntp.psv#L89) | 6 | 574-576 | SHOULD NOT | Réutilisation du champ de réception chez d’autres pairs | **limité** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Historique conservé par association. La portée de l’essai se limite aux échanges unicast étudiés. |
| [ntp-90](ntp.psv#L90) | 6 | 579-582 | SHOULD | Variation des deux dates en mode entrelacé | **limité** | [ntp_client32.rs](../../../rtl/src/ntp_client32.rs) · Jetons utilisés par le client entrelacé. La suite d’essais ne qualifie pas la distribution des 64 bits. |
| [ntp-91](ntp.psv#L91) | 6 | 593-594 | MUST NOT | Client, dépendance à une réponse entrelacée | **établi** | [matrix.md](../../../docs/reports/rfc-20261230/matrix.md#rfc-9769) · Retour classique possible, y compris après perte et éviction du contexte. |
