// SPDX-License-Identifier: Apache-2.0
#include "Vexact.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>

using Cycle = long long;
constexpr Cycle SECOND = 50000000;
constexpr Cycle TICK = SECOND/64;
constexpr Cycle STOP1 = 6*SECOND + 15*SECOND/100;
constexpr Cycle RESUME1 = 14*SECOND;
constexpr Cycle STOP2 = 70*SECOND;
constexpr Cycle LIMIT = 82*SECOND;
constexpr Cycle DIV = 1<<23;

// Stay clear of clock edges that can schedule work. Stop before every
// service pulse even when there are no outstanding NTP requests.
static Cycle idle(const Vexact &dut, Cycle next, bool running, Cycle resume, Cycle guard) {
    Cycle delta = std::min<Cycle>(TICK - next%TICK, SECOND - dut.age_div);
    delta = std::min<Cycle>(delta, (1<<23) - dut.res_div);
    if (running) delta = std::min<Cycle>(delta, 2*((1<<19) - dut.progress));
    for (auto target : {STOP1,RESUME1,STOP2,resume,LIMIT}) {
        if (next < target) delta = std::min(delta, target-next);
    }
    return delta > guard ? (delta - guard) & ~7LL : 0;
}

// Number of active TX rising edges before NET cycle n. The service
// estimator incorporates each edge three cycles later.
static Cycle tx_edges(Cycle n, Cycle resume) {
    auto count = [](Cycle t) { return t > 0 ? (t+1)/2 : 0; };
    return count(n) - count(n-STOP1) + count(n-RESUME1) - count(n-STOP2) + count(n-resume);
}

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    if (argc != 4) return 1;
    const Cycle resume = std::atoll(argv[2]);
    const Cycle guard = std::atoll(argv[3]);
    if ((resume & 1) || resume < 76*SECOND || resume > 79*SECOND ||
        (guard != 96 && guard != 192)) return 1;
    FILE *f = std::fopen(argv[1], "rb");
    unsigned char na[98];
    if (!f || std::fread(na, 1, sizeof na, f) != sizeof na) return 2;
    std::fclose(f);
    Vexact dut;
    unsigned nibble = 0;
    int ends = 0, edges = 0, age = 0, pending = 0;
    int commits = 0, admissions = 0, frames = 0;
    int left = 0, last_left = 0, held = 0;
    bool first_miss = false;
    Cycle sfd = 0, advert = LIMIT, settle = guard, skipped = 0;
    std::string hex;
    dut.rst = 1;
    dut.clk = dut.net = dut.sync = dut.rx = dut.tx = 0;
    dut.rx_dv = dut.rxd = dut.run_tx = dut.jump = 0;
    dut.eval();
    for (Cycle i = -20; i < LIMIT; ++i) {
        if (i == 0) dut.rst = 0;
        const bool phase = (i & 1) == 0;
        const bool running = (i < STOP1 || i >= RESUME1) && (i < STOP2 || i >= resume);
        if (i >= 0) {
            // Validate the clock and divider phases across every jump.
            const __uint128_t acc = __uint128_t(i) * 2 * dut.increment;
            if (dut.progress != tx_edges(i-3, resume) % (1<<19) ||
                dut.age_div != i%SECOND || dut.res_div != i%(1<<23) ||
                dut.stamp[0] != uint32_t(acc) || dut.stamp[1] != uint32_t(acc>>32) ||
                dut.stamp[2] != uint32_t(acc>>64)) {
                fprintf(stderr, "Clock mismatch at %lld\n", i);
                return 3;
            }
            if (dut.violation || dut.failed || dut.ns_retry || dut.underrun ||
                dut.in_flight != (ends != edges) ||
                (dut.in_flight && (dut.attempts || dut.timer))) return 4;
            // This run has four aliases. Model the counter from requests
            // and the NS transfer/SFD pair, independent of client masks.
            if (dut.left != left || dut.held != held || (dut.request && left)) {
                fprintf(stderr, "Guard mismatch at %lld: saw %d/%d, expected %d/%d\n",
                        i, int(dut.left), int(dut.held), left, held);
                return 8;
            }
            if (last_left != left) {
                printf("LEFT %lld %d\n", i, left);
                last_left = left;
            }
            if (i >= 78*SECOND && dut.lookup_miss && !first_miss) {
                printf("MISS %lld %d %d\n", i, left, held);
                first_miss = true;
            }
            if (dut.request || held) left = 8;
            else if (left && (i+1)%DIV == 0) --left;
            held = ends != edges ? 15 : 0;
            if (age != dut.age) {
                age = dut.age;
                printf("AGE %lld %d\n", i, age);
            }
            if (pending != dut.pending) {
                pending = dut.pending;
                printf("PENDING %lld %d\n", i, pending);
            }
            if (dut.request) printf("REQUEST %lld %d\n", i, int(dut.ix));
            if (dut.opening) printf("OPEN %lld\n", i);
            if (dut.learn) printf("LEARN %lld\n", i);
            if (dut.used) printf("USE %lld %d\n", i, int(dut.stale));
            if (dut.poll) {
                ++admissions;
                printf("POLL %lld %d\n", i, int(dut.ix));
            }
            if (dut.confirmed) printf("STAMP %lld %d\n", i, int(dut.hits));
            if (dut.commit) {
                ++commits;
                printf("COMMIT %lld\n", i * 20);
            }
            if (dut.ns_end) {
                ++admissions;
                ++ends;
                printf("END %lld\n", i);
                if (ends == 3 && !running) advert = (i + 33) & ~1LL;
            }
            if (dut.ns_sfd) {
                if (edges >= ends || nibble < 16) return 5;
                ++edges;
                printf("CONFIRM %lld %d\n", i, int(dut.launch));
            }
            if (i == STOP1 || i == STOP2) printf("PAUSE %lld\n", i);
            if (i == RESUME1 || i == resume)
                printf("RESUME %lld %d %d %d\n", i, int(dut.pending), int(dut.mature), int(dut.depth));
            if (i == advert) printf("INPUT %lld\n", i);
        }
        // SYS rising edges every 10 ns, NET every 20 ns and SYNC/RX/TX
        // every 40 ns. The PHY clocks have a 5 ns offset from NET.
        dut.clk = dut.net = 1;
        dut.sync = phase;
        dut.eval();
        dut.clk = 0;
        if (i >= advert && i < advert + 392) {
            unsigned k = (i-advert)/2;
            dut.rx_dv = 1;
            dut.rxd = (na[k/2] >> ((k & 1)*4)) & 15;
        } else dut.rx_dv = dut.rxd = 0;
        dut.rx = phase;
        dut.tx = phase && running;
        dut.eval();
        if (phase && running && i >= 0) {
            if (dut.tx_en) {
                const char ch = "0123456789abcdef"[dut.txd];
                if ((nibble & 1) == 0) hex += ch;
                else hex.insert(hex.end()-1, ch);
                if (nibble == 15) sfd = i;
                ++nibble;
            } else if (nibble) {
                if (nibble & 1) return 6;
                printf("FRAME %lld %s\n",sfd,hex.c_str());
                ++frames;
                if (hex.size() == 196 && edges <= 2) advert = i + 32;
                nibble = 0;
                hex.clear();
                if (edges == 4) break;
            }
        }
        if (i >= 0 && dut.commit) {
            ++commits;
            printf("COMMIT %lld\n", i * 20 + 10);
        }
        dut.clk = 1;
        dut.net = 0;
        dut.eval();

        if (!dut.scanning || dut.tx_en || dut.armed || commits != admissions ||
            (running && (commits != frames || dut.in_flight || dut.pending || dut.remaining)) ||
            (!running && dut.depth != commits - frames) ||
            (i+1)%TICK <= guard || dut.age_div <= guard || dut.res_div <= guard ||
            (running && dut.progress <= guard) ||
            i+1 == STOP1 || i+1 == RESUME1 || i+1 == STOP2 || i+1 == resume ||
            i == STOP1 || i == RESUME1 || i == STOP2 || i == resume ||
            (advert < LIMIT && i <= advert + 640)) settle = guard;
        const Cycle skip = settle || i < 0 ? 0 : idle(dut, i+1, running, resume, guard);
        if (settle) --settle;
        dut.run_tx = running;
        dut.jump = skip;
        dut.clk = 0;
        dut.eval();
        dut.jump = 0;
        if (skip) {
            settle = 2*guard;
            skipped += skip;
            i += skip;
        }
    }
    dut.final();
    printf("SKIPPED %lld\n", skipped);
    return edges == 4 && admissions == frames ? 0 : 7;
}
