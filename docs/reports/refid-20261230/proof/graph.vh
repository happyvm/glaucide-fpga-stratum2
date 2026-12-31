// SPDX-License-Identifier: Apache-2.0
// Oracle shared by the selection and filter monitors.
  wire [3:0] graph [0:3];
  assign graph[0] = refs0;
  assign graph[1] = refs1;
  assign graph[2] = refs2;
  assign graph[3] = refs3;
  // Boolean matrix powers, used for the transient before the first vote.
  function [3:0] compose;
    input [3:0] a;
    input [3:0] b0, b1, b2, b3;
    compose = ({4{a[0]}} & b0) | ({4{a[1]}} & b1) | ({4{a[2]}} & b2) | ({4{a[3]}} & b3);
  endfunction
  wire [3:0] active [0:3], square [0:3], cube [0:3];
  wire [3:0] paths1, paths2, paths3;

  // Warshall closure of nonempty paths. The diagonal marks exactly
  // cycle members. All their descendants, including the cycles, and
  // those of missing internal parents must be excluded.
  wire [3:0] closure [0:4][0:3];
  wire [3:0] hole, cyclic, forbidden;
  wire [3:0] roots = hole | cyclic;
  genvar i, k;
  generate
    for (i = 0; i < 4; i = i+1) begin: rows
      assign active[i] = present_now[i] ? graph[i] & present_now : 0;
      assign square[i] = compose(active[i], active[0], active[1], active[2], active[3]);
      assign cube[i] = compose(square[i], active[0], active[1], active[2], active[3]);
      assign paths1[i] = |active[i] || hole[i];
      assign paths2[i] = |square[i] || hole[i] || |(active[i] & hole);
      assign paths3[i] = |cube[i] || hole[i] || |(active[i] & hole) || |(square[i] & hole);
      assign closure[0][i] = active[i];
      for (k = 0; k < 4; k = k+1) begin: intermediates
        assign closure[k+1][i] = closure[k][i] | (closure[k][i][k] ? closure[k][k] : 4'b0);
      end
      assign hole[i] = multisource && present_now[i] && |graph[i] && !(|active[i]);
      assign cyclic[i] = closure[4][i][i];
      assign forbidden[i] = roots[i] || |(closure[4][i] & roots);
    end
  endgenerate
