# vivado -mode batch -source .../program.tcl -tclargs BITSTREAM
if {$argc != 1} {error "Expected bitstream path"}
set bitfile [file normalize [lindex $argv 0]]
open_hw_manager
connect_hw_server
open_hw_target
set devices [get_hw_devices -filter {PART =~ "xc7a100t*"}]
if {[llength $devices] != 1} {error "Expected exactly one Nexys A7-100T device"}
set dev [lindex $devices 0]
current_hw_device $dev
refresh_hw_device $dev
set_property PROGRAM.FILE $bitfile $dev
program_hw_devices $dev
close_hw_manager
