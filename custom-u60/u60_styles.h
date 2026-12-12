/*
 * u60_styles.h - iOS / Google (Material 3) / Nothing page layouts for the LCD.
 * Included into ui_main.c by apply_patches.py section 23, just before draw_cover_screen().
 * Every page keeps the same actions and touch zones as the classic layout:
 *   - lock screen notifications sit in y 296..378 (swipe zone 285..398),
 *   - the shade's notification list starts at y 184 with an 82 px pitch,
 *     its brightness slider spans x 46..256,
 *   - the network page leaves y 364..458 to buttons only.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef U60_STYLES_H
#define U60_STYLES_H

#define STY_FIRST 71
static int ota_job_running(const u60_state_t *s);
enum { STY_CLASSIC = 0, STY_IOS = 1, STY_GOOGLE = 2, STY_NOTHING = 3 };

static inline int sty_of(const gfx_ctx_t *g)
{
    int t = g->active_theme;
    return (t >= STY_FIRST && t < STY_FIRST + 6) ? 1 + (t - STY_FIRST) / 2 : STY_CLASSIC;
}
static inline int sty_glass(const gfx_ctx_t *g) { return sty_of(g) && ((g->active_theme - STY_FIRST) & 1); }

/* ---- palette ---- */
#define C_WHITE RGB(255, 255, 255)
#define C_BLACK RGB(0, 0, 0)
#define C_RED   RGB(215, 25, 33)
/* iOS system colours (dark) */
#define IOS_BLUE   RGB(10, 132, 255)
#define IOS_GREEN  RGB(48, 209, 88)
#define IOS_ORANGE RGB(255, 159, 10)
#define IOS_RED    RGB(255, 69, 58)
#define IOS_PURPLE RGB(191, 90, 242)
#define IOS_TEAL   RGB(100, 210, 255)
#define IOS_PINK   RGB(255, 55, 95)
#define IOS_INDIGO RGB(94, 92, 230)
#define IOS_GRAY   RGB(142, 142, 147)
/* Material 3 dark scheme from a blue seed */
#define M3_PRI     RGB(168, 199, 250)
#define M3_ONPRI   RGB(6, 46, 111)
#define M3_PRIC    RGB(8, 66, 160)
#define M3_ONPRIC  RGB(211, 227, 253)
#define M3_SECC    RGB(62, 71, 89)
#define M3_ONSECC  RGB(217, 226, 248)
#define M3_TER     RGB(242, 184, 230)
#define M3_TERC    RGB(92, 63, 99)
#define M3_ONTERC  RGB(255, 215, 246)
#define M3_SC      RGB(29, 32, 36)
#define M3_SCH     RGB(39, 42, 47)
#define M3_SCHH    RGB(50, 53, 58)
#define M3_OK      RGB(139, 216, 167)
#define M3_OKC     RGB(15, 81, 50)

/* ---- containers ---- */
/* A surface card. Solid styles fill it; glass styles frost the wallpaper under it and lay
 * the tint on top. gfx_glass_card() scales radii for Google (x1.5) and Nothing (x1.25), so
 * the radius is pre-divided to land on `rad`. */
#include "ccc_cert_icon.h"
/* CCC mark from the stock UI, resampled (bilinear) to w x h */
static void sty_ccc(gfx_ctx_t *g, int x, int y, int w, int h, gfx_col_t col, int alpha)
{
    for (int oy = 0; oy < h; oy++) {
        float fy = ((float)oy + 0.5f) * (float)CCC_CERT_ICON_H / (float)h - 0.5f;
        int y0 = (int)floorf(fy); float ty = fy - (float)y0;
        for (int ox = 0; ox < w; ox++) {
            float fx = ((float)ox + 0.5f) * (float)CCC_CERT_ICON_W / (float)w - 0.5f;
            int x0 = (int)floorf(fx); float tx = fx - (float)x0;
            float a = 0.0f;
            for (int k = 0; k < 4; k++) {
                int sx = x0 + (k & 1), sy = y0 + (k >> 1);
                if (sx < 0 || sy < 0 || sx >= CCC_CERT_ICON_W || sy >= CCC_CERT_ICON_H) continue;
                float wgt = ((k & 1) ? tx : 1.0f - tx) * ((k >> 1) ? ty : 1.0f - ty);
                a += wgt * (float)k_ccc_cert_alpha[sy * CCC_CERT_ICON_W + sx];
            }
            int pa = (int)(a * (float)alpha / 255.0f + 0.5f);
            if (pa > 0) gfx_fill_rect(g, x + ox, y + oy, 1, 1, col, pa > 255 ? 255 : pa);
        }
    }
}

/* shade brightness drag zone used by the touch loop; classic values unless a style moved the slider */
static int g_shade_br_y0 = 96, g_shade_br_y1 = 148, g_shade_br_x0 = 14, g_shade_br_x1 = 306;

static void sty_card(gfx_ctx_t *g, int x, int y, int w, int h, int rad, gfx_col_t fill, int tint_a)
{
    int st = sty_of(g);
    if (sty_glass(g)) {
        int r = (st == STY_GOOGLE) ? rad * 2 / 3 : ((st == STY_NOTHING) ? rad * 4 / 5 : rad);
        gfx_glass_card(g, x, y, w, h, r, 0);
        if (tint_a > 0) gfx_round_rect(g, x, y, w, h, rad, fill, tint_a, 0, 0);
    } else {
        gfx_round_rect(g, x, y, w, h, rad, fill, 255, C_WHITE, (st == STY_NOTHING) ? 0 : 10);
    }
}

static gfx_col_t sty_surface(const gfx_ctx_t *g)
{
    switch (sty_of(g)) {
    case STY_IOS:    return RGB(28, 28, 30);
    case STY_GOOGLE: return M3_SC;
    default:         return RGB(27, 27, 27);
    }
}

/* default surface card */
static void sty_surf(gfx_ctx_t *g, int x, int y, int w, int h, int rad)
{
    sty_card(g, x, y, w, h, rad, sty_surface(g), 0);
}

/* fake bold: the device fonts have one weight */
static int sty_bold(gfx_ctx_t *g, int font, int size, int x, int base_y, const char *t, gfx_col_t c, int align)
{
    int w = gfx_text_base(g, font, size, x, base_y, t, c, 255, align);
    int dx = (align == ALIGN_RIGHT) ? -1 : 1;
    if (align == ALIGN_CENTER) dx = 1;
    gfx_text_base(g, font, size, x + dx, base_y, t, c, 150, align);
    return w + 1;
}
static int sty_bold_vc(gfx_ctx_t *g, int font, int size, int x, int cy, const char *t, gfx_col_t c, int align)
{
    int w = gfx_text_vcenter(g, font, size, x, cy, t, c, 255, align);
    gfx_text_vcenter(g, font, size, x + (align == ALIGN_RIGHT ? -1 : 1), cy, t, c, 150, align);
    return w + 1;
}

/* a badge whose shape follows the style: iOS rounded square, Google tonal circle, Nothing outline circle */
static void sty_badge(gfx_ctx_t *g, int x, int y, int sz, gfx_col_t col, int icon)
{
    int st = sty_of(g);
    if (st == STY_GOOGLE) {
        gfx_badge_rad = sz / 2; gfx_badge_brd_a = 0;
        gfx_badge_fg = col;
        gfx_icon_badge(g, x, y, sz, RGB(((col >> 16) & 0xff) / 4, ((col >> 8) & 0xff) / 4, (col & 0xff) / 4 + 8), icon);
    } else if (st == STY_NOTHING) {
        gfx_badge_rad = sz / 2; gfx_badge_bg_a = 0; gfx_badge_brd_a = 110;
        gfx_icon_badge(g, x, y, sz, RGB(20, 20, 20), icon);
    } else {
        gfx_badge_rad = sz * 7 / 29;
        gfx_icon_badge(g, x, y, sz, col, icon);
    }
    gfx_badge_rad = 8; gfx_badge_bg_a = 245; gfx_badge_brd_a = 35; gfx_badge_fg = C_WHITE;
}

/* Material 3 wavy linear indicator; frac 0..1 */
static void sty_wave_line(gfx_ctx_t *g, int x, int cy, int w, float frac, gfx_col_t col, gfx_col_t track, float th_l)
{
    if (frac < 0.0f) frac = 0.0f;
    if (frac > 1.0f) frac = 1.0f;
    int fw = (int)((float)w * frac);
    float amp = th_l * 0.8f, wl = 13.0f, fy = (float)cy;
    if (fw + 7 < w) {
        gfx_line_aa(g, (float)(x + fw + 7), fy, (float)(x + w) - th_l, fy, th_l, track, 255);
        gfx_disc(g, (float)(x + w) - th_l * 0.5f, fy, th_l * 0.45f, col, 255);
    }
    float px = (float)x + th_l * 0.5f, py = fy + amp * sinf(0.0f);
    for (float xx = px + 1.0f; xx <= (float)(x + fw); xx += 1.0f) {
        float yy = fy + amp * sinf((xx - (float)x) * 6.2832f / wl);
        gfx_line_aa(g, px, py, xx, yy, th_l, col, 255);
        px = xx; py = yy;
    }
}

/* Material 3 wavy circular indicator */
static void sty_wave_ring(gfx_ctx_t *g, float cx, float cy, float r, float frac, gfx_col_t col, gfx_col_t track)
{
    if (frac < 0.02f) frac = 0.02f;
    if (frac > 1.0f) frac = 1.0f;
    float sw = 6.0f, amp = 2.2f;
    float a_end = frac * 6.2832f, gap = 0.24f;
    if (a_end + gap < 6.2832f - gap) {
        int n = 64;
        for (int i = 0; i < n; i++) {
            float a0 = a_end + gap + (6.2832f - 2.0f * gap - a_end) * (float)i / (float)n;
            float a1 = a_end + gap + (6.2832f - 2.0f * gap - a_end) * (float)(i + 1) / (float)n;
            gfx_line_aa(g, cx + sinf(a0) * r, cy - cosf(a0) * r, cx + sinf(a1) * r, cy - cosf(a1) * r, sw, track, 255);
        }
    }
    float px = cx, py = cy - (r + 0.0f);
    int steps = (int)(a_end * 60.0f);
    for (int i = 1; i <= steps; i++) {
        float a = a_end * (float)i / (float)steps;
        float rr = r + amp * sinf(a * 12.0f);
        float xx = cx + sinf(a) * rr, yy = cy - cosf(a) * rr;
        gfx_line_aa(g, px, py, xx, yy, sw, col, 255);
        px = xx; py = yy;
    }
}

/* Material 3 "cookie" shape (9 scallops) */
static void sty_cookie(gfx_ctx_t *g, float cx, float cy, float r, gfx_col_t col)
{
    gfx_disc(g, cx, cy, r * 0.86f, col, 255);
    for (int i = 0; i < 9; i++) {
        float a = (float)i * 6.2832f / 9.0f;
        gfx_disc(g, cx + sinf(a) * r * 0.62f, cy - cosf(a) * r * 0.62f, r * 0.38f, col, 255);
    }
}

/* Nothing: a row of dots, n of them, on_n lit */
static void sty_dots(gfx_ctx_t *g, int x, int cy, int n, int on_n, float d, float gap, gfx_col_t on)
{
    for (int i = 0; i < n; i++)
        gfx_disc(g, (float)x + d * 0.5f + (float)i * (d + gap), (float)cy, d * 0.5f,
                 i < on_n ? on : RGB(64, 64, 64), 255);
}

/* Nothing: a ring of n dots */
static void sty_dot_ring(gfx_ctx_t *g, float cx, float cy, float r, int n, int on_n, float dr, gfx_col_t on)
{
    for (int i = 0; i < n; i++) {
        float a = (float)i * 6.2832f / (float)n;
        gfx_disc(g, cx + sinf(a) * r, cy - cosf(a) * r, dr, i < on_n ? on : RGB(64, 64, 64), 255);
    }
}

/* iOS activity-style ring */
static void sty_ring(gfx_ctx_t *g, float cx, float cy, float r, float th_l, float frac, gfx_col_t col)
{
    if (frac < 0.02f) frac = 0.02f;
    if (frac > 1.0f) frac = 1.0f;
    gfx_ring_arc(g, cx, cy, r, th_l, 0.0f, 360.0f, col, 60);
    gfx_ring_arc(g, cx, cy, r, th_l, 0.0f, frac * 360.0f, col, 255);
    float rm = r - th_l * 0.5f, a = frac * 6.2832f;
    gfx_disc(g, cx, cy - rm, th_l * 0.5f, col, 255);
    gfx_disc(g, cx + sinf(a) * rm, cy - cosf(a) * rm, th_l * 0.5f, col, 255);
}

static int sty_hour(void)
{
    time_t t = time(NULL);
    struct tm tmv;
    localtime_r(&t, &tmv);
    return tmv.tm_hour;
}

static const char *sty_mode_label(const u60_state_t *s, int *idx)
{
    int nr  = (!strcmp(s->mode_pref, "nr_only") || !strcmp(s->mode_pref, "5g_sa"));
    int lte = (!strcmp(s->mode_pref, "lte_only") || !strcmp(s->mode_pref, "4g_only"));
    *idx = nr ? 1 : (lte ? 2 : 0);
    return nr ? "仅 5G" : (lte ? "4G" : "自动");
}

static int sty_sig_level(const u60_state_t *s)    /* 0..100 */
{
    int v = (s->rsrp + 125) * 100 / 60;
    return v < 0 ? 0 : (v > 100 ? 100 : v);
}
static int sty_sinr_level(const u60_state_t *s)
{
    int v = (int)((s->sinr + 5.0) * 100.0 / 35.0);
    return v < 0 ? 0 : (v > 100 ? 100 : v);
}
static const char *sty_sig_word(const u60_state_t *s)
{
    return (s->rsrp >= -85) ? "极佳" : ((s->rsrp >= -95) ? "良好" : ((s->rsrp >= -105) ? "一般" : "较弱"));
}
static const char *sty_sinr_word(const u60_state_t *s)
{
    return (s->sinr >= 15.0) ? "极佳" : ((s->sinr >= 8.0) ? "良好" : ((s->sinr >= 3.0) ? "一般" : "较弱"));
}

/* speed number + unit as one string pair */
static void sty_speed(long bps, int mb_s, char *v, size_t vc, char *u, size_t uc) { fmt_speed_parts(bps, mb_s, v, vc, u, uc); }
/* live download vs. the peak of the last ~96 s, both in kbps (the history is sampled every 2 s,
 * so the live value is folded in: the bar never lags the number above it) */
static int sty_rx_peak_kbps(const u60_state_t *s)
{
    int cur = (int)(s->rx_bps / 1000), vmax = cur > 100 ? cur : 100;
    for (int i = 0; i < HIST_LEN; i++) if (s->rx_hist[i] > vmax) vmax = s->rx_hist[i];
    return vmax;
}

/* ============================================================================
 * LOCK SCREEN
 * ============================================================================ */
static void sty_cover_statusbar(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char buf[64];
    int pkind = power_mode_kind(s);
    int cy = 14;
    gfx_status_battery(g, 283, cy, s->bat_pct, pkind != 0, pkind == 1, th->is_light);
    snprintf(buf, sizeof(buf), "%d%%", s->bat_pct);
    int pw = gfx_text_vcenter(g, FONT_UI, 13, 278, cy, buf, th->txt_main, 245, ALIGN_RIGHT);
    if (s->airplane_mode) {
        gfx_status_airplane(g, 18.0f, (float)cy, RGB(245, 158, 11));
        gfx_text_vcenter(g, FONT_UI, 13, 30, cy, "飞行模式", th->txt_sub, 245, ALIGN_LEFT);
        return;
    }
    gfx_status_signal(g, 12, cy, s->registered ? s->bars : 0, th->txt_main);
    utf8_fit_px(buf, sizeof(buf), clean_carrier(s), FONT_UI, 13, 278 - pw - 90);
    int lx = 34 + gfx_text_vcenter(g, FONT_UI, 13, 34, cy, buf, th->txt_main, 245, ALIGN_LEFT) + 5;
    gfx_text_vcenter(g, FONT_UI, 13, lx, cy, norm_rat_label(s), th->txt_sub, 240, ALIGN_LEFT);
}

/* notification card in the swipe zone; returns the number of notifications */
static int sty_cover_notif(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, const char *hm, int card_dx,
                           const gfx_theme_t *th)
{
    char buf[96];
    int st = sty_of(g), base_oy = g->oy;
    cover_notif_t notifs[MAX_NOTIFS];
    int n = s->lost_active ? 0 : build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);
    nv->cover_notif_cnt = n;
    if (n <= 0) return 0;
    if (nv->cover_notif_idx < 0 || nv->cover_notif_idx >= n) nv->cover_notif_idx = 0;

    if (st != STY_NOTHING) {
        if (n >= 3) gfx_round_rect(g, 30, 366, 260, 22, 14, C_WHITE, 14, 0, 0);
        if (n >= 2) gfx_round_rect(g, 20, 360, 280, 24, 16, C_WHITE, 22, 0, 0);
    }
    if (card_dx < -22) {
        int locked = LOCK_ON(s);
        gfx_round_rect(g, 232, 316, 74, 42, 12, locked ? RGB(100, 116, 139) : th->bad, 215, 0, 0);
        gfx_text_vcenter(g, FONT_UI, 11, 269, 337, locked ? "需先解锁" : "松手删除", C_WHITE, 255, ALIGN_CENTER);
    } else if (card_dx > 22 && n > 1) {
        gfx_round_rect(g, 14, 316, 74, 42, 12, th->accent, 215, 0, 0);
        gfx_text_vcenter(g, FONT_UI, 11, 51, 337, "切换下条", C_WHITE, 255, ALIGN_CENTER);
    }

    const cover_notif_t *cn = &notifs[nv->cover_notif_idx];
    int ox = (card_dx * 2) / 3;
    if (ox < -105) ox = -105;
    if (ox > 105) ox = 105;
    gfx_set_offset(g, ox, base_oy);

    if (st == STY_NOTHING) {
        sty_surf(g, 10, 300, 300, 62, 22);
        gfx_disc(g, 26.0f, 318.0f, 4.0f, C_RED, 255);
        int tw = gfx_text_vcenter(g, FONT_UI, 11, 296, 318, cn->rtag, th->txt_muted, 245, ALIGN_RIGHT);
        gfx_lang_raw(cn->raw);
        utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 14, 240 - tw);
        gfx_text_vcenter(g, FONT_UI, 14, 38, 318, buf, th->txt_main, 255, ALIGN_LEFT);
        utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 12, 250);
        gfx_text_vcenter(g, FONT_UI, 12, 38, 342, buf, th->txt_sub, 245, ALIGN_LEFT);
        gfx_lang_raw(0);
        if (n > 1 && card_dx > -22 && card_dx < 22) {
            snprintf(buf, sizeof(buf), "+%d", n - 1);
            gfx_text_vcenter(g, FONT_UI, 11, 296, 342, buf, th->txt_muted, 245, ALIGN_RIGHT);
        }
    } else {
        int rad = (st == STY_IOS) ? 20 : 24;
        if (sty_glass(g) || st == STY_GOOGLE) sty_surf(g, 10, 296, 300, 74, rad);
        else gfx_round_rect(g, 10, 296, 300, 74, rad, RGB(44, 44, 46), 240, 0, 0);
        int isz = 36;
        if (cn->icon_kind < 0) {
            gfx_round_rect(g, 22, 315, isz, isz, st == STY_GOOGLE ? 18 : 9, IOS_GREEN, 255, 0, 0);
            gfx_icon_phone(g, 40, 333, C_WHITE);
        } else {
            sty_badge(g, 22, 315, isz, cn->badge_col, cn->icon_kind);
        }
        int tw = gfx_text_vcenter(g, FONT_UI, 11, 296, 316, cn->rtag, th->txt_muted, 245, ALIGN_RIGHT);
        gfx_lang_raw(cn->raw);
        utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 14, 216 - tw);
        sty_bold_vc(g, FONT_UI, 14, 70, 316, buf, th->txt_main, ALIGN_LEFT);
        utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 13, 222);
        gfx_text_vcenter(g, FONT_UI, 13, 70, 338, buf, th->txt_sub, 250, ALIGN_LEFT);
        gfx_lang_raw(0);
        utf8_fit_px(buf, sizeof(buf), cn->line2, FONT_UI, 11, n > 1 ? 180 : 222);
        gfx_text_vcenter(g, FONT_UI, 11, 70, 357, buf, th->txt_muted, 235, ALIGN_LEFT);
        if (n > 1) {
            snprintf(buf, sizeof(buf), "%d/%d", nv->cover_notif_idx + 1, n);
            gfx_text_vcenter(g, FONT_UI, 11, 296, 357, buf, th->txt_muted, 235, ALIGN_RIGHT);
        }
    }
    gfx_set_offset(g, 0, base_oy);
    gfx_hit_add(g, 10, 294, 300, 88, ACT_COVER_NOTIF_TAP, nv->cover_notif_idx);
    return n;
}

static void sty_cover_tail(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    if (s->lost_active) draw_lost_cover_card(g, s, th);
    if (s->sl_need == 1 || s->sl_need == 2) draw_sim_pill(g, s, th);
    else if (s->lost_note[0] && (s->lost_active || s->lost_locknote)) draw_lost_pill(g, s, th);
    gfx_hit_add(g, 40, 416, 240, 60, ACT_EXIT_COVER, 0);
}

/* ============================================================================
 * LOCK CLOCK STYLES (Display → UI style → Lock clock), kept in /etc/u60-screen-clock
 * 0 the style's own, 1 stacked, 2 one line, 3 overlapping, 4 dial
 * ============================================================================ */
static int g_lock_clock = -1;
static int sty_clock_kind(void)
{
    if (g_lock_clock < 0) {
        int v = 0;
        FILE *fp = fopen("/etc/u60-screen-clock", "r");
        if (fp) { if (fscanf(fp, "%d", &v) != 1) v = 0; fclose(fp); }
        g_lock_clock = (v >= 0 && v <= 4) ? v : 0;
    }
    return g_lock_clock;
}
static void sty_clock_set(int k)
{
    if (k < 0 || k > 4) return;
    g_lock_clock = k;
    FILE *fp = fopen("/etc/u60-screen-clock", "w");
    if (fp) { fprintf(fp, "%d\n", k); fclose(fp); }
}

static void sty_clock_dial(gfx_ctx_t *g, float cx, float cy, float r, gfx_col_t face, gfx_col_t hand, gfx_col_t accent)
{
    time_t now = time(NULL);
    struct tm tmv;
    localtime_r(&now, &tmv);
    gfx_ring_arc(g, cx, cy, r, 2.0f, 0.0f, 360.0f, face, 90);
    for (int i = 0; i < 60; i++) {
        float a = (float)i * 6.0f * 3.14159265f / 180.0f;
        float r0 = (i % 5) ? r - 7.0f : r - 13.0f;
        gfx_line_aa(g, cx + sinf(a) * r0, cy - cosf(a) * r0, cx + sinf(a) * (r - 3.0f), cy - cosf(a) * (r - 3.0f),
                    (i % 5) ? 1.2f : 2.6f, face, (i % 5) ? 120 : 235);
    }
    float hm = ((float)(tmv.tm_hour % 12) + (float)tmv.tm_min / 60.0f) * 30.0f * 3.14159265f / 180.0f;
    float mm = (float)tmv.tm_min * 6.0f * 3.14159265f / 180.0f;
    gfx_line_aa(g, cx, cy, cx + sinf(hm) * r * 0.52f, cy - cosf(hm) * r * 0.52f, 6.0f, hand, 255);
    gfx_line_aa(g, cx, cy, cx + sinf(mm) * r * 0.80f, cy - cosf(mm) * r * 0.80f, 4.0f, hand, 255);
    gfx_disc(g, cx, cy, 6.0f, accent, 255);
}

/* lock screen with a chosen clock: centred date and info, clock, then the usual notifications */
static void sty_cover_custom(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th, int ck)
{
    char hm[16], date_s[40], buf[96], fit[96], tv[16], tu[8];
    int st = sty_of(g);
    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));
    sty_cover_statusbar(g, s, th);
    gfx_col_t c1 = C_WHITE, c2 = C_WHITE, acc = IOS_ORANGE;
    if (st == STY_GOOGLE) { c1 = M3_ONPRIC; c2 = M3_PRI; acc = M3_PRI; }
    else if (st == STY_NOTHING) acc = C_RED;
    sty_bold_vc(g, FONT_UI, 17, 160, 50, date_s, th->txt_main, ALIGN_CENTER);
    fmt_bytes_parts(s->today_bytes, tv, sizeof(tv), tu, sizeof(tu));
    snprintf(buf, sizeof(buf), "%s · %s · 今日 %s %s", norm_rat_label(s), clean_carrier(s), tv, tu);
    utf8_fit_px(fit, sizeof(fit), buf, FONT_UI, 12, 280);
    gfx_text_vcenter(g, FONT_UI, 12, 160, 72, fit, th->txt_sub, 240, ALIGN_CENTER);
    int fnt = (st == STY_NOTHING) ? FONT_NUM : FONT_UI;
    char hh[4] = { hm[0], hm[1], 0, 0 }, mi[4] = { hm[3], hm[4], 0, 0 };
    if (ck == 1) {
        sty_bold(g, fnt, 96, 160, 178, hh, c1, ALIGN_CENTER);
        sty_bold(g, fnt, 96, 160, 274, mi, c2, ALIGN_CENTER);
    } else if (ck == 2) {
        sty_bold(g, fnt, 80, 160, 196, hm, c1, ALIGN_CENTER);
    } else if (ck == 3) {          /* overlapping: hours up-left, minutes down-right in the accent */
        sty_bold(g, fnt, 96, 132, 170, hh, c1, ALIGN_CENTER);
        gfx_text_base(g, fnt, 96, 192, 250, mi, st == STY_NOTHING ? C_RED : c2, 225, ALIGN_CENTER);
    } else {
        sty_clock_dial(g, 160.0f, 188.0f, 94.0f, th->txt_main, c1, acc);
    }
    int n = sty_cover_notif(g, nv, s, hm, card_dx, th);
    if (n == 0 && !s->lost_active) gfx_text_vcenter(g, FONT_UI, 12, 160, 330, "没有新通知", th->txt_muted, 235, ALIGN_CENTER);
    sty_cover_tail(g, s, th);
    gfx_text_vcenter(g, FONT_UI, 12, 160, 446, "上滑解锁", th->txt_sub, 235, ALIGN_CENTER);
    if (st == STY_IOS) gfx_round_rect(g, 100, 462, 120, 5, 3, C_WHITE, 235, 0, 0);
}

static void sty_cover_ios(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)
{
    char hm[16], date_s[40], buf[64], v[24], u[12];
    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));
    sty_cover_statusbar(g, s, th);
    sty_bold_vc(g, FONT_UI, 17, 160, 52, date_s, th->txt_main, ALIGN_CENTER);
    sty_bold(g, FONT_UI, 92, 160, 150, hm, th->txt_main, ALIGN_CENTER);

    /* four circular widgets */
    int sig = sty_sig_level(s), cl = s->client_n;
    int traf = (s->quota_gb > 0) ? traffic_used_pct(s) : 40;
    struct { float frac; const char *val; const char *unit; } wd[4];
    char sv[12], bv[12], tv[16], tu[8], cv[8];
    snprintf(sv, sizeof(sv), "%d", s->registered ? s->rsrp : 0);
    snprintf(bv, sizeof(bv), "%d", s->bat_pct);
    fmt_bytes_parts(s->today_bytes, tv, sizeof(tv), tu, sizeof(tu));
    snprintf(cv, sizeof(cv), "%d", cl);
    wd[0].frac = (float)sig / 100.0f;       wd[0].val = s->registered ? sv : "--"; wd[0].unit = "dBm";
    wd[1].frac = (float)s->bat_pct / 100.0f; wd[1].val = bv; wd[1].unit = "%";
    wd[2].frac = (float)traf / 100.0f;      wd[2].val = tv; wd[2].unit = tu;
    wd[3].frac = cl > 0 ? (cl > 8 ? 1.0f : (float)cl / 8.0f) : 0.02f; wd[3].val = cv; wd[3].unit = "终端";
    char tl[16];
    snprintf(tl, sizeof(tl), "今日 %s", tu);
    wd[0].unit = "信号"; wd[1].unit = "电量"; wd[2].unit = tl;
    for (int i = 0; i < 4; i++) {
        float cx = 64.0f + (float)i * 64.0f, cy = 210.0f;
        gfx_disc(g, cx, cy, 26.0f, C_BLACK, 60);
        gfx_ring_arc(g, cx, cy, 25.0f, 4.0f, 0.0f, 360.0f, C_WHITE, 55);
        gfx_ring_arc(g, cx, cy, 25.0f, 4.0f, 0.0f, wd[i].frac * 360.0f, C_WHITE, 245);
        sty_bold_vc(g, FONT_UI, 15, (int)cx, (int)cy, wd[i].val, C_WHITE, ALIGN_CENTER);
        gfx_text_vcenter(g, FONT_UI, 11, (int)cx, (int)cy + 40, wd[i].unit, th->txt_sub, 240, ALIGN_CENTER);
    }
    (void)buf; (void)v; (void)u;

    sty_cover_notif(g, nv, s, hm, card_dx, th);
    sty_cover_tail(g, s, th);
    gfx_text_vcenter(g, FONT_UI, 12, 160, 444, "上滑解锁", th->txt_sub, 235, ALIGN_CENTER);
    gfx_round_rect(g, 100, 462, 120, 5, 3, C_WHITE, 235, 0, 0);
}

static void sty_cover_google(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)
{
    char hm[16], date_s[40], buf[96], tv[16], tu[8];
    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));
    sty_cover_statusbar(g, s, th);
    gfx_text_vcenter(g, FONT_UI, 17, 160, 48, date_s, th->txt_main, 255, ALIGN_CENTER);
    fmt_bytes_parts(s->today_bytes, tv, sizeof(tv), tu, sizeof(tu));
    snprintf(buf, sizeof(buf), "%s · %s · 今日 %s %s", norm_rat_label(s), clean_carrier(s), tv, tu);
    char fit[96];
    utf8_fit_px(fit, sizeof(fit), buf, FONT_UI, 13, 280);
    gfx_text_vcenter(g, FONT_UI, 13, 160, 70, fit, th->txt_sub, 245, ALIGN_CENTER);

    char hh[4] = { hm[0], hm[1], 0, 0 }, mm[4] = { hm[3], hm[4], 0, 0 };
    sty_bold(g, FONT_UI, 96, 160, 174, hh, M3_ONPRIC, ALIGN_CENTER);
    sty_bold(g, FONT_UI, 96, 160, 268, mm, M3_PRI, ALIGN_CENTER);

    int n = sty_cover_notif(g, nv, s, hm, card_dx, th);
    if (n == 0) {
        gfx_text_vcenter(g, FONT_UI, 12, 160, 300, "没有新通知", th->txt_muted, 235, ALIGN_CENTER);
    }
    sty_cover_tail(g, s, th);
    /* lock glyph inline with the hint, well below the Lost & Found pill (386..412) */
    {
        char hb[48];
        int tw = gfx_text_width(FONT_UI, 12, gfx_tr_auto("上滑解锁", hb, sizeof(hb)));
        int lx = 160 - (tw + 18) / 2;
        gfx_round_rect(g, lx, 445, 11, 9, 2, th->txt_sub, 240, 0, 0);
        gfx_ring_arc(g, (float)lx + 5.5f, 445.0f, 4.2f, 1.6f, -90.0f, 180.0f, th->txt_sub, 240);
        gfx_text_vcenter(g, FONT_UI, 12, lx + 18, 448, "上滑解锁", th->txt_sub, 235, ALIGN_LEFT);
    }
}

static void sty_cover_nothing(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)
{
    char hm[16], date_s[40], buf[32];
    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));
    sty_cover_statusbar(g, s, th);
    char hh[4] = { hm[0], hm[1], 0, 0 }, mm[4] = { hm[3], hm[4], 0, 0 };
    gfx_text_base(g, FONT_NUM, 78, 18, 112, hh, C_WHITE, 255, ALIGN_LEFT);
    gfx_text_base(g, FONT_NUM, 78, 18, 192, mm, C_WHITE, 255, ALIGN_LEFT);

    time_t t = time(NULL);
    struct tm tmv;
    localtime_r(&t, &tmv);
    static const char *wd[7] = { "周日", "周一", "周二", "周三", "周四", "周五", "周六" };
    static const char *wd_en[7] = { "SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT" };
    static const char *mo_en[12] = { "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC" };
    int en = (gfx_get_lang() == 2);
    gfx_lang_raw(1);
    gfx_text_vcenter(g, FONT_UI, 13, 302, 72, en ? wd_en[tmv.tm_wday] : wd[tmv.tm_wday], th->txt_muted, 245, ALIGN_RIGHT);
    gfx_lang_raw(0);
    snprintf(buf, sizeof(buf), "%d", tmv.tm_mday);
    gfx_text_base(g, FONT_NUM, 30, 302, 112, buf, C_RED, 255, ALIGN_RIGHT);
    if (en) snprintf(buf, sizeof(buf), "%s", mo_en[tmv.tm_mon]);
    else snprintf(buf, sizeof(buf), "%d 月", tmv.tm_mon + 1);
    gfx_lang_raw(1);
    gfx_text_vcenter(g, FONT_UI, 13, 302, 128, buf, th->txt_muted, 245, ALIGN_RIGHT);
    gfx_lang_raw(0);

    /* four dot rings */
    char tv[16], tu[8], v[4][12];
    fmt_bytes_parts(s->today_bytes, tv, sizeof(tv), tu, sizeof(tu));
    snprintf(v[0], 12, "%d", s->registered ? -s->rsrp : 0);
    snprintf(v[1], 12, "%d", s->bat_pct);
    snprintf(v[2], 12, "%s", tv);
    snprintf(v[3], 12, "%d", s->client_n);
    int on[4] = { sty_sig_level(s) * 24 / 100, s->bat_pct * 24 / 100,
                  (s->quota_gb > 0 ? traffic_used_pct(s) : 40) * 24 / 100, s->client_n > 8 ? 24 : s->client_n * 3 };
    static const char *lb[4] = { "信号", "电量", "流量", "终端" };
    for (int i = 0; i < 4; i++) {
        float cx = 48.0f + (float)i * 75.0f, cy = 252.0f;
        sty_dot_ring(g, cx, cy, 24.0f, 24, on[i], 2.3f, C_WHITE);
        gfx_text_vcenter(g, FONT_UI, 12, (int)cx, (int)cy, v[i], C_WHITE, 255, ALIGN_CENTER);
        gfx_text_vcenter(g, FONT_UI, 11, (int)cx, (int)cy + 36, lb[i], th->txt_muted, 245, ALIGN_CENTER);
    }
    sty_cover_notif(g, nv, s, hm, card_dx, th);
    sty_cover_tail(g, s, th);
    gfx_text_vcenter(g, FONT_UI, 12, 160, 450, "上滑解锁", th->txt_muted, 245, ALIGN_CENTER);
}

static int sty_draw_cover(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)
{
    int ck = sty_of(g) ? sty_clock_kind() : 0;
    if (ck) { sty_cover_custom(g, nv, s, card_dx, th, ck); return 1; }
    switch (sty_of(g)) {
    case STY_IOS:     sty_cover_ios(g, nv, s, card_dx, th); return 1;
    case STY_GOOGLE:  sty_cover_google(g, nv, s, card_dx, th); return 1;
    case STY_NOTHING: sty_cover_nothing(g, nv, s, card_dx, th); return 1;
    }
    return 0;
}

/* ============================================================================
 * HOME
 * ============================================================================ */
static void sty_home_ios(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char v1[24], u1[12], v2[24], u2[12], buf[96];
    sty_bold(g, FONT_UI, 28, 20, 62, "概览", th->txt_main, ALIGN_LEFT);

    /* speed widget */
    sty_surf(g, 14, 76, 292, 112, 20);
    gfx_hit_add(g, 14, 76, 292, 112, ACT_OPEN_SUB, SUB_SPEEDTEST);
    sty_bold_vc(g, FONT_UI, 13, 28, 94, "网速", IOS_TEAL, ALIGN_LEFT);
    snprintf(buf, sizeof(buf), "%s · %s", norm_rat_label(s), s->band[0] ? s->band : "--");
    gfx_text_vcenter(g, FONT_UI, 12, 292, 94, buf, th->txt_muted, 245, ALIGN_RIGHT);
    sty_speed(s->rx_bps, s->unit_mb_s, v1, sizeof(v1), u1, sizeof(u1));
    sty_speed(s->tx_bps, s->unit_mb_s, v2, sizeof(v2), u2, sizeof(u2));
    sty_bold(g, FONT_UI, 40, 28, 150, v1, th->txt_main, ALIGN_LEFT);
    snprintf(buf, sizeof(buf), "↓ %s   ↑ %s %s", u1, v2, u2);
    gfx_text_vcenter(g, FONT_UI, 12, 28, 172, buf, th->txt_muted, 245, ALIGN_LEFT);
    int vmax = 100;
    for (int i = 0; i < HIST_LEN; i++) if (s->rx_hist[i] > vmax) vmax = s->rx_hist[i];
    for (int i = 0; i < 15; i++) {
        int hv = s->rx_hist[HIST_LEN - 15 + i];
        int bh = 6 + hv * 38 / vmax;
        gfx_round_rect(g, 196 + i * 7, 174 - bh, 5, bh, 2, i == 14 ? C_WHITE : IOS_TEAL, 255, 0, 0);
    }

    /* data rings widget */
    sty_surf(g, 14, 196, 140, 132, 20);
    gfx_hit_add(g, 14, 196, 140, 132, ACT_OPEN_SUB, SUB_TRAFFIC);
    float mfrac = (s->quota_gb > 0) ? (float)traffic_used_pct(s) / 100.0f : 0.45f;
    double tgb = (double)s->today_bytes / 1073741824.0;
    float tfrac = (float)(tgb / 5.0);
    sty_ring(g, 58.0f, 240.0f, 30.0f, 8.0f, mfrac, IOS_PINK);
    sty_ring(g, 58.0f, 240.0f, 20.0f, 8.0f, tfrac, IOS_GREEN);
    fmt_bytes_parts(s->month_bytes, v1, sizeof(v1), u1, sizeof(u1));
    int x = 26;
    x += sty_bold(g, FONT_UI, 13, x, 296, v1, IOS_PINK, ALIGN_LEFT) + 3;
    if (s->quota_gb > 0) snprintf(buf, sizeof(buf), "/ %d GB", s->quota_gb);
    else snprintf(buf, sizeof(buf), "%s 本月", u1);
    gfx_text_base(g, FONT_UI, 11, x, 296, buf, th->txt_muted, 245, ALIGN_LEFT);
    fmt_bytes_parts(s->today_bytes, v2, sizeof(v2), u2, sizeof(u2));
    x = 26;
    x += sty_bold(g, FONT_UI, 13, x, 314, v2, IOS_GREEN, ALIGN_LEFT) + 3;
    snprintf(buf, sizeof(buf), "%s 今日", u2);
    gfx_text_base(g, FONT_UI, 11, x, 314, buf, th->txt_muted, 245, ALIGN_LEFT);

    /* battery widget */
    int pkind = power_mode_kind(s);
    sty_surf(g, 166, 196, 140, 132, 20);
    gfx_hit_add(g, 166, 196, 140, 132, ACT_OPEN_SUB, SUB_BATTERY);
    gfx_disc(g, 195.0f, 223.0f, 15.0f, s->bat_pct <= 20 ? IOS_RED : IOS_GREEN, 255);
    gfx_round_rect(g, 190, 214, 10, 17, 2, C_WHITE, 255, 0, 0);
    gfx_round_rect(g, 193, 212, 4, 3, 1, C_WHITE, 255, 0, 0);
    gfx_text_vcenter(g, FONT_UI, 12, 292, 223,
                     pkind == 2 ? "直供" : (pkind == 1 ? "充电中" : (pkind == 3 ? "反向供电" : "电池")),
                     th->txt_muted, 245, ALIGN_RIGHT);
    snprintf(v1, sizeof(v1), "%d", s->bat_pct);
    int bw = sty_bold(g, FONT_UI, 34, 180, 290, v1, th->txt_main, ALIGN_LEFT);
    sty_bold(g, FONT_UI, 17, 182 + bw, 290, "%", th->txt_main, ALIGN_LEFT);
    gfx_round_rect(g, 180, 304, 112, 6, 3, C_WHITE, 40, 0, 0);
    gfx_round_rect(g, 180, 304, 112 * s->bat_pct / 100 < 6 ? 6 : 112 * s->bat_pct / 100, 6, 3,
                   s->bat_pct <= 20 ? IOS_RED : IOS_GREEN, 255, 0, 0);

    /* clients row */
    sty_surf(g, 14, 336, 292, 52, 18);
    gfx_hit_add(g, 14, 336, 292, 52, ACT_OPEN_SUB, SUB_CLIENTS);
    gfx_disc(g, 41.0f, 362.0f, 14.0f, IOS_BLUE, 255);
    gfx_ring_arc(g, 41.0f, 366.0f, 8.0f, 2.0f, -50.0f, 100.0f, C_WHITE, 255);
    gfx_ring_arc(g, 41.0f, 366.0f, 4.0f, 2.0f, -50.0f, 100.0f, C_WHITE, 255);
    gfx_disc(g, 41.0f, 366.0f, 1.6f, C_WHITE, 255);
    if (s->client_n > 0) {
        gfx_lang_raw(1);
        utf8_fit_px(buf, sizeof(buf), s->clients[0].hostname[0] ? s->clients[0].hostname : s->clients[0].mac, FONT_UI, 14, 150);
        sty_bold_vc(g, FONT_UI, 14, 64, 354, buf, th->txt_main, ALIGN_LEFT);
        gfx_lang_raw(0);
        snprintf(buf, sizeof(buf), "%s · %s", s->clients[0].band[0] ? s->clients[0].band : "--", s->clients[0].ip);
        utf8_fit_px(v1, sizeof(v1), buf, FONT_UI, 11, 160);
        gfx_text_vcenter(g, FONT_UI, 11, 64, 373, v1, th->txt_muted, 245, ALIGN_LEFT);
        snprintf(buf, sizeof(buf), "%d 台在线", s->client_n);
        sty_bold_vc(g, FONT_UI, 14, 292, 362, buf, th->txt_main, ALIGN_RIGHT);
    } else {
        sty_bold_vc(g, FONT_UI, 14, 64, 362, "暂无终端连接", th->txt_sub, ALIGN_LEFT);
    }

    /* cellular row -> network page */
    sty_surf(g, 14, 396, 292, 52, 18);
    gfx_hit_add(g, 14, 396, 292, 52, ACT_GOTO_PAGE, 0);
    gfx_disc(g, 41.0f, 422.0f, 14.0f, IOS_GREEN, 255);
    gfx_status_signal(g, 33, 422, s->registered ? s->bars : 0, C_WHITE);
    utf8_fit_px(buf, sizeof(buf), clean_carrier(s), FONT_UI, 14, 120);
    sty_bold_vc(g, FONT_UI, 14, 64, 414, buf, th->txt_main, ALIGN_LEFT);
    if (s->registered) snprintf(buf, sizeof(buf), "%d dBm · SINR %.1f", s->rsrp, s->sinr);
    else snprintf(buf, sizeof(buf), "%s", s->airplane_mode ? "飞行模式" : "无信号");
    utf8_fit_px(v1, sizeof(v1), buf, FONT_UI, 11, 222);
    gfx_text_vcenter(g, FONT_UI, 11, 64, 433, v1, th->txt_muted, 245, ALIGN_LEFT);
    gfx_chevron_right(g, 292.0f, 422.0f, 4.2f, th->txt_muted, 220);
}

static void sty_home_google(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char v1[24], u1[12], v2[24], u2[12], buf[96];
    int hr = sty_hour();
    gfx_text_vcenter(g, FONT_UI, 24, 20, 52, hr < 5 ? "夜深了" : (hr < 12 ? "早上好" : (hr < 18 ? "下午好" : "晚上好")),
                     th->txt_main, 255, ALIGN_LEFT);
    if (s->registered) snprintf(buf, sizeof(buf), "网络运行正常 · %ldh", s->uptime_sec / 3600);
    else snprintf(buf, sizeof(buf), "%s", s->airplane_mode ? "飞行模式已开启" : "正在搜索网络");
    gfx_text_vcenter(g, FONT_UI, 13, 20, 76, buf, th->txt_sub, 245, ALIGN_LEFT);

    /* primary container: live speed */
    sty_card(g, 10, 92, 300, 128, 24, M3_PRIC, sty_glass(g) ? 120 : 255);
    gfx_hit_add(g, 10, 92, 300, 128, ACT_OPEN_SUB, SUB_SPEEDTEST);
    gfx_text_vcenter(g, FONT_UI, 12, 28, 114, "实时网速", RGB(184, 206, 245), 255, ALIGN_LEFT);
    snprintf(buf, sizeof(buf), "%s · %s", norm_rat_label(s), s->band[0] ? s->band : "--");
    int cw = gfx_text_width(FONT_UI, 11, buf) + 20;
    gfx_round_rect(g, 292 - cw, 103, cw, 22, 11, M3_PRI, 46, 0, 0);
    gfx_text_vcenter(g, FONT_UI, 11, 292 - cw / 2, 114, buf, M3_ONPRIC, 255, ALIGN_CENTER);
    sty_speed(s->rx_bps, s->unit_mb_s, v1, sizeof(v1), u1, sizeof(u1));
    sty_speed(s->tx_bps, s->unit_mb_s, v2, sizeof(v2), u2, sizeof(u2));
    int w1 = gfx_text_base(g, FONT_UI, 50, 26, 172, v1, M3_ONPRIC, 255, ALIGN_LEFT);
    gfx_text_base(g, FONT_UI, 26, 26 + w1 + 14, 172, v2, M3_ONPRIC, 255, ALIGN_LEFT);
    snprintf(buf, sizeof(buf), "↓ 下行 %s", u1);
    gfx_text_vcenter(g, FONT_UI, 11, 28, 186, buf, RGB(184, 206, 245), 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 26 + w1 + 14, 186, "↑ 上行", RGB(184, 206, 245), 255, ALIGN_LEFT);
    int vmax = sty_rx_peak_kbps(s);
    float frac = (float)(s->rx_bps / 1000) / (float)vmax;
    if (frac > 1.0f) frac = 1.0f;
    sty_wave_line(g, 28, 204, 196, frac < 0.08f ? 0.08f : frac, M3_PRI, RGB(52, 86, 150), 3.4f);
    sty_speed((long)vmax * 1000L, s->unit_mb_s, v2, sizeof(v2), u2, sizeof(u2));
    snprintf(buf, sizeof(buf), "峰值 %s", v2);
    gfx_text_vcenter(g, FONT_UI, 11, 292, 204, buf, RGB(184, 206, 245), 245, ALIGN_RIGHT);

    /* month data: wavy ring */
    sty_card(g, 10, 228, 146, 152, 24, M3_SC, 0);
    gfx_hit_add(g, 10, 228, 146, 152, ACT_OPEN_SUB, SUB_TRAFFIC);
    float mfrac = (s->quota_gb > 0) ? (float)traffic_used_pct(s) / 100.0f : 0.45f;
    sty_wave_ring(g, 83.0f, 290.0f, 42.0f, mfrac, M3_PRI, M3_SECC);
    fmt_bytes_parts(s->month_bytes, v1, sizeof(v1), u1, sizeof(u1));
    gfx_text_vcenter(g, FONT_UI, 20, 83, 284, v1, th->txt_main, 255, ALIGN_CENTER);
    if (s->quota_gb > 0) snprintf(buf, sizeof(buf), "/ %d GB", s->quota_gb);
    else snprintf(buf, sizeof(buf), "%s", u1);
    gfx_text_vcenter(g, FONT_UI, 11, 83, 303, buf, th->txt_sub, 245, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_UI, 13, 83, 358, "本月流量", th->txt_main, 255, ALIGN_CENTER);

    /* clients: tertiary container with a cookie */
    sty_card(g, 164, 228, 146, 72, 24, M3_TERC, sty_glass(g) ? 120 : 255);
    gfx_hit_add(g, 164, 228, 146, 72, ACT_OPEN_SUB, SUB_CLIENTS);
    sty_cookie(g, 196.0f, 264.0f, 18.0f, M3_TER);
    gfx_ring_arc(g, 196.0f, 271.0f, 11.0f, 2.4f, -48.0f, 96.0f, M3_TERC, 255);
    gfx_ring_arc(g, 196.0f, 271.0f, 6.0f, 2.4f, -48.0f, 96.0f, M3_TERC, 255);
    gfx_disc(g, 196.0f, 271.0f, 2.0f, M3_TERC, 255);
    snprintf(v1, sizeof(v1), "%d", s->client_n);
    gfx_text_base(g, FONT_UI, 24, 224, 266, v1, M3_ONTERC, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 224, 282, "Wi-Fi 终端", M3_ONTERC, 235, ALIGN_LEFT);

    /* battery: secondary container */
    int pkind = power_mode_kind(s);
    sty_card(g, 164, 308, 146, 72, 24, M3_SECC, sty_glass(g) ? 120 : 255);
    gfx_hit_add(g, 164, 308, 146, 72, ACT_OPEN_SUB, SUB_BATTERY);
    gfx_round_rect(g, 176, 324, 40, 40, 12, s->bat_pct <= 20 ? RGB(255, 180, 171) : M3_OK, 255, 0, 0);
    gfx_round_rect(g, 191, 334, 10, 20, 2, M3_OKC, 255, 0, 0);
    gfx_round_rect(g, 194, 332, 4, 3, 1, M3_OKC, 255, 0, 0);
    snprintf(v1, sizeof(v1), "%d%%", s->bat_pct);
    gfx_text_base(g, FONT_UI, 22, 224, 346, v1, M3_ONSECC, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 224, 362,
                     pkind == 2 ? "旁路直供" : (pkind == 1 ? "正在充电" : (pkind == 3 ? "反向供电" : "电池供电")),
                     M3_ONSECC, 235, ALIGN_LEFT);

    /* cellular row */
    sty_card(g, 10, 388, 300, 64, 24, M3_SC, 0);
    gfx_hit_add(g, 10, 388, 300, 64, ACT_GOTO_PAGE, 0);
    gfx_disc(g, 40.0f, 420.0f, 17.0f, M3_PRIC, 255);
    gfx_status_signal(g, 32, 420, s->registered ? s->bars : 0, M3_ONPRIC);
    utf8_fit_px(buf, sizeof(buf), clean_carrier(s), FONT_UI, 15, 140);
    gfx_text_vcenter(g, FONT_UI, 15, 68, 411, buf, th->txt_main, 255, ALIGN_LEFT);
    if (s->registered) snprintf(buf, sizeof(buf), "%d dBm · SINR %.1f", s->rsrp, s->sinr);
    else snprintf(buf, sizeof(buf), "%s", s->airplane_mode ? "飞行模式" : "无信号");
    utf8_fit_px(v1, sizeof(v1), buf, FONT_UI, 12, 220);
    gfx_text_vcenter(g, FONT_UI, 12, 68, 431, v1, th->txt_sub, 245, ALIGN_LEFT);
}

static void sty_home_nothing(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char v1[24], u1[12], v2[24], u2[12], buf[96];
    gfx_text_vcenter(g, FONT_UI, 22, 18, 50, "概览", th->txt_main, 255, ALIGN_LEFT);
    snprintf(buf, sizeof(buf), "%s · %s", clean_carrier(s), norm_rat_label(s));
    utf8_fit_px(v1, sizeof(v1), buf, FONT_UI, 12, 280);
    gfx_text_vcenter(g, FONT_UI, 12, 18, 72, v1, th->txt_muted, 245, ALIGN_LEFT);

    /* speed */
    sty_surf(g, 12, 86, 296, 104, 22);
    gfx_hit_add(g, 12, 86, 296, 104, ACT_OPEN_SUB, SUB_SPEEDTEST);
    sty_speed(s->rx_bps, s->unit_mb_s, v1, sizeof(v1), u1, sizeof(u1));
    sty_speed(s->tx_bps, s->unit_mb_s, v2, sizeof(v2), u2, sizeof(u2));
    snprintf(buf, sizeof(buf), "下行 %s", u1);
    gfx_text_vcenter(g, FONT_UI, 12, 26, 104, buf, th->txt_muted, 245, ALIGN_LEFT);
    gfx_text_base(g, FONT_NUM, 52, 26, 172, v1, C_WHITE, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 12, 294, 104, "上行", th->txt_muted, 245, ALIGN_RIGHT);
    gfx_text_base(g, FONT_NUM, 26, 294, 146, v2, th->txt_muted, 255, ALIGN_RIGHT);
    int vmax = sty_rx_peak_kbps(s);
    int lit = (int)(s->rx_bps / 1000) * 10 / vmax;
    sty_dots(g, 222, 170, 10, lit < 1 ? 1 : lit, 5.0f, 2.2f, C_RED);

    /* signal (white card) */
    gfx_round_rect(g, 12, 198, 144, 112, 22, RGB(242, 242, 242), sty_glass(g) ? 225 : 255, 0, 0);
    gfx_hit_add(g, 12, 198, 144, 112, ACT_GOTO_PAGE, 0);
    gfx_text_vcenter(g, FONT_UI, 12, 26, 216, "信号 dBm", RGB(72, 72, 72), 255, ALIGN_LEFT);
    snprintf(v1, sizeof(v1), "%d", s->registered ? s->rsrp : 0);
    gfx_text_base(g, FONT_NUM, 34, 26, 266, s->registered ? v1 : "--", C_BLACK, 255, ALIGN_LEFT);
    snprintf(buf, sizeof(buf), "%s · %s", s->band[0] ? s->band : "--", sty_sig_word(s));
    gfx_text_vcenter(g, FONT_UI, 12, 26, 290, buf, C_BLACK, 255, ALIGN_LEFT);

    /* today */
    sty_surf(g, 164, 198, 144, 112, 22);
    gfx_hit_add(g, 164, 198, 144, 112, ACT_OPEN_SUB, SUB_TRAFFIC);
    fmt_bytes_parts(s->today_bytes, v1, sizeof(v1), u1, sizeof(u1));
    snprintf(buf, sizeof(buf), "今日 %s", u1);
    gfx_text_vcenter(g, FONT_UI, 12, 178, 216, buf, th->txt_muted, 245, ALIGN_LEFT);
    gfx_text_base(g, FONT_NUM, 34, 178, 266, v1, C_WHITE, 255, ALIGN_LEFT);
    int tp = (s->quota_gb > 0) ? traffic_used_pct(s) : 40;
    sty_dots(g, 178, 290, 14, tp * 14 / 100, 5.0f, 3.0f, C_WHITE);

    /* battery dot ring */
    int pkind = power_mode_kind(s);
    sty_surf(g, 12, 318, 144, 96, 22);
    gfx_hit_add(g, 12, 318, 144, 96, ACT_OPEN_SUB, SUB_BATTERY);
    sty_dot_ring(g, 52.0f, 366.0f, 28.0f, 24, s->bat_pct * 24 / 100, 2.4f, s->bat_pct <= 20 ? C_RED : C_WHITE);
    snprintf(v1, sizeof(v1), "%d", s->bat_pct);
    gfx_text_vcenter(g, FONT_UI, 15, 52, 366, v1, C_WHITE, 255, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_UI, 14, 92, 356, "电池", th->txt_main, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 92, 376, pkind == 2 ? "直供" : (pkind == 1 ? "充电中" : "放电"),
                     th->txt_muted, 245, ALIGN_LEFT);

    /* clients */
    sty_surf(g, 164, 318, 144, 96, 22);
    gfx_hit_add(g, 164, 318, 144, 96, ACT_OPEN_SUB, SUB_CLIENTS);
    gfx_text_vcenter(g, FONT_UI, 14, 178, 338, "终端", th->txt_main, 255, ALIGN_LEFT);
    if (s->client_n > 0) gfx_disc(g, 294.0f, 336.0f, 4.0f, C_RED, 255);
    snprintf(v1, sizeof(v1), "%d", s->client_n);
    gfx_text_base(g, FONT_NUM, 30, 178, 390, v1, C_WHITE, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 178, 402, "台在线", th->txt_muted, 245, ALIGN_LEFT);

    /* SMS line */
    snprintf(buf, sizeof(buf), "短信 · %d", s->sms_n);
    gfx_text_vcenter(g, FONT_UI, 12, 18, 438, buf, th->txt_muted, 245, ALIGN_LEFT);
    gfx_hit_add(g, 12, 424, 296, 28, ACT_OPEN_SUB, SUB_SMS);
    gfx_text_vcenter(g, FONT_UI, 12, 302, 438, "›", th->txt_muted, 245, ALIGN_RIGHT);
}

static int sty_draw_home(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    switch (sty_of(g)) {
    case STY_IOS:     sty_home_ios(g, s, th); return 1;
    case STY_GOOGLE:  sty_home_google(g, s, th); return 1;
    case STY_NOTHING: sty_home_nothing(g, s, th); return 1;
    }
    return 0;
}

/* ============================================================================
 * NETWORK
 * ============================================================================ */
static void sty_net_rows(gfx_ctx_t *g, const u60_state_t *s, int y, int row_h, const gfx_theme_t *th, int st,
                         const char **lbl, const char **val, const int *act, const int *prm, int n)
{
    for (int i = 0; i < n; i++) {
        int ry = y + i * row_h;
        if (st == STY_GOOGLE) {
            if (i == 0) sty_card(g, 10, y, 300, row_h * n, 24, M3_SC, 0);
            if (i) gfx_fill_rect(g, 26, ry, 268, 1, M3_SCHH, 255);
            gfx_text_vcenter(g, FONT_UI, 13, 26, ry + row_h / 2 - 1, lbl[i], th->txt_sub, 245, ALIGN_LEFT);
            gfx_text_vcenter(g, FONT_UI, 14, 294, ry + row_h / 2 - 1, val[i], th->txt_main, 255, ALIGN_RIGHT);
        } else {
            if (i) gfx_fill_rect(g, st == STY_IOS ? 26 : 24, ry, st == STY_IOS ? 284 : 272, 1,
                                 st == STY_NOTHING ? RGB(70, 70, 70) : RGB(84, 84, 88), 200);
            gfx_text_vcenter(g, FONT_UI, st == STY_IOS ? 15 : 13, 26, ry + row_h / 2, lbl[i],
                             st == STY_IOS ? th->txt_main : th->txt_muted, 255, ALIGN_LEFT);
            int rx = (act[i] == ACT_OPEN_SUB) ? 282 : 294;
            gfx_text_vcenter(g, FONT_UI, st == STY_IOS ? 15 : 13, rx, ry + row_h / 2, val[i],
                             st == STY_IOS ? th->txt_muted : th->txt_main, 255, ALIGN_RIGHT);
            if (act[i] == ACT_OPEN_SUB) gfx_chevron_right(g, 294.0f, (float)(ry + row_h / 2), 4.0f, th->txt_muted, 200);
        }
        if (act[i]) gfx_hit_add(g, 10, ry, 300, row_h, act[i], prm[i]);
    }
}

/* Network-mode shortcuts: all three open the network-mode page, so none is highlighted */
static void sty_segment(gfx_ctx_t *g, const u60_state_t *s, int y, const gfx_theme_t *th)
{
    int st = sty_of(g);
    (void)s;
    static const char *lb[3] = { "自动", "仅 5G", "4G" };
    if (st == STY_IOS) {
        sty_card(g, 14, y, 292, 30, 9, RGB(28, 28, 30), 0);
        for (int i = 1; i < 3; i++) gfx_fill_rect(g, 14 + i * 97, y + 7, 1, 16, RGB(72, 72, 76), 255);
        for (int i = 0; i < 3; i++)
            gfx_text_vcenter(g, FONT_UI, 13, 63 + i * 97, y + 15, lb[i], th->txt_main, 255, ALIGN_CENTER);
    } else if (st == STY_GOOGLE) {
        for (int i = 0; i < 3; i++) {
            int bx = 10 + i * 101, bw = 98;
            gfx_round_rect(g, bx, y, bw, 38, 19, M3_SCH, 255, 0, 0);
            gfx_text_vcenter(g, FONT_UI, 13, bx + bw / 2, y + 19, lb[i], th->txt_main, 255, ALIGN_CENTER);
        }
    } else {
        for (int i = 0; i < 3; i++) {
            int bx = 12 + i * 100;
            gfx_round_rect(g, bx, y, 96, 34, 17, RGB(27, 27, 27), 255, C_WHITE, 40);
            gfx_text_vcenter(g, FONT_UI, 13, bx + 48, y + 17, lb[i], th->txt_main, 255, ALIGN_CENTER);
        }
    }
    gfx_hit_add(g, 10, y - 4, 300, 42, ACT_OPEN_SUB, SUB_NETMODE);
}

static void sty_net_values(const u60_state_t *s, char *rsrp, char *sinr, char *band, char *cell, char *apn, size_t cap)
{
    snprintf(rsrp, cap, s->registered ? "%d dBm" : "--", s->rsrp);
    if (s->registered) snprintf(sinr, cap, "%.1f dB", s->sinr); else snprintf(sinr, cap, "--");
    if (s->bw_mhz > 0) snprintf(band, cap, "%s · %d MHz", s->band[0] ? s->band : "--", s->bw_mhz);
    else snprintf(band, cap, "%s", s->band[0] ? s->band : "--");
    snprintf(cell, cap, s->registered ? "%ld / %d" : "--", s->arfcn, s->pci);
    snprintf(apn, cap, "%s", (s->dnn[0] && strcmp(s->dnn, "null")) ? s->dnn : (s->cfg_apn[0] ? s->cfg_apn : "--"));
}

static void sty_net_ios(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char rs[32], sn[32], bd[48], ce[32], ap[48];
    sty_net_values(s, rs, sn, bd, ce, ap, 32);
    sty_bold(g, FONT_UI, 28, 20, 64, "蜂窝网络", th->txt_main, ALIGN_LEFT);
    sty_segment(g, s, 78, th);
    sty_surf(g, 14, 118, 292, 176, 12);
    const char *l1[4] = { "信号强度", "信噪比", "频段 / 带宽", "小区 / PCI" };
    const char *v1[4] = { rs, sn, bd, ce };
    int a1[4] = { 0, 0, ACT_OPEN_SUB, ACT_OPEN_SUB }, p1[4] = { 0, 0, SUB_CARRIERS, SUB_CARRIERS };
    sty_net_rows(g, s, 118, 44, th, STY_IOS, l1, v1, a1, p1, 4);
    /* coloured bars after the signal value */
    int lv = s->registered ? (s->rsrp >= -85 ? 4 : (s->rsrp >= -95 ? 3 : (s->rsrp >= -105 ? 2 : 1))) : 0;
    (void)lv;
    gfx_text_vcenter(g, FONT_UI, 12, 26, 312, "工具", th->txt_muted, 245, ALIGN_LEFT);
    sty_surf(g, 14, 324, 292, 132, 12);
    const char *l2[3] = { "邻区监测", "锁定频段", "网络控制" };
    const char *v2[3] = { "", (s->nr_locked || s->lte_locked) ? "已锁定" : "默认全频", "" };
    int a2[3] = { ACT_OPEN_SUB, ACT_OPEN_SUB, ACT_OPEN_SUB }, p2[3] = { SUB_NBR, SUB_BANDLOCK, SUB_NETCTL };
    sty_net_rows(g, s, 324, 44, th, STY_IOS, l2, v2, a2, p2, 3);
}

static void sty_net_google(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char rs[32], sn[32], bd[48], ce[32], ap[48], v[24];
    sty_net_values(s, rs, sn, bd, ce, ap, 32);
    gfx_text_vcenter(g, FONT_UI, 22, 20, 52, "蜂窝网络", th->txt_main, 255, ALIGN_LEFT);
    char cr[48];
    utf8_fit_px(cr, sizeof(cr), clean_carrier(s), FONT_UI, 12, 120);
    int cw = gfx_text_width(FONT_UI, 12, cr) + 24;
    gfx_round_rect(g, 310 - cw, 40, cw, 26, 13, M3_SCH, 255, 0, 0);
    gfx_text_vcenter(g, FONT_UI, 12, 310 - cw / 2, 53, cr, th->txt_sub, 255, ALIGN_CENTER);
    sty_segment(g, s, 74, th);

    for (int k = 0; k < 2; k++) {
        int x = 10 + k * 154;
        sty_card(g, x, 120, 146, 100, 24, M3_SC, 0);
        gfx_text_vcenter(g, FONT_UI, 12, x + 16, 138, k ? "信噪比" : "信号强度", th->txt_sub, 245, ALIGN_LEFT);
        if (k) snprintf(v, sizeof(v), s->registered ? "%.1f" : "--", s->sinr);
        else snprintf(v, sizeof(v), s->registered ? "%d" : "--", s->rsrp);
        int w = gfx_text_base(g, FONT_UI, 32, x + 14, 178, v, th->txt_main, 255, ALIGN_LEFT);
        gfx_text_base(g, FONT_UI, 12, x + 18 + w, 178, k ? "dB" : "dBm", th->txt_sub, 245, ALIGN_LEFT);
        float fr = (float)(k ? sty_sinr_level(s) : sty_sig_level(s)) / 100.0f;
        sty_wave_line(g, x + 16, 194, 114, fr, M3_PRI, M3_SECC, 3.0f);
        gfx_text_vcenter(g, FONT_UI, 11, x + 16, 210, k ? sty_sinr_word(s) : sty_sig_word(s), M3_OK, 255, ALIGN_LEFT);
    }
    const char *l[3] = { "频段 / 带宽", "ARFCN / PCI", "APN" };
    const char *vv[3] = { bd, ce, ap };
    int a[3] = { ACT_OPEN_SUB, ACT_OPEN_SUB, ACT_OPEN_SUB }, p[3] = { SUB_CARRIERS, SUB_CARRIERS, SUB_NETMODE };
    sty_net_rows(g, s, 228, 44, th, STY_GOOGLE, l, vv, a, p, 3);

    static const char *bl[3] = { "邻区监测", "频段锁定", "网络控制" };
    static const int bp[3] = { SUB_NBR, SUB_BANDLOCK, SUB_NETCTL };
    for (int i = 0; i < 3; i++) {
        int bx = 10 + i * 101;
        gfx_round_rect(g, bx, 372, 98, 40, 20, M3_SECC, 255, 0, 0);
        gfx_text_vcenter(g, FONT_UI, 13, bx + 49, 392, bl[i], M3_ONSECC, 255, ALIGN_CENTER);
        gfx_hit_add(g, bx, 368, 98, 48, ACT_OPEN_SUB, bp[i]);
    }
}

static void sty_net_nothing(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char rs[32], sn[32], bd[48], ce[32], ap[48], v[24], cr[48];
    sty_net_values(s, rs, sn, bd, ce, ap, 32);
    gfx_text_vcenter(g, FONT_UI, 22, 18, 50, "蜂窝网络", th->txt_main, 255, ALIGN_LEFT);
    snprintf(v, sizeof(v), "%s", s->band[0] ? s->band : "--");
    utf8_fit_px(cr, sizeof(cr), clean_carrier(s), FONT_UI, 12, 150);
    char line[96];
    snprintf(line, sizeof(line), "%s · %s", cr, v);
    gfx_text_vcenter(g, FONT_UI, 12, 302, 50, line, th->txt_muted, 245, ALIGN_RIGHT);
    sty_segment(g, s, 70, th);

    sty_surf(g, 12, 112, 296, 96, 22);
    gfx_text_vcenter(g, FONT_UI, 12, 26, 130, "信号强度 dBm", th->txt_muted, 245, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 12, 294, 130, sty_sig_word(s), th->txt_main, 255, ALIGN_RIGHT);
    snprintf(v, sizeof(v), s->registered ? "%d" : "--", s->rsrp);
    gfx_text_base(g, FONT_NUM, 34, 26, 178, v, C_WHITE, 255, ALIGN_LEFT);
    sty_dots(g, 26, 196, 22, sty_sig_level(s) * 22 / 100, 7.0f, 5.5f, C_WHITE);

    sty_surf(g, 12, 216, 296, 92, 22);
    gfx_text_vcenter(g, FONT_UI, 12, 26, 234, "信噪比 dB", th->txt_muted, 245, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 12, 294, 234, sty_sinr_word(s), th->txt_main, 255, ALIGN_RIGHT);
    snprintf(v, sizeof(v), s->registered ? "%.1f" : "--", s->sinr);
    gfx_text_base(g, FONT_NUM, 30, 26, 278, v, C_WHITE, 255, ALIGN_LEFT);
    sty_dots(g, 26, 294, 22, sty_sinr_level(s) * 22 / 100, 7.0f, 5.5f, C_RED);

    sty_surf(g, 12, 316, 296, 80, 22);
    const char *l[2] = { "频段 / 带宽", "ARFCN / PCI" };
    const char *vv[2] = { bd, ce };
    int a[2] = { ACT_OPEN_SUB, ACT_OPEN_SUB }, p[2] = { SUB_CARRIERS, SUB_CARRIERS };
    sty_net_rows(g, s, 318, 38, th, STY_NOTHING, l, vv, a, p, 2);

    static const char *bl[3] = { "邻区", "锁频", "网络控制" };
    static const int bp[3] = { SUB_NBR, SUB_BANDLOCK, SUB_NETCTL };
    for (int i = 0; i < 3; i++) {
        int bx = 12 + i * 100;
        gfx_round_rect(g, bx, 406, 96, 36, 18, RGB(27, 27, 27), 255, C_WHITE, 40);
        gfx_text_vcenter(g, FONT_UI, 13, bx + 48, 424, bl[i], th->txt_main, 255, ALIGN_CENTER);
        gfx_hit_add(g, bx, 402, 96, 44, ACT_OPEN_SUB, bp[i]);
    }
}

static int sty_draw_network(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    switch (sty_of(g)) {
    case STY_IOS:     sty_net_ios(g, s, th); return 1;
    case STY_GOOGLE:  sty_net_google(g, s, th); return 1;
    case STY_NOTHING: sty_net_nothing(g, s, th); return 1;
    }
    return 0;
}

/* ============================================================================
 * PULL-DOWN SHADE (quick toggles + brightness + notification list)
 * ============================================================================ */
static void sty_shade_notifs(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, const char *hm, int vis_h,
                             const gfx_theme_t *th)
{
    char buf[96];
    int st = sty_of(g), base_oy = g->oy;
    cover_notif_t notifs[MAX_NOTIFS];
    int n = build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);
    nv->cover_notif_cnt = n;
    int clip_top = 182 + base_oy, clip_bot = 450 + base_oy;
    if (clip_top < 0) clip_top = 0;
    if (clip_bot > vis_h) clip_bot = vis_h;
    if (n == 0) {
        nv->shade_max_scroll = 0;
        nv->shade_scroll_y = 0;
        if (clip_bot > clip_top) {
            gfx_set_clip(g, 0, clip_top, GFX_W, clip_bot - clip_top);
            sty_surf(g, 10, 188, 300, 60, st == STY_IOS ? 20 : 24);
            gfx_text_vcenter(g, FONT_UI, 13, 160, 218, "当前暂无通知", th->txt_sub, 245, ALIGN_CENTER);
        }
        return;
    }
    int total_h = n * 82 - 6, max_sc = total_h - 264;
    if (max_sc < 0) max_sc = 0;
    nv->shade_max_scroll = max_sc;
    if (nv->shade_scroll_y > max_sc) nv->shade_scroll_y = max_sc;
    if (nv->shade_scroll_y < 0) nv->shade_scroll_y = 0;
    if (clip_bot <= clip_top) return;
    gfx_set_clip(g, 0, clip_top, GFX_W, clip_bot - clip_top);
    for (int i = 0; i < n; i++) {
        int ry = 184 + i * 82 - nv->shade_scroll_y;
        if (ry + 76 < 180 || ry > 452) continue;
        const cover_notif_t *cn = &notifs[i];
        int row_ox = 0;
        if (nv->shade_swipe_idx == i && nv->shade_notif_dx < 0) {
            row_ox = (nv->shade_notif_dx * 2) / 3;
            if (row_ox < -108) row_ox = -108;
            if (nv->shade_notif_dx < -20) {
                gfx_round_rect(g, 234, ry + 16, 74, 44, 12, th->bad, 225, 0, 0);
                gfx_text_vcenter(g, FONT_UI, 11, 271, ry + 38, "松手删除", C_WHITE, 255, ALIGN_CENTER);
            }
        }
        gfx_set_offset(g, row_ox, base_oy);
        int rad = (st == STY_IOS) ? 20 : 22;
        sty_surf(g, 10, ry, 300, 76, rad);
        if (st == STY_NOTHING) {
            gfx_disc(g, 26.0f, (float)(ry + 20), 4.0f, C_RED, 255);
        } else if (cn->icon_kind < 0) {
            gfx_round_rect(g, 22, ry + 14, 34, 34, st == STY_GOOGLE ? 17 : 8, IOS_GREEN, 255, 0, 0);
            gfx_icon_phone(g, 39, ry + 31, C_WHITE);
        } else {
            sty_badge(g, 22, ry + 14, 34, cn->badge_col, cn->icon_kind);
        }
        int tx = (st == STY_NOTHING) ? 38 : 66;
        int tw = gfx_text_vcenter(g, FONT_UI, 11, 296, ry + 20, cn->rtag, th->txt_muted, 240, ALIGN_RIGHT);
        gfx_lang_raw(cn->raw);
        utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 14, 286 - tx - tw - 8);
        if (st == STY_IOS) sty_bold_vc(g, FONT_UI, 14, tx, ry + 20, buf, th->txt_main, ALIGN_LEFT);
        else gfx_text_vcenter(g, FONT_UI, 14, tx, ry + 20, buf, th->txt_main, 255, ALIGN_LEFT);
        utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 12, 294 - tx);
        gfx_text_vcenter(g, FONT_UI, 12, tx, ry + 42, buf, th->txt_sub, 248, ALIGN_LEFT);
        gfx_lang_raw(0);
        utf8_fit_px(buf, sizeof(buf), cn->line2, FONT_UI, 11, 294 - tx);
        gfx_text_vcenter(g, FONT_UI, 11, tx, ry + 61, buf, th->txt_muted, 232, ALIGN_LEFT);
        gfx_set_offset(g, 0, base_oy);
        gfx_hit_add(g, 10, ry, 300, 76, ACT_SHADE_NOTIF_TAP, i);
    }
}

/* brightness: the touch handler maps x 46..256 to 5..100 % */
static void sty_shade_bright(gfx_ctx_t *g, const u60_state_t *s, int y, int h, const gfx_theme_t *th)
{
    int st = sty_of(g);
    int br = s->brightness < 5 ? 5 : (s->brightness > 100 ? 100 : s->brightness);
    int fw = ((br - 5) * 210) / 95;
    float cy = (float)(y + h / 2);
    if (st == STY_NOTHING) {
        sty_surf(g, 10, y, 248, h, h / 2);
        gfx_ring_arc(g, 30.0f, cy, 4.4f, 1.6f, 0.0f, 360.0f, C_WHITE, 230);
        for (int i = 0; i < 8; i++) {
            float a = (float)i * 0.7854f;
            gfx_line_aa(g, 30.0f + cosf(a) * 6.4f, cy + sinf(a) * 6.4f, 30.0f + cosf(a) * 8.2f, cy + sinf(a) * 8.2f, 1.4f, C_WHITE, 230);
        }
        int n = 17, on = (br * n + 50) / 100;
        sty_dots(g, 60, (int)cy, n, on, 7.0f, 4.5f, C_WHITE);
    } else if (st == STY_GOOGLE) {
        gfx_round_rect(g, 10, y, 248, h, h / 2, M3_SECC, 255, 0, 0);
        int fx = 46 + fw;
        gfx_round_rect(g, 10, y, fx - 10 - 3, h, h / 2, M3_PRI, 255, 0, 0);
        gfx_round_rect(g, fx + 1, y + 6, 4, h - 12, 2, M3_PRI, 255, 0, 0);
        gfx_ring_arc(g, 30.0f, cy, 5.0f, 2.0f, 0.0f, 360.0f, M3_ONPRI, 255);
        for (int i = 0; i < 8; i++) {
            float a = (float)i * 0.7854f;
            gfx_line_aa(g, 30.0f + cosf(a) * 7.0f, cy + sinf(a) * 7.0f, 30.0f + cosf(a) * 9.0f, cy + sinf(a) * 9.0f, 1.6f, M3_ONPRI, 255);
        }
    } else {
        sty_card(g, 10, y, 248, h, h / 2, RGB(60, 60, 68), sty_glass(g) ? 0 : 255);
        gfx_round_rect(g, 10, y, 36 + fw, h, h / 2, C_WHITE, 245, 0, 0);
        gfx_ring_arc(g, 28.0f, cy, 4.6f, 1.8f, 0.0f, 360.0f, RGB(142, 142, 147), 255);
        for (int i = 0; i < 8; i++) {
            float a = (float)i * 0.7854f;
            gfx_line_aa(g, 28.0f + cosf(a) * 6.6f, cy + sinf(a) * 6.6f, 28.0f + cosf(a) * 8.6f, cy + sinf(a) * 8.6f, 1.5f, RGB(142, 142, 147), 255);
        }
    }
    gfx_hit_add(g, 10, y - 2, 248, h + 4, ACT_SHADE_BRIGHT, 0);
}

static void sty_shade_clear(gfx_ctx_t *g, int y, int h, int n, const gfx_theme_t *th)
{
    int st = sty_of(g);
    if (n <= 0) return;
    if (st == STY_GOOGLE) gfx_round_rect(g, 264, y, 46, h, h / 2, M3_SCH, 255, 0, 0);
    else if (st == STY_NOTHING) gfx_round_rect(g, 264, y, 46, h, h / 2, RGB(27, 27, 27), 255, C_WHITE, 40);
    else sty_card(g, 264, y, 46, h, h / 2, RGB(60, 60, 68), sty_glass(g) ? 0 : 255);
    gfx_line_aa(g, 281.0f, (float)(y + h / 2 - 6), 293.0f, (float)(y + h / 2 + 6), 2.0f, th->txt_main, 255);
    gfx_line_aa(g, 293.0f, (float)(y + h / 2 - 6), 281.0f, (float)(y + h / 2 + 6), 2.0f, th->txt_main, 255);
    gfx_hit_add(g, 262, y - 4, 50, h + 8, ACT_NOTIF_CLEAR_ALL, 0);
}

static void sty_shade_toggle(gfx_ctx_t *g, int x, int y, int w, int h, int on, int icon, gfx_col_t icol,
                             const char *t1, const char *t2, int act, const gfx_theme_t *th)
{
    int st = sty_of(g);
    if (st == STY_GOOGLE) {
        gfx_round_rect(g, x, y, w, h, h / 2, on ? M3_PRI : M3_SCH, 255, 0, 0);
        gfx_badge_rad = 16; gfx_badge_brd_a = 0; gfx_badge_fg = on ? M3_ONPRI : th->txt_main;
        gfx_icon_badge(g, x + 6, y + (h - 32) / 2, 32, on ? RGB(198, 218, 252) : M3_SCHH, icon);
        gfx_badge_rad = 8; gfx_badge_brd_a = 35; gfx_badge_fg = C_WHITE;
        gfx_text_vcenter(g, FONT_UI, 13, x + 46, y + h / 2 - 7, t1, on ? M3_ONPRI : th->txt_main, 255, ALIGN_LEFT);
        gfx_text_vcenter(g, FONT_UI, 11, x + 46, y + h / 2 + 9, t2, on ? RGB(43, 74, 133) : th->txt_muted, 255, ALIGN_LEFT);
    } else if (st == STY_NOTHING) {
        gfx_round_rect(g, x, y, w, h, h / 2, on ? RGB(242, 242, 242) : RGB(27, 27, 27), 255, C_WHITE, on ? 0 : 30);
        gfx_badge_rad = 16; gfx_badge_brd_a = 0; gfx_badge_fg = C_WHITE;
        gfx_icon_badge(g, x + 6, y + (h - 32) / 2, 32, on ? C_BLACK : RGB(48, 48, 48), icon);
        gfx_badge_rad = 8; gfx_badge_brd_a = 35;
        gfx_text_vcenter(g, FONT_UI, 13, x + 46, y + h / 2 - 7, t1, on ? C_BLACK : th->txt_main, 255, ALIGN_LEFT);
        gfx_text_vcenter(g, FONT_UI, 11, x + 46, y + h / 2 + 9, t2, on ? RGB(80, 80, 80) : th->txt_muted, 255, ALIGN_LEFT);
    } else {
        gfx_badge_rad = w / 2; gfx_badge_brd_a = 0;
        gfx_icon_badge(g, x, y, w, on ? icol : RGB(84, 84, 92), icon);
        gfx_badge_rad = 8; gfx_badge_brd_a = 35;
        (void)w; (void)t1; (void)t2;
    }
    gfx_hit_add(g, x, y, w, h, act, 0);
}

static int sty_draw_shade(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, uint32_t now_ms, const gfx_theme_t *th)
{
    int st = sty_of(g);
    if (!st) {
        g_shade_br_y0 = 96; g_shade_br_y1 = 148; g_shade_br_x0 = 14; g_shade_br_x1 = 306;
        return 0;
    }
    /* slider drawn at y 136..174, x 10..258 (clear-all / settings button sits right of it) */
    g_shade_br_y0 = 134; g_shade_br_y1 = 176; g_shade_br_x0 = 10; g_shade_br_x1 = 258;
    char hm[16], date_s[40], buf[64];
    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));
    int vis_h = GFX_H + g->oy;
    if (vis_h <= 2) return 1;
    draw_main_statusbar(g, s, th);

    int data_on = (s->data_enabled && !s->airplane_mode);
    int rc = (s->rev_chg_mode >= 0 && s->rev_chg_mode <= 2) ? s->rev_chg_mode : 0;
    (void)now_ms;
    cover_notif_t tmp[MAX_NOTIFS];
    int nn = build_cover_notifs(s, nv, hm, tmp, MAX_NOTIFS);

    if (st == STY_IOS) {
        /* connectivity module (2x2 round toggles) + small modules on the right */
        sty_card(g, 10, 32, 140, 96, 24, RGB(60, 60, 68), sty_glass(g) ? 0 : 255);
        sty_shade_toggle(g, 30, 39, 38, 38, s->airplane_mode, ICON_AIRPLANE, IOS_ORANGE, "", "", ACT_AIRPLANE_TOGGLE, th);
        sty_shade_toggle(g, 92, 39, 38, 38, data_on, ICON_DATA, IOS_GREEN, "", "", ACT_DATA_TOGGLE, th);
        sty_shade_toggle(g, 30, 83, 38, 38, rc > 0, ICON_REV_CHG, IOS_GREEN, "", "", ACT_REV_CHG_CYCLE, th);
        sty_shade_toggle(g, 92, 83, 38, 38, 1, ICON_TOOLS, IOS_BLUE, "", "", ACT_SHADE_OPEN_TOOLS, th);
        sty_card(g, 158, 32, 152, 44, 18, RGB(60, 60, 68), sty_glass(g) ? 0 : 255);
        snprintf(buf, sizeof(buf), "%s · %s", norm_rat_label(s), s->band[0] ? s->band : "--");
        sty_bold_vc(g, FONT_UI, 13, 172, 46, buf, th->txt_main, ALIGN_LEFT);
        if (s->registered) snprintf(buf, sizeof(buf), "%d dBm", s->rsrp);
        else snprintf(buf, sizeof(buf), "%s", "--");
        gfx_text_vcenter(g, FONT_UI, 12, 172, 64, buf, th->txt_sub, 245, ALIGN_LEFT);
        sty_card(g, 158, 84, 72, 44, 18, RGB(60, 60, 68), sty_glass(g) ? 0 : 255);
        gfx_badge_rad = 14; gfx_badge_brd_a = 0;
        gfx_icon_badge(g, 180, 92, 28, RGB(84, 84, 92), ICON_GEAR);
        gfx_badge_rad = 8; gfx_badge_brd_a = 35;
        gfx_hit_add(g, 158, 84, 72, 44, ACT_SHADE_OPEN_SETTINGS, 0);
        sty_card(g, 238, 84, 72, 44, 18, RGB(60, 60, 68), sty_glass(g) ? 0 : 255);
        snprintf(buf, sizeof(buf), "%d%%", s->bat_pct);
        sty_bold_vc(g, FONT_UI, 15, 274, 106, buf, th->txt_main, ALIGN_CENTER);
        gfx_hit_add(g, 238, 84, 72, 44, ACT_OPEN_SUB, SUB_BATTERY);
    } else {
        sty_shade_toggle(g, 10, 32, 148, 46, data_on, ICON_DATA, 0, "移动数据", data_on ? "已开启" : "已关闭", ACT_DATA_TOGGLE, th);
        sty_shade_toggle(g, 162, 32, 148, 46, 1, ICON_TOOLS, 0, "应用", "游戏 · 工具", ACT_SHADE_OPEN_TOOLS, th);
        sty_shade_toggle(g, 10, 82, 148, 46, s->airplane_mode, ICON_AIRPLANE, 0, "飞行模式", s->airplane_mode ? "已开启" : "关闭", ACT_AIRPLANE_TOGGLE, th);
        sty_shade_toggle(g, 162, 82, 148, 46, rc > 0, ICON_REV_CHG, 0, "反向供电",
                         rc == 2 ? "18W 快充" : (rc == 1 ? "已开启" : "关闭"), ACT_REV_CHG_CYCLE, th);
        /* settings: small round button in the status row gap */
    }
    sty_shade_bright(g, s, 136, 38, th);
    sty_shade_clear(g, 136, 38, nn, th);
    if (nn <= 0 && st != STY_IOS) {
        /* settings take the free slot when there is nothing to clear */
        if (st == STY_GOOGLE) gfx_round_rect(g, 264, 136, 46, 38, 19, M3_SCH, 255, 0, 0);
        else gfx_round_rect(g, 264, 136, 46, 38, 19, RGB(27, 27, 27), 255, C_WHITE, 40);
        gfx_badge_rad = 13; gfx_badge_brd_a = 0;
        gfx_icon_badge(g, 274, 142, 26, st == STY_GOOGLE ? M3_SCHH : RGB(48, 48, 48), ICON_GEAR);
        gfx_badge_rad = 8; gfx_badge_brd_a = 35;
        gfx_hit_add(g, 262, 132, 50, 46, ACT_SHADE_OPEN_SETTINGS, 0);
    }
    sty_shade_notifs(g, nv, s, hm, vis_h, th);
    gfx_set_clip(g, 0, 0, GFX_W, vis_h);
    /* fade the list out above the handle so a cut-off card reads as "more below" */
    for (int k = 0; k < 22; k++) gfx_fill_rect(g, 0, 436 + k, GFX_W, 1, C_BLACK, 20 + k * 10);
    gfx_fill_rect(g, 0, 458, GFX_W, 22, C_BLACK, 240);
    gfx_round_rect(g, 132, 466, 56, 5, 2, th->txt_sub, 175, 0, 0);
    gfx_hit_add(g, 80, 452, 160, 28, ACT_CLOSE_SHADE, 0);
    return 1;
}

/* ============================================================================
 * MAIN PAGES: OPENCLASH AND LATENCY (carousel: Network · Latency · OpenClash · Home · Wi-Fi)
 * Drawn for every UI style and for Classic.
 * ============================================================================ */
static void pg_title(gfx_ctx_t *g, const char *t, const gfx_theme_t *th)
{
    int st = sty_of(g);
    if (st == STY_IOS) sty_bold(g, FONT_UI, 28, 20, 64, t, th->txt_main, ALIGN_LEFT);
    else if (st == STY_GOOGLE) gfx_text_vcenter(g, FONT_UI, 22, 20, 52, t, th->txt_main, 255, ALIGN_LEFT);
    else if (st == STY_NOTHING) gfx_text_vcenter(g, FONT_UI, 22, 18, 50, t, th->txt_main, 255, ALIGN_LEFT);
    else gfx_text_vcenter(g, FONT_UI, 20, 14, 47, t, th->txt_main, 255, ALIGN_LEFT);
}
static int pg_top(const gfx_ctx_t *g) { return sty_of(g) == STY_IOS ? 80 : 72; }
static void pg_card(gfx_ctx_t *g, int x, int y, int w, int h)
{
    int st = sty_of(g);
    if (st == STY_IOS) sty_surf(g, x, y, w, h, 16);
    else if (st == STY_GOOGLE) sty_card(g, x, y, w, h, 24, M3_SC, 0);
    else if (st == STY_NOTHING) sty_surf(g, x, y, w, h, 22);
    else gfx_glass_card(g, x, y, w, h, 16, 0);
}
static gfx_col_t pg_accent(const gfx_ctx_t *g, const gfx_theme_t *th)
{
    int st = sty_of(g);
    return st == STY_IOS ? IOS_BLUE : (st == STY_GOOGLE ? M3_PRI : (st == STY_NOTHING ? C_WHITE : th->accent));
}
/* a tappable button; sel = filled with the accent */
static void pg_button(gfx_ctx_t *g, int x, int y, int w, int h, const char *t, int sel, int act, int prm, const gfx_theme_t *th)
{
    int st = sty_of(g);
    gfx_col_t fill, txt;
    int rad = h / 2, brd_a = 0;
    if (st == STY_GOOGLE) { fill = sel ? M3_PRI : M3_SECC; txt = sel ? M3_ONPRI : M3_ONSECC; }
    else if (st == STY_NOTHING) { fill = sel ? RGB(242, 242, 242) : RGB(27, 27, 27); txt = sel ? C_BLACK : th->txt_main; brd_a = sel ? 0 : 40; }
    else if (st == STY_IOS) { fill = sel ? IOS_BLUE : RGB(58, 58, 62); txt = C_WHITE; rad = 10; }
    else { fill = sel ? th->accent : RGB(255, 255, 255); txt = sel ? C_WHITE : th->txt_main; rad = 12; }
    gfx_round_rect(g, x, y, w, h, rad, fill, (st == 0 && !sel) ? 26 : 255, C_WHITE, brd_a);
    fit_text_vc(g, FONT_UI, 13, 11, x + w / 2, y + h / 2, w - 12, t, txt, 255, ALIGN_CENTER);
    if (act) gfx_hit_add(g, x, y - 2, w, h + 4, act, prm);
}
static gfx_col_t pg_ms_col(int ms, const gfx_theme_t *th)
{
    if (ms <= 0) return th->bad;
    return ms <= 150 ? th->ok : (ms <= 300 ? th->warn : th->bad);
}
static const char *pg_ms_word(int ms)
{
    if (ms <= 0) return "超时";
    return ms <= 80 ? "极佳" : (ms <= 150 ? "良好" : (ms <= 300 ? "一般" : "较差"));
}

static void sty_page_openclash(gfx_ctx_t *g, const u60_state_t *s, uint32_t now_ms, const gfx_theme_t *th)
{
    char buf[96], fit[96];
    int st = sty_of(g);
    int busy = ms_before(now_ms, s->oc_pend_until);
    gfx_col_t acc = pg_accent(g, th);
    pg_title(g, "OpenClash", th);
    /* on/off switch in the title row */
    int ty = st == STY_IOS ? 42 : (st == STY_GOOGLE ? 40 : (st == STY_NOTHING ? 38 : 36));
    if (busy) gfx_text_vcenter(g, FONT_UI, 11, 252, ty + 12, s->oc_running ? "启动中…" : "停止中…", th->txt_sub, 240, ALIGN_RIGHT);
    gfx_ios_switch(g, 258, ty + 1, 44, 24, s->oc_running);
    gfx_hit_add(g, 240, ty - 6, 76, 38, ACT_OC_TOGGLE, 0);

    int y = pg_top(g);
    /* current node */
    pg_card(g, 10, y, 300, 112);
    gfx_hit_add(g, 10, y, 300, 112, ACT_OPEN_SUB, SUB_OPENCLASH);
    if (!s->oc_running) {
        gfx_text_vcenter(g, FONT_UI, 15, 160, y + 42, "OpenClash 未运行", th->txt_main, 255, ALIGN_CENTER);
        gfx_text_vcenter(g, FONT_UI, 12, 160, y + 68, "当前为蜂窝网络直连", th->txt_sub, 240, ALIGN_CENTER);
    } else {
        gfx_text_vcenter(g, FONT_UI, 12, 24, y + 20, "当前节点", th->txt_sub, 240, ALIGN_LEFT);
        int dly = 0;
        for (int i = 0; i < s->oc_node_n; i++) if (!strcmp(s->oc_nodes[i], s->oc_now)) { dly = s->oc_delays[i]; break; }
        gfx_lang_raw(1);
        utf8_fit_px(fit, sizeof(fit), s->oc_now[0] ? s->oc_now : "--", FONT_UI, 18, 270);
        sty_bold_vc(g, FONT_UI, 18, 24, y + 48, fit, th->txt_main, ALIGN_LEFT);
        gfx_lang_raw(0);
        if (s->oc_group[0]) {
            gfx_lang_raw(1);
            utf8_fit_px(fit, sizeof(fit), s->oc_group, FONT_UI, 12, 150);
            gfx_text_vcenter(g, FONT_UI, 12, 24, y + 74, fit, th->txt_sub, 240, ALIGN_LEFT);
            gfx_lang_raw(0);
        }
        if (dly > 0) {
            snprintf(buf, sizeof(buf), "%d", dly);
            int w = gfx_text_base(g, FONT_NUM, 26, 270, y + 100, buf, pg_ms_col(dly, th), 255, ALIGN_RIGHT);
            (void)w;
            gfx_text_base(g, FONT_UI, 12, 296, y + 100, "ms", th->txt_sub, 240, ALIGN_RIGHT);
            gfx_text_vcenter(g, FONT_UI, 11, 24, y + 94, pg_ms_word(dly), pg_ms_col(dly, th), 255, ALIGN_LEFT);
        } else {
            gfx_text_vcenter(g, FONT_UI, 11, 296, y + 94, "未测速", th->txt_muted, 235, ALIGN_RIGHT);
        }
    }
    y += 120;

    /* proxy mode: a real choice, so the current one is highlighted */
    static const char *const om[3] = { "rule", "global", "direct" };
    static const char *const oml[3] = { "规则", "全局", "直连" };
    for (int i = 0; i < 3; i++)
        pg_button(g, 10 + i * 101, y, 98, 40, oml[i], !strcmp(s->oc_mode[0] ? s->oc_mode : "rule", om[i]),
                  ACT_OC_MODE, i, th);
    y += 50;

    /* fastest nodes */
    int idx[3] = { -1, -1, -1 };
    for (int i = 0; i < s->oc_node_n; i++) {
        int d = s->oc_delays[i];
        if (d <= 0) continue;
        for (int k = 0; k < 3; k++) {
            if (idx[k] < 0 || d < s->oc_delays[idx[k]]) {
                for (int m = 2; m > k; m--) idx[m] = idx[m - 1];
                idx[k] = i;
                break;
            }
        }
    }
    int rows = 0;
    for (int k = 0; k < 3; k++) if (idx[k] >= 0) rows++;
    int ch = 34 + (rows ? rows * 40 : 40);
    pg_card(g, 10, y, 300, ch);
    gfx_text_vcenter(g, FONT_UI, 12, 24, y + 18, "最快节点", th->txt_sub, 240, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 12, 282, y + 18, "全部节点", acc, 255, ALIGN_RIGHT);
    gfx_chevron_right(g, 292.0f, (float)(y + 18), 3.6f, acc, 255);
    gfx_hit_add(g, 180, y, 130, 34, ACT_OPEN_SUB, SUB_OPENCLASH);
    if (!rows) {
        gfx_text_vcenter(g, FONT_UI, 12, 160, y + 54, s->oc_running ? "点击下方“节点测速”" : "--", th->txt_muted, 235, ALIGN_CENTER);
    }
    for (int k = 0; k < 3; k++) {
        if (idx[k] < 0) continue;
        int ry = y + 34 + k * 40;
        int i = idx[k], sel = !strcmp(s->oc_now, s->oc_nodes[i]);
        if (k) gfx_fill_rect(g, 24, ry, 272, 1, st == STY_GOOGLE ? M3_SCHH : RGB(70, 70, 76), 200);
        gfx_disc(g, 28.0f, (float)(ry + 20), 3.5f, sel ? acc : th->txt_muted, sel ? 255 : 110);
        gfx_lang_raw(1);
        utf8_fit_px(fit, sizeof(fit), s->oc_nodes[i], FONT_UI, 13, 190);
        gfx_text_vcenter(g, FONT_UI, 13, 40, ry + 20, fit, th->txt_main, 255, ALIGN_LEFT);
        gfx_lang_raw(0);
        snprintf(buf, sizeof(buf), "%d ms", s->oc_delays[i]);
        gfx_text_vcenter(g, FONT_UI, 13, 296, ry + 20, buf, pg_ms_col(s->oc_delays[i], th), 255, ALIGN_RIGHT);
        gfx_hit_add(g, 10, ry, 300, 40, ACT_OC_NODE, i);
    }
    y += ch + 10;

    if (y + 40 <= 456) {
        pg_button(g, 10, y, 146, 40, "节点测速", 0, ACT_OC_TEST, 0, th);
        pg_button(g, 164, y, 146, 40, "出口 IP", 0, ACT_OPEN_SUB, SUB_IPCHECK, th);
    }
}

static void sty_page_latency(gfx_ctx_t *g, const u60_state_t *s, uint32_t now_ms, const gfx_theme_t *th)
{
    static const char *const def_names[LATENCY_ITEM_CNT] = { "Apple", "Google", "Telegram", "GitHub", "X", "Polymarket" };
    char buf[96];
    int st = sty_of(g);
    int busy = s->lat_loading && ms_before(now_ms, s->lat_pend_until);
    pg_title(g, "网络延迟", th);
    int ty = st == STY_IOS ? 40 : (st == STY_GOOGLE ? 38 : (st == STY_NOTHING ? 36 : 34));
    pg_button(g, 230, ty, 80, 30, busy ? "检测中…" : "检测", !busy, busy ? 0 : ACT_LATENCY_REFRESH, 0, th);

    int ok = 0, done = 0, sum = 0;
    for (int i = 0; i < LATENCY_ITEM_CNT; i++)
        if (s->lat_done[i]) { done++; if (s->lat_ms[i] > 0) { ok++; sum += s->lat_ms[i]; } }
    int avg = ok ? (sum + ok / 2) / ok : 0;

    int y = pg_top(g);
    pg_card(g, 10, y, 300, 76);
    gfx_hit_add(g, 10, y, 300, 76, ACT_OPEN_SUB, SUB_LATENCY);
    if (ok) {
        snprintf(buf, sizeof(buf), "%d", avg);
        int w = gfx_text_base(g, FONT_NUM, 34, 24, y + 46, buf, pg_ms_col(avg, th), 255, ALIGN_LEFT);
        gfx_text_base(g, FONT_UI, 13, 30 + w, y + 46, "ms", th->txt_sub, 240, ALIGN_LEFT);
        gfx_text_vcenter(g, FONT_UI, 11, 24, y + 62, "平均延迟", th->txt_sub, 240, ALIGN_LEFT);
    } else {
        gfx_text_vcenter(g, FONT_UI, 15, 24, y + 30, done ? "全部超时" : (busy ? "正在检测…" : "还没有检测"), th->txt_main, 255, ALIGN_LEFT);
        gfx_text_vcenter(g, FONT_UI, 11, 24, y + 54, "点右上角“检测”", th->txt_sub, 235, ALIGN_LEFT);
    }
    snprintf(buf, sizeof(buf), "可达 %d/%d", ok, LATENCY_ITEM_CNT);
    gfx_text_vcenter(g, FONT_UI, 13, 296, y + 26, buf, th->txt_main, 255, ALIGN_RIGHT);
    int oc_used = (done || busy) ? s->lat_oc_on : s->oc_running;
    gfx_text_vcenter(g, FONT_UI, 11, 296, y + 50, oc_used ? "经 OpenClash" : "蜂窝直连", th->txt_sub, 240, ALIGN_RIGHT);
    y += 84;

    int th_h = (456 - y - 2 * 8) / 3;
    if (th_h > 100) th_h = 100;
    for (int i = 0; i < LATENCY_ITEM_CNT; i++) {
        int cx = 10 + (i % 2) * 154, cy = y + (i / 2) * (th_h + 8);
        int ms = s->lat_ms[i], d = s->lat_done[i];
        pg_card(g, cx, cy, 146, th_h);
        gfx_hit_add(g, cx, cy, 146, th_h, ACT_OPEN_SUB, SUB_LATENCY);
        int custom = s->lat_names[i][0] != 0;
        gfx_lang_raw(custom);
        fit_text_vc(g, FONT_UI, 13, 11, cx + 14, cy + 18, 118, custom ? s->lat_names[i] : def_names[i], th->txt_main, 255, ALIGN_LEFT);
        gfx_lang_raw(0);
        if (busy && !d) {
            gfx_spinner(g, (float)(cx + 128), (float)(cy + 18), 4.6f, 1.5f, now_ms, pg_accent(g, th));
        }
        if (d && ms > 0) {
            snprintf(buf, sizeof(buf), "%d", ms);
            int w = gfx_text_base(g, FONT_NUM, 24, cx + 14, cy + th_h - 22, buf, th->txt_main, 255, ALIGN_LEFT);
            gfx_text_base(g, FONT_UI, 11, cx + 18 + w, cy + th_h - 22, "ms", th->txt_sub, 240, ALIGN_LEFT);
        } else {
            gfx_text_base(g, FONT_UI, 16, cx + 14, cy + th_h - 22, d ? "超时" : "--", d ? th->bad : th->txt_muted, 255, ALIGN_LEFT);
        }
        if (d) {
            gfx_col_t qc = pg_ms_col(ms, th);
            gfx_text_vcenter(g, FONT_UI, 11, cx + 132, cy + th_h - 28, pg_ms_word(ms), qc, 255, ALIGN_RIGHT);
            float fr = ms <= 0 ? 0.0f : (ms >= 400 ? 0.1f : 1.0f - (float)ms / 440.0f);
            if (st == STY_GOOGLE) sty_wave_line(g, cx + 14, cy + th_h - 10, 118, fr < 0.06f ? 0.06f : fr, qc, M3_SCHH, 2.6f);
            else if (st == STY_NOTHING) sty_dots(g, cx + 14, cy + th_h - 10, 14, (int)(fr * 14.0f + 0.5f), 4.0f, 4.4f, qc);
            else {
                gfx_round_rect(g, cx + 14, cy + th_h - 12, 118, 4, 2, C_WHITE, 30, 0, 0);
                gfx_round_rect(g, cx + 14, cy + th_h - 12, (int)(118.0f * (fr < 0.06f ? 0.06f : fr)), 4, 2, qc, 255, 0, 0);
            }
        }
    }
}

/* ============================================================================
 * SETTINGS
 * ============================================================================ */
typedef struct { int icon; gfx_col_t col; const char *title; char sub[64]; int act, prm; int badge; } sty_row_t;

static int sty_draw_settings(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    int st = sty_of(g);
    if (!st) return -1;
    char buf[64];
    sty_row_t r[9];
    int n = 0;
    const gfx_theme_t *cur = th;
    r[n] = (sty_row_t){ ICON_SUN, IOS_BLUE, "主题外观", "", ACT_OPEN_SUB, SUB_SCREEN, 0 };
    snprintf(r[n].sub, sizeof(r[n].sub), "%s", cur->name); n++;
    r[n] = (sty_row_t){ ICON_CLOCK, IOS_INDIGO, "屏幕与锁屏", "", ACT_OPEN_SUB, SUB_SCREEN, 0 };
    if (s->timeout_sec == 0) snprintf(r[n].sub, 64, "保持常亮");
    else if (s->timeout_sec >= 60) snprintf(r[n].sub, 64, "%d 分钟息屏", s->timeout_sec / 60);
    else snprintf(r[n].sub, 64, "%d 秒息屏", s->timeout_sec);
    n++;
    r[n] = (sty_row_t){ ICON_LEAF, IOS_GREEN, "电池与供电", "", ACT_OPEN_SUB, SUB_BATTERY, 0 };
    snprintf(r[n].sub, 64, "%s", (s->rev_chg_mode > 0) ? "反向供电已开" :
             ((s->chg_policy == 2) ? "旁路直供" : ((s->chg_policy == 1) ? "80% 充电保护" : "100% 满充"))); n++;
    int g1 = n;
    r[n] = (sty_row_t){ ICON_BELL, IOS_RED, "消息推送", "", ACT_OPEN_SUB, SUB_BARK, 0 };
    snprintf(r[n].sub, 64, "%s", s->bark_enabled && s->bark_configured ? (s->bark_channels[0] ? s->bark_channels : "已启用")
                                                                        : (s->bark_configured ? "未启用" : "未配置"));
    n++;
    r[n] = (sty_row_t){ ICON_CHIP, IOS_GRAY, "系统状态", "", ACT_OPEN_SUB, SUB_CHARTS, 0 };
    snprintf(r[n].sub, 64, "CPU %d%% · %d°C", s->cpu_pct, s->temp_cpu); n++;
    int mem = (s->mem_total_mb > 0) ? ((s->mem_total_mb - s->mem_avail_mb) * 100) / s->mem_total_mb : 22;
    r[n] = (sty_row_t){ ICON_TRASH, IOS_TEAL, "释放内存", "", ACT_CLEAN_MEM, 0, 0 };
    snprintf(r[n].sub, 64, "内存 %d%%", mem); n++;
    r[n] = (sty_row_t){ ICON_DATA, IOS_ORANGE, "速率单位", "", ACT_UNIT_TOGGLE, 0, 0 };
    snprintf(r[n].sub, 64, "%s", s->unit_mb_s ? "MB/s" : "Mbps"); n++;
    int g2 = n;
    r[n] = (sty_row_t){ ICON_UPDATE, IOS_BLUE, "系统更新", "", ACT_OPEN_SUB, SUB_UPDATE, s->ota_has_update || ota_job_running(s) };
    if (ota_job_running(s)) snprintf(r[n].sub, 64, "升级中…");
    else if (s->ota_has_update) snprintf(r[n].sub, 64, "有新版本");
    else snprintf(r[n].sub, 64, "已运行 %ldh %ldm", s->uptime_sec / 3600, (s->uptime_sec % 3600) / 60);
    n++;
    r[n] = (sty_row_t){ ICON_GEAR, IOS_GRAY, "电源管理", "", ACT_POWER_MENU, 0, 0 };
    snprintf(r[n].sub, 64, "%s", "重启 · 关机"); n++;

    int y = 72;
    int row_h = (st == STY_IOS) ? 44 : 52;
    for (int gi = 0; gi < 3; gi++) {
        int a = (gi == 0) ? 0 : (gi == 1 ? g1 : g2), b = (gi == 0) ? g1 : (gi == 1 ? g2 : n);
        int gh = (b - a) * row_h;
        if (st == STY_IOS) sty_surf(g, 14, y, 292, gh, 12);
        else if (st == STY_GOOGLE) sty_card(g, 10, y, 300, gh, 24, M3_SC, 0);
        else if (st == STY_NOTHING) sty_surf(g, 12, y, 296, gh, 22);
        for (int i = a; i < b; i++) {
            int ry = y + (i - a) * row_h, cy = ry + row_h / 2;
            if (st == STY_GOOGLE) {
                if (i > a) gfx_fill_rect(g, 70, ry, 224, 1, M3_SCHH, 255);
                sty_badge(g, 22, cy - 18, 36, M3_PRI, r[i].icon);
                gfx_text_vcenter(g, FONT_UI, 15, 70, cy - 8, r[i].title, th->txt_main, 255, ALIGN_LEFT);
                utf8_fit_px(buf, sizeof(buf), r[i].sub, FONT_UI, 12, 200);
                gfx_text_vcenter(g, FONT_UI, 12, 70, cy + 10, buf, th->txt_sub, 245, ALIGN_LEFT);
                if (r[i].badge) gfx_disc(g, 292.0f, (float)cy, 4.0f, RGB(242, 184, 181), 255);
            } else if (st == STY_NOTHING) {
                if (i > a) for (int dx = 60; dx < 294; dx += 6) gfx_fill_rect(g, dx, ry, 3, 1, RGB(80, 80, 80), 255);
                sty_badge(g, 24, cy - 16, 32, r[i].col, r[i].icon);
                gfx_text_vcenter(g, FONT_UI, 15, 68, cy - 8, r[i].title, th->txt_main, 255, ALIGN_LEFT);
                utf8_fit_px(buf, sizeof(buf), r[i].sub, FONT_UI, 11, 190);
                gfx_text_vcenter(g, FONT_UI, 11, 68, cy + 10, buf, th->txt_muted, 245, ALIGN_LEFT);
                if (r[i].badge) gfx_disc(g, 280.0f, (float)cy, 4.0f, C_RED, 255);
                gfx_text_vcenter(g, FONT_UI, 14, 296, cy, "›", th->txt_muted, 245, ALIGN_RIGHT);
            } else {
                if (i > a) gfx_fill_rect(g, 60, ry, 246, 1, RGB(84, 84, 88), 200);
                sty_badge(g, 26, cy - 14, 29, r[i].col, r[i].icon);
                gfx_text_vcenter(g, FONT_UI, 15, 68, cy, r[i].title, th->txt_main, 255, ALIGN_LEFT);
                int rx = 284;
                if (r[i].badge) {
                    gfx_disc(g, (float)(rx - 8), (float)cy, 9.0f, IOS_RED, 255);
                    gfx_text_vcenter(g, FONT_UI, 11, rx - 8, cy, "1", C_WHITE, 255, ALIGN_CENTER);
                    rx -= 24;
                }
                int tw_t = gfx_text_width(FONT_UI, 15, r[i].title);
                utf8_fit_px(buf, sizeof(buf), r[i].sub, FONT_UI, 14, rx - 68 - tw_t - 14);
                gfx_text_vcenter(g, FONT_UI, 14, rx, cy, buf, th->txt_muted, 245, ALIGN_RIGHT);
                gfx_chevron_right(g, 296.0f, (float)cy, 4.0f, RGB(90, 90, 96), 255);
            }
            gfx_hit_add(g, 10, ry, 300, row_h, r[i].act, r[i].prm);
        }
        y += gh + ((st == STY_GOOGLE) ? 12 : 18);
    }
    /* certification row: tap for the full-size mark */
    if (st == STY_IOS) sty_surf(g, 14, y, 292, 52, 12);
    else if (st == STY_GOOGLE) sty_card(g, 10, y, 300, 52, 24, M3_SC, 0);
    else sty_surf(g, 12, y, 296, 52, 22);
    sty_ccc(g, 26, y + 11, 38, 30, th->txt_main, 235);
    gfx_text_vcenter(g, FONT_UI, 13, 74, y + 17, "产品认证", th->txt_main, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 74, y + 35, "CMIIT ID: 24C4401A9361", th->txt_muted, 240, ALIGN_LEFT);
    gfx_chevron_right(g, 294.0f, (float)(y + 26), 4.0f, RGB(110, 110, 116), 255);
    gfx_hit_add(g, 10, y, 300, 52, ACT_OPEN_SUB, SUB_CERT);
    return y + 64;
}

/* ============================================================================
 * PRODUCT CERTIFICATION (full size, opened from settings in every UI style)
 * ============================================================================ */
static int sty_draw_sub_cert(gfx_ctx_t *g, const gfx_theme_t *th)
{
    int y = 76;
    gfx_glass_card(g, 10, y, 300, 330, 18, 0);
    sty_ccc(g, 160 - 231 / 2, y + 26, 231, 180, th->txt_main, 250);
    gfx_text_vcenter(g, FONT_UI, 13, 160, y + 232, "CMIIT ID", th->txt_muted, 245, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_NUM, 26, 160, y + 264, "24C4401A9361", th->txt_main, 255, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_UI, 11, 160, y + 300, "ZTE U60 Pro · MU5250", th->txt_sub, 235, ALIGN_CENTER);
    return y + 348;
}

/* ============================================================================
 * SUB-PAGE HEADER
 * ============================================================================ */
static int sty_draw_sub_header(gfx_ctx_t *g, const char *title, const char *right_tag, int right_act,
                               const gfx_theme_t *th)
{
    int st = sty_of(g);
    if (!st) return 0;
    gfx_col_t link = sty_glass(g) ? RGB(150, 205, 255) : th->accent;
    if (st == STY_IOS) {
        gfx_line_aa(g, 22.0f, 39.0f, 15.0f, 46.0f, 2.2f, link, 255);
        gfx_line_aa(g, 15.0f, 46.0f, 22.0f, 53.0f, 2.2f, link, 255);
        gfx_text_vcenter(g, FONT_UI, 15, 27, 46, "返回", link, 255, ALIGN_LEFT);
        char t[64];
        utf8_fit_px(t, sizeof(t), title, FONT_UI, 16, 150);
        sty_bold_vc(g, FONT_UI, 16, 160, 46, t, th->txt_main, ALIGN_CENTER);
    } else {
        if (st == STY_GOOGLE) gfx_disc(g, 30.0f, 46.0f, 18.0f, M3_SCH, 255);
        gfx_line_aa(g, 23.0f, 46.0f, 37.0f, 46.0f, 2.0f, th->txt_main, 255);
        gfx_line_aa(g, 23.0f, 46.0f, 29.0f, 40.0f, 2.0f, th->txt_main, 255);
        gfx_line_aa(g, 23.0f, 46.0f, 29.0f, 52.0f, 2.0f, th->txt_main, 255);
        char t[64];
        utf8_fit_px(t, sizeof(t), title, FONT_UI, 19, 170);
        gfx_text_vcenter(g, FONT_UI, 19, 56, 46, t, th->txt_main, 255, ALIGN_LEFT);
    }
    gfx_hit_add(g, 4, 28, 90, 36, ACT_BACK_MAIN, 0);
    if (right_tag && *right_tag) {
        int tw = gfx_text_width(FONT_UI, 12, right_tag) + 22;
        if (st == STY_IOS) {
            gfx_text_vcenter(g, FONT_UI, 14, 306, 46, right_tag, link, 255, ALIGN_RIGHT);
            tw = gfx_text_width(FONT_UI, 14, right_tag) + 8;
        } else if (st == STY_GOOGLE) {
            gfx_round_rect(g, 310 - tw, 32, tw, 28, 14, M3_SECC, 255, 0, 0);
            gfx_text_vcenter(g, FONT_UI, 12, 310 - tw / 2, 46, right_tag, M3_ONSECC, 255, ALIGN_CENTER);
        } else {
            gfx_round_rect(g, 310 - tw, 32, tw, 28, 14, C_BLACK, 0, C_WHITE, 110);
            gfx_text_vcenter(g, FONT_UI, 12, 310 - tw / 2, 46, right_tag, C_WHITE, 255, ALIGN_CENTER);
        }
        if (right_act) gfx_hit_add(g, 306 - tw, 28, tw + 8, 36, right_act, 0);
    }
    return 1;
}

#endif /* U60_STYLES_H */
