// =============================================================================
// uart_rx.sv — 16x Bresenham oversampled 8N1 UART receiver engine
//
// Purpose:
//   Sample an already-synchronized serial input (`rx_sync`) using a zero-drift
//   Bresenham fractional 16x oversampler, reject sub-half-bit low glitches,
//   recover 8-bit LSB-first payloads, and flag Stop-bit framing errors.
//
// Usage:
//   Instantiate inside `uart.sv` fed by a 2-FF `cdc_sync` (`RESET_VAL = 1'b1`).
//
// Clock Domain:
//   `clk` (expects `rx_sync` already synchronized to `clk`).
//
// Ports:
//   input  logic        clk           — System clock.
//   input  logic        rst_n         — Active-low reset.
//   input  logic [31:0] eff_bauddiv   — Effective clock cycles per bit (`>= 16`).
//   input  logic        rx_sync       — 2-FF synchronized serial input (idle high).
//   output logic        rx_push_valid — 1-cycle strobe when a valid byte is decoded.
//   output logic [7:0]  rx_push_byte  — Decoded 8-bit payload accompanying `rx_push_valid`.
//   output logic        rx_frame_err  — 1-cycle pulse on invalid Stop bit (`rx_sync == 0`).
//
// Invariants:
//   - Bresenham accumulator emits exactly 16 ticks per `eff_bauddiv` clocks
//     (`os_acc + 16 mod eff_bauddiv`) without 33-bit overflow.
//   - Framing error transitions to `RX_WAIT_IDLE` until `rx_sync` returns high
//     so a held-low break wire never generates spurious garbage bytes.
// =============================================================================

module uart_rx (
    input  logic        clk,
    input  logic        rst_n,
    input  logic [31:0] eff_bauddiv,
    input  logic        rx_sync,
    output logic        rx_push_valid,
    output logic [7:0]  rx_push_byte,
    output logic        rx_frame_err
);  // 16x Bresenham oversampled 8N1 UART receiver FSM

    localparam logic [31:0] MIN_OS_DIV    = 32'd16;
    // 0-indexed oversample tick thresholds: 8 ticks (0..7) reach 0.5 T_bit; 16 ticks (0..15) span 1.0 T_bit.
    localparam logic [3:0]  OS_MID_TICK   = 4'd7;
    localparam logic [3:0]  OS_BIT_TICKS  = 4'd15;
    localparam logic [2:0]  LAST_DATA_BIT = 3'd7;

    typedef enum logic [2:0] {
        RX_IDLE      = 3'd0,
        RX_START     = 3'd1,
        RX_DATA      = 3'd2,
        RX_STOP      = 3'd3,
        RX_WAIT_IDLE = 3'd4
    } rx_state_t;

    rx_state_t   rx_state;
    logic [31:0] rx_os_acc;
    logic        rx_os_tick;
    logic [31:0] rx_os_next;
    logic [3:0]  rx_os_cnt;
    logic [2:0]  rx_bit_idx;
    logic [7:0]  rx_shift;

    // Fractional Bresenham 16x oversampler: emits 16 sample ticks per `eff_bauddiv` clocks.
    // Because eff_bauddiv >= 16, comparing rx_os_acc >= (eff_bauddiv - 16) avoids 33-bit overflow.
    always_comb begin : rx_bresenham_tick
        rx_os_tick = (rx_os_acc >= (eff_bauddiv - MIN_OS_DIV));
        rx_os_next = rx_os_tick
            ? (rx_os_acc - (eff_bauddiv - MIN_OS_DIV))
            : (rx_os_acc + MIN_OS_DIV);
    end

    // 16x-oversampled 8N1 receiver FSM with half-bit glitch rejection and framing error guard.
    always_ff @(posedge clk or negedge rst_n) begin : rx_oversample_fsm
        if (!rst_n) begin
            rx_state      <= RX_IDLE;
            rx_os_acc     <= 32'd0;
            rx_os_cnt     <= 4'd0;
            rx_bit_idx    <= 3'd0;
            rx_shift      <= 8'd0;
            rx_frame_err  <= 1'b0;
            rx_push_valid <= 1'b0;
            rx_push_byte  <= 8'd0;
        end else begin
            rx_frame_err  <= 1'b0;
            rx_push_valid <= 1'b0;
            case (rx_state)
                RX_IDLE: begin
                    rx_os_acc <= 32'd0;
                    rx_os_cnt <= 4'd0;
                    if (!rx_sync) begin
                        rx_state <= RX_START;
                    end
                end
                RX_START: begin
                    rx_os_acc <= rx_os_next;
                    if (rx_os_tick) begin
                        if (rx_os_cnt == OS_MID_TICK) begin
                            rx_os_cnt  <= 4'd0;
                            rx_bit_idx <= 3'd0;
                            rx_state   <= !rx_sync ? RX_DATA : RX_IDLE;
                        end else begin
                            rx_os_cnt <= rx_os_cnt + 4'd1;
                        end
                    end
                end
                RX_DATA: begin
                    rx_os_acc <= rx_os_next;
                    if (rx_os_tick) begin
                        if (rx_os_cnt == OS_BIT_TICKS) begin
                            rx_os_cnt <= 4'd0;
                            rx_shift  <= {rx_sync, rx_shift[7:1]};
                            if (rx_bit_idx == LAST_DATA_BIT) begin
                                rx_state <= RX_STOP;
                            end else begin
                                rx_bit_idx <= rx_bit_idx + 3'd1;
                            end
                        end else begin
                            rx_os_cnt <= rx_os_cnt + 4'd1;
                        end
                    end
                end
                RX_STOP: begin
                    rx_os_acc <= rx_os_next;
                    if (rx_os_tick) begin
                        if (rx_os_cnt == OS_BIT_TICKS) begin
                            rx_os_cnt <= 4'd0;
                            if (rx_sync) begin
                                rx_push_valid <= 1'b1;
                                rx_push_byte  <= rx_shift;
                                rx_state      <= RX_IDLE;
                            end else begin
                                rx_frame_err <= 1'b1;
                                rx_state     <= RX_WAIT_IDLE;
                            end
                        end else begin
                            rx_os_cnt <= rx_os_cnt + 4'd1;
                        end
                    end
                end
                RX_WAIT_IDLE: begin
                    if (rx_sync) begin
                        rx_state <= RX_IDLE;
                    end
                end
                default: rx_state <= RX_IDLE;
            endcase
        end
    end

endmodule
