// SPDX-License-Identifier: Apache-2.0
#include "Vexact.h"
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <ctime>
#include <string>

constexpr uint32_t WAIT = 1u << 26;
constexpr uint32_t PAUSE = 16;
constexpr uint32_t LIMIT = WAIT + 8192;

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    Vexact dut;
    const int release = argc > 1 ? std::atoi(argv[1]) : int(WAIT + 512);
    if (release < int(PAUSE) || release > int(WAIT + 512) || (release & 1)) return 1;
    const auto start = clock();
    unsigned frames = 0, nibble = 0, sfd = 0;
    std::string hex;
    dut.rst = 1;
    dut.clk = dut.net = dut.sync = dut.rx = dut.tx = 0;
    dut.eval();
    for (int i = -20; i < int(LIMIT); ++i) {
        if (i == 0) dut.rst = 0;
        const bool paused = i >= int(PAUSE) && i < release;
        const bool phase = (i & 1) == 0;
        if (i >= 0) {
            if (dut.commit) printf("COMMIT %d\n", i * 20);
            if (dut.ns_end) printf("END %d\n", i);
            if (dut.ns_retry) printf("RETRY %d %u\n", i, unsigned(dut.timer));
            if (dut.opening) printf("OPEN %d\n", i);
            if (dut.underrun) return 2;
            if (i == 100000 || i == 1000000 || (i & 0x7fffff) == 0) {
                fprintf(stderr, "progress %d %.3fs\n", i, double(clock()-start)/CLOCKS_PER_SEC);
                fflush(stdout);
            }
        }
        // SYS rising edges every 10 ns, NET every 20 ns and SYNC/RX/TX
        // every 40 ns. The PHY clocks have a 5 ns offset from NET.
        dut.clk = dut.net = 1;
        dut.sync = phase;
        dut.eval();
        dut.clk = 0;
        dut.rx = phase;
        dut.tx = phase && !paused;
        dut.eval();
        if (phase && !paused && i >= 0) {
            if (dut.tx_en) {
                const char ch = "0123456789abcdef"[dut.txd];
                if ((nibble & 1) == 0) hex += ch;
                else hex.insert(hex.end()-1, ch);
                if (nibble == 15) sfd = i;
                ++nibble;
            } else if (nibble) {
                if (nibble & 1) return 3;
                printf("FRAME %u %s\n",sfd,hex.c_str());
                ++frames;
                nibble = 0;
                hex.clear();
                if (frames == 2) break;
            }
        }
        if (i >= 0 && dut.commit) printf("COMMIT %d\n", i * 20 + 10);
        dut.clk = 1;
        dut.net = 0;
        dut.eval();
        dut.clk = 0;
        dut.eval();
    }
    dut.final();
    printf("PAUSE %u %u\n", PAUSE, unsigned(release));
    return frames == 2 ? 0 : 4;
}
