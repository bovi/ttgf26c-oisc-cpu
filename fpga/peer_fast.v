// SPDX-License-Identifier: Apache-2.0
`default_nettype none

// 12 MHz CPU qualification: B samples the 6 MHz SPI bus at 96 MHz.
module peer_fast (
    input wire clk, spi_sck, spi_mosi, spi_cs_n,
    output wire spi_miso
);
    wire peer_clk, locked;
    SB_PLL40_CORE #(
        .FEEDBACK_PATH("SIMPLE"), .DIVR(4'd0), .DIVF(7'd63),
        .DIVQ(3'd3), .FILTER_RANGE(3'd1)
    ) pll (
        .REFERENCECLK(clk), .PLLOUTGLOBAL(peer_clk), .LOCK(locked),
        .RESETB(1'b1), .BYPASS(1'b0)
    );

    reg [1:0] ready = 0;
    always @(posedge peer_clk or negedge locked) begin
        if (!locked) ready <= 0;
        else ready <= {ready[0], 1'b1};
    end

    peer ram(.clk(peer_clk), .spi_cs_n(spi_cs_n || !ready[1]),
             .spi_sck(spi_sck), .spi_mosi(spi_mosi), .spi_miso(spi_miso));
endmodule
