# E1 · Confirmation en vol au saut initial du servo

**1er janvier 2027, profils v1 compact et SFD à quatre amonts.** Le saut de mise à l’heure de NSET ne permet pas à une confirmation antérieure d’arriver après la première nouvelle sauvegarde de même T2. Sous les hypothèses [S01](../../s01-ntp-20270101/README.md#confirmation-gardes-et-interruptions), le retour dispose d’une marge d’au moins **426,34299 ms**, sans faire intervenir la garde des secondes intercalaires.

On considère le démarrage depuis les valeurs initiales du RTL, les quatre emplacements configurés et actifs, le serveur asservi et les horloges continues 100/50/25 MHz. Les transferts conservent leurs données et leur ordre. Le raisonnement porte sur le premier saut du servo, sans autre discontinuité jusqu’au retour considéré, sans arrêt ni remise à zéro. L’origine **N** est le premier front NET qui observe la nouvelle génération de l’horloge. [Client et serveur](../../../../rtl/src/top_split32.rs) lisent le même instantané NET.

## Dernière confirmation possible de l’ancienne génération

Le [serveur](../../../../rtl/src/ntp_server32.rs#L459) compare la génération du SFD RX à celle du domaine NET. À N, `clock_step` rend `stale` vrai. Si une ancienne requête entre plus tard, `wrong_epoch` reste vrai à sa prise. Une requête déjà en traitement garde aussi sa marque d’invalidation. [Le transfert de métadonnée de sortie](../../../../rtl/src/ntp_server32.rs#L707) exige `!stale`. Une demande plus ancienne peut donc avoir attendu longtemps entre son T2 et le serveur sans repousser le dernier départ à considérer. Soit la réponse ancienne a déjà franchi ce transfert avant N, soit elle ne peut plus être publiée. Un abandon en aval ne crée pas de confirmation exploitable.

Pour toute réponse ancienne effectivement confirmée, la métadonnée d’entrée du serveur est nécessairement écrite avant ce transfert de sortie. Le plafond [S01 depuis son écriture](../../s01-ntp-20270101/README.md) couvre donc le temps restant après N. Même en imputant tout le budget à cet intervalle, le retour arrive avant **N + 57,78883 ms + 0,00099 ms = N + 57,78982 ms**. Le calcul n’attribue aucune borne supplémentaire au traitement avant métadonnée.

## Première sauvegarde possible après le saut

1. **Aucun verrouillage antérieur à propager.** Le [servo](../../../../rtl/src/servo.rs#L630) commande ce saut uniquement en NSET, avant tout traitement `proc`. Le passage interne à FREQ met aussi [`step_wait` et `need_correction`](../../../../rtl/src/servo.rs#L975) à un. Le servo reste désynchronisé jusqu’à un traitement accepté sur une nouvelle génération. L’induction ci-dessous vérifie ces points. Il n’existe donc aucune impulsion de synchronisation vraie à laisser passer pendant le saut initial. Les [trois étages de statut](../../../../rtl/src/sync_state.rs#L414) exigent le verrouillage. Le [transport](../../../../rtl/src/split_clock.rs#L292) associe au statut une époque retardée de trois fronts et [masque](../../../../rtl/src/split_clock.rs#L359) les valeurs étrangères. Il ne peut pas anticiper cette première correction. La [sauvegarde](../../../../rtl/src/ntp_server32.rs#L678) exige `clock_ok` en plus des autres conditions de [`save_ctx`](../../../../rtl/src/ntp_server32.rs#L755). Sur ces deux profils, `FREE_RUNNING` est faux.
2. **Il faut de nouvelles sondes.** Le [client](../../../../rtl/src/ntp_client32.rs#L1065) étiquette chaque mesure avec la génération de sa requête. [Seule une nouvelle commande UDP](../../../../rtl/src/ntp_client32.rs#L1609) écrit cette étiquette, initialisée à zéro. Les mesures en file gardent l’ancienne. La [reprise de chaque emplacement](../../../../rtl/src/ntp_client32.rs#L817) prime sur un verdict de consultation déjà calculé. Les [propriétés client](../discipline/client.svh) excluent une nouvelle commande tant que la reprise est due. Elles vérifient l’effacement des attentes et de l’ancre T1. [La reprise recharge la date](../discipline/admin.svh) depuis le même compteur NET.
3. **Il faut trois emplacements distincts.** Le premier nouvel échantillon [invalide les lignes du filtre](../discipline/filter.svh). Pour un autre emplacement, la première perte seule repart avec [une portée nulle](../../../../rtl/src/clock_filter.rs#L633), qui [interdit la validité](../../../../rtl/src/clock_filter.rs#L761). La [sélection](../discipline/selection.svh) efface `ever` et les anciennes présences au changement. Le [contrôle de majorité initiale](../../../../rtl/src/selection.rs#L752) compte les lignes admissibles et concordantes avant regroupement. Avec `n_en = 4`, le seuil vaut trois. Répéter une mesure d’un même emplacement ne crée aucune ligne supplémentaire. Les trois emplacements nécessaires comprennent donc **le 2 ou le 3**, en numérotation depuis zéro.
4. **Leur attente suffit.** Le [compteur](../../../../rtl/src/ntp_client32.rs#L618) avance à 64 ticks par seconde NTP. Pour les emplacements 2 et 3, le [décalage](../../../../rtl/src/ntp_client32.rs#L777) vaut au moins 32 ou 48 ticks, même si `f_sent` est nul. Un compteur de rafale non nul exige au moins 128 ticks. L’induction client porte sur un choix arbitraire entre ces deux emplacements. Après `w_rebase` et tant que moins de 32 ticks se sont écoulés, aucune consultation encore en vol, aucune décision anticipée du séquenceur et aucune commande UDP ne peuvent servir cet emplacement. Une réécriture de sa date reprend le compteur courant. Elle ne raccourcit donc pas l’attente dans l’intervalle monotone étudié.

## Calcul et limites

Deux lectures tronquées séparées de 32 ticks exigent une progression réelle strictement supérieure à 31 ticks. Une unité du compteur vaut 2⁵⁸ unités de l’accumulateur. L’[incrément maximal](../../../../rtl/src/clock.rs#L111) vaut 184 559 674 457 par cycle SYS. Le minimum entier vaut donc 48 413 294 cycles SYS, soit 484 132 940 ns. On retranche par prudence les [130 ns de traversée vers NET](../../s01-calendar-20270101/README.md) au premier instantané. Le passage par zéro du compteur 32 bits conserve la différence modulaire dans cette fenêtre.

| Depuis N | Valeur |
| --- | ---: |
| Retour antérieur au plus tard | 57,78982 ms |
| Première nouvelle sauvegarde au plus tôt | 484,13281 ms |
| Marge minimale | **426,34299 ms** |

La composition utilise les preuves locales, la lecture du câblage et les bornes S01. Elle ne constitue pas une induction unique sur le sommet entier. Les deux objectifs de couverture du servo utilisent des entrées locales libres. Ils montrent que les états sont atteignables dans le module, sans simuler les durées du réseau. Les [témoins client de D2](../discipline/README.md) exercent la reprise des quatre emplacements.

La [composition complémentaire](delayed/order.md) précise les cas d’arrêt de TX et le reset commun de l’Arty. Le calcul en temps continu ci-dessus ne se transpose pas directement à un autre nombre d’amonts, à un verrouillage artificiellement préchargé, à un saut externe en service ou à deux commandes rapprochées. Le [cas LI](../../s01-calendar-20270101/README.md) relève d’une garde distincte. La [preuve en fronts actifs](active/README.md) et le [chaînage des époques](epochs/README.md) traitent les interruptions successives et les commandes réalisables du top. La répétition de dates entre réponses E2 reste indépendante de la provenance de la confirmation E1.

## Rejeu des vérifications locales

Les deux Verilog v1 ont donné **20 assertions par induction**, deux témoins servo aux pas 2 et 3, et le rejet d’une mutation qui supprime le maintien de la désynchronisation. Les 8 assertions servo portent sur le même module dans les deux profils. Les 6 assertions client sont rejouées par profil. Les empreintes SHA256 des deux entrées sont `cb92f805aa6bf7275c86706ea09f21483bd2172a7882461b271d66a35eda9884` et `8b0799c8565bb0ba9759f9775bf124e1bc81fbe66fd41480309bcff978c84b54`.

Depuis la racine, avec les outils S01 disponibles et les deux fichiers privés `arty_top.v` désignés par `COMPACT` et `SFD`.

```bash
umask 077
w=$(mktemp -d out/e1-acquisition.XXXXXXXX)
TMPDIR="$PWD/$w" python3 -B - "$COMPACT" "$SFD" "$w" <<'PY'
import runpy, sys
from pathlib import Path
src, sfd, work = map(Path, sys.argv[1:])
h = runpy.run_path("docs/reports/s01-calendar-20270101/prove.py")
inc = (1<<64)//100000000 + (1<<64)//200000000000
ticks = (31*(1<<58) + inc)//inc
assert (ticks-1)*inc <= 31*(1<<58) < ticks*inc
print(ticks*10-130, ticks*10-130-57789820)
for profile in (src,sfd):
    top=profile.read_text()
    h["wiring"](top)
    assert 'assign selection_tie6 = 3\'b100;' in top
    assert '.n_en(selection_tie6)' in top
    assert all(f'assign up{i}_en = 1;' in top for i in range(4))
    assert "assign clock_ok = (sync | 1'h0);" in top
    assert "assign out_sy = (current & sy);" in top
name = "arty_top_core_sync_engine_servo"
a,b = [h["unit"](p.read_text(),name) for p in (src,sfd)]
assert a==b
spec = """
reg seen_proc=0, seen_jump=0;
always @(posedge clk_sync)
  if (rst_sync) begin seen_proc<=0; seen_jump<=0; end
  else begin
    seen_proc<=seen_proc || proc;
    seen_jump<=seen_jump || do_step;
    assert((st!=0)==(seen_proc || seen_jump));
    assert(st!=0 || !small_spike);
    assert(!step_en || (seen_jump && !seen_proc && step_wait));
    assert(!seen_jump || seen_proc || need_correction);
    assert(seen_proc || !synced);
    assert(!do_step || (!seen_proc && !seen_jump && !synced));
    assert(!proc || (ev && sel_data[492] && sel_data[508:493]==time_rw[15:0]));
    assert(!proc || !step_wait || time_rw[15:0]!=step_epoch);
    cover(step_en);
    cover(seen_jump && seen_proc && synced);
  end
endmodule
"""
h["check"](work,"acq","`undef FORMAL\n"+a.removesuffix("endmodule")+spec,
           name,3,(2,6),(" & (~hold)) & (~panic_hold)"," & 1'b1) & (~panic_hold)",6))
name = "arty_top_core_client"
spec = """
(* anyconst *) reg which;
wire [1:0] slot = {1'b1,which};
wire here = ix==slot;
reg locked=0;
wire [31:0] elapsed = now_t - m_tm[slot][95:64];
always @(posedge clk_net)
  if (rst_net) locked<=0;
  else begin
    locked<=(here && w_rebase) || (locked && elapsed<32);
    if (locked) begin
      assert(!(awaiting_tx[slot] || tx_anchor[slot]));
      assert(!m_fl[slot][1:0]);
      if (here) begin
        assert(!(is_lkp || is_lwt || is_req || is_pay || is_sign));
        assert(!scan_decide || !scan_action[4:3]);
        assert(!(send_q4 || send_q6));
        assert(!tm_we || tm_wd[95:64]==now_t);
      end
    end
  end
endmodule
"""
for label,profile in (("compact",src),("sfd",sfd)):
    a = h["unit"](profile.read_text(),name)
    h["check"](work,label,"`undef FORMAL\n"+a.removesuffix("endmodule")+spec,
               name,3,None,None)
PY
```
