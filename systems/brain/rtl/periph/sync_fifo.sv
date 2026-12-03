// =============================================================================
// sync_fifo.sv — Parameterized power-of-two synchronous circular FIFO
//
// Purpose:
//   Provide a compact single-clock circular byte/word queue with explicit
//   occupancy tracking (`count`), overflow-drop reporting (`push_drop`), and
//   optional same-cycle push+pop handoff when full (`ALLOW_FULL_PUSH_ON_POP`).
//
// Usage:
//   Instantiate inside `uart.sv` (TX and RX byte queues) and upcoming spine
//   peripherals (`SPI0`, `CAN0/1`, `UART1`).
//
// Clock Domain:
//   `clk` (all pointer, count, and array updates synchronous to `posedge clk`;
//   `pop_data` exposes the head element combinationally).
//
// Ports:
//   input  logic               clk       — System clock.
//   input  logic               rst_n     — Synchronous/async-assert active-low reset.
//   input  logic               push_valid — Caller requests enqueue of `push_data`.
//   input  logic [DATA_W-1:0]  push_data  — Payload byte/word to enqueue.
//   input  logic               pop_valid  — Caller consumes head element (`!empty`).
//   output logic [DATA_W-1:0]  pop_data   — Current head element `mem[rd_ptr]`.
//   output logic               empty      — High when `count == 0`.
//   output logic               full       — High when `count == DEPTH`.
//   output logic               push_drop  — 1-cycle pulse when `push_valid` drops on full FIFO.
//
// Invariants:
//   - `DEPTH` must be a power of two >= 2 (`$clog2(DEPTH)` wraparound pointers).
//   - Memory array omits bulk per-element reset so small `16x8` queues map to
//     compact `DFFE` flip-flops on Gowin FPGAs without wasting global reset routing.
//   - When `ALLOW_FULL_PUSH_ON_POP == 1`, simultaneous `push_valid && pop_valid`
//     on a full queue writes the new entry, advances both pointers, and keeps
//     `count == DEPTH` without pulsing `push_drop`.
// =============================================================================

module sync_fifo #(
    parameter int unsigned DATA_W                 = 8,
    parameter int unsigned DEPTH                  = 16,
    parameter bit          ALLOW_FULL_PUSH_ON_POP = 1'b0
) (
    input  logic              clk,
    input  logic              rst_n,
    input  logic              push_valid,
    input  logic [DATA_W-1:0] push_data,
    input  logic              pop_valid,
    output logic [DATA_W-1:0] pop_data,
    output logic              empty,
    output logic              full,
    output logic              push_drop
);  // Parameterized single-clock circular FIFO with explicit occupancy counter

    localparam int unsigned PTR_W = (DEPTH >= 2) ? $clog2(DEPTH) : 1;
    localparam int unsigned CNT_W = PTR_W + 1;
    localparam logic [PTR_W-1:0] PTR_ONE  = PTR_W'(1);
    localparam logic [CNT_W-1:0] CNT_ONE  = CNT_W'(1);
    localparam logic [CNT_W-1:0] FIFO_CAP = DEPTH[CNT_W-1:0];

    generate
        if ((DATA_W < 1) || (DEPTH < 2) || ((DEPTH & (DEPTH - 1)) != 0)) begin : gen_invalid_cfg
            $error("sync_fifo requires DATA_W >= 1 and power-of-two DEPTH >= 2");
        end
    endgenerate

    logic [DATA_W-1:0] mem [0:DEPTH-1];
    logic [PTR_W-1:0]  wr_ptr;
    logic [PTR_W-1:0]  rd_ptr;
    logic [CNT_W-1:0]  count;
    logic              push_en;
    logic              pop_en;

    assign pop_data = mem[rd_ptr];
    assign empty    = (count == {CNT_W{1'b0}});
    assign full     = (count == FIFO_CAP);
    assign pop_en   = pop_valid && !empty;
    // Optionally allow push when full iff caller simultaneously drains the head entry.
    assign push_en  = push_valid && (!full || (ALLOW_FULL_PUSH_ON_POP && pop_en));

    always_ff @(posedge clk or negedge rst_n) begin : fifo_ctrl
        if (!rst_n) begin
            wr_ptr    <= {PTR_W{1'b0}};
            rd_ptr    <= {PTR_W{1'b0}};
            count     <= {CNT_W{1'b0}};
            push_drop <= 1'b0;
        end else begin
            push_drop <= 1'b0;
            if (push_en) begin
                mem[wr_ptr] <= push_data;
                wr_ptr      <= wr_ptr + PTR_ONE;
            end else if (push_valid) begin
                push_drop <= 1'b1;
            end
            if (pop_en) begin
                rd_ptr <= rd_ptr + PTR_ONE;
            end
            if (push_en && !pop_en) begin
                count <= count + CNT_ONE;
            end else if (!push_en && pop_en) begin
                count <= count - CNT_ONE;
            end
        end
    end

endmodule
