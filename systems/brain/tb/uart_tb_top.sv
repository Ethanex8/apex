// =============================================================================
// uart_tb_top.sv — Simulation test harness for `cdc_sync`, `uart`, and `uart_echo_top`
//
// Purpose:
//   Expose `cdc_sync` (data-sync and reset-bridge configurations), full-duplex
//   50 MHz `uart`, and 27 MHz `uart_echo_top` ports at one top-level boundary so
//   `make -C systems/brain/tb MODULE=test_uart` verifies every block in one run.
//
// Usage:
//   Compiled strictly by `systems/brain/tb/Makefile` for Verilator + Cocotb runs;
//   never synthesized into the FPGA bitstream.
//
// Clock Domain:
//   `clk` drives `u_data_sync`, `u_rst_bridge`, and `u_uart` (50 MHz default);
//   `echo_clk` drives `u_echo` (27 MHz Tang Primer 20K standalone wrapper).
//
// Ports:
//   input  logic        clk              — 50 MHz simulation clock for CDC & UART DUTs.
//   input  logic        ds_rst_n         — Active-low async reset for `u_data_sync`.
//   input  logic        ds_in            — Async input pin feeding `u_data_sync`.
//   output logic        ds_out           — Synchronized output from `u_data_sync`.
//   input  logic        rb_ext_rst_n     — Async pushbutton reset feeding `u_rst_bridge`.
//   output logic        rb_sync_rst_n    — Clean sync-deasserted reset from `u_rst_bridge`.
//   input  logic        uart_rst_n       — Active-low reset for `u_uart`.
//   input  logic        uart_bus_valid   — MMIO strobe for `u_uart`.
//   input  logic        uart_bus_we      — MMIO write enable for `u_uart`.
//   input  logic [3:0]  uart_bus_addr    — MMIO register byte offset (`0x0..0xC`).
//   input  logic [31:0] uart_bus_wdata   — MMIO 32-bit write payload.
//   output logic [31:0] uart_bus_rdata   — MMIO 32-bit read data.
//   output logic        uart_bus_ready   — MMIO ready handshake (`1'b1`).
//   input  logic        uart_rx_pin      — Serial RX pin into `u_uart`.
//   output logic        uart_tx_pin      — Serial TX pin from `u_uart`.
//   output logic        uart_rx_frame_err — 1-cycle framing error pulse from `u_uart`.
//   output logic        uart_rx_overrun  — 1-cycle RX FIFO overrun pulse from `u_uart`.
//   input  logic        echo_clk         — 27 MHz clock for `u_echo` (`uart_echo_top`).
//   input  logic        echo_rst_n_async — Async reset pin for `u_echo`.
//   input  logic        echo_uart_rx     — Serial RX pin into `u_echo`.
//   output logic        echo_uart_tx     — Serial TX pin from `u_echo`.
//   output logic        echo_led_tx_act  — Active transmit indicator from `u_echo`.
//   output logic        echo_led_rx_err  — Sticky error indicator from `u_echo`.
//
// Invariants:
//   - Pure structural wiring harness with zero added registers or combinational gates.
// =============================================================================

module uart_tb_top (
    input  logic        clk,
    input  logic        ds_rst_n,
    input  logic        ds_in,
    output logic        ds_out,
    input  logic        rb_ext_rst_n,
    output logic        rb_sync_rst_n,
    input  logic        uart_rst_n,
    input  logic        uart_bus_valid,
    input  logic        uart_bus_we,
    input  logic [3:0]  uart_bus_addr,
    input  logic [31:0] uart_bus_wdata,
    output logic [31:0] uart_bus_rdata,
    output logic        uart_bus_ready,
    input  logic        uart_rx_pin,
    output logic        uart_tx_pin,
    output logic        uart_rx_frame_err,
    output logic        uart_rx_overrun,
    input  logic        echo_clk,
    input  logic        echo_rst_n_async,
    input  logic        echo_uart_rx,
    output logic        echo_uart_tx,
    output logic        echo_led_tx_act,
    output logic        echo_led_rx_err
);  // Combined Cocotb simulation harness for CDC, UART, and Tang Primer 20K echo wrapper

    cdc_sync #(
        .STAGES   (2),
        // Idle-high reset matches serial UART RX lines so reset never mimics a Start bit.
        .RESET_VAL(1'b1)
    ) u_data_sync (
        .clk    (clk),
        .rst_n  (ds_rst_n),
        .d_async(ds_in),
        .q_sync (ds_out)
    );

    cdc_sync #(
        .STAGES   (2),
        // Async-assert / sync-deassert reset bridge: rb_ext_rst_n forces 0, release shifts 1'b1 over 2 clocks.
        .RESET_VAL(1'b0)
    ) u_rst_bridge (
        .clk    (clk),
        .rst_n  (rb_ext_rst_n),
        .d_async(1'b1),
        .q_sync (rb_sync_rst_n)
    );

    uart #(
        .CLK_HZ      (50_000_000),
        .DEFAULT_BAUD(115_200),
        .FIFO_DEPTH  (16)
    ) u_uart (
        .clk         (clk),
        .rst_n       (uart_rst_n),
        .bus_valid   (uart_bus_valid),
        .bus_we      (uart_bus_we),
        .bus_addr    (uart_bus_addr),
        .bus_wdata   (uart_bus_wdata),
        .bus_rdata   (uart_bus_rdata),
        .bus_ready   (uart_bus_ready),
        .rx_pin      (uart_rx_pin),
        .tx_pin      (uart_tx_pin),
        .rx_frame_err(uart_rx_frame_err),
        .rx_overrun  (uart_rx_overrun)
    );

    uart_echo_top #(
        .CLK_HZ    (27_000_000),
        .BAUD_RATE (115_200),
        .FIFO_DEPTH(16)
    ) u_echo (
        .clk          (echo_clk),
        .rst_n_async  (echo_rst_n_async),
        .uart_rx      (echo_uart_rx),
        .uart_tx      (echo_uart_tx),
        .led_tx_active(echo_led_tx_act),
        .led_rx_err   (echo_led_rx_err)
    );

endmodule
