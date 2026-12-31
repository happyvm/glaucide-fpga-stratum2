module arty_top_core_sync_engine_selection(
  input rst_sync,
  input clk_sync,
  input rst,
  input [452:0] stats_data, input stats_valid, output stats_ready,
  input [63:0] now,
  input [2:0] n_en,
  input [127:0] peer_ids,
  output [508:0] selected_data, output selected_valid, input selected_ready
);
  reg [15:0] epoch = 16'h0;
  reg [4:0] st = 5'h0;
  reg [63:0] now_r = 64'h0;
  reg ok0 = 1'h0;
  reg ok1 = 1'h0;
  reg ok2 = 1'h0;
  reg ok3 = 1'h0;
  reg [63:0] off0 = 64'h0;
  reg [63:0] off1 = 64'h0;
  reg [63:0] off2 = 64'h0;
  reg [63:0] off3 = 64'h0;
  (* ram_style = "distributed" *)
  reg [63:0] dly [0:3];
  integer dly_i;
  initial for (dly_i = 0; dly_i < 4; dly_i = dly_i + 1) dly[dly_i] = 0;
  (* ram_style = "distributed" *)
  reg [63:0] dsp [0:3];
  integer dsp_i;
  initial for (dsp_i = 0; dsp_i < 4; dsp_i = dsp_i + 1) dsp[dsp_i] = 0;
  reg [63:0] jit0 = 64'h0;
  reg [63:0] jit1 = 64'h0;
  reg [63:0] jit2 = 64'h0;
  reg [63:0] jit3 = 64'h0;
  (* ram_style = "distributed" *)
  reg [63:0] t4 [0:3];
  integer t4_i;
  initial for (t4_i = 0; t4_i < 4; t4_i = t4_i + 1) t4[t4_i] = 0;
  reg [7:0] str0 = 8'h0;
  reg [7:0] str1 = 8'h0;
  reg [7:0] str2 = 8'h0;
  reg [7:0] str3 = 8'h0;
  reg [1:0] lp0 = 2'h0;
  reg [1:0] lp1 = 2'h0;
  reg [1:0] lp2 = 2'h0;
  reg [1:0] lp3 = 2'h0;
  (* ram_style = "distributed" *)
  reg [31:0] rid [0:3];
  integer rid_i;
  initial for (rid_i = 0; rid_i < 4; rid_i = rid_i + 1) rid[rid_i] = 0;
  (* ram_style = "distributed" *)
  reg [31:0] rdl [0:3];
  integer rdl_i;
  initial for (rdl_i = 0; rdl_i < 4; rdl_i = rdl_i + 1) rdl[rdl_i] = 0;
  (* ram_style = "distributed" *)
  reg [31:0] rds [0:3];
  integer rds_i;
  initial for (rds_i = 0; rds_i < 4; rds_i = rds_i + 1) rds[rds_i] = 0;
  reg [32:0] rd0 = 33'h0;
  reg [32:0] rd1 = 33'h0;
  reg [32:0] rd2 = 33'h0;
  reg [32:0] rd3 = 33'h0;
  reg el0 = 1'h0;
  reg el1 = 1'h0;
  reg el2 = 1'h0;
  reg el3 = 1'h0;
  reg [32:0] rdx = 33'h0;
  reg [32:0] rhalf0 = 33'h0;
  reg [32:0] rdisp0 = 33'h0;
  reg dependent = 1'h0;
  reg [32:0] rjit0 = 33'h0;
  reg [32:0] rhalf1 = 33'h0;
  reg [32:0] rsum1 = 33'h0;
  reg [66:0] m_rref0 = 67'h0;
  reg [66:0] m_rref1 = 67'h0;
  reg [66:0] m_rref2 = 67'h0;
  reg [1:0] ia = 2'h0;
  reg [1:0] ph = 2'h0;
  reg [3:0] ki = 4'h0;
  reg [3:0] ji = 4'h0;
  reg idone = 1'h0;
  reg e_v = 1'h0;
  reg [3:0] e_j = 4'h0;
  reg [3:0] e_k = 4'h0;
  reg [65:0] e_ej = 66'h0;
  reg [65:0] e_ek = 66'h0;
  reg c_v = 1'h0;
  reg [3:0] c_j = 4'h0;
  reg [3:0] c_k = 4'h0;
  reg c_lt = 1'h0;
  reg c_klt = 1'h0;
  reg c_keq = 1'h0;
  reg [3:0] rk = 4'h0;
  reg [2:0] a_lole = 3'h0;
  reg [2:0] a_hile = 3'h0;
  reg [2:0] a_hige = 3'h0;
  reg [2:0] a_loge = 3'h0;
  reg [2:0] a_mlt = 3'h0;
  reg [2:0] a_mgt = 3'h0;
  reg lv0 = 1'h0;
  reg [3:0] lk0 = 4'h0;
  reg [3:0] lr0 = 4'h0;
  reg [2:0] lf0 = 3'h0;
  reg lv1 = 1'h0;
  reg [3:0] lk1 = 4'h0;
  reg [3:0] lr1 = 4'h0;
  reg [2:0] lf1 = 3'h0;
  reg hv0 = 1'h0;
  reg [3:0] hk0 = 4'h0;
  reg [3:0] hr0 = 4'h0;
  reg [2:0] hf0 = 3'h0;
  reg hv1 = 1'h0;
  reg [3:0] hk1 = 4'h0;
  reg [3:0] hr1 = 4'h0;
  reg [2:0] hf1 = 3'h0;
  reg [3:0] mr0 = 4'h0;
  reg [3:0] mr1 = 4'h0;
  reg [3:0] mr2 = 4'h0;
  reg [3:0] mr3 = 4'h0;
  reg s0 = 1'h0;
  reg g0 = 1'h0;
  reg g1 = 1'h0;
  reg ever = 1'h0;
  reg sv0 = 1'h0;
  reg sv1 = 1'h0;
  reg sv2 = 1'h0;
  reg sv3 = 1'h0;
  reg [1:0] cp = 2'h0;
  reg [1:0] cq = 2'h0;
  reg [69:0] acc = 70'h0;
  reg [69:0] maxs = 70'h0;
  reg [1:0] qmax = 2'h0;
  reg [33:0] jmin = 34'h0;
  reg bv = 1'h0;
  reg [1:0] bi = 2'h0;
  reg [7:0] bs = 8'h0;
  reg [32:0] brd = 33'h0;
  reg [1:0] sp = 2'h0;
  reg [2:0] leap_insert_votes = 3'h0;
  reg [2:0] leap_delete_votes = 3'h0;
  reg [1:0] leap_vote = 2'h0;
  reg prev_v = 1'h0;
  reg [1:0] prev_p = 2'h0;
  reg cmb_neg = 1'h0;
  reg [1:0] ms = 2'h0;
  reg [23:0] w = 24'h0;
  reg [67:0] sq = 68'h0;
  reg [63:0] nn = 64'h0;
  reg [26:0] dd = 27'h0;
  reg [94:0] jj = 95'h0;
  reg [33:0] ma = 34'h0;
  reg [33:0] mb = 34'h0;
  reg [67:0] mp = 68'h0;
  reg [67:0] mq = 68'h0;
  reg [95:0] dx = 96'h0;
  reg [33:0] dr = 34'h0;
  reg [67:0] dq = 68'h0;
  reg [38:0] sr = 39'h0;
  reg [6:0] dc = 7'h0;
  reg ok = 1'h0;
  reg m_ne = 1'h0;
  reg [63:0] res_off = 64'h0;
  reg [34:0] res_jit = 35'h0;
  wire ph3;
  wire s_idle;
  wire s_dist;
  wire s_inter;
  wire s_fin0;
  wire s_fin1;
  wire s_clu;
  wire s_clu2;
  wire s_sys;
  wire s_sys2;
  wire s_cmbi;
  wire s_divw;
  wire s_cmbm;
  wire s_fphi;
  wire s_divn;
  wire s_divj;
  wire s_sqrt;
  wire s_out;
  wire s_fina;
  wire s_finb;
  wire pair;
  wire [3:0] je_i;
  wire [3:0] ke_i;
  wire [1:0] a;
  wire [1:0] b;
  wire [63:0] th_a;
  wire [63:0] th_b;
  wire [32:0] rd_a;
  wire [32:0] rd_b;
  wire [63:0] jit_a;
  wire [63:0] jit_b;
  wire take;
  wire advance;
  wire [1:0] pk;
  wire ps_ok;
  wire tk0;
  wire tk1;
  wire tk2;
  wire tk3;
  wire [1:0] meta_peer;
  wire [63:0] t4i;
  wire [63:0] age0;
  wire [63:0] agec;
  wire [33:0] age16;
  wire [31:0] rdl_w;
  wire [31:0] rds_w;
  wire [63:0] dly_w;
  wire [63:0] dsp_w;
  wire oki;
  wire [66:0] dsum;
  wire [66:0] half;
  wire [67:0] phi;
  wire [66:0] rdisp_n;
  wire [66:0] rjit_n;
  wire [32:0] half_small;
  wire [32:0] disp_small;
  wire [32:0] jit_small;
  wire [32:0] rsum_n;
  wire [32:0] rdx_n;
  wire [66:0] rdx_reference;
  wire [32:0] rd_sat;
  wire [7:0] str_i;
  wire [31:0] ref_id;
  wire follows_system;
  wire el_new;
  wire dist_w;
  wire d0;
  wire d1;
  wire d2;
  wire d3;
  wire dist_end;
  wire issue_i;
  wire ie;
  wire [1:0] ijt;
  wire [1:0] ikt;
  wire [65:0] ej;
  wire [65:0] ek;
  wire i_last;
  wire n_lt;
  wire n_klt;
  wire n_keq;
  wire [1:0] jp;
  wire [1:0] kp;
  wire [1:0] jt;
  wire [1:0] kt;
  wire el_j;
  wire el_k;
  wire [2:0] m;
  wire [2:0] thr1;
  wire jlo;
  wire jmid;
  wire jhi;
  wire le;
  wire ge;
  wire gt;
  wire [3:0] n_rk;
  wire [2:0] n_lole;
  wire [2:0] n_hile;
  wire [2:0] n_hige;
  wire [2:0] n_loge;
  wire [2:0] n_mlt;
  wire [2:0] n_mgt;
  wire [2:0] c_lo;
  wire [2:0] c_hi;
  wire jlast;
  wire acc_v;
  wire kend;
  wire inter_end;
  wire k_lo;
  wire k_mid;
  wire k_hi;
  wire ul0;
  wire ul1;
  wire uh0;
  wire uh1;
  wire um0;
  wire um1;
  wire um2;
  wire um3;
  wire [3:0] f0;
  wire [3:0] f1;
  wire ok_a0;
  wire ok_a1;
  wire success;
  wire [3:0] rlo;
  wire [3:0] rhi;
  wire nsv0;
  wire nsv1;
  wire nsv2;
  wire nsv3;
  wire all4;
  wire [2:0] maj;
  wire t00;
  wire t01;
  wire t02;
  wire t03;
  wire t10;
  wire t11;
  wire t12;
  wire t13;
  wire [2:0] n_t0;
  wire [2:0] n_t1;
  wire gate;
  wire fin_fail;
  wire fin_ok;
  wire [63:0] delta;
  wire dneg;
  wire [33:0] low;
  wire [33:0] dmag;
  wire clu_w;
  wire [69:0] acc_n;
  wire p_end;
  wire new_max;
  wire [33:0] jitp34;
  wire new_jmin;
  wire clu_end;
  wire [69:0] thr3;
  wire drop;
  wire dr0;
  wire dr1;
  wire dr2;
  wire dr3;
  wire clu2_end;
  wire sv_i;
  wire better;
  wire sys_end;
  wire [1:0] vote;
  wire vote_start;
  wire [2:0] insert_votes;
  wire [2:0] delete_votes;
  wire [2:0] leap_quorum;
  wire leap_insert;
  wire leap_delete;
  wire [1:0] agreed_leap;
  wire [7:0] str_o;
  wire sv_o;
  wire [34:0] brd3;
  wire keep;
  wire [1:0] sp_new;
  wire cmb_skip;
  wire cmb_go;
  wire cmb_w;
  wire cmb_sq;
  wire cmb_n;
  wire cmb_j1;
  wire cmb_j2;
  wire cmb_j;
  wire [63:0] mq64;
  wire [63:0] nn_n;
  wire [94:0] weighted_part;
  wire [94:0] jj_n;
  wire next_i;
  wire cmb_end;
  wire [33:0] jit_s34;
  wire [33:0] wz;
  wire [33:0] opa;
  wire [33:0] opb;
  wire [67:0] prod;
  wire mul_st;
  wire [33:0] dv;
  wire [34:0] t35;
  wire [38:0] rem2;
  wire [38:0] trial;
  wire [38:0] minuend;
  wire [38:0] subtrahend;
  wire [39:0] diff;
  wire fits;
  wire [38:0] remainder;
  wire [33:0] dr_n;
  wire [67:0] dq_n;
  wire dlast;
  wire in_div;
  wire divw_end;
  wire divn_end;
  wire divj_end;
  wire sqrt_end;
  wire nneg;
  wire [63:0] nabs;
  wire [63:0] c64;
  wire [63:0] off_res;
  wire [69:0] var_w;
  wire fphi_end;
  wire out_go;
  wire post;
  wire post2;
  wire [66:0] clip_x_i1;
  wire [63:0] elapsed_delta_i2;
  wire [65:0] half_sat_sum_i3;
  wire [65:0] half_sat_floor_i4;
  wire [66:0] clip_x_i5;
  wire [33:0] disp_sat_wide_i6;
  wire [33:0] jitter_sat_wide_i7;
  wire [33:0] add_sat_wide_i8;
  wire [33:0] add_sat_wide_i9;
  wire [51:0] add_phi_sat_phi_i10;
  wire [33:0] add_phi_sat_wide_i11;
  wire [63:0] peer_id_pair_i12;
  wire [63:0] sl0 = (agec >> 64'h10);
  wire [33:0] sl1 = ((ijt == 2'h0) ? (34'b0000000000000000000000000000000000 - {{1{1'b0}}, rd_a}) : ((ijt == 2'h2) ? {{1{1'b0}}, rd_a} : 34'h0));
  wire [33:0] sl2 = ((ikt == 2'h0) ? (34'b0000000000000000000000000000000000 - {{1{1'b0}}, rd_b}) : ((ikt == 2'h2) ? {{1{1'b0}}, rd_b} : 34'h0));
  wire [63:0] sl3 = (nabs >> 64'h22);
  wire [94:0] sl4 = (jj >> 95'h44);
  always @(posedge clk_sync) begin
    if (rst_sync) begin
      rdx <= 0;
      rhalf0 <= 0;
      rdisp0 <= 0;
      dependent <= 0;
      rjit0 <= 0;
      rhalf1 <= 0;
      rsum1 <= 0;
      m_rref0 <= 0;
      m_rref1 <= 0;
      m_rref2 <= 0;
      g0 <= 0;
      g1 <= 0;
      ma <= 0;
      mb <= 0;
      mp <= 0;
      mq <= 0;
      ph <= 0;
      st <= 0;
      now_r <= 0;
      ia <= 0;
      epoch <= 0;
      ever <= 0;
      prev_v <= 0;
      ok <= 0;
      ok0 <= 0;
      ok1 <= 0;
      ok2 <= 0;
      ok3 <= 0;
      off0 <= 0;
      jit0 <= 0;
      str0 <= 0;
      lp0 <= 0;
      off1 <= 0;
      jit1 <= 0;
      str1 <= 0;
      lp1 <= 0;
      off2 <= 0;
      jit2 <= 0;
      str2 <= 0;
      lp2 <= 0;
      off3 <= 0;
      jit3 <= 0;
      str3 <= 0;
      lp3 <= 0;
      rd0 <= 0;
      el0 <= 0;
      rd1 <= 0;
      el1 <= 0;
      rd2 <= 0;
      el2 <= 0;
      rd3 <= 0;
      el3 <= 0;
      ki <= 0;
      ji <= 0;
      rk <= 0;
      a_lole <= 0;
      a_hile <= 0;
      a_hige <= 0;
      a_loge <= 0;
      a_mlt <= 0;
      a_mgt <= 0;
      idone <= 0;
      lv0 <= 0;
      lv1 <= 0;
      hv0 <= 0;
      hv1 <= 0;
      e_v <= 0;
      e_j <= 0;
      e_k <= 0;
      e_ej <= 0;
      e_ek <= 0;
      c_v <= 0;
      c_j <= 0;
      c_k <= 0;
      c_lt <= 0;
      c_klt <= 0;
      c_keq <= 0;
      lk0 <= 0;
      lr0 <= 0;
      lf0 <= 0;
      lk1 <= 0;
      lr1 <= 0;
      lf1 <= 0;
      hk0 <= 0;
      hr0 <= 0;
      hf0 <= 0;
      hk1 <= 0;
      hr1 <= 0;
      hf1 <= 0;
      mr0 <= 0;
      mr1 <= 0;
      mr2 <= 0;
      mr3 <= 0;
      s0 <= 0;
      m_ne <= 0;
      sv0 <= 0;
      sv1 <= 0;
      sv2 <= 0;
      sv3 <= 0;
      cp <= 0;
      cq <= 0;
      acc <= 0;
      maxs <= 0;
      qmax <= 0;
      jmin <= 0;
      bv <= 0;
      bi <= 0;
      bs <= 0;
      brd <= 0;
      leap_insert_votes <= 0;
      leap_delete_votes <= 0;
      leap_vote <= 0;
      sp <= 0;
      prev_p <= 0;
      nn <= 0;
      dd <= 0;
      jj <= 0;
      cmb_neg <= 0;
      dr <= 0;
      dx <= 0;
      dq <= 0;
      dc <= 0;
      w <= 0;
      ms <= 0;
      sq <= 0;
      res_off <= 0;
      sr <= 0;
      res_jit <= 0;
    end else begin
  `ifdef FORMAL
      if (!rst_sync) assert ((rdx == (((m_rref2 >> 67'h21) != 67'h0) ? 33'b111111111111111111111111111111111 : m_rref2[32:0]))); // root-distance stages equal the independently delayed original expression
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~dist_w) | (~(dependent ^ follows_system)))); // dependency on the current peer is aligned with the candidate distance
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~dist_w) | (rdx == (((rdx_reference >> 67'h21) != 67'h0) ? 33'b111111111111111111111111111111111 : rdx_reference[32:0])))); // root-distance pipeline is exact at the unchanged phase3 use
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~dist_w) | (rd_sat == (((clip_x_i1 >> 67'h21) != 67'h0) ? 33'b111111111111111111111111111111111 : clip_x_i1[32:0])))); // root-distance output equals the original 67-bit calculation
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~cmb_n) | (~(cmb_neg ^ dneg)))); // the captured combine sign matches the stable peer offsets
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~ok0) | (((str0 >= 8'h1) & (str0 <= 8'hf)) & (!(lp0 == 2'h3))))); // a usable peer 0 has stratum 1..=15 and leap != 3
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~ok1) | (((str1 >= 8'h1) & (str1 <= 8'hf)) & (!(lp1 == 2'h3))))); // a usable peer 1 has stratum 1..=15 and leap != 3
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~ok2) | (((str2 >= 8'h1) & (str2 <= 8'hf)) & (!(lp2 == 2'h3))))); // a usable peer 2 has stratum 1..=15 and leap != 3
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~ok3) | (((str3 >= 8'h1) & (str3 <= 8'hf)) & (!(lp3 == 2'h3))))); // a usable peer 3 has stratum 1..=15 and leap != 3
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(el0 & (~s_dist))) | (ok0 & (rd0 < 33'h180000000)))); // an eligible peer 0 is usable with root distance < MAXDIST
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(el1 & (~s_dist))) | (ok1 & (rd1 < 33'h180000000)))); // an eligible peer 1 is usable with root distance < MAXDIST
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(el2 & (~s_dist))) | (ok2 & (rd2 < 33'h180000000)))); // an eligible peer 2 is usable with root distance < MAXDIST
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(el3 & (~s_dist))) | (ok3 & (rd3 < 33'h180000000)))); // an eligible peer 3 is usable with root distance < MAXDIST
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(post & (~s_out))) | ok)); // after a successful decision the selection is valid until OUT
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post & ok) & sv0)) | el0)); // a survivor 0 is eligible
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post & ok) & sv1)) | el1)); // a survivor 1 is eligible
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post & ok) & sv2)) | el2)); // a survivor 2 is eligible
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post & ok) & sv3)) | el3)); // a survivor 3 is eligible
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~ok) | ever)); // a valid selection implies ever
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~epoch[15]) | (~((((ok0 | ok1) | ok2) | ok3) | ok)))); // an exhausted generation cannot yield a usable peer or selection
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(s_clu | s_clu2)) | (((sv0 & sv1) & sv2) & sv3))); // clustering runs only when the four peers are survivors
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(s_clu | s_clu2)) | (ia == 2'h0))); // the peer index starts at 0 for the system-peer search (reset by the decision)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert ((~((s_clu | s_clu2) & bv))); // no best peer yet while clustering (bv cleared by the decision)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert ((~((s_sys & (ia == 2'h0)) & bv))); // the search starts without a best peer
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((s_sys | s_sys2) & bv)) | ((bi == 2'h0) ? sv0 : ((bi == 2'h1) ? sv1 : ((bi == 2'h2) ? sv2 : sv3))))); // the best peer found so far is a survivor
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(s_sys2 & sv0)) | bv)); // all survivors scanned: bv set (0)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(s_sys2 & sv1)) | bv)); // all survivors scanned: bv set (1)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(s_sys2 & sv2)) | bv)); // all survivors scanned: bv set (2)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~(s_sys2 & sv3)) | bv)); // all survivors scanned: bv set (3)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((s_sys & (ia > 2'h0)) & sv0)) | bv)); // survivor 0 scanned: bv set
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((s_sys & (ia > 2'h1)) & sv1)) | bv)); // survivor 1 scanned: bv set
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((s_sys & (ia > 2'h2)) & sv2)) | bv)); // survivor 2 scanned: bv set
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post & ok) & m_ne)) | (((sv0 | sv1) | sv2) | sv3))); // a valid selection that started with a survivor still has one (clustering drops at most one of four)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post2 & ok) & m_ne)) | ((sp == 2'h0) ? sv0 : ((sp == 2'h1) ? sv1 : ((sp == 2'h2) ? sv2 : sv3))))); // the system peer is a survivor (given that the intersection left one)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((post2 & ok) & m_ne)) | ((sp == 2'h0) ? el0 : ((sp == 2'h1) ? el1 : ((sp == 2'h2) ? el2 : el3))))); // the system peer is eligible (given that the intersection left a survivor)
  `endif
  `ifdef FORMAL
      if (!rst_sync) assert (((~((out_go & ok) & m_ne)) | (((sp == 2'h0) ? rd0 : ((sp == 2'h1) ? rd1 : ((sp == 2'h2) ? rd2 : rd3))) < 33'h180000000))); // valid: root_dist < MAXDIST (given a survivor)
  `endif
  `ifdef FORMAL
      if (!rst_sync) cover ((out_go & ok)); // a valid selection is output
  `endif
  `ifdef FORMAL
      if (!rst_sync) cover ((out_go & (~ok))); // no selection is output
  `endif
      rdx <= rdx_n;
      rhalf0 <= half_small;
      rdisp0 <= disp_small;
      dependent <= follows_system;
      rjit0 <= jit_small;
      rhalf1 <= rhalf0;
      rsum1 <= rsum_n;
      m_rref0 <= rdx_reference;
      m_rref1 <= m_rref0;
      m_rref2 <= m_rref1;
      g0 <= (n_t0 >= maj);
      g1 <= (n_t1 >= maj);
      ma <= opa;
      mb <= opb;
      mp <= prod;
      mq <= mp;
      if (mul_st) begin
        ph <= (ph + 2'h1);
      end
      if (take) begin
        st <= 5'b00001;
        now_r <= now;
        ia <= 2'b00;
        ph <= 2'b00;
        epoch <= stats_data[452:437];
      end
      if (advance) begin
        ever <= 1'b0;
        prev_v <= 1'b0;
        ok <= 1'b0;
      end
      if (take) begin
        dly[pk] <= stats_data[369:306];
      end
      if (take) begin
        dsp[pk] <= stats_data[305:242];
      end
      if (take) begin
        t4[pk] <= stats_data[63:0];
      end
      if (take) begin
        rid[pk] <= stats_data[159:128];
      end
      if (take) begin
        rdl[pk] <= stats_data[127:96];
      end
      if (take) begin
        rds[pk] <= stats_data[95:64];
      end
      if ((tk0 | advance)) begin
        ok0 <= (tk0 & ps_ok);
      end
      if ((tk1 | advance)) begin
        ok1 <= (tk1 & ps_ok);
      end
      if ((tk2 | advance)) begin
        ok2 <= (tk2 & ps_ok);
      end
      if ((tk3 | advance)) begin
        ok3 <= (tk3 & ps_ok);
      end
      if (tk0) begin
        off0 <= stats_data[433:370];
        jit0 <= stats_data[241:178];
        str0 <= stats_data[169:162];
        lp0 <= stats_data[161:160];
      end
      if (tk1) begin
        off1 <= stats_data[433:370];
        jit1 <= stats_data[241:178];
        str1 <= stats_data[169:162];
        lp1 <= stats_data[161:160];
      end
      if (tk2) begin
        off2 <= stats_data[433:370];
        jit2 <= stats_data[241:178];
        str2 <= stats_data[169:162];
        lp2 <= stats_data[161:160];
      end
      if (tk3) begin
        off3 <= stats_data[433:370];
        jit3 <= stats_data[241:178];
        str3 <= stats_data[169:162];
        lp3 <= stats_data[161:160];
      end
      if (d0) begin
        rd0 <= rd_sat;
        el0 <= el_new;
      end
      if (d1) begin
        rd1 <= rd_sat;
        el1 <= el_new;
      end
      if (d2) begin
        rd2 <= rd_sat;
        el2 <= el_new;
      end
      if (d3) begin
        rd3 <= rd_sat;
        el3 <= el_new;
      end
      if (dist_w) begin
        ia <= (ia + 2'h1);
      end
      if (dist_end) begin
        st <= 5'b00010;
        ki <= 4'b0000;
        ji <= 4'b0000;
        rk <= 4'b0000;
        a_lole <= 3'b000;
        a_hile <= 3'b000;
        a_hige <= 3'b000;
        a_loge <= 3'b000;
        a_mlt <= 3'b000;
        a_mgt <= 3'b000;
        idone <= 1'b0;
        lv0 <= 1'b0;
        lv1 <= 1'b0;
        hv0 <= 1'b0;
        hv1 <= 1'b0;
      end
      e_v <= ie;
      e_j <= je_i;
      e_k <= ke_i;
      e_ej <= ej;
      e_ek <= ek;
      c_v <= e_v;
      c_j <= e_j;
      c_k <= e_k;
      c_lt <= n_lt;
      c_klt <= n_klt;
      c_keq <= n_keq;
      if (issue_i) begin
        ji <= (ji + 4'h1);
      end
      if ((issue_i & i_last)) begin
        ji <= 4'b0000;
        ki <= (ki + 4'h1);
      end
      if (((issue_i & i_last) & (ki == 4'hb))) begin
        idone <= 1'b1;
      end
      if (acc_v) begin
        rk <= n_rk;
        a_lole <= n_lole;
        a_hile <= n_hile;
        a_hige <= n_hige;
        a_loge <= n_loge;
        a_mlt <= n_mlt;
        a_mgt <= n_mgt;
      end
      if (kend) begin
        rk <= 4'b0000;
        a_lole <= 3'b000;
        a_hile <= 3'b000;
        a_hige <= 3'b000;
        a_loge <= 3'b000;
        a_mlt <= 3'b000;
        a_mgt <= 3'b000;
      end
      if (ul0) begin
        lv0 <= 1'b1;
        lk0 <= c_k;
        lr0 <= n_rk;
        lf0 <= n_mlt;
      end
      if (ul1) begin
        lv1 <= 1'b1;
        lk1 <= c_k;
        lr1 <= n_rk;
        lf1 <= n_mlt;
      end
      if (uh0) begin
        hv0 <= 1'b1;
        hk0 <= c_k;
        hr0 <= n_rk;
        hf0 <= n_mgt;
      end
      if (uh1) begin
        hv1 <= 1'b1;
        hk1 <= c_k;
        hr1 <= n_rk;
        hf1 <= n_mgt;
      end
      if (um0) begin
        mr0 <= n_rk;
      end
      if (um1) begin
        mr1 <= n_rk;
      end
      if (um2) begin
        mr2 <= n_rk;
      end
      if (um3) begin
        mr3 <= n_rk;
      end
      if (inter_end) begin
        st <= 5'b10001;
      end
      if (s_fina) begin
        st <= 5'b10010;
      end
      if (s_finb) begin
        st <= 5'b00011;
      end
      if (s_fin0) begin
        s0 <= ok_a0;
        st <= 5'b00100;
      end
      if (fin_fail) begin
        ok <= 1'b0;
        prev_v <= 1'b0;
        st <= 5'b10000;
      end
      if (fin_ok) begin
        ever <= 1'b1;
        ok <= 1'b1;
        m_ne <= (((nsv0 | nsv1) | nsv2) | nsv3);
        sv0 <= nsv0;
        sv1 <= nsv1;
        sv2 <= nsv2;
        sv3 <= nsv3;
        st <= (all4 ? 5'b00101 : 5'b00111);
        cp <= 2'b00;
        cq <= 2'b00;
        ph <= 2'b00;
        acc <= 70'b0000000000000000000000000000000000000000000000000000000000000000000000;
        maxs <= 70'b0000000000000000000000000000000000000000000000000000000000000000000000;
        qmax <= 2'b00;
        jmin <= 34'b1111111111111111111111111111111111;
        ia <= 2'b00;
        bv <= 1'b0;
      end
      if (clu_w) begin
        acc <= acc_n;
        cq <= (cq + 2'h1);
      end
      if (p_end) begin
        acc <= 70'b0000000000000000000000000000000000000000000000000000000000000000000000;
        cp <= (cp + 2'h1);
      end
      if (new_max) begin
        maxs <= acc_n;
        qmax <= cp;
      end
      if (new_jmin) begin
        jmin <= jitp34;
      end
      if (clu_end) begin
        st <= 5'b00110;
      end
      if (dr0) begin
        sv0 <= 1'b0;
      end
      if (dr1) begin
        sv1 <= 1'b0;
      end
      if (dr2) begin
        sv2 <= 1'b0;
      end
      if (dr3) begin
        sv3 <= 1'b0;
      end
      if (clu2_end) begin
        st <= 5'b00111;
      end
      if (better) begin
        bv <= 1'b1;
        bi <= ia;
        bs <= str_i;
        brd <= rd_a;
      end
      if (s_sys) begin
        ia <= (ia + 2'h1);
        leap_insert_votes <= insert_votes;
        leap_delete_votes <= delete_votes;
      end
      if (sys_end) begin
        st <= 5'b01000;
        leap_vote <= agreed_leap;
      end
      if (s_sys2) begin
        sp <= sp_new;
        prev_v <= 1'b1;
        prev_p <= sp_new;
        st <= 5'b01001;
        ia <= 2'b00;
        nn <= 64'b0000000000000000000000000000000000000000000000000000000000000000;
        dd <= 27'b000000000000000000000000000;
        jj <= 95'b00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000;
      end
      if (cmb_go) begin
        cmb_neg <= dneg;
        st <= 5'b01010;
        dr <= 34'b0000000001000000000000000000000000;
        dx <= 96'b000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000;
        dq <= 68'b00000000000000000000000000000000000000000000000000000000000000000000;
        dc <= 7'b0011000;
      end
      if (in_div) begin
        dr <= dr_n;
        dq <= dq_n;
        dx <= (dx << 96'h1);
        dc <= (dc - 7'h1);
      end
      if (divw_end) begin
        w <= dq_n[23:0];
        st <= 5'b01011;
        ms <= 2'b00;
        ph <= 2'b00;
      end
      if (cmb_sq) begin
        sq <= mq;
      end
      if (cmb_n) begin
        nn <= nn_n;
      end
      if (cmb_j) begin
        jj <= jj_n;
      end
      if (cmb_w) begin
        ms <= (ms + 2'h1);
      end
      if (cmb_j2) begin
        dd <= (dd + {{3{1'b0}}, w});
        st <= 5'b01001;
      end
      if (next_i) begin
        ia <= (ia + 2'h1);
      end
      if (cmb_end) begin
        st <= 5'b01100;
        ph <= 2'b00;
      end
      if (fphi_end) begin
        sq <= mq;
        st <= 5'b01101;
        dr <= sl3[33:0];
        dx <= ({{32{1'b0}}, nabs} << 96'h3e);
        dq <= 68'b00000000000000000000000000000000000000000000000000000000000000000000;
        dc <= 7'b0100010;
      end
      if (divn_end) begin
        res_off <= off_res;
        st <= 5'b01110;
        dr <= sl4[33:0];
        dx <= ({{1{1'b0}}, jj} << 96'h1c);
        dq <= 68'b00000000000000000000000000000000000000000000000000000000000000000000;
        dc <= 7'b1000100;
      end
      if (divj_end) begin
        st <= 5'b01111;
        dx <= ({{26{1'b0}}, var_w} << 96'h1a);
        sr <= 39'b000000000000000000000000000000000000000;
        dq <= 68'b00000000000000000000000000000000000000000000000000000000000000000000;
        dc <= 7'b0100011;
      end
      if (s_sqrt) begin
        sr <= remainder;
        dq <= dq_n;
        dx <= (dx << 96'h2);
        dc <= (dc - 7'h1);
      end
      if (sqrt_end) begin
        res_jit <= dq_n[34:0];
        st <= 5'b10000;
      end
      if (out_go) begin
        st <= 5'b00000;
      end
    end
  end
  assign ph3 = (ph == 2'h3);
  assign s_idle = (st == 5'h0);
  assign s_dist = (st == 5'h1);
  assign s_inter = (st == 5'h2);
  assign s_fin0 = (st == 5'h3);
  assign s_fin1 = (st == 5'h4);
  assign s_clu = (st == 5'h5);
  assign s_clu2 = (st == 5'h6);
  assign s_sys = (st == 5'h7);
  assign s_sys2 = (st == 5'h8);
  assign s_cmbi = (st == 5'h9);
  assign s_divw = (st == 5'ha);
  assign s_cmbm = (st == 5'hb);
  assign s_fphi = (st == 5'hc);
  assign s_divn = (st == 5'hd);
  assign s_divj = (st == 5'he);
  assign s_sqrt = (st == 5'hf);
  assign s_out = (st == 5'h10);
  assign s_fina = (st == 5'h11);
  assign s_finb = (st == 5'h12);
  assign pair = ((s_inter | s_fina) | s_finb);
  assign je_i = (s_fina ? lk0 : (s_finb ? lk1 : ji));
  assign ke_i = (s_fina ? hk0 : (s_finb ? hk1 : ki));
  assign a = (pair ? je_i[1:0] : (s_clu ? cp : ia));
  assign b = (pair ? ke_i[1:0] : (s_clu ? cq : (s_sys2 ? prev_p : sp)));
  assign th_a = ((a == 2'h0) ? off0 : ((a == 2'h1) ? off1 : ((a == 2'h2) ? off2 : off3)));
  assign th_b = ((b == 2'h0) ? off0 : ((b == 2'h1) ? off1 : ((b == 2'h2) ? off2 : off3)));
  assign rd_a = ((a == 2'h0) ? rd0 : ((a == 2'h1) ? rd1 : ((a == 2'h2) ? rd2 : rd3)));
  assign rd_b = ((b == 2'h0) ? rd0 : ((b == 2'h1) ? rd1 : ((b == 2'h2) ? rd2 : rd3)));
  assign jit_a = ((a == 2'h0) ? jit0 : ((a == 2'h1) ? jit1 : ((a == 2'h2) ? jit2 : jit3)));
  assign jit_b = ((b == 2'h0) ? jit0 : ((b == 2'h1) ? jit1 : ((b == 2'h2) ? jit2 : jit3)));
  assign take = ((s_idle & stats_valid) & (stats_data[452:437] >= epoch));
  assign advance = (take & (stats_data[452:437] != epoch));
  assign pk = stats_data[436:435];
  assign ps_ok = (((((stats_data[434] & (~stats_data[452])) & (!(stats_data[177:170] == 8'h0))) & (!(stats_data[169:162] == 8'h0))) & (stats_data[169:162] < 8'h10)) & (!(stats_data[161:160] == 2'h3)));
  assign tk0 = (take & (pk == 2'h0));
  assign tk1 = (take & (pk == 2'h1));
  assign tk2 = (take & (pk == 2'h2));
  assign tk3 = (take & (pk == 2'h3));
  assign meta_peer = (s_out ? sp : ia);
  assign t4i = t4[meta_peer];
  assign age0 = (elapsed_delta_i2[63] ? 64'b0000000000000000000000000000000000000000000000000000000000000000 : elapsed_delta_i2);
  assign agec = ((age0 > 64'h3ffffffffffff) ? 64'b0000000000000011111111111111111111111111111111111111111111111111 : age0);
  assign age16 = sl0[33:0];
  assign rdl_w = rdl[meta_peer];
  assign rds_w = rds[meta_peer];
  assign dly_w = dly[meta_peer];
  assign dsp_w = dsp[meta_peer];
  assign oki = ((ia == 2'h0) ? ok0 : ((ia == 2'h1) ? ok1 : ((ia == 2'h2) ? ok2 : ok3)));
  assign dsum = (({{35{rdl_w[31]}}, rdl_w} << 67'h10) + {{3{1'b0}}, dly_w});
  assign half = (((dsum[66] | (dsum < 67'h28f5c29)) ? 67'b0000000000000000000000000000000000000000010100011110101110000101001 : dsum) >> 67'h1);
  assign phi = (mq >> 68'h10);
  assign rdisp_n = (({{35{1'b0}}, rds_w} << 67'h10) + {{3{1'b0}}, dsp_w});
  assign rjit_n = ({{3{1'b0}}, jit_a} + 67'b0000000000000000000000000000000000000000000000000000000000100000000);
  assign half_small = (((clip_x_i5 >> 67'h21) != 67'h0) ? 33'b111111111111111111111111111111111 : clip_x_i5[32:0]);
  assign disp_small = (((((rds_w >> 32'h11) != 32'h0) | ((dsp_w >> 64'h21) != 64'h0)) | disp_sat_wide_i6[33]) ? 33'b111111111111111111111111111111111 : disp_sat_wide_i6[32:0]);
  assign jit_small = ((((jit_a >> 64'h21) != 64'h0) | jitter_sat_wide_i7[33]) ? 33'b111111111111111111111111111111111 : jitter_sat_wide_i7[32:0]);
  assign rsum_n = (add_sat_wide_i8[33] ? 33'b111111111111111111111111111111111 : add_sat_wide_i8[32:0]);
  assign rdx_n = (add_sat_wide_i9[33] ? 33'b111111111111111111111111111111111 : add_sat_wide_i9[32:0]);
  assign rdx_reference = (half + (rdisp_n + rjit_n));
  assign rd_sat = ((((add_phi_sat_phi_i10 >> 52'h21) != 52'h0) | add_phi_sat_wide_i11[33]) ? 33'b111111111111111111111111111111111 : add_phi_sat_wide_i11[32:0]);
  assign str_i = ((ia == 2'h0) ? str0 : ((ia == 2'h1) ? str1 : ((ia == 2'h2) ? str2 : str3)));
  assign ref_id = rid[meta_peer];
  assign follows_system = ((prev_v & (str_i >= 8'h2)) & (ref_id == (prev_p[0] ? peer_id_pair_i12[63:32] : peer_id_pair_i12[31:0])));
  assign el_new = ((oki & (~dependent)) & (rd_sat < 33'h180000000));
  assign dist_w = (s_dist & ph3);
  assign d0 = (dist_w & (ia == 2'h0));
  assign d1 = (dist_w & (ia == 2'h1));
  assign d2 = (dist_w & (ia == 2'h2));
  assign d3 = (dist_w & (ia == 2'h3));
  assign dist_end = (dist_w & (ia == 2'h3));
  assign issue_i = (s_inter & (~idone));
  assign ie = ((issue_i | s_fina) | s_finb);
  assign ijt = je_i[3:2];
  assign ikt = ke_i[3:2];
  assign ej = ({{2{th_a[63]}}, th_a} + {{32{sl1[33]}}, sl1});
  assign ek = ({{2{th_b[63]}}, th_b} + {{32{sl2[33]}}, sl2});
  assign i_last = (ji == 4'hb);
  assign n_lt = ($signed(e_ej) < $signed(e_ek));
  assign n_klt = (n_lt | ((e_ej == e_ek) & (e_j < e_k)));
  assign n_keq = (e_j == e_k);
  assign jp = c_j[1:0];
  assign kp = c_k[1:0];
  assign jt = c_j[3:2];
  assign kt = c_k[3:2];
  assign el_j = ((jp == 2'h0) ? el0 : ((jp == 2'h1) ? el1 : ((jp == 2'h2) ? el2 : el3)));
  assign el_k = ((kp == 2'h0) ? el0 : ((kp == 2'h1) ? el1 : ((kp == 2'h2) ? el2 : el3)));
  assign m = ((({{2{1'b0}}, el0} + {{2{1'b0}}, el1}) + {{2{1'b0}}, el2}) + {{2{1'b0}}, el3});
  assign thr1 = (m - 3'h1);
  assign jlo = (el_j & (jt == 2'h0));
  assign jmid = (el_j & (jt == 2'h1));
  assign jhi = (el_j & (jt == 2'h2));
  assign le = (c_klt | c_keq);
  assign ge = (~c_klt);
  assign gt = ((~c_klt) & (~c_keq));
  assign n_rk = (rk + {{3{1'b0}}, (el_j & c_klt)});
  assign n_lole = (a_lole + {{2{1'b0}}, (jlo & le)});
  assign n_hile = (a_hile + {{2{1'b0}}, (jhi & le)});
  assign n_hige = (a_hige + {{2{1'b0}}, (jhi & ge)});
  assign n_loge = (a_loge + {{2{1'b0}}, (jlo & ge)});
  assign n_mlt = (a_mlt + {{2{1'b0}}, (jmid & c_klt)});
  assign n_mgt = (a_mgt + {{2{1'b0}}, (jmid & gt)});
  assign c_lo = (n_lole - n_hile);
  assign c_hi = (n_hige - n_loge);
  assign jlast = (c_j == 4'hb);
  assign acc_v = (s_inter & c_v);
  assign kend = (acc_v & jlast);
  assign inter_end = (kend & (c_k == 4'hb));
  assign k_lo = ((kend & el_k) & (kt == 2'h0));
  assign k_mid = ((kend & el_k) & (kt == 2'h1));
  assign k_hi = ((kend & el_k) & (kt == 2'h2));
  assign ul0 = ((k_lo & (c_lo >= m)) & ((~lv0) | (n_rk < lr0)));
  assign ul1 = ((k_lo & (c_lo >= thr1)) & ((~lv1) | (n_rk < lr1)));
  assign uh0 = ((k_hi & (c_hi >= m)) & ((~hv0) | (n_rk > hr0)));
  assign uh1 = ((k_hi & (c_hi >= thr1)) & ((~hv1) | (n_rk > hr1)));
  assign um0 = (k_mid & (kp == 2'h0));
  assign um1 = (k_mid & (kp == 2'h1));
  assign um2 = (k_mid & (kp == 2'h2));
  assign um3 = (k_mid & (kp == 2'h3));
  assign f0 = ({{1{1'b0}}, lf0} + {{1{1'b0}}, hf0});
  assign f1 = ({{1{1'b0}}, lf1} + {{1{1'b0}}, hf1});
  assign ok_a0 = (((lv0 & hv0) & (f0 == 4'h0)) & c_lt);
  assign ok_a1 = (((((m >= 3'h3) & lv1) & hv1) & (f1 <= 4'h1)) & c_lt);
  assign success = (s0 | ok_a1);
  assign rlo = (s0 ? lr0 : lr1);
  assign rhi = (s0 ? hr0 : hr1);
  assign nsv0 = ((el0 & (mr0 > rlo)) & (mr0 < rhi));
  assign nsv1 = ((el1 & (mr1 > rlo)) & (mr1 < rhi));
  assign nsv2 = ((el2 & (mr2 > rlo)) & (mr2 < rhi));
  assign nsv3 = ((el3 & (mr3 > rlo)) & (mr3 < rhi));
  assign all4 = (((nsv0 & nsv1) & nsv2) & nsv3);
  assign maj = ((n_en >> 3'h1) + 3'b001);
  assign t00 = ((el0 & (mr0 > lr0)) & (mr0 < hr0));
  assign t01 = ((el1 & (mr1 > lr0)) & (mr1 < hr0));
  assign t02 = ((el2 & (mr2 > lr0)) & (mr2 < hr0));
  assign t03 = ((el3 & (mr3 > lr0)) & (mr3 < hr0));
  assign t10 = ((el0 & (mr0 > lr1)) & (mr0 < hr1));
  assign t11 = ((el1 & (mr1 > lr1)) & (mr1 < hr1));
  assign t12 = ((el2 & (mr2 > lr1)) & (mr2 < hr1));
  assign t13 = ((el3 & (mr3 > lr1)) & (mr3 < hr1));
  assign n_t0 = (({{2{1'b0}}, t00} + {{2{1'b0}}, t01}) + ({{2{1'b0}}, t02} + {{2{1'b0}}, t03}));
  assign n_t1 = (({{2{1'b0}}, t10} + {{2{1'b0}}, t11}) + ({{2{1'b0}}, t12} + {{2{1'b0}}, t13}));
  assign gate = (ever | (s0 ? g0 : g1));
  assign fin_fail = (s_fin1 & (~(success & gate)));
  assign fin_ok = ((s_fin1 & success) & gate);
  assign delta = (th_a - th_b);
  assign dneg = delta[63];
  assign low = delta[33:0];
  assign dmag = (dneg ? (34'b0000000000000000000000000000000000 - low) : low);
  assign clu_w = (s_clu & ph3);
  assign acc_n = (acc + {{2{1'b0}}, mq});
  assign p_end = (clu_w & (cq == 2'h3));
  assign new_max = (p_end & (acc_n > maxs));
  assign jitp34 = ((jit_a > 64'h3ffffffff) ? 34'b1111111111111111111111111111111111 : jit_a[33:0]);
  assign new_jmin = (p_end & (jitp34 < jmin));
  assign clu_end = (p_end & (cp == 2'h3));
  assign thr3 = (({{2{1'b0}}, mq} << 70'h1) + {{2{1'b0}}, mq});
  assign drop = ((s_clu2 & ph3) & (!(maxs < thr3)));
  assign dr0 = (drop & (qmax == 2'h0));
  assign dr1 = (drop & (qmax == 2'h1));
  assign dr2 = (drop & (qmax == 2'h2));
  assign dr3 = (drop & (qmax == 2'h3));
  assign clu2_end = (s_clu2 & ph3);
  assign sv_i = ((ia == 2'h0) ? sv0 : ((ia == 2'h1) ? sv1 : ((ia == 2'h2) ? sv2 : sv3)));
  assign better = ((s_sys & sv_i) & (((~bv) | (str_i < bs)) | ((str_i == bs) & (rd_a < brd))));
  assign sys_end = (s_sys & (ia == 2'h3));
  assign vote = ((ia == 2'h0) ? lp0 : ((ia == 2'h1) ? lp1 : ((ia == 2'h2) ? lp2 : lp3)));
  assign vote_start = (ia == 2'h0);
  assign insert_votes = ((vote_start ? 3'b000 : leap_insert_votes) + {{2{1'b0}}, (sv_i & (vote == 2'h1))});
  assign delete_votes = ((vote_start ? 3'b000 : leap_delete_votes) + {{2{1'b0}}, (sv_i & (vote == 2'h2))});
  assign leap_quorum = ((maj < 3'h2) ? 3'b010 : maj);
  assign leap_insert = (insert_votes >= leap_quorum);
  assign leap_delete = (delete_votes >= leap_quorum);
  assign agreed_leap = ((leap_insert & (~leap_delete)) ? 2'b01 : ((leap_delete & (~leap_insert)) ? 2'b10 : 2'b00));
  assign str_o = ((prev_p == 2'h0) ? str0 : ((prev_p == 2'h1) ? str1 : ((prev_p == 2'h2) ? str2 : str3)));
  assign sv_o = ((prev_p == 2'h0) ? sv0 : ((prev_p == 2'h1) ? sv1 : ((prev_p == 2'h2) ? sv2 : sv3)));
  assign brd3 = (({{2{1'b0}}, brd} << 35'h1) + {{2{1'b0}}, brd});
  assign keep = (((prev_v & sv_o) & (str_o == bs)) & ({{2{1'b0}}, rd_b} <= brd3));
  assign sp_new = (keep ? prev_p : bi);
  assign cmb_skip = (s_cmbi & (~sv_i));
  assign cmb_go = (s_cmbi & sv_i);
  assign cmb_w = (s_cmbm & ph3);
  assign cmb_sq = (cmb_w & (ms == 2'h0));
  assign cmb_n = (cmb_w & (ms == 2'h1));
  assign cmb_j1 = (cmb_w & (ms == 2'h2));
  assign cmb_j2 = (cmb_w & (ms == 2'h3));
  assign cmb_j = (cmb_j1 | cmb_j2);
  assign mq64 = mq[63:0];
  assign nn_n = (cmb_neg ? (nn - mq64) : (nn + mq64));
  assign weighted_part = {{27{1'b0}}, mq};
  assign jj_n = (jj + (cmb_j2 ? (weighted_part << 95'h22) : weighted_part));
  assign next_i = (cmb_skip | cmb_j2);
  assign cmb_end = (next_i & (ia == 2'h3));
  assign jit_s34 = jit_b[33:0];
  assign wz = {{10{1'b0}}, w};
  assign opa = (s_dist ? age16 : (s_clu2 ? jmin : (s_fphi ? jit_s34 : ((s_clu | (ms == 2'h0)) ? dmag : wz))));
  assign opb = (s_dist ? 34'b0000000000000000001111101110101001 : (s_clu ? dmag : (s_clu2 ? jmin : (s_fphi ? jit_s34 : ((ms == 2'h0) ? dmag : ((ms == 2'h1) ? dmag : ((ms == 2'h2) ? sq[33:0] : sq[67:34])))))));
  assign prod = ({{34{1'b0}}, ma} * {{34{1'b0}}, mb});
  assign mul_st = ((((s_dist | s_clu) | s_clu2) | s_cmbm) | s_fphi);
  assign dv = (s_divw ? {{1{1'b0}}, rd_a} : {{7{1'b0}}, dd});
  assign t35 = (({{1{1'b0}}, dr} << 35'h1) | {{34{1'b0}}, dx[95]});
  assign rem2 = ((sr << 39'h2) | {{37{1'b0}}, dx[95:94]});
  assign trial = ((dq[38:0] << 39'h2) | 39'b000000000000000000000000000000000000001);
  assign minuend = (s_sqrt ? rem2 : {{4{1'b0}}, t35});
  assign subtrahend = (s_sqrt ? trial : {{5{1'b0}}, dv});
  assign diff = ({{1{1'b0}}, minuend} - {{1{1'b0}}, subtrahend});
  assign fits = (~diff[39]);
  assign remainder = (fits ? diff[38:0] : minuend);
  assign dr_n = remainder[33:0];
  assign dq_n = ((dq << 68'h1) | {{67{1'b0}}, fits});
  assign dlast = (dc == 7'h1);
  assign in_div = ((s_divw | s_divn) | s_divj);
  assign divw_end = (s_divw & dlast);
  assign divn_end = (s_divn & dlast);
  assign divj_end = (s_divj & dlast);
  assign sqrt_end = (s_sqrt & dlast);
  assign nneg = nn[63];
  assign nabs = (nneg ? (64'b0000000000000000000000000000000000000000000000000000000000000000 - nn) : nn);
  assign c64 = dq_n[63:0];
  assign off_res = (th_b + (nneg ? (64'b0000000000000000000000000000000000000000000000000000000000000000 - c64) : c64));
  assign var_w = ({{2{1'b0}}, dq_n} + {{2{1'b0}}, sq});
  assign fphi_end = (s_fphi & ph3);
  assign out_go = (s_out & selected_ready);
  assign post = (((((((((((s_clu | s_clu2) | s_sys) | s_sys2) | s_cmbi) | s_divw) | s_cmbm) | s_fphi) | s_divn) | s_divj) | s_sqrt) | s_out);
  assign post2 = (((((((s_cmbi | s_divw) | s_cmbm) | s_fphi) | s_divn) | s_divj) | s_sqrt) | s_out);
  assign clip_x_i1 = (rdx_reference + phi[66:0]);
  assign elapsed_delta_i2 = (now_r - t4i);
  assign half_sat_sum_i3 = (({{34{rdl_w[31]}}, rdl_w} << 66'h10) + {{2{1'b0}}, dly_w});
  assign half_sat_floor_i4 = {{32{1'b0}}, 34'b0000000010100011110101110000101001};
  assign clip_x_i5 = {{1{1'b0}}, (((half_sat_sum_i3[65] | (half_sat_sum_i3 < half_sat_floor_i4)) ? half_sat_floor_i4 : half_sat_sum_i3) >> 66'h1)};
  assign disp_sat_wide_i6 = (({{17{1'b0}}, rds_w[16:0]} << 34'h10) + {{1{1'b0}}, dsp_w[32:0]});
  assign jitter_sat_wide_i7 = ({{1{1'b0}}, jit_a[32:0]} + {{1{1'b0}}, 33'b000000000000000000000000100000000});
  assign add_sat_wide_i8 = ({{1{1'b0}}, rdisp0} + {{1{1'b0}}, rjit0});
  assign add_sat_wide_i9 = ({{1{1'b0}}, rhalf1} + {{1{1'b0}}, rsum1});
  assign add_phi_sat_phi_i10 = phi[51:0];
  assign add_phi_sat_wide_i11 = ({{1{1'b0}}, rdx} + {{1{1'b0}}, add_phi_sat_phi_i10[32:0]});
  assign peer_id_pair_i12 = (prev_p[1] ? peer_ids[127:64] : peer_ids[63:0]);
  assign stats_ready = ((s_idle & stats_valid) & stats_valid);
  assign selected_data = {{{{{{{{{{{{{epoch, ok}, (ok ? sp : 2'b00)}, (ok ? res_off : 64'b0000000000000000000000000000000000000000000000000000000000000000)}, (ok ? {{29{1'b0}}, res_jit} : 64'b0000000000000000000000000000000000000000000000000000000000000000)}, (ok ? {{31{1'b0}}, rd_b} : 64'b0000000000000000000000000000000000000000000000000000000000000000)}, (ok ? ((sp == 2'h0) ? str0 : ((sp == 2'h1) ? str1 : ((sp == 2'h2) ? str2 : str3))) : 8'b00000000)}, (ok ? leap_vote : 2'b00)}, (ok ? ref_id : 32'b00000000000000000000000000000000)}, (ok ? rdl_w : 32'b00000000000000000000000000000000)}, (ok ? rds_w : 32'b00000000000000000000000000000000)}, (ok ? dly_w : 64'b0000000000000000000000000000000000000000000000000000000000000000)}, (ok ? dsp_w : 64'b0000000000000000000000000000000000000000000000000000000000000000)}, (ok ? t4i : 64'b0000000000000000000000000000000000000000000000000000000000000000)};
  assign selected_valid = out_go;
endmodule
