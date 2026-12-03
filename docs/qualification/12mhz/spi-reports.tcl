puts "%OL_CREATE_REPORT spi-io.rpt"
foreach {label port} {mosi {uio_out[1]} sck {uio_out[2]} csn {uio_out[3]}} {
    foreach sense {rise fall} {
        foreach mode {min max} {
            puts "SPI_PORT $label $sense $mode"
            report_checks -${sense}_to [get_ports [format {%s} $port]] -path_delay $mode -format full_clock_expanded -digits 6
        }
    }
}
foreach sense {rise fall} {
    foreach mode {min max} {
        puts "SPI_PORT miso $sense $mode"
        report_checks -${sense}_from [get_ports {uio_in[0]}] -path_delay $mode -format full_clock_expanded -digits 6
    }
}
puts "%OL_END_REPORT"
