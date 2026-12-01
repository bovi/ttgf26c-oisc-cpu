// SPDX-License-Identifier: Apache-2.0
`default_nettype none

// One mode-0, MSB-first 23LC512 transaction per byte. The 16-bit wire
// address makes this work with both byte-mode SRAM and spi-ram-emu.
module spi_ram_byte (
    input wire clk, rst_n, request, write_en,
    input wire [12:0] address,
    input wire [7:0] write_data,
    input wire miso,
    output wire mosi, cs_n,
    output reg sck,
    output wire complete,
    output wire [7:0] read_data
);
    localparam IDLE = 2'd0, TRANSFER = 2'd1, GAP = 2'd2;
    reg [1:0] state;
    reg [4:0] count;
    reg [31:0] shift;

    assign cs_n = state != TRANSFER;
    assign mosi = shift[31];
    assign read_data = shift[7:0];
    assign complete = state == GAP && count == 0;

    always @(posedge clk) begin
        if (!rst_n) begin
            state <= IDLE;
            sck <= 0;
            count <= 0;
            shift <= 0;
        end else case (state)
            IDLE: if (request) begin
                shift <= {7'b0000001, !write_en, 3'b000, address, (write_en ? write_data : 8'h00)};
                count <= 31;
                state <= TRANSFER;
            end
            TRANSFER: begin
                sck <= !sck;
                // Mode 0 samples on the rising edge. Keep MOSI stable there,
                // then shift on the falling edge using the sampled MISO.
                if (sck) begin
                    shift <= {shift[30:0], sampled_miso};
                    count <= count - 1'b1;
                    if (count == 0) begin
                        state <= GAP;
                        count <= 7;
                    end
                end
            end
            GAP: begin
                count <= count - 1'b1;
                if (count == 0) state <= IDLE;
            end
            default: state <= IDLE;
        endcase
    end

    reg sampled_miso;
    always @(posedge clk)
        if (state == TRANSFER && !sck) sampled_miso <= miso;
endmodule
