// =============================================================================
// uart_echo_dock.sv — Tang Primer 20K Dock pin-adapted wrapper for `uart_echo_top`
//
// Purpose:
//   Adapt `uart_echo_top` to the Sipeed Tang Primer 20K Dock baseboard without
//   modifying the core RTL: invert active-high status LEDs for the Dock's
//   common-anode (active-low) LEDs and mirror UART/status signals onto 3.3 V
//   PMOD0 pins for solder-free FX2LP logic-analyzer probing.
//
// Usage:
//   Synthesize, place/route, and pack into a `.fs` bitstream via:
//     bash systems/brain/scripts/build_bitstream.sh uart_echo
//   Simulate via:
//     make -C systems/brain/tb MODULE=test_uart_echo_dock
//
// Clock Domain:
//   `clk` (27 MHz Tang Primer 20K Dock oscillator on pin `H11`; `rst_n_async`
//   on pushbutton `S0` pin `T10` feeds `uart_echo_top`'s internal `cdc_sync`).
//
// Ports:
//   input  logic clk             — 27 MHz onboard Dock clock (`H11`).
//   input  logic rst_n_async     — Active-low async reset pushbutton `S0` (`T10`).
//   input  logic uart_rx         — Serial RX from BL702 USB-UART bridge (`T13`).
//   output logic uart_tx         — Serial TX to BL702 USB-UART bridge (`M11`).
//   output logic led_tx_active_n — Active-low Dock `LED5` (`L16`), on while TX busy.
//   output logic led_rx_err_n    — Active-low Dock `LED4` (`L14`), sticky on RX error.
//   output logic probe_rx        — 3.3 V PMOD0 mirror of `uart_rx` (`T6` -> FX2LP CH0).
//   output logic probe_tx        — 3.3 V PMOD0 mirror of `uart_tx` (`P6` -> FX2LP CH1).
//   output logic probe_tx_active — 3.3 V PMOD0 mirror of `led_tx_active` (`T7` -> CH2).
//   output logic probe_rx_err    — 3.3 V PMOD0 mirror of `led_rx_err` (`R8` -> CH3).
//
// Invariants:
//   - Pure structural wrapper with zero added flip-flops or state machines;
//     PMOD0 mirrors add only I/O-pad delay (< 4 ns, < 0.05% of an 8.68 us bit).
//   - Active-low LED outputs (`led_*_n`) equal `!led_*` so `0` lights each LED.
// =============================================================================

module uart_echo_dock #(
    parameter int unsigned CLK_HZ     = 27_000_000,
    parameter int unsigned BAUD_RATE  = 115_200,
    parameter int unsigned FIFO_DEPTH = 16
) (
    input  logic clk,
    input  logic rst_n_async,
    input  logic uart_rx,
    output logic uart_tx,
    output logic led_tx_active_n,
    output logic led_rx_err_n,
    output logic probe_rx,
    output logic probe_tx,
    output logic probe_tx_active,
    output logic probe_rx_err
);  // Tang Primer 20K Dock pin-adapted wrapper around `uart_echo_top`

    logic led_tx_active;
    logic led_rx_err;

    uart_echo_top #(
        .CLK_HZ    (CLK_HZ),
        .BAUD_RATE (BAUD_RATE),
        .FIFO_DEPTH(FIFO_DEPTH)
    ) u_echo_top (
        .clk          (clk),
        .rst_n_async  (rst_n_async),
        .uart_rx      (uart_rx),
        .uart_tx      (uart_tx),
        .led_tx_active(led_tx_active),
        .led_rx_err   (led_rx_err)
    );

    // Dock LEDs are wired common-anode to 3.3 V: driving 0 sinks current and lights the LED.
    assign led_tx_active_n = !led_tx_active;
    assign led_rx_err_n    = !led_rx_err;

    // Mirror active-high signals onto 3.3 V PMOD0 pins for Dupont-wire logic-analyzer probing.
    assign probe_rx        = uart_rx;
    assign probe_tx        = uart_tx;
    assign probe_tx_active = led_tx_active;
    assign probe_rx_err    = led_rx_err;

endmodule
