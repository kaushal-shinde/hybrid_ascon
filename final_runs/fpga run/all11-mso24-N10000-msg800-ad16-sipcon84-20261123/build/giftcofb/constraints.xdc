# Digilent Nexys A7-100T Master XDC pin assignments.
# https://github.com/Digilent/digilent-xdc/blob/master/Nexys-A7-100T-Master.xdc
set_property -dict {PACKAGE_PIN E3 IOSTANDARD LVCMOS33} [get_ports clk100mhz]
create_clock -name sys_clk -period 10.000 [get_ports clk100mhz]
set_property -dict {PACKAGE_PIN C12 IOSTANDARD LVCMOS33} [get_ports reset_n]
# USB-UART: FPGA receives on C4 and transmits on D4.
set_property -dict {PACKAGE_PIN C4 IOSTANDARD LVCMOS33} [get_ports uart_rx]
set_property -dict {PACKAGE_PIN D4 IOSTANDARD LVCMOS33} [get_ports uart_tx]
set_property -dict {PACKAGE_PIN C17 IOSTANDARD LVCMOS33} [get_ports trigger_out]
set_property -dict {PACKAGE_PIN D18 IOSTANDARD LVCMOS33} [get_ports reference_clk]
set_false_path -from [get_ports reset_n]
set_false_path -from [get_ports uart_rx]
# UART is asynchronous; JA outputs are observed externally, not returned to FPGA.
# Outputs are driven by the generated 10 MHz domain, not the 100 MHz oscillator.
# Model the observation boundary against that domain; external ADC phase is calibrated separately.
set_output_delay -clock [get_clocks -of_objects [get_pins clock_manager/CLKOUT0]] 0 [get_ports {uart_tx trigger_out reference_clk}]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
