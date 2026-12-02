// =============================================================================
// uart.sv — 16x-oversampled full-duplex 8N1 UART controller with TX/RX FIFOs
//
// Purpose:
//   Provide a zero-wait memory-mapped serial console (`UART0`, 115,200 baud) and
//   high-speed vision telemetry link (`UART1`, 2,000,000 baud) with internal
//   2-stage `rx_pin` synchronization, Bresenham fractional 16x oversampling,
//   16-byte circular TX/RX FIFOs, and framing-error / overrun detection.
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
//   - Register map matches `oracle.py` Uart0: `0x0 TXDATA`, `0x4 RXDATA` (destructive pop),
//     `0x8 STATUS` (`{RX_VALID, TX_EMPTY, TX_READY}`), `0xC BAUDDIV` (writes clamp `0 -> 1`).
//   - Both TX (`tx_shifter_fsm`) and RX (`rx_bresenham_tick`) share `eff_bauddiv = max(16, bauddiv_reg)`,
//     with RX emitting exactly 16 sample ticks per bit (`os_acc + 16 mod eff_bauddiv`).
//   - FIFO memory arrays omit bulk element reset so small `16x8` queues map cleanly to compact `DFFE`
//     flip-flops on Gowin FPGAs without wasting global reset routing.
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
);  // Full-duplex 8N1 UART with fractional 16x oversampling and circular FIFOs

    localparam int unsigned PTR_W = (FIFO_DEPTH >= 2) ? $clog2(FIFO_DEPTH) : 1;
    localparam int unsigned CNT_W = PTR_W + 1;

    // Register byte offsets matching `systems/brain/sim/oracle.py` Uart0.
    localparam logic [3:0] REG_TXDATA  = 4'h0;
    localparam logic [3:0] REG_RXDATA  = 4'h4;
    localparam logic [3:0] REG_STATUS  = 4'h8;
    localparam logic [3:0] REG_BAUDDIV = 4'hC;

    localparam logic [31:0] DEFAULT_BAUDDIV =
        ((DEFAULT_BAUD > 0) && (CLK_HZ >= DEFAULT_BAUD)) ? (CLK_HZ / DEFAULT_BAUD) : 32'd1;
    localparam logic [31:0] MIN_OS_DIV      = 32'd16;
    // 0-indexed oversample tick thresholds: 8 ticks (0..7) reach 0.5 T_bit; 16 ticks (0..15) span 1.0 T_bit.
    localparam logic [3:0]  OS_MID_TICK     = 4'd7;
    localparam logic [3:0]  OS_BIT_TICKS    = 4'd15;
    localparam logic [2:0]  LAST_DATA_BIT   = 3'd7;
    localparam logic [CNT_W-1:0] FIFO_CAP   = FIFO_DEPTH[CNT_W-1:0];

    // Guard invalid FIFO depths (must be power of two >= 2) and zero baud rates at elaboration time.
    generate
        if ((FIFO_DEPTH < 2) || ((FIFO_DEPTH & (FIFO_DEPTH - 1)) != 0) || (DEFAULT_BAUD == 0)) begin : gen_invalid_cfg
            $error("uart requires power-of-two FIFO_DEPTH >= 2 and DEFAULT_BAUD > 0");
        end
    endgenerate

    typedef enum logic [1:0] {
        TX_IDLE  = 2'd0,
        TX_START = 2'd1,
        TX_DATA  = 2'd2,
        TX_STOP  = 2'd3
    } tx_state_t;

    typedef enum logic [2:0] {
        RX_IDLE      = 3'd0,
        RX_START     = 3'd1,
        RX_DATA      = 3'd2,
        RX_STOP      = 3'd3,
        RX_WAIT_IDLE = 3'd4
    } rx_state_t;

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

    // TX FIFO storage and pointers (memory array omitted from reset to avoid global clear routing).
    logic [7:0]       tx_mem [0:FIFO_DEPTH-1];
    logic [PTR_W-1:0] tx_wr_ptr;
    logic [PTR_W-1:0] tx_rd_ptr;
    logic [CNT_W-1:0] tx_count;
    logic [7:0]       tx_head;
    logic             tx_empty;
    logic             tx_full;
    logic             tx_push;
    logic             tx_pop;

    // RX FIFO storage and pointers.
    logic [7:0]       rx_mem [0:FIFO_DEPTH-1];
    logic [PTR_W-1:0] rx_wr_ptr;
    logic [PTR_W-1:0] rx_rd_ptr;
    logic [CNT_W-1:0] rx_count;
    logic [7:0]       rx_head;
    logic             rx_empty;
    logic             rx_full;
    logic             rx_push_valid;
    logic [7:0]       rx_push_byte;
    logic             rx_pop;
    logic             rx_push_en;

    // TX FSM state.
    tx_state_t   tx_state;
    logic [31:0] tx_baud_cnt;
    logic [2:0]  tx_bit_idx;
    logic [7:0]  tx_shift;
    logic        tx_busy;

    // RX 16x Bresenham accumulator and FSM state.
    rx_state_t   rx_state;
    logic [31:0] rx_os_acc;
    logic        rx_os_tick;
    logic [31:0] rx_os_next;
    logic [3:0]  rx_os_cnt;
    logic [2:0]  rx_bit_idx;
    logic [7:0]  rx_shift;

    assign tx_head  = tx_mem[tx_rd_ptr];
    assign tx_empty = (tx_count == {CNT_W{1'b0}});
    assign tx_full  = (tx_count == FIFO_CAP);
    assign tx_busy  = (tx_state != TX_IDLE);

    assign rx_head  = rx_mem[rx_rd_ptr];
    assign rx_empty = (rx_count == {CNT_W{1'b0}});
    assign rx_full  = (rx_count == FIFO_CAP);

    assign bus_ready  = 1'b1;
    assign tx_push    = bus_valid && bus_we && (bus_addr == REG_TXDATA) && !tx_full;
    assign tx_pop     = (tx_state == TX_IDLE) && !tx_empty;
    assign rx_pop     = bus_valid && !bus_we && (bus_addr == REG_RXDATA) && !rx_empty;
    // Allow simultaneous push+pop when full so draining via MMIO frees a slot on the same clock edge.
    assign rx_push_en = rx_push_valid && (!rx_full || rx_pop);

    // Combinational MMIO read multiplexer (`TXDATA` reads 0; `RXDATA` exposes head before pop).
    always_comb begin : mmio_read_mux
        bus_rdata = 32'd0;
        case (bus_addr)
            REG_TXDATA:  bus_rdata = 32'd0;
            REG_RXDATA:  bus_rdata = {24'd0, rx_empty ? 8'd0 : rx_head};
            REG_STATUS:  bus_rdata = {29'd0, ~rx_empty, (tx_empty && !tx_busy), ~tx_full};
            REG_BAUDDIV: bus_rdata = bauddiv_reg;
            default:     bus_rdata = 32'd0;
        endcase
    end

    // Programmable baud divider (clamps 0 -> 1 to match `oracle.py`) and TX circular FIFO.
    always_ff @(posedge clk or negedge rst_n) begin : mmio_baud_and_tx_fifo
        if (!rst_n) begin
            bauddiv_reg <= DEFAULT_BAUDDIV;
            tx_wr_ptr   <= {PTR_W{1'b0}};
            tx_rd_ptr   <= {PTR_W{1'b0}};
            tx_count    <= {CNT_W{1'b0}};
        end else begin
            if (bus_valid && bus_we && (bus_addr == REG_BAUDDIV)) begin
                bauddiv_reg <= (bus_wdata == 32'd0) ? 32'd1 : bus_wdata;
            end
            if (tx_push) begin
                tx_mem[tx_wr_ptr] <= bus_wdata[7:0];
                tx_wr_ptr         <= tx_wr_ptr + {{(PTR_W - 1){1'b0}}, 1'b1};
            end
            if (tx_pop) begin
                tx_rd_ptr <= tx_rd_ptr + {{(PTR_W - 1){1'b0}}, 1'b1};
            end
            if (tx_push && !tx_pop) begin
                tx_count <= tx_count + {{(CNT_W - 1){1'b0}}, 1'b1};
            end else if (!tx_push && tx_pop) begin
                tx_count <= tx_count - {{(CNT_W - 1){1'b0}}, 1'b1};
            end
        end
    end

    // RX circular FIFO and overrun pulse generator.
    always_ff @(posedge clk or negedge rst_n) begin : rx_fifo_ctrl
        if (!rst_n) begin
            rx_wr_ptr  <= {PTR_W{1'b0}};
            rx_rd_ptr  <= {PTR_W{1'b0}};
            rx_count   <= {CNT_W{1'b0}};
            rx_overrun <= 1'b0;
        end else begin
            rx_overrun <= 1'b0;
            if (rx_push_en) begin
                rx_mem[rx_wr_ptr] <= rx_push_byte;
                rx_wr_ptr         <= rx_wr_ptr + {{(PTR_W - 1){1'b0}}, 1'b1};
            end else if (rx_push_valid) begin
                rx_overrun <= 1'b1;
            end
            if (rx_pop) begin
                rx_rd_ptr <= rx_rd_ptr + {{(PTR_W - 1){1'b0}}, 1'b1};
            end
            if (rx_push_en && !rx_pop) begin
                rx_count <= rx_count + {{(CNT_W - 1){1'b0}}, 1'b1};
            end else if (!rx_push_en && rx_pop) begin
                rx_count <= rx_count - {{(CNT_W - 1){1'b0}}, 1'b1};
            end
        end
    end

    // 8N1 transmitter FSM: registered `tx_pin` keeps idle/reset glitch-free high.
    always_ff @(posedge clk or negedge rst_n) begin : tx_shifter_fsm
        if (!rst_n) begin
            tx_state    <= TX_IDLE;
            tx_baud_cnt <= 32'd0;
            tx_bit_idx  <= 3'd0;
            tx_shift    <= 8'd0;
            tx_pin      <= 1'b1;
        end else begin
            case (tx_state)
                TX_IDLE: begin
                    tx_pin      <= 1'b1;
                    tx_baud_cnt <= 32'd0;
                    if (!tx_empty) begin
                        tx_shift   <= tx_head;
                        tx_bit_idx <= 3'd0;
                        tx_pin     <= 1'b0;
                        tx_state   <= TX_START;
                    end
                end
                TX_START: begin
                    tx_pin <= 1'b0;
                    if (tx_baud_cnt >= (eff_bauddiv - 32'd1)) begin
                        tx_baud_cnt <= 32'd0;
                        tx_pin      <= tx_shift[0];
                        tx_state    <= TX_DATA;
                    end else begin
                        tx_baud_cnt <= tx_baud_cnt + 32'd1;
                    end
                end
                TX_DATA: begin
                    tx_pin <= tx_shift[0];
                    if (tx_baud_cnt >= (eff_bauddiv - 32'd1)) begin
                        tx_baud_cnt <= 32'd0;
                        if (tx_bit_idx == LAST_DATA_BIT) begin
                            tx_pin   <= 1'b1;
                            tx_state <= TX_STOP;
                        end else begin
                            tx_shift   <= {1'b0, tx_shift[7:1]};
                            tx_bit_idx <= tx_bit_idx + 3'd1;
                            tx_pin     <= tx_shift[1];
                        end
                    end else begin
                        tx_baud_cnt <= tx_baud_cnt + 32'd1;
                    end
                end
                TX_STOP: begin
                    tx_pin <= 1'b1;
                    if (tx_baud_cnt >= (eff_bauddiv - 32'd1)) begin
                        tx_baud_cnt <= 32'd0;
                        tx_state    <= TX_IDLE;
                    end else begin
                        tx_baud_cnt <= tx_baud_cnt + 32'd1;
                    end
                end
                default: tx_state <= TX_IDLE;
            endcase
        end
    end

    // Fractional Bresenham 16x oversampler: emits 16 sample ticks per `eff_bauddiv` clocks.
    // Because eff_bauddiv >= 16, comparing rx_os_acc >= (eff_bauddiv - 16) avoids 33-bit overflow.
    always_comb begin : rx_bresenham_tick
        rx_os_tick = (rx_os_acc >= (eff_bauddiv - MIN_OS_DIV));
        rx_os_next = rx_os_tick
            ? (rx_os_acc - (eff_bauddiv - MIN_OS_DIV))
            : (rx_os_acc + MIN_OS_DIV);
    end

    // 16x-oversampled 8N1 receiver FSM with half-bit glitch rejection and framing error guard.
    always_ff @(posedge clk or negedge rst_n) begin : rx_oversample_fsm
        if (!rst_n) begin
            rx_state      <= RX_IDLE;
            rx_os_acc     <= 32'd0;
            rx_os_cnt     <= 4'd0;
            rx_bit_idx    <= 3'd0;
            rx_shift      <= 8'd0;
            rx_frame_err  <= 1'b0;
            rx_push_valid <= 1'b0;
            rx_push_byte  <= 8'd0;
        end else begin
            rx_frame_err  <= 1'b0;
            rx_push_valid <= 1'b0;
            case (rx_state)
                RX_IDLE: begin
                    rx_os_acc <= 32'd0;
                    rx_os_cnt <= 4'd0;
                    if (!rx_sync) begin
                        rx_state <= RX_START;
                    end
                end
                RX_START: begin
                    rx_os_acc <= rx_os_next;
                    if (rx_os_tick) begin
                        if (rx_os_cnt == OS_MID_TICK) begin
                            rx_os_cnt  <= 4'd0;
                            rx_bit_idx <= 3'd0;
                            rx_state   <= !rx_sync ? RX_DATA : RX_IDLE;
                        end else begin
                            rx_os_cnt <= rx_os_cnt + 4'd1;
                        end
                    end
                end
                RX_DATA: begin
                    rx_os_acc <= rx_os_next;
                    if (rx_os_tick) begin
                        if (rx_os_cnt == OS_BIT_TICKS) begin
                            rx_os_cnt <= 4'd0;
                            rx_shift  <= {rx_sync, rx_shift[7:1]};
                            if (rx_bit_idx == LAST_DATA_BIT) begin
                                rx_state <= RX_STOP;
                            end else begin
                                rx_bit_idx <= rx_bit_idx + 3'd1;
                            end
                        end else begin
                            rx_os_cnt <= rx_os_cnt + 4'd1;
                        end
                    end
                end
                RX_STOP: begin
                    rx_os_acc <= rx_os_next;
                    if (rx_os_tick) begin
                        if (rx_os_cnt == OS_BIT_TICKS) begin
                            rx_os_cnt <= 4'd0;
                            if (rx_sync) begin
                                rx_push_valid <= 1'b1;
                                rx_push_byte  <= rx_shift;
                                rx_state      <= RX_IDLE;
                            end else begin
                                rx_frame_err <= 1'b1;
                                rx_state     <= RX_WAIT_IDLE;
                            end
                        end else begin
                            rx_os_cnt <= rx_os_cnt + 4'd1;
                        end
                    end
                end
                RX_WAIT_IDLE: begin
                    if (rx_sync) begin
                        rx_state <= RX_IDLE;
                    end
                end
                default: rx_state <= RX_IDLE;
            endcase
        end
    end

endmodule
