// =============================================================================
// regfile_imm_top.sv — Simulation harness pairing `regfile` and `imm_gen`
//
// Purpose:
//   Expose all `regfile` and `imm_gen` ports at one top-level module boundary so
//   `make -C systems/brain/tb MODULE=test_regfile_imm` verifies both blocks together.
//
// Usage:
//   Compiled strictly by `systems/brain/tb/Makefile` for Verilator + Cocotb runs;
//   never synthesized into the FPGA bitstream.
//
// Clock Domain:
//   `rf_clk` drives `u_regfile.clk`; `u_imm_gen` is purely combinational.
//
// Ports:
//   input  logic        rf_clk    — Clock driving synchronous `regfile` writes.
//   input  logic        rf_we     — Synchronous write enable for `regfile` (active high).
//   input  logic [4:0]  rf_rs1    — Unsigned 5-bit Read Port 1 register index (0..31).
//   input  logic [4:0]  rf_rs2    — Unsigned 5-bit Read Port 2 register index (0..31).
//   input  logic [4:0]  rf_rd     — Unsigned 5-bit destination register index (0..31).
//   input  logic [31:0] rf_wdata  — 32-bit raw data word written to `rf_rd`.
//   output logic [31:0] rf_rdata1 — 32-bit combinational read value for `rf_rs1`.
//   output logic [31:0] rf_rdata2 — 32-bit combinational read value for `rf_rs2`.
//   input  logic [31:0] ig_insn   — Raw 32-bit RISC-V instruction word input.
//   output logic [31:0] ig_imm    — Two's-complement sign-extended 32-bit immediate output.
//
// Invariants:
//   - Direct structural pass-through only: zero added registers, logic gates, or
//     cross-coupling between `u_regfile` and `u_imm_gen`.
// =============================================================================

module regfile_imm_top (
    input  logic        rf_clk,
    input  logic        rf_we,
    input  logic [4:0]  rf_rs1,
    input  logic [4:0]  rf_rs2,
    input  logic [4:0]  rf_rd,
    input  logic [31:0] rf_wdata,
    output logic [31:0] rf_rdata1,
    output logic [31:0] rf_rdata2,
    input  logic [31:0] ig_insn,
    output logic [31:0] ig_imm
);  // Combined testbench wrapper port list

    regfile u_regfile (
        .clk   (rf_clk),
        .we    (rf_we),
        .rs1   (rf_rs1),
        .rs2   (rf_rs2),
        .rd    (rf_rd),
        .wdata (rf_wdata),
        .rdata1(rf_rdata1),
        .rdata2(rf_rdata2)
    );

    imm_gen u_imm_gen (
        .insn(ig_insn),
        .imm (ig_imm)
    );

endmodule
