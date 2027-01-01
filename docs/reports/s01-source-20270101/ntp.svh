// SPDX-License-Identifier: Apache-2.0
// When the reply router is idle no older server word can be missing.
// A client-side miss must be paid by a real write in the same cycle.
wire missing4 = uarb4_st && uy4_tx_ready && !(uarb4_gr ? cy4_rx_valid : y4_rx_valid);
wire missing6 = uarb6_st && uy6_tx_ready && !(uarb6_gr ? cy6_rx_valid : y6_rx_valid);
wire ok_missing4 = route_st || !missing4 || (uarb4_gr && cq4_word);
wire ok_missing6 = route_st || !missing6;
