/*
 * u60_games.h - 6-in-1 Liquid Glass Native C Touch Arcade for ZTE U60 Pro (320x480 OLED)
 * Games: 1) 2048  2) Snake  3) Flappy  4) Minesweeper  5) Tetris  6) Ballz
 * Zero external deps; pure gfx.h frosted-glass + anti-aliased vector primitives.
 */
#ifndef U60_GAMES_H
#define U60_GAMES_H

#include "gfx.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GAMES_BEST_PATH "/etc/u60-games-best"

/* Action IDs passed into games_draw() from ui_main.c */
enum {
    GACT_OPEN   = 9001,
    GACT_DIR    = 9002,
    GACT_FLAP   = 9003,
    GACT_MINE   = 9004,
    GACT_MMODE  = 9005,
    GACT_RESET  = 9006,
    GACT_TETRIS = 9007, /* 0=Left, 1=Right, 2=Rotate, 3=SoftDrop, 4=HardDrop */
    GACT_BALLZ  = 9008, /* 0..8=AimCol+Fire, 20=AimLeft, 21=Fire, 22=AimRight, 23=FastFwd */
};

#define BZ_COLS 6
#define BZ_ROWS 7
#define BZ_MAX_BALLS 48

typedef struct {
    float x, y, vx, vy;
    int   active;
    int   delay;
} bz_ball_t;

typedef struct {
    int cur; /* 0=Hub, 1=2048, 2=Snake, 3=Flappy, 4=Mines, 5=Tetris, 6=Ballz */
    int best_2048;
    int best_snake;
    int best_flappy;
    int best_tetris;
    int best_ballz;
    int best_loaded;
    uint32_t rng;

    /* 1. 2048 */
    int g2[4][4];
    int s2;
    int over2;

    /* 2. Snake (15x13 grid) */
    int sn_x[200], sn_y[200], sn_len;
    int sn_dir, sn_ndir; /* 0=U, 1=R, 2=D, 3=L */
    int sn_fx, sn_fy;
    int sn_score, sn_over;
    uint32_t sn_last_ms;

    /* 3. Flappy */
    float fl_y, fl_vy;
    float fl_px[3];
    int   fl_gap[3];
    int   fl_pass[3];
    float fl_tr_y[5];
    int   fl_score, fl_state; /* 0=ready, 1=play, 2=over */
    uint32_t fl_last_ms;

    /* 4. Minesweeper (8x9, 10 mines) */
    unsigned char ms_mine[9][8];
    unsigned char ms_rev[9][8];
    unsigned char ms_flag[9][8];
    unsigned char ms_adj[9][8];
    int ms_init, ms_over, ms_win, ms_flag_mode;

    /* 5. Tetris (10x18 grid) */
    unsigned char tt_board[18][10]; /* 0=empty, 1..7=piece color */
    int tt_type, tt_rot, tt_x, tt_y;
    int tt_next;
    int tt_score, tt_lines, tt_over;
    uint32_t tt_last_ms;

    /* 6. Ballz (6x7 grid) */
    int       bz_grid[BZ_ROWS][BZ_COLS]; /* >0 brick HP, -1 extra ball orb, 0 empty */
    bz_ball_t bz_balls[BZ_MAX_BALLS];
    float     bz_launch_x;
    float     bz_next_x;
    int       bz_next_set;
    float     bz_aim_deg;  /* -68..+68 degrees from straight up */
    int       bz_ball_cnt;
    int       bz_bonus_got;
    int       bz_round;
    int       bz_flying;
    int       bz_fast;
    int       bz_over;
    uint32_t  bz_last_ms;
} u60_games_t;

static u60_games_t g_gm;

static uint32_t gm_rand(void)
{
    if (g_gm.rng == 0) g_gm.rng = 0x5A17C391u;
    uint32_t x = g_gm.rng;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    g_gm.rng = x;
    return x;
}

static void gm_load_best(void)
{
    if (g_gm.best_loaded) return;
    g_gm.best_loaded = 1;
    FILE *fp = fopen(GAMES_BEST_PATH, "r");
    if (fp) {
        int n = fscanf(fp, "%d %d %d %d %d",
                       &g_gm.best_2048, &g_gm.best_snake, &g_gm.best_flappy,
                       &g_gm.best_tetris, &g_gm.best_ballz);
        (void)n;
        fclose(fp);
    }
}

static void gm_save_best(void)
{
    FILE *fp = fopen(GAMES_BEST_PATH, "w");
    if (fp) {
        fprintf(fp, "%d %d %d %d %d\n",
                g_gm.best_2048, g_gm.best_snake, g_gm.best_flappy,
                g_gm.best_tetris, g_gm.best_ballz);
        fclose(fp);
    }
}

/* ==================== Shared Liquid Glass Primitives ==================== */
static void gm_top_spec(gfx_ctx_t *g, int x, int y, int w, int rad, int alpha)
{
    int pad = rad > 6 ? rad - 2 : 4;
    if (w - pad * 2 < 8) return;
    gfx_line_aa(g, (float)(x + pad), (float)(y + 1),
                (float)(x + w - pad), (float)(y + 1),
                1.0f, RGB(255, 255, 255), alpha);
}

static void gm_hud_box(gfx_ctx_t *g, int x, int y, int w, int h,
                       const char *lbl, const char *val, gfx_col_t val_col,
                       const gfx_theme_t *th)
{
    gfx_glass_card(g, x, y, w, h, 13, 0);
    gm_top_spec(g, x, y, w, 13, 72);
    gfx_text_vcenter(g, FONT_UI, 10, x + w / 2, y + 12, lbl, th->txt_muted, 225, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_NUM, 15, x + w / 2, y + h - 13, val, val_col, 255, ALIGN_CENTER);
}

/* Crisp anti-aliased vector chevron arrows (0=Up, 1=Right, 2=Down, 3=Left) */
static void gm_draw_arrow(gfx_ctx_t *g, float cx, float cy, int dir, float sz, gfx_col_t col, int alpha)
{
    float w = 2.2f;
    if (dir == 0) {
        gfx_line_aa(g, cx - sz, cy + sz * 0.45f, cx, cy - sz * 0.55f, w, col, alpha);
        gfx_line_aa(g, cx, cy - sz * 0.55f, cx + sz, cy + sz * 0.45f, w, col, alpha);
    } else if (dir == 1) {
        gfx_line_aa(g, cx - sz * 0.45f, cy - sz, cx + sz * 0.55f, cy, w, col, alpha);
        gfx_line_aa(g, cx + sz * 0.55f, cy, cx - sz * 0.45f, cy + sz, w, col, alpha);
    } else if (dir == 2) {
        gfx_line_aa(g, cx - sz, cy - sz * 0.45f, cx, cy + sz * 0.55f, w, col, alpha);
        gfx_line_aa(g, cx, cy + sz * 0.55f, cx + sz, cy - sz * 0.45f, w, col, alpha);
    } else {
        gfx_line_aa(g, cx + sz * 0.45f, cy - sz, cx - sz * 0.55f, cy, w, col, alpha);
        gfx_line_aa(g, cx - sz * 0.55f, cy, cx + sz * 0.45f, cy + sz, w, col, alpha);
    }
}

static void gm_draw_rotate(gfx_ctx_t *g, float cx, float cy, gfx_col_t col, int alpha)
{
    gfx_ring_arc(g, cx, cy, 7.5f, 2.1f, -60.0f, 275.0f, col, alpha);
    gfx_line_aa(g, cx + 3.0f, cy - 8.2f, cx + 6.8f, cy - 5.2f, 2.0f, col, alpha);
    gfx_line_aa(g, cx + 2.2f, cy - 3.6f, cx + 6.8f, cy - 5.2f, 2.0f, col, alpha);
}

static void gm_draw_mine_icon(gfx_ctx_t *g, float cx, float cy, float r, gfx_col_t col)
{
    float sp = r + 2.8f;
    float dg = sp * 0.707f;
    gfx_line_aa(g, cx - sp, cy, cx + sp, cy, 1.8f, col, 240);
    gfx_line_aa(g, cx, cy - sp, cx, cy + sp, 1.8f, col, 240);
    gfx_line_aa(g, cx - dg, cy - dg, cx + dg, cy + dg, 1.6f, col, 225);
    gfx_line_aa(g, cx - dg, cy + dg, cx + dg, cy - dg, 1.6f, col, 225);
    gfx_disc(g, cx, cy, r * 0.76f, col, 255);
    gfx_disc(g, cx - r * 0.25f, cy - r * 0.25f, r * 0.24f, RGB(255, 255, 255), 220);
}

static void gm_draw_flag_icon(gfx_ctx_t *g, float cx, float cy)
{
    gfx_line_aa(g, cx - 3.0f, cy - 7.5f, cx - 3.0f, cy + 7.5f, 1.8f, RGB(226, 232, 240), 250);
    gfx_line_aa(g, cx - 6.5f, cy + 7.5f, cx + 4.0f, cy + 7.5f, 1.8f, RGB(226, 232, 240), 235);
    gfx_line_aa(g, cx - 2.0f, cy - 7.0f, cx + 6.5f, cy - 3.2f, 2.4f, RGB(251, 113, 133), 255);
    gfx_line_aa(g, cx - 2.0f, cy - 3.5f, cx + 6.5f, cy - 3.2f, 2.6f, RGB(251, 113, 133), 255);
    gfx_line_aa(g, cx - 2.0f, cy - 0.5f, cx + 6.5f, cy - 3.2f, 2.2f, RGB(251, 113, 133), 255);
}

static void gm_draw_overlay(gfx_ctx_t *g, int y, const char *title, gfx_col_t col,
                            const char *sub, int act, const gfx_theme_t *th)
{
    gfx_round_rect(g, 46, y, 228, 86, 18, RGB(8, 12, 22), 238, col, 185);
    gm_top_spec(g, 46, y, 228, 18, 95);
    gfx_text_vcenter(g, FONT_UI, 18, 160, y + 30, title, col, 255, ALIGN_CENTER);
    gfx_round_rect(g, 96, y + 48, 128, 26, 13, col, 55, col, 150);
    gfx_text_vcenter(g, FONT_UI, 12, 160, y + 61, sub, th->txt_main, 250, ALIGN_CENTER);
    gfx_hit_add(g, 46, y, 228, 86, act, 0);
}

/* ==================== 1. 2048 ==================== */
static void gm_2048_spawn(void)
{
    int emp[16], n = 0;
    for (int r = 0; r < 4; r++)
        for (int c = 0; c < 4; c++)
            if (g_gm.g2[r][c] == 0) emp[n++] = r * 4 + c;
    if (n == 0) return;
    int pick = emp[gm_rand() % (uint32_t)n];
    g_gm.g2[pick / 4][pick % 4] = (gm_rand() % 10 == 0) ? 4 : 2;
}

static int gm_2048_can_move(void)
{
    for (int r = 0; r < 4; r++) {
        for (int c = 0; c < 4; c++) {
            if (g_gm.g2[r][c] == 0) return 1;
            if (c < 3 && g_gm.g2[r][c] == g_gm.g2[r][c + 1]) return 1;
            if (r < 3 && g_gm.g2[r][c] == g_gm.g2[r + 1][c]) return 1;
        }
    }
    return 0;
}

static void gm_2048_reset(void)
{
    memset(g_gm.g2, 0, sizeof(g_gm.g2));
    g_gm.s2 = 0;
    g_gm.over2 = 0;
    gm_2048_spawn();
    gm_2048_spawn();
}

static void gm_2048_move(int dir) /* 0=U, 1=R, 2=D, 3=L */
{
    if (g_gm.over2) return;
    int moved = 0;
    for (int i = 0; i < 4; i++) {
        int line[4], out[4] = {0, 0, 0, 0}, n = 0;
        for (int j = 0; j < 4; j++) {
            int r = (dir == 0) ? j : (dir == 2 ? 3 - j : i);
            int c = (dir == 3) ? j : (dir == 1 ? 3 - j : i);
            if (g_gm.g2[r][c] != 0) line[n++] = g_gm.g2[r][c];
        }
        int oi = 0;
        for (int j = 0; j < n; j++) {
            if (j + 1 < n && line[j] == line[j + 1]) {
                out[oi++] = line[j] * 2;
                g_gm.s2 += line[j] * 2;
                j++;
            } else {
                out[oi++] = line[j];
            }
        }
        for (int j = 0; j < 4; j++) {
            int r = (dir == 0) ? j : (dir == 2 ? 3 - j : i);
            int c = (dir == 3) ? j : (dir == 1 ? 3 - j : i);
            if (g_gm.g2[r][c] != out[j]) moved = 1;
            g_gm.g2[r][c] = out[j];
        }
    }
    if (moved) {
        gm_2048_spawn();
        if (g_gm.s2 > g_gm.best_2048) {
            g_gm.best_2048 = g_gm.s2;
            gm_save_best();
        }
        if (!gm_2048_can_move()) g_gm.over2 = 1;
    }
}

static gfx_col_t gm_2048_col(int v)
{
    switch (v) {
    case 2:    return RGB(100, 116, 139);
    case 4:    return RGB(71, 85, 105);
    case 8:    return RGB(2, 132, 199);
    case 16:   return RGB(6, 182, 212);
    case 32:   return RGB(16, 185, 129);
    case 64:   return RGB(245, 158, 11);
    case 128:  return RGB(249, 115, 22);
    case 256:  return RGB(239, 68, 68);
    case 512:  return RGB(236, 72, 153);
    case 1024: return RGB(139, 92, 246);
    default:   return RGB(250, 204, 21);
    }
}

/* ==================== 2. SNAKE ==================== */
static void gm_snake_food(void)
{
    for (int tries = 0; tries < 200; tries++) {
        int fx = (int)(gm_rand() % 15u);
        int fy = (int)(gm_rand() % 13u);
        int clash = 0;
        for (int i = 0; i < g_gm.sn_len; i++)
            if (g_gm.sn_x[i] == fx && g_gm.sn_y[i] == fy) { clash = 1; break; }
        if (!clash) { g_gm.sn_fx = fx; g_gm.sn_fy = fy; return; }
    }
}

static void gm_snake_reset(uint32_t now_ms)
{
    g_gm.sn_len = 4;
    for (int i = 0; i < 4; i++) { g_gm.sn_x[i] = 7 - i; g_gm.sn_y[i] = 6; }
    g_gm.sn_dir = 1;
    g_gm.sn_ndir = 1;
    g_gm.sn_score = 0;
    g_gm.sn_over = 0;
    g_gm.sn_last_ms = now_ms;
    gm_snake_food();
}

static void gm_snake_turn(int dir)
{
    if (g_gm.sn_over) return;
    if ((g_gm.sn_dir == 0 && dir == 2) || (g_gm.sn_dir == 2 && dir == 0) ||
        (g_gm.sn_dir == 1 && dir == 3) || (g_gm.sn_dir == 3 && dir == 1))
        return;
    g_gm.sn_ndir = dir;
}

static int gm_snake_step(uint32_t now_ms)
{
    if (g_gm.sn_over) return 0;
    uint32_t iv = 175u;
    if (g_gm.sn_score > 6) iv = 145u;
    if (g_gm.sn_score > 16) iv = 115u;
    if ((uint32_t)(now_ms - g_gm.sn_last_ms) < iv) return 0;
    g_gm.sn_last_ms = now_ms;
    g_gm.sn_dir = g_gm.sn_ndir;

    int nx = g_gm.sn_x[0] + (g_gm.sn_dir == 1 ? 1 : (g_gm.sn_dir == 3 ? -1 : 0));
    int ny = g_gm.sn_y[0] + (g_gm.sn_dir == 2 ? 1 : (g_gm.sn_dir == 0 ? -1 : 0));
    if (nx < 0 || nx >= 15 || ny < 0 || ny >= 13) { g_gm.sn_over = 1; return 1; }
    for (int i = 0; i < g_gm.sn_len - 1; i++) {
        if (g_gm.sn_x[i] == nx && g_gm.sn_y[i] == ny) { g_gm.sn_over = 1; return 1; }
    }
    int ate = (nx == g_gm.sn_fx && ny == g_gm.sn_fy);
    if (ate && g_gm.sn_len < 195) g_gm.sn_len++;
    for (int i = g_gm.sn_len - 1; i > 0; i--) {
        g_gm.sn_x[i] = g_gm.sn_x[i - 1];
        g_gm.sn_y[i] = g_gm.sn_y[i - 1];
    }
    g_gm.sn_x[0] = nx;
    g_gm.sn_y[0] = ny;
    if (ate) {
        g_gm.sn_score++;
        if (g_gm.sn_score > g_gm.best_snake) {
            g_gm.best_snake = g_gm.sn_score;
            gm_save_best();
        }
        gm_snake_food();
    }
    return 1;
}

/* ==================== 3. FLAPPY BIRD ==================== */
static void gm_flappy_reset(uint32_t now_ms)
{
    g_gm.fl_y = 250.0f;
    g_gm.fl_vy = 0.0f;
    for (int i = 0; i < 3; i++) {
        g_gm.fl_px[i] = 320.0f + (float)(i * 136);
        g_gm.fl_gap[i] = 185 + (int)(gm_rand() % 140u);
        g_gm.fl_pass[i] = 0;
    }
    for (int i = 0; i < 5; i++) g_gm.fl_tr_y[i] = 250.0f;
    g_gm.fl_score = 0;
    g_gm.fl_state = 0;
    g_gm.fl_last_ms = now_ms;
}

static void gm_flappy_flap(uint32_t now_ms)
{
    if (g_gm.fl_state == 2) {
        gm_flappy_reset(now_ms);
        g_gm.fl_state = 1;
        g_gm.fl_vy = -5.1f;
        return;
    }
    if (g_gm.fl_state == 0) {
        g_gm.fl_state = 1;
        g_gm.fl_last_ms = now_ms;
    }
    g_gm.fl_vy = -5.1f;
}

static int gm_flappy_step(uint32_t now_ms)
{
    if (g_gm.fl_state != 1) return 0;
    if ((uint32_t)(now_ms - g_gm.fl_last_ms) < 28u) return 0;
    g_gm.fl_last_ms = now_ms;

    for (int i = 4; i > 0; i--) g_gm.fl_tr_y[i] = g_gm.fl_tr_y[i - 1];
    g_gm.fl_tr_y[0] = g_gm.fl_y;

    g_gm.fl_vy += 0.36f;
    if (g_gm.fl_vy > 7.5f) g_gm.fl_vy = 7.5f;
    g_gm.fl_y += g_gm.fl_vy;

    if (g_gm.fl_y < 86.0f || g_gm.fl_y > 426.0f) {
        g_gm.fl_state = 2;
        return 1;
    }
    for (int i = 0; i < 3; i++) {
        g_gm.fl_px[i] -= 2.75f;
        if (g_gm.fl_px[i] < -48.0f) {
            float maxx = 0.0f;
            for (int j = 0; j < 3; j++) if (g_gm.fl_px[j] > maxx) maxx = g_gm.fl_px[j];
            g_gm.fl_px[i] = maxx + 136.0f;
            g_gm.fl_gap[i] = 175 + (int)(gm_rand() % 150u);
            g_gm.fl_pass[i] = 0;
        }
        if (!g_gm.fl_pass[i] && g_gm.fl_px[i] + 42.0f < 90.0f) {
            g_gm.fl_pass[i] = 1;
            g_gm.fl_score++;
            if (g_gm.fl_score > g_gm.best_flappy) {
                g_gm.best_flappy = g_gm.fl_score;
                gm_save_best();
            }
        }
        if (g_gm.fl_px[i] < 103.0f && g_gm.fl_px[i] + 42.0f > 81.0f) {
            if (g_gm.fl_y - 10.0f < (float)(g_gm.fl_gap[i] - 50) ||
                g_gm.fl_y + 10.0f > (float)(g_gm.fl_gap[i] + 50)) {
                g_gm.fl_state = 2;
                return 1;
            }
        }
    }
    return 1;
}

/* ==================== 4. MINESWEEPER (8x9, 10 mines) ==================== */
static void gm_mines_reset(void)
{
    memset(g_gm.ms_mine, 0, sizeof(g_gm.ms_mine));
    memset(g_gm.ms_rev, 0, sizeof(g_gm.ms_rev));
    memset(g_gm.ms_flag, 0, sizeof(g_gm.ms_flag));
    memset(g_gm.ms_adj, 0, sizeof(g_gm.ms_adj));
    g_gm.ms_init = 0;
    g_gm.ms_over = 0;
    g_gm.ms_win = 0;
    g_gm.ms_flag_mode = 0;
}

static void gm_mines_place(int sr, int sc)
{
    int placed = 0;
    while (placed < 10) {
        int r = (int)(gm_rand() % 9u);
        int c = (int)(gm_rand() % 8u);
        if (g_gm.ms_mine[r][c]) continue;
        if (abs(r - sr) <= 1 && abs(c - sc) <= 1) continue;
        g_gm.ms_mine[r][c] = 1;
        placed++;
    }
    for (int r = 0; r < 9; r++) {
        for (int c = 0; c < 8; c++) {
            int cnt = 0;
            for (int dr = -1; dr <= 1; dr++)
                for (int dc = -1; dc <= 1; dc++) {
                    int nr = r + dr, nc = c + dc;
                    if (nr >= 0 && nr < 9 && nc >= 0 && nc < 8 && g_gm.ms_mine[nr][nc]) cnt++;
                }
            g_gm.ms_adj[r][c] = (unsigned char)cnt;
        }
    }
    g_gm.ms_init = 1;
}

static void gm_mines_flood(int r, int c)
{
    int q[80], qh = 0, qt = 0;
    q[qt++] = r * 8 + c;
    while (qh < qt) {
        int cur = q[qh++];
        int cr = cur / 8, cc = cur % 8;
        if (g_gm.ms_rev[cr][cc] || g_gm.ms_flag[cr][cc]) continue;
        g_gm.ms_rev[cr][cc] = 1;
        if (g_gm.ms_adj[cr][cc] == 0) {
            for (int dr = -1; dr <= 1; dr++)
                for (int dc = -1; dc <= 1; dc++) {
                    int nr = cr + dr, nc = cc + dc;
                    if (nr >= 0 && nr < 9 && nc >= 0 && nc < 8 && !g_gm.ms_rev[nr][nc] && qt < 78)
                        q[qt++] = nr * 8 + nc;
                }
        }
    }
}

static void gm_mines_tap(int idx)
{
    if (g_gm.ms_over || g_gm.ms_win) return;
    int r = idx / 8, c = idx % 8;
    if (r < 0 || r >= 9 || c < 0 || c >= 8) return;
    if (g_gm.ms_flag_mode) {
        if (!g_gm.ms_rev[r][c]) g_gm.ms_flag[r][c] = !g_gm.ms_flag[r][c];
        return;
    }
    if (g_gm.ms_flag[r][c]) return;
    if (!g_gm.ms_init) gm_mines_place(r, c);
    if (g_gm.ms_mine[r][c]) {
        g_gm.ms_rev[r][c] = 1;
        g_gm.ms_over = 1;
        return;
    }
    gm_mines_flood(r, c);
    int left = 0;
    for (int i = 0; i < 9; i++)
        for (int j = 0; j < 8; j++)
            if (!g_gm.ms_mine[i][j] && !g_gm.ms_rev[i][j]) left++;
    if (left == 0) g_gm.ms_win = 1;
}

/* ==================== 5. TETRIS (10x18) ==================== */
/* 7 standard Tetrominoes: 4x4 bitmasks per rotation (0..3) */
static const uint16_t TT_SHAPES[7][4] = {
    /* I */ { 0x0F00, 0x2222, 0x00F0, 0x4444 },
    /* O */ { 0x6600, 0x6600, 0x6600, 0x6600 },
    /* T */ { 0x4E00, 0x4640, 0x0E40, 0x4C40 },
    /* S */ { 0x6C00, 0x4620, 0x06C0, 0x8C40 },
    /* Z */ { 0xC600, 0x2640, 0x0C60, 0x4C80 },
    /* J */ { 0x8E00, 0x6440, 0x0E20, 0x44C0 },
    /* L */ { 0x2E00, 0x4460, 0x0E80, 0xC440 }
};

static gfx_col_t gm_tt_col(int id)
{
    switch (id) {
    case 1: return RGB(34, 211, 238);  /* I cyan */
    case 2: return RGB(250, 204, 21);  /* O gold */
    case 3: return RGB(167, 139, 250); /* T violet */
    case 4: return RGB(52, 211, 153);  /* S emerald */
    case 5: return RGB(251, 113, 133); /* Z coral */
    case 6: return RGB(56, 189, 248);  /* J sky */
    default:return RGB(251, 146, 60);  /* L orange */
    }
}

static int gm_tt_cell(int type, int rot, int r, int c)
{
    uint16_t m = TT_SHAPES[type % 7][rot & 3];
    return (m >> (15 - (r * 4 + c))) & 1;
}

static int gm_tt_fits(int type, int rot, int px, int py)
{
    for (int r = 0; r < 4; r++) {
        for (int c = 0; c < 4; c++) {
            if (!gm_tt_cell(type, rot, r, c)) continue;
            int bx = px + c, by = py + r;
            if (bx < 0 || bx >= 10 || by >= 18) return 0;
            if (by >= 0 && g_gm.tt_board[by][bx]) return 0;
        }
    }
    return 1;
}

static void gm_tt_spawn(void)
{
    g_gm.tt_type = g_gm.tt_next;
    g_gm.tt_next = (int)(gm_rand() % 7u);
    g_gm.tt_rot = 0;
    g_gm.tt_x = 3;
    g_gm.tt_y = -1;
    if (!gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x, g_gm.tt_y)) {
        g_gm.tt_over = 1;
    }
}

static void gm_tt_reset(uint32_t now_ms)
{
    memset(g_gm.tt_board, 0, sizeof(g_gm.tt_board));
    g_gm.tt_score = 0;
    g_gm.tt_lines = 0;
    g_gm.tt_over = 0;
    g_gm.tt_last_ms = now_ms;
    g_gm.tt_next = (int)(gm_rand() % 7u);
    gm_tt_spawn();
}

static void gm_tt_lock(void)
{
    for (int r = 0; r < 4; r++) {
        for (int c = 0; c < 4; c++) {
            if (!gm_tt_cell(g_gm.tt_type, g_gm.tt_rot, r, c)) continue;
            int bx = g_gm.tt_x + c, by = g_gm.tt_y + r;
            if (by >= 0 && by < 18 && bx >= 0 && bx < 10)
                g_gm.tt_board[by][bx] = (unsigned char)(g_gm.tt_type + 1);
        }
    }
    int cleared = 0;
    for (int r = 17; r >= 0; r--) {
        int full = 1;
        for (int c = 0; c < 10; c++) if (!g_gm.tt_board[r][c]) { full = 0; break; }
        if (full) {
            cleared++;
            for (int rr = r; rr > 0; rr--)
                memcpy(g_gm.tt_board[rr], g_gm.tt_board[rr - 1], 10);
            memset(g_gm.tt_board[0], 0, 10);
            r++;
        }
    }
    if (cleared > 0) {
        static const int pts[5] = { 0, 100, 300, 500, 800 };
        g_gm.tt_lines += cleared;
        g_gm.tt_score += pts[cleared > 4 ? 4 : cleared];
        if (g_gm.tt_score > g_gm.best_tetris) {
            g_gm.best_tetris = g_gm.tt_score;
            gm_save_best();
        }
    }
    gm_tt_spawn();
}

static void gm_tt_act(int op, uint32_t now_ms)
{
    if (g_gm.tt_over) return;
    if (op == 0) { /* Left */
        if (gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x - 1, g_gm.tt_y)) g_gm.tt_x--;
    } else if (op == 1) { /* Right */
        if (gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x + 1, g_gm.tt_y)) g_gm.tt_x++;
    } else if (op == 2) { /* Rotate with simple wall-kick */
        int nr = (g_gm.tt_rot + 1) & 3;
        static const int kicks[5] = { 0, -1, 1, -2, 2 };
        for (int k = 0; k < 5; k++) {
            if (gm_tt_fits(g_gm.tt_type, nr, g_gm.tt_x + kicks[k], g_gm.tt_y)) {
                g_gm.tt_rot = nr;
                g_gm.tt_x += kicks[k];
                break;
            }
        }
    } else if (op == 3) { /* Soft drop */
        if (gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x, g_gm.tt_y + 1)) {
            g_gm.tt_y++;
            g_gm.tt_score += 1;
            g_gm.tt_last_ms = now_ms;
        } else {
            gm_tt_lock();
        }
    } else if (op == 4) { /* Hard drop */
        while (gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x, g_gm.tt_y + 1)) {
            g_gm.tt_y++;
            g_gm.tt_score += 2;
        }
        if (g_gm.tt_score > g_gm.best_tetris) {
            g_gm.best_tetris = g_gm.tt_score;
            gm_save_best();
        }
        gm_tt_lock();
        g_gm.tt_last_ms = now_ms;
    }
}

static int gm_tt_step(uint32_t now_ms)
{
    if (g_gm.tt_over) return 0;
    uint32_t lv = (uint32_t)(g_gm.tt_lines / 8);
    uint32_t iv = (lv >= 8u) ? 140u : (520u - lv * 46u);
    if ((uint32_t)(now_ms - g_gm.tt_last_ms) < iv) return 0;
    g_gm.tt_last_ms = now_ms;
    if (gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x, g_gm.tt_y + 1)) {
        g_gm.tt_y++;
    } else {
        gm_tt_lock();
    }
    return 1;
}

/* ==================== 6. BALLZ (6x7 Brick Breaker) ==================== */
/* Playfield box: x=16..304 (w=288), y=120..404 (h=284), cell=48x36 */
static void gm_bz_spawn_row(void)
{
    for (int c = 0; c < BZ_COLS; c++) {
        if (g_gm.bz_grid[BZ_ROWS - 1][c] > 0) {
            g_gm.bz_over = 1;
            return;
        }
    }
    for (int r = BZ_ROWS - 1; r > 0; r--)
        memcpy(g_gm.bz_grid[r], g_gm.bz_grid[r - 1], sizeof(g_gm.bz_grid[0]));
    memset(g_gm.bz_grid[0], 0, sizeof(g_gm.bz_grid[0]));

    int orb_col = (int)(gm_rand() % (uint32_t)BZ_COLS);
    int placed = 0;
    for (int c = 0; c < BZ_COLS; c++) {
        if (c == orb_col && g_gm.bz_round > 1 && g_gm.bz_ball_cnt < BZ_MAX_BALLS) {
            g_gm.bz_grid[0][c] = -1;
        } else if ((gm_rand() % 100u) < 55u) {
            int hp = g_gm.bz_round;
            if ((gm_rand() % 5u) == 0u) hp = g_gm.bz_round * 2;
            g_gm.bz_grid[0][c] = hp;
            placed++;
        }
    }
    if (placed == 0) {
        int fc = (orb_col + 1) % BZ_COLS;
        g_gm.bz_grid[0][fc] = g_gm.bz_round;
    }
}

static void gm_bz_reset(uint32_t now_ms)
{
    memset(g_gm.bz_grid, 0, sizeof(g_gm.bz_grid));
    memset(g_gm.bz_balls, 0, sizeof(g_gm.bz_balls));
    g_gm.bz_launch_x = 160.0f;
    g_gm.bz_next_x = 160.0f;
    g_gm.bz_next_set = 0;
    g_gm.bz_aim_deg = 16.0f;
    g_gm.bz_ball_cnt = 1;
    g_gm.bz_bonus_got = 0;
    g_gm.bz_round = 1;
    g_gm.bz_flying = 0;
    g_gm.bz_fast = 0;
    g_gm.bz_over = 0;
    g_gm.bz_last_ms = now_ms;
    gm_bz_spawn_row();
}

static void gm_bz_fire(uint32_t now_ms)
{
    if (g_gm.bz_over || g_gm.bz_flying) return;
    float rad = g_gm.bz_aim_deg * 0.01745329f;
    float spd = 5.4f;
    float vx = sinf(rad) * spd;
    float vy = -cosf(rad) * spd;
    int n = g_gm.bz_ball_cnt;
    if (n > BZ_MAX_BALLS) n = BZ_MAX_BALLS;
    for (int i = 0; i < n; i++) {
        g_gm.bz_balls[i].x = g_gm.bz_launch_x;
        g_gm.bz_balls[i].y = 398.0f;
        g_gm.bz_balls[i].vx = vx;
        g_gm.bz_balls[i].vy = vy;
        g_gm.bz_balls[i].active = 1;
        g_gm.bz_balls[i].delay = i * 4;
    }
    for (int i = n; i < BZ_MAX_BALLS; i++) g_gm.bz_balls[i].active = 0;
    g_gm.bz_next_set = 0;
    g_gm.bz_bonus_got = 0;
    g_gm.bz_flying = 1;
    g_gm.bz_fast = 0;
    g_gm.bz_last_ms = now_ms;
}

static void gm_bz_act(int param, uint32_t now_ms)
{
    if (g_gm.bz_over) return;
    if (g_gm.bz_flying) {
        g_gm.bz_fast = 1; /* Tap anywhere while flying speeds up balls */
        return;
    }
    if (param >= 0 && param <= 8) {
        /* Tapped one of 9 aim columns across playfield */
        float tx = 32.0f + (float)param * 32.0f;
        float dx = tx - g_gm.bz_launch_x;
        float dy = -165.0f;
        float deg = atan2f(dx, -dy) * 57.29578f;
        if (deg < -68.0f) deg = -68.0f;
        if (deg > 68.0f)  deg = 68.0f;
        g_gm.bz_aim_deg = deg;
        gm_bz_fire(now_ms);
    } else if (param == 20) {
        g_gm.bz_aim_deg -= 8.0f;
        if (g_gm.bz_aim_deg < -68.0f) g_gm.bz_aim_deg = -68.0f;
    } else if (param == 22) {
        g_gm.bz_aim_deg += 8.0f;
        if (g_gm.bz_aim_deg > 68.0f) g_gm.bz_aim_deg = 68.0f;
    } else if (param == 21) {
        gm_bz_fire(now_ms);
    }
}

static int gm_bz_step(uint32_t now_ms)
{
    if (!g_gm.bz_flying || g_gm.bz_over) return 0;
    if ((uint32_t)(now_ms - g_gm.bz_last_ms) < 22u) return 0;
    g_gm.bz_last_ms = now_ms;

    int substeps = g_gm.bz_fast ? 4 : 2;
    int alive = 0;
    for (int st = 0; st < substeps; st++) {
        alive = 0;
        for (int i = 0; i < BZ_MAX_BALLS; i++) {
            bz_ball_t *b = &g_gm.bz_balls[i];
            if (!b->active) continue;
            alive++;
            if (b->delay > 0) { b->delay--; continue; }

            b->x += b->vx;
            b->y += b->vy;

            /* Wall bounce (x: 22..298, y>=126) */
            if (b->x < 22.0f)  { b->x = 22.0f;  b->vx = fabsf(b->vx); }
            if (b->x > 298.0f) { b->x = 298.0f; b->vx = -fabsf(b->vx); }
            if (b->y < 126.0f) { b->y = 126.0f; b->vy = fabsf(b->vy); }

            /* Floor catch */
            if (b->y > 400.0f) {
                b->active = 0;
                if (!g_gm.bz_next_set) {
                    g_gm.bz_next_x = b->x;
                    if (g_gm.bz_next_x < 32.0f)  g_gm.bz_next_x = 32.0f;
                    if (g_gm.bz_next_x > 288.0f) g_gm.bz_next_x = 288.0f;
                    g_gm.bz_next_set = 1;
                }
                continue;
            }

            /* Brick & orb collision */
            int col = (int)((b->x - 16.0f) / 48.0f);
            int row = (int)((b->y - 124.0f) / 36.0f);
            if (row >= 0 && row < BZ_ROWS && col >= 0 && col < BZ_COLS) {
                int cell = g_gm.bz_grid[row][col];
                if (cell == -1) {
                    float ox = 16.0f + (float)col * 48.0f + 24.0f;
                    float oy = 124.0f + (float)row * 36.0f + 18.0f;
                    float ddx = b->x - ox, ddy = b->y - oy;
                    if (ddx * ddx + ddy * ddy < 196.0f) {
                        g_gm.bz_grid[row][col] = 0;
                        g_gm.bz_bonus_got++;
                    }
                } else if (cell > 0) {
                    float bx0 = 16.0f + (float)col * 48.0f + 2.0f;
                    float by0 = 124.0f + (float)row * 36.0f + 2.0f;
                    float cx = bx0 + 22.0f, cy = by0 + 16.0f;
                    float ox = (b->x - cx) / 24.0f;
                    float oy = (b->y - cy) / 18.0f;
                    if (fabsf(ox) > fabsf(oy)) b->vx = -b->vx;
                    else                       b->vy = -b->vy;
                    g_gm.bz_grid[row][col]--;
                }
            }
        }
        if (alive == 0) break;
    }

    if (alive == 0) {
        g_gm.bz_flying = 0;
        g_gm.bz_fast = 0;
        if (g_gm.bz_next_set) g_gm.bz_launch_x = g_gm.bz_next_x;
        g_gm.bz_ball_cnt += g_gm.bz_bonus_got;
        if (g_gm.bz_ball_cnt > BZ_MAX_BALLS) g_gm.bz_ball_cnt = BZ_MAX_BALLS;
        g_gm.bz_round++;
        if (g_gm.bz_round > g_gm.best_ballz) {
            g_gm.best_ballz = g_gm.bz_round;
            gm_save_best();
        }
        gm_bz_spawn_row();
    }
    return 1;
}

static gfx_col_t gm_bz_brick_col(int hp)
{
    if (hp <= 2)  return RGB(56, 189, 248);
    if (hp <= 5)  return RGB(52, 211, 153);
    if (hp <= 10) return RGB(245, 158, 11);
    if (hp <= 18) return RGB(251, 113, 133);
    return RGB(167, 139, 250);
}

/* ==================== PUBLIC HOOKS FOR ui_main.c ==================== */
static int games_in_game(void) { return g_gm.cur != 0; }
static int games_needs_tick(void)
{
    if (g_gm.cur == 2 && !g_gm.sn_over) return 1;
    if (g_gm.cur == 3 && g_gm.fl_state == 1) return 1;
    if (g_gm.cur == 5 && !g_gm.tt_over) return 1;
    if (g_gm.cur == 6 && g_gm.bz_flying && !g_gm.bz_over) return 1;
    return 0;
}

static const char *games_title(void)
{
    switch (g_gm.cur) {
    case 1: return "2048";
    case 2: return "贪吃蛇";
    case 3: return "点击飞跃";
    case 4: return "经典扫雷";
    case 5: return "俄罗斯方块";
    case 6: return "弹珠消块";
    default: return "小游戏";
    }
}

static void games_open(int id, uint32_t now_ms)
{
    gm_load_best();
    g_gm.rng ^= (now_ms * 2654435761u) + 17u;
    g_gm.cur = id;
    if (id == 1) gm_2048_reset();
    else if (id == 2) gm_snake_reset(now_ms);
    else if (id == 3) gm_flappy_reset(now_ms);
    else if (id == 4) gm_mines_reset();
    else if (id == 5) gm_tt_reset(now_ms);
    else if (id == 6) gm_bz_reset(now_ms);
}

static void games_reset_cur(uint32_t now_ms)
{
    if (g_gm.cur > 0) games_open(g_gm.cur, now_ms);
}

static int games_back(void)
{
    if (g_gm.cur != 0) { g_gm.cur = 0; return 1; }
    return 0;
}

static void games_swipe(int dir) /* 0=U, 1=R, 2=D, 3=L */
{
    if (g_gm.cur == 1) gm_2048_move(dir);
    else if (g_gm.cur == 2) gm_snake_turn(dir);
    else if (g_gm.cur == 5) {
        if (dir == 3) gm_tt_act(0, g_gm.tt_last_ms);
        else if (dir == 1) gm_tt_act(1, g_gm.tt_last_ms);
        else if (dir == 0) gm_tt_act(2, g_gm.tt_last_ms);
        else if (dir == 2) gm_tt_act(4, g_gm.tt_last_ms);
    }
}

static int games_handle_action(int act, int param, uint32_t now_ms)
{
    if (act == GACT_OPEN)   { games_open(param, now_ms); return 1; }
    if (act == GACT_DIR)    { games_swipe(param); return 1; }
    if (act == GACT_FLAP)   { gm_flappy_flap(now_ms); return 1; }
    if (act == GACT_MINE)   { gm_mines_tap(param); return 1; }
    if (act == GACT_MMODE)  { g_gm.ms_flag_mode = !g_gm.ms_flag_mode; return 1; }
    if (act == GACT_TETRIS) { gm_tt_act(param, now_ms); return 1; }
    if (act == GACT_BALLZ)  { gm_bz_act(param, now_ms); return 1; }
    if (act == GACT_RESET)  { games_reset_cur(now_ms); return 1; }
    return 0;
}

static int games_tick(uint32_t now_ms)
{
    if (g_gm.cur == 2) return gm_snake_step(now_ms);
    if (g_gm.cur == 3) return gm_flappy_step(now_ms);
    if (g_gm.cur == 5) return gm_tt_step(now_ms);
    if (g_gm.cur == 6) return gm_bz_step(now_ms);
    return 0;
}

/* ==================== RENDERING (320x480 Liquid Glass) ==================== */
static void gm_draw_hub_icon(gfx_ctx_t *g, int idx, int x, int y, gfx_col_t col)
{
    gfx_round_rect(g, x, y, 40, 40, 12, col, 48, col, 120);
    gm_top_spec(g, x, y, 40, 12, 80);
    if (idx == 0) { /* 2048: 2x2 mini glowing tiles */
        gfx_round_rect(g, x + 7,  y + 7,  12, 12, 3, RGB(56, 189, 248), 220, RGB(255,255,255), 50);
        gfx_round_rect(g, x + 21, y + 7,  12, 12, 3, RGB(249, 115, 22), 230, RGB(255,255,255), 50);
        gfx_round_rect(g, x + 7,  y + 21, 12, 12, 3, RGB(167, 139, 250), 225, RGB(255,255,255), 50);
        gfx_round_rect(g, x + 21, y + 21, 12, 12, 3, RGB(250, 204, 21), 235, RGB(255,255,255), 60);
    } else if (idx == 1) { /* Snake */
        gfx_line_aa(g, (float)(x+9),  (float)(y+29), (float)(x+23), (float)(y+29), 4.6f, RGB(16, 185, 129), 240);
        gfx_line_aa(g, (float)(x+23), (float)(y+29), (float)(x+23), (float)(y+13), 4.6f, RGB(52, 211, 153), 245);
        gfx_line_aa(g, (float)(x+23), (float)(y+13), (float)(x+31), (float)(y+13), 4.8f, RGB(56, 189, 248), 255);
        gfx_disc(g, (float)(x+11), (float)(y+14), 3.6f, RGB(251, 113, 133), 255);
    } else if (idx == 2) { /* Flappy */
        gfx_disc(g, (float)(x+19), (float)(y+20), 8.5f, RGB(56, 189, 248), 245);
        gfx_disc(g, (float)(x+22), (float)(y+17), 2.5f, RGB(255, 255, 255), 255);
        gfx_disc(g, (float)(x+23), (float)(y+17), 1.2f, RGB(8, 12, 22), 255);
        gfx_line_aa(g, (float)(x+27), (float)(y+20), (float)(x+33), (float)(y+21), 3.0f, RGB(251, 191, 36), 255);
    } else if (idx == 3) { /* Mines */
        gm_draw_mine_icon(g, (float)(x + 20), (float)(y + 20), 7.5f, RGB(196, 181, 253));
    } else if (idx == 4) { /* Tetris T-piece */
        gfx_round_rect(g, x + 7,  y + 20, 8, 8, 2, RGB(34, 211, 238), 235, RGB(255,255,255), 55);
        gfx_round_rect(g, x + 16, y + 20, 8, 8, 2, RGB(34, 211, 238), 235, RGB(255,255,255), 55);
        gfx_round_rect(g, x + 25, y + 20, 8, 8, 2, RGB(34, 211, 238), 235, RGB(255,255,255), 55);
        gfx_round_rect(g, x + 16, y + 11, 8, 8, 2, RGB(167, 139, 250), 245, RGB(255,255,255), 65);
    } else { /* Ballz: brick + aiming ball */
        gfx_round_rect(g, x + 7, y + 8, 26, 11, 4, RGB(251, 113, 133), 220, RGB(255,255,255), 55);
        gfx_disc(g, (float)(x+25), (float)(y+30), 4.0f, RGB(56, 189, 248), 255);
        gfx_disc(g, (float)(x+17), (float)(y+25), 2.4f, RGB(56, 189, 248), 160);
    }
}

static int games_draw(gfx_ctx_t *g, uint32_t now_ms, const gfx_theme_t *th)
{
    (void)now_ms;
    gm_load_best();
    char buf[64], buf2[32];

    /* 0. 2x3 Liquid Glass Arcade Hub (all 6 games fit on one 320x480 screen) */
    if (g_gm.cur == 0) {
        const char *names[6] = { "2048", "贪吃蛇", "点击飞跃", "经典扫雷", "俄罗斯方块", "弹珠消块" };
        gfx_col_t cols[6]    = {
            RGB(249, 115, 22), RGB(16, 185, 129), RGB(56, 189, 248),
            RGB(167, 139, 250), RGB(34, 211, 238), RGB(251, 113, 133)
        };
        int bests[6] = {
            g_gm.best_2048, g_gm.best_snake, g_gm.best_flappy,
            -1, g_gm.best_tetris, g_gm.best_ballz
        };
        for (int i = 0; i < 6; i++) {
            int col = i % 2, row = i / 2;
            int x = 10 + col * 154, y = 74 + row * 126;
            gfx_glass_card(g, x, y, 146, 118, 18, 0);
            gm_top_spec(g, x, y, 146, 18, 82);
            gm_draw_hub_icon(g, i, x + 12, y + 14, cols[i]);
            gfx_text_vcenter(g, FONT_UI, 15, x + 12, y + 72, names[i], th->txt_main, 255, ALIGN_LEFT);
            if (bests[i] >= 0) {
                snprintf(buf, sizeof(buf), "最高 %d", bests[i]);
                gfx_text_vcenter(g, FONT_UI, 11, x + 12, y + 97, buf, cols[i], 235, ALIGN_LEFT);
            } else {
                gfx_text_vcenter(g, FONT_NUM, 11, x + 12, y + 97, "8x9 · 10", cols[i], 235, ALIGN_LEFT);
            }
            gfx_hit_add(g, x, y, 146, 118, GACT_OPEN, i + 1);
        }
        return 464;
    }

    /* 1. 2048 */
    if (g_gm.cur == 1) {
        snprintf(buf, sizeof(buf), "%d", g_gm.s2);
        snprintf(buf2, sizeof(buf2), "%d", g_gm.best_2048);
        gm_hud_box(g, 10, 68, 146, 42, "得分", buf, th->txt_main, th);
        gm_hud_box(g, 164, 68, 146, 42, "最高", buf2, RGB(251, 191, 36), th);

        gfx_glass_card(g, 10, 118, 300, 300, 18, 0);
        gm_top_spec(g, 10, 118, 300, 18, 85);
        for (int r = 0; r < 4; r++) {
            for (int c = 0; c < 4; c++) {
                int v = g_gm.g2[r][c];
                int tx = 20 + c * 71, ty = 128 + r * 71;
                if (v == 0) {
                    gfx_round_rect(g, tx, ty, 65, 65, 12, RGB(255, 255, 255), 14, RGB(255, 255, 255), 22);
                } else {
                    gfx_col_t tc = gm_2048_col(v);
                    int alpha = (v >= 128) ? 215 : 175;
                    gfx_round_rect(g, tx, ty, 65, 65, 12, tc, alpha,
                                   v >= 128 ? RGB(255, 255, 255) : tc, v >= 128 ? 110 : 80);
                    gm_top_spec(g, tx, ty, 65, 12, 95);
                    snprintf(buf, sizeof(buf), "%d", v);
                    int fs = (v >= 1000) ? 16 : ((v >= 100) ? 19 : 22);
                    gfx_col_t fg = (v >= 2048) ? RGB(15, 23, 42) : RGB(255, 255, 255);
                    gfx_text_vcenter(g, FONT_NUM, fs, tx + 32, ty + 33, buf, fg, 255, ALIGN_CENTER);
                }
            }
        }
        const int dm[4] = { 3, 0, 2, 1 };
        for (int i = 0; i < 4; i++) {
            int bx = 10 + i * 76;
            gfx_glass_card(g, bx, 426, 70, 42, 14, 0);
            gm_top_spec(g, bx, 426, 70, 14, 65);
            gm_draw_arrow(g, (float)(bx + 35), 447.0f, dm[i], 5.5f, th->txt_main, 245);
            gfx_hit_add(g, bx, 426, 70, 42, GACT_DIR, dm[i]);
        }
        if (g_gm.over2)
            gm_draw_overlay(g, 224, "游戏结束", RGB(248, 113, 113), "重开", GACT_RESET, th);
        return 472;
    }

    /* 2. Snake */
    if (g_gm.cur == 2) {
        snprintf(buf, sizeof(buf), "%d", g_gm.sn_score);
        snprintf(buf2, sizeof(buf2), "%d", g_gm.best_snake);
        gm_hud_box(g, 10, 68, 146, 42, "得分", buf, th->txt_main, th);
        gm_hud_box(g, 164, 68, 146, 42, "最高", buf2, RGB(52, 211, 153), th);

        gfx_glass_card(g, 16, 116, 288, 246, 18, 0);
        gm_top_spec(g, 16, 116, 288, 18, 82);
        int ox = 25, oy = 122;
        /* Subtle dot-matrix grid */
        for (int gx = 0; gx < 15; gx++)
            for (int gy = 0; gy < 13; gy++)
                gfx_fill_rect(g, ox + gx * 18 + 8, oy + gy * 18 + 8, 2, 2, RGB(255, 255, 255), 18);

        /* Glowing coral energy food */
        float fx = (float)(ox + g_gm.sn_fx * 18 + 9);
        float fy = (float)(oy + g_gm.sn_fy * 18 + 9);
        gfx_disc(g, fx, fy, 10.0f, RGB(251, 113, 133), 55);
        gfx_disc(g, fx, fy, 6.2f, RGB(251, 113, 133), 255);
        gfx_disc(g, fx - 2.0f, fy - 2.0f, 1.8f, RGB(255, 255, 255), 210);

        /* Gradient cyan->emerald rounded snake with eyes */
        for (int i = g_gm.sn_len - 1; i >= 0; i--) {
            int pad = (i == 0) ? 1 : ((i > g_gm.sn_len - 3) ? 3 : 2);
            int sz = 18 - pad * 2;
            int sx = ox + g_gm.sn_x[i] * 18 + pad;
            int sy = oy + g_gm.sn_y[i] * 18 + pad;
            int t = (g_gm.sn_len > 1) ? (i * 255 / (g_gm.sn_len - 1)) : 0;
            int cr = (56 * (255 - t) + 16 * t) / 255;
            int cg = (189 * (255 - t) + 185 * t) / 255;
            int cb = (248 * (255 - t) + 129 * t) / 255;
            gfx_round_rect(g, sx, sy, sz, sz, i == 0 ? 6 : 5,
                           RGB(cr, cg, cb), i == 0 ? 250 : 215,
                           RGB(255, 255, 255), i == 0 ? 120 : 28);
            if (i == 0) {
                float ex1 = (float)sx + 5.0f, ey1 = (float)sy + 5.0f;
                float ex2 = (float)sx + 11.0f, ey2 = (float)sy + 5.0f;
                if (g_gm.sn_dir == 1)      { ex1 = (float)sx + 11.0f; ey1 = (float)sy + 5.0f; ex2 = (float)sx + 11.0f; ey2 = (float)sy + 11.0f; }
                else if (g_gm.sn_dir == 3) { ex1 = (float)sx + 5.0f;  ey1 = (float)sy + 5.0f; ex2 = (float)sx + 5.0f;  ey2 = (float)sy + 11.0f; }
                else if (g_gm.sn_dir == 2) { ex1 = (float)sx + 5.0f;  ey1 = (float)sy + 11.0f; ex2 = (float)sx + 11.0f; ey2 = (float)sy + 11.0f; }
                gfx_disc(g, ex1, ey1, 1.6f, RGB(8, 12, 22), 240);
                gfx_disc(g, ex2, ey2, 1.6f, RGB(8, 12, 22), 240);
            }
        }

        /* Ergonomic glass D-pad highlighting current direction */
        static const int dp[4][3] = { {124, 370, 0}, {42, 420, 3}, {124, 420, 2}, {206, 420, 1} };
        for (int i = 0; i < 4; i++) {
            int on = (dp[i][2] == g_gm.sn_ndir);
            gfx_glass_card(g, dp[i][0], dp[i][1], 72, 44, 14, on);
            gm_top_spec(g, dp[i][0], dp[i][1], 72, 14, on ? 105 : 65);
            gm_draw_arrow(g, (float)(dp[i][0] + 36), (float)(dp[i][1] + 22), dp[i][2], 6.0f,
                          on ? RGB(56, 189, 248) : th->txt_main, 250);
            gfx_hit_add(g, dp[i][0], dp[i][1], 72, 44, GACT_DIR, dp[i][2]);
        }
        if (g_gm.sn_over)
            gm_draw_overlay(g, 196, "游戏结束", RGB(248, 113, 113), "重开", GACT_RESET, th);
        return 472;
    }

    /* 3. Flappy */
    if (g_gm.cur == 3) {
        gfx_glass_card(g, 10, 68, 300, 396, 20, 0);
        gm_top_spec(g, 10, 68, 300, 20, 88);

        /* Subtle twilight starlight dots */
        static const int stars[8][2] = { {46,112},{118,94},{246,122},{278,178},{64,196},{178,148},{232,308},{42,342} };
        for (int i = 0; i < 8; i++)
            gfx_disc(g, (float)stars[i][0], (float)stars[i][1], 1.4f, RGB(255, 255, 255), 72);

        /* Translucent glass pipes with flanged end caps & vertical highlight */
        for (int i = 0; i < 3; i++) {
            int px = (int)g_gm.fl_px[i];
            if (px > 304 || px + 42 < 16) continue;
            int lx = px < 16 ? 16 : px;
            int rx = (px + 42) > 304 ? 304 : (px + 42);
            int pw = rx - lx;
            if (pw <= 4) continue;
            int top_h = (g_gm.fl_gap[i] - 50) - 72;
            int bot_y = g_gm.fl_gap[i] + 50;
            int bot_h = 436 - bot_y;
            if (top_h > 0) {
                gfx_round_rect(g, lx, 72, pw, top_h, 6, RGB(16, 185, 129), 155, RGB(110, 231, 183), 120);
                if (lx + 6 < rx - 2 && top_h > 10)
                    gfx_fill_rect(g, lx + 5, 74, 3, top_h - 6, RGB(255, 255, 255), 55);
                if (top_h >= 14) {
                    int cx = (lx - 3 < 14) ? 14 : (lx - 3);
                    int cw = (rx + 3 > 306 ? 306 : rx + 3) - cx;
                    gfx_round_rect(g, cx, 72 + top_h - 14, cw, 14, 5, RGB(52, 211, 153), 185, RGB(255, 255, 255), 110);
                }
            }
            if (bot_h > 0) {
                gfx_round_rect(g, lx, bot_y, pw, bot_h, 6, RGB(16, 185, 129), 155, RGB(110, 231, 183), 120);
                if (lx + 6 < rx - 2 && bot_h > 10)
                    gfx_fill_rect(g, lx + 5, bot_y + 4, 3, bot_h - 6, RGB(255, 255, 255), 55);
                if (bot_h >= 14) {
                    int cx = (lx - 3 < 14) ? 14 : (lx - 3);
                    int cw = (rx + 3 > 306 ? 306 : rx + 3) - cx;
                    gfx_round_rect(g, cx, bot_y, cw, 14, 5, RGB(52, 211, 153), 185, RGB(255, 255, 255), 110);
                }
            }
        }

        /* Fading cyan light trail behind bird */
        for (int i = 4; i >= 0; i--) {
            float tx = 84.0f - (float)(i * 9);
            float rad = 6.5f - (float)i * 1.1f;
            if (rad > 1.0f)
                gfx_disc(g, tx, g_gm.fl_tr_y[i], rad, RGB(56, 189, 248), 75 - i * 13);
        }

        /* Layered cyber-bird (glow + body + wing + beak + eye) */
        gfx_disc(g, 92.0f, g_gm.fl_y, 18.0f, RGB(56, 189, 248), 48);
        gfx_disc(g, 92.0f, g_gm.fl_y, 11.5f, RGB(56, 189, 248), 255);
        gfx_disc(g, 88.0f, g_gm.fl_y + 2.0f, 5.2f, RGB(224, 242, 254), 220);
        gfx_line_aa(g, 102.0f, g_gm.fl_y - 1.5f, 110.0f, g_gm.fl_y + 1.0f, 3.2f, RGB(251, 191, 36), 255);
        gfx_disc(g, 96.5f, g_gm.fl_y - 3.2f, 3.0f, RGB(255, 255, 255), 255);
        gfx_disc(g, 97.6f, g_gm.fl_y - 3.2f, 1.4f, RGB(8, 12, 22), 255);

        /* Floating score & best pill */
        snprintf(buf, sizeof(buf), "%d", g_gm.fl_score);
        gfx_text_vcenter(g, FONT_NUM, 32, 160, 104, buf, RGB(255, 255, 255), 245, ALIGN_CENTER);
        gfx_glass_card(g, 114, 126, 92, 22, 11, 0);
        snprintf(buf, sizeof(buf), "最高 %d", g_gm.best_flappy);
        gfx_text_vcenter(g, FONT_UI, 11, 160, 137, buf, RGB(56, 189, 248), 245, ALIGN_CENTER);

        /* Ground horizon bar */
        gfx_line_aa(g, 14.0f, 436.0f, 306.0f, 436.0f, 1.2f, RGB(56, 189, 248), 120);
        if (g_gm.fl_state == 0)
            gfx_text_vcenter(g, FONT_UI, 13, 160, 450, "点击开始", th->txt_sub, 235, ALIGN_CENTER);
        else if (g_gm.fl_state == 2)
            gm_draw_overlay(g, 218, "游戏结束", RGB(248, 113, 113), "点击开始", GACT_FLAP, th);
        gfx_hit_add(g, 10, 68, 300, 396, GACT_FLAP, 0);
        return 472;
    }

    /* 4. Minesweeper (8x9, 10 mines) */
    if (g_gm.cur == 4) {
        int flags = 0;
        for (int r = 0; r < 9; r++)
            for (int c = 0; c < 8; c++)
                if (g_gm.ms_flag[r][c]) flags++;
        snprintf(buf, sizeof(buf), "%d", 10 - flags);
        gm_hud_box(g, 10, 68, 146, 40, "剩余", buf, RGB(251, 113, 133), th);
        gm_hud_box(g, 164, 68, 146, 40, "标旗", g_gm.ms_flag_mode ? "ON" : "OFF",
                   g_gm.ms_flag_mode ? RGB(251, 191, 36) : RGB(56, 189, 248), th);

        gfx_glass_card(g, 10, 114, 300, 306, 18, 0);
        gm_top_spec(g, 10, 114, 300, 18, 82);
        const gfx_col_t num_cols[9] = {
            RGB(255,255,255), RGB(56,189,248), RGB(52,211,153), RGB(251,113,133),
            RGB(167,139,250), RGB(251,191,36), RGB(45,212,191), RGB(244,114,182), RGB(203,213,225)
        };
        for (int r = 0; r < 9; r++) {
            for (int c = 0; c < 8; c++) {
                int cx = 18 + c * 36, cy = 122 + r * 32;
                int rev = g_gm.ms_rev[r][c] || (g_gm.ms_over && g_gm.ms_mine[r][c]);
                if (rev) {
                    if (g_gm.ms_mine[r][c]) {
                        gfx_round_rect(g, cx, cy, 32, 28, 7, RGB(220, 38, 38), 195, RGB(251, 113, 133), 130);
                        gm_draw_mine_icon(g, (float)(cx + 16), (float)(cy + 14), 6.2f, RGB(255, 255, 255));
                    } else {
                        gfx_round_rect(g, cx, cy, 32, 28, 7, RGB(8, 12, 22), 145, RGB(255, 255, 255), 18);
                        int a = g_gm.ms_adj[r][c];
                        if (a > 0) {
                            snprintf(buf, sizeof(buf), "%d", a);
                            gfx_text_vcenter(g, FONT_NUM, 14, cx + 16, cy + 14, buf, num_cols[a], 255, ALIGN_CENTER);
                        }
                    }
                } else {
                    int fl = g_gm.ms_flag[r][c];
                    gfx_round_rect(g, cx, cy, 32, 28, 7,
                                   fl ? RGB(245, 158, 11) : RGB(255, 255, 255), fl ? 62 : 34,
                                   fl ? RGB(251, 191, 36) : RGB(255, 255, 255), fl ? 115 : 52);
                    gm_top_spec(g, cx, cy, 32, 7, 70);
                    if (fl) gm_draw_flag_icon(g, (float)(cx + 16), (float)(cy + 14));
                }
                gfx_hit_add(g, cx, cy, 32, 28, GACT_MINE, r * 8 + c);
            }
        }

        /* Bottom ergonomic segmented Dig / Flag Liquid Glass pill */
        gfx_glass_card(g, 10, 426, 300, 40, 20, 0);
        int ax = g_gm.ms_flag_mode ? 162 : 14;
        gfx_round_rect(g, ax, 430, 144, 32, 16,
                       g_gm.ms_flag_mode ? RGB(245, 158, 11) : RGB(2, 132, 199), 185,
                       RGB(255, 255, 255), 95);
        gm_top_spec(g, ax, 430, 144, 16, 95);
        gfx_text_vcenter(g, FONT_UI, 13, 86,  446, "挖开", !g_gm.ms_flag_mode ? RGB(255,255,255) : th->txt_muted, 255, ALIGN_CENTER);
        gfx_text_vcenter(g, FONT_UI, 13, 234, 446, "标旗",  g_gm.ms_flag_mode ? RGB(255,255,255) : th->txt_muted, 255, ALIGN_CENTER);
        gfx_hit_add(g, 10, 426, 300, 40, GACT_MMODE, 0);

        if (g_gm.ms_over || g_gm.ms_win)
            gm_draw_overlay(g, 224, g_gm.ms_win ? "胜利!" : "游戏结束",
                            g_gm.ms_win ? RGB(52, 211, 153) : RGB(248, 113, 113),
                            "重开", GACT_RESET, th);
        return 472;
    }

    /* 5. Tetris (10x18 @ 19px = 190x342) */
    if (g_gm.cur == 5) {
        gfx_glass_card(g, 10, 70, 198, 350, 16, 0);
        gm_top_spec(g, 10, 70, 198, 16, 85);
        int bx = 14, by = 74;

        /* Subtle grid dots */
        for (int r = 0; r < 18; r++)
            for (int c = 0; c < 10; c++)
                gfx_fill_rect(g, bx + c * 19 + 9, by + r * 19 + 9, 1, 1, RGB(255, 255, 255), 22);

        /* Locked blocks */
        for (int r = 0; r < 18; r++) {
            for (int c = 0; c < 10; c++) {
                int v = g_gm.tt_board[r][c];
                if (!v) continue;
                gfx_col_t col = gm_tt_col(v);
                int tx = bx + c * 19 + 1, ty = by + r * 19 + 1;
                gfx_round_rect(g, tx, ty, 17, 17, 4, col, 200, RGB(255, 255, 255), 70);
                gfx_line_aa(g, (float)(tx + 3), (float)(ty + 2), (float)(tx + 14), (float)(ty + 2), 1.0f, RGB(255,255,255), 95);
            }
        }

        /* Ghost piece & active piece */
        if (!g_gm.tt_over) {
            int gy = g_gm.tt_y;
            while (gm_tt_fits(g_gm.tt_type, g_gm.tt_rot, g_gm.tt_x, gy + 1)) gy++;
            gfx_col_t col = gm_tt_col(g_gm.tt_type + 1);
            for (int r = 0; r < 4; r++) {
                for (int c = 0; c < 4; c++) {
                    if (!gm_tt_cell(g_gm.tt_type, g_gm.tt_rot, r, c)) continue;
                    int gc = g_gm.tt_x + c, gr = gy + r;
                    if (gr >= 0 && gr < 18 && gc >= 0 && gc < 10)
                        gfx_round_rect(g, bx + gc * 19 + 1, by + gr * 19 + 1, 17, 17, 4, col, 32, col, 110);
                }
            }
            for (int r = 0; r < 4; r++) {
                for (int c = 0; c < 4; c++) {
                    if (!gm_tt_cell(g_gm.tt_type, g_gm.tt_rot, r, c)) continue;
                    int ac = g_gm.tt_x + c, ar = g_gm.tt_y + r;
                    if (ar >= 0 && ar < 18 && ac >= 0 && ac < 10) {
                        int tx = bx + ac * 19 + 1, ty = by + ar * 19 + 1;
                        gfx_round_rect(g, tx, ty, 17, 17, 4, col, 235, RGB(255, 255, 255), 115);
                        gfx_line_aa(g, (float)(tx + 3), (float)(ty + 2), (float)(tx + 14), (float)(ty + 2), 1.0f, RGB(255,255,255), 130);
                    }
                }
            }
        }

        /* Right HUD column (x=214, w=96) */
        gfx_glass_card(g, 214, 70, 96, 86, 14, 0);
        gm_top_spec(g, 214, 70, 96, 14, 75);
        gfx_text_vcenter(g, FONT_UI, 10, 262, 82, "下一个", th->txt_muted, 225, ALIGN_CENTER);
        gfx_col_t ncol = gm_tt_col(g_gm.tt_next + 1);
        for (int r = 0; r < 4; r++) {
            for (int c = 0; c < 4; c++) {
                if (!gm_tt_cell(g_gm.tt_next, 0, r, c)) continue;
                gfx_round_rect(g, 236 + c * 13, 98 + r * 13, 11, 11, 3, ncol, 225, RGB(255,255,255), 75);
            }
        }
        snprintf(buf, sizeof(buf), "%d", g_gm.tt_score);
        gm_hud_box(g, 214, 164, 96, 54, "得分", buf, th->txt_main, th);
        snprintf(buf, sizeof(buf), "%d", g_gm.best_tetris);
        gm_hud_box(g, 214, 226, 96, 54, "最高", buf, RGB(251, 191, 36), th);
        snprintf(buf, sizeof(buf), "%d", g_gm.tt_lines);
        gm_hud_box(g, 214, 288, 96, 54, "消行", buf, RGB(52, 211, 153), th);

        /* Sky-blue tinted Hard Drop button */
        gfx_round_rect(g, 214, 350, 96, 70, 14, RGB(2, 132, 199), 155, RGB(56, 189, 248), 160);
        gm_top_spec(g, 214, 350, 96, 14, 100);
        gm_draw_arrow(g, 262.0f, 374.0f, 2, 5.5f, RGB(255, 255, 255), 255);
        gfx_text_vcenter(g, FONT_UI, 12, 262, 400, "速降", RGB(255, 255, 255), 255, ALIGN_CENTER);
        gfx_hit_add(g, 214, 350, 96, 70, GACT_TETRIS, 4);

        /* Bottom 4 control buttons: Left, Rotate, SoftDrop, Right */
        static const int tt_ops[4] = { 0, 2, 3, 1 };
        for (int i = 0; i < 4; i++) {
            int cx = 10 + i * 76;
            gfx_glass_card(g, cx, 426, 70, 42, 14, i == 1);
            gm_top_spec(g, cx, 426, 70, 14, 70);
            if (i == 0)      gm_draw_arrow(g, (float)(cx + 35), 447.0f, 3, 5.8f, th->txt_main, 250);
            else if (i == 1) gm_draw_rotate(g, (float)(cx + 35), 447.0f, RGB(56, 189, 248), 255);
            else if (i == 2) gm_draw_arrow(g, (float)(cx + 35), 447.0f, 2, 5.8f, th->txt_main, 250);
            else             gm_draw_arrow(g, (float)(cx + 35), 447.0f, 1, 5.8f, th->txt_main, 250);
            gfx_hit_add(g, cx, 426, 70, 42, GACT_TETRIS, tt_ops[i]);
        }
        if (g_gm.tt_over)
            gm_draw_overlay(g, 210, "游戏结束", RGB(248, 113, 113), "重开", GACT_RESET, th);
        return 472;
    }

    /* 6. Ballz (Brick Breaker) */
    snprintf(buf, sizeof(buf), "%d", g_gm.bz_round);
    snprintf(buf2, sizeof(buf2), "%d", g_gm.best_ballz);
    gm_hud_box(g, 10, 68, 96, 42, "得分", buf, th->txt_main, th);
    gm_hud_box(g, 112, 68, 96, 42, "球数", (snprintf(buf, sizeof(buf), "x%d", g_gm.bz_ball_cnt), buf), RGB(56, 189, 248), th);
    gm_hud_box(g, 214, 68, 96, 42, "最高", buf2, RGB(251, 191, 36), th);

    /* Playfield glass container */
    gfx_glass_card(g, 12, 116, 296, 296, 18, 0);
    gm_top_spec(g, 12, 116, 296, 18, 85);

    /* Danger line near bottom */
    gfx_line_aa(g, 18.0f, 382.0f, 302.0f, 382.0f, 1.0f, RGB(251, 113, 133), 65);

    /* Draw bricks & +1 bonus orbs */
    for (int r = 0; r < BZ_ROWS; r++) {
        for (int c = 0; c < BZ_COLS; c++) {
            int v = g_gm.bz_grid[r][c];
            if (v == 0) continue;
            int bx0 = 16 + c * 48 + 3;
            int by0 = 124 + r * 36 + 3;
            if (v == -1) {
                float ox = (float)(bx0 + 21), oy = (float)(by0 + 15);
                gfx_ring_arc(g, ox, oy, 9.5f, 1.8f, 0.0f, 360.0f, RGB(52, 211, 153), 180);
                gfx_disc(g, ox, oy, 4.5f, RGB(52, 211, 153), 255);
            } else {
                gfx_col_t col = gm_bz_brick_col(v);
                gfx_round_rect(g, bx0, by0, 42, 30, 8, col, 175, RGB(255, 255, 255), 85);
                gm_top_spec(g, bx0, by0, 42, 8, 95);
                snprintf(buf, sizeof(buf), "%d", v);
                gfx_text_vcenter(g, FONT_NUM, 13, bx0 + 21, by0 + 15, buf, RGB(255, 255, 255), 255, ALIGN_CENTER);
            }
        }
    }

    /* Aiming dotted trajectory line & launcher orb */
    if (!g_gm.bz_flying && !g_gm.bz_over) {
        float rad = g_gm.bz_aim_deg * 0.01745329f;
        float dx = sinf(rad), dy = -cosf(rad);
        for (int k = 1; k <= 10; k++) {
            float px = g_gm.bz_launch_x + dx * (float)(k * 16);
            float py = 398.0f + dy * (float)(k * 16);
            if (px < 20.0f || px > 300.0f || py < 126.0f) break;
            gfx_disc(g, px, py, 2.4f, RGB(56, 189, 248), 210 - k * 14);
        }
        gfx_disc(g, g_gm.bz_launch_x, 398.0f, 9.5f, RGB(56, 189, 248), 65);
        gfx_disc(g, g_gm.bz_launch_x, 398.0f, 5.5f, RGB(224, 242, 254), 255);
        /* 9 invisible tap-to-aim-and-fire columns across playfield */
        for (int c = 0; c < 9; c++)
            gfx_hit_add(g, 16 + c * 32, 120, 32, 286, GACT_BALLZ, c);
    } else if (g_gm.bz_flying) {
        for (int i = 0; i < BZ_MAX_BALLS; i++) {
            bz_ball_t *b = &g_gm.bz_balls[i];
            if (!b->active || b->delay > 0) continue;
            gfx_disc(g, b->x, b->y, 6.2f, RGB(56, 189, 248), 85);
            gfx_disc(g, b->x, b->y, 4.2f, RGB(224, 242, 254), 255);
        }
        gfx_hit_add(g, 12, 116, 296, 296, GACT_BALLZ, 23);
    }

    /* Bottom fine-aim / Fire / Fast-forward bar */
    gfx_glass_card(g, 12, 422, 76, 44, 14, 0);
    gm_top_spec(g, 12, 422, 76, 14, 68);
    gm_draw_arrow(g, 50.0f, 444.0f, 3, 5.8f, th->txt_main, 245);
    gfx_hit_add(g, 12, 422, 76, 44, GACT_BALLZ, 20);

    gfx_round_rect(g, 96, 422, 128, 44, 16,
                   g_gm.bz_flying ? RGB(245, 158, 11) : RGB(2, 132, 199), 175,
                   RGB(255, 255, 255), 95);
    gm_top_spec(g, 96, 422, 128, 16, 100);
    gfx_text_vcenter(g, FONT_UI, 14, 160, 444, g_gm.bz_flying ? "加速" : "发射",
                     RGB(255, 255, 255), 255, ALIGN_CENTER);
    gfx_hit_add(g, 96, 422, 128, 44, GACT_BALLZ, g_gm.bz_flying ? 23 : 21);

    gfx_glass_card(g, 232, 422, 76, 44, 14, 0);
    gm_top_spec(g, 232, 422, 76, 14, 68);
    gm_draw_arrow(g, 270.0f, 444.0f, 1, 5.8f, th->txt_main, 245);
    gfx_hit_add(g, 232, 422, 76, 44, GACT_BALLZ, 22);

    if (g_gm.bz_over)
        gm_draw_overlay(g, 218, "游戏结束", RGB(248, 113, 113), "重开", GACT_RESET, th);
    return 472;
}

#endif /* U60_GAMES_H */
