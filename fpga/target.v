// SPDX-License-Identifier: Apache-2.0
`default_nettype none

// iCEstick A: the host controls the Tiny Tapeout loader over the FTDI UART.
module target (
    input wire clk, uart_rx_pin, spi_miso,
    output wire uart_tx_pin, spi_sck, spi_mosi, spi_cs_n
);
`ifdef CPU_12MHZ
    wire cpu_clk = clk;
    // The host logic sees the previous CPU edge's registered strobes.
    wire sample = 1'b1;
`else
    reg [2:0] divider = 0;
    reg cpu_clk = 0;
    wire sample = divider == 5 && cpu_clk;
    always @(posedge clk) begin
        if (divider == 5) begin
            divider <= 0;
            cpu_clk <= !cpu_clk;
        end else divider <= divider + 1'b1;
    end
`endif

    reg enabled = 0, reset_n = 0, loading = 0, valid = 0;
    reg [7:0] data = 0;
    wire [7:0] status, pins, enables;
    tt_um_bovi_flipjump cpu (
        .clk(cpu_clk), .rst_n(reset_n), .ena(enabled), .ui_in(data),
        .uio_in({2'b0, valid, loading, 3'b0, spi_miso}),
        .uo_out(status), .uio_out(pins), .uio_oe(enables)
    );
    assign spi_mosi = enables[1] ? pins[1] : 1'bz;
    assign spi_sck  = enables[2] ? pins[2] : 1'bz;
    assign spi_cs_n = enables[3] ? pins[3] : 1'bz;

    wire received;
    wire [7:0] rx_byte;
    reg [31:0] reply;
    reg [2:0] reply_bytes = 0;
    wire tx_busy;
    wire send = reply_bytes != 0 && !tx_busy;
    bench_uart uart (
        .clk(clk), .rx(uart_rx_pin), .rx_valid(received), .rx_data(rx_byte),
        .tx(uart_tx_pin), .tx_start(send), .tx_data(reply[7:0]), .tx_busy(tx_busy)
    );

    localparam COMMAND = 0, RESET_LOADER = 1, WAIT_READY = 2,
               LOAD_DATA = 3, WAIT_CAPTURE = 4, RUN_DATA = 5;
    reg [2:0] state = COMMAND, reset_edges;
    reg [7:0] inputs_taken = 0, outputs_seen = 0, output_bits = 0;

    always @(posedge clk) begin
        if (send) begin
            reply <= reply >> 8;
            reply_bytes <= reply_bytes - 1'b1;
        end

        // Capture each one-cycle CPU strobe once.
        if (sample && reset_n && !loading) begin
            if (status[3]) begin
                data <= data >> 1;
                inputs_taken <= inputs_taken + 1'b1;
            end
            if (status[1]) begin
                if (outputs_seen < 8)
                    output_bits[outputs_seen[2:0]] <= status[0];
                outputs_seen <= outputs_seen + 1'b1;
            end
        end

        case (state)
            COMMAND: if (received) case (rx_byte)
                8'h10: begin
                    enabled <= 1;
                    reset_n <= 0;
                    loading <= 1;
                    valid <= 0;
                    reset_edges <= 5;
                    state <= RESET_LOADER;
                end
                8'h11: state <= LOAD_DATA;
                8'h12: state <= RUN_DATA;
                8'h13: begin
                    reply <= {output_bits, outputs_seen, inputs_taken, status};
                    reply_bytes <= 4;
                end
                8'h14: begin
                    enabled <= 0;
                    reset_n <= 0;
                    loading <= 0;
                    valid <= 0;
                    reply <= 8'ha5;
                    reply_bytes <= 1;
                end
                default: begin
                    reply <= 8'hff;
                    reply_bytes <= 1;
                end
            endcase
            RESET_LOADER: if (sample) begin
                reset_edges <= reset_edges - 1'b1;
                if (reset_edges == 0) begin
                    reset_n <= 1;
                    state <= WAIT_READY;
                end
            end
            WAIT_READY: if (status[4]) begin
                reply <= 8'ha5;
                reply_bytes <= 1;
                state <= COMMAND;
            end
            LOAD_DATA: if (received) begin
                data <= rx_byte;
                valid <= 1;
                state <= WAIT_CAPTURE;
            end
            WAIT_CAPTURE: if (!status[4]) begin
                valid <= 0;
                state <= WAIT_READY;
            end
            RUN_DATA: if (received) begin
                data <= rx_byte;
                inputs_taken <= 0;
                outputs_seen <= 0;
                output_bits <= 0;
                loading <= 0;
                reply <= 8'ha5;
                reply_bytes <= 1;
                state <= COMMAND;
            end
        endcase
    end
endmodule

// 12 MHz / 104 clocks per bit = 115385 baud, 8 data bits, one stop bit.
module bench_uart (
    input wire clk, rx, tx_start,
    input wire [7:0] tx_data,
    output wire tx, tx_busy,
    output reg [7:0] rx_data,
    output reg rx_valid = 0
);
    reg [1:0] rx_sync = 3;
    reg [6:0] rx_timer = 0;
    reg [3:0] rx_bit = 0;
    always @(posedge clk) begin
        rx_sync <= {rx_sync[0], rx};
        rx_valid <= 0;
        if (rx_bit == 0) begin
            if (!rx_sync[1]) begin
                rx_timer <= 51;
                rx_bit <= 1;
            end
        end else if (rx_timer != 0) rx_timer <= rx_timer - 1'b1;
        else begin
            rx_timer <= 103;
            rx_bit <= rx_bit + 1'b1;
            case (rx_bit)
                1: if (rx_sync[1]) rx_bit <= 0; // false start
                10: begin
                    rx_valid <= rx_sync[1];
                    rx_bit <= 0;
                end
                default: rx_data <= {rx_sync[1], rx_data[7:1]};
            endcase
        end
    end

    reg [9:0] tx_shift = 10'h3ff;
    reg [6:0] tx_timer = 0;
    reg [3:0] tx_bits = 0;
    assign tx = tx_shift[0];
    assign tx_busy = tx_bits != 0;
    always @(posedge clk) begin
        if (tx_start && !tx_busy) begin
            tx_shift <= {1'b1, tx_data, 1'b0};
            tx_bits <= 10;
            tx_timer <= 103;
        end else if (tx_busy) begin
            if (tx_timer != 0) tx_timer <= tx_timer - 1'b1;
            else begin
                tx_shift <= {1'b1, tx_shift[9:1]};
                tx_bits <= tx_bits - 1'b1;
                tx_timer <= 103;
            end
        end
    end
endmodule
