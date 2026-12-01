// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module tt_um_bovi_flipjump (
    input wire [7:0] ui_in, uio_in,
    output wire [7:0] uo_out, uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    localparam BOOT = 0, LOAD = 1, LOAD_RELEASE = 2,
               WORD_LOW = 3, WORD_HIGH = 4, WORD_EXTRA = 5, ALIGN = 6,
               DECODE = 7, INPUT_READ = 8, INPUT_WRITE = 9,
               FLIP_READ = 10, FLIP_WRITE = 11, HALT = 12, LOAD_WRITE = 13;

    reg [3:0] state;
    reg [15:0] pc, operand, flip_addr;
    reg [12:0] cursor;
    reg [7:0] scratch;
    reg [2:0] shifts;
    reg reading_jump;
    reg out_bit, out_valid, in_taken;

    // Loader handshake inputs are held until acknowledged by the host.
    reg [1:0] load_sync, valid_sync;
    always @(posedge clk) begin
        load_sync <= {load_sync[0], uio_in[4]};
        valid_sync <= {valid_sync[0], uio_in[5]};
    end
    wire loading = load_sync[1];
    wire valid = valid_sync[1];
    wire ready = state == LOAD;
    wire out_address = flip_addr[15:1] == 15'd16;
    wire [15:0] flip_offset = flip_addr - pc;

    wire ram_done, cs_n, sck, mosi;
    wire [7:0] ram_data;
    reg ram_request, ram_write;
    reg [12:0] ram_addr;
    reg [7:0] ram_wdata;
    always @* begin
        ram_request = 1;
        ram_write = 0;
        ram_addr = cursor;
        ram_wdata = scratch;
        case (state)
            LOAD_WRITE: ram_write = 1;
            WORD_LOW, WORD_HIGH, WORD_EXTRA: ram_addr = cursor;
            INPUT_READ, INPUT_WRITE: begin
                ram_addr = 13'd6; // byte containing input bit 53
                ram_write = state == INPUT_WRITE;
            end
            FLIP_READ, FLIP_WRITE: begin
                ram_addr = flip_addr[15:3];
                ram_write = state == FLIP_WRITE;
            end
            default: ram_request = 0;
        endcase
    end

    spi_ram_byte ram (
        .clk(clk), .rst_n(rst_n), .request(ram_request),
        .write_en(ram_write), .address(ram_addr), .write_data(ram_wdata),
        .miso(uio_in[0]), .mosi(mosi), .cs_n(cs_n), .sck(sck),
        .complete(ram_done), .read_data(ram_data)
    );

    assign uio_out = {4'b0, cs_n, sck, mosi, 1'b0};
    assign uio_oe = ena ? 8'h0e : 8'h00;
    assign uo_out = {3'b0, ready, in_taken, state == HALT, out_valid, out_bit};
    wire _unused = &{1'b0, uio_in[7:6], uio_in[3:1]};

    always @(posedge clk) begin
        out_valid <= 0;
        in_taken <= 0;
        if (!rst_n) begin
            state <= BOOT;
            pc <= 0;
            cursor <= 0;
            reading_jump <= 0;
            out_bit <= 0;
        end else case (state)
            BOOT: state <= loading ? LOAD : WORD_LOW;
            LOAD: begin
                if (loading && valid) begin
                    scratch <= ui_in;
                    state <= LOAD_WRITE;
                end else if (!loading && !valid) begin
                    cursor <= 0;
                    state <= WORD_LOW;
                end
            end
            LOAD_WRITE: if (ram_done) begin
                cursor <= cursor + 1'b1;
                state <= LOAD_RELEASE;
            end
            LOAD_RELEASE: if (!valid) state <= LOAD;
            WORD_LOW: if (ram_done) begin
                operand[7:0] <= ram_data;
                cursor <= cursor + 1'b1;
                state <= WORD_HIGH;
            end
            WORD_HIGH: if (ram_done) begin
                operand[15:8] <= ram_data;
                cursor <= cursor + 1'b1;
                state <= pc[2:0] == 0 ? DECODE : WORD_EXTRA;
            end
            WORD_EXTRA: if (ram_done) begin
                scratch <= ram_data;
                shifts <= pc[2:0];
                state <= ALIGN;
            end
            ALIGN: begin
                {scratch, operand} <= {1'b0, scratch, operand[15:1]};
                shifts <= shifts - 1'b1;
                if (shifts == 1) state <= DECODE;
            end
            DECODE: if (!reading_jump) begin
                flip_addr <= operand;
                // The upstream interpreter refreshes bit 53 when the
                // instruction spans it, after fetching its first word.
                state <= (pc >= 22 && pc <= 53) ? INPUT_READ : FLIP_READ;
            end else begin
                pc <= operand;
                cursor <= operand[15:3];
                reading_jump <= 0;
                if (operand < 32 || (operand == pc && flip_offset >= 32))
                    state <= HALT;
                else
                    state <= WORD_LOW;
            end
            INPUT_READ: if (ram_done) begin
                scratch <= {ram_data[7:6], ui_in[0], ram_data[4:0]};
                in_taken <= 1;
                state <= INPUT_WRITE;
            end
            INPUT_WRITE: if (ram_done) state <= FLIP_READ;
            FLIP_READ: if (ram_done) begin
                scratch <= ram_data ^ (8'h01 << flip_addr[2:0]);
                state <= FLIP_WRITE;
            end
            FLIP_WRITE: if (ram_done) begin
                if (out_address) begin
                    out_bit <= flip_addr[0];
                    out_valid <= 1;
                end
                // Read the jump word *after* writeback. The bit we just
                // flipped can be in this very instruction's jump operand.
                cursor <= pc[15:3] + 13'd2;
                reading_jump <= 1;
                state <= WORD_LOW;
            end
            default: state <= HALT;
        endcase
    end
endmodule
