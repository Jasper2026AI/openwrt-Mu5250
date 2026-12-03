/*
 * u60_games.h - 4-in-1 Native C Touch Arcade for ZTE U60 Pro (320x480 OLED)
 * Games: 1) 2048  2) Snake  3) Flappy Bird  4) Minesweeper
 * Zero external deps; uses gfx.h frosted-glass primitives & persistent best scores.
 */
#ifndef U60_GAMES_H
#define U60_GAMES_H

#include "gfx.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GAMES_BEST_PATH "/etc/u60-games-best"

/* Action IDs passed into games_draw() from ui_main.c */
enum {
    GACT_OPEN  = 9001,
    GACT_DIR   = 9002,
    GACT_FLAP  = 9003,
    GACT_MINE  = 9004,
    GACT_MMODE = 9005,
    GACT_RESET = 9006,
};

typedef struct {
    int cur; /* 0=Hub, 1=2048, 2=Snake, 3=Flappy, 4=Mines */
    int best_2048;
    int best_snake;
    int best_flappy;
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
    int   fl_score, fl_state; /* 0=ready, 1=play, 2=over */
    uint32_t fl_last_ms;

    /* 4. Minesweeper (8x9, 10 mines) */
    unsigned char ms_mine[9][8];
    unsigned char ms_rev[9][8];
    unsigned char ms_flag[9][8];
    unsigned char ms_adj[9][8];
    int ms_init, ms_over, ms_win, ms_flag_mode;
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
        if (fscanf(fp, "%d %d %d", &g_gm.best_2048, &g_gm.best_snake, &g_gm.best_flappy) != 3) {
            /* keep defaults */
        }
        fclose(fp);
    }
}

static void gm_save_best(void)
{
    FILE *fp = fopen(GAMES_BEST_PATH, "w");
    if (fp) {
        fprintf(fp, "%d %d %d\n", g_gm.best_2048, g_gm.best_snake, g_gm.best_flappy);
        fclose(fp);
    }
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
    case 2:    return RGB(51, 65, 85);
    case 4:    return RGB(71, 85, 105);
    case 8:    return RGB(217, 119, 6);
    case 16:   return RGB(234, 88, 12);
    case 32:   return RGB(220, 38, 38);
    case 64:   return RGB(185, 28, 28);
    case 128:  return RGB(202, 138, 4);
    case 256:  return RGB(161, 98, 7);
    case 512:  return RGB(22, 163, 74);
    case 1024: return RGB(37, 99, 235);
    default:   return RGB(147, 51, 234);
    }
}

/* ==================== 2. SNAKE ==================== */
static void gm_snake_food(void)
{
    for (int tries = 0; tries < 80; tries++) {
        int fx = (int)(gm_rand() % 15u);
        int fy = (int)(gm_rand() % 13u);
        int occ = 0;
        for (int i = 0; i < g_gm.sn_len; i++)
            if (g_gm.sn_x[i] == fx && g_gm.sn_y[i] == fy) { occ = 1; break; }
        if (!occ) { g_gm.sn_fx = fx; g_gm.sn_fy = fy; return; }
    }
    g_gm.sn_fx = 0; g_gm.sn_fy = 0;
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
    uint32_t spd = (g_gm.sn_score > 15) ? 130u : 175u;
    if ((uint32_t)(now_ms - g_gm.sn_last_ms) < spd) return 0;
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

/* ==================== 3. FLAPPY ==================== */
static void gm_flappy_reset(uint32_t now_ms)
{
    g_gm.fl_y = 240.0f;
    g_gm.fl_vy = 0.0f;
    g_gm.fl_score = 0;
    g_gm.fl_state = 0;
    g_gm.fl_last_ms = now_ms;
    for (int i = 0; i < 3; i++) {
        g_gm.fl_px[i] = 340.0f + (float)i * 145.0f;
        g_gm.fl_gap[i] = 175 + (int)(gm_rand() % 140u);
        g_gm.fl_pass[i] = 0;
    }
}

static void gm_flappy_flap(uint32_t now_ms)
{
    if (g_gm.fl_state == 2) {
        gm_flappy_reset(now_ms);
        g_gm.fl_state = 1;
        g_gm.fl_vy = -5.6f;
        return;
    }
    g_gm.fl_state = 1;
    g_gm.fl_vy = -5.6f;
    g_gm.fl_last_ms = now_ms;
}

static int gm_flappy_step(uint32_t now_ms)
{
    if (g_gm.fl_state != 1) return 0;
    uint32_t dt = now_ms - g_gm.fl_last_ms;
    if (dt < 28u) return 0;
    if (dt > 80u) dt = 33u;
    g_gm.fl_last_ms = now_ms;
    float sc = (float)dt / 33.0f;
    g_gm.fl_vy += 0.42f * sc;
    if (g_gm.fl_vy > 8.5f) g_gm.fl_vy = 8.5f;
    g_gm.fl_y += g_gm.fl_vy * sc;
    if (g_gm.fl_y < 118.0f) { g_gm.fl_y = 118.0f; g_gm.fl_vy = 0.0f; }
    if (g_gm.fl_y > 432.0f) { g_gm.fl_state = 2; return 1; }
    for (int i = 0; i < 3; i++) {
        g_gm.fl_px[i] -= 2.9f * sc;
        if (g_gm.fl_px[i] < -44.0f) {
            float mx = g_gm.fl_px[0];
            if (g_gm.fl_px[1] > mx) mx = g_gm.fl_px[1];
            if (g_gm.fl_px[2] > mx) mx = g_gm.fl_px[2];
            g_gm.fl_px[i] = mx + 145.0f;
            g_gm.fl_gap[i] = 175 + (int)(gm_rand() % 140u);
            g_gm.fl_pass[i] = 0;
        }
        /* Bird x=92, radius=10; Pipe width=40, gap height=98 */
        if (!g_gm.fl_pass[i] && g_gm.fl_px[i] + 40.0f < 84.0f) {
            g_gm.fl_pass[i] = 1;
            g_gm.fl_score++;
            if (g_gm.fl_score > g_gm.best_flappy) {
                g_gm.best_flappy = g_gm.fl_score;
                gm_save_best();
            }
        }
        if (92.0f + 8.0f > g_gm.fl_px[i] && 92.0f - 8.0f < g_gm.fl_px[i] + 40.0f) {
            if (g_gm.fl_y - 8.0f < (float)(g_gm.fl_gap[i] - 49) ||
                g_gm.fl_y + 8.0f > (float)(g_gm.fl_gap[i] + 49)) {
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
    memset(g_gm.ms_rev,  0, sizeof(g_gm.ms_rev));
    memset(g_gm.ms_flag, 0, sizeof(g_gm.ms_flag));
    memset(g_gm.ms_adj,  0, sizeof(g_gm.ms_adj));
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
    int qx[80], qy[80], head = 0, tail = 0;
    qx[tail] = c; qy[tail] = r; tail++;
    g_gm.ms_rev[r][c] = 1;
    while (head < tail) {
        int cc = qx[head], cr = qy[head]; head++;
        if (g_gm.ms_adj[cr][cc] != 0) continue;
        for (int dr = -1; dr <= 1; dr++) {
            for (int dc = -1; dc <= 1; dc++) {
                int nr = cr + dr, nc = cc + dc;
                if (nr >= 0 && nr < 9 && nc >= 0 && nc < 8 &&
                    !g_gm.ms_rev[nr][nc] && !g_gm.ms_mine[nr][nc] && !g_gm.ms_flag[nr][nc]) {
                    g_gm.ms_rev[nr][nc] = 1;
                    if (tail < 80) { qx[tail] = nc; qy[tail] = nr; tail++; }
                }
            }
        }
    }
}

static void gm_mines_tap(int idx)
{
    if (g_gm.ms_over || g_gm.ms_win) return;
    int r = idx / 8, c = idx % 8;
    if (r < 0 || r >= 9 || c < 0 || c >= 8) return;
    if (g_gm.ms_rev[r][c]) return;
    if (g_gm.ms_flag_mode) {
        g_gm.ms_flag[r][c] = !g_gm.ms_flag[r][c];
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
    for (int rr = 0; rr < 9; rr++)
        for (int cc = 0; cc < 8; cc++)
            if (!g_gm.ms_mine[rr][cc] && !g_gm.ms_rev[rr][cc]) left++;
    if (left == 0) g_gm.ms_win = 1;
}

/* ==================== PUBLIC API ==================== */
static int games_in_game(void) { return g_gm.cur != 0; }

static int games_needs_tick(void)
{
    return (g_gm.cur == 2 && !g_gm.sn_over) || (g_gm.cur == 3 && g_gm.fl_state == 1);
}

static const char *games_title(void)
{
    switch (g_gm.cur) {
    case 1: return "2048";
    case 2: return "贪吃蛇";
    case 3: return "点击飞跃";
    case 4: return "经典扫雷";
    default: return "小游戏";
    }
}

/* Crisp anti-aliased vector chevron arrows (0=Up, 1=Right, 2=Down, 3=Left).
 * Avoids missing Unicode geometric triangle glyphs in ZTEZhengYuan.ttf. */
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

static void games_open(int id, uint32_t now_ms)
{
    gm_load_best();
    g_gm.rng ^= (now_ms * 2654435761u) + 17u;
    g_gm.cur = id;
    if (id == 1) gm_2048_reset();
    else if (id == 2) gm_snake_reset(now_ms);
    else if (id == 3) gm_flappy_reset(now_ms);
    else if (id == 4) gm_mines_reset();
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
}

static int games_handle_action(int act, int param, uint32_t now_ms)
{
    if (act == GACT_OPEN)  { games_open(param, now_ms); return 1; }
    if (act == GACT_DIR)   { games_swipe(param); return 1; }
    if (act == GACT_FLAP)  { gm_flappy_flap(now_ms); return 1; }
    if (act == GACT_MINE)  { gm_mines_tap(param); return 1; }
    if (act == GACT_MMODE) { g_gm.ms_flag_mode = !g_gm.ms_flag_mode; return 1; }
    if (act == GACT_RESET) { games_reset_cur(now_ms); return 1; }
    return 0;
}

static int games_tick(uint32_t now_ms)
{
    if (g_gm.cur == 2) return gm_snake_step(now_ms);
    if (g_gm.cur == 3) return gm_flappy_step(now_ms);
    return 0;
}

static int games_draw(gfx_ctx_t *g, uint32_t now_ms, const gfx_theme_t *th)
{
    (void)now_ms;
    gm_load_best();
    char buf[64];

    if (g_gm.cur == 0) {
        /* 2x2 Arcade Hub */
        const char *names[4] = { "2048", "贪吃蛇", "点击飞跃", "经典扫雷" };
        const char *tags[4]  = { "2048", "SNAKE", "FLAPPY", "MINES" };
        gfx_col_t cols[4]    = { RGB(234, 88, 12), RGB(16, 185, 129), RGB(14, 165, 233), RGB(139, 92, 246) };
        int bests[4]         = { g_gm.best_2048, g_gm.best_snake, g_gm.best_flappy, -1 };
        for (int i = 0; i < 4; i++) {
            int col = i % 2, row = i / 2;
            int x = 10 + col * 154, y = 78 + row * 124;
            gfx_glass_card(g, x, y, 146, 114, 16, 0);
            gfx_round_rect(g, x + 14, y + 16, 56, 26, 8, cols[i], 225, RGB(255, 255, 255), 35);
            gfx_text_vcenter(g, FONT_NUM, 11, x + 42, y + 29, tags[i], RGB(255, 255, 255), 255, ALIGN_CENTER);
            gfx_text_vcenter(g, FONT_UI, 16, x + 14, y + 66, names[i], th->txt_main, 255, ALIGN_LEFT);
            if (bests[i] >= 0) {
                snprintf(buf, sizeof(buf), "最高 %d", bests[i]);
                gfx_text_vcenter(g, FONT_UI, 12, x + 14, y + 92, buf, th->txt_muted, 230, ALIGN_LEFT);
            } else {
                gfx_text_vcenter(g, FONT_UI, 12, x + 14, y + 92, "8x9 · 10", th->txt_muted, 230, ALIGN_LEFT);
            }
            gfx_hit_add(g, x, y, 146, 114, GACT_OPEN, i + 1);
        }
        return 340;
    }

    if (g_gm.cur == 1) {
        /* 2048 */
        gfx_glass_card(g, 10, 72, 146, 36, 12, 0);
        snprintf(buf, sizeof(buf), "得分 %d", g_gm.s2);
        gfx_text_vcenter(g, FONT_UI, 13, 83, 90, buf, th->txt_main, 255, ALIGN_CENTER);
        gfx_glass_card(g, 164, 72, 146, 36, 12, 0);
        snprintf(buf, sizeof(buf), "最高 %d", g_gm.best_2048);
        gfx_text_vcenter(g, FONT_UI, 13, 237, 90, buf, RGB(251, 191, 36), 255, ALIGN_CENTER);

        gfx_glass_card(g, 10, 116, 300, 300, 16, 0);
        for (int r = 0; r < 4; r++) {
            for (int c = 0; c < 4; c++) {
                int v = g_gm.g2[r][c];
                int tx = 20 + c * 71, ty = 126 + r * 71;
                if (v == 0) {
                    gfx_round_rect(g, tx, ty, 65, 65, 10, RGB(255, 255, 255), 18, RGB(255, 255, 255), 22);
                } else {
                    gfx_round_rect(g, tx, ty, 65, 65, 10, gm_2048_col(v), 235, RGB(255, 255, 255), 40);
                    snprintf(buf, sizeof(buf), "%d", v);
                    int fs = (v >= 1000) ? 16 : ((v >= 100) ? 19 : 22);
                    gfx_text_vcenter(g, FONT_NUM, fs, tx + 32, ty + 32, buf, RGB(255, 255, 255), 255, ALIGN_CENTER);
                }
            }
        }
        /* Compact D-pad bar for 1-thumb play (swipe also works anywhere) */
        const int dm[4] = { 3, 0, 2, 1 };
        for (int i = 0; i < 4; i++) {
            int bx = 10 + i * 76;
            gfx_glass_card(g, bx, 424, 70, 42, 12, 0);
            gm_draw_arrow(g, (float)(bx + 35), 445.0f, dm[i], 5.5f, th->txt_main, 245);
            gfx_hit_add(g, bx, 424, 70, 42, GACT_DIR, dm[i]);
        }
        if (g_gm.over2) {
            gfx_round_rect(g, 50, 224, 220, 84, 16, RGB(15, 23, 42), 235, RGB(248, 113, 113), 180);
            gfx_text_vcenter(g, FONT_UI, 18, 160, 254, "游戏结束", RGB(248, 113, 113), 255, ALIGN_CENTER);
            gfx_text_vcenter(g, FONT_UI, 12, 160, 284, "重开", th->txt_sub, 240, ALIGN_CENTER);
            gfx_hit_add(g, 50, 224, 220, 84, GACT_RESET, 0);
        }
        return 472;
    }

    if (g_gm.cur == 2) {
        /* Snake */
        gfx_glass_card(g, 10, 72, 146, 32, 10, 0);
        snprintf(buf, sizeof(buf), "得分 %d", g_gm.sn_score);
        gfx_text_vcenter(g, FONT_UI, 13, 83, 88, buf, th->txt_main, 255, ALIGN_CENTER);
        gfx_glass_card(g, 164, 72, 146, 32, 10, 0);
        snprintf(buf, sizeof(buf), "最高 %d", g_gm.best_snake);
        gfx_text_vcenter(g, FONT_UI, 13, 237, 88, buf, RGB(52, 211, 153), 255, ALIGN_CENTER);

        /* 15x13 board @ 18px = 270x234 centered at x=25, y=112 */
        gfx_glass_card(g, 18, 108, 284, 244, 14, 0);
        int ox = 25, oy = 113;
        gfx_disc(g, (float)(ox + g_gm.sn_fx * 18 + 9), (float)(oy + g_gm.sn_fy * 18 + 9), 6.5f, RGB(248, 113, 113), 255);
        for (int i = g_gm.sn_len - 1; i >= 0; i--) {
            int sx = ox + g_gm.sn_x[i] * 18 + 1;
            int sy = oy + g_gm.sn_y[i] * 18 + 1;
            gfx_col_t c = (i == 0) ? RGB(52, 211, 153) : RGB(16, 185, 129);
            gfx_round_rect(g, sx, sy, 16, 16, 5, c, (i == 0) ? 255 : 210, RGB(255, 255, 255), (i == 0) ? 70 : 20);
        }
        /* D-pad */
        gfx_glass_card(g, 124, 360, 72, 48, 12, 0);
        gm_draw_arrow(g, 160.0f, 384.0f, 0, 6.2f, th->txt_main, 250);
        gfx_hit_add(g, 124, 360, 72, 48, GACT_DIR, 0);

        gfx_glass_card(g, 42, 414, 72, 48, 12, 0);
        gm_draw_arrow(g, 78.0f, 438.0f, 3, 6.2f, th->txt_main, 250);
        gfx_hit_add(g, 42, 414, 72, 48, GACT_DIR, 3);

        gfx_glass_card(g, 124, 414, 72, 48, 12, 0);
        gm_draw_arrow(g, 160.0f, 438.0f, 2, 6.2f, th->txt_main, 250);
        gfx_hit_add(g, 124, 414, 72, 48, GACT_DIR, 2);

        gfx_glass_card(g, 206, 414, 72, 48, 12, 0);
        gm_draw_arrow(g, 242.0f, 438.0f, 1, 6.2f, th->txt_main, 250);
        gfx_hit_add(g, 206, 414, 72, 48, GACT_DIR, 1);

        if (g_gm.sn_over) {
            gfx_round_rect(g, 50, 190, 220, 82, 16, RGB(15, 23, 42), 235, RGB(248, 113, 113), 180);
            gfx_text_vcenter(g, FONT_UI, 18, 160, 218, "游戏结束", RGB(248, 113, 113), 255, ALIGN_CENTER);
            gfx_text_vcenter(g, FONT_UI, 12, 160, 248, "重开", th->txt_sub, 240, ALIGN_CENTER);
            gfx_hit_add(g, 50, 190, 220, 82, GACT_RESET, 0);
        }
        return 472;
    }

    if (g_gm.cur == 3) {
        /* Flappy Bird */
        gfx_glass_card(g, 10, 72, 146, 32, 10, 0);
        snprintf(buf, sizeof(buf), "得分 %d", g_gm.fl_score);
        gfx_text_vcenter(g, FONT_UI, 13, 83, 88, buf, th->txt_main, 255, ALIGN_CENTER);
        gfx_glass_card(g, 164, 72, 146, 32, 10, 0);
        snprintf(buf, sizeof(buf), "最高 %d", g_gm.best_flappy);
        gfx_text_vcenter(g, FONT_UI, 13, 237, 88, buf, RGB(56, 189, 248), 255, ALIGN_CENTER);

        gfx_glass_card(g, 10, 110, 300, 344, 16, 0);
        for (int i = 0; i < 3; i++) {
            int px = (int)g_gm.fl_px[i];
            if (px > 306 || px + 40 < 14) continue;
            int lx = px < 14 ? 14 : px;
            int rx = (px + 40) > 306 ? 306 : (px + 40);
            int pw = rx - lx;
            if (pw <= 0) continue;
            int top_h = (g_gm.fl_gap[i] - 49) - 114;
            int bot_y = g_gm.fl_gap[i] + 49;
            int bot_h = 450 - bot_y;
            if (top_h > 0)
                gfx_round_rect(g, lx, 114, pw, top_h, 6, RGB(16, 185, 129), 220, RGB(110, 231, 183), 90);
            if (bot_h > 0)
                gfx_round_rect(g, lx, bot_y, pw, bot_h, 6, RGB(16, 185, 129), 220, RGB(110, 231, 183), 90);
        }
        /* Bird */
        gfx_disc(g, 92.0f, g_gm.fl_y, 11.0f, RGB(250, 204, 21), 255);
        gfx_disc(g, 96.0f, g_gm.fl_y - 3.0f, 3.0f, RGB(255, 255, 255), 255);
        gfx_disc(g, 97.0f, g_gm.fl_y - 3.0f, 1.4f, RGB(15, 23, 42), 255);

        if (g_gm.fl_state == 0) {
            gfx_text_vcenter(g, FONT_UI, 15, 160, 310, "点击开始", th->txt_main, 240, ALIGN_CENTER);
        } else if (g_gm.fl_state == 2) {
            gfx_round_rect(g, 50, 224, 220, 82, 16, RGB(15, 23, 42), 235, RGB(248, 113, 113), 180);
            gfx_text_vcenter(g, FONT_UI, 18, 160, 252, "游戏结束", RGB(248, 113, 113), 255, ALIGN_CENTER);
            gfx_text_vcenter(g, FONT_UI, 12, 160, 282, "点击开始", th->txt_sub, 240, ALIGN_CENTER);
        }
        gfx_hit_add(g, 10, 110, 300, 344, GACT_FLAP, 0);
        return 472;
    }

    /* 4. Minesweeper (8x9, 10 mines) */
    int flags = 0;
    for (int r = 0; r < 9; r++)
        for (int c = 0; c < 8; c++)
            if (g_gm.ms_flag[r][c]) flags++;
    gfx_glass_card(g, 10, 72, 146, 34, 10, 0);
    snprintf(buf, sizeof(buf), "Mines: %d", 10 - flags);
    gfx_text_vcenter(g, FONT_NUM, 13, 83, 89, buf, th->txt_main, 255, ALIGN_CENTER);

    gfx_round_rect(g, 164, 72, 146, 34, 10,
                   g_gm.ms_flag_mode ? RGB(245, 158, 11) : th->accent, 225, RGB(255, 255, 255), 40);
    gfx_text_vcenter(g, FONT_UI, 13, 237, 89, g_gm.ms_flag_mode ? "标旗" : "挖开", RGB(255, 255, 255), 255, ALIGN_CENTER);
    gfx_hit_add(g, 164, 72, 146, 34, GACT_MMODE, 0);

    gfx_glass_card(g, 10, 114, 300, 336, 14, 0);
    const gfx_col_t num_cols[9] = {
        RGB(255,255,255), RGB(96,165,250), RGB(52,211,153), RGB(248,113,113),
        RGB(167,139,250), RGB(251,191,36), RGB(45,212,191), RGB(244,114,182), RGB(203,213,225)
    };
    for (int r = 0; r < 9; r++) {
        for (int c = 0; c < 8; c++) {
            int cx = 18 + c * 36, cy = 122 + r * 36;
            int rev = g_gm.ms_rev[r][c] || (g_gm.ms_over && g_gm.ms_mine[r][c]);
            if (rev) {
                if (g_gm.ms_mine[r][c]) {
                    gfx_round_rect(g, cx, cy, 32, 32, 7, RGB(220, 38, 38), 230, RGB(255, 255, 255), 40);
                    gfx_text_vcenter(g, FONT_NUM, 16, cx + 16, cy + 16, "*", RGB(255, 255, 255), 255, ALIGN_CENTER);
                } else {
                    gfx_round_rect(g, cx, cy, 32, 32, 7, RGB(15, 23, 42), 140, RGB(255, 255, 255), 18);
                    int a = g_gm.ms_adj[r][c];
                    if (a > 0) {
                        snprintf(buf, sizeof(buf), "%d", a);
                        gfx_text_vcenter(g, FONT_NUM, 15, cx + 16, cy + 16, buf, num_cols[a], 255, ALIGN_CENTER);
                    }
                }
            } else {
                gfx_round_rect(g, cx, cy, 32, 32, 7, RGB(255, 255, 255), 30, RGB(255, 255, 255), 40);
                if (g_gm.ms_flag[r][c]) {
                    gfx_text_vcenter(g, FONT_NUM, 14, cx + 16, cy + 16, "F", RGB(251, 191, 36), 255, ALIGN_CENTER);
                }
            }
            gfx_hit_add(g, cx, cy, 32, 32, GACT_MINE, r * 8 + c);
        }
    }
    if (g_gm.ms_over || g_gm.ms_win) {
        gfx_round_rect(g, 50, 234, 220, 82, 16, RGB(15, 23, 42), 235,
                       g_gm.ms_win ? RGB(52, 211, 153) : RGB(248, 113, 113), 190);
        gfx_text_vcenter(g, FONT_UI, 18, 160, 262, g_gm.ms_win ? "胜利!" : "游戏结束",
                         g_gm.ms_win ? RGB(52, 211, 153) : RGB(248, 113, 113), 255, ALIGN_CENTER);
        gfx_text_vcenter(g, FONT_UI, 12, 160, 292, "重开", th->txt_sub, 240, ALIGN_CENTER);
        gfx_hit_add(g, 50, 234, 220, 82, GACT_RESET, 0);
    }
    return 472;
}

#endif /* U60_GAMES_H */
