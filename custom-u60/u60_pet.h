/*
 * u60_pet.h - pixel cat on the LCD (Display -> UI style -> Pixel cat, kept in /etc/u60-screen-pet).
 * Included into ui_main.c by apply_patches.py (section 25c), right after u60_styles.h.
 *
 * Scenes
 *   home page   sits by the greeting (iOS / Google / Nothing layouts); the pose follows the device:
 *               idle, walk / run with traffic, lies down on the charger, meows for a new SMS or a
 *               call, sleeps at night, sits puzzled without signal, stretches when the screen wakes
 *   lock screen walks in, stretches, sits, lies down and falls asleep above "Swipe up to unlock"
 *   charging    (lock screen, cable in) dozes next to a battery that shows the charge
 *   speed test  runs along the chart while the test runs, meows when it is done
 *   lost mode   sits by the lost card and asks to be taken home
 *
 * Power: frames are drawn only while the screen is on and the cat is on screen. The main loop
 * asks pet_wait() how long to sleep; it is -1 (no wake-ups) when the cat is off screen, when the
 * battery saver from u60_motion.h is on (battery < 20 %, not charging) and once the cat has been
 * asleep for 30 s. One frame costs one normal redraw.
 *
 * Sprites: u60_pet_sprites.h (orange cat from Pet Cats Pack by LuizMelo, CC0), drawn 3x with
 * nearest-neighbour scaling, one fill_rect per run of same-coloured pixels.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef U60_PET_H
#define U60_PET_H
#include "u60_pet_sprites.h"

#define PET_S 3                     /* screen pixels per sprite pixel */
static int is_voice_call_active(const u60_state_t *s);

enum { PET_SC_NONE = 0, PET_SC_HOME, PET_SC_LOCK, PET_SC_CHARGE, PET_SC_SPEED, PET_SC_LOST };
enum { PET_H_IDLE = 0, PET_H_WALK, PET_H_RUN, PET_H_CHARGE, PET_H_MEOW, PET_H_SLEEP, PET_H_LOST_SIG, PET_H_WAKE };

static struct {
    int      on;                    /* -1 = not read yet */
    uint32_t now;                   /* clock of the frame being drawn */
    int      drawn;                 /* the cat was drawn in this frame */
    int      want_ms;               /* next frame in this many ms, 0 = still picture */
    uint32_t last_frame;            /* when the last frame with the cat was drawn */
    int      scene;                 /* scene drawn last */
    uint32_t wake_seen;             /* g_screen_wake_ms when the scene started */
    uint32_t stretch_wake, stretch_t0;  /* home: stretched for this wake, from then */
    uint32_t scene_t0;              /* when that scene started */
    int      hstate;                /* home pose */
    uint32_t hstate_t0;
    int      sms_init, sms_total;
    char     sms_id[24];
    uint32_t sms_until;             /* meow until */
    int      st_phase;              /* speed test phase seen last */
    uint32_t st_done_t0;
} g_pet = { .on = -1 };

static int pet_enabled(void)
{
    if (g_pet.on < 0) {
        int v = 1;                  /* on unless turned off */
        FILE *fp = fopen("/etc/u60-screen-pet", "r");
        if (fp) { if (fscanf(fp, "%d", &v) != 1) v = 1; fclose(fp); }
        g_pet.on = v ? 1 : 0;
    }
    return g_pet.on;
}

static void pet_set(int on)
{
    g_pet.on = on ? 1 : 0;
    FILE *fp = fopen("/etc/u60-screen-pet", "w");
    if (fp) { fprintf(fp, "%d\n", g_pet.on); fclose(fp); }
}

/* ---- frame bookkeeping (called from render_frame and the main loop) ---- */
static void pet_frame_begin(uint32_t now)
{
    g_pet.now = now;
    g_pet.drawn = 0;
    g_pet.want_ms = 0;
}

static void pet_frame_end(void)
{
    if (g_pet.drawn) g_pet.last_frame = g_pet.now;
    else g_pet.scene = PET_SC_NONE;
}

/* ms until the cat needs its next frame, -1 = no frame needed */
static int pet_wait(uint32_t now)
{
    if (!g_pet.drawn || g_pet.want_ms <= 0) return -1;
    int32_t left = (int32_t)(g_pet.last_frame + (uint32_t)g_pet.want_ms - now);
    return left < 0 ? 0 : (int)left;
}

static void pet_want(int ms)
{
    if (g_mo_reduce) return;        /* battery saver: still picture */
    if (ms > 0 && (g_pet.want_ms == 0 || ms < g_pet.want_ms)) g_pet.want_ms = ms;
}

/* scene start: a scene starts over when the previous frame showed something else and when
 * the screen has woken up since it started */
static uint32_t pet_scene(int sc)
{
    if (g_pet.scene != sc || g_pet.wake_seen != g_screen_wake_ms) {
        g_pet.scene = sc;
        g_pet.scene_t0 = g_pet.now;
        g_pet.wake_seen = g_screen_wake_ms;
    }
    g_pet.drawn = 1;
    return (uint32_t)(g_pet.now - g_pet.scene_t0);
}

/* ---- drawing ---- */
static int pet_frame_of(int anim, uint32_t t, int loop)
{
    int n = g_pet_anim[anim].n, i = (int)(t / g_pet_anim[anim].ms);
    if (loop) i %= n;
    else if (i >= n) i = n - 1;
    return g_pet_anim[anim].first + i;
}

/* body centre cx, feet on y = feet; flip = face left */
static void pet_blit(gfx_ctx_t *g, int frame, int cx, int feet, int flip)
{
    const uint8_t *f = g_pet_frames[frame];
    int x0 = cx - PET_CX * PET_S, y0 = feet - PET_H * PET_S;
    for (int y = 0; y < PET_H; y++) {
        int run_c = 0, run_x = 0;
        for (int x = 0; x <= PET_W; x++) {
            int c = 0;
            if (x < PET_W) {
                int sx = flip ? PET_W - 1 - x : x;
                uint8_t b = f[(y * PET_W + sx) >> 1];
                c = (sx & 1) ? (b & 15) : (b >> 4);
            }
            if (c != run_c) {
                if (run_c)
                    gfx_fill_rect(g, x0 + run_x * PET_S, y0 + y * PET_S, (x - run_x) * PET_S, PET_S,
                                  RGB(g_pet_pal[run_c][0], g_pet_pal[run_c][1], g_pet_pal[run_c][2]), 255);
                run_c = c;
                run_x = x;
            }
        }
    }
}

static void pet_shadow(gfx_ctx_t *g, int cx, int feet, int w)
{
    gfx_round_rect(g, cx - w / 2, feet - 2, w, 6, 3, RGB(0, 0, 0), 90, 0, 0);
}

/* three z's drifting up from (x, y) */
static void pet_zzz(gfx_ctx_t *g, int x, int y, uint32_t t, int still)
{
    gfx_lang_raw(1);
    for (int k = 0; k < 3; k++) {
        float ph = still ? (float)k / 3.0f : fmodf((float)t / 2400.0f + (float)k / 3.0f, 1.0f);
        int a = (int)(235.0f * sinf(ph * 3.14159265f));
        if (a < 30) continue;
        gfx_text_vcenter(g, FONT_UI, 10 + (int)(ph * 6.0f), x + (int)(ph * 14.0f), y - (int)(ph * 26.0f), "z",
                         RGB(190, 212, 255), a, ALIGN_LEFT);
    }
    gfx_lang_raw(0);
    if (!still) pet_want(200);
}

/* meow sound lines (from the sprite pack), 2x, left of a cat that faces left */
static void pet_meow_lines(gfx_ctx_t *g, int x, int y, uint32_t t, int mirror)
{
    const uint16_t *r = g_pet_meow[(t / 180) % 3];
    for (int yy = 0; yy < 16; yy++)
        for (int xx = 0; xx < 16; xx++)
            if (r[yy] & (1u << (15 - xx))) {
                int dx = mirror ? 15 - xx : xx;
                gfx_fill_rect(g, x + dx * 2, y + yy * 2, 2, 2, RGB(255, 255, 255), 235);
            }
    pet_want(180);
}

static void pet_bolt(gfx_ctx_t *g, float cx, float cy, float s, gfx_col_t col, int a)
{
    gfx_line_aa(g, cx + 2.5f * s, cy - 7.0f * s, cx - 2.5f * s, cy + 0.5f * s, 2.2f * s, col, a);
    gfx_line_aa(g, cx - 2.5f * s, cy + 0.5f * s, cx + 2.5f * s, cy - 0.5f * s, 2.2f * s, col, a);
    gfx_line_aa(g, cx + 2.5f * s, cy - 0.5f * s, cx - 2.5f * s, cy + 7.0f * s, 2.2f * s, col, a);
}

/* frosted pill with a tail at the bottom right, right edge at rx */
static void pet_bubble(gfx_ctx_t *g, int rx, int y, const char *text)
{
    char tb[64];
    int tw = gfx_text_width(FONT_UI, 11, gfx_tr_auto(text, tb, sizeof(tb)));
    int w = tw + 20, x = rx - w;
    gfx_round_rect(g, x, y, w, 24, 12, RGB(40, 58, 96), 232, RGB(138, 180, 248), 150);
    gfx_line_aa(g, (float)(rx - 22), (float)(y + 23), (float)(rx - 18), (float)(y + 30), 3.0f, RGB(40, 58, 96), 232);
    gfx_text_vcenter(g, FONT_UI, 11, x + w / 2, y + 12, text, RGB(236, 242, 255), 255, ALIGN_CENTER);
}

/* sleeping: two frames, still after 30 s so a sleeping cat stops waking the CPU */
static void pet_sleep(gfx_ctx_t *g, int cx, int feet, int flip, uint32_t t_asleep)
{
    int still = t_asleep > 30000u;
    int fr = still ? g_pet_anim[PET_A_SLEEP1].first : (((t_asleep / 600) & 1) ? g_pet_anim[PET_A_SLEEP2].first : g_pet_anim[PET_A_SLEEP1].first);
    pet_blit(g, fr, cx, feet, flip);
    pet_zzz(g, flip ? cx - 26 : cx + 14, feet - 30, t_asleep, still);
    if (!still) pet_want(600);
}

/* ---- new SMS / ringing ---- */
static int pet_alert(const u60_state_t *s)
{
    if (is_voice_call_active(s) && !strcmp(s->voice_state, "incoming")) return 1;
    if (s->state_ready) {
        const char *id = (s->sms_n > 0 && s->sms[0].id[0]) ? s->sms[0].id : "";
        if (!g_pet.sms_init) {
            g_pet.sms_init = 1;
            g_pet.sms_total = s->sms_total;
            snprintf(g_pet.sms_id, sizeof(g_pet.sms_id), "%s", id);
        } else if (s->sms_total > g_pet.sms_total || (id[0] && strcmp(id, g_pet.sms_id))) {
            g_pet.sms_total = s->sms_total;
            snprintf(g_pet.sms_id, sizeof(g_pet.sms_id), "%s", id);
            g_pet.sms_until = g_pet.now + 8000u;
        } else if (s->sms_total < g_pet.sms_total) {
            g_pet.sms_total = s->sms_total;
        }
    }
    return (int32_t)(g_pet.sms_until - g_pet.now) > 0;
}

/* ============================================================================
 * HOME PAGE: by the greeting, facing it
 * ============================================================================ */
static void pet_draw_home(gfx_ctx_t *g, const u60_state_t *s)
{
    if (!pet_enabled()) return;
    int cx, feet;
    switch (sty_of(g)) {
    case STY_GOOGLE:  cx = 268; feet = 90; break;
    case STY_IOS:     cx = 268; feet = 74; break;
    case STY_NOTHING: cx = 272; feet = 82; break;
    default: return;                /* the classic home page has no free corner */
    }
    int hr = sty_hour();
    uint32_t shown = pet_scene(PET_SC_HOME);
    /* stretch once per screen wake, the first time home is shown within 20 s of it */
    if (shown < 50u && g_pet.stretch_wake != g_screen_wake_ms &&
        (uint32_t)(g_pet.now - g_screen_wake_ms) < 20000u) {
        g_pet.stretch_wake = g_screen_wake_ms;
        g_pet.stretch_t0 = g_pet.now;
    }
    int stretching = g_pet.stretch_wake == g_screen_wake_ms &&
                     (uint32_t)(g_pet.now - g_pet.stretch_t0) < (uint32_t)(g_pet_anim[PET_A_STRETCH].n * g_pet_anim[PET_A_STRETCH].ms);
    int want;
    if (stretching) want = PET_H_WAKE;                         /* the screen just came on */
    else if (pet_alert(s)) want = PET_H_MEOW;
    else if (s->plugged || s->charging) want = PET_H_CHARGE;
    else if (hr >= 23 || hr < 6 || s->airplane_mode) want = PET_H_SLEEP;
    else if (!s->registered) want = PET_H_LOST_SIG;
    else if (s->rx_bps >= 20000000L) want = PET_H_RUN;        /* 20 Mbps */
    else if (s->rx_bps >= 200000L) want = PET_H_WALK;         /* 200 kbps */
    else want = PET_H_IDLE;
    if (want != g_pet.hstate || shown < 50u) { g_pet.hstate = want; g_pet.hstate_t0 = g_pet.now; }
    uint32_t t = g_pet.now - g_pet.hstate_t0;

    switch (g_pet.hstate) {
    case PET_H_WAKE:
        pet_blit(g, pet_frame_of(PET_A_STRETCH, t, 0), cx, feet, 1);
        pet_want(g_pet_anim[PET_A_STRETCH].ms);
        break;
    case PET_H_MEOW:
        pet_blit(g, pet_frame_of(PET_A_MEOW, t, 1), cx, feet, 1);
        pet_meow_lines(g, cx - 54, feet - 46, t, 1);
        break;
    case PET_H_CHARGE: {
        int lay_ms = g_pet_anim[PET_A_LAY].n * g_pet_anim[PET_A_LAY].ms;
        pet_blit(g, pet_frame_of(PET_A_LAY, t, 0), cx, feet, 1);
        int blink = ((t / 700) & 1) == 0;
        pet_bolt(g, (float)(cx + 30), (float)(feet - 16), 1.0f, RGB(255, 214, 90), blink ? 255 : 110);
        pet_want(t < (uint32_t)lay_ms ? g_pet_anim[PET_A_LAY].ms : 700);
        break;
    }
    case PET_H_SLEEP:
        pet_sleep(g, cx, feet, 1, t);
        break;
    case PET_H_LOST_SIG:
        pet_blit(g, g_pet_anim[PET_A_SIT].first, cx, feet, 1);
        gfx_lang_raw(1);
        gfx_text_vcenter(g, FONT_UI, 14, cx + 4, feet - 56, "?", RGB(255, 214, 90), ((t / 900) & 1) ? 140 : 255, ALIGN_CENTER);
        gfx_lang_raw(0);
        pet_want(t > 30000u ? 0 : 900);
        break;
    case PET_H_RUN: {
        int ms = s->rx_bps >= 100000000L ? 60 : 75;
        pet_blit(g, g_pet_anim[PET_A_RUN].first + (int)((t / ms) % g_pet_anim[PET_A_RUN].n), cx, feet, 1);
        pet_want(ms);
        break;
    }
    case PET_H_WALK: {
        int ms = s->rx_bps >= 5000000L ? 95 : 125;
        pet_blit(g, g_pet_anim[PET_A_WALK].first + (int)((t / ms) % g_pet_anim[PET_A_WALK].n), cx, feet, 1);
        pet_want(ms);
        break;
    }
    default:
        pet_blit(g, pet_frame_of(PET_A_IDLE, t, 1), cx, feet, 1);
        pet_want(t > 60000u ? 0 : g_pet_anim[PET_A_IDLE].ms);  /* after a minute of nothing: still */
        break;
    }
}

/* ============================================================================
 * LOCK SCREEN: stroll, charging and lost mode
 * ============================================================================ */
static void pet_lock_stroll(gfx_ctx_t *g, int feet, int rest_x)
{
    uint32_t t = pet_scene(PET_SC_LOCK);
    const int speed = 55;                                       /* px per second */
    uint32_t walk_ms = (uint32_t)(rest_x + 40) * 1000u / speed;
    uint32_t st_ms = g_pet_anim[PET_A_STRETCH].n * g_pet_anim[PET_A_STRETCH].ms;
    uint32_t sit_ms = 4000u;
    uint32_t lay_ms = g_pet_anim[PET_A_LAY].n * g_pet_anim[PET_A_LAY].ms;
    int x = rest_x;
    if (t < walk_ms) {
        x = -40 + (int)(t * speed / 1000u);
        pet_shadow(g, x, feet, 50);
        pet_blit(g, g_pet_anim[PET_A_WALK].first + (int)((t / 110) % g_pet_anim[PET_A_WALK].n), x, feet, 0);
        pet_want(110);
        return;
    }
    t -= walk_ms;
    pet_shadow(g, x, feet, 50);
    if (t < st_ms) {
        pet_blit(g, pet_frame_of(PET_A_STRETCH, t, 0), x, feet, 0);
        pet_want(g_pet_anim[PET_A_STRETCH].ms);
    } else if ((t -= st_ms) < sit_ms) {
        pet_blit(g, pet_frame_of(PET_A_IDLE, t, 1), x, feet, 0);
        pet_want(g_pet_anim[PET_A_IDLE].ms);
    } else if ((t -= sit_ms) < lay_ms) {
        pet_blit(g, pet_frame_of(PET_A_LAY, t, 0), x, feet, 0);
        pet_want(g_pet_anim[PET_A_LAY].ms);
    } else {
        pet_sleep(g, x, feet, 0, t - lay_ms);
    }
}

static void pet_lock_charge(gfx_ctx_t *g, const u60_state_t *s, int feet)
{
    uint32_t t = pet_scene(PET_SC_CHARGE);
    uint32_t lay_ms = g_pet_anim[PET_A_LAY].n * g_pet_anim[PET_A_LAY].ms;
    int cx = 112;
    pet_shadow(g, cx, feet, 56);
    if (t < lay_ms) {
        pet_blit(g, pet_frame_of(PET_A_LAY, t, 0), cx, feet, 0);
        pet_want(g_pet_anim[PET_A_LAY].ms);
    } else {
        pet_sleep(g, cx, feet, 0, t - lay_ms);
    }
    /* frosted battery */
    int pct = s->bat_pct < 0 ? 0 : (s->bat_pct > 100 ? 100 : s->bat_pct);
    int bx = 168, by = feet - 34, bw = 70, bh = 28;
    gfx_round_rect(g, bx, by, bw, bh, 8, RGB(30, 40, 62), 225, RGB(160, 196, 255), 190);
    gfx_round_rect(g, bx + bw + 2, by + 9, 4, 10, 2, RGB(160, 196, 255), 200, 0, 0);
    int fw = (bw - 8) * pct / 100;
    if (fw >= 6) {
        gfx_col_t fc = pct <= 20 ? RGB(248, 113, 113) : RGB(92, 214, 140);
        gfx_round_rect(g, bx + 4, by + 4, fw, bh - 8, 5, fc, 255, 0, 0);
    }
    if (s->charging) {
        int blink = ((t / 700) & 1) == 0;
        pet_bolt(g, (float)(bx + bw / 2), (float)(by + bh / 2), 1.0f, RGB(255, 255, 255), blink ? 245 : 120);
        pet_want(700);
    }
    char pb[8];
    snprintf(pb, sizeof(pb), "%d%%", pct);
    gfx_text_vcenter(g, FONT_NUM, 15, bx + bw + 12, by + bh / 2, pb, RGB(220, 230, 250), 245, ALIGN_LEFT);
}

static void pet_lock_lost(gfx_ctx_t *g, int on_card)
{
    uint32_t t = pet_scene(PET_SC_LOST);
    uint32_t ph = (t / 2400) % 3;                   /* idle, meow, meow */
    int cx = on_card ? 270 : 44, feet = on_card ? 297 : 472;
    if (ph == 0) pet_blit(g, pet_frame_of(PET_A_IDLE, t, 1), cx, feet, 1);
    else {
        pet_blit(g, pet_frame_of(PET_A_MEOW, t, 1), cx, feet, 1);
        if (on_card) pet_meow_lines(g, cx - 54, feet - 46, t, 1);
    }
    if (on_card && ph != 0) pet_bubble(g, 316, 222, "请送我回家");
    pet_want(ph == 0 ? g_pet_anim[PET_A_IDLE].ms : 180);
}

/* called at the end of the lock screen, with the cover's offset still set */
static void pet_draw_cover(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s)
{
    if (!pet_enabled()) return;
    int st = sty_of(g);
    int custom = st && sty_clock_kind();
    if (s->lost_active) { pet_lock_lost(g, st == STY_GOOGLE || custom); return; }
    if (s->sl_need == 1 || s->sl_need == 2) return;           /* SIM pill uses the row */
    if (s->lost_note[0] && s->lost_locknote) return;           /* Lost & Found pill uses the row */
    int feet = 432, rest_x = 160;
    if (st == STY_CLASSIC) {                                   /* chevron + pill sit at 419..465 */
        if (nv->cover_notif_cnt > 0) return;
        feet = 410; rest_x = 160;
    }
    if (s->plugged || s->charging) pet_lock_charge(g, s, feet);
    else pet_lock_stroll(g, feet, rest_x);
}

/* ============================================================================
 * SPEED TEST: runs along the chart (y0 = top of the dashboard card)
 * ============================================================================ */
static void pet_draw_speed(gfx_ctx_t *g, const u60_state_t *s, int y0)
{
    if (!pet_enabled()) return;
    uint32_t t = pet_scene(PET_SC_SPEED);
    int feet = y0 + 116, xl = 40, xr = 272;
    if (s->st_phase == 4 && g_pet.st_phase != 4) g_pet.st_done_t0 = g_pet.now;
    if (t < 50u && s->st_phase == 4) g_pet.st_done_t0 = g_pet.now - 10000u;   /* opened on a finished test */
    g_pet.st_phase = s->st_phase;

    if (s->st_running && s->st_phase >= 2 && s->st_phase <= 3) {
        int legs = (s->st_mode == 0) ? 2 : 1;
        int dur = (s->st_dur > 0 ? s->st_dur : 10) * 1000;
        int leg = (s->st_phase == 3 && legs == 2) ? 1 : 0;
        /* time in this leg, from the start of the test minus a short locate phase */
        int32_t el = (int32_t)(g_pet.now - s->st_start_ms) - 1500 - leg * dur;
        float p = el < 0 ? 0.0f : (float)el / (float)dur;
        if (p > 1.0f) p = 1.0f;
        float prog = ((float)leg + p) / (float)legs;
        int x = xl + (int)(prog * (float)(xr - xl));
        double mbps = s->st_cur_mbps;
        int run = mbps >= 30.0, ms = mbps >= 300.0 ? 55 : (mbps >= 100.0 ? 65 : (run ? 80 : 120));
        int anim = run ? PET_A_RUN : PET_A_WALK;
        pet_blit(g, g_pet_anim[anim].first + (int)((t / ms) % g_pet_anim[anim].n), x, feet, 0);
        pet_want(ms);
    } else if (s->st_running) {                                 /* locating a server: ready at the start */
        pet_blit(g, pet_frame_of(PET_A_IDLE, t, 1), xl, feet, 0);
        pet_want(g_pet_anim[PET_A_IDLE].ms);
    } else if (s->st_phase == 4) {
        uint32_t d = g_pet.now - g_pet.st_done_t0;
        if (d < 2200u) {
            pet_blit(g, pet_frame_of(PET_A_MEOW, d, 1), xr, feet, 1);
            pet_meow_lines(g, xr - 54, feet - 46, d, 1);
        } else {
            pet_blit(g, g_pet_anim[PET_A_SIT].first, xr, feet, 1);
        }
    } else if (s->st_phase == 5) {
        pet_blit(g, g_pet_anim[PET_A_SIT].first, xl, feet, 0);
        gfx_lang_raw(1);
        gfx_text_vcenter(g, FONT_UI, 14, xl + 2, feet - 56, "?", RGB(255, 214, 90), 255, ALIGN_CENTER);
        gfx_lang_raw(0);
    } else {                                                    /* waiting for Start */
        pet_blit(g, pet_frame_of(PET_A_IDLE, t, 1), xl, feet, 0);
        pet_want(t > 60000u ? 0 : g_pet_anim[PET_A_IDLE].ms);
    }
}

#endif
