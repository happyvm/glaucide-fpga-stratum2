# SPDX-License-Identifier: Apache-2.0
"""Compare the six outputs of the two reset implementations of 2026-12-30."""
from hashlib import sha256
from replay import ROOT, run

# Before routing the asynchronous clear of seen through arm[1].
OLD_ACK = """  reg seen = 1'b0;
  always @(posedge clk_mii or posedge lock_reset) begin
    if (lock_reset) begin
      arm  <= 2'b00;
      seen <= 1'b0;
    end else begin
      arm <= {arm[0], 1'b1};
      if (arm[1] && rst_mii) seen <= 1'b1;
    end
  end

"""


def compare():
    current = (ROOT / "rtl/hdl/arty_reset.v").read_text()
    start = current.index("  always @(posedge clk_mii or posedge lock_reset)")
    end = current.index("  (* ASYNC_REG", start)
    old = current[:start] + OLD_ACK + current[end:]
    if sha256(old.encode()).hexdigest() != "1113e3ce72df52608318075c6a2f541f100bbe8100930b51accc436bbe81d187":
        raise RuntimeError("comparison restricted to the archived reset pair")
    inputs = ["clk_sys", "clk_net", "clk_sync", "clk_rx", "clk_tx", "locked"]
    outputs = ["rst_sys", "rst_phy", "rst_net", "rst_sync", "rst_rx", "rst_tx"]
    parts = [
        old.replace("arty_", "prior_"),
        current.replace("arty_", "candidate_"),
        "module arty_reset(input " + ", ".join(inputs) + ");",
    ]
    for name in ("prior", "candidate"):
        parts.append("  wire " + ", ".join(f"{name}_{p}" for p in outputs) + ";")
        pins = [f".{p}({p})" for p in inputs] + [f".{p}({name}_{p})" for p in outputs]
        parts.append(f"  {name}_reset dut_{name}(" + ", ".join(pins) + ");")
    parts.append("  always @* begin")
    parts.extend(f"    assert(prior_{p} == candidate_{p});" for p in outputs)
    parts.append("  end\nendmodule\n")
    run("equivalence", "prove", "\n".join(parts))


if __name__ == "__main__":
    compare()
