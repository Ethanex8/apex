// =============================================================================
// regfile.sv — 32x32-bit RV32I dual-read, single-write general register file
//
// Purpose:
//   Store the 31 writable 32-bit general-purpose integer registers (x1..x31) with
//   zero-hardwired x0, delivering two combinational read ports and one rising-edge
//   synchronous write port for single-cycle and 5-stage pipelined cores.
//
// Usage:
//   Instantiate `regfile u_regfile (.clk, .we, .rs1, .rs2, .rd, .wdata, .rdata1, .rdata2)`
//   inside the core datapath, or test standalone via `make -C systems/brain/tb MODULE=test_regfile_imm`.
//
// Clock Domain:
//   `clk` (rising-edge synchronous write on `always_ff @(posedge clk)`; asynchronous
//   combinational reads without write-through forwarding).
//
// Ports:
//   input  logic        clk    — Core clock driving synchronous register writes.
//   input  logic        we     — Synchronous write enable (active high on posedge clk).
//   input  logic [4:0]  rs1    — 5-bit Read Port 1 register index (0..31).
//   input  logic [4:0]  rs2    — 5-bit Read Port 2 register index (0..31).
//   input  logic [4:0]  rd     — 5-bit destination write index (writes to 5'd0 ignored).
//   input  logic [31:0] wdata  — 32-bit value written into `rd` on posedge when `we && rd != 0`.
//   output logic [31:0] rdata1 — 32-bit combinational read value for `rs1` (0 when `rs1 == 0`).
//   output logic [31:0] rdata2 — 32-bit combinational read value for `rs2` (0 when `rs2 == 0`).
//
// Invariants:
//   - Register x0 always reads as 32'd0 regardless of write attempts with `rd == 5'd0`.
//   - Writes update storage strictly on `posedge clk` via non-blocking `<=`, with no
//     combinational write-through bypass (avoiding single-cycle `addi x1, x1, 1` loops).
//   - Omitting a bulk synchronous reset lets Yosys map `regs` onto compact FPGA LUT-RAM;
//     startup firmware initializes architectural registers explicitly before use.
// =============================================================================

module regfile (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  rs1,
    input  logic [4:0]  rs2,
    input  logic [4:0]  rd,
    input  logic [31:0] wdata,
    output logic [31:0] rdata1,
    output logic [31:0] rdata2
);  // Register file module port list

    localparam logic [4:0] REG_ZERO = 5'd0;

    // 32x32 storage bank; slot 0 stays unused so `x0` resolves to 32'd0 without mutating state.
    logic [31:0] regs [0:31];

    always_ff @(posedge clk) begin : regfile_write
        if (we && (rd != REG_ZERO)) begin
            regs[rd] <= wdata;
        end
    end

    // Combinational dual read ports: read-before-write within the same cycle, x0 hardwired to zero.
    always_comb begin : regfile_read
        rdata1 = (rs1 == REG_ZERO) ? 32'd0 : regs[rs1];
        rdata2 = (rs2 == REG_ZERO) ? 32'd0 : regs[rs2];
    end

endmodule
