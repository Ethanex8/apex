// =============================================================================
// uart.sv — 16x-oversampled full-duplex 8N1 UART controller with TX/RX FIFOs
//
// Purpose:
//   Provide a zero-wait memory-mapped serial console (`UART0`, 115,200 baud) and
//   high-speed vision telemetry link (`UART1`, 2,000,000 baud) by wiring a
//   2-stage `cdc_sync` input synchronizer, MMIO register bank, two `sync_fifo`
//   queues (`16x8` circular TX/RX buffers), `uart_tx` shifter, and `uart_rx`
//   16x Bresenham oversampler.
//
// Usage:
//   Instantiate `uart #(.CLK_HZ(50_000_000), .DEFAULT_BAUD(115_200))` on the
//   SoC peripheral bus (`0x8001_0000` / `0x8005_0000`), or test standalone via
//   `make -C systems/brain/tb MODULE=test_uart`.
//
// Clock Domain:
//   `clk` (synchronous MMIO bus, FIFOs, and TX/RX state machines; `rx_pin` enters
//   through an internal 2-FF `cdc_sync` with `RESET_VAL = 1'b1`).
//
// Ports:
//   input  logic        clk          — System clock.
//   input  logic        rst_n        — Synchronized active-low reset.
//   input  logic        bus_valid    — MMIO transaction strobe (active high).
//   input  logic        bus_we       — 1 = MMIO write, 0 = MMIO read.
//   input  logic [3:0]  bus_addr     — Register byte offset (`0x0`, `0x4`, `0x8`, `0xC`).
//   input  logic [31:0] bus_wdata    — 32-bit write payload (`[7:0]` for TXDATA).
//   output logic [31:0] bus_rdata    — 32-bit combinational read data.
//   output logic        bus_ready    — Always `1'b1` (single-cycle zero-wait MMIO).
//   input  logic        rx_pin       — Asynchronous external serial receive line (idle high).
//   output logic        tx_pin       — Registered serial transmit line (resets idle high).
//   output logic        rx_frame_err — 1-cycle pulse on invalid Stop bit (expected `1'b1`).
//   output logic        rx_overrun   — 1-cycle pulse when valid RX byte arrives on full FIFO.
//
// Invariants:
//   - Register map matches `systems/brain/sim/bus.py` (`Uart0` / `UartReg`):
//     `0x0 TXDATA`, `0x4 RXDATA` (destructive pop), `0x8 STATUS`, `0xC BAUDDIV`
//     (writes clamp `0 -> 1`).
//   - Both `u_tx` and `u_rx` share `eff_bauddiv = max(16, bauddiv_reg)` so
//     16x oversampling never underflows.
// =============================================================================

module uart #(
    parameter int unsigned CLK_HZ       = 50_000_000,
    parameter int unsigned DEFAULT_BAUD = 115_200,
    parameter int unsigned FIFO_DEPTH   = 16
) (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        bus_valid,
    input  logic        bus_we,
    input  logic [3:0]  bus_addr,
    input  logic [31:0] bus_wdata,
    output logic [31:0] bus_rdata,
    output logic        bus_ready,
    input  logic        rx_pin,
    output logic        tx_pin,
    output logic        rx_frame_err,
    output logic        rx_overrun
);  // Full-duplex 8N1 UART controller wiring CDC, MMIO, TX/RX FIFOs, and engines

    `include "uart_defs.svh"

    localparam logic [31:0] DEFAULT_BAUDDIV =
        ((DEFAULT_BAUD > 0) && (CLK_HZ >= DEFAULT_BAUD)) ? (CLK_HZ / DEFAULT_BAUD) : 32'd1;
    localparam logic [31:0] MIN_OS_DIV = 32'd16;

    // Fail fast at elaboration if FIFO depth is non-power-of-two or baud rate exceeds CLK_HZ.
    generate
        if ((FIFO_DEPTH < 2) || ((FIFO_DEPTH & (FIFO_DEPTH - 1)) != 0)
            || (DEFAULT_BAUD == 0) || (CLK_HZ < DEFAULT_BAUD)) begin : gen_invalid_cfg
            $error("uart requires power-of-two FIFO_DEPTH >= 2, DEFAULT_BAUD > 0, and CLK_HZ >= DEFAULT_BAUD");
        end
    endgenerate

    // Synchronized serial input (idle high on reset).
    logic rx_sync;
    cdc_sync #(
        .STAGES   (2),
        .RESET_VAL(1'b1)
    ) u_rx_sync (
        .clk    (clk),
        .rst_n  (rst_n),
        .d_async(rx_pin),
        .q_sync (rx_sync)
    );

    // MMIO programmable baud divider and effective >= 16 oversampling floor.
    logic [31:0] bauddiv_reg;
    logic [31:0] eff_bauddiv;
    assign eff_bauddiv = (bauddiv_reg < MIN_OS_DIV) ? MIN_OS_DIV : bauddiv_reg;

    // TX/RX FIFO control wires and engine handshakes.
    logic       tx_push_req;
    logic       tx_pop;
    logic [7:0] tx_head;
    logic       tx_empty;
    logic       tx_full;
    logic       tx_busy;

    logic       rx_push_valid;
    logic [7:0] rx_push_byte;
    logic       rx_pop_req;
    logic [7:0] rx_head;
    logic       rx_empty;

    assign bus_ready   = 1'b1;
    assign tx_push_req = bus_valid && bus_we && (bus_addr == UART_REG_TXDATA);
    assign rx_pop_req  = bus_valid && !bus_we && (bus_addr == UART_REG_RXDATA);

    sync_fifo #(
        .DATA_W                (8),
        .DEPTH                 (FIFO_DEPTH),
        .ALLOW_FULL_PUSH_ON_POP(1'b0)
    ) u_tx_fifo (
        .clk       (clk),
        .rst_n     (rst_n),
        .push_valid(tx_push_req),
        .push_data (bus_wdata[7:0]),
        .pop_valid (tx_pop),
        .pop_data  (tx_head),
        .empty     (tx_empty),
        .full      (tx_full),
        // MMIO callers check STATUS.TX_READY before writing; silent drop on full needs no pulse.
        /* verilator lint_off PINCONNECTEMPTY */
        .push_drop ()
        /* verilator lint_on PINCONNECTEMPTY */
    );

    sync_fifo #(
        .DATA_W                (8),
        .DEPTH                 (FIFO_DEPTH),
        .ALLOW_FULL_PUSH_ON_POP(1'b1)
    ) u_rx_fifo (
        .clk       (clk),
        .rst_n     (rst_n),
        .push_valid(rx_push_valid),
        .push_data (rx_push_byte),
        .pop_valid (rx_pop_req),
        .pop_data  (rx_head),
        .empty     (rx_empty),
        // RX FIFO full backpressure and overrun detection are handled internally via push_drop.
        /* verilator lint_off PINCONNECTEMPTY */
        .full      (),
        /* verilator lint_on PINCONNECTEMPTY */
        .push_drop (rx_overrun)
    );

    uart_tx u_tx (
        .clk        (clk),
        .rst_n      (rst_n),
        .eff_bauddiv(eff_bauddiv),
        .tx_empty   (tx_empty),
        .tx_head    (tx_head),
        .tx_pop     (tx_pop),
        .tx_busy    (tx_busy),
        .tx_pin     (tx_pin)
    );

    uart_rx u_rx (
        .clk          (clk),
        .rst_n        (rst_n),
        .eff_bauddiv  (eff_bauddiv),
        .rx_sync      (rx_sync),
        .rx_push_valid(rx_push_valid),
        .rx_push_byte (rx_push_byte),
        .rx_frame_err (rx_frame_err)
    );

    // Combinational MMIO read multiplexer (`TXDATA` reads 0; `RXDATA` exposes head before pop).
    always_comb begin : mmio_read_mux
        bus_rdata = 32'd0;
        case (bus_addr)
            UART_REG_TXDATA:  bus_rdata = 32'd0;
            UART_REG_RXDATA:  bus_rdata = {24'd0, rx_empty ? 8'd0 : rx_head};
            UART_REG_STATUS: begin
                bus_rdata[UART_STATUS_TX_READY_BIT] = ~tx_full;
                bus_rdata[UART_STATUS_TX_EMPTY_BIT] = tx_empty && !tx_busy;
                bus_rdata[UART_STATUS_RX_VALID_BIT] = ~rx_empty;
            end
            UART_REG_BAUDDIV: bus_rdata = bauddiv_reg;
            default:          bus_rdata = 32'd0;
        endcase
    end

    // Programmable baud divider (clamps 0 -> 1 to match `systems/brain/sim/bus.py` Uart0).
    always_ff @(posedge clk or negedge rst_n) begin : mmio_bauddiv_reg
        if (!rst_n) begin
            bauddiv_reg <= DEFAULT_BAUDDIV;
        end else if (bus_valid && bus_we && (bus_addr == UART_REG_BAUDDIV)) begin
            bauddiv_reg <= (bus_wdata == 32'd0) ? 32'd1 : bus_wdata;
        end
    end

endmodule
