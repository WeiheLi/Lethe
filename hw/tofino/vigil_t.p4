/* Vigil-T: the switch variant of Vigil (Sec. 5.2 of the paper), P4_16 for
 * the Tofino Native Architecture (Tofino 1).
 *
 * Two rows of BUCKETS buckets. A bucket is a 64-bit key (two 32-bit
 * registers), a 16-bit count P, the 16-bit window tau of the last arrival,
 * and a flag r (reported). The control plane writes the current window c into
 * register `win` at each window boundary and starts the packet generator,
 * which emits one scan packet per bucket (batch = row, packet = index).
 *
 * Data packet, item f = (src IPv4, dst IPv4), first pass:
 *   keys:   compare f with both stored keys (an item is never stored twice);
 *   tau:    on a hit, tau <- c; the old tau gives the silence s = c - tau;
 *   half:   s' = (s + 1) >> 1, so that s' > min(P, L) exactly when s > 2 min(P, L) (rho = 2);
 *   count:  on a hit, P <- P + 1 if s != 0; otherwise read P;
 *   flags:  on a hit, r <- 0 (old r kept for the overdue test);
 *   decide: a hit on an established, unreported entry silent for over g
 *           windows emits its report (dated tau + g); a table miss takes the
 *           first bucket, in row order, that is empty (P = 0) or dormant
 *           (s' > min(P, L)), and resubmits the packet to write it;
 * resubmitted pass: writes key, tau = c, P = 1, r = 0 into the chosen row.
 * Scan packet for (row, i), in window c (the scan of c - 1 lags one window):
 *   reports and flags an established, unreported bucket with s >= g + 1.
 * With g + 1 <= 2L, an established, unreported entry is never dormant.
 * Reports go to the control plane as digests (key, count, window tau + g).
 */
#include <core.p4>
#include <tna.p4>

#ifndef ROW_BITS
#define ROW_BITS 16                 /* 2^16 buckets a row */
#endif
#define BUCKETS (1 << ROW_BITS)
#ifndef L_THRESH
#define L_THRESH 80
#endif
#ifndef G_SIL
#define G_SIL 8
#endif

typedef bit<ROW_BITS> idx_t;
const bit<16> L = L_THRESH;
const bit<16> G = G_SIL;
const bit<16> G1 = G_SIL + 1;

header ethernet_h { bit<48> dst; bit<48> src; bit<16> ether_type; }
header ipv4_h {
    bit<4> version; bit<4> ihl; bit<8> diffserv; bit<16> total_len;
    bit<16> identification; bit<3> flags; bit<13> frag_offset;
    bit<8> ttl; bit<8> protocol; bit<16> hdr_checksum;
    bit<32> src_addr; bit<32> dst_addr;
}
/* resubmit data (64 bits on Tofino 1): which row to write */
header resub_h { bit<8> take_row; bit<56> pad; }

struct headers_t {
    pktgen_timer_header_t scan;
    ethernet_h ethernet;
    ipv4_h ipv4;
}

struct report_t { bit<32> key_hi; bit<32> key_lo; bit<16> count; bit<16> td; }

struct meta_t {
    resub_h resub;
    bit<1>  is_scan;
    bit<1>  is_resub;
    bit<1>  scan_row;
    idx_t   i0;
    idx_t   i1;
    bit<32> key_hi;
    bit<32> key_lo;
    bit<16> c;
    bit<16> c1;
    bit<16> t0; bit<16> t1;
    bit<1>  e0h; bit<1> e0l; bit<1> e1h; bit<1> e1l;
    bit<1>  hit0; bit<1> hit1;
    bit<16> tau0; bit<16> tau1;
    bit<16> s0; bit<16> s1;
    bit<16> h0; bit<16> h1;
    bit<16> snz;             /* silence of the hit bucket is non-zero */
    bit<16> p0; bit<16> p1;
    bit<8>  r_old;
    bit<1>  due;
    bit<1>  ovd;
    bit<1>  rep;
    bit<1>  take0; bit<1> take1;
    bit<1>  pl0; bit<1> pl1;        /* count at least L */
    bit<1>  marked;
    bit<16> td;
    bit<16> p_rep;
}

/* ------------------------------------------------------------------ parser */
parser IgParser(packet_in pkt, out headers_t hdr, out meta_t md,
                out ingress_intrinsic_metadata_t ig_intr_md) {
    state start {
        pkt.extract(ig_intr_md);
        md.is_scan = 0; md.is_resub = 0;
        transition select(ig_intr_md.resubmit_flag) {
            1: parse_resubmit;
            0: parse_port_metadata;
        }
    }
    state parse_resubmit {
        pkt.extract(md.resub);
        md.is_resub = 1;
        transition parse_ethernet;
    }
    state parse_port_metadata {
        pkt.advance(PORT_METADATA_SIZE);
        transition select(ig_intr_md.ingress_port) {
            68: parse_scan;              /* pktgen port of pipe 0 */
            default: parse_ethernet;
        }
    }
    state parse_scan {
        pkt.extract(hdr.scan);
        md.is_scan = 1;
        transition accept;
    }
    state parse_ethernet {
        pkt.extract(hdr.ethernet);
        transition select(hdr.ethernet.ether_type) {
            0x0800: parse_ipv4;
            default: accept;
        }
    }
    state parse_ipv4 { pkt.extract(hdr.ipv4); transition accept; }
}

/* ----------------------------------------------------------------- ingress */
control Ingress(inout headers_t hdr, inout meta_t md,
                in ingress_intrinsic_metadata_t ig_intr_md,
                in ingress_intrinsic_metadata_from_parser_t ig_prsr_md,
                inout ingress_intrinsic_metadata_for_deparser_t ig_dprsr_md,
                inout ingress_intrinsic_metadata_for_tm_t ig_tm_md) {

    Hash<idx_t>(HashAlgorithm_t.CRC32) hash0;
    Hash<idx_t>(HashAlgorithm_t.CRC16) hash1;

    /* the current window, written by the control plane */
    Register<bit<16>, bit<1>>(1) win;
    RegisterAction<bit<16>, bit<1>, bit<16>>(win) win_read = {
        void apply(inout bit<16> v, out bit<16> rv) { rv = v; }
    };

    /* keys: two 32-bit halves per row */
    Register<bit<32>, idx_t>(BUCKETS) khi0;
    Register<bit<32>, idx_t>(BUCKETS) klo0;
    Register<bit<32>, idx_t>(BUCKETS) khi1;
    Register<bit<32>, idx_t>(BUCKETS) klo1;
#define KEY_ACTIONS(R, F)                                                         \
    RegisterAction<bit<32>, idx_t, bit<1>>(R) R##_cmp = {                         \
        void apply(inout bit<32> v, out bit<1> eq) {                              \
            if (v == md.F) { eq = 1; } else { eq = 0; } } };                      \
    RegisterAction<bit<32>, idx_t, bit<32>>(R) R##_write = {                      \
        void apply(inout bit<32> v) { v = md.F; } };                              \
    RegisterAction<bit<32>, idx_t, bit<32>>(R) R##_read = {                       \
        void apply(inout bit<32> v, out bit<32> rv) { rv = v; } };
    KEY_ACTIONS(khi0, key_hi)
    KEY_ACTIONS(klo0, key_lo)
    KEY_ACTIONS(khi1, key_hi)
    KEY_ACTIONS(klo1, key_lo)

    /* last window seen */
    /* an empty bucket starts at tau = 0xFFFF, so its halved silence is at least 1 and s' > P = 0 takes it */
    Register<bit<16>, idx_t>(BUCKETS, 0xFFFF) tau0;
    Register<bit<16>, idx_t>(BUCKETS, 0xFFFF) tau1;
#define TAU_ACTIONS(R)                                                            \
    RegisterAction<bit<16>, idx_t, bit<16>>(R) R##_hit = {                        \
        void apply(inout bit<16> v, out bit<16> rv) { rv = v; v = md.c; } };      \
    RegisterAction<bit<16>, idx_t, bit<16>>(R) R##_read = {                       \
        void apply(inout bit<16> v, out bit<16> rv) { rv = v; } };                \
    RegisterAction<bit<16>, idx_t, bit<16>>(R) R##_write = {                      \
        void apply(inout bit<16> v) { v = md.c; } };
    TAU_ACTIONS(tau0)
    TAU_ACTIONS(tau1)

    /* counts */
    Register<bit<16>, idx_t>(BUCKETS) cnt0;
    Register<bit<16>, idx_t>(BUCKETS) cnt1;
#define CNT_ACTIONS(R)                                                            \
    /* outputs carry the count, with bit 15 set when it is at least L */        \
    RegisterAction<bit<16>, idx_t, bit<16>>(R) R##_hit = {                        \
        void apply(inout bit<16> v, out bit<16> rv) {                             \
            if (v >= L) { rv = v | 0x8000; } else { rv = v; }                     \
            if (md.snz != 0) { v = v + 1; } } };                                  \
    RegisterAction<bit<16>, idx_t, bit<16>>(R) R##_read = {                       \
        void apply(inout bit<16> v, out bit<16> rv) {                             \
            if (v >= L) { rv = v | 0x8000; } else { rv = v; } } };                \
    RegisterAction<bit<16>, idx_t, bit<16>>(R) R##_write = {                      \
        void apply(inout bit<16> v) { v = 1; } };
    CNT_ACTIONS(cnt0)
    CNT_ACTIONS(cnt1)
#define CNT_TEST(R, H)                                                            \
    RegisterAction<bit<16>, idx_t, bit<1>>(R) R##_test = {                        \
        void apply(inout bit<16> v, out bit<1> rv) {                              \
            if (md.H > v || md.H > L) { rv = 1; } else { rv = 0; } } };
    CNT_TEST(cnt0, h0)
    CNT_TEST(cnt1, h1)

    /* flags */
    Register<bit<8>, idx_t>(BUCKETS) flg0;
    Register<bit<8>, idx_t>(BUCKETS) flg1;
#define FLG_ACTIONS(R)                                                            \
    RegisterAction<bit<8>, idx_t, bit<8>>(R) R##_clear = {                        \
        void apply(inout bit<8> v, out bit<8> rv) { rv = v; v = 0; } };           \
    RegisterAction<bit<8>, idx_t, bit<1>>(R) R##_mark = {                         \
        void apply(inout bit<8> v, out bit<1> rv) {                               \
            if (md.due == 1 && v == 0) { v = 1; rv = 1; } else { rv = 0; } } };
    FLG_ACTIONS(flg0)
    FLG_ACTIONS(flg1)
    /* on a hit: clear the flag; report if it was clear and the entry is overdue */
#define FLG_HIT(R)                                                                \
    RegisterAction<bit<8>, idx_t, bit<1>>(R) R##_hit = {                          \
        void apply(inout bit<8> v, out bit<1> rv) {                               \
            if (v == 0 && md.ovd == 1) { rv = 1; } else { rv = 0; } v = 0; } };
    FLG_HIT(flg0)
    FLG_HIT(flg1)

    /* dependent arithmetic, one operation per field and stage */
    action next_window()   { md.c1 = md.c + 1; }
    action silences()      { md.s0 = md.c - md.tau0; md.s1 = md.c - md.tau1;
                             md.t0 = md.c1 - md.tau0; md.t1 = md.c1 - md.tau1; }
    action halves()        { md.h0 = md.t0 >> 1; md.h1 = md.t1 >> 1; }
    action est_flags()     { md.pl0 = md.p0[15:15]; md.pl1 = md.p1[15:15]; }
    action set_ovd()       { md.ovd = 1; }
    action set_due()       { md.due = 1; }
    /* silence above g, as range matches (TCAM) */
    table t_ovd {
        key = { md.hit0 : exact; md.hit1 : exact; md.pl0 : exact; md.pl1 : exact;
                md.s0 : range; md.s1 : range; }
        actions = { set_ovd; NoAction; }
        const entries = {
            (1, 0, 1, 0, G1 .. 0xFFFF, 0 .. 0xFFFF) : set_ovd();
            (0, 1, 0, 1, 0 .. 0xFFFF, G1 .. 0xFFFF) : set_ovd();
        }
        default_action = NoAction();
        size = 4;
    }
    table t_due {
        key = { md.scan_row : exact; md.pl0 : exact; md.pl1 : exact; md.s0 : range; md.s1 : range; }
        actions = { set_due; NoAction; }
        const entries = {
            (0, 1, 0, G1 .. 0xFFFF, 0 .. 0xFFFF) : set_due();
            (1, 0, 1, 0 .. 0xFFFF, G1 .. 0xFFFF) : set_due();
        }
        default_action = NoAction();
        size = 4;
    }
    action date0()         { md.td = md.tau0 + G; md.p_rep = md.p0 & 0x7FFF; }
    action date1()         { md.td = md.tau1 + G; md.p_rep = md.p1 & 0x7FFF; }

    action forward(PortId_t port) { ig_tm_md.ucast_egress_port = port; }
    action drop() { ig_dprsr_md.drop_ctl = 1; }
    table fwd {
        key = { ig_intr_md.ingress_port : exact; }
        actions = { forward; drop; }
        default_action = drop();
        size = 512;
    }

    apply {
        /* stage 0: window, hashes */
        md.c = win_read.execute(0);
        next_window();
        md.due = 0; md.ovd = 0; md.rep = 0; md.marked = 0;
        md.hit0 = 0; md.hit1 = 0; md.take0 = 0; md.take1 = 0;
        if (md.is_scan == 1) {
            md.scan_row = hdr.scan.batch_id[0:0];
            md.i0 = (idx_t)hdr.scan.packet_id;
            md.i1 = (idx_t)hdr.scan.packet_id;
        } else if (hdr.ipv4.isValid()) {
            md.key_hi = hdr.ipv4.src_addr;
            md.key_lo = hdr.ipv4.dst_addr;
            md.i0 = hash0.get({hdr.ipv4.src_addr, hdr.ipv4.dst_addr});
            md.i1 = hash1.get({hdr.ipv4.dst_addr, hdr.ipv4.src_addr});
        }

        if (md.is_scan == 1) {
            /* ---- scan packet: one bucket of one row; due if s >= g + 1 (one window late) ---- */
            if (md.scan_row == 0) {
                md.key_hi = khi0_read.execute(md.i0);
                md.key_lo = klo0_read.execute(md.i0);
                md.tau0 = tau0_read.execute(md.i0);
                md.p0 = cnt0_read.execute(md.i0);
            } else {
                md.key_hi = khi1_read.execute(md.i1);
                md.key_lo = klo1_read.execute(md.i1);
                md.tau1 = tau1_read.execute(md.i1);
                md.p1 = cnt1_read.execute(md.i1);
            }
            silences();
            est_flags();
            t_due.apply();
            if (md.scan_row == 0) { md.marked = flg0_mark.execute(md.i0); date0(); }
            else                  { md.marked = flg1_mark.execute(md.i1); date1(); }
            if (md.marked == 1) { ig_dprsr_md.digest_type = 1; }
            drop();
        } else if (md.is_resub == 1) {
            /* ---- second pass: install into the chosen row ---- */
            if (md.resub.take_row == 0) {
                khi0_write.execute(md.i0); klo0_write.execute(md.i0);
                tau0_write.execute(md.i0); cnt0_write.execute(md.i0); flg0_clear.execute(md.i0);
            } else {
                khi1_write.execute(md.i1); klo1_write.execute(md.i1);
                tau1_write.execute(md.i1); cnt1_write.execute(md.i1); flg1_clear.execute(md.i1);
            }
            fwd.apply();
        } else if (hdr.ipv4.isValid()) {
            /* ---- first pass of a data packet ---- */
            /* keys */
            md.e0h = khi0_cmp.execute(md.i0); md.e0l = klo0_cmp.execute(md.i0);
            md.e1h = khi1_cmp.execute(md.i1); md.e1l = klo1_cmp.execute(md.i1);
            if (md.e0h == 1 && md.e0l == 1) { md.hit0 = 1; }
            else if (md.e1h == 1 && md.e1l == 1) { md.hit1 = 1; }
            /* last window seen */
            if (md.hit0 == 1) { md.tau0 = tau0_hit.execute(md.i0); } else { md.tau0 = tau0_read.execute(md.i0); }
            if (md.hit1 == 1) { md.tau1 = tau1_hit.execute(md.i1); } else { md.tau1 = tau1_read.execute(md.i1); }
            /* silences, and halves s' = (s + 1) >> 1 */
            silences();
            halves();
            if (md.hit0 == 1) { md.snz = md.s0; } else { md.snz = md.s1; }
            /* counts: a hit adds one at its first arrival in the window; a miss tests
               whether each bucket can be taken (empty, or s' > min(P, L): dormant) */
            if (md.hit0 == 1) { md.p0 = cnt0_hit.execute(md.i0); }
            else if (md.hit1 == 1) { md.p1 = cnt1_hit.execute(md.i1); }
            else { md.take0 = cnt0_test.execute(md.i0); md.take1 = cnt1_test.execute(md.i1); }
            /* overdue: established and silent for over g windows */
            est_flags();
            t_ovd.apply();
            /* flags: a hit clears r; reports if r was clear and the entry is overdue */
            if (md.hit0 == 1) { md.rep = flg0_hit.execute(md.i0); date0(); }
            else if (md.hit1 == 1) { md.rep = flg1_hit.execute(md.i1); date1(); }
            if (md.rep == 1) { ig_dprsr_md.digest_type = 1; }
            /* a miss takes the first takeable bucket in row order, writing it on a second pass */
            if (md.hit0 == 0 && md.hit1 == 0) {
                if (md.take0 == 1) { md.resub.take_row = 0; ig_dprsr_md.resubmit_type = 1; }
                else if (md.take1 == 1) { md.resub.take_row = 1; ig_dprsr_md.resubmit_type = 1; }
            }
            if (ig_dprsr_md.resubmit_type == 0) { fwd.apply(); }
        } else {
            fwd.apply();
        }
    }
}

control IgDeparser(packet_out pkt, inout headers_t hdr, in meta_t md,
                   in ingress_intrinsic_metadata_for_deparser_t ig_dprsr_md) {
    Resubmit() resubmit;
    Digest<report_t>() report;
    apply {
        if (ig_dprsr_md.resubmit_type == 1) { resubmit.emit(md.resub); }
        if (ig_dprsr_md.digest_type == 1) { report.pack({md.key_hi, md.key_lo, md.p_rep, md.td}); }
        pkt.emit(hdr.ethernet);
        pkt.emit(hdr.ipv4);
    }
}

/* ------------------------------------------------------------------ egress */
struct eg_meta_t {}
parser EgParser(packet_in pkt, out headers_t hdr, out eg_meta_t md,
                out egress_intrinsic_metadata_t eg_intr_md) {
    state start { pkt.extract(eg_intr_md); transition accept; }
}
control Egress(inout headers_t hdr, inout eg_meta_t md,
               in egress_intrinsic_metadata_t eg_intr_md,
               in egress_intrinsic_metadata_from_parser_t eg_prsr_md,
               inout egress_intrinsic_metadata_for_deparser_t eg_dprsr_md,
               inout egress_intrinsic_metadata_for_output_port_t eg_oport_md) {
    apply { }
}
control EgDeparser(packet_out pkt, inout headers_t hdr, in eg_meta_t md,
                   in egress_intrinsic_metadata_for_deparser_t eg_dprsr_md) {
    apply { }
}

Pipeline(IgParser(), Ingress(), IgDeparser(), EgParser(), Egress(), EgDeparser()) pipe;
Switch(pipe) main;
