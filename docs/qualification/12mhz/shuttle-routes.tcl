# Run from a scratch directory with the environment described in shuttle-routes.md.
set run $::env(RUN_DIR)
set macro $::env(MACRO_DIR)
set pdk [file join $::env(PDK_ROOT) gf180mcuD libs.ref]
set rc $::env(RC)
set proxy [expr {$::env(MODEL) eq "proxy"}]
set corners [dict create ff {ff_n40C_3v60 ff_n40C_3v63} \
                        tt {tt_025C_3v30 tt_025C_3v30} \
                        ss {ss_125C_3v00 ss_125C_2v97}]
lassign [dict get $corners $::env(PVT)] std_corner io_corner
foreach {library corner} [list gf180mcu_fd_sc_mcu7t5v0 $std_corner gf180mcu_ocd_io $io_corner] {
    read_liberty [file join $pdk $library lib ${library}__${corner}.lib]
}
foreach module {tt_ctrl tt_mux tt_um_all} {
    read_verilog [file join $macro verilog $module.v]
}
set top [file join $run final nl tt_gf_wrapper.nl.v]
if {$proxy} {
    # Only the three temporary IE ties change in the comparison netlist.
    set input [open $top r]
    set netlist [read $input]
    close $input
    foreach pad {38 39 40} {
        set marker [format {\gpio[%d].gpio_I.genblk1.pad_I  (} $pad]
        set start [string first $marker $netlist]
        set end [string first {));} $netlist $start]
        if {$start < 0 || $end < 0} { error "Missing GPIO $pad" }
        set instance [string range $netlist $start $end]
        set ie_high {.IE(\gpio[0].gpio_I.k_one )}
        if {[string first $ie_high $instance] < 0} { error "Unexpected IE on GPIO $pad" }
        set instance [string map [list $ie_high {.IE(\gpio[0].gpio_I.k_zero )}] $instance]
        set netlist [string replace $netlist $start $end $instance]
    }
    set temp [file tempfile tmpnet]
    puts -nonewline $temp $netlist
    close $temp
    read_verilog $tmpnet
    file delete $tmpnet
} else {
    read_verilog $top
}
link_design tt_gf_wrapper
read_spef [file join $run final spef $rc tt_gf_wrapper.$rc.spef]
foreach branch {0 1 3 6 8 9 11 13 14 16 17 18 19} {
    read_spef -path [format {top_I.branch[%d].check_mask.mux_I} $branch] \
        [file join $macro spef tt_mux.$rc.spef]
}
read_spef -path top_I.ctrl_I [file join $macro spef tt_ctrl.$rc.spef]
source $::env(SHUTTLE_SDC)

proc report_range {name starts ends} {
    set_max_delay -from $starts -to $ends 12.5
    set_min_delay -from $starts -to $ends 0
    foreach mode {min max} {
        puts "MEASURE $name $mode"
        report_checks -from $starts -to $ends -path_delay $mode -digits 6
    }
}
set miso [get_ports {pad_raw[37]}]
set inputs [get_pins "*.tt_um_I/buf_in_uio_in_0/I"]
if {[llength $inputs] != 47} { error "Expected 47 MISO site endpoints" }
report_range MISO $miso $inputs
foreach {name pad bit} {MOSI 38 1 SCK 39 2 CS 40 3} {
    set inst [format {gpio[%d].gpio_I.genblk1.pad_I} $pad]
    set_case_analysis one [get_pins $inst/OE]
    set starts [get_pins [format {*.tt_um_I/buf_out_uio_out_%d/Z} $bit]]
    if {[llength $starts] != 47} { error "Expected 47 $name site outputs" }
    if {$proxy} {
        set ends [get_ports [format {pad_raw[%d]} $pad]]
    } else {
        set ends [get_pins $inst/A]
    }
    report_range $name $starts $ends
}
if {$rc eq "max" && $::env(PVT) eq "ss" && !$proxy} {
    foreach slew {2 5 10 20} {
        set_input_transition $slew $miso
        puts "MISO_SLEW_NS $slew"
        report_checks -from $miso -to $inputs -digits 6
    }
}
