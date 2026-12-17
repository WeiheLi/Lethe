`timescale 1ns/1ps
// Testbench: drives vigil_core with the slots of a stimulus file written by
// `hwmodel stim` ("tick valid id" per line) and prints every report
// ("A|B id p td"), to be compared with the model's expected list.
// Parameters are set with -P at compile time (see run_sim.sh).
module vigil_tb;
    parameter integer ADDR_W = 11, L = 80, G = 8, TS_W = 16, P_W = 16, CLAMP = 0;
    reg clk = 0, rst = 1;
    reg in_valid = 0, win_tick = 0;
    reg [63:0] in_id = 0;
    wire slot_start, scan_busy;
    wire ra_valid, rb_valid;
    wire [63:0] ra_id, rb_id;
    wire [P_W-1:0] ra_p, rb_p;
    wire [TS_W-1:0] ra_td, rb_td;

    vigil_core #(.ADDR_W(ADDR_W), .L(L), .G(G), .TS_W(TS_W), .P_W(P_W), .CLAMP(CLAMP)) dut (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_id(in_id), .win_tick(win_tick),
        .slot_start(slot_start), .scan_busy(scan_busy),
        .ra_valid(ra_valid), .ra_id(ra_id), .ra_p(ra_p), .ra_td(ra_td),
        .rb_valid(rb_valid), .rb_id(rb_id), .rb_p(rb_p), .rb_td(rb_td));

    always #2 clk = ~clk;

    integer fin, fout, n, t, v;
    reg [63:0] id;
    reg [8*256-1:0] stim, outf;
    initial begin
        if (!$value$plusargs("stim=%s", stim)) begin $display("need +stim="); $finish; end
        if (!$value$plusargs("out=%s", outf)) begin $display("need +out="); $finish; end
        fin = $fopen(stim, "r"); fout = $fopen(outf, "w");
        repeat (4) @(posedge clk);
        rst = 0;
        // align: inputs are taken at the end of the R cycle (slot_start high)
        while (!$feof(fin)) begin
            n = $fscanf(fin, "%d %d %h\n", t, v, id);
            if (n == 3) begin
                @(negedge clk); while (!slot_start) @(negedge clk);
                if (t && scan_busy) begin $display("ERROR: tick while the sweep is busy"); $finish; end
                win_tick = t; in_valid = v; in_id = id;
                @(negedge clk);           // W cycle
                win_tick = 0; in_valid = 0;
            end
        end
        repeat (8) @(posedge clk);
        $fclose(fout); $fclose(fin);
        $finish;
    end

    // reports are registered at the end of the W cycle and visible in the next R cycle
    always @(posedge clk) begin
        #1;
        if (slot_start && !rst) begin
            if (ra_valid) $fwrite(fout, "A %016h %0d %0d\n", ra_id, ra_p, ra_td);
            if (rb_valid) $fwrite(fout, "B %016h %0d %0d\n", rb_id, rb_p, rb_td);
        end
    end
endmodule
