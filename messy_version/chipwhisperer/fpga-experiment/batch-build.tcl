# vivado -mode batch -source dataset-generation/fpga/build.tcl -tclargs ascon /tmp/ascon-dataset-build
set benchmark_root [file normalize [file dirname [info script]]]
set repo_root [file normalize [file join $benchmark_root .. ..]]
set project_root [file join $repo_root dataset-generation]
set repo_root [file dirname $project_root]
if {$argc != 2} {error "Expected algorithm and space-free output directory"}
set algo [lindex $argv 0]
set work [file normalize [lindex $argv 1]]
if {[regexp {\s} $work]} {error "Vivado output path must not contain spaces"}
set generated [file join $benchmark_root batch build $algo]
set modules [dict create ascon ascon_aead128 sipcon64 sipcon64_aead tinyjambu tinyjambu_lwc xoodyak xoodyak_lwc giftcofb giftcofb_lwc grain grain128aead_lwc sparkle sparkle_lwc elephant elephant_lwc isap isap_lwc photonbeetle photonbeetle_lwc romulus romulus_n_lwc]
if {![dict exists $modules $algo]} {error "Unknown algorithm"}
file mkdir $work
file copy -force [file join $generated sources.json] [file join $work sources.json]
cd $work
create_project -in_memory -part xc7a100tcsg324-1
set_param general.maxThreads 4
read_verilog [glob [file join $generated rtl *.v]]
read_verilog [list [file join $generated cipher.v]]
read_verilog [list [file join $generated dataset_top.v]]
read_xdc [list [file join $project_root fpga constraints nexys-a7-100t.xdc]]
set stage_file [open build-stage.txt w]; puts $stage_file synthesis; close $stage_file
synth_design -top dataset_top -part xc7a100tcsg324-1
write_checkpoint -force synthesized.dcp
opt_design
set stage_file [open build-stage.txt w]; puts $stage_file placement; close $stage_file
place_design
write_checkpoint -force placed.dcp
phys_opt_design
set stage_file [open build-stage.txt w]; puts $stage_file routing; close $stage_file
route_design
report_timing_summary -file timing.rpt
report_utilization -file utilization.rpt
report_utilization -hierarchical -file utilization-hierarchical.rpt
report_timing -delay_type max -max_paths 10 -file critical-paths.rpt
# Restrict cipher timing to synchronous register data paths, excluding JA2 and reset.
set core_regs [filter [all_registers -cells] {NAME =~ core/*}]
set core_outputs [get_pins -of_objects $core_regs -filter {REF_PIN_NAME == Q || REF_PIN_NAME == QN}]
set core_inputs [get_pins -of_objects $core_regs -filter {REF_PIN_NAME == D}]
if {[llength $core_outputs] == 0 || [llength $core_inputs] == 0} {error "Missing core data pins"}
report_timing -from $core_outputs -to $core_inputs -delay_type max -max_paths 1 -file core-register-timing.rpt

report_drc -file drc.rpt
if {[get_property SLACK [get_timing_paths -delay_type max -max_paths 1]] < 0} {error "Setup timing failed"}
if {[get_property SLACK [get_timing_paths -delay_type min -max_paths 1]] < 0} {error "Hold timing failed"}
write_checkpoint -force routed.dcp
set stage_file [open build-stage.txt w]; puts $stage_file bitstream; close $stage_file
write_bitstream -force dataset.bit
file copy -force dataset.bit [file join $generated dataset.bit]

# Bind provenance to the completed bitstream, not merely generated sources.
set digest [string range [exec sha256sum dataset.bit] 0 63]
file copy -force sources.json [file join $generated built-sources.json]
set stamp [open [file join $generated bitstream.sha256] w]
puts $stamp $digest
close $stamp

set stage_file [open build-stage.txt w]; puts $stage_file complete; close $stage_file
