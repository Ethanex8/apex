// =============================================================================
// uart_echo_top.sv — Standalone Tang Primer 20K FPGA UART echo bitstream wrapper
//
// Purpose:
//   Wrap the `cdc_sync` reset bridge, 16x-oversampled `uart` controller, and a
//   compact 3-state MMIO echo controller into a standalone top-level module for
//   the Sipeed Tang Primer 20K Dock (27 MHz onboard oscillator, 115,200 baud).
//
// Usage:
//   Synthesize via `yosys -p "read_verilog -sv -Isystems/brain/rtl/periph \
//     systems/brain/rtl/periph/cdc_sync.sv systems/brain/rtl/periph/sync_fifo.sv \
//     systems/brain/rtl/periph/uart_tx.sv systems/brain/rtl/periph/uart_rx.sv \
//     systems/brain/rtl/periph/uart.sv systems/brain/rtl/uart_echo_top.sv; synth_gowin -top uart_echo_top"`
//   or simulate via `make -C systems/brain/tb MODULE=test_uart`.
//
// Clock Domain:
//   `clk` (27 MHz Tang Primer 20K onboard clock; `rst_n_async` enters through
//   `cdc_sync` to generate clean `sync_rst_n`).
//
// Ports:
//   input  logic clk           — Onboard FPGA clock (default 27 MHz on Tang Primer 20K).
//   input  logic rst_n_async   — Active-low asynchronous pushbutton reset pin.
//   input  logic uart_rx       — Serial receive pin from USB-UART bridge / analyzer.
//   output logic uart_tx       — Serial transmit pin returning echoed bytes.
//   output logic led_tx_active — High while TX FIFO or shifter is actively transmitting.
//   output logic led_rx_err    — Sticky high if a framing error or RX overrun occurs.
//
// Invariants:
//   - Exercises the identical `uart` MMIO register sequence (`STATUS -> RXDATA -> TXDATA`)
//     that startup firmware will use once the RISC-V processor core is integrated.
//   - Reset releases cleanly on `posedge clk` via `u_rst_sync`, preventing partial
//     reset recovery glitches across `u_uart` and the echo state machine.
// =============================================================================

module uart_echo_top #(
    parameter int unsigned CLK_HZ     = 27_000_000,
    parameter int unsigned BAUD_RATE  = 115_200,
    parameter int unsigned FIFO_DEPTH = 16
) (
    input  logic clk,
    input  logic rst_n_async,
    input  logic uart_rx,
    output logic uart_tx,
    output logic led_tx_active,
    output logic led_rx_err
);  // Standalone 27 MHz FPGA UART echo wrapper for Tang Primer 20K

    `include "uart_defs.svh"

    typedef enum logic [1:0] {
        ECHO_POLL  = 2'd0,
        ECHO_READ  = 2'd1,
        ECHO_WRITE = 2'd2
    } echo_state_t;

    logic sync_rst_n;
    cdc_sync #(
        .STAGES   (2),
        .RESET_VAL(1'b0)
    ) u_rst_sync (
        .clk    (clk),
        .rst_n  (rst_n_async),
        // Tie input high so async reset clears to 0 immediately and release shifts 1 cleanly over 2 clocks.
        .d_async(1'b1),
        .q_sync (sync_rst_n)
    );

    logic        uart_bus_valid;
    logic        uart_bus_we;
    logic [3:0]  uart_bus_addr;
    logic [31:0] uart_bus_wdata;
    logic [31:0] uart_bus_rdata;
    logic        uart_bus_ready;
    logic        rx_frame_err;
    logic        rx_overrun;

    uart #(
        .CLK_HZ      (CLK_HZ),
        .DEFAULT_BAUD(BAUD_RATE),
        .FIFO_DEPTH  (FIFO_DEPTH)
    ) u_uart (
        .clk         (clk),
        .rst_n       (sync_rst_n),
        .bus_valid   (uart_bus_valid),
        .bus_we      (uart_bus_we),
        .bus_addr    (uart_bus_addr),
        .bus_wdata   (uart_bus_wdata),
        .bus_rdata   (uart_bus_rdata),
        .bus_ready   (uart_bus_ready),
        .rx_pin      (uart_rx),
        .tx_pin      (uart_tx),
        .rx_frame_err(rx_frame_err),
        .rx_overrun  (rx_overrun)
    );

    echo_state_t echo_state;
    logic [7:0]  echo_byte;
    logic        tx_idle_status;

    // Drive `u_uart` MMIO signals combinationally per echo FSM state.
    always_comb begin : echo_mmio_drive
        uart_bus_valid = 1'b1;
        uart_bus_we    = 1'b0;
        uart_bus_addr  = UART_REG_STATUS;
        uart_bus_wdata = 32'd0;
        case (echo_state)
            ECHO_POLL: begin
                uart_bus_addr = UART_REG_STATUS;
            end
            ECHO_READ: begin
                uart_bus_addr = UART_REG_RXDATA;
            end
            ECHO_WRITE: begin
                uart_bus_we    = 1'b1;
                uart_bus_addr  = UART_REG_TXDATA;
                uart_bus_wdata = {24'd0, echo_byte};
            end
            default: begin
                uart_bus_valid = 1'b0;
            end
        endcase
    end

    // Poll STATUS -> pop RXDATA -> push TXDATA on consecutive clock cycles (zero-wait MMIO).
    always_ff @(posedge clk or negedge sync_rst_n) begin : echo_fsm_seq
        if (!sync_rst_n) begin
            echo_state     <= ECHO_POLL;
            echo_byte      <= 8'd0;
            led_rx_err     <= 1'b0;
            tx_idle_status <= 1'b1;
        end else begin
            if (rx_frame_err || rx_overrun) begin
                led_rx_err <= 1'b1;
            end
            case (echo_state)
                ECHO_POLL: begin
                    tx_idle_status <= uart_bus_rdata[UART_STATUS_TX_EMPTY_BIT];
                    if (uart_bus_ready && uart_bus_rdata[UART_STATUS_RX_VALID_BIT]
                        && uart_bus_rdata[UART_STATUS_TX_READY_BIT]) begin
                        echo_state <= ECHO_READ;
                    end
                end
                ECHO_READ: begin
                    // Pop RXDATA when `uart_bus_ready` asserts and mark TX active.
                    if (uart_bus_ready) begin
                        echo_byte      <= uart_bus_rdata[7:0];
                        tx_idle_status <= 1'b0;
                        echo_state     <= ECHO_WRITE;
                    end
                end
                ECHO_WRITE: begin
                    // TXDATA write commits when `uart_bus_ready` asserts; return to poll.
                    tx_idle_status <= 1'b0;
                    if (uart_bus_ready) begin
                        echo_state <= ECHO_POLL;
                    end
                end
                default: echo_state <= ECHO_POLL;
            endcase
        end
    end

    assign led_tx_active = !tx_idle_status;

endmodule
