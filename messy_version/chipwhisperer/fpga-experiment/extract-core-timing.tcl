set output_root [lindex $argv 0]
set fh [open [file join $output_root core-timing.csv] w]
puts $fh "algorithm,core_register_path_ns,startpoint,endpoint"
foreach algorithm {ascon sipcon64 tinyjambu xoodyak giftcofb grain sparkle elephant isap photonbeetle romulus} {
 open_checkpoint [file join /tmp/nexys-batch-build $algorithm routed.dcp]
 set regs [filter [all_registers -cells] {NAME =~ core/*}]
 if {[llength $regs] == 0} {error "No core registers for $algorithm"}
 set outputs [get_pins -of_objects $regs -filter {REF_PIN_NAME == Q || REF_PIN_NAME == QN}]
 set inputs [get_pins -of_objects $regs -filter {REF_PIN_NAME == D}]
 if {[llength $outputs] == 0 || [llength $inputs] == 0} {error "No register data pins for $algorithm"}
 set paths [get_timing_paths -from $outputs -to $inputs -delay_type max -max_paths 1 -nworst 1]
 if {[llength $paths] != 1} {error "No core register path for $algorithm"}
 set path [lindex $paths 0]
 report_timing -from $outputs -to $inputs -delay_type max -max_paths 1 -file [file join $output_root ${algorithm}-core-timing.rpt]
 puts $fh "$algorithm,[get_property DATAPATH_DELAY $path],[get_property STARTPOINT_PIN $path],[get_property ENDPOINT_PIN $path]"
 flush $fh
 close_design
}
close $fh
