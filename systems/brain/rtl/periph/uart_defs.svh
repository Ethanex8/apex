// =============================================================================
// uart_defs.svh — Shared UART MMIO register map and STATUS bit definitions
//
// Purpose:
//   Provide the single-source SystemVerilog register byte offsets and STATUS bit
//   indices shared between the `uart` peripheral controller and MMIO masters
//   such as `uart_echo_top` (matching `systems/brain/sim/bus.py` `UartReg`).
//
// Usage:
//   Include inside each module scope with `` `include "uart_defs.svh" `` and
//   pass `-I<rtl_periph_dir>` to Yosys / Verilator.
//
// Invariants:
//   - Byte offsets (`0x0..0xC`) and STATUS bit indices (`0..2`) match
//     `systems/brain/sim/bus.py` (`UartReg` / `UartStatus`) bit-for-bit.
//   - Intentionally omits a preprocessor include guard because Yosys
//     `read_verilog -sv` does not support SV `package`/`import`, so each
//     including `module` scope expands its own local `localparam` constants.
// =============================================================================

localparam logic [3:0] UART_REG_TXDATA  = 4'h0;
localparam logic [3:0] UART_REG_RXDATA  = 4'h4;
localparam logic [3:0] UART_REG_STATUS  = 4'h8;
// Fixed-baud MMIO masters (e.g. `uart_echo_top`) rely on DEFAULT_BAUD and leave BAUDDIV untouched.
/* verilator lint_off UNUSEDPARAM */
localparam logic [3:0] UART_REG_BAUDDIV = 4'hC;
/* verilator lint_on UNUSEDPARAM */

localparam int unsigned UART_STATUS_TX_READY_BIT = 0;
localparam int unsigned UART_STATUS_TX_EMPTY_BIT = 1;
localparam int unsigned UART_STATUS_RX_VALID_BIT = 2;
