#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Expose the latest Arty UART snapshot for Prometheus without touching the network datapath."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys
import threading
import time

from uart_load import COUNTERS, XLEAVE, REJECTS, RECORDS, snapshots


class Telemetry:
    def __init__(self):
        self.lock = threading.Lock()
        self.latest = None

    def ingest(self, line):
        parsed = next(snapshots([line]), None)
        if parsed is None:
            return False
        with self.lock:
            self.latest = (time.monotonic(), parsed)
        return True

    def metrics(self):
        with self.lock:
            latest = self.latest
        age = time.monotonic() - latest[0] if latest else float("inf")
        output = [f"glaucide_uart_up {int(age < 5)}"]
        if not latest or age >= 5:
            return "\n".join(output) + "\n"
        _, (_, phy, flags, counts, samples) = latest
        output.extend((f"glaucide_uart_snapshot_age_seconds {age:.3f}",
                       f"glaucide_phy_status {int(phy)}",
                       f"glaucide_synced {(flags >> 20) & 1}",
                       f"glaucide_servo_synced {(flags >> 19) & 1}",
                       f"glaucide_servo_state {(flags >> 21) & 7}",
                       f"glaucide_empty_selection_count_saturated {(flags >> 28) & 7}",
                       f"glaucide_servo_loss_count_saturated {(flags >> 26) & 3}",
                       f"glaucide_sync_loss_count_saturated {(flags >> 24) & 3}"))
        for name, value in zip((*COUNTERS, *XLEAVE, *REJECTS), counts):
            output.append(f"glaucide_{name}_total {value}")
        for stage, names in RECORDS:
            if stage not in samples:
                continue
            sample = samples[stage]
            labels = f'stage="{stage}",peer="{sample["peer"]}"'
            output.append(f"glaucide_sample_valid{{{labels}}} {sample['valid']}")
            output.append(f"glaucide_sample_sequence{{{labels}}} {sample['seq']}")
            if sample["valid"]:
                for name in names:
                    output.append(f"glaucide_sample_{name}_seconds{{{labels}}} {sample[name] / 1e9}")
        diag = samples.get("diagnostic", {})
        if diag:
            for peer in range(4):
                for name in ("epoch", "valid", "reach", "stratum", "leap", "age_seconds"):
                    value = diag[f"peer{peer}_{name}"]
                    if value is not None:
                        output.append(f'glaucide_peer_{name}{{peer="{peer}"}} {value}')
            for name in ("epoch", "valid", "peer"):
                output.append(f"glaucide_selected_{name} {diag[f'selected_{name}']}")
        sfd = samples.get("sfd")
        if sfd is not None:
            output.append(f"glaucide_sfd_latency_sequence {sfd['seq']}")
            output.append(f"glaucide_sfd_latency_invalid_total {sfd['invalid']}")
            for i, word in enumerate(sfd["words"]):
                output.append(f'glaucide_sfd_latency_word{{slot="{i}"}} {word}')
        return "\n".join(output) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="serial device, e.g. COM4 or /dev/ttyUSB1; default stdin")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--listen", type=int, default=9812)
    args = parser.parse_args()
    telemetry = Telemetry()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/metrics":
                self.send_error(404)
                return
            body = telemetry.metrics().encode("ascii")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer((args.bind, args.listen), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            if args.port:
                import serial
                uart = serial.Serial(baudrate=115200, timeout=1)
                uart.port = args.port
                uart.dtr = False
                uart.rts = False
                try:
                    uart.open()
                    while True:
                        telemetry.ingest(uart.readline().decode("ascii", errors="replace"))
                finally:
                    uart.close()
            else:
                for line in sys.stdin:
                    telemetry.ingest(line)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
