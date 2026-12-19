#!/usr/bin/env python3
"""Test-only instrumentation for a host build of native-screen (never shipped):
logs every text / rounded-rect / chevron draw so audit.py can spot overflow and overlap,
and adds demo states (channel scan results, exit-IP results, busy states, SMS ids).
Usage: instrument.py <native-screen dir>"""
import sys,re
d=sys.argv[1]
g=open(d+'/src/gfx.c',encoding='utf-8').read()
g=g.replace('#include <ft2build.h>','#include <ft2build.h>\n#include <stdio.h>\nFILE *g_tlog;',1) if '#include <ft2build.h>' in g else 'FILE *g_tlog;\n'+g
# text
old="""    int tw = gfx_text_width(font, size_px, utf8);
    int cx = x + g->ox;
    int baseline = base_y + g->oy;
    if (align == ALIGN_CENTER) cx -= tw / 2;
    else if (align == ALIGN_RIGHT) cx -= tw;
"""
assert old in g
g=g.replace(old, old+"""    if (g_tlog) fprintf(g_tlog, "T %d %d %d %d %d %d|%s\\n", cx, baseline - size_px*78/100, cx + tw, baseline + size_px*22/100, size_px, g_lcd_raw, utf8);
""")
i=g.index("void gfx_round_rect(gfx_ctx_t *g")
old="    if (w <= 0 || h <= 0) return;\n"
j=g.index(old,i)+len(old)
g=g[:j]+"""    if (g_tlog) fprintf(g_tlog, "R %d %d %d %d\\n", x + g->ox, y + g->oy, x + g->ox + w, y + g->oy + h);\n"""+g[j:]
old="""void gfx_glass_card(gfx_ctx_t *g, int x, int y, int w, int h, int rad, int active_blue)
{
"""
assert old in g
g=g.replace(old,old+"""
    if (g_tlog) fprintf(g_tlog, "R %d %d %d %d\\n", x + g->ox, y + g->oy, x + g->ox + w, y + g->oy + h);""")
old="""void gfx_chevron_right(gfx_ctx_t *g, float cx, float cy, float sz, gfx_col_t col, int alpha)
{"""
assert old in g
g=g.replace(old,old+"""
    if (g_tlog) fprintf(g_tlog, "C %d %d %d %d\\n", (int)(cx - sz*0.45f) + g->ox, (int)(cy - sz) + g->oy, (int)(cx + sz*0.55f + 1) + g->ox, (int)(cy + sz) + g->oy);""")
open(d+'/src/gfx.c','w',encoding='utf-8').write(g)
u=open(d+'/src/ui_main.c',encoding='utf-8').read()
old="    if (demo_mode) state_load_demo(&st);\n"
assert old in u
u=u.replace(old,old+r"""    { extern FILE *g_tlog; const char *tl = getenv("U60_TLOG"); if (tl) g_tlog = fopen(tl, "w"); }
    if (getenv("U60_X_CHAN")) {
        st.chprobe_n = 0;
        int chs[3][6] = {{1,6,11,3,9,13},{36,44,149,157,161,165},{37,53,69,85,101,117}};
        for (int b = 0; b < 3; b++) for (int k = 0; k < 6; k++) {
            u60_chan_item_t *it = &st.chprobe_items[st.chprobe_n++];
            it->band = b; it->ch = chs[b][k]; it->aps = 3 + k*4; it->busy = 10+k*12; it->score = (k==0)?45:(10+k*15); it->noise = -92;
        }
        st.chprobe_best[0] = (atoi(getenv("U60_X_CHAN")) == 2) ? 1 : 6; st.chprobe_best[1] = atoi(getenv("U60_X_CHAN")) ? 149 : 36; st.chprobe_best[2] = 37;
        st.chprobe_bss[0] = 18; st.chprobe_bss[1] = 12; st.chprobe_bss[2] = 2;
    }
    if (getenv("U60_X_IP")) {
        snprintf(st.direct_v4, sizeof(st.direct_v4), "112.96.36.14");
        snprintf(st.direct_v4_loc, sizeof(st.direct_v4_loc), "%s", getenv("U60_X_IP"));
        snprintf(st.direct_v6, sizeof(st.direct_v6), "2409:8a55:3c2:91f0::1");
        snprintf(st.direct_v6_loc, sizeof(st.direct_v6_loc), "当前网络未分配 IPv6");
        snprintf(st.proxy_v4, sizeof(st.proxy_v4), "103.151.172.9");
        snprintf(st.proxy_v4_loc, sizeof(st.proxy_v4_loc), "Hong Kong · Hong Kong · Akari Networks");
        snprintf(st.proxy_v6_loc, sizeof(st.proxy_v6_loc), "查询超时 / 无连接");
        st.oc_running = 1; st.dv4_done = st.dv6_done = st.pv4_done = st.pv6_done = 1;
    }
""")
open(d+'/src/ui_main.c','w',encoding='utf-8').write(u)
u=open(d+'/src/ui_main.c',encoding='utf-8').read()
old="    nv.cover_tapped_sms_idx = -1;\n"
assert old in u
u=u.replace(old,old+"""    for (int i = 0; i < st.sms_n; i++) snprintf(st.sms[i].ids, sizeof(st.sms[i].ids), "uim:%s", st.sms[i].id);
    if (getenv("U60_X_ARM")) { nv.sms_del_arm_until = mono_ms() + 100000; snprintf(nv.sms_del_arm_ids, sizeof(nv.sms_del_arm_ids), "%s", st.sms[0].ids); }
""",1)
open(d+'/src/ui_main.c','w',encoding='utf-8').write(u)
u=open(d+'/src/ui_main.c',encoding='utf-8').read()
old="    if (getenv(\"U60_X_IP\")) {"
u=u.replace(old,"""    if (getenv("U60_COVER_STYLE")) st.cover_style = atoi(getenv("U60_COVER_STYLE"));
    if (getenv("U60_X_CPOL")) { st.chg_policy = atoi(getenv("U60_X_CPOL")); st.chg_suspend = (st.chg_policy == 2); if (st.chg_policy) { st.charging = 0; snprintf(st.power_mode, sizeof(st.power_mode), "direct"); } }
    if (getenv("U60_X_RCM")) st.rev_chg_mode = atoi(getenv("U60_X_RCM"));
    if (getenv("U60_X_HST")) { st.hst_mode = 1; st.registered = 1; st.airplane_mode = 0; }
    st.ota_cur = 22; snprintf(st.ota_cur_date, sizeof(st.ota_cur_date), "2026-12-07");
    st.ota_checked_at = (long)time(NULL) - 1500; st.ota_check_ok = 1; snprintf(st.ota_stage, sizeof(st.ota_stage), "idle");
    if (getenv("U60_X_OTA")) {   /* 1 = update available, 2 = downloading, 3 = failed, 4 = check failed */
        int k = atoi(getenv("U60_X_OTA"));
        if (k == 4) st.ota_check_ok = 0;
        else {
            st.ota_latest = 24; st.ota_has_update = 1; snprintf(st.ota_latest_date, sizeof(st.ota_latest_date), "2026-12-09");
            snprintf(st.ota_size_mb, sizeof(st.ota_size_mb), "56.5");
            const char *nt[4] = { "LCD: keep battery-page mode descriptions inside the card in English",
                                  "Sync upstream Jack-bin183/openwrt-Mu5250@cef2598 (shared Wi-Fi status cache, no wlan.ko log spam)",
                                  "LuCI eSIM: header card no longer falls back to white on dark themes",
                                  "Online update: check, notify and install new builds from the screen or web UI" };
            for (int i = 0; i < 4; i++) snprintf(st.ota_notes[i], sizeof(st.ota_notes[i]), "%s", nt[i]);
            st.ota_notes_n = 4;
            st.ota_job_ts = (long)time(NULL);
            if (k == 2) { snprintf(st.ota_stage, sizeof(st.ota_stage), "download"); st.ota_pct = 45; }
            if (k == 3) { snprintf(st.ota_stage, sizeof(st.ota_stage), "error"); snprintf(st.ota_err, sizeof(st.ota_err), "download_failed"); }
        }
    }
    if (getenv("U60_X_BUSY")) {
        uint32_t far = mono_ms() + 600000;
        st.ipchk_loading = 1; st.ipchk_pend_until = far; st.dv4_done = st.dv6_done = st.pv4_done = st.pv6_done = 0; st.oc_running = 1;
        st.chprobe_scanning = 1; st.chprobe_pend_until = far; st.chprobe_n = 0;
        st.lat_loading = 1; st.lat_pend_until = far; for (int i = 0; i < 6; i++) { st.lat_done[i] = (i == 5); st.lat_ms[i] = (i == 5) ? -1 : 0; }
        st.wf_cfg_pend_until = 0;
    }
"""+old,1)
open(d+'/src/ui_main.c','w',encoding='utf-8').write(u)

# transient states: swipe cues, toasts, modals, armed confirmations
u=open(d+'/src/ui_main.c',encoding='utf-8').read()
old="        render_frame(&g, &nv, &st, 0, mono_ms());\n"
assert old in u
u=u.replace(old,"""        if (getenv("U60_X_THEME")) st.theme_idx = atoi(getenv("U60_X_THEME"));
        if (getenv("U60_X_LOCK")) st.lock_enabled = 1;
        if (getenv("U60_X_SHSWIPE")) { nv.shade_swipe_idx = 0; nv.shade_notif_dx = -90; }
        if (getenv("U60_X_TOAST")) { snprintf(nv.toast, sizeof(nv.toast), "%s", getenv("U60_X_TOAST")); nv.toast_until = mono_ms() + 100000; }
        if (getenv("U60_X_PWR")) { nv.pwr_sheet = 1; int k = atoi(getenv("U60_X_PWR"));
            if (k > 1) { static const int a[3] = { ACT_PWR_REBOOT, ACT_PWR_STOCK, ACT_PWR_OFF }; nv.pwr_arm_act = a[(k - 2) % 3]; nv.pwr_arm_until = mono_ms() + 100000; } }
        if (getenv("U60_X_QR")) nv.qr_modal = atoi(getenv("U60_X_QR"));
        if (getenv("U60_X_SIM")) {   /* SIM lock: 1 PIN pad, 2 last try armed, 3 PUK, 4 PUK new PIN, 5 blocked for good, 6 trust prompt, 7/8 lock-screen pill */
            int k = atoi(getenv("U60_X_SIM"));
            st.sl_need = (k == 3 || k == 4 || k == 8) ? 2 : (k == 5 ? 3 : (k == 6 ? 0 : 1));
            st.sl_retries = (k == 2) ? 1 : 3; st.sl_puk_retries = 10;
            if (k == 6) { st.sl_foreign = 1; snprintf(st.sl_ftail, sizeof(st.sl_ftail), "554433"); }
            nv.qr_modal = (k == 6) ? 4 : ((k >= 7) ? 0 : 3);
            nv.sp_save = 1;
            snprintf(nv.sp_buf, sizeof(nv.sp_buf), "%s", k == 3 ? "123456" : "12");
            if (k == 4) { nv.sp_stage = 1; snprintf(nv.sp_buf, sizeof(nv.sp_buf), "%s", "24680"); }
            if (k == 2) nv.sp_arm_until = mono_ms() + 100000;
            if (k >= 7) { nv.in_cover = 1; nv.locked = 0; }
        }
        if (getenv("U60_X_LOST")) {   /* 1 = note on the lock screen, 2 = lost mode, 3 = lost mode without a note */
            int k = atoi(getenv("U60_X_LOST"));
            st.lost_locknote = 1; st.lost_active = (k >= 2);
            snprintf(st.lost_note, sizeof(st.lost_note), "%s", k == 3 ? "" :
                     (getenv("U60_X_NOTE") ? getenv("U60_X_NOTE") : "拾到请联系 138 0013 8000（微信同号），必有酬谢，谢谢！"));
            if (st.lost_active && dump_page == -1) { nv.in_cover = 1; nv.locked = 0; }
        }
        if (getenv("U60_X_OCGROUPS")) {   /* long OpenClash group list: N groups */
            int k = atoi(getenv("U60_X_OCGROUPS"));
            if (k > MAX_OC_GROUPS) k = MAX_OC_GROUPS;
            st.oc_running = 1; st.oc_in_group = 0; st.oc_group_n = k;
            for (int i = 0; i < k; i++) {
                snprintf(st.oc_groups[i], sizeof(st.oc_groups[0]), i == k - 1 ? "Final" : "Group %02d", i + 1);
                snprintf(st.oc_group_now[i], sizeof(st.oc_group_now[0]), "%s", (i % 3) ? "TW" : "DIRECT");
            }
        }
        if (getenv("U60_X_PIN")) { int k = atoi(getenv("U60_X_PIN")); nv.pin_edit = (k == 1); nv.pin_err = (k == 2); nv.has_cover_target = (k == 3); }
        render_frame(&g, &nv, &st, getenv("U60_X_DX") ? atoi(getenv("U60_X_DX")) : 0, mono_ms());
""",1)
open(d+'/src/ui_main.c','w',encoding='utf-8').write(u)

# overlay marker: audit.py forgets everything drawn before an overlay (shade, modal, toast)
u=open(d+'/src/ui_main.c',encoding='utf-8').read()
old="                draw_pull_shade(g, nv, s, now_ms, th);\n"
assert u.count(old)==1
u=u.replace(old,"                { extern FILE *g_tlog; if (g_tlog) fprintf(g_tlog, \"M\\n\"); }\n"+old)
old=next(a for a in ("    if (nv->qr_modal == 3) draw_simpin_modal(g, s, nv, now_ms, th);\n",
                     "    if (nv->qr_modal == 2) draw_lost_modal(g, s, th);\n",
                     "    if (nv->qr_modal) draw_qr_modal(g, s, nv, th);\n") if a in u)
assert u.count(old)==1
u=u.replace(old,"    { extern FILE *g_tlog; if (g_tlog && (nv->qr_modal || nv->pwr_sheet || nv->apn_kb_open)) fprintf(g_tlog, \"M\\n\"); }\n"+old)
old="    if (nv->toast[0] && ms_before(now_ms, nv->toast_until)) {\n        int tw"
assert u.count(old)==1
u=u.replace(old,"    { extern FILE *g_tlog; if (g_tlog && nv->toast[0] && getenv(\"U60_X_TOAST\")) fprintf(g_tlog, \"M\\n\"); }\n"+old)
open(d+'/src/ui_main.c','w',encoding='utf-8').write(u)

# frame sequences for animation previews (U60_X_SEQ=speed|page|cover|shade|carousel,
# U60_X_SEQ_DIR=<dir>): renders BMP frames on a synthetic clock and writes index.txt with
# "<file> <ms>" lines; make_gif.py turns them into a GIF. Uses the same motion code as the device.
u=open(d+'/src/ui_main.c',encoding='utf-8').read()
old="        render_frame(&g, &nv, &st, getenv(\"U60_X_DX\") ? atoi(getenv(\"U60_X_DX\")) : 0, mono_ms());\n"
assert u.count(old)==1
if 'mo_display_state' in u:
    u=u.replace(old,r"""        if (getenv("U60_X_SEQ") && getenv("U60_X_SEQ_DIR")) {
            const char *seq = getenv("U60_X_SEQ"), *sdir = getenv("U60_X_SEQ_DIR");
            char fnm[600]; int fno = 0; uint32_t t = 100000u;
            FILE *idx; snprintf(fnm, sizeof(fnm), "%s/index.txt", sdir); idx = fopen(fnm, "w");
#define SEQ_SNAP(DX, MS) do { render_frame(&g, &nv, &st, (DX), t); \
            snprintf(fnm, sizeof(fnm), "%s/f%04d.bmp", sdir, fno++); gfx_dump_bmp(&g, fnm); \
            if (idx) fprintf(idx, "f%04d.bmp %d\n", fno - 1, (MS)); t += (MS); } while (0)
            nv.in_cover = 0; nv.locked = 0; nv.page = dump_page;
            if (!strcmp(seq, "speed")) {
                st.rx_bps = 2400000; st.tx_bps = 310000; st.rsrp = -101; st.sinr = 4.0;
                SEQ_SNAP(0, 900);
                st.rx_bps = 48600000; st.tx_bps = 6200000; st.rsrp = -86; st.sinr = 17.5;
                st.today_bytes += 2600000000ull; st.month_bytes += 2600000000ull;
                for (int k = 0; k < 11; k++) SEQ_SNAP(0, 30);
                SEQ_SNAP(0, 1200);
                st.rx_bps = 31200000; st.tx_bps = 2100000;
                for (int k = 0; k < 11; k++) SEQ_SNAP(0, 30);
                SEQ_SNAP(0, 1200);
            } else if (!strcmp(seq, "page")) {
                SEQ_SNAP(0, 700);
                for (int k = 1; k <= 5; k++) SEQ_SNAP(-k * 30, 30);           /* finger drags 150 px */
                nv.page = page_step(nv.page, 1);
                mo_start(&g_mo_page, (float)(GFX_W - 150), 0.0f, mo_dur_for((float)(GFX_W - 150), (float)GFX_W, MO_MEDIUM), MO_EASE_OUT, t);
                while (g_mo_page.on) SEQ_SNAP((int)lroundf(mo_value(&g_mo_page, t)), 20);
                SEQ_SNAP(0, 900);
                for (int k = 1; k <= 3; k++) SEQ_SNAP(k * 15, 30);            /* short drag, snaps back */
                mo_start(&g_mo_page, 45.0f, 0.0f, mo_dur_for(45.0f, (float)GFX_W, MO_MEDIUM), MO_EASE_OUT, t);
                while (g_mo_page.on) SEQ_SNAP((int)lroundf(mo_value(&g_mo_page, t)), 20);
                SEQ_SNAP(0, 900);
            } else if (!strcmp(seq, "cover")) {
                nv.in_cover = 1; nv.cover_y = 0.0f; nv.cover_anim = 0;
                SEQ_SNAP(0, 700);
                for (int k = 1; k <= 3; k++) { nv.cover_y = -k * 30.0f; SEQ_SNAP(0, 30); }
                nv.cover_anim = -1;                                            /* let go early: springs back */
                for (int k = 0; k < 40 && nv.cover_anim; k++) { mo_step_cover(&nv, &st, t); SEQ_SNAP(0, 20); }
                SEQ_SNAP(0, 500);
                for (int k = 1; k <= 4; k++) { nv.cover_y = -k * 40.0f; SEQ_SNAP(0, 30); }
                nv.cover_anim = 1;                                             /* swipe up: unlocks */
                for (int k = 0; k < 40 && nv.in_cover; k++) { mo_step_cover(&nv, &st, t); SEQ_SNAP(0, 20); }
                SEQ_SNAP(0, 900);
            } else if (!strcmp(seq, "shade")) {
                SEQ_SNAP(0, 600);
                nv.shade_y = -(float)GFX_H + 40.0f; nv.shade_anim = 1;
                for (int k = 0; k < 40 && nv.shade_anim; k++) { mo_step_shade(&nv, t); SEQ_SNAP(0, 20); }
                SEQ_SNAP(0, 900);
                nv.shade_anim = -1;
                for (int k = 0; k < 40 && nv.shade_anim; k++) { mo_step_shade(&nv, t); SEQ_SNAP(0, 20); }
                SEQ_SNAP(0, 600);
            } else if (!strcmp(seq, "carousel")) {
                nv.in_cover = 1; nv.cover_y = 0.0f; nv.cover_anim = 0;
                SEQ_SNAP(0, 1400);
                nv.cover_anim = 1;
                for (int k = 0; k < 40 && nv.in_cover; k++) { mo_step_cover(&nv, &st, t); SEQ_SNAP(0, 30); }
                nv.page = 1;
                for (int i = 0; i < NUM_PAGES; i++) {
                    SEQ_SNAP(0, 1400);
                    if (i == NUM_PAGES - 1) break;
                    nv.page = page_step(nv.page, 1);
                    mo_start(&g_mo_page, (float)GFX_W, 0.0f, MO_MEDIUM, MO_EASE_OUT, t);
                    while (g_mo_page.on) SEQ_SNAP((int)lroundf(mo_value(&g_mo_page, t)), 30);
                }
            }
#ifdef U60_PET_H
            /* pixel cat scenes: pet-home, pet-lock, pet-charge, pet-speed, pet-lost */
            st.plugged = 0; st.charging = 0; st.registered = 1; st.airplane_mode = 0;
            st.st_running = 0; st.st_phase = 0; st.lost_active = 0; st.lost_locknote = 0;
            g_screen_wake_ms = t;
            if (!strcmp(seq, "pet-home")) {
                nv.page = 1;
                st.rx_bps = 0; st.tx_bps = 0;
                for (int k = 0; k < 13; k++) SEQ_SNAP(0, 110);                 /* stretch after wake */
                for (int k = 0; k < 20; k++) SEQ_SNAP(0, 130);                 /* idle */
                st.rx_bps = 2400000; st.tx_bps = 310000;
                for (int k = 0; k < 16; k++) SEQ_SNAP(0, 125);                 /* walk */
                st.rx_bps = 48600000; st.tx_bps = 6200000;
                for (int k = 0; k < 24; k++) SEQ_SNAP(0, 75);                  /* run */
                st.rx_bps = 0; st.tx_bps = 0; st.plugged = 1; st.charging = 1;
                for (int k = 0; k < 14; k++) SEQ_SNAP(0, 150);                 /* lies down on the charger */
                st.plugged = 0; st.charging = 0; g_pet.sms_until = t + 2200u;
                for (int k = 0; k < 12; k++) SEQ_SNAP(0, 180);                 /* new SMS */
                st.registered = 0;
                for (int k = 0; k < 6; k++) SEQ_SNAP(0, 450);                  /* no signal */
                st.registered = 1; st.airplane_mode = 1;
                for (int k = 0; k < 10; k++) SEQ_SNAP(0, 300);                 /* asleep (night / airplane) */
            } else if (!strcmp(seq, "pet-lock")) {
                nv.in_cover = 1; nv.cover_y = 0.0f; nv.cover_anim = 0;
                for (int k = 0; k < 125; k++) SEQ_SNAP(0, 110);
            } else if (!strcmp(seq, "pet-charge")) {
                nv.in_cover = 1; nv.cover_y = 0.0f; nv.cover_anim = 0;
                st.plugged = 1; st.charging = 1; st.bat_pct = 62;
                for (int k = 0; k < 44; k++) { if (k % 11 == 10) st.bat_pct++; SEQ_SNAP(0, 150); }
            } else if (!strcmp(seq, "pet-speed")) {
                nv.subpage = SUB_SPEEDTEST; nv.scroll_y = 0;
                st.st_mode = 0; st.st_dur = 5; st.st_running = 1; st.st_phase = 1; st.st_start_ms = t;
                st.st_cur_mbps = 0; st.st_peak_mbps = 0; st.st_dl_mbps = 0; st.st_ul_mbps = 0;
                while ((uint32_t)(t - st.st_start_ms) < 11500u) {
                    uint32_t e = t - st.st_start_ms;
                    if (e >= 1500u) st.st_phase = (e < 6500u) ? 2 : 3;
                    if (st.st_phase == 2) st.st_cur_mbps = 412.0 * (1.0 - exp(-(double)(e - 1500u) / 900.0));
                    else if (st.st_phase == 3) { st.st_dl_mbps = 398.6; st.st_cur_mbps = 61.0 * (1.0 - exp(-(double)(e - 6500u) / 700.0)); }
                    if (st.st_cur_mbps > st.st_peak_mbps) st.st_peak_mbps = st.st_cur_mbps;
                    SEQ_SNAP(0, 80);
                }
                st.st_running = 0; st.st_phase = 4; st.st_ul_mbps = 58.2; st.st_cur_mbps = 58.2;
                st.st_ping_ms = 23.0; st.st_jitter_ms = 2.4;
                for (int k = 0; k < 18; k++) SEQ_SNAP(0, 180);
                SEQ_SNAP(0, 1200);
            } else if (!strcmp(seq, "pet-lost")) {
                nv.in_cover = 1; nv.cover_y = 0.0f; nv.cover_anim = 0;
                st.lost_active = 1; st.lost_locknote = 1;
                snprintf(st.lost_note, sizeof(st.lost_note), "%s", "拾到请联系 138 0013 8000（微信同号），必有酬谢，谢谢！");
                for (int k = 0; k < 40; k++) SEQ_SNAP(0, 180);
            }
#endif
            if (idx) fclose(idx);
            gfx_fonts_close();
            return 0;
        }
"""+old,1)
open(d+'/src/ui_main.c','w',encoding='utf-8').write(u)
