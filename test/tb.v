`default_nettype none
`timescale 1ns / 1ps

module tb ();

  // Dump the signals to a FST file. You can view it with gtkwave or surfer.
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end

  reg clk;
  reg rst_n;
  reg ena;
  reg [7:0] ui_in;
  reg [7:0] uio_in;
  wire [7:0] uo_out;
  wire [7:0] uio_out;
  wire [7:0] uio_oe;

  // Digital pin timing, Microchip 23LC512 Table 1-2 and Figures 1-2/1-3.
  // Check the extended-temperature minima at the simulated tile ports.
  wire ram_sck = uio_out[2];
  wire ram_mosi = uio_out[1];
  wire ram_cs_n = uio_out[3];
  realtime last_select, last_deselect, last_rising_sck, last_falling_sck, last_mosi;

  always @(negedge ram_cs_n) begin
    if (rst_n && last_deselect > 0 && $realtime - last_deselect < 32)
      $fatal(1, "SRAM CS disable time below 32 ns");
    last_select = $realtime;
  end
  always @(posedge ram_cs_n) begin
    if (rst_n && last_rising_sck > 0 && $realtime - last_rising_sck < 50)
      $fatal(1, "SRAM CS hold after last rising SCK below 50 ns");
    last_deselect = $realtime;
  end
  always @(posedge ram_sck) begin
    if (rst_n && !ram_cs_n) begin
      if ($realtime - last_select < 32 || $realtime - last_falling_sck < 32)
        $fatal(1, "SRAM CS setup or SCK low time below 32 ns");
      if ($realtime - last_mosi < 10)
        $fatal(1, "SRAM MOSI setup below 10 ns");
      last_rising_sck = $realtime;
    end
  end
  always @(negedge ram_sck) begin
    if (rst_n && last_rising_sck > 0 && $realtime - last_rising_sck < 32)
      $fatal(1, "SRAM SCK high time below 32 ns");
    last_falling_sck = $realtime;
  end
  always @(ram_mosi) begin
    if (rst_n && !ram_cs_n && last_rising_sck > 0 && $realtime - last_rising_sck < 10)
      $fatal(1, "SRAM MOSI hold below 10 ns");
    last_mosi = $realtime;
  end
`ifdef GL_TEST
  wire VPWR = 1'b1;
  wire VGND = 1'b0;
`endif

  tt_um_bovi_flipjump user_project (

      // Include power ports for the Gate Level test:
`ifdef GL_TEST
      .VPWR(VPWR),
      .VGND(VGND),
`endif

      .ui_in  (ui_in),    // Dedicated inputs
      .uo_out (uo_out),   // Dedicated outputs
      .uio_in (uio_in),   // IOs: Input path
      .uio_out(uio_out),  // IOs: Output path
      .uio_oe (uio_oe),   // IOs: Enable path (active high: 0=input, 1=output)
      .ena    (ena),      // enable - goes high when design is selected
      .clk    (clk),      // clock
      .rst_n  (rst_n)     // Synchronous active-low reset
  );

endmodule
