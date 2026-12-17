#pragma once
#include <cstdint>
// One vanish event of the ground truth (written by gt, read by run).
struct GtEvent {
    uint64_t key;
    int32_t tlast;     // last window before the silence
    int32_t P;         // persistence P_f(t_last)
    uint8_t steady;    // >= L windows with no gap above g up to t_last
    uint8_t first;     // the item's first event
    uint8_t returns;   // the item arrives again later
    uint8_t pad;
    int32_t gap;       // windows until the return (-1: none)
};
static_assert(sizeof(GtEvent) == 24, "GtEvent layout");
