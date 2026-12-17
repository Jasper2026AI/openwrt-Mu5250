/* U60 custom LCD motion: one set of curves and durations for every animation.
 *
 * Everything here is time-based (a start time and a duration), so an animation looks the same
 * whatever the frame rate, and the loop only runs at 60 fps while something is moving.
 *
 *   - Curves: mo_ease_out (things arriving, settling), mo_ease_in (things leaving).
 *   - Durations: MO_SHORT for sheets that follow a gesture (lock cover, shade),
 *     MO_MEDIUM for the page carousel settling, MO_LONG for numbers sliding to a new value.
 *   - Reduced motion: with the battery under 20 % and no charger, every animation jumps
 *     straight to its end value, so the screen does not spend power on 60 fps frames.
 *
 * Included by ui_main.c after u60_styles.h (apply_patches.py, section 25). Host preview
 * builds use the same file, so the GIFs in build/lcd-preview match the device. */
#ifndef U60_MOTION_H
#define U60_MOTION_H

#include <stdint.h>
#include <string.h>
#include <math.h>

#define MO_SHORT   150u   /* ms: lock cover / shade open and close */
#define MO_MEDIUM  220u   /* ms: page carousel settle after a swipe */
#define MO_LONG    300u   /* ms: numbers and bars sliding to a new value */

enum { MO_EASE_OUT = 0, MO_EASE_IN = 1 };

static int g_mo_reduce;   /* 1 = jump to end values (battery saver) */

static inline float mo_ease(int kind, float t)
{
    if (t <= 0.0f) return 0.0f;
    if (t >= 1.0f) return 1.0f;
    if (kind == MO_EASE_IN) return t * t * t;          /* accelerate away */
    float u = 1.0f - t;
    return 1.0f - u * u * u;                           /* decelerate into place */
}

typedef struct {
    float    from, to;
    uint32_t t0;
    uint32_t dur;
    int      kind;
    int      on;
} mo_anim_t;

/* Duration scaled to the distance still to travel, so a sheet dragged most of the way
 * finishes quickly instead of taking the full time for the last few pixels. */
static inline uint32_t mo_dur_for(float dist, float full, uint32_t dur)
{
    if (full <= 0.0f) return dur;
    float f = fabsf(dist) / full;
    if (f > 1.0f) f = 1.0f;
    uint32_t d = (uint32_t)((float)dur * (0.35f + 0.65f * f));
    return d < 60u ? 60u : d;
}

static inline void mo_start(mo_anim_t *a, float from, float to, uint32_t dur, int kind, uint32_t now)
{
    a->from = from; a->to = to; a->t0 = now; a->dur = dur ? dur : 1u; a->kind = kind;
    a->on = !g_mo_reduce && from != to;
}

static inline float mo_value(mo_anim_t *a, uint32_t now)
{
    if (!a->on) return a->to;
    uint32_t el = now - a->t0;
    if (el >= a->dur) { a->on = 0; return a->to; }
    return a->from + (a->to - a->from) * mo_ease(a->kind, (float)el / (float)a->dur);
}

/* ---- numbers sliding to their new value (live speed, data used, battery, signal) ---- */
enum { MO_N_RX, MO_N_TX, MO_N_TODAY, MO_N_MONTH, MO_N_BAT, MO_N_RSRP, MO_N_RSRQ, MO_N_SINR, MO_N_COUNT };

typedef struct { double shown, from, to; uint32_t t0; int init, on; } mo_num_t;
static mo_num_t g_mo_num[MO_N_COUNT];

static double mo_num(int id, double target, uint32_t now)
{
    mo_num_t *n = &g_mo_num[id];
    if (!n->init || g_mo_reduce) {
        n->init = 1; n->on = 0; n->shown = n->from = n->to = target;
        return target;
    }
    if (target != n->to) {
        /* Start from what is on screen now, so a new value mid-slide does not jump. */
        n->from = n->shown; n->to = target; n->t0 = now; n->on = 1;
    }
    if (n->on) {
        uint32_t el = now - n->t0;
        if (el >= MO_LONG) { n->on = 0; n->shown = n->to; }
        else n->shown = n->from + (n->to - n->from) * mo_ease(MO_EASE_OUT, (float)el / (float)MO_LONG);
    }
    return n->shown;
}

static int mo_nums_running(void)
{
    for (int i = 0; i < MO_N_COUNT; i++) if (g_mo_num[i].on) return 1;
    return 0;
}

/* Page carousel settle: horizontal offset of the current page after the finger lifts. */
static mo_anim_t g_mo_page;

/* Lock cover and pull-down shade: which direction the running animation was started for. */
static mo_anim_t g_mo_cover, g_mo_shade;
static int g_mo_cover_dir, g_mo_shade_dir;

static int mo_pending(void)
{
    return g_mo_page.on || mo_nums_running();
}

#endif /* U60_MOTION_H */
