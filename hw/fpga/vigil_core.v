`timescale 1ns/1ps
// ---------------------------------------------------------------------------
// Vigil on an FPGA: Algorithm 1 of the paper with two rows (d = 2), rho = 2.
//
// Each row is one true dual-port block RAM. The core works in two-cycle
// slots: in the first cycle (R) it reads, in the second (W) it decides and
// writes back. Port A serves the arrival of the slot (at most one); port B
// serves the window-end scan, which for the window that has just closed runs
// during the next window, one bucket per slot. A window boundary is signalled
// by `win_tick` (with or without an arrival in the same slot; the tick comes
// first). The sweep of 2 * 2^ADDR_W buckets must end before the next tick.
//
// Scan and arrivals: both read their buckets in the same R cycle. If the
// arrival writes the bucket the scan is visiting, the scan's result is stale:
// it writes nothing, emits nothing, and visits the bucket again in the next
// slot. Otherwise the arrival is ordered before the scan visit.
//
// Reports: port `ra_*` carries a report emitted by an arrival that finds its
// own entry overdue (Line 4 of Alg. 1: the item returned before the lagging
// scan reached its bucket); port `rb_*` carries the scan's reports. Both name
// the window t_last + g. In a slot with both, the arrival's comes first.
//
// Field widths are parameters: Vigil uses TS_W = P_W = 16; Vigil-B uses
// P_W = ceil(log2(W+1)) and TS_W = P_W + 1 with the scan clamping each silence
// at CLAMP = 2^TS_W - 3, so that a silence never wraps even though the scan
// lags by one window.
// ---------------------------------------------------------------------------
`default_nettype none

module vigil_core #(
    parameter integer ADDR_W = 11,   // buckets per row = 2**ADDR_W
    parameter integer L      = 80,
    parameter integer G      = 8,
    parameter integer ID_W   = 64,
    parameter integer TS_W   = 16,
    parameter integer P_W    = 16,
    parameter integer CLAMP  = 0     // 0: no clamp (TS_W = 16); else the clamp S
) (
    input  wire              clk,
    input  wire              rst,
    input  wire              in_valid,
    input  wire [ID_W-1:0]   in_id,
    input  wire              win_tick,
    output wire              slot_start,     // high in the R cycle: inputs are taken
    output wire              scan_busy,
    output reg               ra_valid,
    output reg  [ID_W-1:0]   ra_id,
    output reg  [P_W-1:0]    ra_p,
    output reg  [TS_W-1:0]   ra_td,
    output reg               rb_valid,
    output reg  [ID_W-1:0]   rb_id,
    output reg  [P_W-1:0]    rb_p,
    output reg  [TS_W-1:0]   rb_td
);
    localparam integer BW    = ID_W + P_W + TS_W + 1;
    localparam integer DEPTH = 1 << ADDR_W;
    localparam integer RW    = P_W + 2;          // rank width: 0, count, or MAX
    localparam [RW-1:0] RMAX = {RW{1'b1}};

    // bucket layout {r, tau, P, id}
    `define F_ID(v)  v[ID_W-1:0]
    `define F_P(v)   v[ID_W+P_W-1:ID_W]
    `define F_TS(v)  v[ID_W+P_W+TS_W-1:ID_W+P_W]
    `define F_R(v)   v[BW-1]

    reg phase;                                  // 0: R, 1: W
    wire ph_r = (phase == 1'b0);
    assign slot_start = ph_r;
    always @(posedge clk) phase <= rst ? 1'b0 : ~phase;

    // ---------------- window and scan state --------------------------------
    reg [TS_W-1:0] cw;                          // current window (mod 2^TS_W)
    reg            sweeping;
    reg [ADDR_W:0] sptr;                        // {row, address}
    assign scan_busy = sweeping;

    // ---------------- hashes: fold the key, multiply, take the top bits -----
    wire [31:0] fold = in_id[63:32] ^ in_id[31:0];
    wire [63:0] m0 = fold * 32'h9E3779B1;
    wire [63:0] m1 = fold * 32'h85EBCA77;
    wire [ADDR_W-1:0] h0 = m0[31 -: ADDR_W];
    wire [ADDR_W-1:0] h1 = m1[31 -: ADDR_W];

    reg [ADDR_W-1:0] a0, a1;
    reg [ID_W-1:0]   rid;
    reg              rvalid;
    reg [TS_W-1:0]   rcw;                       // window of the slot (after its tick)
    reg              rsweep;                    // scan visits a bucket in this slot
    reg [ADDR_W:0]   rsptr;

    wire [TS_W-1:0] cw_next = win_tick ? cw + 1'b1 : cw;

    always @(posedge clk) begin
        if (rst) begin
            rvalid <= 1'b0; rsweep <= 1'b0;
        end else if (ph_r) begin
            rvalid <= in_valid; rid <= in_id; a0 <= h0; a1 <= h1; rcw <= cw_next;
            rsweep <= sweeping | win_tick;
            rsptr  <= win_tick ? {(ADDR_W+1){1'b0}} : sptr;
        end
    end

    // ---------------- memories ----------------------------------------------
    wire [ADDR_W-1:0] adr_a0 = ph_r ? h0 : a0;
    wire [ADDR_W-1:0] adr_a1 = ph_r ? h1 : a1;
    wire [ADDR_W:0]   sp_now = ph_r ? (win_tick ? {(ADDR_W+1){1'b0}} : sptr) : rsptr;
    wire [ADDR_W-1:0] adr_b  = sp_now[ADDR_W-1:0];

    reg we_a0, we_a1, we_b0, we_b1;
    reg [BW-1:0] wd_a, wd_b;
    (* ram_style = "block" *) reg [BW-1:0] mem0 [0:DEPTH-1];
    (* ram_style = "block" *) reg [BW-1:0] mem1 [0:DEPTH-1];
    reg [BW-1:0] qa0, qa1, qb0, qb1;
    integer ii;
    initial begin
        for (ii = 0; ii < DEPTH; ii = ii + 1) begin mem0[ii] = {BW{1'b0}}; mem1[ii] = {BW{1'b0}}; end
        qa0 = 0; qa1 = 0; qb0 = 0; qb1 = 0;
    end
    always @(posedge clk) begin if (we_a0) mem0[adr_a0] <= wd_a; qa0 <= mem0[adr_a0]; end
    always @(posedge clk) begin if (we_b0) mem0[adr_b]  <= wd_b; qb0 <= mem0[adr_b];  end
    always @(posedge clk) begin if (we_a1) mem1[adr_a1] <= wd_a; qa1 <= mem1[adr_a1]; end
    always @(posedge clk) begin if (we_b1) mem1[adr_b]  <= wd_b; qb1 <= mem1[adr_b];  end

    // ---------------- arrival decision (W cycle) -----------------------------
    wire [BW-1:0] b0 = qa0, b1 = qa1;
    wire [TS_W-1:0] s0 = rcw - `F_TS(b0);
    wire [TS_W-1:0] s1 = rcw - `F_TS(b1);
    wire nz0 = |`F_P(b0), nz1 = |`F_P(b1);
    wire es0 = `F_P(b0) >= L, es1 = `F_P(b1) >= L;
    // dormant: s > 2 min(P, L)
    wire [P_W-1:0] pc0 = es0 ? L[P_W-1:0] : `F_P(b0);
    wire [P_W-1:0] pc1 = es1 ? L[P_W-1:0] : `F_P(b1);
    wire dm0 = {1'b0, s0} > {pc0, 1'b0};
    wire dm1 = {1'b0, s1} > {pc1, 1'b0};
    wire [RW-1:0] r0 = (!nz0 || (`F_R(b0) && dm0)) ? {RW{1'b0}} : (es0 ? RMAX : {2'b00, `F_P(b0)});
    wire [RW-1:0] r1 = (!nz1 || (`F_R(b1) && dm1)) ? {RW{1'b0}} : (es1 ? RMAX : {2'b00, `F_P(b1)});
    // ties to the longer silence, an empty bucket counting as the longest; then row 0
    wire [TS_W:0] t0 = nz0 ? {1'b0, s0} : {1'b1, {TS_W{1'b0}}};
    wire [TS_W:0] t1 = nz1 ? {1'b0, s1} : {1'b1, {TS_W{1'b0}}};
    wire pick1 = (r1 < r0) || ((r1 == r0) && (t1 > t0));

    wire hit0 = rvalid && nz0 && (`F_ID(b0) == rid);
    wire hit1 = rvalid && nz1 && (`F_ID(b1) == rid) && !hit0;
    wire hit  = hit0 | hit1;
    wire [BW-1:0]   hb = hit0 ? b0 : b1;
    wire [TS_W-1:0] hs = hit0 ? s0 : s1;
    wire h_due = !`F_R(hb) && (`F_P(hb) >= L) && (hs > G);
    wire [P_W-1:0] hp = (hs != 0) ? `F_P(hb) + 1'b1 : `F_P(hb);
    wire [TS_W-1:0] htau = (hs != 0) ? rcw : `F_TS(hb);
    wire [BW-1:0] wd_hit = {1'b0, htau, hp, `F_ID(hb)};

    wire [BW-1:0]   vb = pick1 ? b1 : b0;
    wire [RW-1:0]   vr = pick1 ? r1 : r0;
    wire            vd = pick1 ? dm1 : dm0;
    wire do_install = rvalid && !hit && (vr == {RW{1'b0}});
    wire do_drain   = rvalid && !hit && (vr != {RW{1'b0}}) && (vr != RMAX) && vd;
    wire drain_out  = do_drain && (`F_P(vb) == {{(P_W-1){1'b0}}, 1'b1});
    wire [BW-1:0] wd_inst  = {1'b0, rcw, {{(P_W-1){1'b0}}, 1'b1}, rid};
    wire [BW-1:0] wd_drain = {`F_R(vb), `F_TS(vb), `F_P(vb) - 1'b1, `F_ID(vb)};

    wire a_write = hit || do_install || do_drain;
    wire a_row   = hit ? hit1 : pick1;
    wire [ADDR_W-1:0] a_addr = a_row ? a1 : a0;

    // ---------------- scan decision (W cycle) --------------------------------
    wire              srow = rsptr[ADDR_W];
    wire [BW-1:0]     sb   = srow ? qb1 : qb0;
    // the scan of window cw-1 runs in window cw: due if silence >= g at cw-1
    wire [TS_W-1:0]   ss   = (rcw - 1'b1) - `F_TS(sb);
    wire s_nz  = |`F_P(sb);
    // a bucket an arrival has already touched in window cw is not silent at cw-1
    wire s_cur = (`F_TS(sb) == rcw);
    wire s_due = s_nz && !s_cur && !`F_R(sb) && (`F_P(sb) >= L) && (ss >= G);
    wire s_clamp = (CLAMP != 0) && s_nz && !s_cur && (ss >= CLAMP);
    wire [TS_W-1:0] s_tau = s_clamp ? (rcw - 1'b1 - CLAMP[TS_W-1:0]) : `F_TS(sb);
    wire [BW-1:0] wd_scan = {s_due ? 1'b1 : `F_R(sb), s_tau, `F_P(sb), `F_ID(sb)};
    wire conflict = a_write && (a_row == srow) && (a_addr == rsptr[ADDR_W-1:0]);
    wire s_go = rsweep && !conflict;

    always @(*) begin
        we_a0 = 0; we_a1 = 0; we_b0 = 0; we_b1 = 0; wd_a = {BW{1'b0}}; wd_b = wd_scan;
        if (!ph_r) begin
            if (a_write) begin
                wd_a = hit ? wd_hit : ((do_install || drain_out) ? wd_inst : wd_drain);
                if (a_row) we_a1 = 1; else we_a0 = 1;
            end
            if (s_go && (s_due || s_clamp)) begin
                if (srow) we_b1 = 1; else we_b0 = 1;
            end
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            cw <= {TS_W{1'b0}}; sweeping <= 1'b0; sptr <= {(ADDR_W+1){1'b0}};
            ra_valid <= 0; rb_valid <= 0;
        end else if (ph_r) begin
            ra_valid <= 0; rb_valid <= 0;
            if (win_tick) begin cw <= cw + 1'b1; sweeping <= 1'b1; sptr <= {(ADDR_W+1){1'b0}}; end
        end else begin
            ra_valid <= hit && h_due;
            ra_id <= `F_ID(hb); ra_p <= `F_P(hb); ra_td <= `F_TS(hb) + G[TS_W-1:0];
            rb_valid <= s_go && s_due;
            rb_id <= `F_ID(sb); rb_p <= `F_P(sb); rb_td <= `F_TS(sb) + G[TS_W-1:0];
            if (s_go) begin
                if (rsptr == {(ADDR_W+1){1'b1}}) sweeping <= 1'b0;
                sptr <= rsptr + 1'b1;
            end else if (rsweep) sptr <= rsptr;
        end
    end
endmodule

`default_nettype wire
