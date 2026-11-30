# Build only the campaign's copied sources; leave archived builds untouched.
if {$argc != 3} {error "Expected generated-source directory, XDC file and space-free work directory"}
set generated [file normalize [lindex $argv 0]]
set xdc [file normalize [lindex $argv 1]]
set work [file normalize [lindex $argv 2]]
file mkdir $work
cd $work
create_project -in_memory -part xc7a100tcsg324-1
set_param general.maxThreads 4
read_verilog [lsort [glob [file join $generated rtl *.v]]]
read_verilog [list [file join $generated cipher.v]]
read_verilog [list [file join $generated dataset_top.v]]
read_xdc [list $xdc]
synth_design -top dataset_top -part xc7a100tcsg324-1
opt_design
place_design
phys_opt_design
route_design
report_utilization -file utilization.rpt
report_utilization -hierarchical -file utilization-hierarchical.rpt
report_timing_summary -file timing-summary.rpt
report_drc -file drc.rpt
set regs [filter [all_registers -cells] {NAME =~ core/*}]
set q [get_pins -of_objects $regs -filter {REF_PIN_NAME == Q || REF_PIN_NAME == QN}]
set d [get_pins -of_objects $regs -filter {REF_PIN_NAME == D}]
if {[llength $q] == 0 || [llength $d] == 0} {error "Missing core register data pins"}
set paths [get_timing_paths -from $q -to $d -delay_type max -max_paths 1 -nworst 1]
if {[llength $paths] != 1} {error "Missing core register path"}
set path [lindex $paths 0]
report_timing -from $q -to $d -delay_type max -max_paths 1 -file core-register-timing.rpt
if {[get_property SLACK $path] < 0} {error "Core setup timing failed"}
if {[get_property SLACK [get_timing_paths -delay_type max -max_paths 1]] < 0} {error "Global setup timing failed"}
if {[get_property SLACK [get_timing_paths -delay_type min -max_paths 1]] < 0} {error "Global hold timing failed"}
set ff [llength [get_cells -hier -filter {IS_PRIMITIVE && REF_NAME =~ FD*}]]
set ram36 [llength [get_cells -hier -filter {IS_PRIMITIVE && REF_NAME =~ RAMB36*}]]
set ram18 [llength [get_cells -hier -filter {IS_PRIMITIVE && REF_NAME =~ RAMB18*}]]
set dsp [llength [get_cells -hier -filter {IS_PRIMITIVE && REF_NAME =~ DSP48*}]]
set util [report_utilization -return_string]
if {![regexp {\|\s*Slice LUTs\s*\|\s*([0-9,]+)} $util match luts]} {error "Cannot extract LUT count"}
set luts [string map {, ""} $luts]
set f [open metrics.json w]
puts $f "\{\"LUT_count\":$luts,\"flip_flop_count\":$ff,\"BRAM_36K_equivalents\":[expr {$ram36 + 0.5*$ram18}],\"DSP_count\":$dsp,\"critical_path_delay_ns\":[get_property DATAPATH_DELAY $path],\"core_setup_slack_ns\":[get_property SLACK $path]\}"
close $f
write_checkpoint -force routed.dcp
write_bitstream -force dataset.bit
