# SPDX-License-Identifier: Apache-2.0
"""Drive only input pins for directed local witnesses."""

import re

from focused import HERE


def drive(rtl, unit, clock, values, extra):
    prefix, text = rtl.split("module " + unit + "(")
    ports, body = text.split("\n);", 1)
    bindings = []

    def port(m):
        width, name = m.groups()
        if name == clock:
            return m[0]
        bindings.append("wire " + (width or "") + name + ";")
        return ""

    ports = re.sub(r"(, input [a-z_]+)$", r"\1,", ports)
    ports = re.sub(r"input (\[\d+:0\] )?(\w+),", port, ports)
    ports = ports.rstrip().removesuffix(",")
    if ports.count("input ") != 1:
        raise ValueError(ports)
    for pin in re.findall(r"wire (?:\[\d+:0\] )?(\w+);", "\n".join(bindings)):
        bindings.append("assign " + pin + " = " + values.pop(pin, "'0") + ";")
    if values:
        raise ValueError(values)
    return (
        prefix
        + "module "
        + unit
        + "("
        + ports
        + "\n);\n"
        + "\n".join(bindings)
        + body.replace("endmodule", extra + "\nendmodule")
    )


def client(rtl, unit):
    values = {
        "rst_net": "f_start",
        "rst": "f_start",
        "time_rw": "{now_ref[95:16],16'd0}",
        "arp_rsp_valid": "is_lwt",
        "arp_rsp_data": "49'h1020000000001",
        "arp_lookup_ready": "1",
        "req4_ready": "1",
        "pay4_ready": "1",
        "samples_ready": "1",
        "miss_ready": "1",
        "stamp_present": "ack",
        "tx_stamp": "{f_nonce,now_ref[95:32]}",
        "meta_valid": "metadata",
        "meta_data": "{1'b0,up0_addr,128'd0,16'd123,port,16'd48,48'd0,now_ref[95:32],16'd0}",
        "rep_valid": "body",
        "rep_data": "{word_ref,4'hf,idx==11,1'b0}",
    }
    return drive(
        rtl, unit, "clk_net", values, (HERE / "client_stimulus.svh").read_text()
    )


def selection(source, rtl, unit):
    (ids,) = re.findall(r"assign selection_tie7 = (128'b[01]+);", source)
    values = {
        "stats_valid": "1",
        "selected_ready": "1",
        "peer_ids": ids,
        "n_en": "4",
        "stats_data": "{16'd0,row,1'b1,64'd0,64'd20000000,64'd2000000,64'd1024,8'd1,8'd1,2'd0,160'd0}",
    }
    return drive(
        rtl,
        unit,
        "clk_sync",
        values,
        """
    reg [1:0] row = 0;
    always @(posedge clk_sync) if (stats_ready) row <= row+1;
    """,
    )


def history(source, rtl, unit):
    (local,) = re.findall(r"assign filter_tie4 = (96'b[01]+);", source)
    (peers,) = re.findall(r"assign filter_tie5 = (128'b[01]+);", source)
    values = {
        "stats_ready": "1",
        "peer_ids": peers,
        "local_ids": local,
        "samples_valid": "event_n < 3",
        "miss_valid": "event_n >= 3",
        "miss_data": "{event_n >= 4,18'd0}",
        "samples_data": "{18'd0,offset_f,delay_f,dispersion_f,now_f,8'd1,2'd0,96'd0}",
    }
    return drive(
        rtl,
        unit,
        "clk_sync",
        values,
        """
    reg [3:0] event_n = 0;
    always @(posedge clk_sync) if (samples_ready || miss_ready) event_n <= event_n+1;
    wire [63:0] offset_f = (event_n == 1 ? 64'd10 : 64'd200000);
    wire [63:0] delay_f = (event_n == 1 ? 64'd10000 : 64'd20000);
    wire [63:0] dispersion_f = (event_n == 0 ? 64'h1000000000 : 64'd1024);
    wire [63:0] now_f = {28'd0,event_n,32'd0};
    """,
    )


def combined(rtl):
    # Prove reachability by construction on deterministic pins.
    goals = re.findall(r"if \((!rst_sync)\) cover \((.*)\); // (.*)", rtl)
    if len(goals) != 10:
        raise ValueError("review filter witnesses")
    clauses = ",\n".join("(" + guard + " && " + expr + ")" for guard, expr, _ in goals)
    monitor = (
        """
    reg [9:0] cycle_f=0, seen_f=0;
    always @(posedge clk_sync) begin
      cycle_f <= cycle_f+1;
      seen_f <= seen_f | {"""
        + clauses
        + """};
      if (cycle_f==542) assert (&seen_f);
    end
    """
    )
    return "`undef FORMAL\n" + rtl.replace("endmodule", monitor + "\nendmodule")
