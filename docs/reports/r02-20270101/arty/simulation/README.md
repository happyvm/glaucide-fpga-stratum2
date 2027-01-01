# R02 · NTP load in simulation

**Both split-clock France builds returned all 768 requests at stratum 2**, including 384 AES-CMAC replies. Compact and SFD telemetry produced identical monitored events across 80 scenarios. Each emitted 53,380 Ethernet frames including control traffic. All 64 [S01 reference rows](../../../s01-turn-20270101/locked/latency.csv) matched the post-change results. The largest absolute difference between T3 and the simulated TX start-of-frame delimiter (SFD) was **43.591 ns**.

| Scenario | Replies per build | RX SFD to TX SFD p95 | Median RX SFD to commit | Median commit to TX SFD |
|---|---:|---:|---:|---:|
| Spaced requests, 80 µs additional gap | 64 | 18.457 µs | 13.403 µs | 0.870 µs |
| Back-to-back requests, 12-byte gap | 64 | 18.457 µs | 13.403 µs | 2.599 µs |
| One full-size ICMP echo before each request | 64 | 123.057 µs | 13.403 µs | 109.640 µs |
| Prefilled TX queue and three control frames | 64 | 521.788 µs | 121.238 µs | 381.285 µs |
| S01 prefilled queue, one request type per run | 512 | 508.366 µs | 120.038 µs | 381.526 µs |

With large echoes, most of the extra delay occurs **after commit**. With the prefilled queue, both stages take longer. The [aggregates](results.csv) use nanoseconds and nearest-rank p95. Each `all` row combines the four request types. Stage medians are computed independently for each set of replies.

## Scope

The [bench](campaign.py) drives 100 Mbit/s MII with TX clock offsets of 1, 8, 19 and 30 ns. Each mixed run repeats plain IPv4, signed IPv6, signed IPv4 and plain IPv6 four times. The busy case first sends 770 Neighbor Solicitations, then inserts ARP and both ICMP echo families between two groups of eight requests. This synthetic backlog is a stress case. These short runs establish neither sustained throughput nor a worst-case bound.

The testbench starts with the [servo locked](../../../s01-turn-20270101/locked.svh) and disables IPv6 duplicate address detection in simulation. The [checker](../../../s01-turn-20270101/measure.py) compares frame checksums, UDP checksums, request identifiers, signatures and timestamps. Measurements exclude the external PHY, host and network. Seven separate Rust checks passed, including cold acquisition, 128 alternating IPv4/IPv6 replies at MII line rate and timestamp checks under ICMP load.

## Offline replay

From the repository root, set `KEYS` to the private R02 test fixture used for the [input manifest](../../icmp4/inputs.sha256). Exact regeneration requires that fixture, cached Rust dependencies, Bash, Tcl, Python 3.10+, OpenSSL 3, GNU build tools and Verilator (tested with 5.048). Keep the generated work directory private.

```bash
bash docs/reports/r02-20270101/arty/simulation/replay.sh
```

The [script](replay.sh) regenerates the designs, checks their hashes, compares both event logs, checks the CSV and runs the seven Rust cases. It uses no Vivado, physical board or network traffic.
