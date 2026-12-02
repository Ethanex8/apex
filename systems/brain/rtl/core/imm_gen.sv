// =============================================================================
// imm_gen.sv — Combinational RV32I immediate extractor and sign-extender
//
// Purpose:
//   Slice and sign-extend the 32-bit immediate constant directly from a raw
//   RISC-V instruction word across I, S, B, U, and J formats in zero clock cycles.
//
// Usage:
//   Instantiate `imm_gen u_imm_gen (.insn, .imm)` in parallel with instruction
//   decoding, or verify standalone via `make -C systems/brain/tb MODULE=test_regfile_imm`.
//
// Clock Domain:
//   None (purely combinational; zero sequential storage or inferred latches).
//
// Ports:
//   input  logic [31:0] insn — Raw 32-bit little-endian RISC-V instruction word.
//   output logic [31:0] imm  — Sign-extended 32-bit immediate (32'd0 for non-immediate opcodes).
//
// Invariants:
//   - Always copies `insn[31]` into every sign-extended upper bit (`I`/`S`/`B`/`J`).
//   - Implicit LSB `1'b0` on B-type and J-type enforces 2-byte aligned offsets.
//   - Pre-assigns `imm = 32'd0` ahead of `case (opcode)` so R-type, SYSTEM, and
//     reserved opcodes never infer a latch.
// =============================================================================

module imm_gen (
    input  logic [31:0] insn,
    output logic [31:0] imm
);  // Immediate generator module port list

    // -------------------------------------------------------------------------
    // RV32I Major Opcodes (`insn[6:0]`) Carrying Immediate Bit-Fields
    // -------------------------------------------------------------------------
    localparam logic [6:0] OPCODE_LOAD   = 7'h03;  // I-type: lb/lh/lw/lbu/lhu
    localparam logic [6:0] OPCODE_OP_IMM = 7'h13;  // I-type: addi/slti/sltiu/xori/ori/andi/slli/srli/srai
    localparam logic [6:0] OPCODE_AUIPC  = 7'h17;  // U-type: auipc
    localparam logic [6:0] OPCODE_STORE  = 7'h23;  // S-type: sb/sh/sw
    localparam logic [6:0] OPCODE_LUI    = 7'h37;  // U-type: lui
    localparam logic [6:0] OPCODE_BRANCH = 7'h63;  // B-type: beq/bne/blt/bge/bltu/bgeu
    localparam logic [6:0] OPCODE_JALR   = 7'h67;  // I-type: jalr
    localparam logic [6:0] OPCODE_JAL    = 7'h6F;  // J-type: jal

    logic [6:0] opcode;
    logic [31:0] imm_i;
    logic [31:0] imm_s;
    logic [31:0] imm_b;
    logic [31:0] imm_u;
    logic [31:0] imm_j;

    always_comb begin : imm_decode
        opcode = insn[6:0];

        // Parallel wire fan-out for all five RISC-V immediate formats (zero logic gates).
        imm_i = {{20{insn[31]}}, insn[31:20]};
        imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
        imm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
        imm_u = {insn[31:12], 12'd0};
        imm_j = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'b0};

        imm = 32'd0;
        case (opcode)
            OPCODE_LOAD,
            OPCODE_OP_IMM,
            OPCODE_JALR:   imm = imm_i;
            OPCODE_STORE:  imm = imm_s;
            OPCODE_BRANCH: imm = imm_b;
            OPCODE_LUI,
            OPCODE_AUIPC:  imm = imm_u;
            OPCODE_JAL:    imm = imm_j;
            default:       imm = 32'd0;
        endcase
    end

endmodule
