/*
 * u60_extras.h — Modular UI Power Features for ZTE U60 Pro (320x480 OLED)
 *   1. StandBy Desk Clock Mode (auto while charging or 1-tap toggle)
 *   2. 60-Second Live Dual-Line Speed Waveform (DL cyan + UL violet)
 *   3. SMS OTP Big-Card Floating Overlay (auto-extracts 4-6 digit codes)
 *   4. New Device Joined iOS Toast + 1-Tap Kick/Block on Clients Page
 *   5. Timed Isolated Guest Wi-Fi + Native QR Code Page
 *
 * Self-contained single header included from ui_main.c.
 */
#ifndef U60_EXTRAS_H
#define U60_EXTRAS_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <ctype.h>
#include <time.h>
#include <unistd.h>
#include <sys/stat.h>

#define EX_ACT_STANDBY_EXIT  940
#define EX_ACT_STANDBY_OPEN  941
#define EX_ACT_STANDBY_AUTO  942
#define EX_ACT_OTP_DISMISS   943
#define EX_ACT_DEV_TOAST     944
#define EX_ACT_CLIENT_BLOCK  945
#define EX_ACT_GUEST_TOGGLE  946
#define EX_ACT_GUEST_ADD1H   947

#define EX_WAVE_N 60
#define EX_MAX_SEEN 32
#define EX_MAX_BLK  16

typedef struct {
    /* 60s speed history (bytes/sec) */
    long     rx_h[EX_WAVE_N];
    long     tx_h[EX_WAVE_N];
    int      wave_idx;
    int      wave_cnt;
    uint32_t last_sample_ms;

    /* StandBy desk clock */
    int      standby_on;
    int      standby_auto;
    int      standby_loaded;
    uint32_t last_input_ms;

    /* SMS OTP popup */
    int      sms_inited;
    int      last_sms_total;
    char     last_sms_id[20];
    int      otp_active;
    char     otp_code[16];
    char     otp_sender[36];
    char     otp_preview[96];
    uint32_t otp_until_ms;

    /* New device toast + blocked MAC cache */
    int      dev_inited;
    char     seen_macs[EX_MAX_SEEN][20];
    int      seen_n;
    char     toast_name[36];
    char     toast_sub[36];
    uint32_t dev_toast_until;

    char     blk_macs[EX_MAX_BLK][20];
    int      blk_n;
    uint32_t blk_last_read;

    /* Guest Wi-Fi cached state */
    int      guest_on;
    char     guest_ssid[40];
    char     guest_pass[24];
    long     guest_expire;
    uint32_t guest_last_read;
} u60_extras_t;

static u60_extras_t g_ex;

static void ex_spawn_cmd(const char *cmd)
{
    pid_t pid = fork();
    if (pid == 0) {
        if (fork() == 0) {
            execl("/bin/sh", "sh", "-c", cmd, (char *)NULL);
            _exit(127);
        }
        _exit(0);
    }
}

static void ex_fmt_rate(long bps, int mb_s, char *out, size_t cap)
{
    if (mb_s) {
        double v = (double)bps;
        if (v >= 1048576.0) snprintf(out, cap, "%.1f MB/s", v / 1048576.0);
        else if (v >= 1024.0) snprintf(out, cap, "%.0f KB/s", v / 1024.0);
        else snprintf(out, cap, "%ld B/s", bps);
    } else {
        double bits = (double)bps * 8.0;
        if (bits >= 1000000.0) snprintf(out, cap, "%.1f Mbps", bits / 1000000.0);
        else if (bits >= 1000.0) snprintf(out, cap, "%.0f Kbps", bits / 1000.0);
        else snprintf(out, cap, "%.0f bps", bits);
    }
}

static void ex_load_prefs(void)
{
    if (g_ex.standby_loaded) return;
    g_ex.standby_loaded = 1;
    g_ex.standby_auto = 1; /* enabled by default when charging */
    FILE *f = fopen("/etc/u60-standby-auto", "r");
    if (f) {
        int v = 1;
        if (fscanf(f, "%d", &v) == 1) g_ex.standby_auto = (v != 0);
        fclose(f);
    }
}

static void ex_save_standby_auto(void)
{
    FILE *f = fopen("/etc/u60-standby-auto", "w");
    if (f) {
        fprintf(f, "%d\n", g_ex.standby_auto ? 1 : 0);
        fclose(f);
    }
}

static void ex_reload_blocked(uint32_t now_ms, int force)
{
    if (!force && g_ex.blk_last_read && (uint32_t)(now_ms - g_ex.blk_last_read) < 2500u)
        return;
    g_ex.blk_last_read = now_ms ? now_ms : 1;
    g_ex.blk_n = 0;
    FILE *f = fopen("/etc/u60-blocked-macs", "r");
    if (!f) return;
    char line[64];
    while (g_ex.blk_n < EX_MAX_BLK && fgets(line, sizeof(line), f)) {
        size_t l = strlen(line);
        while (l > 0 && (line[l - 1] == '\n' || line[l - 1] == '\r' || line[l - 1] == ' '))
            line[--l] = 0;
        if (l >= 11) {
            snprintf(g_ex.blk_macs[g_ex.blk_n], sizeof(g_ex.blk_macs[0]), "%s", line);
            g_ex.blk_n++;
        }
    }
    fclose(f);
}

static int ex_is_mac_blocked(const char *mac)
{
    if (!mac || !mac[0]) return 0;
    for (int i = 0; i < g_ex.blk_n; i++) {
        if (strcasecmp(g_ex.blk_macs[i], mac) == 0) return 1;
    }
    return 0;
}

static void ex_reload_guest(uint32_t now_ms, int force)
{
    if (!force && g_ex.guest_last_read && (uint32_t)(now_ms - g_ex.guest_last_read) < 1500u)
        return;
    g_ex.guest_last_read = now_ms ? now_ms : 1;
    g_ex.guest_on = 0;
    g_ex.guest_ssid[0] = 0;
    g_ex.guest_pass[0] = 0;
    g_ex.guest_expire = 0;
    FILE *f = fopen("/tmp/u60-guest.state", "r");
    if (!f) return;
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        size_t l = strlen(line);
        while (l > 0 && (line[l - 1] == '\n' || line[l - 1] == '\r')) line[--l] = 0;
        if (strncmp(line, "enabled=", 8) == 0) g_ex.guest_on = atoi(line + 8);
        else if (strncmp(line, "ssid=", 5) == 0) snprintf(g_ex.guest_ssid, sizeof(g_ex.guest_ssid), "%s", line + 5);
        else if (strncmp(line, "pass=", 5) == 0) snprintf(g_ex.guest_pass, sizeof(g_ex.guest_pass), "%s", line + 5);
        else if (strncmp(line, "expire=", 7) == 0) g_ex.guest_expire = atol(line + 7);
    }
    fclose(f);
    if (g_ex.guest_on && g_ex.guest_expire > 0 && (long)time(NULL) >= g_ex.guest_expire) {
        g_ex.guest_on = 0;
    }
}

static int ex_extract_otp(const char *txt, char *out, size_t cap)
{
    if (!txt || !txt[0]) return 0;
    /* Require an OTP keyword to avoid popping up on random numeric messages */
    int has_kw = (strstr(txt, "验证码") != NULL || strstr(txt, "驗證碼") != NULL ||
                  strstr(txt, "校验码") != NULL || strstr(txt, "动态码") != NULL ||
                  strstr(txt, "确认码") != NULL || strstr(txt, "code") != NULL ||
                  strstr(txt, "Code") != NULL || strstr(txt, "CODE") != NULL ||
                  strstr(txt, "OTP") != NULL || strstr(txt, "PIN") != NULL ||
                  strstr(txt, "passcode") != NULL);
    if (!has_kw) return 0;

    const char *p = txt;
    while (*p) {
        if (isdigit((unsigned char)*p)) {
            const char *st = p;
            while (isdigit((unsigned char)*p)) p++;
            size_t len = (size_t)(p - st);
            if (len >= 4 && len <= 6) {
                if (len + 1 <= cap) {
                    memcpy(out, st, len);
                    out[len] = 0;
                    return 1;
                }
            }
        } else {
            p++;
        }
    }
    return 0;
}

static void ex_note_input(uint32_t now_ms)
{
    g_ex.last_input_ms = now_ms;
}

/* Called periodically from main loop; returns 1 if UI needs redraw */
static int ex_tick(const u60_state_t *s, uint32_t now_ms, int in_special_mode)
{
    int dirty = 0;
    ex_load_prefs();
    if (!g_ex.last_input_ms) g_ex.last_input_ms = now_ms;

    /* 1. Sample 60s speed ring buffer every 1s */
    if (!g_ex.last_sample_ms || (uint32_t)(now_ms - g_ex.last_sample_ms) >= 1000u) {
        g_ex.last_sample_ms = now_ms;
        g_ex.rx_h[g_ex.wave_idx] = s->rx_bps > 0 ? s->rx_bps : 0;
        g_ex.tx_h[g_ex.wave_idx] = s->tx_bps > 0 ? s->tx_bps : 0;
        g_ex.wave_idx = (g_ex.wave_idx + 1) % EX_WAVE_N;
        if (g_ex.wave_cnt < EX_WAVE_N) g_ex.wave_cnt++;
        if (g_ex.standby_on) dirty = 1;
    }

    /* 2. Auto-enter StandBy while charging after 45s idle */
    if (g_ex.standby_auto && !g_ex.standby_on && !in_special_mode &&
        (s->charging || s->plugged) &&
        (uint32_t)(now_ms - g_ex.last_input_ms) >= 45000u) {
        g_ex.standby_on = 1;
        dirty = 1;
    }

    /* 3. Check for new incoming SMS OTP */
    if (s->state_ready) {
        const char *cur_id = (s->sms_n > 0 && s->sms[0].id[0]) ? s->sms[0].id : "";
        if (!g_ex.sms_inited) {
            g_ex.sms_inited = 1;
            g_ex.last_sms_total = s->sms_total;
            snprintf(g_ex.last_sms_id, sizeof(g_ex.last_sms_id), "%s", cur_id);
        } else if (s->sms_total > g_ex.last_sms_total ||
                   (cur_id[0] && strcmp(cur_id, g_ex.last_sms_id) != 0)) {
            g_ex.last_sms_total = s->sms_total;
            snprintf(g_ex.last_sms_id, sizeof(g_ex.last_sms_id), "%s", cur_id);
            const char *txt = (s->sms_n > 0 && s->sms[0].text[0]) ? s->sms[0].text : s->sms_latest_text;
            const char *snd = (s->sms_n > 0 && s->sms[0].sender[0]) ? s->sms[0].sender : s->sms_latest_sender;
            char code[16] = {0};
            if (s->sms_n > 0 && s->sms[0].code[0]) {
                snprintf(code, sizeof(code), "%s", s->sms[0].code);
            } else {
                ex_extract_otp(txt, code, sizeof(code));
            }
            if (code[0]) {
                snprintf(g_ex.otp_code, sizeof(g_ex.otp_code), "%s", code);
                snprintf(g_ex.otp_sender, sizeof(g_ex.otp_sender), "%s", snd[0] ? snd : "短信验证码");
                snprintf(g_ex.otp_preview, sizeof(g_ex.otp_preview), "%.80s", txt ? txt : "");
                g_ex.otp_active = 1;
                g_ex.otp_until_ms = now_ms + 45000u;
                dirty = 1;
            }
        }
    }
    if (g_ex.otp_active && (int32_t)(now_ms - g_ex.otp_until_ms) >= 0) {
        g_ex.otp_active = 0;
        dirty = 1;
    }

    /* 4. Check for newly joined Wi-Fi client */
    if (s->state_ready) {
        if (!g_ex.dev_inited) {
            g_ex.dev_inited = 1;
            g_ex.seen_n = 0;
            for (int i = 0; i < s->client_n && g_ex.seen_n < EX_MAX_SEEN; i++) {
                if (s->clients[i].mac[0]) {
                    snprintf(g_ex.seen_macs[g_ex.seen_n++], sizeof(g_ex.seen_macs[0]), "%s", s->clients[i].mac);
                }
            }
        } else {
            for (int i = 0; i < s->client_n; i++) {
                const u60_client_t *cl = &s->clients[i];
                if (!cl->mac[0]) continue;
                int found = 0;
                for (int j = 0; j < g_ex.seen_n; j++) {
                    if (strcasecmp(g_ex.seen_macs[j], cl->mac) == 0) { found = 1; break; }
                }
                if (!found) {
                    if (g_ex.seen_n < EX_MAX_SEEN) {
                        snprintf(g_ex.seen_macs[g_ex.seen_n++], sizeof(g_ex.seen_macs[0]), "%s", cl->mac);
                    }
                    snprintf(g_ex.toast_name, sizeof(g_ex.toast_name), "%s",
                             cl->hostname[0] ? cl->hostname : (cl->ip[0] ? cl->ip : cl->mac));
                    snprintf(g_ex.toast_sub, sizeof(g_ex.toast_sub), "%s",
                             cl->wired ? "USB" : (cl->band[0] ? cl->band : "Wi-Fi"));
                    g_ex.dev_toast_until = now_ms + 7000u;
                    dirty = 1;
                }
            }
        }
    }
    if (g_ex.dev_toast_until && (int32_t)(now_ms - g_ex.dev_toast_until) >= 0) {
        g_ex.dev_toast_until = 0;
        dirty = 1;
    }

    return dirty;
}

/* Draw smooth anti-aliased 60s dual-line speed waveform inside (x, y, w, h) */
static void ex_draw_waveform(gfx_ctx_t *g, int x, int y, int w, int h,
                             const u60_state_t *s, const gfx_theme_t *th)
{
    gfx_glass_card(g, x, y, w, h, 16, 0);

    char dl_s[24], ul_s[24], peak_s[24], hdr[64];
    ex_fmt_rate(s->rx_bps, s->unit_mb_s, dl_s, sizeof(dl_s));
    ex_fmt_rate(s->tx_bps, s->unit_mb_s, ul_s, sizeof(ul_s));

    gfx_text_vcenter(g, FONT_UI, 11, x + 12, y + 16, "实时网速 (60s)", th->txt_sub, 235, ALIGN_LEFT);
    snprintf(hdr, sizeof(hdr), "↓%s", dl_s);
    gfx_text_vcenter(g, FONT_NUM, 11, x + w - 12, y + 16, hdr, RGB(56, 189, 248), 255, ALIGN_RIGHT);

    int gx = x + 12, gy = y + 30, gw = w - 24, gh = h - 50;
    /* Reference horizontal gridlines */
    gfx_line_aa(g, (float)gx, (float)gy, (float)(gx + gw), (float)gy, 1.0f, RGB(255, 255, 255), 24);
    gfx_line_aa(g, (float)gx, (float)(gy + gh / 2), (float)(gx + gw), (float)(gy + gh / 2), 1.0f, RGB(255, 255, 255), 20);
    gfx_line_aa(g, (float)gx, (float)(gy + gh), (float)(gx + gw), (float)(gy + gh), 1.0f, RGB(255, 255, 255), 32);

    /* Find dynamic scale peak across 60 samples (min 128 KB/s so idle stays calm) */
    long max_v = 131072L;
    for (int i = 0; i < EX_WAVE_N; i++) {
        if (g_ex.rx_h[i] > max_v) max_v = g_ex.rx_h[i];
        if (g_ex.tx_h[i] > max_v) max_v = g_ex.tx_h[i];
    }

    float step = (float)gw / (float)(EX_WAVE_N - 1);
    for (int i = 0; i < EX_WAVE_N - 1; i++) {
        int i0 = (g_ex.wave_idx + i) % EX_WAVE_N;
        int i1 = (g_ex.wave_idx + i + 1) % EX_WAVE_N;
        float x0 = (float)gx + i * step;
        float x1 = (float)gx + (i + 1) * step;

        float ry0 = (float)(gy + gh) - ((float)g_ex.rx_h[i0] / (float)max_v) * (float)(gh - 4);
        float ry1 = (float)(gy + gh) - ((float)g_ex.rx_h[i1] / (float)max_v) * (float)(gh - 4);
        gfx_line_aa(g, x0, ry0, x1, ry1, 2.1f, RGB(56, 189, 248), 245);

        float ty0 = (float)(gy + gh) - ((float)g_ex.tx_h[i0] / (float)max_v) * (float)(gh - 4);
        float ty1 = (float)(gy + gh) - ((float)g_ex.tx_h[i1] / (float)max_v) * (float)(gh - 4);
        gfx_line_aa(g, x0, ty0, x1, ty1, 1.7f, RGB(167, 139, 250), 225);
    }

    ex_fmt_rate(max_v, s->unit_mb_s, peak_s, sizeof(peak_s));
    snprintf(hdr, sizeof(hdr), "↑%s", ul_s);
    gfx_text_vcenter(g, FONT_NUM, 10, x + 12, y + h - 11, hdr, RGB(167, 139, 250), 235, ALIGN_LEFT);
    snprintf(hdr, sizeof(hdr), "峰值 %s", peak_s);
    gfx_text_vcenter(g, FONT_UI, 10, x + w - 12, y + h - 11, hdr, th->txt_muted, 210, ALIGN_RIGHT);
}

/* Feature #1 + #6: StandBy Desk Clock Full-Screen Overlay */
static void ex_draw_standby(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    gfx_hit_clear(g);
    gfx_fill_rect(g, 0, 0, GFX_W, GFX_H, RGB(7, 10, 18), 255);

    /* Top pill: 5G band + Battery % */
    char top_s[64];
    snprintf(top_s, sizeof(top_s), "%s %s · %d%%",
             s->rat[0] ? s->rat : "5G", s->band[0] ? s->band : "", s->bat_pct);
    gfx_round_rect(g, 56, 22, 208, 26, 13, RGB(255, 255, 255), 18, RGB(56, 189, 248), 75);
    gfx_disc(g, 72.0f, 35.0f, 3.5f, RGB(52, 211, 153), 255);
    gfx_text_vcenter(g, FONT_UI, 11, 166, 35, top_s, RGB(224, 242, 254), 245, ALIGN_CENTER);

    /* Huge Desk Clock */
    time_t now = time(NULL);
    struct tm lt;
    localtime_r(&now, &lt);
    char hm[16], dt[32];
    snprintf(hm, sizeof(hm), "%02d:%02d", lt.tm_hour, lt.tm_min);
    snprintf(dt, sizeof(dt), "%04d-%02d-%02d", lt.tm_year + 1900, lt.tm_mon + 1, lt.tm_mday);

    gfx_text_vcenter(g, FONT_NUM, 64, 160, 108, hm, RGB(255, 255, 255), 255, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_UI, 13, 160, 152, dt, RGB(148, 163, 184), 235, ALIGN_CENTER);

    /* Embedded 60s Live Dual-Line Speed Waveform */
    ex_draw_waveform(g, 14, 184, 292, 164, s, th);

    /* Bottom Charging Telemetry Pill (Wattage + Temp + SOH) */
    double pw = s->usb_power_w > 0.1 ? s->usb_power_w : (s->power_w > 0.1 ? s->power_w : 0.0);
    char bat_s[80];
    if (s->bat_health_pct > 0)
        snprintf(bat_s, sizeof(bat_s), "%.1fW · %d°C · SOH %d%%", pw, s->temp_bat, s->bat_health_pct);
    else
        snprintf(bat_s, sizeof(bat_s), "%.1fW · %d°C · %d%%", pw, s->temp_bat, s->bat_pct);
    gfx_round_rect(g, 18, 376, 284, 38, 14, RGB(16, 185, 129), 30, RGB(52, 211, 153), 90);
    gfx_text_vcenter(g, FONT_UI, 13, 160, 395, bat_s, RGB(110, 231, 183), 255, ALIGN_CENTER);

    gfx_text_vcenter(g, FONT_UI, 11, 160, 444, "轻触任意处退出", RGB(148, 163, 184), 175, ALIGN_CENTER);
    gfx_hit_add(g, 0, 0, GFX_W, GFX_H, EX_ACT_STANDBY_EXIT, 0);
}

/* Feature #6 Dedicated Subpage: 60s Live Speed Waveform */
static int ex_draw_sub_waveform(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    ex_draw_waveform(g, 10, 72, 300, 206, s, th);

    /* Summary Cards: Live DL / Live UL */
    char dl_s[24], ul_s[24];
    ex_fmt_rate(s->rx_bps, s->unit_mb_s, dl_s, sizeof(dl_s));
    ex_fmt_rate(s->tx_bps, s->unit_mb_s, ul_s, sizeof(ul_s));

    gfx_glass_card(g, 10, 290, 146, 72, 14, 0);
    gfx_text_vcenter(g, FONT_UI, 11, 22, 310, "实时下载", RGB(56, 189, 248), 240, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_NUM, 16, 22, 338, dl_s, th->txt_main, 255, ALIGN_LEFT);

    gfx_glass_card(g, 164, 290, 146, 72, 14, 0);
    gfx_text_vcenter(g, FONT_UI, 11, 176, 310, "实时上传", RGB(167, 139, 250), 240, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_NUM, 16, 176, 338, ul_s, th->txt_main, 255, ALIGN_LEFT);

    /* Quick 1-tap launch into StandBy Desk Clock */
    gfx_glass_card(g, 10, 374, 300, 56, 14, 1);
    gfx_text_vcenter(g, FONT_UI, 14, 22, 394, "进入桌面时钟模式", th->txt_main, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 22, 414, "StandBy 副屏 · 大字时钟 + 实时曲线", th->txt_muted, 230, ALIGN_LEFT);
    gfx_chevron_right(g, 294.0f, 402.0f, 4.5f, th->txt_sub, 245);
    gfx_hit_add(g, 10, 374, 300, 56, EX_ACT_STANDBY_OPEN, 0);

    return 442;
}

/* Feature #2: SMS OTP Big-Card Floating Overlay */
static void ex_draw_otp_overlay(gfx_ctx_t *g, uint32_t now_ms, const gfx_theme_t *th)
{
    if (!g_ex.otp_active) return;
    (void)th;
    gfx_fill_rect(g, 0, 0, GFX_W, GFX_H, RGB(4, 8, 16), 178);
    gfx_hit_clear(g);

    gfx_round_rect(g, 20, 118, 280, 236, 20, RGB(15, 23, 42), 246, RGB(56, 189, 248), 165);
    gfx_round_rect(g, 34, 134, 108, 24, 12, RGB(14, 165, 233), 55, RGB(56, 189, 248), 120);
    gfx_text_vcenter(g, FONT_UI, 11, 88, 146, "短信验证码", RGB(125, 211, 252), 255, ALIGN_CENTER);

    int rem = (int)((g_ex.otp_until_ms - now_ms) / 1000u);
    if (rem < 0) rem = 0;
    char rs[16];
    snprintf(rs, sizeof(rs), "%ds", rem);
    gfx_text_vcenter(g, FONT_NUM, 11, 284, 146, rs, RGB(148, 163, 184), 220, ALIGN_RIGHT);

    gfx_text_vcenter(g, FONT_UI, 12, 160, 178, g_ex.otp_sender, RGB(148, 163, 184), 235, ALIGN_CENTER);

    /* Format 6-digit code as "849 201" for effortless reading */
    char spaced[24];
    size_t cl = strlen(g_ex.otp_code);
    if (cl == 6)
        snprintf(spaced, sizeof(spaced), "%.3s %.3s", g_ex.otp_code, g_ex.otp_code + 3);
    else
        snprintf(spaced, sizeof(spaced), "%s", g_ex.otp_code);

    gfx_round_rect(g, 34, 198, 252, 68, 14, RGB(255, 255, 255), 18, RGB(255, 255, 255), 34);
    gfx_text_vcenter(g, FONT_NUM, 38, 160, 232, spaced, RGB(255, 255, 255), 255, ALIGN_CENTER);

    gfx_round_rect(g, 34, 294, 252, 42, 12, RGB(14, 165, 233), 65, RGB(56, 189, 248), 140);
    gfx_text_vcenter(g, FONT_UI, 14, 160, 315, "知道了", RGB(224, 242, 254), 255, ALIGN_CENTER);

    gfx_hit_add(g, 0, 0, GFX_W, GFX_H, EX_ACT_OTP_DISMISS, 0);
}

/* Feature #5a: Floating iOS-style New Device Joined Toast */
static void ex_draw_dev_toast(gfx_ctx_t *g, uint32_t now_ms)
{
    if (!g_ex.dev_toast_until || (int32_t)(now_ms - g_ex.dev_toast_until) >= 0) return;
    gfx_round_rect(g, 14, 28, 292, 48, 16, RGB(15, 23, 42), 242, RGB(52, 211, 153), 140);
    gfx_disc(g, 30.0f, 52.0f, 4.5f, RGB(52, 211, 153), 255);
    gfx_text_vcenter(g, FONT_UI, 11, 44, 42, "新设备已连入", RGB(110, 231, 183), 255, ALIGN_LEFT);
    char line[80];
    snprintf(line, sizeof(line), "%s · %s", g_ex.toast_name, g_ex.toast_sub);
    gfx_text_vcenter(g, FONT_UI, 12, 44, 60, line, RGB(248, 250, 255), 250, ALIGN_LEFT);
    gfx_hit_add(g, 14, 28, 292, 48, EX_ACT_DEV_TOAST, 0);
}

/* Feature #7: Timed Isolated Guest Wi-Fi + Native QR Subpage */
static int ex_draw_sub_guest(gfx_ctx_t *g, uint32_t now_ms, const gfx_theme_t *th)
{
    ex_reload_guest(now_ms, 0);
    int y = 72;
    if (!g_ex.guest_on) {
        gfx_glass_card(g, 10, y, 300, 142, 16, 0);
        gfx_text_vcenter(g, FONT_UI, 16, 160, y + 36, "访客 Wi-Fi 已关闭", th->txt_main, 255, ALIGN_CENTER);
        gfx_text_vcenter(g, FONT_UI, 11, 160, y + 66, "开启独立隔离访客热点 (默认 2 小时)", th->txt_muted, 230, ALIGN_CENTER);
        gfx_round_rect(g, 40, y + 88, 240, 40, 12, RGB(16, 185, 129), 70, RGB(52, 211, 153), 150);
        gfx_text_vcenter(g, FONT_UI, 14, 160, y + 108, "一键开启访客网络", RGB(236, 253, 245), 255, ALIGN_CENTER);
        gfx_hit_add(g, 40, y + 88, 240, 40, EX_ACT_GUEST_TOGGLE, 1);
        return y + 156;
    }

    long rem_s = g_ex.guest_expire - (long)time(NULL);
    if (rem_s < 0) rem_s = 0;
    int rh = (int)(rem_s / 3600);
    int rm = (int)((rem_s % 3600) / 60);
    char tbuf[48], qr_payload[160];
    snprintf(tbuf, sizeof(tbuf), "剩余 %dh %02dm · 终端隔离", rh, rm);

    gfx_round_rect(g, 52, y, 216, 26, 13, RGB(16, 185, 129), 45, RGB(52, 211, 153), 120);
    gfx_text_vcenter(g, FONT_UI, 11, 160, y + 13, tbuf, RGB(110, 231, 183), 255, ALIGN_CENTER);

    snprintf(qr_payload, sizeof(qr_payload), "WIFI:T:WPA;S:%s;P:%s;;",
             g_ex.guest_ssid[0] ? g_ex.guest_ssid : "U60Pro-Guest",
             g_ex.guest_pass);
    gfx_round_rect(g, 74, y + 36, 172, 172, 16, RGB(255, 255, 255), 255, RGB(255, 255, 255), 255);
    gfx_qr(g, 84, y + 46, 152, qr_payload);

    gfx_glass_card(g, 10, y + 218, 300, 62, 14, 0);
    char l1[64], l2[64];
    snprintf(l1, sizeof(l1), "SSID: %s", g_ex.guest_ssid[0] ? g_ex.guest_ssid : "U60Pro-Guest");
    snprintf(l2, sizeof(l2), "密码: %s", g_ex.guest_pass);
    gfx_text_vcenter(g, FONT_UI, 13, 24, y + 238, l1, th->txt_main, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_NUM, 13, 24, y + 260, l2, RGB(125, 211, 252), 255, ALIGN_LEFT);

    /* Action buttons: +1 Hour | Close Now */
    gfx_round_rect(g, 10, y + 292, 144, 42, 12, RGB(14, 165, 233), 55, RGB(56, 189, 248), 140);
    gfx_text_vcenter(g, FONT_UI, 13, 82, y + 313, "延长 1 小时", RGB(224, 242, 254), 255, ALIGN_CENTER);
    gfx_hit_add(g, 10, y + 292, 144, 42, EX_ACT_GUEST_ADD1H, 0);

    gfx_round_rect(g, 166, y + 292, 144, 42, 12, RGB(239, 68, 68), 55, RGB(248, 113, 113), 140);
    gfx_text_vcenter(g, FONT_UI, 13, 238, y + 313, "立即关闭", RGB(254, 202, 202), 255, ALIGN_CENTER);
    gfx_hit_add(g, 166, y + 292, 144, 42, EX_ACT_GUEST_TOGGLE, 0);

    return y + 346;
}

/* Handle extra actions; returns 1 if handled */
static int ex_handle_action(int act, int param, const u60_state_t *s, uint32_t now_ms)
{
    if (act == EX_ACT_STANDBY_EXIT) {
        g_ex.standby_on = 0;
        g_ex.last_input_ms = now_ms;
        return 1;
    }
    if (act == EX_ACT_STANDBY_OPEN) {
        g_ex.standby_on = 1;
        return 1;
    }
    if (act == EX_ACT_STANDBY_AUTO) {
        ex_load_prefs();
        g_ex.standby_auto = !g_ex.standby_auto;
        ex_save_standby_auto();
        return 1;
    }
    if (act == EX_ACT_OTP_DISMISS) {
        g_ex.otp_active = 0;
        return 1;
    }
    if (act == EX_ACT_CLIENT_BLOCK) {
        if (param >= 0 && param < s->client_n && s->clients[param].mac[0]) {
            const char *mac = s->clients[param].mac;
            char cmd[128];
            if (ex_is_mac_blocked(mac))
                snprintf(cmd, sizeof(cmd), "/usr/bin/u60-ctl client-unblock '%s' >/dev/null 2>&1", mac);
            else
                snprintf(cmd, sizeof(cmd), "/usr/bin/u60-ctl client-block '%s' >/dev/null 2>&1", mac);
            ex_spawn_cmd(cmd);
            g_ex.blk_last_read = 0;
        }
        return 1;
    }
    if (act == EX_ACT_GUEST_TOGGLE) {
        if (param) {
            ex_spawn_cmd("/usr/bin/u60-ctl guest-wifi on 120 >/dev/null 2>&1");
        } else {
            ex_spawn_cmd("/usr/bin/u60-ctl guest-wifi off >/dev/null 2>&1");
            g_ex.guest_on = 0;
        }
        g_ex.guest_last_read = 0;
        return 1;
    }
    if (act == EX_ACT_GUEST_ADD1H) {
        ex_spawn_cmd("/usr/bin/u60-ctl guest-wifi extend 60 >/dev/null 2>&1");
        g_ex.guest_last_read = 0;
        return 1;
    }
    return 0;
}

#endif /* U60_EXTRAS_H */
