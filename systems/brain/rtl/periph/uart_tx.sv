// =============================================================================
// uart_tx.sv — Registered 8N1 UART serial transmitter engine
//
// Purpose:
//   Serialize bytes from an upstream TX FIFO into standard 8N1 frames
//   (1 Start bit `0`, 8 LSB-first data bits, 1 Stop bit `1`) paced by
//   `eff_bauddiv` system clock cycles per bit.
//
// Usage:
//   Instantiate inside `uart.sv` driven by `u_tx_fifo` (`!tx_empty` -> `tx_pop`).
//
// Clock Domain:
//   `clk` (all state and `tx_pin` registered on `posedge clk`; resets idle high).
//
// Ports:
//   input  logic        clk         — System clock.
//   input  logic        rst_n       — Active-low reset (`tx_pin` resets to `1'b1`).
//   input  logic [31:0] eff_bauddiv — Effective clock cycles per bit (`>= 16`).
//   input  logic        tx_empty    — Upstream TX FIFO empty flag.
//   input  logic [7:0]  tx_head     — Head byte exposed by TX FIFO.
//   output logic        tx_pop      — Combinational 1-cycle pop strobe when starting a byte.
//   output logic        tx_busy     — High while transmitting Start, Data, or Stop bits.
//   output logic        tx_pin      — Registered serial transmit wire (idle high).
//
// Invariants:
//   - Registered `tx_pin` guarantees glitch-free idle-high (`1'b1`) output on reset.
//   - `tx_pop` asserts exclusively in `TX_IDLE` when `!tx_empty`.
// =============================================================================

module uart_tx (
    input  logic        clk,
    input  logic        rst_n,
    input  logic [31:0] eff_bauddiv,
    input  logic        tx_empty,
    input  logic [7:0]  tx_head,
    output logic        tx_pop,
    output logic        tx_busy,
    output logic        tx_pin
);  // Registered 8N1 UART serial transmitter FSM

    localparam logic [2:0] LAST_DATA_BIT = 3'd7;

    typedef enum logic [1:0] {
        TX_IDLE  = 2'd0,
        TX_START = 2'd1,
        TX_DATA  = 2'd2,
        TX_STOP  = 2'd3
    } tx_state_t;

    tx_state_t   tx_state;
    logic [31:0] tx_baud_cnt;
    logic [2:0]  tx_bit_idx;
    logic [7:0]  tx_shift;

    assign tx_busy = (tx_state != TX_IDLE);
    assign tx_pop  = (tx_state == TX_IDLE) && !tx_empty;

    // 8N1 transmitter FSM: registered `tx_pin` keeps idle/reset glitch-free high.
    always_ff @(posedge clk or negedge rst_n) begin : tx_shifter_fsm
        if (!rst_n) begin
            tx_state    <= TX_IDLE;
            tx_baud_cnt <= 32'd0;
            tx_bit_idx  <= 3'd0;
            tx_shift    <= 8'd0;
            tx_pin      <= 1'b1;
        end else begin
            case (tx_state)
                TX_IDLE: begin
                    tx_pin      <= 1'b1;
                    tx_baud_cnt <= 32'd0;
                    if (!tx_empty) begin
                        tx_shift   <= tx_head;
                        tx_bit_idx <= 3'd0;
                        tx_pin     <= 1'b0;
                        tx_state   <= TX_START;
                    end
                end
                TX_START: begin
                    tx_pin <= 1'b0;
                    if (tx_baud_cnt >= (eff_bauddiv - 32'd1)) begin
                        tx_baud_cnt <= 32'd0;
                        tx_pin      <= tx_shift[0];
                        tx_state    <= TX_DATA;
                    end else begin
                        tx_baud_cnt <= tx_baud_cnt + 32'd1;
                    end
                end
                TX_DATA: begin
                    tx_pin <= tx_shift[0];
                    if (tx_baud_cnt >= (eff_bauddiv - 32'd1)) begin
                        tx_baud_cnt <= 32'd0;
                        if (tx_bit_idx == LAST_DATA_BIT) begin
                            tx_pin   <= 1'b1;
                            tx_state <= TX_STOP;
                        end else begin
                            // Pre-drive next LSB onto registered `tx_pin` on this clock edge so
                            // bit boundaries align cleanly without 1-cycle shift-register lag.
                            tx_shift   <= {1'b0, tx_shift[7:1]};
                            tx_bit_idx <= tx_bit_idx + 3'd1;
                            tx_pin     <= tx_shift[1];
                        end
                    end else begin
                        tx_baud_cnt <= tx_baud_cnt + 32'd1;
                    end
                end
                TX_STOP: begin
                    tx_pin <= 1'b1;
                    if (tx_baud_cnt >= (eff_bauddiv - 32'd1)) begin
                        tx_baud_cnt <= 32'd0;
                        tx_state    <= TX_IDLE;
                    end else begin
                        tx_baud_cnt <= tx_baud_cnt + 32'd1;
                    end
                end
                default: tx_state <= TX_IDLE;
            endcase
        end
    end

endmodule
