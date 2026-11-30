// =============================================================================
// alu.sv — 32-bit combinational Arithmetic Logic Unit (ALU) and barrel shifter
//
// Purpose:
//   Execute all 10 register-register / register-immediate RV32I ALU operations
//   (ADD, SUB, SLL, SLT, SLTU, XOR, SRL, SRA, OR, AND) in a single cycle with
//   one shared 33-bit adder/subtractor and one reversible 5-stage barrel shifter.
//
// Usage:
//   Instantiate `alu u_alu (.a, .b, .op, .result, .zero)` inside the datapath,
//   or simulate standalone via `make -C systems/brain/tb MODULE=test_alu`.
//
// Clock Domain:
//   None (purely combinational; zero sequential state or inferred latches).
//
// Ports:
//   input  logic [31:0] a      — First 32-bit operand (rs1).
//   input  logic [31:0] b      — Second 32-bit operand (rs2 or sign-extended imm).
//   input  logic [3:0]  op     — Operation selector {alt, funct3[2:0]} (alt=insn[30] on OP/shifts, 0 on non-shift OP-IMM).
//   output logic [31:0] result — 32-bit wrapped/logical/comparison result.
//   output logic        zero   — Asserted (1'b1) iff result == 32'd0.
//
// Invariants:
//   - Reserved 4-bit op encodings deterministically drive result = 32'd0.
//   - Shift counts mask b to its low 5 bits (b[4:0], range 0..31).
//   - Signed comparison (SLT) uses N ^ V from the 33-bit adder/subtractor;
//     unsigned comparison (SLTU) uses inverted carry-out (~carry_out).
// =============================================================================

module alu (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [3:0]  op,
    output logic [31:0] result,
    output logic        zero
);  // ALU module port list

    // -------------------------------------------------------------------------
    // Operation Selectors: op = {alt, funct3[2:0]}
    // -------------------------------------------------------------------------
    localparam logic [3:0] ALU_ADD  = 4'b0000;
    localparam logic [3:0] ALU_SUB  = 4'b1000;
    localparam logic [3:0] ALU_SLL  = 4'b0001;
    localparam logic [3:0] ALU_SLT  = 4'b0010;
    localparam logic [3:0] ALU_SLTU = 4'b0011;
    localparam logic [3:0] ALU_XOR  = 4'b0100;
    localparam logic [3:0] ALU_SRL  = 4'b0101;
    localparam logic [3:0] ALU_SRA  = 4'b1101;
    localparam logic [3:0] ALU_OR   = 4'b0110;
    localparam logic [3:0] ALU_AND  = 4'b0111;

    // -------------------------------------------------------------------------
    // Shared 33-Bit Adder / Subtractor & Signed/Unsigned Comparison Flags
    // -------------------------------------------------------------------------
    logic        is_sub;
    logic [31:0] b_eff;
    logic [31:0] sum;
    logic        carry_out;
    logic        signed_overflow;
    logic        lt_signed;
    logic        lt_unsigned;

    always_comb begin : adder_subtractor
        // SUB, SLT, and SLTU all evaluate a + (~b) + 1 in two's complement.
        is_sub = (op == ALU_SUB) || (op == ALU_SLT) || (op == ALU_SLTU);
        b_eff  = is_sub ? ~b : b;

        // 33-bit unsigned sum captures exact carry-out in Bit 32 for SLTU = ~carry_out.
        {carry_out, sum} = {1'b0, a} + {1'b0, b_eff} + {32'd0, is_sub};

        // Signed overflow occurs on subtraction iff a and b have opposite signs
        // and the wrapped result sign disagrees with minuend a[31].
        signed_overflow = (a[31] ^ b[31]) & (sum[31] ^ a[31]);
        lt_signed       = sum[31] ^ signed_overflow;
        lt_unsigned     = ~carry_out;
    end

    // -------------------------------------------------------------------------
    // Shared 5-Stage Logarithmic Barrel Shifter (Bit-Reversed for SLL)
    // -------------------------------------------------------------------------
    logic        is_left;
    logic        fill_bit;
    logic [4:0]  shamt;
    logic [31:0] shift_in;
    logic [31:0] s0;
    logic [31:0] s1;
    logic [31:0] s2;
    logic [31:0] s3;
    logic [31:0] s4;
    logic [31:0] shift_out;

    always_comb begin : barrel_shifter
        is_left  = (op == ALU_SLL);
        fill_bit = (op == ALU_SRA) ? a[31] : 1'b0;
        shamt    = b[4:0];

        for (int i = 0; i < 32; i++) begin
            shift_in[i] = is_left ? a[31 - i] : a[i];
        end

        // Five cascaded shift-by-1/2/4/8/16 stages cost 160 2:1 MUXes total.
        s0 = shamt[0] ? {fill_bit,       shift_in[31:1]} : shift_in;
        s1 = shamt[1] ? {{2{fill_bit}},  s0[31:2]}       : s0;
        s2 = shamt[2] ? {{4{fill_bit}},  s1[31:4]}       : s1;
        s3 = shamt[3] ? {{8{fill_bit}},  s2[31:8]}       : s2;
        s4 = shamt[4] ? {{16{fill_bit}}, s3[31:16]}      : s3;

        for (int i = 0; i < 32; i++) begin
            shift_out[i] = is_left ? s4[31 - i] : s4[i];
        end
    end

    // -------------------------------------------------------------------------
    // Output Multiplexer & Zero Flag
    // -------------------------------------------------------------------------
    always_comb begin : result_mux
        result = 32'd0;
        case (op)
            ALU_ADD,
            ALU_SUB:  result = sum;
            ALU_SLL,
            ALU_SRL,
            ALU_SRA:  result = shift_out;
            ALU_SLT:  result = {31'd0, lt_signed};
            ALU_SLTU: result = {31'd0, lt_unsigned};
            ALU_XOR:  result = a ^ b;
            ALU_OR:   result = a | b;
            ALU_AND:  result = a & b;
            default:  result = 32'd0;
        endcase
    end

    assign zero = (result == 32'd0);

endmodule
