## `MiiTxG::run` dans [rtl/src/mii_tx.rs, L148–351](../../../../../rtl/src/mii_tx.rs#L148)

**Rôle.** Sérialiser une trame déjà construite, ajouter le préambule et le délimiteur de début de trame (SFD), puis imposer l’intervalle entre trames. Le SFD indique le passage du demi-octet `0xD` au port MII. L’issue de l’émission se détermine plus tard [L7–23](../../../../../rtl/src/mii_tx.rs#L7), [L320–334](../../../../../rtl/src/mii_tx.rs#L320).

---

### Entrées et hypothèses

- `frames: Rx<FrameByte, C>` est une file interne enregistrée. Le [contrat L13–29](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/stream.rs#L13) impose une fin `last`, un éventuel `err` uniquement sur cette fin, le bourrage et le FCS déjà présents. Le bloc ne recalcule pas le FCS et se fie à ces marqueurs [L169–188](../../../../../rtl/src/mii_tx.rs#L169).
- Le [profil scindé L910–918](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top.rs#L910) emploie [ClkTx, horloge du PHY à 25 MHz](../../../../../rtl/src/clocks.rs#L13), soit 40 ns par demi-octet. Au reset, l’état initial est `IDLE`, le compteur vaut 23 et les sorties sont à zéro [L119–132](../../../../../rtl/src/mii_tx.rs#L119).
- Le producteur doit fournir le prochain octet au cycle du demi-octet haut si la trame se poursuit. Le magasin libère les mots déjà publiés et l’[adaptateur L143–173](../../../../../rtl/src/stream32.rs#L143) peut charger le mot suivant pendant l’envoi du dernier octet courant. L’absence de l’octet requis est traitée explicitement [L167–188](../../../../../rtl/src/mii_tx.rs#L167).

---

### Sorties et effets

Les sorties enregistrées sont `txd: U<4>`, `tx_en`, `sfd` et `underrun` de type `Bit` pour les trois dernières [L148–151](../../../../../rtl/src/mii_tx.rs#L148), [L346–349](../../../../../rtl/src/mii_tx.rs#L346). La boucle ne renvoie aucune valeur de fin. Pour une trame normale de N octets FCS inclus, `tx_en` reste actif pendant `16 + 2N` cycles. Le SFD intervient 15 cycles après le premier demi-octet du préambule, soit 600 ns à 25 MHz [contrôle L106–114](../../../../../rtl/tests/mii_tx.rs#L106). Ce délai part du préambule, après les attentes du magasin et de l’adaptateur.

---

### Déroulement par bloc

| Bloc | Condition, effet et dépendance |
|---|---|
| Prise, [L154–188](../../../../../rtl/src/mii_tx.rs#L154) | Une consommation est autorisée en `IDLE` après le délai, en `HI` pour continuer avant la limite ou en `DRAIN` pour purger. Seul un octet présent valide `got`. Une file vide au repos laisse l’émetteur inactif. |
| Préambule et SFD, [L190–217](../../../../../rtl/src/mii_tx.rs#L190) | Le premier octet est conservé pendant les quinze demi-octets `0x5`. À `cnt = 15`, `pre_run` et `pre_sfd` sont vrais ensemble. La dernière écriture prépare `0xD` et `sfd = 1`. À `cnt = 16`, ils sont visibles ensemble et le premier demi-octet de données est préparé. [L276–286](../../../../../rtl/src/mii_tx.rs#L276) contrôle cette coïncidence et la largeur d’une période. |
| Données et fin, [L218–235](../../../../../rtl/src/mii_tx.rs#L218) | Le demi-octet bas précède le haut. En `HI`, un octet suivant accepté prend le relais au cycle suivant. La fin normale survient après le demi-octet haut du dernier octet. Avec `last & err`, elle survient dès le demi-octet bas, sans impulsion `underrun`. Les deux fins rechargent le compteur à 23. |
| Interruption, [L167–188](../../../../../rtl/src/mii_tx.rs#L167), [L236–243](../../../../../rtl/src/mii_tx.rs#L236) | En `HI` sans `last`, octet manquant et limite de 1 518 octets atteinte produisent tous deux `abort`. Au cycle suivant, `tx_en` tombe et `underrun` vaut 1. La purge consomme jusqu’à `last` pendant que le délai décroît. Le départ suivant exige à la fois la sortie de `DRAIN` et le délai écoulé. |
| Contrôles, [L244–344](../../../../../rtl/src/mii_tx.rs#L244) | Les registres d’observation suivent la trame précédente et le silence. Le délai minimal est de 24 cycles, soit 960 ns. Le témoin `start & seen` indique un nouveau départ après une trame, sans imposer que l’écart soit minimal. Le [test L138–154](../../../../../rtl/tests/mii_tx.rs#L138) vérifie séparément l’écart exact en présence d’une file alimentée. |

---

### Dépendances entre fonctions

- [ArtyTopG::run L838–854](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top.rs#L838) relie le cœur à cette unique consommation du canal TX et renvoie les deux impulsions au [chemin scindé L649–653](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L649). [TxNative32::run L251–255](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/native_transport32.rs#L251) relie le magasin et l’adaptateur. Le magasin annule un dernier mot en erreur avant publication [L289–312](../../../../../rtl/src/tx_words32.rs#L289) et émet `err = 0` [L548–557](../../../../../rtl/src/tx_words32.rs#L548). Le [cas isolé `err` L157–172](../../../../../rtl/tests/mii_tx.rs#L157) sollicite donc une branche distincte du chemin normal scindé.
- Le [magasin L565–571](../../../../../rtl/src/tx_words32.rs#L565) ne retient que le premier SFD d’une trame en attente de résolution. Une impulsion `underrun` pendant cette attente prime sur le succès. La confirmation dépend aussi du dernier mot libéré et du compteur de résolution. Voir la [fiche du magasin](tx-words.md).
- TxHDL, dépendance externe [épinglée par le projet](../../../../../tools/setup.sh#L5), fournit dans `lib/src/comp.rs` les opérations de réception [L704–765](https://github.com/filmil/hdl-txhdl/blob/cacb24130d7a4b81234ac415b96d7ce154675f0e/lib/src/comp.rs#L704). `head` renvoie une valeur par défaut si la file est vide, `peek` indique la présence et `recv_if` ne retire l’octet que si la condition est vraie et l’octet disponible. Les [registres L1272–1288](https://github.com/filmil/hdl-txhdl/blob/cacb24130d7a4b81234ac415b96d7ce154675f0e/lib/src/comp.rs#L1272) conservent leur valeur courante pendant l’étape. Dans [`with!` L1800–1810](https://github.com/filmil/hdl-txhdl/blob/cacb24130d7a4b81234ac415b96d7ce154675f0e/lib/macros/lib.rs#L1800), la dernière affectation active prévaut.

---

### Questions ouvertes

- Quelle borne couvre la sortie de `DRAIN` si le producteur cesse de présenter des octets avant le `last` attendu ? **nothing found** pour un délai autonome dans [L187–195](../../../../../rtl/src/mii_tx.rs#L187) et [L236–243](../../../../../rtl/src/mii_tx.rs#L236). Le [banc de sous-alimentation L175–196](../../../../../rtl/tests/mii_tx.rs#L175) fournit effectivement la fin retardée.
- Quelle preuve relie, pour toutes les phases du profil scindé, la libération du dernier mot et le dernier demi-octet aux broches avant la décision du magasin ? **nothing found** dans les [contrôles locaux L300–344](../../../../../rtl/src/mii_tx.rs#L300). Le [test de troncature L199–214](../../../../../rtl/tests/mii_tx.rs#L199) injecte 1 519 octets directement dans l’émetteur, au-delà de la taille contractuelle.
