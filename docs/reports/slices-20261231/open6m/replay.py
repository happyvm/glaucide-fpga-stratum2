#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare acceptance times on two temporary Icarus models. Local MII only."""
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from channels import traffic, watch

# Keep the original data path. In the one-entry model a simultaneous pop
# and push is allowed, so only a genuinely stalled head blocks the sender.
CHANNEL = """module single_open #(parameter W = 273)(
  input clk, rst, input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg [W-1:0] head = 0;
  reg head_v = 0;
  wire tail_v = 0;
  assign tx_ready = !head_v || rx_ready;
  assign rx_valid = head_v;
  assign rx_data = head;
  always @(posedge clk) begin
    if (rst) begin head <= 0; head_v <= 0; end
    else if (tx_ready) begin
      head_v <= tx_valid;
      head <= tx_valid ? tx_data : 0;
    end
  end
endmodule
"""
CLOCK = """
  integer phase;
  initial begin
    if (!$value$plusargs("phase=%d",phase)) $fatal(1,"phase");
    #(phase);
    forever begin
      #20;
      if (!$test$plusargs("pause") || $time < 50000 || $time >= 700000)
        tx = !tx;
    end
  end
"""
WATCH = """
  integer pushes=0, pops=0, full=0, second=0;
  reg [432:0] expected [0:6];
  always @(posedge net) if (!rst) begin
    if (pushes-pops !== (0+dut.core.open6m_chan.head_v+dut.core.open6m_chan.tail_v))
      $fatal(1,"inconsistent occupancy");
    if (dut.core.open6m_chan.tail_v) full=full+1;
    if (dut.core.open6m_tx_valid && dut.core.open6m_tx_ready) begin
      if (pushes >= 7) $fatal(1,"extra metadata");
      expected[pushes]=dut.core.open6m_tx_data;
      pushes=pushes+1;
      if (!dut.core.u6m_rx_ready || !dut.core.open6p_tx_valid || !dut.core.open6p_tx_ready)
        $fatal(1,"metadata without data");
      if (dut.core.open6m_rx_valid && !dut.core.open6m_rx_ready) begin
        second=second+1;
        if (!dut.core.open6p_rx_valid || !dut.core.open6p_rx_data[1])
          $fatal(1,"unexpected head");
      end
      $display("PUSH %0d %0d %0d", $time,dut.core.open6m_tx_data[143:128],
               dut.core.udp6_rx.core.st);
    end
    if (dut.core.open6m_rx_valid && dut.core.open6m_rx_ready) begin
      if (pops >= pushes || expected[pops] !== dut.core.open6m_rx_data)
        $fatal(1,"unexpected descriptor");
      pops=pops+1;
      $display("POP %0d %0d",$time,dut.core.open6m_rx_data[143:128]);
    end
  end
  final $display("END %0d %0d %0d %0d",pushes,pops,second,full);
"""


def once(text, key, value):
    if text.count(key) != 1:
        raise ValueError(key)
    return text.replace(key, value)


def build(top, work):
    tb = once(traffic.bench.TB.read_text(), 'initial begin #8; forever #20 tx = !tx; end', CLOCK)
    neighbors = ''.join(map(watch, ('u6m','n6m','s6m')))
    (work/'tb.sv').write_text(once(tb, 'endmodule', WATCH+neighbors+'endmodule'))
    (work/'leap.sv').write_text(traffic.replay.LEAP.read_text().replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    name = 'arty_top_txhdl_chan #(.W(273)) open6m_chan('
    model = once(top.read_text(), name, name.replace('arty_top_txhdl_chan', 'single_open'))
    (work/'single.v').write_text(model+'\n'+CHANNEL)
    for count, path in [(1, work/'single.v'), (2, top)]:
        subprocess.run(['iverilog', '-g2012', *traffic.replay.ordinary_flags(top),
                        '-DGLAUCIDE_SEPARATE_PHY_RESET', '-DCHECK_METADATA',
                        '-s', 'observe', '-s', 'arty_channels_tb', '-o', 'sim'+str(count),
                        path, 'leap.sv', 'tb.sv'], cwd=work, check=True, timeout=60)


def vectors(path, early):
    src, dst = traffic.replay.HOSTS[6]
    with path.open('w') as stream:
        stream.write('00\n'*1500)
        for i, token in enumerate(['e4-1472']*2+['e4-940']+['n4']*3, 1):
            traffic.send(stream, *traffic.request(i, token))
        for i, size in enumerate([8, 8, 4]+[4]*max(1, early), 7):
            datagram = traffic.ndp.udp.UdpDatagram(45000+i, 123, bytes(size)).build(src, dst)
            if early and i >= 10:
                datagram = datagram[:4]
            ip = traffic.ipv6.IPv6Packet(src, dst, 17, datagram)
            traffic.send(stream, traffic.eth.ETHERTYPE_IPV6, ip.build())
        traffic.send(stream, *traffic.request(10+max(1, early), 'n6'))
        stream.write('00\n'*16000)


def run(job):
    work, phase, pause, early, count = job
    folder = work/f'{phase}-{pause}-{early}-{count}'
    folder.mkdir()
    vectors(folder/'mii.hex', early)
    log = folder/'trace.log'
    with log.open('w') as stream:
        subprocess.run(['vvp',work/('sim'+str(count)), '+li=0', '+ticks=3000000', f'+phase={phase}',
                        *(['+pause'] if pause else [])], cwd=folder, stdout=stream, check=True, timeout=180)
    lines = log.read_text().splitlines()
    def records(key):
        return [tuple(map(int, line.split()[1:])) for line in lines if line.startswith(key+' ')]
    pushes, pops = records('PUSH'), records('POP')
    (sent, received, second, full), = records('END')
    lengths = [16, 16, 12]+([4]*early if early else [12])+[56]
    if (sent, received) != (len(lengths),)*2 or any([row[1] for row in trace] != lengths for trace in (pushes,pops)):
        raise ValueError(folder)
    wire = [line for line in lines if line.startswith('TX ')]
    if len(wire) != (8290 if pause else 9092) or sum(' t3 ' in line for line in lines) != 4:
        raise ValueError(folder)
    if any(line.endswith((' unsync',' step')) for line in lines if line.startswith('EV ')):
        raise ValueError(folder)
    tails = {row[1]:int(row[-1]) for row in map(str.split,lines) if row[:1] == ['O02']}
    return pushes, pops, second, full, wire, [tails[k] for k in ('u6m','n6m','s6m')]


def main(top, work):
    work.mkdir()
    build(top, work)
    cases = [(phase, pause, early) for phase in (8,21) for pause,early in [(0,1),(1,0),(1,1),(1,3)]]
    jobs = [(work,*case,count) for case in cases for count in (2,1)]
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(run, jobs))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns pause early_count second_writes full_cycles push5_two_ns push5_one_ns delay_cycles same_pops same_tx ref_u6m_tail ref_n6m_tail ref_s6m_tail'.split())
    for case, ref, trial in zip(cases, results[::2], results[1::2], strict=True):
        phase, pause, early = case
        push, pop, second, full, wire, tails = ref
        other, read, writes, occupied, out, _ = trial
        delta = other[4][0]-push[4][0]
        if read != pop or wire != out:
            raise ValueError(f'changed reads or MII trace in {case}')
        if writes or occupied or push[:4]+push[5:] != other[:4]+other[5:] or delta%20:
            raise ValueError(case)
        if pause and early:
            if second != 1 or full != delta//20 or delta <= 0 or push[4][2] != 6:
                raise ValueError(case)
        elif second or full or delta:
            raise ValueError(case)
        writer.writerow([*case,second,full,push[4][0],other[4][0],delta//20,int(read==pop),int(wire==out),*tails])


if __name__ == '__main__':
    main(*map(lambda x: Path(x).resolve(),sys.argv[1:]))
