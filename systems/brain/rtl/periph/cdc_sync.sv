// =============================================================================
// cdc_sync.sv — Parameterized multi-stage clock-domain synchronizer & reset bridge
//
// Purpose:
//   Synchronize single-bit asynchronous external signals into the local `clk`
//   domain via back-to-back flip-flops so metastable transients settle before
//   downstream logic samples `q_sync`. With `d_async = 1'b1` and `RESET_VAL = 1'b0`,
//   the exact same chain acts as an asynchronous-assert, synchronous-deassert
//   reset bridge (`ext_rst_n` -> `sync_rst_n`).
//
// Usage:
//   - Data input synchronizer: `cdc_sync #(.STAGES(2), .RESET_VAL(1'b1)) u_rx_sync (.clk, .rst_n, .d_async(rx_pin), .q_sync(rx_sync))`
//   - Reset bridge: `cdc_sync #(.STAGES(2), .RESET_VAL(1'b0)) u_rst_sync (.clk, .rst_n(ext_rst_n), .d_async(1'b1), .q_sync(sync_rst_n))`
//
// Clock Domain:
//   `clk` (`rst_n` is an asynchronous active-low reset input; in reset-bridge mode,
//   `q_sync` asserts asynchronously on `negedge rst_n` and releases synchronously on `posedge clk`).
//
// Ports:
//   input  logic clk     — Destination domain clock driving all synchronizer stages.
//   input  logic rst_n   — Active-low asynchronous reset forcing all stages to `RESET_VAL`.
//   input  logic d_async — Single-bit asynchronous input signal (or `1'b1` in reset-bridge mode).
//   output logic q_sync  — Synchronized single-bit output safe for synchronous logic in `clk`.
//
// Invariants:
//   - `STAGES` must be >= 2 so Stage 0 isolates metastability from Stage 1+.
//   - Contains zero combinational logic between stages, maximizing resolution time
//     `t_res = T_clk - t_setup - t_route` inside `sync_pipe`.
//   - `(* async_reg = "true", keep = "true" *)` instructs synthesis/P&R tools to
//     pack all stages into adjacent registers and preserve the chain.
// =============================================================================

module cdc_sync #(
    parameter int   STAGES    = 2,
    parameter logic RESET_VAL = 1'b0
) (
    input  logic clk,
    input  logic rst_n,
    input  logic d_async,
    output logic q_sync
);  // Multi-stage CDC synchronizer and async-assert/sync-deassert reset bridge

    generate
        if (STAGES < 2) begin : gen_invalid_stages
            // Reject single-stage or negative configurations at elaboration time before slicing.
            $error("cdc_sync requires STAGES >= 2 (got %0d)", STAGES);
        end else begin : gen_sync
            // Reset-bridge mode intentionally feeds the synchronized output of `sync_pipe` into downstream `negedge rst_n`.
            /* verilator lint_off SYNCASYNCNET */
            // Shift pipe: stage 0 absorbs metastability; MSB publishes q_sync.
            (* async_reg = "true", keep = "true" *)
            logic [STAGES-1:0] sync_pipe;

            always_ff @(posedge clk or negedge rst_n) begin : cdc_shift_chain
                if (!rst_n) begin
                    sync_pipe <= {STAGES{RESET_VAL}};
                end else begin
                    sync_pipe <= {sync_pipe[STAGES-2:0], d_async};
                end
            end
            /* verilator lint_on SYNCASYNCNET */

            assign q_sync = sync_pipe[STAGES-1];
        end
    endgenerate

endmodule
