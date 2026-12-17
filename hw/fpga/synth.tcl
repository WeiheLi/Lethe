# Out-of-context synthesis, placement and routing of vigil_core on a Kintex
# UltraScale+ XCKU5P (Vivado 2024.2).
#   vivado -mode batch -source synth.tcl -tclargs ADDR_W PERIOD_NS OUTDIR TS_W P_W CLAMP [PLACE_DIRECTIVE] [ROUTE_DIRECTIVE]
# Vigil:   TS_W 16, P_W 16, CLAMP 0;   Vigil-B (W = 400, rho = 2): TS_W 10, P_W 9, CLAMP 1021.
# The table holds 2 * 2^ADDR_W buckets; the paper's sizes are ADDR_W 9 to 13.
set part   xcku5p-ffvb676-2-e
set addr_w [lindex $argv 0]
set period [lindex $argv 1]
set outdir [lindex $argv 2]
set ts_w   [lindex $argv 3]
set p_w    [lindex $argv 4]
set clamp  [lindex $argv 5]
set pdir   [lindex $argv 6]
set rdir   [lindex $argv 7]
if {$pdir eq ""} { set pdir Default }
if {$rdir eq ""} { set rdir Default }

file mkdir $outdir
create_project -in_memory -part $part
set here [file dirname [file normalize [info script]]]
read_verilog $here/vigil_core.v
synth_design -top vigil_core -part $part -mode out_of_context \
             -generic ADDR_W=$addr_w -generic TS_W=$ts_w -generic P_W=$p_w -generic CLAMP=$clamp

create_clock -name clk -period $period [get_ports clk]
set_input_delay  -clock clk 0.5 [get_ports {in_valid rst win_tick}]
set_input_delay  -clock clk 0.5 [get_ports in_id*]
set_output_delay -clock clk 0.5 [get_ports {ra_* rb_* slot_start scan_busy}]

opt_design
place_design -directive $pdir
phys_opt_design
route_design -directive $rdir

set wns [get_property SLACK [lindex [get_timing_paths -max_paths 1 -setup] 0]]
set fmax [expr {1000.0 / ($period - $wns)}]
report_utilization -file $outdir/util.rpt
report_timing_summary -file $outdir/timing.rpt
set fh [open $outdir/result.txt w]
puts $fh "addr_w $addr_w ts_w $ts_w p_w $p_w clamp $clamp buckets [expr {2 * (1 << $addr_w)}]"
puts $fh "target_ns $period wns_ns $wns fmax_mhz [format %.1f $fmax]"
close $fh
puts "DONE wns=$wns fmax=[format %.1f $fmax]"
exit
