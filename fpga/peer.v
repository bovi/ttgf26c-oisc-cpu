// SPDX-License-Identifier: Apache-2.0
`default_nettype none

// Board B emulates the 8 KiB of byte-mode SPI RAM addressed by the CPU.
module peer (
    input wire clk, spi_sck, spi_mosi, spi_cs_n,
    output wire spi_miso
);
    // The two sticks have independent oscillators. Sample the slower SPI bus
    // in the peer's 12 MHz domain and detect edges on the synchronized clock.
    reg [2:0] sck = 0;
    reg [1:0] cs_n = 2'b11, mosi = 0;
    always @(posedge clk) begin
        sck <= {sck[1:0], spi_sck};
        cs_n <= {cs_n[0], spi_cs_n};
        mosi <= {mosi[0], spi_mosi};
    end
    wire rising = sck[1] && !sck[2];
    wire falling = !sck[1] && sck[2];

    reg [5:0] bit_count = 0;
    reg [15:0] shift;
    wire [15:0] received = {shift[14:0], mosi[1]};
    reg read_cmd = 0, write_cmd = 0;
    reg [12:0] address;
    reg [7:0] memory [0:8191];
    reg [7:0] read_data;
    reg miso_bit;

    // Synchronous read and write ports infer the HX1K's 16 block RAMs.
    always @(posedge clk) begin
        read_data <= memory[address];
        if (!cs_n[1] && rising && write_cmd && bit_count == 31)
            memory[address] <= received[7:0];
    end

    always @(posedge clk) begin
        if (cs_n[1]) begin
            bit_count <= 0;
            read_cmd <= 0;
            write_cmd <= 0;
            miso_bit <= 0;
        end else if (rising && bit_count < 32) begin
            shift <= received;
            bit_count <= bit_count + 1'b1;
            case (bit_count)
                7: begin
                    read_cmd <= received[7:0] == 8'h03;
                    write_cmd <= received[7:0] == 8'h02;
                end
                23: begin
                    address <= received[12:0];
                    if (received[15:13] != 0) begin
                        read_cmd <= 0;
                        write_cmd <= 0;
                    end
                end
            endcase
        end else if (falling && bit_count >= 24 && bit_count < 32) begin
            miso_bit <= read_data[7 - bit_count[2:0]];
        end
    end

    assign spi_miso = (!spi_cs_n && read_cmd) ? miso_bit : 1'bz;
endmodule
