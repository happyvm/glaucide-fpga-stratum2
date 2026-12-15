# SPDX-License-Identifier: Apache-2.0
# FPGA TX to the onboard FTDI USB-UART receiver (Arty A7-100 Master XDC).
set_property -dict {PACKAGE_PIN D10 IOSTANDARD LVCMOS33} [get_ports debug_uart_tx]
# The external receiver uses asynchronous serial framing.
set_false_path -to [get_ports debug_uart_tx]
