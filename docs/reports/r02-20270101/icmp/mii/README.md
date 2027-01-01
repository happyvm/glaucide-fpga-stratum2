# R02 · Des broches MII aux notifications ICMP de NTP

Le 1er janvier 2027, les [deux Verilog finaux](tops.txt) passent le même [banc fonctionnel](verify.py). **Par profil, six erreurs ICMP donnent six notifications exactes et aucune émission en réaction.** Les sept requêtes NTP en clair, une avant la série puis une après chaque erreur, obtiennent toutes une réponse de strate 2. La seule autre émission est l’ARP de démarrage.

Le [banc IP](../../../network-20261230/ip/check.py) pilote les symboles MII du sommet complet, avec un verrouillage initial préchargé et sans remise à zéro entre trames. Le [moniteur passif](notice.sv) relève `errors4.notice` et `errors6.notice` à chaque front NET. Les messages citent un datagramme local sortant, soit une sonde depuis un port dynamique vers 123, soit une réponse depuis 123. Les citations sont synthétiques. Le banc vérifie l’identification du point de terminaison sans exiger la présence d’une transaction encore ouverte.

| Famille | Rôle client | Rôle serveur |
| --- | --- | --- |
| IPv4 | Réseau inaccessible, redirection vers un hôte | Hôte inaccessible |
| IPv6 | Adresse inaccessible | Absence de route, limite de sauts atteinte |

Les [résultats par trame](results.csv) couvrent les quatre tailles du dernier mot, avec 28 à 96 octets cités. Le banc contrôle les deux adresses, les deux ports, le type, le code, l’information auxiliaire et le compteur propre à la famille. Il vérifie l’unicité et l’ordre des impulsions. Il reconstruit toutes les trames MII, vérifie les FCS, le checksum UDP, l’origine NTP, le statut et les horodatages. La réponse précédente se termine avant l’erreur et aucune nouvelle émission ne commence avant la fin de la requête NTP suivante.

Le moniteur voit la notification 453 ou 473 ns après le premier symbole RX inactif. Les réponses suivantes prennent 10,086 µs en IPv4 et 11,806 µs en IPv6 entre délimiteurs SFD. Ces durées concernent la seule phase d’horloges simulée à 100/50/25 MHz, avec 410 symboles de pause entre trames. Elles ne constituent ni une borne sous charge ni une mesure physique.

## Rejeu hors ligne

Depuis la racine, désigner les deux fichiers `arty_top.v` par `COMPACT` et `SFD`, avec Icarus Verilog 13 et Python disponibles. Les deux profils utilisent directement les fichiers originaux. Le générateur SFD déclare désormais `debug_client_rejects` avant son premier raccordement. Le pilote reste compatible avec les éditions antérieures pour lesquelles Icarus exigeait ce déplacement dans une copie privée. Les empreintes portent sur les originaux. Le répertoire de travail contient des sources privées.

```bash
umask 077
d=docs/reports/r02-20270101/icmp/mii
w=$(mktemp -d out/r02-mii.XXXXXXXX)
TMPDIR="$PWD/$w" python3 -B "$d/verify.py" "$COMPACT" "$SFD" "$w/run" >"$w/results.csv" 2>"$w/tops.txt"
diff -u "$d/results.csv" "$w/results.csv"
diff -u "$d/tops.txt" "$w/tops.txt"
```
