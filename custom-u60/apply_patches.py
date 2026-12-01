#!/usr/bin/env python3
"""
Custom U60 Pro OpenWrt 25.12.6 Patcher (Zero-Conflict Build-Time Overlay)
Applies:
  1. Required OpenWrt config packages (unshare, dropbearconvert, zh-tw i18n)
  2. Ported Liquid Glass Theme for OpenWrt 25.12 LuCI (ucode) as default theme
  3. Trilingual i18n (EN / zh-CN / zh-TW) for Cellular & Modem (luci-app-u60)
  4. Full 2-level OpenClash multi-group touchscreen UI (YAML order + provider delay fix)
  5. Mobile /u60/ YAML group order + URLTest/Fallback cards
  6. OpenClash TPROXY table 354 fix (192.168.0.0/24 instead of /16 for Home VPN)
"""
import os
import re
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERLAY = ROOT / "rootfs-overlay"
CUSTOM_DIR = ROOT / "custom-u60"


def patch_config():
    cfg = ROOT / "configs" / "u60-b31-stage5.config"
    text = cfg.read_text(encoding="utf-8")
    want = [
        "CONFIG_PACKAGE_unshare",
        "CONFIG_PACKAGE_dropbearconvert",
        "CONFIG_PACKAGE_luci-i18n-base-zh-tw",
        "CONFIG_PACKAGE_luci-i18n-firewall-zh-tw",
        "CONFIG_PACKAGE_luci-i18n-package-manager-zh-tw",
        "CONFIG_PACKAGE_luci-i18n-ttyd-zh-tw",
    ]
    for pkg in want:
        disabled = f"# {pkg} is not set"
        enabled = f"{pkg}=y"
        if disabled in text:
            text = text.replace(disabled, enabled, 1)
        elif enabled not in text:
            text += f"\n{enabled}\n"
    cfg.write_text(text, encoding="utf-8")
    print("[OK] Patched configs/u60-b31-stage5.config (unshare, dropbearconvert, zh-tw i18n)")


def install_liquid_theme():
    tar_path = CUSTOM_DIR / "liquid-theme.tar.gz"
    assert tar_path.is_file(), f"Missing {tar_path}"
    with tarfile.open(tar_path, "r:gz") as tf:
        tf.extractall(OVERLAY)
    uci_def = OVERLAY / "etc" / "uci-defaults" / "30_luci-theme-liquid"
    if uci_def.exists():
        os.chmod(uci_def, 0o755)

    # Also set default theme to Liquid in rootfs-overlay/etc/config/luci if present
    luci_cfg = OVERLAY / "etc" / "config" / "luci"
    if luci_cfg.is_file():
        s = luci_cfg.read_text(encoding="utf-8")
        s = re.sub(r"option mediaurlbase '[^']*'", "option mediaurlbase '/luci-static/liquid'", s)
        if "option Liquid" not in s:
            s = re.sub(r"(config internal themes\s*)", r"\1\toption Liquid '/luci-static/liquid'\n", s, count=1)
        luci_cfg.write_text(s, encoding="utf-8")
    print("[OK] Installed OpenWrt 25.12 Liquid Glass Theme (set as default)")


def install_u60_i18n():
    # Create lightweight trilingual (EN / zh-CN / zh-TW) DOM translator for luci-app-u60
    js_path = OVERLAY / "www" / "luci-static" / "resources" / "u60-i18n.js"
    js_path.parent.mkdir(parents=True, exist_ok=True)
    i18n_js = r"""'use strict';
'require baseclass';

(function () {
	var EN_MAP = [
		['蜂窝与基带', 'Cellular & Modem'],
		['蜂窝状态总览', 'Cellular Overview'],
		['邻区信号监测', 'Neighbor Cells'],
		['网络制式与频段', 'Network & Bands'],
		['语音通话与 SIP', 'Voice & SIP'],
		['短信与工具', 'SMS & Tools'],
		['机身屏幕与移动端', 'Screen & Mobile UI'],
		['Wi-Fi 7 无线网络', 'Wi-Fi 7 Wireless'],
		['无线中继 (WISP)', 'Wireless Repeater (WISP)'],
		['同步基带状态', 'Sync Modem'],
		['承载服务质量等级', 'QoS Level'],
		['高优先级数据承载', 'High Priority Bearer'],
		['会话协商最大速率', 'Session-AMBR Max Rate'],
		['数据来源', 'Source'],
		['本周期已用流量', 'Cycle Data Used'],
		['今日已用', 'Today Used'],
		['不限额', 'Unlimited'],
		['参考信号接收功率', 'RSRP'],
		['信号与干扰加噪声比', 'SINR'],
		['参考信号接收质量', 'RSRQ'],
		['接收信号强度指示', 'RSSI'],
		['载波聚合状态', 'Carrier Aggregation'],
		['载波类型', 'Carrier'],
		['接入制式', 'RAT'],
		['工作频段', 'Band'],
		['频点', 'ARFCN'],
		['信道带宽', 'Bandwidth'],
		['主载波', 'Primary'],
		['辅载波', 'Secondary'],
		['设备信息', 'Device Info'],
		['电源与温控', 'Power & Thermal'],
		['调制解调器平台', 'Modem Platform'],
		['运营商标识', 'Carrier ID'],
		['设备识别码', 'Device IMEI'],
		['网络制式策略', 'Network Mode'],
		['仅 5G SA 独立组网', '5G SA Only'],
		['电源与供电状态', 'Power Status'],
		['电池供电', 'Battery'],
		['硬件温度监测', 'Thermal Monitor'],
		['处理器', 'CPU'],
		['基带射频', 'Modem RF'],
		['电池', 'Battery'],
		['机身触控屏常规设置', 'Touchscreen Settings'],
		['屏幕背光亮度', 'Screen Brightness'],
		['自动息屏时间', 'Auto Sleep'],
		['速率显示单位', 'Speed Unit'],
		['4 位数字锁屏密码', '4-Digit Lock PIN'],
		['启用锁屏时间与通知封面', 'Enable Lockscreen Cover'],
		['启用 4 位数字锁屏密码', 'Enable 4-Digit Lock PIN'],
		['息屏时支持双击屏幕唤醒', 'Double-Tap to Wake'],
		['状态栏显示电量百分比', 'Show Battery Percentage'],
		['保存屏幕常规设置', 'Save Screen Settings'],
		['实时下行 / 上行速率', 'Live DL / UL Speed'],
		['实时流量', 'Live Traffic'],
		['系统资源', 'System Resources'],
		['已发现设备', 'Connected Devices'],
		['活动连接', 'Active Connections'],
		['系统负载', 'System Load'],
		['运行时间', 'Uptime'],
		['无线网络', 'Wireless'],
		['网络接口', 'Interfaces'],
		['已连接', 'Connected'],
		['已开启', 'Enabled'],
		['已关闭', 'Disabled'],
		['已注册', 'Registered'],
		['良好', 'Good'],
		['优秀', 'Excellent'],
		['一般', 'Fair'],
		['较差', 'Poor'],
		['刷新', 'Refresh'],
		['保存并应用', 'Save & Apply'],
		['保存', 'Save'],
		['管理', 'Manage'],
		['未管理', 'Unmanaged'],
		['静态地址', 'Static'],
		['下载', 'Download'],
		['上传', 'Upload'],
		['内存', 'Memory'],
		['存储', 'Storage'],
		['温度', 'Temp'],
		['平均负载', 'Load Avg'],
		['正常', 'Normal']
	];

	var S2T_SRC = '窝带总览邻区监测制式频段语音话短信与机身屏移动端无线网继同步状态承载服务质量等级会话协商最大速率数据来周期已用流量限额参考号接收功率干扰噪声比强指示聚类型接入工作宽主辅设备电温控调制解调器平台运营标识码仅独立组电池压硬件处理射频常规设置背光自动息时间单数字锁密启通封面支持双击唤栏显百分比存实下上传资发现活动连载运时接口启闭注良优般差刷应静态址内储均正切换测延页题库壁纸开关闭锁小区解恢复默认';
	var S2T_DST = '窩帶總覽鄰區監測制式頻段語音話簡訊與機身屏移動端無線網繼同步狀態承載服務品質等級會話協商最大速率數據來週期已用流量限額參考號接收功率干擾雜訊比強指示聚類型接入工作寬主輔設備電溫控調變解調器平台營運標識碼僅獨立組電池壓硬體處理射頻常規設置背光自動息時間單數字鎖密啟通封面支援雙擊喚欄顯百分比存實下上傳資發現活動連載運時介面啟閉註良優般差刷應靜態址內儲均正切換測延頁題庫桌布開關閉鎖小區解恢復預設';
	var S2T_MAP = {};
	for (var i = 0; i < S2T_SRC.length && i < S2T_DST.length; i++) {
		S2T_MAP[S2T_SRC[i]] = S2T_DST[i];
	}

	function getLang() {
		var l = (window.L && L.env && L.env.lang) || document.documentElement.lang || 'en';
		return String(l).toLowerCase().replace('-', '_');
	}

	function translateText(txt, lang) {
		if (!txt || !/[\u4e00-\u9fff]/.test(txt)) return txt;
		if (lang === 'zh_cn') return txt;
		if (lang === 'zh_tw' || lang === 'zh_hk') {
			var out = txt.replace(/短信/g, '簡訊').replace(/默认/g, '預設').replace(/硬件/g, '硬體')
				.replace(/软件/g, '軟體').replace(/网络/g, '網路').replace(/内存/g, '記憶體')
				.replace(/信息/g, '資訊').replace(/质量/g, '品質').replace(/噪声/g, '雜訊')
				.replace(/支持/g, '支援').replace(/接口/g, '介面').replace(/菜单/g, '選單')
				.replace(/登录/g, '登入').replace(/壁纸/g, '桌布').replace(/屏幕/g, '螢幕');
			var res = '';
			for (var i = 0; i < out.length; i++) res += S2T_MAP[out[i]] || out[i];
			return res;
		}
		var en = txt;
		for (var j = 0; j < EN_MAP.length; j++) {
			if (en.indexOf(EN_MAP[j][0]) >= 0) en = en.split(EN_MAP[j][0]).join(EN_MAP[j][1]);
		}
		return en;
	}

	function walk(root, lang) {
		if (!root || lang === 'zh_cn') return;
		var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
		var node;
		while ((node = w.nextNode())) {
			var p = node.parentNode;
			if (!p || p.tagName === 'SCRIPT' || p.tagName === 'STYLE' || p.tagName === 'TEXTAREA') continue;
			var orig = node.nodeValue;
			var next = translateText(orig, lang);
			if (next !== orig) node.nodeValue = next;
		}
	}

	function init() {
		var lang = getLang();
		if (lang === 'zh_cn') return;
		walk(document.body, lang);
		if (window.MutationObserver) {
			var timer = null;
			new MutationObserver(function () {
				if (timer) return;
				timer = setTimeout(function () { timer = null; walk(document.body, lang); }, 60);
			}).observe(document.body, { childList: true, subtree: true });
		}
	}

	if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
	else init();
})();

return baseclass.extend({});
"""
    js_path.write_text(i18n_js, encoding="utf-8")

    # Auto-load u60-i18n from menu-liquid.js
    ml = OVERLAY / "www" / "luci-static" / "resources" / "menu-liquid.js"
    if ml.is_file():
        s = ml.read_text(encoding="utf-8")
        if "u60-i18n" not in s:
            s = s.replace("ui.menu.load()", "L.require('u60-i18n').catch(function () {});\n\t\tui.menu.load()", 1)
            ml.write_text(s, encoding="utf-8")

    print("[OK] Installed trilingual u60-i18n.js (EN / zh-CN / zh-TW)")


def patch_u60_ctl():
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")

    # 1. Prefer TW in oc_find_main_group
    s = s.replace("['默认代理', 'Proxy'", "['TW', '默认代理', 'Proxy'", 1)

    # 2. Replace build_oc_lcd_summary to support optional group arg, YAML GLOBAL.all order, all groups list, and proxy-providers delays
    old_fn = re.search(r"function build_oc_lcd_summary\(\)\s*\{.*?\n\}", s, re.S)
    assert old_fn, "Could not locate build_oc_lcd_summary() in u60-ctl"
    new_fn = """function build_oc_lcd_summary(req_grp) {
\tlet inf = oc_auth_info();
\tlet pid = sh('pidof clash clash_meta mihomo');
\tlet running = length(pid) > 0;
\tlet cfg_j = running ? (json(sh(`curl -sS -m 2 ${inf.hdr} http://127.0.0.1:${inf.port}/configs`) || '{}') || {}) : {};
\tlet prx_j = running ? (json(sh(`curl -sS -m 2 ${inf.hdr} http://127.0.0.1:${inf.port}/proxies`) || '{}') || {}) : {};
\tlet prx   = prx_j.proxies || {};
\tlet prov_j = running ? (json(sh(`curl -sS -m 2 ${inf.hdr} http://127.0.0.1:${inf.port}/providers/proxies`) || '{}') || {}) : {};
\tfor (let pk in keys(prov_j.providers || {})) {
\t\tfor (let pn in (prov_j.providers[pk]?.proxies || [])) {
\t\t\tif (pn && pn.name && !prx[pn.name]) prx[pn.name] = pn;
\t\t}
\t}
\tlet cur_mode = lc(cfg_j.mode || inf.mode || 'rule');
\tlet g_ord = (prx['GLOBAL'] && type(prx['GLOBAL'].all) == 'array') ? prx['GLOBAL'].all : [];
\tlet groups = [];
\tlet seen = {};
\tfor (let gn in g_ord) {
\t\tif (length(groups) >= 48) break;
\t\tif (gn == 'GLOBAL' && cur_mode != 'global') continue;
\t\tlet gobj = prx[gn];
\t\tif (gobj && (gobj.type == 'Selector' || gobj.type == 'URLTest' || gobj.type == 'Fallback') && type(gobj.all) == 'array') {
\t\t\tpush(groups, { name: '' + gn, now: '' + (gobj.now || '') });
\t\t\tseen[gn] = 1;
\t\t}
\t}
\tfor (let k in keys(prx)) {
\t\tif (length(groups) >= 48) break;
\t\tif (seen[k] || (k == 'GLOBAL' && cur_mode != 'global')) continue;
\t\tlet gobj = prx[k];
\t\tif (gobj && (gobj.type == 'Selector' || gobj.type == 'URLTest' || gobj.type == 'Fallback') && type(gobj.all) == 'array') {
\t\t\tpush(groups, { name: '' + k, now: '' + (gobj.now || '') });
\t\t}
\t}
\tlet grp_name = (req_grp && prx[req_grp] && type(prx[req_grp].all) == 'array') ? req_grp : oc_find_main_group(prx);
\tif (!grp_name && length(groups) > 0) grp_name = groups[0].name;
\tif (!grp_name && prx['GLOBAL'] && type(prx['GLOBAL'].all) == 'array') grp_name = 'GLOBAL';
\tlet grp = grp_name ? prx[grp_name] : null;
\tlet nodes = [];
\tif (grp && type(grp.all) == 'array') {
\t\tfor (let nm in grp.all) {
\t\t\tif (length(nodes) >= 32) break;
\t\t\tlet nobj = prx[nm] || {};
\t\t\tlet hist = (type(nobj.history) == 'array') ? nobj.history : [];
\t\t\tlet dly = (length(hist) > 0) ? int(hist[length(hist) - 1]?.delay || 0) : 0;
\t\t\tpush(nodes, { name: '' + nm, delay: dly });
\t\t}
\t}
\tlet sel_now = (grp && grp.now) ? ('' + grp.now) : '';
\treturn {
\t\tok: true,
\t\trunning,
\t\tmode: cur_mode,
\t\tgroup: grp_name || 'TW',
\t\tnow: sel_now,
\t\tgroups,
\t\tnodes
\t};
}"""
    s = s[:old_fn.start()] + new_fn + s[old_fn.end():]

    # 3. Pass ARGV[1] to oc-lcd-summary
    s = s.replace(
        "print(sprintf('%J\\n', build_oc_lcd_summary()));",
        "print(sprintf('%J\\n', build_oc_lcd_summary(ARGV[1] || '')));",
        1,
    )

    # 4. Update oc-delay to fallback to /providers/proxies/.../healthcheck
    t_delay = "\tlet res = sh(`curl -sS -m 5 ${inf.hdr} \"http://127.0.0.1:${inf.port}/proxies/${enc}/delay?timeout=4000&url=http%3A%2F%2Fwww.gstatic.com%2Fgenerate_204\"`);"
    assert t_delay in s, "Could not locate oc-delay curl in u60-ctl"
    s = s.replace(
        t_delay,
        t_delay + "\n\tif (!res || index(res, '\"delay\"') < 0) { let pj = json(sh(`curl -sS -m 2 ${inf.hdr} http://127.0.0.1:${inf.port}/providers/proxies`) || '{}') || {}; for (let pk in keys(pj.providers || {})) { let r2 = sh(`curl -sS -m 5 ${inf.hdr} \"http://127.0.0.1:${inf.port}/providers/proxies/${url_enc(pk)}/${enc}/healthcheck?timeout=4000&url=http%3A%2F%2Fwww.gstatic.com%2Fgenerate_204\"`); if (r2 && index(r2, '\"delay\"') >= 0) { res = r2; break; } } }",
        1,
    )

    # 5. Update oc-delay-all to accept ARGV[1] group and call /group/{grp}/delay
    s = s.replace(
        "let sum = build_oc_lcd_summary();",
        "let req_g = ARGV[1] || '';\n\tlet sum = build_oc_lcd_summary(req_g);",
        1,
    )
    s = s.replace(
        "\t\tlet batch = [];",
        "\t\tsh(`curl -sS -m 5 ${inf.hdr} \"http://127.0.0.1:${inf.port}/group/${url_enc(sum.group)}/delay?timeout=3500&url=http%3A%2F%2Fwww.gstatic.com%2Fgenerate_204\" >/dev/null 2>&1`);\n\t\tlet batch = [];",
        1,
    )
    s = s.replace(
        "\t\tsum = build_oc_lcd_summary();",
        "\t\tsum = build_oc_lcd_summary(req_g);",
        1,
    )

    ctl.write_text(s, encoding="utf-8")
    print("[OK] Patched rootfs-overlay/usr/bin/u60-ctl (multi-group YAML order + provider delays)")


def patch_mobile_app_js():
    app = OVERLAY / "www" / "u60" / "app.js"
    s = app.read_text(encoding="utf-8")
    s = s.replace(
        "p.type === 'Selector'",
        "['Selector','URLTest','Fallback'].includes(p.type)",
        1,
    )
    old_rank = "const rank = (nm) => nm === '默认代理' ? 0 : (nm === 'Proxy' || nm === '节点选择' ? 1 : (nm === 'GLOBAL' ? 99 : 10));"
    assert old_rank in s, "Could not locate rank sort in /www/u60/app.js"
    s = s.replace(
        old_rank,
        "const gOrd = (od.proxies && od.proxies.GLOBAL && Array.isArray(od.proxies.GLOBAL.all)) ? od.proxies.GLOBAL.all : []; const rank = (nm) => { const i = gOrd.indexOf(nm); return i < 0 ? 9999 : i; };",
        1,
    )
    app.write_text(s, encoding="utf-8")
    print("[OK] Patched rootfs-overlay/www/u60/app.js (YAML order + URLTest/Fallback)")


def patch_tproxy_table354():
    fw = OVERLAY / "etc" / "openclash" / "custom" / "openclash_custom_firewall_rules.sh"
    s = fw.read_text(encoding="utf-8")
    if "del throw 192.168.0.0/16" not in s:
        s = re.sub(
            r"\nexit 0\s*$",
            '\nip route del throw 192.168.0.0/16 table "$PROXY_ROUTE_TABLE" 2>/dev/null || true\n'
            'ip route replace throw 192.168.0.0/24 table "$PROXY_ROUTE_TABLE" 2>/dev/null || true\n'
            'exit 0\n',
            s,
        )
        fw.write_text(s, encoding="utf-8")
    print("[OK] Patched openclash_custom_firewall_rules.sh (table 354 throw 192.168.0.0/24)")


def patch_native_screen():
    # 1. native-screen/include/state.h
    sh = ROOT / "native-screen" / "include" / "state.h"
    s = sh.read_text(encoding="utf-8")
    assert "#define MAX_OC_NODES" in s
    s = s.replace("#define MAX_OC_NODES  32", "#define MAX_OC_NODES  32\n#define MAX_OC_GROUPS 48", 1)
    s = s.replace(
        "    int  oc_node_n;",
        "    int  oc_node_n;\n    char oc_groups[MAX_OC_GROUPS][32];\n    char oc_group_now[MAX_OC_GROUPS][40];\n    int  oc_group_n;\n    int  oc_in_group;",
        1,
    )
    s = s.replace(
        "void state_act_oc_test_delays(const u60_state_t *s);",
        "void state_act_oc_test_delays(const u60_state_t *s);\nvoid state_act_oc_open_group(u60_state_t *s, const char *grp);",
        1,
    )
    sh.write_text(s, encoding="utf-8")

    # 2. native-screen/src/state.c
    sc = ROOT / "native-screen" / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    s = s.replace(
        '#define OC_CACHE     "/tmp/u60-scr-oc.json"',
        '#define OC_CACHE     "/tmp/u60-scr-oc.json"\nstatic char g_oc_active_grp[32] = "";',
        1,
    )
    parse_anchor = '    char nodes_arr[8192];\n    if (json_get(buf, "nodes", nodes_arr, sizeof(nodes_arr))) {'
    assert parse_anchor in s, "Could not locate parse_oc_cache anchor in state.c"
    grp_parse = """    char grps_arr[8192];
    if (json_get(buf, "groups", grps_arr, sizeof(grps_arr))) {
        s->oc_group_n = 0;
        const char *gp = grps_arr;
        const char *glim = grps_arr + strlen(grps_arr);
        while (s->oc_group_n < MAX_OC_GROUPS && (gp = next_obj(gp, glim)) != NULL) {
            const char *ge = find_obj_end(gp);
            if (!ge) break;
            char gitem[256];
            size_t gl = (size_t)(ge - gp + 1);
            if (gl >= sizeof(gitem)) gl = sizeof(gitem) - 1;
            memcpy(gitem, gp, gl);
            gitem[gl] = 0;
            if (json_get(gitem, "name", s->oc_groups[s->oc_group_n], sizeof(s->oc_groups[0])) &&
                s->oc_groups[s->oc_group_n][0]) {
                s->oc_group_now[s->oc_group_n][0] = 0;
                json_get(gitem, "now", s->oc_group_now[s->oc_group_n], sizeof(s->oc_group_now[0]));
                s->oc_group_n++;
            }
            gp = ge + 1;
        }
    }
""" + parse_anchor
    s = s.replace(parse_anchor, grp_parse, 1)

    old_req = 'void state_request_oc_refresh(void)\n{\n    run_bg("/usr/bin/u60-ctl oc-lcd-summary > " OC_CACHE ".tmp && mv " OC_CACHE ".tmp " OC_CACHE);\n}'
    assert old_req in s, "Could not locate state_request_oc_refresh in state.c"
    new_req = """void state_request_oc_refresh(void)
{
    if (g_oc_active_grp[0]) {
        char sq_g[96], cmd[256];
        shell_sq_escape(sq_g, sizeof(sq_g), g_oc_active_grp);
        snprintf(cmd, sizeof(cmd), "/usr/bin/u60-ctl oc-lcd-summary %s > %s.tmp && mv %s.tmp %s",
                 sq_g, OC_CACHE, OC_CACHE, OC_CACHE);
        run_bg(cmd);
    } else {
        run_bg("/usr/bin/u60-ctl oc-lcd-summary > " OC_CACHE ".tmp && mv " OC_CACHE ".tmp " OC_CACHE);
    }
}"""
    s = s.replace(old_req, new_req, 1)

    old_sel = '    snprintf(cmd, sizeof(cmd),\n             "/usr/bin/u60-ctl oc-select %s %s && /usr/bin/u60-ctl oc-lcd-summary > %s.tmp && mv %s.tmp %s",\n             sq_grp, sq_node, OC_CACHE, OC_CACHE, OC_CACHE);'
    assert old_sel in s, "Could not locate state_act_oc_select in state.c"
    s = s.replace(
        old_sel,
        '    snprintf(cmd, sizeof(cmd),\n             "/usr/bin/u60-ctl oc-select %s %s && /usr/bin/u60-ctl oc-lcd-summary %s > %s.tmp && mv %s.tmp %s",\n             sq_grp, sq_node, sq_grp, OC_CACHE, OC_CACHE, OC_CACHE);',
        1,
    )

    old_test = 'void state_act_oc_test_delays(const u60_state_t *s)\n{\n    (void)s;\n    run_bg("/usr/bin/u60-ctl oc-delay-all > " OC_CACHE ".tmp && mv " OC_CACHE ".tmp " OC_CACHE);\n}'
    assert old_test in s, "Could not locate state_act_oc_test_delays in state.c"
    new_test = """void state_act_oc_test_delays(const u60_state_t *s)
{
    if (s && s->oc_group[0]) {
        char sq_g[96], cmd[256];
        shell_sq_escape(sq_g, sizeof(sq_g), s->oc_group);
        snprintf(cmd, sizeof(cmd), "/usr/bin/u60-ctl oc-delay-all %s > %s.tmp && mv %s.tmp %s",
                 sq_g, OC_CACHE, OC_CACHE, OC_CACHE);
        run_bg(cmd);
    } else {
        run_bg("/usr/bin/u60-ctl oc-delay-all > " OC_CACHE ".tmp && mv " OC_CACHE ".tmp " OC_CACHE);
    }
}

void state_act_oc_open_group(u60_state_t *s, const char *grp)
{
    if (!s || !grp || !grp[0]) return;
    snprintf(s->oc_group, sizeof(s->oc_group), "%s", grp);
    snprintf(g_oc_active_grp, sizeof(g_oc_active_grp), "%s", grp);
    s->oc_in_group = 1;
    char sq_g[96], cmd[256];
    shell_sq_escape(sq_g, sizeof(sq_g), grp);
    snprintf(cmd, sizeof(cmd), "/usr/bin/u60-ctl oc-lcd-summary %s > %s.tmp && mv %s.tmp %s",
             sq_g, OC_CACHE, OC_CACHE, OC_CACHE);
    run_bg(cmd);
}"""
    s = s.replace(old_test, new_test, 1)
    sc.write_text(s, encoding="utf-8")

    # 3. native-screen/src/ui_main.c
    um = ROOT / "native-screen" / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    assert "ACT_OC_TEST," in s
    s = s.replace("ACT_OC_TEST,", "ACT_OC_TEST,\n    ACT_OC_GROUP,\n    ACT_OC_GRP_BACK,", 1)

    old_loop = """    for (int i = 0; i < s->oc_node_n; i++) {
        int sel = !strcmp(s->oc_now, s->oc_nodes[i]);
        gfx_glass_card(g, 10, y, 300, 44, 12, sel);
        gfx_disc(g, 24.0f, (float)(y + 22), 3.5f, sel ? RGB(96, 165, 250) : th->txt_muted, sel ? 255 : 80);
        utf8_fit_px(buf, sizeof(buf), s->oc_nodes[i], FONT_UI, 13, 206);
        gfx_text_vcenter(g, FONT_UI, 13, 36, y + 22, buf, th->txt_main, 255, ALIGN_LEFT);
        if (s->oc_delays[i] > 0) {
            snprintf(buf, sizeof(buf), "%d ms", s->oc_delays[i]);
            gfx_col_t dc = s->oc_delays[i] < 150 ? th->ok : (s->oc_delays[i] < 350 ? th->warn : th->bad);
            gfx_text_vcenter(g, FONT_NUM, 13, 296, y + 22, buf, dc, 255, ALIGN_RIGHT);
        } else {
            gfx_text_vcenter(g, FONT_UI, 11, 296, y + 22, "--", th->txt_muted, 180, ALIGN_RIGHT);
        }
        gfx_hit_add(g, 10, y, 300, 44, ACT_OC_NODE, i);
        y += 50;
    }"""
    assert old_loop in s, "Could not locate draw_sub_openclash node loop in ui_main.c"
    new_loop = """    if (!s->oc_in_group && s->oc_group_n > 0) {
        for (int i = 0; i < s->oc_group_n; i++) {
            gfx_glass_card(g, 10, y, 300, 46, 12, 0);
            utf8_fit_px(buf, sizeof(buf), s->oc_groups[i], FONT_UI, 13, 132);
            gfx_text_vcenter(g, FONT_UI, 13, 22, y + 23, buf, th->txt_main, 255, ALIGN_LEFT);
            utf8_fit_px(buf, sizeof(buf), s->oc_group_now[i][0] ? s->oc_group_now[i] : "--", FONT_UI, 11, 128);
            gfx_text_vcenter(g, FONT_UI, 11, 286, y + 23, buf, RGB(96, 165, 250), 235, ALIGN_RIGHT);
            gfx_text_vcenter(g, FONT_UI, 13, 298, y + 23, ">", th->txt_muted, 190, ALIGN_RIGHT);
            gfx_hit_add(g, 10, y, 300, 46, ACT_OC_GROUP, i);
            y += 52;
        }
    } else {
        if (s->oc_group_n > 0) {
            gfx_glass_card(g, 10, y, 300, 38, 11, 1);
            snprintf(buf, sizeof(buf), "< %s", s->oc_group[0] ? s->oc_group : "OpenClash");
            gfx_text_vcenter(g, FONT_UI, 13, 22, y + 19, buf, RGB(118, 182, 255), 255, ALIGN_LEFT);
            gfx_text_vcenter(g, FONT_UI, 11, 296, y + 19, "全部策略组", th->txt_sub, 210, ALIGN_RIGHT);
            gfx_hit_add(g, 10, y, 300, 38, ACT_OC_GRP_BACK, 0);
            y += 44;
        }
        for (int i = 0; i < s->oc_node_n; i++) {
            int sel = !strcmp(s->oc_now, s->oc_nodes[i]);
            gfx_glass_card(g, 10, y, 300, 44, 12, sel);
            gfx_disc(g, 24.0f, (float)(y + 22), 3.5f, sel ? RGB(96, 165, 250) : th->txt_muted, sel ? 255 : 80);
            utf8_fit_px(buf, sizeof(buf), s->oc_nodes[i], FONT_UI, 13, 206);
            gfx_text_vcenter(g, FONT_UI, 13, 36, y + 22, buf, th->txt_main, 255, ALIGN_LEFT);
            if (s->oc_delays[i] > 0) {
                snprintf(buf, sizeof(buf), "%d ms", s->oc_delays[i]);
                gfx_col_t dc = s->oc_delays[i] < 150 ? th->ok : (s->oc_delays[i] < 350 ? th->warn : th->bad);
                gfx_text_vcenter(g, FONT_NUM, 13, 296, y + 22, buf, dc, 255, ALIGN_RIGHT);
            } else {
                gfx_text_vcenter(g, FONT_UI, 11, 296, y + 22, "--", th->txt_muted, 180, ALIGN_RIGHT);
            }
            gfx_hit_add(g, 10, y, 300, 44, ACT_OC_NODE, i);
            y += 50;
        }
    }"""
    s = s.replace(old_loop, new_loop, 1)

    old_act = """    case ACT_OC_TEST:
        state_act_oc_test_delays(s);
        show_toast(nv, "正在测试节点延迟...", now_ms);
        break;"""
    assert old_act in s, "Could not locate ACT_OC_TEST case in ui_main.c"
    new_act = old_act + """
    case ACT_OC_GROUP:
        if (param >= 0 && param < s->oc_group_n) {
            state_act_oc_open_group(s, s->oc_groups[param]);
        }
        break;
    case ACT_OC_GRP_BACK:
        s->oc_in_group = 0;
        break;"""
    s = s.replace(old_act, new_act, 1)
    um.write_text(s, encoding="utf-8")
    print("[OK] Patched native-screen (full 2-level OpenClash multi-group UI)")


if __name__ == "__main__":
    patch_config()
    install_liquid_theme()
    install_u60_i18n()
    patch_u60_ctl()
    patch_mobile_app_js()
    patch_tproxy_table354()
    patch_native_screen()
    print("=== All custom U60 Pro patches applied cleanly! ===")
