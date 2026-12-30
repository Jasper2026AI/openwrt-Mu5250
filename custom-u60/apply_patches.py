#!/usr/bin/env python3
"""
Custom U60 Pro OpenWrt 25.12.6 Patcher (v6 — Zero-Conflict Build-Time Overlay)
Applies:
  1. Required OpenWrt config packages (unshare, dropbearconvert, zh-tw i18n)
  2. Liquid Glass Theme v5 (default theme, polished Login, Overview water-drop logo,
     Customize dashboard iOS switch fix, v4 full-site layout polish)
  3. Zero-flicker source-level trilingual i18n (zh_cn / zh_tw / en) for LuCI u60 views
     + native OpenWrt .lmo catalogs for sidebar menu & Overview
  4. Full 2-level OpenClash multi-group touchscreen UI (YAML order + provider delay fix)
  5. Independent trilingual LCD UI (简体中文 / 繁體中文 / English) with FT glyph fallback
  6. Mobile /u60/ trilingual switcher + collapsible/expandable OpenClash proxy groups
  7. OpenClash TPROXY table 354 fix (192.168.0.0/24 instead of /16 for Home VPN)
  8. In-place upgrade script fix (auto-detect 25.12 + unique build version directory)
  9. SMS / user data is never translated (LuCI, /u60/ mobile console, LCD) and the
     shared i18n-en-extra.json phrase table keeps English mode free of Chinese text
 10. LCD polish: two-tap SMS delete, English labels that fit their boxes, editable
     latency-test targets (LuCI Tools page), English exit-IP geolocation
 11. Obsidian accent LCD themes (ids 64..69) + Liquid Glass (70) with theme-tinted controls
 12. Lock screen styles (rings / capsules / cards / speed / minimal)
 13. LuCI eSIM page header card readable on dark themes
 14. Online update (OTA): check GitHub Releases, notify, install from the LCD / LuCI / mobile UI
 15. Liquid Glass look: LCD theme 70 (specular glass cards), /u60/ glass layer, LuCI theme refinement
 16. Small fixes for upstream text the translators cannot reach (e.g. /u60/ HSR badge)
 17. Lost-device alerts: lock-screen Lost & Found note, SIM / power-on / battery alerts,
     lost mode with location reports, SMS commands (LCD / LuCI / mobile)
 18. SIM lock: SIM PIN (enable / change / unlock at boot / PUK) and SIM binding
 19. LCD PIN pads: rounded backspace glyph
 20. (retired: the 5 GHz HT40 flag fix is upstream since 8e6c7b1)
 21. Lock screen: no deleting notifications while the screen PIN is on
 22. DHCP: dhcp.lan.force=1 so Wi-Fi clients get an address right after boot
"""
import os
import re
import shutil
import struct
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERLAY = ROOT / "rootfs-overlay"
CUSTOM_DIR = ROOT / "custom-u60"


# ---------------------------------------------------------------------------
# Pure-Python OpenWrt LuCI .lmo compiler (SuperFastHash, verified bit-for-bit)
# ---------------------------------------------------------------------------
def _sfh_hash(data: bytes) -> int:
    length = len(data)
    if length == 0:
        return 0
    h = length & 0xFFFFFFFF
    rem = length & 3
    n = length >> 2
    i = 0
    while n > 0:
        n -= 1
        lo = data[i] | (data[i + 1] << 8)
        hi = data[i + 2] | (data[i + 3] << 8)
        h = (h + lo) & 0xFFFFFFFF
        tmp = (((hi << 11) & 0xFFFFFFFF) ^ h) & 0xFFFFFFFF
        h = (((h << 16) & 0xFFFFFFFF) ^ tmp) & 0xFFFFFFFF
        h = (h + (h >> 11)) & 0xFFFFFFFF
        i += 4
    if rem == 3:
        h = (h + (data[i] | (data[i + 1] << 8))) & 0xFFFFFFFF
        h = (h ^ ((h << 16) & 0xFFFFFFFF)) & 0xFFFFFFFF
        sb = data[i + 2] - 256 if data[i + 2] >= 128 else data[i + 2]
        h = (h ^ (((sb & 0xFFFFFFFF) << 18) & 0xFFFFFFFF)) & 0xFFFFFFFF
        h = (h + (h >> 11)) & 0xFFFFFFFF
    elif rem == 2:
        h = (h + (data[i] | (data[i + 1] << 8))) & 0xFFFFFFFF
        h = (h ^ ((h << 11) & 0xFFFFFFFF)) & 0xFFFFFFFF
        h = (h + (h >> 17)) & 0xFFFFFFFF
    elif rem == 1:
        sb = data[i] - 256 if data[i] >= 128 else data[i]
        h = (h + (sb & 0xFFFFFFFF)) & 0xFFFFFFFF
        h = (h ^ ((h << 10) & 0xFFFFFFFF)) & 0xFFFFFFFF
        h = (h + (h >> 1)) & 0xFFFFFFFF
    h = (h ^ ((h << 3) & 0xFFFFFFFF)) & 0xFFFFFFFF
    h = (h + (h >> 5)) & 0xFFFFFFFF
    h = (h ^ ((h << 4) & 0xFFFFFFFF)) & 0xFFFFFFFF
    h = (h + (h >> 17)) & 0xFFFFFFFF
    h = (h ^ ((h << 25) & 0xFFFFFFFF)) & 0xFFFFFFFF
    h = (h + (h >> 6)) & 0xFFFFFFFF
    return h


def write_lmo(path: Path, mapping: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = bytearray()
    entries = []
    for k, v in mapping.items():
        kb = k.encode("utf-8")
        vb = v.encode("utf-8")
        off = len(blob)
        blob.extend(vb)
        pad = (4 - (len(vb) % 4)) % 4
        if pad:
            blob.extend(b"\x00" * pad)
        entries.append((_sfh_hash(kb), _sfh_hash(vb), off, len(vb)))
    entries.sort(key=lambda e: e[0])
    idx_off = len(blob)
    for kh, vh, off, vlen in entries:
        blob.extend(struct.pack(">IIII", kh, vh, off, vlen))
    blob.extend(struct.pack(">I", idx_off))
    path.write_bytes(bytes(blob))


def load_en_extra():
    """Shared zh-CN -> English phrase table (custom-u60/i18n-en-extra.json) used by the
    LuCI views, the /u60/ mobile console and the LCD so English mode shows no Chinese."""
    import json
    f = CUSTOM_DIR / "i18n-en-extra.json"
    if not f.is_file():
        return []
    return [(a, b) for a, b in json.loads(f.read_text(encoding="utf-8")) if a and a != b]


# ---------------------------------------------------------------------------
# 1. OpenWrt build config packages
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# 2. Liquid Glass Theme v5 + Overview Water-Drop Icon
# ---------------------------------------------------------------------------
def install_liquid_theme():
    tar_path = CUSTOM_DIR / "liquid-theme.tar.gz"
    assert tar_path.is_file(), f"Missing {tar_path}"
    with tarfile.open(tar_path, "r:gz") as tf:
        tf.extractall(OVERLAY)
    uci_def = OVERLAY / "etc" / "uci-defaults" / "30_luci-theme-liquid"
    run_num = os.environ.get("GITHUB_RUN_NUMBER", "custom")
    if uci_def.exists():
        u_txt = uci_def.read_text(encoding="utf-8")
        # Auto-bump LuCI revision in version.uc on first boot so browsers never serve stale JS/CSS across builds
        bump = f"\nsed -i \"s/revision = '/revision = 'b{run_num}-/\" /usr/share/ucode/luci/version.uc 2>/dev/null || true\n"
        if "version.uc" not in u_txt:
            u_txt = u_txt.replace("exit 0", bump + "exit 0", 1)
            uci_def.write_text(u_txt, encoding="utf-8")
        os.chmod(uci_def, 0o755)

    # Set default theme to Liquid in rootfs-overlay/etc/config/luci
    luci_cfg = OVERLAY / "etc" / "config" / "luci"
    if luci_cfg.is_file():
        s = luci_cfg.read_text(encoding="utf-8")
        s = re.sub(r"option mediaurlbase '[^']*'", "option mediaurlbase '/luci-static/liquid'", s)
        # LuCI opens in English (the LCD and /u60/ keep their own language switches)
        s = re.sub(r"option lang '[^']*'", "option lang 'en'", s)
        if "option Liquid" not in s:
            s = re.sub(r"(config internal themes\s*)", r"\1\toption Liquid '/luci-static/liquid'\n", s, count=1)
        luci_cfg.write_text(s, encoding="utf-8")

    # Replace Overview hero logo with Liquid water-drop SVG when Liquid theme is active
    cd = OVERLAY / "www" / "luci-static" / "carbon" / "carbon-dash.js"
    if cd.is_file():
        s = cd.read_text(encoding="utf-8")
        old_logo = "const logo = C.logo = () => LOGO.replace(/\\bcb-logo-/g, 'cb-h' + (++logoSeq) + '-');"
        assert old_logo in s, "Could not locate C.logo in carbon-dash.js"
        lq_svg = (
            "'<svg viewBox=\"0 0 32 32\" aria-hidden=\"true\">"
            "<rect x=\"1\" y=\"1\" width=\"30\" height=\"30\" rx=\"9\" class=\"lq-brand-tile\"/>"
            "<path d=\"M16 5.5C16 5.5 9 13.6 9 18.8a7 7 0 0 0 14 0C23 13.6 16 5.5 16 5.5z\" class=\"lq-brand-drop\"/>"
            "<path d=\"M12.6 19.4a3.6 3.6 0 0 0 2.6 3.2\" class=\"lq-brand-shine\"/></svg>'"
        )
        new_logo = (
            "const logo = C.logo = () => (document.body && document.body.classList.contains('lq')) ? "
            + lq_svg
            + " : LOGO.replace(/\\bcb-logo-/g, 'cb-h' + (++logoSeq) + '-');"
        )
        s = s.replace(old_logo, new_logo, 1)
        cd.write_text(s, encoding="utf-8")

    assert (OVERLAY / "www" / "luci-static" / "liquid" / "lq.css").is_file(), "Missing lq.css in liquid-theme.tar.gz!"
    print("[OK] Installed Liquid Glass Theme v5 (default theme, polished Login, Overview drop icon, Customize fix)")


# ---------------------------------------------------------------------------
# 3. Source-Level Zero-Flicker Trilingual i18n (LuCI u60 views + .lmo)
# ---------------------------------------------------------------------------
def install_u60_i18n():
    # 3a. Update luci-app-u60.json menu titles to English (translated natively via .lmo)
    menu_json = OVERLAY / "usr" / "share" / "luci" / "menu.d" / "luci-app-u60.json"
    if menu_json.is_file():
        s = menu_json.read_text(encoding="utf-8")
        menu_map = [
            ("蜂窝与基带", "Cellular & Modem"),
            ("蜂窝状态总览", "Cellular Overview"),
            ("邻区信号监测", "Neighbor Cells"),
            ("邻区信号与信令", "Neighbor Cells & Signaling"),
            ("外插 eSIM 写卡", "eSIM Card Writer (External)"),
            ("双卡网络与频段", "Dual-SIM & Bands"),
            ("网络制式与频段", "Network & Bands"),
            ("语音通话与 SIP", "Voice & SIP"),
            ("短信与工具", "SMS & Tools"),
            ("机身屏幕与移动端", "Screen & Mobile UI"),
            ("Wi-Fi 7 无线网络", "Wi-Fi 7 Wireless"),
            ("无线中继 (WISP)", "Wireless Repeater (WISP)"),
            ("内核模块管理", "Kernel Modules"),
        ]
        for cn, en in menu_map:
            s = s.replace(f'"{cn}"', f'"{en}"')
        menu_json.write_text(s, encoding="utf-8")

    # 3b. Wrap U60 strings in argon-overview.js with native _() + EN carrier name + bust carbon-dash.js cache
    ao = OVERLAY / "www" / "luci-static" / "resources" / "argon-overview.js"
    run_num = os.environ.get("GITHUB_RUN_NUMBER", "custom")
    if ao.is_file():
        s = ao.read_text(encoding="utf-8")
        s = s.replace("'无线中继'", "_('Wireless Repeater')")
        s = s.replace("'5G 蜂窝网络'", "_('5G Cellular')")
        s = s.replace("'QMI 蜂窝网络'", "_('QMI Cellular')")
        s = s.replace("'5G 基带'", "_('5G Modem')")
        s = s.replace("'电池'", "_('Battery')")
        s = s.replace("'有线'", "_('Wired')")
        s = s.replace("'USB 有线设备'", "_('USB Wired')")
        # Translate Chinese carrier name in Overview Interfaces -> 5G when LuCI is in English
        s = s.replace(
            "mdm.operator_zh || mdm.operator || _('5G Cellular'),",
            "((resolveCarbonLang() === '' ? String(mdm.operator_zh || mdm.operator || '').replace('中国移动VIP服务','China Mobile VIP').replace('中国移动','China Mobile').replace('中国联通','China Unicom').replace('中国电信','China Telecom').replace('中国广电','China Broadnet') : (mdm.operator_zh || mdm.operator)) || _('5G Cellular')),",
            1,
        )
        s = s.replace(
            "const ver = encodeURIComponent((window.L && L.env && L.env.resource_version) || 'u60');",
            f"const ver = encodeURIComponent(((window.L && L.env && L.env.resource_version) || 'u60') + '-b{run_num}');",
            1,
        )
        ao.write_text(s, encoding="utf-8")

    # 3c. Patch view/system/flash.js Chinese strings to native English _()
    fl = OVERLAY / "www" / "luci-static" / "resources" / "view" / "system" / "flash.js"
    if fl.is_file():
        s = fl.read_text(encoding="utf-8")
        fl_map = [
            ("配置备份与分区保护", "Backup & Partition Protection"),
            ("操作", "Actions"),
            ("备份配置", "Backup Config"),
            ("生成并下载当前系统配置文件的 tar.gz 备份归档。", "Generate and download a tar.gz backup archive of current configuration files."),
            ("下载备份", "Download Backup"),
            ("恢复配置", "Restore Config"),
            ("上传此前生成的配置归档包以恢复系统设置。", "Upload a previously generated backup archive to restore settings."),
            ("恢复备份", "Restore Backup"),
            ("固件写入保护", "Firmware Write Protection"),
            ("分区状态", "Partition Status"),
            ("备份清单配置", "Backup File List"),
            ("定义生成备份归档时需要额外包含的目录与文件匹配规则。", "Define additional files and directories to include in backup archives."),
            ("原厂内核与基带分区只读保护已启用 · 90 秒启动看门狗回退机制已就绪", "Stock kernel & modem partition read-only guard active · 90s boot watchdog ready"),
        ]
        for cn, en in fl_map:
            s = s.replace(cn, en)
        s = re.sub(
            r"_\('本设备采用原厂签名内核 \(' \+ kernRel \+ '\) 与 /data/openwrt-custom 独立根文件系统架构运行（当前启动模式：' \+ bootMode \+ '）。为保护高通 SDX75 基带与签名引导分区，Web 端通用 sysupgrade 固件刷写已禁用。如需更新系统归档或切换至原厂系统，请通过终端执行 u60-bootctl status / stock。'\)",
            "_('Running on stock signed kernel (%s) with /data/openwrt-custom rootfs (boot mode: %s). Web sysupgrade is disabled to protect Snapdragon X75 modem & signed boot partitions. Use u60-bootctl status / stock in terminal to update or switch OS.').format(kernRel, bootMode)",
            s,
        )
        fl.write_text(s, encoding="utf-8")

    # 3d. Compile native LuCI .lmo catalogs (zh-cn & zh-tw) for menu + Overview + 15_u60 + flash.js
    zh_cn_map = {
        "Online Update": "在线更新",
        "Kernel Modules": "内核模块管理",
        "Speed Test": "网络测速",
        "Lost Device & SIM Lock": "防丢与 SIM 卡锁",
        "Cellular & Modem": "蜂窝与基带",
        "Cellular Overview": "蜂窝状态总览",
        "Neighbor Cells": "邻区信号监测",
        "Neighbor Cells & Signaling": "邻区信号与信令",
        "eSIM Card Writer (External)": "外插 eSIM 写卡",
        "Hide ZTE routine power logs (zte_power)": "隐藏中兴例行电源状态 (zte_power)",
        "Show current backup file list": "查看当前备份文件列表",
        "Dual-SIM & Bands": "双卡网络与频段",
        "Network & Bands": "网络制式与频段",
        "Voice & SIP": "语音通话与 SIP",
        "SMS & Tools": "短信与工具",
        "Screen & Mobile UI": "机身屏幕与移动端",
        "Wi-Fi 7 Wireless": "Wi-Fi 7 无线网络",
        "Wireless Repeater (WISP)": "无线中继 (WISP)",
        "Wireless Repeater": "无线中继",
        "5G Cellular": "5G 蜂窝网络",
        "QMI Cellular": "QMI 蜂窝网络",
        "5G Modem": "5G 基带",
        "Battery": "电池",
        "Wired": "有线",
        "USB Wired": "USB 有线设备",
        "Cellular · Wi-Fi 7 · Power & Thermal": "蜂窝基带 · Wi-Fi 7 · 电源与温控",
        "Backup & Partition Protection": "配置备份与分区保护",
        "Actions": "操作",
        "Backup Config": "备份配置",
        "Generate and download a tar.gz backup archive of current configuration files.": "生成并下载当前系统配置文件的 tar.gz 备份归档。",
        "Download Backup": "下载备份",
        "Restore Config": "恢复配置",
        "Upload a previously generated backup archive to restore settings.": "上传此前生成的配置归档包以恢复系统设置。",
        "Restore Backup": "恢复备份",
        "Firmware Write Protection": "固件写入保护",
        "Partition Status": "分区状态",
        "Backup File List": "备份清单配置",
        "Define additional files and directories to include in backup archives.": "定义生成备份归档时需要额外包含的目录与文件匹配规则。",
        "Running on stock signed kernel (%s) with /data/openwrt-custom rootfs (boot mode: %s). Web sysupgrade is disabled to protect Snapdragon X75 modem & signed boot partitions. Use u60-bootctl status / stock in terminal to update or switch OS.": "本设备采用原厂签名内核 (%s) 与 /data/openwrt-custom 独立根文件系统架构运行（当前启动模式：%s）。为保护高通 SDX75 基带与签名引导分区，Web 端通用 sysupgrade 固件刷写已禁用。如需更新系统归档或切换至原厂系统，请通过终端执行 u60-bootctl status / stock。",
    }
    zh_tw_map = {
        "Online Update": "線上更新",
        "Kernel Modules": "核心模組管理",
        "Speed Test": "網路測速",
        "Lost Device & SIM Lock": "防丟與 SIM 卡鎖",
        "Cellular & Modem": "行動網路與基頻",
        "Cellular Overview": "行動網路總覽",
        "Neighbor Cells": "鄰近基地台監測",
        "Neighbor Cells & Signaling": "鄰近基地台與信令",
        "eSIM Card Writer (External)": "外插 eSIM 寫卡",
        "Hide ZTE routine power logs (zte_power)": "隱藏中興例行電源狀態 (zte_power)",
        "Show current backup file list": "查看目前備份檔案清單",
        "Dual-SIM & Bands": "雙卡網路與頻段",
        "Network & Bands": "網路制式與頻段",
        "Voice & SIP": "語音通話與 SIP",
        "SMS & Tools": "簡訊與工具",
        "Screen & Mobile UI": "機身螢幕與行動端",
        "Wi-Fi 7 Wireless": "Wi-Fi 7 無線網路",
        "Wireless Repeater (WISP)": "無線中繼 (WISP)",
        "Wireless Repeater": "無線中繼",
        "5G Cellular": "5G 行動網路",
        "QMI Cellular": "QMI 行動網路",
        "5G Modem": "5G 基頻",
        "Battery": "電池",
        "Wired": "有線",
        "USB Wired": "USB 有線裝置",
        "Cellular · Wi-Fi 7 · Power & Thermal": "行動網路 · Wi-Fi 7 · 電源與溫控",
        "Backup & Partition Protection": "設定備份與分區保護",
        "Actions": "操作",
        "Backup Config": "備份設定",
        "Generate and download a tar.gz backup archive of current configuration files.": "產生並下載目前系統設定檔的 tar.gz 備份封存檔。",
        "Download Backup": "下載備份",
        "Restore Config": "還原設定",
        "Upload a previously generated backup archive to restore settings.": "上傳先前產生的設定封存檔以還原系統設定。",
        "Restore Backup": "還原備份",
        "Firmware Write Protection": "韌體寫入保護",
        "Partition Status": "分區狀態",
        "Backup File List": "備份清單設定",
        "Define additional files and directories to include in backup archives.": "定義產生備份封存檔時需要額外包含的目錄與檔案規則。",
        "Running on stock signed kernel (%s) with /data/openwrt-custom rootfs (boot mode: %s). Web sysupgrade is disabled to protect Snapdragon X75 modem & signed boot partitions. Use u60-bootctl status / stock in terminal to update or switch OS.": "本裝置採用原廠簽名核心 (%s) 與 /data/openwrt-custom 獨立根檔案系統架構執行（目前啟動模式：%s）。為保護高通 SDX75 基頻與簽名開機分區，網頁端通用 sysupgrade 刷寫已停用。如需更新系統或切換回原廠系統，請在終端執行 u60-bootctl status / stock。",
    }
    i18n_dir = OVERLAY / "usr" / "lib" / "lua" / "luci" / "i18n"
    write_lmo(i18n_dir / "u60.zh-cn.lmo", zh_cn_map)
    write_lmo(i18n_dir / "u60.zh-tw.lmo", zh_tw_map)

    # 3e. Patch all 8 view/u60/*.js + view/status/include/15_u60.js with zero-flicker _u60t
    u60_files = sorted((OVERLAY / "www" / "luci-static" / "resources" / "view" / "u60").glob("*.js"))
    inc_u60 = OVERLAY / "www" / "luci-static" / "resources" / "view" / "status" / "include" / "15_u60.js"
    if inc_u60.is_file():
        t15 = inc_u60.read_text(encoding="utf-8")
        t15 = t15.replace("_('蜂窝基带 · Wi-Fi 7 · 电源与温控')", "_('Cellular · Wi-Fi 7 · Power & Thermal')", 1)
        inc_u60.write_text(t15, encoding="utf-8")
        u60_files.append(inc_u60)

    patched_cnt = 0
    for js_file in u60_files:
        s = js_file.read_text(encoding="utf-8")
        if "_u60t" not in s:
            m_req = list(re.finditer(r"^'require [^']+';[ \t]*$", s, re.M))
            assert m_req, f"No require header in {js_file.name}"
            pos = m_req[-1].end()
            inject = "\n'require u60-tr as _u60t';\nvar E = _u60t.wrapE(window.E);"
            s = s[:pos] + inject + s[pos:]

            lines = s.splitlines(keepends=True)
            out_lines = []
            for ln in lines:
                if re.search(r"[\u4e00-\u9fff]", ln):
                    ln = re.sub(
                        r"(\.textContent\s*=\s*)([^;\r\n]+)(;)",
                        r"\1_u60t.tr(\2)\3",
                        ln,
                    )
                    ln = re.sub(
                        r"(window\.confirm\()([^\r\n]+)(\)\))",
                        r"\1_u60t.tr(\2)\3",
                        ln,
                    )
                    ln = re.sub(
                        r"(document\.createTextNode\()([^)\r\n]+)(\))",
                        r"\1_u60t.tr(\2)\3",
                        ln,
                    )
                out_lines.append(ln)
            s = "".join(out_lines)
            # Also wrap multi-line dynamic text expressions in neighbors.js & voice.js
            if js_file.name == "neighbors.js":
                for _paused in ("实时测量已暂停", "实时邻区测量已暂停"):
                    s = s.replace(
                        ": (isLive ? '实时邻区测量运行中（同频 / 异频 / 辅载波）' : '" + _paused + "');",
                        ": _u60t.tr(isLive ? '实时邻区测量运行中（同频 / 异频 / 辅载波）' : '" + _paused + "');",
                    )
            elif js_file.name == "wifi.js":
                s = s.replace(
                    "badge.textContent = bInfo.text;",
                    "badge.textContent = _u60t.tr(bInfo.text);",
                )
                s = s.replace(
                    "if (live) live.textContent = formatBandLiveText(r, applying, idleSleeping);",
                    "if (live) live.textContent = _u60t.tr(formatBandLiveText(r, applying, idleSleeping));",
                )
            elif js_file.name == "voice.js":
                s = s.replace("return '语音功能已关闭';", "return _u60t.tr('语音功能已关闭');")
                s = s.replace(
                    "!secOk ? '需 HTTPS' : (micOk ? '已连接' : (spkOk ? '仅扬声器' : '未连接'))",
                    "_u60t.tr(!secOk ? '需 HTTPS' : (micOk ? '已连接' : (spkOk ? '仅扬声器' : '未连接')))",
                )
                s = s.replace(
                    "!(v.enabled !== false) ? '语音已关闭' : (okIms ? ((v.ims_tech === 'VoNR/VoLTE' ? '5G VoNR' : (v.ims_tech || '5G VoNR')) + ' 已就绪') : (v.ims_registered ? 'IMS 已注册' : '待机 / CS'))",
                    "_u60t.tr(!(v.enabled !== false) ? '语音已关闭' : (okIms ? ((v.ims_tech === 'VoNR/VoLTE' ? '5G VoNR' : (v.ims_tech || '5G VoNR')) + ' 已就绪') : (v.ims_registered ? 'IMS 已注册' : '待机 / CS')))",
                )
                s = s.replace(
                    "v.sip_registered ? ('SIP 在线 (' + (v.sip_peer || '') + ')') : 'SIP 未注册'",
                    "_u60t.tr(v.sip_registered ? ('SIP 在线 (' + (v.sip_peer || '') + ')') : 'SIP 未注册')",
                )
                s = s.replace(
                    "v.sip_registered ? 'SIP 在线' : 'SIP 未注册'",
                    "_u60t.tr(v.sip_registered ? 'SIP 在线' : 'SIP 未注册')",
                )
                s = s.replace(
                    ": ('共 ' + v.voicemails.length + ' 条留言');",
                    ": _u60t.tr('共 ' + v.voicemails.length + ' 条留言');",
                )
                s = s.replace(
                    "'共 ' + ((v.voicemails && v.voicemails.length) || 0) + ' 条留言'",
                    "_u60t.tr('共 ' + ((v.voicemails && v.voicemails.length) || 0) + ' 条留言')",
                )
            js_file.write_text(s, encoding="utf-8")
            patched_cnt += 1

    # Remove legacy flickering u60-i18n.js if present
    legacy = OVERLAY / "www" / "luci-static" / "resources" / "u60-i18n.js"
    if legacy.exists():
        legacy.unlink()

    print(f"[OK] Installed native .lmo catalogs + zero-flicker source-level i18n across {patched_cnt} u60 views")


# ---------------------------------------------------------------------------
# 4. u60-ctl OpenClash multi-group YAML order + provider delay fix
# ---------------------------------------------------------------------------
def patch_u60_ctl():
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")

    s = s.replace("['默认代理', 'Proxy'", "['TW', '默认代理', 'Proxy'", 1)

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
\t\tif (length(groups) >= 96) break;
\t\tif (gn == 'GLOBAL' && cur_mode != 'global') continue;
\t\tlet gobj = prx[gn];
\t\tif (gobj && (gobj.type == 'Selector' || gobj.type == 'URLTest' || gobj.type == 'Fallback' || gobj.type == 'Smart') && type(gobj.all) == 'array') {
\t\t\tpush(groups, { name: '' + gn, now: '' + (gobj.now || '') });
\t\t\tseen[gn] = 1;
\t\t}
\t}
\tfor (let k in keys(prx)) {
\t\tif (length(groups) >= 96) break;
\t\tif (seen[k] || (k == 'GLOBAL' && cur_mode != 'global')) continue;
\t\tlet gobj = prx[k];
\t\tif (gobj && (gobj.type == 'Selector' || gobj.type == 'URLTest' || gobj.type == 'Fallback' || gobj.type == 'Smart') && type(gobj.all) == 'array') {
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
\t\t\tif (length(nodes) >= 64) break;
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

    s = s.replace(
        "print(sprintf('%J\\n', build_oc_lcd_summary()));",
        "print(sprintf('%J\\n', build_oc_lcd_summary(ARGV[1] || '')));",
        1,
    )

    t_delay = "\tlet res = sh(`curl -sS -m 5 ${inf.hdr} \"http://127.0.0.1:${inf.port}/proxies/${enc}/delay?timeout=4000&url=http%3A%2F%2Fwww.gstatic.com%2Fgenerate_204\"`);"
    assert t_delay in s, "Could not locate oc-delay curl in u60-ctl"
    s = s.replace(
        t_delay,
        t_delay + "\n\tif (!res || index(res, '\"delay\"') < 0) { let pj = json(sh(`curl -sS -m 2 ${inf.hdr} http://127.0.0.1:${inf.port}/providers/proxies`) || '{}') || {}; for (let pk in keys(pj.providers || {})) { let r2 = sh(`curl -sS -m 5 ${inf.hdr} \"http://127.0.0.1:${inf.port}/providers/proxies/${url_enc(pk)}/${enc}/healthcheck?timeout=4000&url=http%3A%2F%2Fwww.gstatic.com%2Fgenerate_204\"`); if (r2 && index(r2, '\"delay\"') >= 0) { res = r2; break; } } }",
        1,
    )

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

    # Inject client-block, client-unblock, and guest-wifi commands right after oc-toggle
    oc_tog_anchor = "\tprint(sprintf('%J\\n', { ok: true, enabled: en }));\n} else if (cmd == 'screen-set') {"
    assert oc_tog_anchor in s, "Could not locate oc-toggle end in u60-ctl"
    extra_ctl_cmds = """\tprint(sprintf('%J\\n', { ok: true, enabled: en }));
} else if (cmd == 'client-block' || cmd == 'client-unblock') {
	let mac = lc(trim(ARGV[1] || ''));
	if (!match(mac, /^([0-9a-f]{2}:){5}[0-9a-f]{2}$/)) {
		print('{"ok":false,"err":"invalid mac"}\\n');
		exit(1);
	}
	let raw = fs.readfile('/etc/u60-blocked-macs') || '';
	let lst = filter(split(raw, '\\n'), x => match(trim(x), /^([0-9a-f]{2}:){5}[0-9a-f]{2}$/));
	if (cmd == 'client-block') {
		if (index(lst, mac) < 0) push(lst, mac);
	} else {
		lst = filter(lst, x => lc(trim(x)) != mac);
	}
	fs.writefile('/etc/u60-blocked-macs', length(lst) ? join('\\n', lst) + '\\n' : '');
	const HCLI = '/proc/1/root/lib/ld-musl-aarch64.so.1 --library-path /proc/1/root/usr/lib:/proc/1/root/lib /proc/1/root/usr/sbin/hostapd_cli';
	system('nft delete table inet u60_macblk >/dev/null 2>&1 || true');
	if (length(lst) > 0) {
		let mset = join(', ', lst);
		system(`nft "add table inet u60_macblk; add chain inet u60_macblk fwd { type filter hook forward priority -10; }; add chain inet u60_macblk inp { type filter hook input priority -10; }; add rule inet u60_macblk fwd ether saddr { ${mset} } drop; add rule inet u60_macblk inp ether saddr { ${mset} } drop" >/dev/null 2>&1`);
	}
	if (cmd == 'client-block') {
		for (let ifc in ['wlan0', 'wlan2']) {
			system(`${HCLI} -p /var/run/hostapd -i ${ifc} disassociate ${mac} >/dev/null 2>&1`);
			system(`${HCLI} -p /var/run/hostapd -i ${ifc} deauthenticate ${mac} >/dev/null 2>&1`);
		}
	}
	print(sprintf('%J\\n', { ok: true, action: cmd, mac: mac, blocked_count: length(lst) }));
} else if (cmd == 'guest-wifi') {
	let sub = ARGV[1] || 'status';
	let mins = int(ARGV[2] || '120');
	if (mins < 10) mins = 120;
	let stf = '/tmp/u60-guest.state';
	let read_g = () => {
		let r = { enabled: 0, ssid: 'U60Pro-Guest', pass: '', expire: 0 };
		let txt = fs.readfile(stf) || '';
		for (let ln in split(txt, '\\n')) {
			let kv = split(ln, '=', 2);
			if (kv[0] == 'enabled') r.enabled = int(kv[1]);
			else if (kv[0] == 'ssid') r.ssid = kv[1];
			else if (kv[0] == 'pass') r.pass = kv[1];
			else if (kv[0] == 'expire') r.expire = int(kv[1]);
		}
		return r;
	};
	let write_g = (r) => {
		fs.writefile(stf, `enabled=${r.enabled}\\nssid=${r.ssid}\\npass=${r.pass}\\nexpire=${r.expire}\\n`);
	};
	let set_guest_fw = (on) => {
		system('nft delete table inet u60_guest >/dev/null 2>&1 || true');
		if (on) {
			system('nft "add table inet u60_guest; add chain inet u60_guest inp { type filter hook input priority -5; }; add chain inet u60_guest fwd { type filter hook forward priority -5; }; add rule inet u60_guest inp iifname wlan0 tcp dport { 22, 80, 443, 5060, 8080, 9999 } drop; add rule inet u60_guest fwd iifname wlan0 oifname != \\"rmnet*\\" ip daddr 192.168.0.0/16 drop" >/dev/null 2>&1');
		}
	};
	let run_wifi_apply_bg = () => {
		system('(exec 9>/tmp/u60-wifi-apply.lock; flock -n 9 || exit 0; /usr/sbin/u60-wifi-mgr apply --locked) </dev/null >/dev/null 2>&1 &');
	};
	let gen_pass8 = () => {
		let f = fs.open('/dev/urandom', 'r');
		let raw = f ? (f.read(8) || '') : '';
		if (f) f.close();
		let n = 0;
		for (let i = 0; i < length(raw); i++) n = (n * 257 + ord(raw, i)) & 0x7fffffff;
		if (n < 10000000) n += 48297310;
		return substr(sprintf('%08d', n % 100000000), 0, 8);
	};
	if (sub == 'on') {
		let rnd = gen_pass8();
		let exp = time() + mins * 60;
		write_g({ enabled: 1, ssid: 'U60Pro-Guest', pass: rnd, expire: exp });
		set_guest_fw(true);
		run_wifi_apply_bg();
		system(`(sleep ${mins * 60}; /usr/bin/u60-ctl guest-wifi check-expire) </dev/null >/dev/null 2>&1 &`);
		print(sprintf('%J\\n', { ok: true, enabled: 1, ssid: 'U60Pro-Guest', pass: rnd, expire: exp }));
	} else if (sub == 'extend') {
		let cur = read_g();
		if (cur.enabled) {
			let base = (cur.expire > time()) ? cur.expire : time();
			cur.expire = base + mins * 60;
			write_g(cur);
			let left = cur.expire - time();
			if (left > 0) system(`(sleep ${left}; /usr/bin/u60-ctl guest-wifi check-expire) </dev/null >/dev/null 2>&1 &`);
		}
		print(sprintf('%J\\n', { ok: true, ...cur }));
	} else if (sub == 'off' || sub == 'check-expire') {
		let cur = read_g();
		if (sub == 'check-expire' && cur.enabled && cur.expire > time()) {
			print('{"ok":true,"still_active":true}\\n');
		} else {
			cur.enabled = 0; cur.expire = 0;
			write_g(cur);
			set_guest_fw(false);
			run_wifi_apply_bg();
			print('{"ok":true,"enabled":0}\\n');
		}
	} else {
		print(sprintf('%J\\n', read_g()));
	}
} else if (cmd == 'screen-set') {"""
    s = s.replace(oc_tog_anchor, extra_ctl_cmds, 1)

    ctl.write_text(s, encoding="utf-8")

    # Also patch /usr/sbin/u60-wifi-mgr so 2.4GHz wlan0 serves U60Pro-Guest when guest-wifi is active
    # (preserving 5GHz wlan2 private Wi-Fi & leaving /etc/config/u60_wifi untouched!)
    wmgr = OVERLAY / "usr" / "sbin" / "u60-wifi-mgr"
    if wmgr.is_file():
        ws = wmgr.read_text(encoding="utf-8")
        gen_anchor = "\tlet hbs_5g_6g  = !!((slot0 == '5g' && slot2 == '6g') || (slot0 == '6g' && slot2 == '5g'));"
        assert gen_anchor in ws, "Could not locate hbs_5g_6g in u60-wifi-mgr"
        guest_hook = gen_anchor + """
\tlet g_txt = fs.readfile('/tmp/u60-guest.state') || '';
\tif (index(g_txt, 'enabled=1') >= 0 && !rep_on) {
\t\tlet m_exp = match(g_txt, /expire=(\\d+)/);
\t\tlet m_pas = match(g_txt, /pass=([^\\r\\n]+)/);
\t\tlet m_ssi = match(g_txt, /ssid=([^\\r\\n]+)/);
\t\tlet g_exp = m_exp ? int(m_exp[1]) : 0;
\t\tif (g_exp > time()) {
\t\t\tslot0 = '2g';
\t\t\tif (!slot2 && cfg.radios['5g'].enabled) slot2 = '5g';
\t\t\tdual_radio = !!(slot0 && slot2);
\t\t\tcfg.radios['2g'] = { ...cfg.radios['2g'], enabled: true, ssid: m_ssi ? trim(m_ssi[1]) : 'U60Pro-Guest', key: m_pas ? trim(m_pas[1]) : '48297310', encryption: 'sae-mixed', hidden: false };
\t\t}
\t}"""
        ws = ws.replace(gen_anchor, guest_hook, 1)
        wmgr.write_text(ws, encoding="utf-8")
    print("[OK] Patched rootfs-overlay/usr/bin/u60-ctl (multi-group YAML order + provider delays)")


# ---------------------------------------------------------------------------
# 5. Mobile Console (/www/u60/): Trilingual Switcher + Collapsible OpenClash Groups
# ---------------------------------------------------------------------------
def patch_mobile_console():
    # 5a. index.html: add language toggle button & load /u60/i18n.js
    idx = OVERLAY / "www" / "u60" / "index.html"
    h = idx.read_text(encoding="utf-8")
    if 'id="btn-lang-toggle"' not in h:
        h = h.replace(
            '<button class="icon-btn" id="btn-qr-open"',
            '<button class="icon-btn" id="btn-lang-toggle" title="Language" aria-label="Language" style="min-width:34px;font-weight:700;">简</button>\n        <button class="icon-btn" id="btn-qr-open"',
            1,
        )
    run_num = os.environ.get("GITHUB_RUN_NUMBER", "custom")
    if "/u60/i18n.js" not in h:
        h = h.replace(
            '<script src="/u60/app.js',
            f'<script src="/u60/i18n.js?v=b{run_num}"></script>\n  <script src="/u60/app.js',
            1,
        )
    h = re.sub(r'app\.js\?v=[^"]+', f'app.js?v=b{run_num}', h)
    idx.write_text(h, encoding="utf-8")

    # 5b. app.js: YAML order + URLTest/Fallback + collapsible groups + trilingual hooks
    app = OVERLAY / "www" / "u60" / "app.js"
    s = app.read_text(encoding="utf-8")

    # Include Selector + URLTest + Fallback in YAML GLOBAL.all order
    s = s.replace(
        "p.type === 'Selector'",
        "['Selector','URLTest','Fallback','Smart'].includes(p.type)",
        1,
    )
    old_rank = "const rank = (nm) => nm === '默认代理' ? 0 : (nm === 'Proxy' || nm === '节点选择' ? 1 : (nm === 'GLOBAL' ? 99 : 10));"
    assert old_rank in s, "Could not locate rank sort in /www/u60/app.js"
    s = s.replace(
        old_rank,
        "const gOrd = (od.proxies && od.proxies.GLOBAL && Array.isArray(od.proxies.GLOBAL.all)) ? od.proxies.GLOBAL.all : []; const rank = (nm) => { const i = gOrd.indexOf(nm); return i < 0 ? 9999 : i; };",
        1,
    )

    # Add ocExpanded state + Expand/Collapse All button + collapsible group cards
    old_zash = '<a href="${dashUrl}" target="_blank" class="btn-soft full" style="text-decoration:none;">打开 Zashboard 控制面板</a>'
    assert old_zash in s, "Could not locate Zashboard link in /www/u60/app.js"
    new_zash = (
        '<div style="display:flex;gap:8px;">'
        '<a href="${dashUrl}" target="_blank" class="btn-soft" style="flex:1;text-align:center;text-decoration:none;">打开 Zashboard 控制面板</a>'
        '<button type="button" class="btn-soft" id="oc-toggle-all" style="flex:0 0 auto;padding:0 14px;">${groups.length && groups.every(g => window._ocExp && window._ocExp[g.name]) ? \'收起全部\' : \'展开全部\'}</button>'
        '</div>'
    )
    s = s.replace(old_zash, new_zash, 1)

    old_grp_tpl = """        ${groups.map(g => `
          <section class="card">
            <div class="row-between" style="margin-bottom:10px;">
              <h3 class="sec-title" style="margin:0;">策略组：${esc(g.name)}</h3>
              <button class="icon-btn oc-test-grp" data-grp="${esc(g.name)}">测试延迟</button>
            </div>
            <div class="node-grid">
              ${(g.all || []).map(n => {
                const d = delays[n];
                return `
                  <button class="node-card ${g.now === n ? 'selected' : ''} oc-node-btn" data-grp="${esc(g.name)}" data-node="${esc(n)}">
                    <div style="font-weight:700;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(n)}</div>
                    <div class="muted" style="margin-top:3px;">${d ? (d > 0 ? d + ' ms' : '超时') : (g.now === n ? '当前选中' : '点击切换')}</div>
                  </button>
                `;
              }).join('')}
            </div>
          </section>
        `).join('')}"""
    assert old_grp_tpl in s, "Could not locate OpenClash group template in /www/u60/app.js"
    new_grp_tpl = """        ${groups.map(g => {
          window._ocExp = window._ocExp || {};
          const isOpen = !!window._ocExp[g.name];
          return `
          <section class="card" style="padding-bottom:${isOpen ? '14px' : '12px'};">
            <div class="row-between oc-grp-hdr" data-grp="${esc(g.name)}" style="cursor:pointer;gap:8px;${isOpen ? 'margin-bottom:10px;' : ''}">
              <div style="display:flex;align-items:center;gap:8px;min-width:0;flex:1;">
                <span style="font-size:12px;opacity:.7;width:12px;text-align:center;">${isOpen ? '▾' : '▸'}</span>
                <h3 class="sec-title" style="margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(g.name)}</h3>
                <span class="badge b-gray" style="max-width:130px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500;">${esc(g.now || '--')}</span>
              </div>
              <button class="icon-btn oc-test-grp" data-grp="${esc(g.name)}" style="flex-shrink:0;">测试延迟</button>
            </div>
            ${isOpen ? `<div class="node-grid">
              ${(g.all || []).map(n => {
                const d = delays[n];
                return `
                  <button class="node-card ${g.now === n ? 'selected' : ''} oc-node-btn" data-grp="${esc(g.name)}" data-node="${esc(n)}">
                    <div style="font-weight:700;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(n)}</div>
                    <div class="muted" style="margin-top:3px;">${d ? (d > 0 ? d + ' ms' : '超时') : (g.now === n ? '当前选中' : '点击切换')}</div>
                  </button>
                `;
              }).join('')}
            </div>` : ''}
          </section>
        `;
        }).join('')}"""
    s = s.replace(old_grp_tpl, new_grp_tpl, 1)

    # Bind collapse/expand handlers right after oc-test-grp handler
    old_test_bind = "      document.querySelectorAll('.oc-test-grp').forEach(b => {\n        b.onclick = async () => {"
    assert old_test_bind in s, "Could not locate oc-test-grp handler in /www/u60/app.js"
    new_test_bind = """      document.querySelectorAll('.oc-grp-hdr').forEach(h => {
        h.onclick = () => {
          window._ocExp = window._ocExp || {};
          window._ocExp[h.dataset.grp] = !window._ocExp[h.dataset.grp];
          renderHub();
        };
      });
      const ocAllBtn = document.getElementById('oc-toggle-all');
      if (ocAllBtn) ocAllBtn.onclick = () => {
        window._ocExp = window._ocExp || {};
        const allOpen = groups.length && groups.every(g => window._ocExp[g.name]);
        groups.forEach(g => { window._ocExp[g.name] = !allOpen; });
        renderHub();
      };
      document.querySelectorAll('.oc-test-grp').forEach(b => {
        b.onclick = async (ev) => {
          if (ev && ev.stopPropagation) ev.stopPropagation();"""
    s = s.replace(old_test_bind, new_test_bind, 1)

    # Add 3-language selector card at top of renderSys()
    old_sys_hdr = "    document.getElementById('main-view').innerHTML = `\n      <section class=\"card\">"
    assert old_sys_hdr in s, "Could not locate renderSys innerHTML in /www/u60/app.js"
    lang_card = """    const _curL = (window.U60I18N && window.U60I18N.getLang()) || 'cn';
    document.getElementById('main-view').innerHTML = `
      <section class="card">
        <div class="row-between" style="margin-bottom:8px;">
          <h3 class="sec-title" style="margin:0;">界面语言</h3>
          <span class="badge b-gray">${_curL === 'cn' ? '简体中文' : (_curL === 'tw' ? '繁體中文' : 'English')}</span>
        </div>
        <div class="seg-bar">
          <button class="seg-btn ${_curL === 'cn' ? 'active' : ''} u60-lang-btn" data-lang="cn">简体中文</button>
          <button class="seg-btn ${_curL === 'tw' ? 'active' : ''} u60-lang-btn" data-lang="tw">繁體中文</button>
          <button class="seg-btn ${_curL === 'en' ? 'active' : ''} u60-lang-btn" data-lang="en">English</button>
        </div>
      </section>
      <section class="card">"""
    s = s.replace(old_sys_hdr, lang_card, 1)

    old_rc_bind = "    document.querySelectorAll('.rc-mode-btn').forEach(btn => {"
    assert old_rc_bind in s, "Could not locate rc-mode-btn handler in /www/u60/app.js"
    s = s.replace(
        old_rc_bind,
        "    document.querySelectorAll('.u60-lang-btn').forEach(btn => { btn.onclick = () => { if (window.U60I18N) window.U60I18N.setLang(btn.dataset.lang); }; });\n" + old_rc_bind,
        1,
    )

    # Wire synchronous pre-DOM translation on #main-view.innerHTML + toast + header lang toggle
    old_tail = "    else if (curTab === 'sys') renderSys();"
    assert old_tail in s, "Could not locate render switch in /www/u60/app.js"
    s = s.replace(
        old_tail,
        old_tail + "\n    if (window.U60I18N) window.U60I18N.applyStatic();",
        1,
    )

    # Intercept innerHTML on #main-view, #nbr-list, #sheet-body, #call-float so ALL dynamic updates translate synchronously before paint!
    i18n_boot = """
  if (window.U60I18N) {
    const _desc = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML');
    if (_desc && _desc.set) {
      Object.defineProperty(Element.prototype, 'innerHTML', {
        configurable: true,
        get() { return _desc.get.call(this); },
        set(v) {
          const id = this && this.id;
          if (id === 'main-view' || id === 'nbr-list' || id === 'sheet-body' || id === 'call-float') {
            _desc.set.call(this, window.U60I18N.trHtml(String(v)));
          } else {
            _desc.set.call(this, v);
          }
        }
      });
    }
    const _lb = document.getElementById('btn-lang-toggle');
    if (_lb) _lb.onclick = () => window.U60I18N.cycleLang();
    window._u60Rerender = () => {
      try { if (typeof updateHeader === 'function') updateHeader(); } catch (e) {}
      if (curTab === 'home') renderHome();
      else if (curTab === 'cell') renderCell();
      else if (curTab === 'wifi') renderWifi();
      else if (curTab === 'hub') renderHub();
      else if (curTab === 'sys') renderSys();
    };
    window.U60I18N.applyStatic();
  }
"""
    # Wrap toast() text + all direct .textContent = ... assignments containing CJK (zero flicker!)
    s = re.sub(
        r"(function toast\(msg[^)]*\)\s*\{)",
        r"\1\n    if (window.U60I18N) msg = window.U60I18N.tr(msg);",
        s,
        count=1,
    )
    # Wrap setTxt helper in renderHome/renderHub + updateHeader hdr-title/hdr-sub
    s = s.replace(
        "const setTxt = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = v; };",
        "const setTxt = (id, v) => { const e = document.getElementById(id); if (e) e.textContent = window.U60I18N ? window.U60I18N.tr(String(v)) : v; };",
    )
    # upstream 7785c02: setTxt skips no-op writes
    s = s.replace(
        "const setTxt = (id, v) => { const e = document.getElementById(id); if (e && e.textContent !== v) e.textContent = v; };",
        "const setTxt = (id, v) => { const e = document.getElementById(id); if (window.U60I18N) v = window.U60I18N.tr(String(v)); if (e && e.textContent !== v) e.textContent = v; };",
    )
    s = s.replace(
        "const setTxt = (id, t) => { const e = document.getElementById(id); if (e) e.textContent = t; };",
        "const setTxt = (id, t) => { const e = document.getElementById(id); if (e) e.textContent = window.U60I18N ? window.U60I18N.tr(String(t)) : t; };",
    )
    app_lines = s.splitlines(keepends=True)
    app_out = []
    for ln in app_lines:
        if re.search(r"[\u4e00-\u9fff]", ln) and ".textContent =" in ln:
            ln = re.sub(
                r"(\.textContent\s*=\s*)([^;\r\n]+)(;)",
                r"\1(window.U60I18N ? window.U60I18N.tr(\2) : (\2))\3",
                ln,
            )
        app_out.append(ln)
    s = "".join(app_out)
    # Also wrap multi-line hdr-sub assignment in updateHeader()
    s = s.replace(
        "document.getElementById('hdr-sub').textContent = air",
        "document.getElementById('hdr-sub').textContent = (function(_v){ return window.U60I18N ? window.U60I18N.tr(_v) : _v; })(air",
        1,
    )
    s = re.sub(
        r"(document\.getElementById\('hdr-sub'\)\.textContent = \(function\(_v\)\{ return window\.U60I18N \? window\.U60I18N\.tr\(_v\) : _v; \}\)\(air[\s\S]*?);",
        r"\1);",
        s,
        count=1,
    )
    # Inject i18n_boot right before the closing IIFE `})();`
    last_iife = s.rfind("})();")
    assert last_iife > 0, "Could not locate closing IIFE in /www/u60/app.js"
    s = s[:last_iife] + i18n_boot + s[last_iife:]

    app.write_text(s, encoding="utf-8")
    print("[OK] Patched /www/u60/ (trilingual switcher + collapsible OpenClash groups + YAML order)")


# ---------------------------------------------------------------------------
# 6. OpenClash TPROXY table 354 fix (192.168.0.0/24 for Home WireGuard)
# ---------------------------------------------------------------------------
def patch_tproxy_table354():
    for fw in [
        OVERLAY / "etc" / "openclash" / "custom" / "openclash_custom_firewall_rules.sh",
        OVERLAY / "usr" / "share" / "openclash" / "backup" / "openclash_custom_firewall_rules.sh",
    ]:
        if not fw.is_file():
            continue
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

    # Prevent Qualcomm shortcut-fe-cm (SFE) from conflicting with OpenClash TPROXY direct flows
    pt = OVERLAY / "usr" / "libexec" / "u60-perf-tune.sh"
    if pt.is_file():
        ps = pt.read_text(encoding="utf-8")
        sfe_anchor = '[ -d /sys/module/shortcut_fe_cm ] || load_stock_ko "shortcut_fe/shortcut-fe-cm.ko"'
        if sfe_anchor in ps:
            sfe_guard = (
                'if [ "$(uci -q get openclash.config.enable 2>/dev/null)" = "1" ]; then\n'
                '\t\t[ -d /sys/module/shortcut_fe_cm ] && chroot /proc/1/root /sbin/rmmod shortcut_fe_cm >/dev/null 2>&1 || :\n'
                '\telse\n'
                '\t\t' + sfe_anchor + '\n'
                '\tfi'
            )
            ps = ps.replace(sfe_anchor, sfe_guard, 1)
            pt.write_text(ps, encoding="utf-8")
    print("[OK] Patched openclash_custom_firewall_rules.sh (table 354 throw 192.168.0.0/24) + SFE/OpenClash compat")


# ---------------------------------------------------------------------------
# 7. Native Screen (320x480 C binary):
#    - Full 2-level OpenClash multi-group UI
#    - Independent Trilingual UI (简体中文 / 繁體中文 / English) with FT glyph fallback
# ---------------------------------------------------------------------------
def _build_lcd_i18n_c() -> str:
    # Build compact C S2T uint32 table + TW word overrides + EN exact/phrase table
    s2t_pairs = [
        ("万","萬"),("与","與"),("专","專"),("业","業"),("东","東"),("两","兩"),("严","嚴"),("个","個"),
        ("临","臨"),("为","為"),("举","舉"),("么","麼"),("义","義"),("乐","樂"),("习","習"),("书","書"),
        ("买","買"),("乱","亂"),("争","爭"),("于","於"),("云","雲"),("亚","亞"),("产","產"),("亲","親"),
        ("仅","僅"),("从","從"),("仪","儀"),("们","們"),("价","價"),("众","眾"),("优","優"),("会","會"),
        ("传","傳"),("体","體"),("余","餘"),("侧","側"),("侦","偵"),("储","儲"),("充","充"),("免","免"),
        ("关","關"),("兴","興"),("内","內"),("写","寫"),("冲","衝"),("决","決"),("净","淨"),("准","準"),
        ("减","減"),("几","幾"),("击","擊"),("划","劃"),("创","創"),("删","刪"),("别","別"),("制","制"),
        ("刷","刷"),("剂","劑"),("剩","剩"),("动","動"),("助","助"),("务","務"),("势","勢"),("励","勵"),
        ("区","區"),("单","單"),("华","華"),("协","協"),("卫","衛"),("压","壓"),("历","歷"),("厂","廠"),
        ("参","參"),("双","雙"),("发","發"),("变","變"),("号","號"),("听","聽"),("启","啟"),("响","響"),
        ("员","員"),("唤","喚"),("器","器"),("噪","噪"),("图","圖"),("团","團"),("园","園"),("围","圍"),
        ("国","國"),("圆","圓"),("场","場"),("块","塊"),("坚","堅"),("垫","墊"),("执","執"),("声","聲"),
        ("复","復"),("备","備"),("够","夠"),("头","頭"),("夹","夾"),("夺","奪"),("奖","獎"),("奥","奧"),
        ("实","實"),("审","審"),("宽","寬"),("宝","寶"),("宠","寵"),("对","對"),("寻","尋"),("导","導"),
        ("将","將"),("专","專"),("尔","爾"),("尘","塵"),("尝","嘗"),("层","層"),("届","屆"),("属","屬"),
        ("岁","歲"),("岛","島"),("岭","嶺"),("带","帶"),("帮","幫"),("常","常"),("广","廣"),("库","庫"),
        ("应","應"),("废","廢"),("开","開"),("弃","棄"),("异","異"),("张","張"),("弹","彈"),("强","強"),
        ("归","歸"),("当","當"),("录","錄"),("彻","徹"),("征","徵"),("径","徑"),("循环","循環"),("微","微"),
        ("忆","憶"),("态","態"),("总","總"),("悬","懸"),("惊","驚"),("感","感"),("惯","慣"),("懂","懂"),
        ("戏","戲"),("战","戰"),("户","戶"),("扩","擴"),("扫","掃"),("扬","揚"),("扰","擾"),("护","護"),
        ("报","報"),("拨","撥"),("择","擇"),("拟","擬"),("拥","擁"),("拦","攔"),("拧","擰"),("挂","掛"),
        ("按","按"),("换","換"),("损","損"),("据","據"),("授","授"),("掉","掉"),("排","排"),("接","接"),
        ("控","控"),("推","推"),("插","插"),("搜","搜"),("搭","搭"),("摄","攝"),("摆","擺"),("摇","搖"),
        ("擦","擦"),("支","支"),("收","收"),("改","改"),("放","放"),("效","效"),("敏","敏"),("数","數"),
        ("整","整"),("断","斷"),("新","新"),("无","無"),("旧","舊"),("时","時"),("显","顯"),("晒","曬"),
        ("晓","曉"),("暂","暫"),("暖","暖"),("暗","暗"),("更","更"),("替","替"),("机","機"),("杂","雜"),
        ("权","權"),("极","極"),("构","構"),("标","標"),("栈","棧"),("栏","欄"),("树","樹"),("检","檢"),
        ("概","概"),("模","模"),("横","橫"),("档","檔"),("欢","歡"),("步","步"),("残","殘"),("气","氣"),
        ("汇","匯"),("汉","漢"),("沟","溝"),("没","沒"),("测","測"),("济","濟"),("浓","濃"),("流","流"),
        ("浅","淺"),("净","淨"),("深","深"),("混","混"),("清","清"),("渐","漸"),("温","溫"),("港","港"),
        ("游","游"),("满","滿"),("滤","濾"),("滚","滾"),("演","演"),("漫","漫"),("潜","潛"),("灭","滅"),
        ("灯","燈"),("灵","靈"),("热","熱"),("焦","焦"),("然","然"),("照","照"),("爱","愛"),("版","版"),
        ("状","狀"),("独","獨"),("率","率"),("环","環"),("现","現"),("电","電"),("画","畫"),("畅","暢"),
        ("留","留"),("略","略"),("疗","療"),("监","監"),("盖","蓋"),("盘","盤"),("真","真"),("着","著"),
        ("码","碼"),("研","研"),("破","破"),("确","確"),("磁","磁"),("离","離"),("秒","秒"),("积","積"),
        ("称","稱"),("移","移"),("程","程"),("稳","穩"),("空","空"),("穿","穿"),("突","突"),("窗","窗"),
        ("立","立"),("竖","豎"),("竞","競"),("端","端"),("笔","筆"),("符","符"),("简","簡"),("算","算"),
        ("管","管"),("类","類"),("精","精"),("系","系"),("紧","緊"),("繁","繁"),("红","紅"),("约","約"),
        ("级","級"),("纪","紀"),("纯","純"),("纳","納"),("纵","縱"),("纸","紙"),("线","線"),("练","練"),
        ("组","組"),("细","細"),("织","織"),("终","終"),("经","經"),("结","結"),("绕","繞"),("绘","繪"),
        ("给","給"),("络","絡"),("绝","絕"),("统","統"),("继","繼"),("绩","績"),("绪","緒"),("续","續"),
        ("维","維"),("综","綜"),("绿","綠"),("缓","緩"),("编","編"),("缩","縮"),("网","網"),("罗","羅"),
        ("置","置"),("美","美"),("群","群"),("翻","翻"),("联","聯"),("聚","聚"),("聪","聰"),("脉","脈"),
        ("脱","脫"),("腾","騰"),("自","自"),("节","節"),("范","範"),("获","獲"),("营","營"),("蓝","藍"),
        ("藏","藏"),("虚","虛"),("号","號"),("虽","雖"),("行","行"),("补","補"),("表","表"),("装","裝"),
        ("要","要"),("覆","覆"),("见","見"),("观","觀"),("规","規"),("视","視"),("览","覽"),("觉","覺"),
        ("解","解"),("触","觸"),("计","計"),("订","訂"),("认","認"),("讨","討"),("让","讓"),("训","訓"),
        ("议","議"),("讯","訊"),("记","記"),("讲","講"),("许","許"),("论","論"),("设","設"),("访","訪"),
        ("证","證"),("评","評"),("识","識"),("诉","訴"),("词","詞"),("译","譯"),("试","試"),("话","話"),
        ("询","詢"),("该","該"),("详","詳"),("语","語"),("误","誤"),("说","說"),("请","請"),("读","讀"),
        ("调","調"),("谈","談"),("谢","謝"),("资","資"),("负","負"),("财","財"),("责","責"),("败","敗"),
        ("账","賬"),("货","貨"),("质","質"),("购","購"),("贴","貼"),("贵","貴"),("费","費"),("赛","賽"),
        ("赞","讚"),("赢","贏"),("超","超"),("越","越"),("趋","趨"),("距","距"),("跨","跨"),("路","路"),
        ("跳","跳"),("转","轉"),("轮","輪"),("软","軟"),("轻","輕"),("载","載"),("较","較"),("辅","輔"),
        ("输","輸"),("辞","辭"),("辨","辨"),("边","邊"),("辽","遼"),("达","達"),("迁","遷"),("迅","迅"),
        ("过","過"),("迈","邁"),("迎","迎"),("运","運"),("近","近"),("返","返"),("还","還"),("这","這"),
        ("进","進"),("远","遠"),("违","違"),("连","連"),("迟","遲"),("追","追"),("退","退"),("送","送"),
        ("适","適"),("选","選"),("透","透"),("逐","逐"),("递","遞"),("通","通"),("速","速"),("造","造"),
        ("逻","邏"),("遇","遇"),("遍","遍"),("道","道"),("遗","遺"),("避","避"),("邻","鄰"),("部","部"),
        ("配","配"),("释","釋"),("里","裡"),("重","重"),("量","量"),("针","針"),("钟","鐘"),("钱","錢"),
        ("铁","鐵"),("银","銀"),("链","鏈"),("销","銷"),("锁","鎖"),("锋","鋒"),("错","錯"),("键","鍵"),
        ("长","長"),("门","門"),("闪","閃"),("闭","閉"),("问","問"),("闲","閒"),("间","間"),("闷","悶"),
        ("闸","閘"),("闹","鬧"),("闻","聞"),("阅","閱"),("阐","闡"),("阔","闊"),("队","隊"),("防","防"),
        ("阳","陽"),("阴","陰"),("阵","陣"),("阶","階"),("阻","阻"),("附","附"),("际","際"),("陆","陸"),
        ("降","降"),("限","限"),("院","院"),("除","除"),("险","險"),("隐","隱"),("隔","隔"),("隙","隙"),
        ("障","障"),("难","難"),("集","集"),("雾","霧"),("需","需"),("震","震"),("露","露"),("静","靜"),
        ("非","非"),("靠","靠"),("面","面"),("音","音"),("页","頁"),("顶","頂"),("项","項"),("顺","順"),
        ("须","須"),("顾","顧"),("顿","頓"),("预","預"),("领","領"),("频","頻"),("颗","顆"),("题","題"),
        ("额","額"),("颜","顏"),("风","風"),("飞","飛"),("饮","飲"),("饰","飾"),("首","首"),("马","馬"),
        ("驱","驅"),("驳","駁"),("驻","駐"),("驾","駕"),("验","驗"),("骗","騙"),("骤","驟"),("高","高"),
        ("鲜","鮮"),("默","默"),("齐","齊"),("齿","齒"),("龄","齡"),("龙","龍"),("屏","螢"),("幕","幕"),
        ("窝","窩"),("频","頻"),("锁","鎖"),("启","啟"),("闭","閉"),("显","顯"),("电","電"),("网","網"),
        ("条","條"),
        ("辑","輯"),("邮","郵"),("绑","綁"),("筛","篩"),("鉴","鑑"),("缀","綴"),("缕","縷"),("恒","恆"),("样","樣"),("胜","勝"),
        ("尽","盡"),("点","點"),("后","後"),("来","來"),("谱","譜"),("册","冊"),("签","簽"),("贪","貪"),("跃","躍"),("并","並"),("则","則"),("猫","貓"),("湾","灣"),("荐","薦"),("钮","鈕"),("铃","鈴"),("桥","橋"),("麦","麥"),("刚","剛"),
    ]
    # Keep only 1-char distinct codepoint pairs sorted by source codepoint
    cp_map = {}
    for a, b in s2t_pairs:
        if len(a) == 1 and len(b) == 1 and a != b:
            cp_map[ord(a)] = ord(b)
    cp_lines = ",\n".join(f"    {{ 0x{k:04X}, 0x{v:04X} }}" for k, v in sorted(cp_map.items()))

    tw_words = [
        ("屏幕与外观", "螢幕與外觀"), ("系统主题", "系統主題"), ("屏幕", "螢幕"), ("小屏", "小螢幕"),
        ("锁屏", "鎖定螢幕"), ("息屏", "休眠"), ("短信", "簡訊"), ("默认", "預設"),
        ("邻区监测", "鄰區監測"),
        ("蜂窝", "行動網路"), ("基带", "基頻"), ("邻区", "鄰近基地台"), ("小区", "基地台"),
        ("运营商", "電信業者"), ("网络", "網路"), ("硬件", "硬體"), ("信息", "資訊"),
        ("连接", "連線"), ("设置", "設定"), ("配置", "設定"), ("刷新", "重新整理"),
        ("恢复", "還原"), ("设备", "裝置"), ("当前", "目前"), ("点击", "點擊"),
        ("音频", "音訊"), ("麦克风", "麥克風"), ("带宽", "頻寬"), ("频宽", "頻寬"),
    ]
    tw_lines = ",\n".join(f'    {{ "{a}", "{b}" }}' for a, b in tw_words)

    en_pairs = [
        # Exact & longest-first LCD UI phrases (concise for 320px width!)
        ("屏幕与外观", "Display"),
        ("电池与供电管理", "Battery & Power"),
        ("电源与供电管理", "Power"),
        ("电池与供电", "Battery"),
        ("电源管理", "Power"),
        ("充电管理 ›", "Charging ›"),
        ("供电管理 ›", "Power ›"),
        ("电池管理 ›", "Battery ›"),
        ("网络制式 ›", "Net Mode ›"),
        ("频段与带宽 ›", "Bands & BW ›"),
        ("注册状态 ›", "Reg Status ›"),
        ("接入终端 ›", "Clients ›"),
        ("今日流量 ›", "Today Data ›"),
        ("接入终端列表", "Connected Clients"),
        ("终端列表", "Clients"),
        ("全部策略组", "All Groups"),
        ("默认策略组", "Default Group"),
        ("默认策略", "Default"),
        ("正在测试节点延迟...", "Testing delays..."),
        ("正在启动 OpenClash...", "Starting OpenClash..."),
        ("正在停止 OpenClash...", "Stopping OpenClash..."),
        ("OpenClash 未运行（当前为直连模式）", "OpenClash Off (Direct)"),
        ("OpenClash 运行中", "OpenClash Running"),
        ("代理转发出口 (OpenClash)", "Proxy Exit (OpenClash)"),
        ("蜂窝直连出口 (ip.sb)", "Cellular Exit (ip.sb)"),
        ("规则分流", "Rule"),
        ("全局代理", "Global"),
        ("全局直连", "Direct"),
        ("网络代理", "Proxy"),
        ("测延迟", "Test"),
        ("切换节点", "Switch"),
        ("已切换代理节点", "Node switched"),
        ("系统主题", "Theme"),
        ("主题外观", "Theme"),
        ("修改密码", "Change PIN"),
        ("锁屏密码", "Lock PIN"),
        ("锁屏界面", "Lockscreen"),
        ("上滑解锁", "Swipe up to unlock"),
        ("双击唤醒", "Tap Wake"),
        ("自动息屏时间", "Auto Sleep"),
        ("保持常亮", "Always On"),
        ("常亮", "On"),
        ("电量百分比", "Battery %"),
        ("速率单位", "Speed Unit"),
        ("系统状态监控", "System Monitor"),
        ("系统状态", "System"),
        ("邻区信号监测", "Neighbor Cells"),
        ("邻区监测", "Neighbors"),
        ("实时邻区测量", "Live Neighbor Scan"),
        ("全频段扫描进行中", "Full-Band Scanning"),
        ("全频扫描", "Full Scan"),
        ("扫描中...", "Scanning..."),
        ("频段锁定", "Band Lock"),
        ("应用频段配置", "Apply Bands"),
        ("恢复默认全频段", "Reset Bands"),
        ("首选网络制式", "Preferred Mode"),
        ("网络制式", "Net Mode"),
        ("5G/4G 自动", "5G/4G Auto"),
        ("仅 5G SA", "5G SA Only"),
        ("仅 4G LTE", "4G LTE Only"),
        ("基带与载波信息", "Modem & Carriers"),
        ("基带与载波", "Modem Info"),
        ("载波信息", "Carriers"),
        ("流量统计与限额", "Data Usage & Quota"),
        ("本周期已用流量", "Cycle Data Used"),
        ("清零统计", "Reset"),
        ("短信收件箱", "SMS Inbox"),
        ("收件箱暂无短信", "No SMS"),
        ("收件箱", "Inbox"),
        ("短信详情", "SMS Detail"),
        ("语音通话与留言", "Voice & Voicemail"),
        ("通话与留言", "Voice & Mail"),
        ("蜂窝语音", "Voice"),
        ("通知中心", "Notifications"),
        ("当前暂无通知", "No Notifications"),
        ("一键清除", "Clear All"),
        ("网速测速", "Speedtest"),
        ("开始测速", "Start Test"),
        ("停止测速", "Stop Test"),
        ("出口 IP 查询", "Exit IP Check"),
        ("出口查询", "Exit IP"),
        ("刷新出口 IP", "Refresh IP"),
        ("消息推送", "Push Notify"),
        ("发送测试通知", "Test Push"),
        ("无线中继 + 热点", "WISP + AP"),
        ("无线中继", "WISP"),
        ("无线发射功率", "Wi-Fi TX Power"),
        ("功率与国家地区", "Power & Region"),
        ("国家地区", "Region"),
        ("发射功率", "TX Power"),
        ("扫码连接", "QR Connect"),
        ("反向供电 (OTG)", "Reverse Power"),
        ("反向供电模式", "OTG Power Mode"),
        ("反向供电已开", "OTG On"),
        ("反向供电", "OTG Power"),
        ("18W 快充供电", "18W Fast Out"),
        ("18W 快充", "18W Fast"),
        ("供电+供网", "Power+USB"),
        ("旁路直供模式", "Bypass Power"),
        ("旁路直供已开", "Bypass On"),
        ("旁路直供", "Bypass"),
        ("电池供电", "Battery"),
        ("正在充电", "Charging"),
        ("即将充满", "Almost Full"),
        ("电量过低", "Low Battery"),
        ("重启 OpenWrt 系统", "Reboot OpenWrt"),
        ("切换至原厂系统", "Boot Stock OS"),
        ("关闭电源", "Power Off"),
        ("再次点击确认操作", "Tap again to confirm"),
        ("重新拨号", "Redial"),
        ("重连网络", "Reconnect"),
        ("飞行模式", "Airplane"),
        ("飞行", "Air"),
        ("全部已读", "Read All"),
        ("标为已读", "Mark Read"),
        ("标为未读", "Mark Unread"),
        ("保存并应用", "Save & Apply"),
        ("恢复自动默认", "Auto Default"),
        ("自动默认", "Auto"),
        ("自动选网", "Auto Net"),
        ("手动搜索", "Manual Scan"),
        ("驻网方式与搜网", "Carrier Select"),
        ("接入点 (APN)", "APN Settings"),
        ("承载协议", "PDP Type"),
        ("设备 IMEI", "Device IMEI"),
        ("运营商标识", "Carrier ID"),
        ("运行时长", "Uptime"),
        ("信号强度", "Signal"),
        ("信号极佳", "Excellent"),
        ("信号良好", "Good"),
        ("信号一般", "Fair"),
        ("信号较弱", "Weak"),
        ("无信号", "No Signal"),
        ("无 SIM 卡", "No SIM"),
        ("未检测到 SIM 卡", "No SIM Card"),
        ("搜索网络中", "Searching..."),
        ("搜网中", "Searching"),
        ("蜂窝射频已关闭", "Radio Off"),
        ("射频已关闭", "Radio Off"),
        ("射频已关", "Radio Off"),
        ("数据已关闭", "Data Off"),
        ("数据关闭", "Data Off"),
        ("异频段", "Inter-B"),
        ("同频段", "Intra-B"),
        ("异频点", "Inter-F"),
        ("辅载波", "SCC"),
        ("主载波", "PCC"),
        ("同频", "Intra"),
        ("全部", "All"),
        ("已锁定小区：", "Locked: "),
        ("当前节点：", "Node: "),
        ("当前：", "Now: "),
        ("当前主题：", "Theme: "),
        ("本月 ", "Month "),
        ("已运行 ", "Up "),
        ("接入终端 ", "Clients "),
        ("终端 ", "Clients "),
        ("温度 ", "Temp "),
        ("内存 ", "RAM "),
        ("功耗 ", "Power "),
        ("输入 ", "In "),
        ("输出 ", "Out "),
        ("信道 ", "Ch "),
        ("频段 ", "Band "),
        ("频宽 ", "BW "),
        ("频点 ", "ARFCN "),
        ("信号 ", "Sig "),
        ("电量 ", "Bat "),
        ("电压 ", "Volt "),
        ("未读 ", "Unread "),
        ("共 ", "Total "),
        (" 条", ""),
        (" 台", ""),
        ("15秒", "15s"),
        ("30秒", "30s"),
        ("1分钟", "1m"),
        ("2分钟", "2m"),
        (" 分钟息屏", "m sleep"),
        (" 秒息屏", "s sleep"),
        ("秒息屏", "s sleep"),
        ("分钟息屏", "m sleep"),
        ("无连接 / 不支持", "No Link / N/A"),
        ("无连接/不支持", "No Link / N/A"),
        ("查询超时", "Timeout"),
        ("OpenClash 未开启", "OpenClash Off"),
        ("下行", "DL"),
        ("上行", "UL"),
        ("数据", "Data"),
        ("网络", "Net"),
        ("流量", "Data"),
        ("语音", "Voice"),
        ("设置", "Settings"),
        ("反充", "OTG"),
        ("推送", "Push"),
        ("返回", "Back"),
        ("取消", "Cancel"),
        ("应用", "Apply"),
        ("刷新", "Refresh"),
        ("切换", "Switch"),
        ("解锁", "Unlock"),
        ("锁定", "Lock"),
        ("全选", "All"),
        ("清空", "Clear"),
        ("详情", "Info"),
        ("静音", "Mute"),
        ("挂断", "Hangup"),
        ("开启", "On"),
        ("关闭", "Off"),
        ("运行中", "Running"),
        ("未运行", "Stopped"),
        ("已启用", "Enabled"),
        ("未启用", "Disabled"),
        ("已关闭", "Off"),
        ("已连接", "Connected"),
        ("已选中", "Selected"),
        ("已配置", "Set"),
        ("未配置", "Unset"),
        ("已读", "Read"),
        ("自动", "Auto"),
        ("极佳", "Great"),
        ("良好", "Good"),
        ("一般", "Fair"),
        ("较弱", "Weak"),
        ("现在", "Now"),
        ("今天", "Today"),
        ("中国移动VIP服务", "China Mobile VIP"),
        ("中国移动", "China Mobile"),
        ("中国联通", "China Unicom"),
        ("中国电信", "China Telecom"),
        ("中国广电", "China Broadnet"),
        ("地球 · 深空", "Earth Space"),
        ("极光 · 星云", "Aurora"),
        ("曜石 · 纯黑", "Obsidian"),
        ("凝霜 · 浅色", "Frost Light"),
        ("地球", "Earth"),
        ("极光", "Aurora"),
        ("曜石", "Obsidian"),
        ("凝霜", "Frost"),
        ("星期一", "Mon"), ("星期二", "Tue"), ("星期三", "Wed"),
        ("星期四", "Thu"), ("星期五", "Fri"), ("星期六", "Sat"), ("星期日", "Sun"),
        # Additional LCD subpage strings for 100% English coverage
        ("未检测到卡", "No SIM"),
        ("未知运营商", "Unknown Carrier"),
        ("未知号码", "Unknown"),
        ("未获取", "Pending"),
        ("未配置（请在网页后台设置）", "Unset (Config in Web UI)"),
        ("未配置通道", "No Channel"),
        ("服务未运行", "Stopped"),
        ("暂无接入终端", "No Clients"),
        ("暂无记录", "No Records"),
        ("暂无通话记录", "No Call Logs"),
        ("暂无语音留言录音", "No Voicemails"),
        ("等待网络注册", "Waiting Reg"),
        ("等待对方接听...", "Waiting answer..."),
        ("正在呼叫", "Calling"),
        ("正在通话", "In Call"),
        ("来电振铃", "Ringing"),
        ("对方振铃中", "Ringing"),
        ("正在录制留言", "Recording VM"),
        ("结束留言", "Stop VM"),
        ("转留言", "To VM"),
        ("取消静音", "Unmute"),
        ("正在接听通话...", "Answering..."),
        ("已挂断通话", "Call Ended"),
        ("已静音上行麦克风", "Mic Muted"),
        ("已恢复麦克风声音", "Mic Unmuted"),
        ("签约速率 (AMBR)", "AMBR Speed"),
        ("默认承载 · 点击刷新", "Default · Tap Sync"),
        ("已激活 · 点击刷新", "Active · Tap Sync"),
        ("速率同步中", "Syncing..."),
        ("正在同步签约速率与 QCI...", "Syncing AMBR & QCI..."),
        ("聚合中", "CA Active"),
        ("重拨生效中", "Redialing..."),
        ("重连中...", "Reconnecting..."),
        ("配置中...", "Applying..."),
        ("配置中", "Applying"),
        ("切换中", "Switching"),
        ("查询中", "Checking"),
        ("停止中...", "Stopping..."),
        ("启动中...", "Starting..."),
        ("正在获取...", "Loading..."),
        ("正在搜网...", "Searching..."),
        ("正在驻网...", "Registering..."),
        ("正在写入...", "Writing..."),
        ("正在刷新出口 IP...", "Checking Exit IP..."),
        ("正在发送测试通知...", "Sending test push..."),
        ("正在切换网络制式...", "Switching mode..."),
        ("正在应用频段配置...", "Applying bands..."),
        ("正在恢复默认全频段...", "Resetting bands..."),
        ("正在重连蜂窝数据网络...", "Reconnecting data..."),
        ("正在开启双频 Wi-Fi...", "Enabling Wi-Fi..."),
        ("正在关闭全部 Wi-Fi...", "Disabling Wi-Fi..."),
        ("正在切换国家与地区代码...", "Changing region..."),
        ("正在应用无线发射功率...", "Setting TX power..."),
        ("已开启移动数据", "Mobile Data On"),
        ("已关闭移动数据", "Mobile Data Off"),
        ("已开启飞行模式", "Airplane On"),
        ("已关闭飞行模式，正在恢复网络...", "Airplane Off..."),
        ("已启用旁路直供", "Bypass Power On"),
        ("已恢复正常电池充电", "Normal Charging"),
        ("已释放系统缓存内存", "RAM Cache Freed"),
        ("已清除全部通知", "Cleared All"),
        ("已删除该条通知", "Deleted"),
        ("已将全部短信标为已读", "All SMS Read"),
        ("已清零本周期流量统计", "Cycle Data Reset"),
        ("双击唤醒已启用", "DT2W Enabled"),
        ("双击唤醒已关闭", "DT2W Disabled"),
        ("锁屏密码已启用（默认 0000）", "PIN On (0000)"),
        ("锁屏密码已关闭", "PIN Disabled"),
        ("NFC 触碰连接已启用", "NFC Enabled"),
        ("NFC 触碰连接已关闭", "NFC Disabled"),
        ("电池健康度 / 循环", "Health / Cycles"),
        ("电池端电压", "Voltage"),
        ("电池温度", "Bat Temp"),
        ("实时输入 / 输出功率", "Live In / Out Power"),
        ("外部电源充电中", "External Charging"),
        ("外部输入 ", "Ext In "),
        ("反向输出 ", "OTG Out "),
        ("电池功耗 ", "Bat Power "),
        ("空闲休眠", "Idle Sleep"),
        ("有线连接", "Wired"),
        ("有线终端", "Wired"),
        ("无线终端", "Wireless"),
        ("有线", "Wired"),
        ("无密码", "Open"),
        ("无加密", "Open"),
        ("无网", "Offline"),
        ("无 IPv6", "No IPv6"),
        ("仅 IPv4", "IPv4 Only"),
        ("仅 IPv6", "IPv6 Only"),
        ("双栈 v4/v6", "Dual v4/v6"),
        ("IPv4/IPv6 双栈", "IPv4/IPv6 Dual"),
        ("IPv4 地址", "IPv4 Addr"),
        ("IPv6 地址", "IPv6 Addr"),
        ("上游热点", "Upstream AP"),
        ("中继网络已就绪 · 点击管理", "WISP Ready · Tap"),
        ("点击切换系统主题与壁纸配色", "Tap to switch theme"),
        ("查看电池健康与供电管理", "Battery & power info"),
        ("查看无线二维码与网络设置", "Wi-Fi QR & settings"),
        ("输入 4 位锁屏密码", "Enter 4-Digit PIN"),
        ("输入新的 4 位锁屏密码", "Enter New 4-Digit PIN"),
        ("密码错误，请重试", "Wrong PIN, retry"),
        ("松手删除", "Delete"),
        ("默认测速源", "Default Server"),
        ("切换下条", "Next"),
        ("自定义 ›", "Custom ›"),
        ("自定义 APN 接入点", "Custom APN"),
        ("APN 接入点设置", "APN Settings"),
        ("默认全频", "All Bands"),
        ("已锁频段", "Bands Locked"),
        ("已锁驻留", "Cell Locked"),
        ("确认锁定", "Confirm Lock"),
        ("确认驻留", "Confirm"),
        ("手动驻网", "Manual Net"),
        ("自动驻网", "Auto Net"),
        ("周边小区", "Nearby Cells"),
        ("高功率", "High"),
        ("标准", "Normal"),
        ("节能", "Eco"),
        ("增强", "Boost"),
        ("温度监控", "Temps"),
        ("基带", "Modem"),
        ("电池", "Bat"),
        ("可用内存 ", "Free RAM "),
        (" / 总计 ", " / Total "),
        ("CPU 负载", "CPU Load"),
        ("预计可用 ", "Est. "),
        ("预计可供电 ", "OTG Est. "),
        ("预计 ", "Est. "),
        ("充满", "full"),
        (" 时 ", "h "),
        (" 分", "m"),
        ("分钟前", "m ago"),
        ("小时前", "h ago"),
        ("天前", "d ago"),
        ("昨天 ", "Yest "),
        ("本月已用 ", "Month "),
        ("本月已用", "Month"),
        ("每月 ", "Day "),
        ("日刷新", " reset"),
        (" 日", ""),
        ("无线 ", "WiFi "),
        ("在线终端 ", "Clients "),
        ("国家与地区代码（US / HK 支持 6GHz 320MHz）", "Region (US/HK support 6GHz 320MHz)"),
        ("国家与地区代码", "Country Code"),
        ("CN 中国", "CN China"),
        ("US 美国", "US USA"),
        ("HK 香港", "HK Hong Kong"),
        ("TW 台湾", "TW Taiwan"),
        ("JP 日本", "JP Japan"),
        ("SG 新加坡", "SG Singapore"),
        ("USB 以太网", "USB LAN"),
        ("USB 有线网络与 Wi-Fi 热点已就绪", "USB LAN & Wi-Fi Ready"),
        ("USB 有线网络共享", "USB Tethering"),
        ("自动适配 macOS / Windows / iOS / Android 终端", "Auto-fits macOS / Windows / iOS / Android"),
        ("启用推送通道", "Enable Push"),
        ("推送服务状态", "Push Status"),
        ("最近推送时间", "Last Push"),
        ("最近推送结果", "Last Result"),
        ("月度流量限额：", "Monthly Quota: "),
        ("月度结算日：", "Reset Day: "),
        ("预警阈值：", "Alert: "),
        ("不限额", "Unlimited"),
        ("不限量", "Unlimited"),
        ("不限", "Unlim"),
        ("条未读短信", " unread SMS"),
        ("条未读留言", " unread VM"),
        ("条未读语音留言", " unread VM"),
        ("通未接来电", " missed calls"),
        ("新语音留言", "New Voicemail"),
        ("收到新短信", "New SMS"),
        ("未接来电", "Missed Call"),
        ("验证码", "OTP"),
        ("短信", "SMS"),
        ("留言", "VM"),
        ("通话", "Call"),
        ("模式", "Mode"),
        # Remaining 100% coverage for ui_main.c + state.c
        ("默认只显示国内常见频段，点击恢复默认可恢复原厂所有频段", "Common bands shown; tap Reset for all factory bands"),
        ("当前无异频测量数据，可点击「全频扫描」探测", "No inter-band data; tap Full Scan to probe"),
        ("点击上方「手动搜索」重新扫描周边运营商", "Tap Manual Scan above to rescan carriers"),
        ("点击「手动搜索」可扫描周边网络并指定运营商", "Tap Manual Scan to search & select carrier"),
        ("扫描期间数据连接短暂挂起，完成后将自动恢复", "Data pauses briefly during scan and auto-resumes"),
        ("正在扫描周边 5G / 4G 运营商 (约 18 秒)...", "Scanning 5G/4G carriers (~18s)..."),
        ("正在搜索周边运营商网络 (约 18 秒)...", "Searching nearby carriers (~18s)..."),
        ("正在采集周边 4G / 5G 小区信号...", "Collecting 4G/5G cell signals..."),
        ("正在锁定物理小区并重搜驻留 (约3秒)...", "Locking cell & re-camping (~3s)..."),
        ("已启动全频段扫描（约 12 秒自动恢复）", "Full-band scan started (~12s)..."),
        ("正在启动全频段深度扫频 (约12秒)...", "Starting full-band scan (~12s)..."),
        ("若专网卡需配置 PAP/CHAP 账号密码，可在网页后台进一步设置", "Configure PAP/CHAP in Web UI if required"),
        ("请输入 APN（如 cmnet / internet）", "Enter APN (e.g. cmnet / internet)"),
        ("留空保存即自动默认", "Leave blank for Auto Default"),
        ("启用 18W 快充芯片供电（仅充电，暂停 USB 网络）", "18W Fast Output (Charge only; USB LAN paused)"),
        ("为连接设备供电，同时提供 USB 有线网络共享", "Power device + USB LAN tethering"),
        ("仅受电并提供 USB 有线网络，不对外供电", "Charge + USB LAN (No reverse power)"),
        ("外接电源直接供电，减缓电池损耗", "Direct ext. power to protect battery"),
        ("正在向外部连接设备供电", "Powering connected external device"),
        ("测速源选择（可在 Web 后台配置最多 3 组）", "Speedtest Server (Config up to 3 in Web UI)"),
        ("支持中文长短信拼接与验证码自动识别", "Supports long SMS & auto OTP detection"),
        ("已关闭 · 纯流量物联卡兼容模式 ›", "Off · Data-Only SIM Mode ›"),
        ("来电未接或手动转留言的录音将显示在此处", "Missed or forwarded voicemails appear here"),
        ("SIP 软电话分机在线 · 音频自动双向桥接", "SIP Online · Two-way audio bridged"),
        ("SIP 话机在线 · 可在话机或网页接听", "SIP Online · Answer via SIP or Web"),
        ("网页语音已就绪 · 可直接在网页接听", "Web Voice Ready · Answer in browser"),
        ("本机无听筒，超时未接自动转留言", "No earpiece; unanswered calls go to VM"),
        ("可在网页端中途接起转为真人通话", "Pick up anytime in Web UI"),
        ("请前往网页端或 SIP 话机接听", "Answer in Web UI or SIP phone"),
        ("已通过网页语音通道实时通话", "Active live call via Web Voice"),
        ("使用相机扫码连接 · 点击空白处关闭", "Scan QR with camera · Tap outside to close"),
        ("消息推送成功后本机不再显示未读", "Hide local unread after push"),
        ("消息推送成功后本机不再提示未读", "Hide local alert after push"),
        ("短信转发后自动已读", "Auto-Read SMS After Push"),
        ("未接来电转发后自动已读", "Auto-Read Missed After Push"),
        ("已开启短信转发自动已读", "SMS Auto-Read Enabled"),
        ("已关闭短信转发自动已读", "SMS Auto-Read Disabled"),
        ("已开启未接来电自动已读", "Missed Auto-Read Enabled"),
        ("已关闭未接来电自动已读", "Missed Auto-Read Disabled"),
        ("已将该条短信标为已读", "SMS marked read"),
        ("已将该条短信标为未读", "SMS marked unread"),
        ("已将留言标为已读（网页已同步）", "VM marked read (Web synced)"),
        ("已清除未读留言与未接来电提醒", "Cleared VM & missed alerts"),
        ("4 位锁屏密码已保存生效", "4-Digit PIN saved"),
        ("输入密码以打开通知", "Enter PIN to open"),
        ("已切换至 CN 国家码（6 GHz 关闭）", "Switched to CN (6 GHz Off)"),
        ("无线中继运行中，已切换为单频热点", "WISP active; single-band AP"),
        ("中继模式：正在开启单频热点...", "WISP: starting single-band AP..."),
        ("双频并发：已切换为 2.4G + 6G", "Dual-band: 2.4G + 6G"),
        ("双频并发：已切换为 2.4G + 5G", "Dual-band: 2.4G + 5G"),
        ("正在开启无线频段...", "Enabling Wi-Fi band..."),
        ("正在关闭无线频段...", "Disabling Wi-Fi band..."),
        ("已自动恢复 Wi-Fi 热点", "Wi-Fi hotspot resumed"),
        ("请先关闭飞行模式", "Turn off Airplane Mode first"),
        ("电量过低，无法开启反向供电", "Battery too low for OTG"),
        ("电池温度过高，无法开启反向供电", "Battery too hot for OTG"),
        ("电量过低已停止供电", "Low battery; OTG stopped"),
        ("电量即将耗尽", "Battery critically low"),
        ("低电量提示", "Low Battery"),
        ("请至少勾选 1 个 5G NR 频段", "Select at least 1 5G NR band"),
        ("请至少勾选 1 个 4G LTE 频段", "Select at least 1 4G LTE band"),
        ("正在搜索网络中，请等待扫描完成", "Scanning, please wait..."),
        ("已切换为自动选网...", "Switched to Auto Net..."),
        ("当前已为自动选网", "Already on Auto Net"),
        ("正在手动锁定运营商并重连数据...", "Locking carrier & redialing..."),
        ("APN 已设为自动默认，正在重拨生效...", "APN set to Auto, redialing..."),
        ("APN 已恢复自动默认，正在重拨...", "APN reset to Auto, redialing..."),
        ("APN 已设为 ", "APN set: "),
        ("，正在重拨生效...", ", redialing..."),
        ("，正在重拨...", ", redialing..."),
        ("承载协议已设为 ", "PDP set: "),
        ("已切换测速源", "Server switched"),
        ("正在启用 VoNR/VoLTE 语音...", "Enabling VoNR/VoLTE..."),
        ("正在关闭语音模块 (纯数据模式)...", "Disabling Voice (Data-only)..."),
        ("已转入语音留言答录", "Sent to voicemail"),
        ("收到新语音留言", "New Voicemail"),
        ("有新的未接来电", "New Missed Call"),
        ("Wi-Fi 热点与无线中继保持可用", "Wi-Fi & WISP remain active"),
        ("Wi-Fi 热点就绪 · 暂无接入终端", "Wi-Fi Ready · No Clients"),
        ("Wi-Fi 保持可用", "Wi-Fi Active"),
        ("上游网段与 LAN 冲突 · 请调整网段", "Upstream IP conflicts with LAN"),
        ("上游热点未连接 · 正在自动重连", "Upstream AP lost · Reconnecting"),
        ("已关联上游热点 · 正在获取 IP 地址", "Associated · Getting IP..."),
        ("无线密码验证 / 握手中...", "Authenticating Wi-Fi..."),
        ("点击前往 Wi-Fi 页面检查中继设置", "Check WISP settings in Wi-Fi"),
        ("正在获取 DHCP 地址", "Getting DHCP..."),
        ("上游信号 ", "Uplink "),
        ("上游 IP ", "Uplink IP "),
        ("中继异常 · ", "WISP Err · "),
        ("协商速率 ", "Link "),
        ("产品认证 · ", "Cert · "),
        ("当前设备功耗约 ", "Device Power ~"),
        ("5G NR 频段", "5G NR Bands"),
        ("4G LTE 频段", "4G LTE Bands"),
        ("已选 ", "Sel "),
        (" · 当前 ", " · Now "),
        ("主服务", "Serving"),
        ("信噪比", "SINR"),
        ("同步签约速率...", "Syncing AMBR..."),
        ("自动选择节点", "Auto Node"),
        ("自动选择", "Auto"),
        ("分流模式：", "Mode: "),
        (" · 面板端口 ", " · Port "),
        ("多节点可选", "Multi-Node"),
        ("直连与代理 IP", "IP & Geo"),
        # Build-12 StandBy + 60s Waveform + OTP + Device Block + Guest QR + Dual-SIM/SOH
        ("StandBy 副屏 · 大字时钟 + 实时曲线", "Desk Clock + 60s Graph"),
        ("开启独立隔离访客热点 (默认 2 小时)", "Isolated Guest AP (2h)"),
        ("实时网速 (60s)", "Live Speed (60s)"),
        ("实时网速曲线", "Live Speed Graph"),
        ("进入桌面时钟模式", "StandBy Desk Clock"),
        ("轻触任意处退出", "Tap anywhere to exit"),
        ("一键开启访客网络", "Start Guest Wi-Fi"),
        ("访客 Wi-Fi 已关闭", "Guest Wi-Fi Off"),
        ("60s 波形 · StandBy", "60s Wave · Clock"),
        ("限时隔离 · 二维码", "Timed · QR"),
        ("新设备已连入", "New Device Joined"),
        ("短信验证码", "Verification Code"),
        ("实时下载", "Download"),
        ("实时上传", "Upload"),
        ("实时曲线", "Speed Graph"),
        ("访客 Wi-Fi", "Guest Wi-Fi"),
        ("充电时钟", "Desk Clock"),
        ("终端隔离", "Isolated"),
        ("延长 1 小时", "+1 Hour"),
        ("立即关闭", "Close Now"),
        ("内置贴片卡", "Built-in eSIM"),
        ("外插实体卡", "Physical SIM"),
        ("当前数据卡", "Active SIM"),
        ("电池健康度", "Battery SOH"),
        ("充电循环", "Cycles"),
        # Net Control (SUB_NETCTL from upstream 6c07059) complete EN coverage
        ("蜂窝射频已关闭 · Wi-Fi 正常供电运行", "Cellular Off · Wi-Fi Active"),
        ("蜂窝射频已关闭 · Wi-Fi 保持可用", "Cellular Off · Wi-Fi On"),
        ("开启下方「移动数据」即可恢复联网", "Enable Mobile Data below"),
        ("管理蜂窝数据连接、重拨与射频状态", "Manage data, redial & radio"),
        ("关闭全部 5G/4G 射频收发以省电", "Disable 5G/4G radio to save"),
        ("正在断开并重建 5G/4G 会话...", "Reconnecting 5G/4G..."),
        ("重连基带数据并刷新运营商 IP", "Reconnect & refresh WAN IP"),
        ("允许通过蜂窝网络拨号上网", "Allow 5G/4G cellular data"),
        ("正在切换基带射频状态...", "Toggling RF state..."),
        ("未检测到可用 SIM 卡", "No SIM Detected"),
        ("正在搜索蜂窝网络...", "Searching Cellular..."),
        ("正在切换数据连接...", "Updating data..."),
        ("正在切换数据卡...", "Switching SIM..."),
        (" · 等待分配网络地址", " · Acquiring IP"),
        (" · IPv4/IPv6 双栈", " · Dual-Stack"),
        ("蜂窝数据连接已暂停", "Cellular data paused"),
        ("飞行模式下不可用", "Off in Airplane"),
        ("请先关闭飞行模式", "Turn off Airplane first"),
        ("正在切卡重拨...", "Switching SIM..."),
        ("飞行模式已开启", "Airplane Mode On"),
        ("切换后自动重连", "Auto-reconnects"),
        ("数据卡切换", "SIM Slot"),
        ("未插实体卡", "No SIM"),
        ("网络控制", "Net Ctrl"),
        ("请先关闭飞行模式再切换数据卡", "Turn off Airplane first"),
        ("正在切换至内置卡并自动重拨...", "Switching to eSIM..."),
        ("正在切换至外插卡并自动重拨...", "Switching to Ext SIM..."),
        ("正在切换数据卡，请稍候...", "Switching SIM..."),
        ("卡槽未检测到外插实体卡", "No Physical SIM found"),
        ("本机未检测到内置贴片卡", "No Built-in eSIM found"),
        ("当前已在使用内置贴片卡", "Already on Built-in eSIM"),
        ("当前已在使用外插实体卡", "Already on Physical SIM"),
        ("内置卡在线", "eSIM On"),
        ("内置卡待机", "eSIM Idle"),
        ("外插卡在线", "ExtSIM On"),
        ("外插卡待机", "ExtSIM Idle"),
        ("数据在线", "Data On"),
        ("数据已关", "Data Off"),
        ("搜索网络", "Searching"),
        ("切卡中...", "Switching..."),
        ("重拨中...", "Redialing..."),
        ("拨号中", "Dialing"),
        ("昨天", "Yesterday"),
        ("射频关闭", "RF Off"),
        ("数据暂停", "Paused"),
        ("当前使用", "Active"),
        ("点击切换", "Tap to use"),
        ("立即重拨", "Redial"),
        (" · 双栈", " · Dual"),
        ("内置卡", "eSIM"),
        ("外插卡", "Ext SIM"),
        ("切换中", "Switch"),
        ("搜索中", "Search"),
        ("无卡", "No SIM"),
        ("重连", "Dial..."),
        ("峰值 ", "Peak "),
        ("剩余 ", "Left "),
        ("密码: ", "Pass: "),
        ("知道了", "Dismiss"),
        ("已拉黑", "Blocked"),
        ("拉黑", "Block"),
        ("正在检测蜂窝直连出口与归属地", "Checking cellular exit IP..."),
        ("正在检测 IPv6 直连状态", "Checking direct IPv6..."),
        ("正在检测当前代理节点出口", "Checking proxy exit IP..."),
        ("正在检测代理 IPv6 状态", "Checking proxy IPv6..."),
        ("运营商网络归属地", "Carrier Exit Geo"),
        ("代理节点归属地", "Proxy Exit Geo"),
        ("等待新消息或测试通知", "Waiting for push or test"),
        ("发送成功", "Sent OK"),
        ("发送失败", "Send Failed"),
        ("最近通话记录", "Recent Calls"),
        (" · 呼出通话 ", " · Out "),
        (" · 呼入通话 ", " · In "),
        (" · 呼出未接通", " · Unanswered"),
        (" · 已转语音留言 ", " · Voicemail "),
        (" 呼入未接听", " Missed"),
        ("时长 ", "Dur "),
        (" 秒 · 请前往网页端收听", "s · Listen in Web UI"),
        (" · 请前往网页端收听", " · Listen in Web UI"),
        (" · 请前往网页后台收听", " · Listen in Web UI"),
        (" · 点击查看通话记录 ›", " · View Logs ›"),
        (" · 点击查看通话记录", " · View Logs"),
        (" · 点击查看记录 ›", " · View ›"),
        (" · 点击查看全文", " · Tap to read"),
        (" · 点击查看完整内容", " · Tap to read"),
        (" · 点击查看 ›", " · View ›"),
        ("点击查看记录 · 左滑可清除通知", "Tap to view · Swipe left to clear"),
        (" · SIP 话机在线", " · SIP Online"),
        (" · 查看通话与留言", " · Calls & VM"),
        (" · 等待 IMS 注册", " · Waiting IMS"),
        ("语音已开启", "Voice On"),
        ("VoNR/VoLTE 就绪", "VoNR/VoLTE Ready"),
        (" · 锁屏同步", " · Synced"),
        ("含 ", "+"),
        (" 款自制", " custom"),
        (" · 聚合带宽 ", " · BW "),
        ("18W 快速反向供电", "18W Fast OTG"),
        ("18W 快充待命", "18W Fast Ready"),
        ("反向供电待命", "OTG Ready"),
        ("供电与供网", "Power + USB"),
        (" · 健康度 ", " · Health "),
        (" 次", " cyc"),
        ("加密 ", "Sec "),
        (" · 搜索中", " · Scanning"),
        ("无线接入", "WiFi"),
        (" 在线", " On"),
        (" 就绪", " Ready"),
        ("当前生效：", "Active: "),
        ("手动：", "Manual: "),
        ("模式：自动默认 (随卡匹配)", "Mode: Auto (SIM match)"),
        ("移动 cmnet", "CMCC cmnet"),
        ("联通 3gnet", "CUCC 3gnet"),
        ("电信 ctnet", "CTCC ctnet"),
        ("广电 cbnet", "CBN cbnet"),
        ("物联 cmiot", "IoT cmiot"),
        ("请选择运营商", "Select Carrier"),
        (" · 禁止接入", " · Forbidden"),
        (" · 当前驻留", " · Active"),
        ("锁定驻留", "Lock"),
        ("手动驻留", "Manual"),
        ("备用节点", "Backup"),
        ("正在测速：", "Testing: "),
        ("当前测速源：", "Server: "),
        (" · 内核 ", " · Kernel "),
        ("(空短信)", "(Empty SMS)"),
        ("(无内容)", "(No Content)"),
        ("未找到该条短信", "SMS not found"),
        ("星期X HH:MM", "Day HH:MM"),
        ("星期", ""),
        ("企微+TG", "WeCom+TG"),
        ("米哈游 CDN", "miHoYo CDN"),
        ("腾讯云 CDN", "Tencent CDN"),
        ("默认代理", "Proxy"),
        ("移动", "CMCC"),
        ("联通", "CUCC"),
        ("电信", "CTCC"),
        ("广电", "CBN"),
        ("无", "None"),
        ("搜", "Scan"),
        ("台", ""),
        ("一", "Mon"), ("二", "Tue"), ("三", "Wed"), ("四", "Thu"), ("五", "Fri"), ("六", "Sat"),
        ("飞行模式已开启", "Airplane Mode On"),
        ("正在搜索网络...", "Searching network..."),
        ("未读留言", "Unread VM"),
        ("当前电量 / 供电状态", "Battery / Power Status"),
        ("当前暂无有线或无线终端接入", "No wired or wireless clients"),
        ("通知分组标识", "Notify Group"),
        ("反向供电：供电与 USB 网络", "OTG: Power + USB LAN"),
        ("正在解除小区锁定并恢复原制式...", "Unlocking cell & restoring mode..."),
        (" 秒", "s"),
        ("M月D日 HH:MM", "M/D HH:MM"),
        ("2048 · 贪吃蛇 · 飞跃 · 扫雷", "2048 · Snake · Flappy · Mines"),
        ("6 款液态玻璃小游戏", "6 Liquid Glass Games"),
        ("小游戏", "Games"),
        ("贪吃蛇", "Snake"),
        ("点击飞跃", "Flappy"),
        ("经典扫雷", "Mines"),
        ("俄罗斯方块", "Tetris"),
        ("弹珠消块", "Ballz"),
        ("游戏结束", "Game Over"),
        ("点击开始", "Tap to Start"),
        ("胜利!", "You Win!"),
        ("得分 ", "Score "),
        ("最高 ", "Best "),
        ("得分", "Score"),
        ("最高", "Best"),
        ("剩余", "Left"),
        ("下一个", "Next"),
        ("消行", "Lines"),
        ("速降", "Drop"),
        ("球数", "Balls"),
        ("发射", "Fire"),
        ("加速", "Fast"),
        ("重开", "Reset"),
        ("挖开", "Dig"),
        ("标旗", "Flag"),
        ("月", "/"),
        ("日", ""),
    ]
    en_pairs = _lcd_en_overrides(en_pairs)
    _have = {a for a, _ in en_pairs}
    for a, b in load_en_extra():
        if a not in _have and "%" not in a and "\\" not in a and "\n" not in a:
            en_pairs.append((a, b))
            _have.add(a)
    _cq = lambda t: t.replace("\\", "\\\\").replace('"', '\\"')
    en_pairs = [(_cq(a), _cq(b)) for a, b in en_pairs]
    en_pairs.sort(key=lambda kv: len(kv[0]), reverse=True)
    en_lines = ",\n".join(f'    {{ "{a}", "{b}" }}' for a, b in en_pairs)

    return f"""
/* ==== U60 Pro Independent Trilingual LCD Engine (0=zh-CN, 1=zh-TW, 2=EN) ==== */
#define LCD_LANG_PATH "/etc/u60-screen-lang"
static int g_lcd_lang = 0;
static int g_lcd_lang_loaded = 0;

int gfx_get_lang(void)
{{
    if (!g_lcd_lang_loaded) {{
        g_lcd_lang_loaded = 1;
        FILE *fp = fopen(LCD_LANG_PATH, "r");
        if (fp) {{
            int v = 0;
            if (fscanf(fp, "%d", &v) == 1 && v >= 0 && v <= 2) g_lcd_lang = v;
            fclose(fp);
        }}
    }}
    return g_lcd_lang;
}}

void gfx_set_lang(int lang)
{{
    if (lang < 0 || lang > 2) lang = 0;
    g_lcd_lang = lang;
    g_lcd_lang_loaded = 1;
    FILE *fp = fopen(LCD_LANG_PATH, "w");
    if (fp) {{
        fprintf(fp, "%d\\n", lang);
        fclose(fp);
    }}
}}

typedef struct {{ uint32_t s; uint32_t t; }} s2t_cp_t;
static const s2t_cp_t g_s2t_cp[] = {{
{cp_lines}
}};
static const int g_s2t_cp_n = (int)(sizeof(g_s2t_cp) / sizeof(g_s2t_cp[0]));

typedef struct {{ const char *src; const char *dst; }} lcd_tr_pair_t;
static const lcd_tr_pair_t g_tw_words[] = {{
{tw_lines}
}};
static const int g_tw_words_n = (int)(sizeof(g_tw_words) / sizeof(g_tw_words[0]));

static const lcd_tr_pair_t g_en_pairs[] = {{
{en_lines}
}};
static const int g_en_pairs_n = (int)(sizeof(g_en_pairs) / sizeof(g_en_pairs[0]));

static uint32_t lookup_s2t(uint32_t cp)
{{
    int lo = 0, hi = g_s2t_cp_n - 1;
    while (lo <= hi) {{
        int mid = (lo + hi) >> 1;
        if (g_s2t_cp[mid].s == cp) return g_s2t_cp[mid].t;
        if (g_s2t_cp[mid].s < cp) lo = mid + 1;
        else hi = mid - 1;
    }}
    return cp;
}}

static int utf8_put(uint32_t cp, char *dst, size_t rem)
{{
    if (cp < 0x80 && rem >= 1) {{ dst[0] = (char)cp; return 1; }}
    if (cp < 0x800 && rem >= 2) {{
        dst[0] = (char)(0xC0 | (cp >> 6));
        dst[1] = (char)(0x80 | (cp & 0x3F));
        return 2;
    }}
    if (cp < 0x10000 && rem >= 3) {{
        dst[0] = (char)(0xE0 | (cp >> 12));
        dst[1] = (char)(0x80 | ((cp >> 6) & 0x3F));
        dst[2] = (char)(0x80 | (cp & 0x3F));
        return 3;
    }}
    if (rem >= 4) {{
        dst[0] = (char)(0xF0 | (cp >> 18));
        dst[1] = (char)(0x80 | ((cp >> 12) & 0x3F));
        dst[2] = (char)(0x80 | ((cp >> 6) & 0x3F));
        dst[3] = (char)(0x80 | (cp & 0x3F));
        return 4;
    }}
    return 0;
}}

static void apply_str_table(const char *in, char *out, size_t cap,
                            const lcd_tr_pair_t *tbl, int n)
{{
    size_t oi = 0;
    const char *p = in;
    while (*p && oi + 1 < cap) {{
        int matched = 0;
        for (int i = 0; i < n; i++) {{
            if (tbl[i].src[0] == *p) {{
                size_t sl = strlen(tbl[i].src);
                if (strncmp(p, tbl[i].src, sl) == 0) {{
                    size_t dl = strlen(tbl[i].dst);
                    if (oi + dl < cap) {{
                        memcpy(out + oi, tbl[i].dst, dl);
                        oi += dl;
                    }}
                    p += sl;
                    matched = 1;
                    break;
                }}
            }}
        }}
        if (!matched) out[oi++] = *p++;
    }}
    out[oi] = '\\0';
}}

/* User data (SMS bodies, senders) must never be translated: callers wrap it in
 * gfx_lang_raw(1) ... gfx_lang_raw(0). */
static int g_lcd_raw = 0;
void gfx_lang_raw(int on)
{{
    g_lcd_raw = on ? 1 : 0;
}}

static const char *gfx_lang_tr(const char *utf8, char *out, size_t cap)
{{
    int lang = gfx_get_lang();
    if (lang == 0 || g_lcd_raw || !utf8 || !*utf8) return utf8;
    /* Keep literal language names untranslated */
    if (!strcmp(utf8, "简体中文") || !strcmp(utf8, "繁體中文") || !strcmp(utf8, "English") || !strcmp(utf8, "语言 / Language"))
        return utf8;
    /* Fast ASCII check: skip if no non-ASCII bytes */
    int has_mb = 0;
    for (const char *q = utf8; *q; q++) {{
        if ((unsigned char)*q >= 0x80) {{ has_mb = 1; break; }}
    }}
    if (!has_mb) return utf8;

    if (lang == 2) {{
        apply_str_table(utf8, out, cap, g_en_pairs, g_en_pairs_n);
        return out;
    }}
    /* lang == 1 (Traditional Chinese) with FT_Get_Char_Index missing-glyph fallback */
    char mid[512];
    apply_str_table(utf8, mid, sizeof(mid), g_tw_words, g_tw_words_n);
    size_t oi = 0;
    const char *p = mid;
    uint32_t cp;
    while ((cp = next_utf8(&p)) != 0 && oi + 4 < cap) {{
        if (cp >= 0x4E00 && cp <= 0x9FFF) {{
            uint32_t tc = lookup_s2t(cp);
            if (tc != cp && (!g_face_ui || FT_Get_Char_Index(g_face_ui, tc) != 0))
                cp = tc;
        }}
        oi += (size_t)utf8_put(cp, out + oi, cap - 1 - oi);
    }}
    out[oi] = '\\0';
    return out;
}}

/* Translate a UI label once (used to build mixed "label · raw user data" strings) */
const char *gfx_tr(const char *utf8, char *out, size_t cap)
{{
    int saved = g_lcd_raw;
    g_lcd_raw = 0;
    const char *r = gfx_lang_tr(utf8, out, cap);
    g_lcd_raw = saved;
    if (r != out) {{
        snprintf(out, cap, "%s", r ? r : "");
    }}
    return out;
}}
"""


def patch_native_screen():
    # 1. native-screen/include/gfx.h
    gh = ROOT / "native-screen" / "include" / "gfx.h"
    s = gh.read_text(encoding="utf-8")
    if "gfx_get_lang" not in s:
        s = s.replace(
            "void gfx_fonts_close(void);",
            "void gfx_fonts_close(void);\nint  gfx_get_lang(void);\nvoid gfx_set_lang(int lang);\nvoid gfx_lang_raw(int on);\nconst char *gfx_tr(const char *utf8, char *out, size_t cap);",
            1,
        )
        gh.write_text(s, encoding="utf-8")

    # 2. native-screen/src/gfx.c
    gc = ROOT / "native-screen" / "src" / "gfx.c"
    s = gc.read_text(encoding="utf-8")
    if "gfx_lang_tr" not in s:
        anchor = "int gfx_text_width(int font, int size_px, const char *utf8)\n{"
        assert anchor in s, "Could not locate gfx_text_width in gfx.c"
        s = s.replace(
            anchor,
            _build_lcd_i18n_c() + "\n" + anchor + "\n    char _trb[512];\n    utf8 = gfx_lang_tr(utf8, _trb, sizeof(_trb));",
            1,
        )
        b_anchor = "int gfx_text_base(gfx_ctx_t *g, int font, int size_px, int x, int base_y,\n                  const char *utf8, gfx_col_t col, int alpha, int align)\n{"
        assert b_anchor in s, "Could not locate gfx_text_base in gfx.c"
        s = s.replace(
            b_anchor,
            b_anchor + "\n    char _trb[512];\n    utf8 = gfx_lang_tr(utf8, _trb, sizeof(_trb));",
            1,
        )
        v_anchor = "int gfx_text_vcenter(gfx_ctx_t *g, int font, int size_px, int x, int cy,\n                     const char *utf8, gfx_col_t col, int alpha, int align)\n{"
        assert v_anchor in s, "Could not locate gfx_text_vcenter in gfx.c"
        s = s.replace(
            v_anchor,
            v_anchor + "\n    char _trb[512];\n    utf8 = gfx_lang_tr(utf8, _trb, sizeof(_trb));",
            1,
        )
        gc.write_text(s, encoding="utf-8")

    # 2b. Refine PIN backspace icon in gfx.c (sleek thin-stroke iOS rounded backspace)
    s_gc = gc.read_text(encoding="utf-8")
    old_bs = """    float x_tip = cx - 11.0f;
    float x_shl = cx - 4.6f;
    float x_r0  = cx + 9.0f;
    float x_r1  = cx + 10.6f;
    float y_top = cy - 7.2f;
    float y_bot = cy + 7.2f;
    float sw    = 1.75f;"""
    if old_bs in s_gc:
        new_bs = """    float x_tip = cx - 10.5f;
    float x_shl = cx - 4.0f;
    float x_r0  = cx + 8.5f;
    float x_r1  = cx + 10.5f;
    float y_top = cy - 6.8f;
    float y_bot = cy + 6.8f;
    float sw    = 1.40f;"""
        s_gc = s_gc.replace(old_bs, new_bs, 1)
        gc.write_text(s_gc, encoding="utf-8")

    # 3. native-screen/include/state.h (OpenClash multi-group)
    sh = ROOT / "native-screen" / "include" / "state.h"
    s = sh.read_text(encoding="utf-8")
    assert "#define MAX_OC_NODES" in s
    if "MAX_OC_GROUPS" not in s:
        # 96 groups / 64 nodes: large configs have 50+ groups and a GLOBAL list of 58
        s = s.replace("#define MAX_OC_NODES  32", "#define MAX_OC_NODES  64\n#define MAX_OC_GROUPS 96", 1)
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

    # 4. native-screen/src/state.c (OpenClash multi-group)
    sc = ROOT / "native-screen" / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "g_oc_active_grp" not in s:
        s = s.replace(
            '#define OC_CACHE     "/tmp/u60-scr-oc.json"',
            '#define OC_CACHE     "/tmp/u60-scr-oc.json"\nstatic char g_oc_active_grp[32] = "";',
            1,
        )
        parse_anchor = '    char nodes_arr[8192];\n    if (json_get(buf, "nodes", nodes_arr, sizeof(nodes_arr))) {'
        assert parse_anchor in s, "Could not locate parse_oc_cache anchor in state.c"
        grp_parse = """    static char grps_arr[16384];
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
        s = s.replace("    char nodes_arr[8192];\n", "    static char nodes_arr[16384];\n", 1)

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

    # 5. native-screen/src/ui_main.c (OpenClash 2-level UI + Language Picker in Screen Settings)
    um = ROOT / "native-screen" / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    assert "ACT_OC_TEST," in s
    if "ACT_OC_GROUP," not in s:
        s = s.replace("ACT_OC_TEST,", "ACT_OC_TEST,\n    ACT_OC_GROUP,\n    ACT_OC_GRP_BACK,\n    ACT_LANG_SET,", 1)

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
    if old_loop in s:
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

    # Redesign Lockscreen bottom pill (chevron cleanly above auto-sized pill, zero overlap/overflow)
    old_cover_pill = """    /* Bottom Enter Pill */
    gfx_glass_card(g, 106, 438, 108, 26, 13, 0);
    gfx_chevron_up(g, 124.0f, 451.0f, 4.2f, th->txt_main, 255);
    gfx_text_vcenter(g, FONT_UI, 12, 166, 451, "上滑解锁", th->txt_sub, 255, ALIGN_CENTER);
    gfx_hit_add(g, 60, 420, 200, 56, ACT_EXIT_COVER, 0);"""
    assert old_cover_pill in s, "Could not locate lockscreen pill in ui_main.c"
    new_cover_pill = """    /* Bottom Enter Pill (chevron centered cleanly above auto-width frosted pill) */
    gfx_chevron_up(g, 160.0f, 424.0f, 4.5f, th->txt_main, 235);
    int pill_tw = gfx_text_width(FONT_UI, 12, "上滑解锁");
    int pill_w = pill_tw + 40;
    if (pill_w < 112) pill_w = 112;
    if (pill_w > 236) pill_w = 236;
    gfx_glass_card(g, 160 - pill_w / 2, 437, pill_w, 28, 14, 0);
    gfx_text_vcenter(g, FONT_UI, 12, 160, 451, "上滑解锁", th->txt_sub, 255, ALIGN_CENTER);
    gfx_hit_add(g, 40, 416, 240, 60, ACT_EXIT_COVER, 0);"""
    s = s.replace(old_cover_pill, new_cover_pill, 1)

    # Add Language Picker Card at bottom of draw_sub_screen()
    scr_ret = "        gfx_hit_add(g, bx, by, 136, 28, ACT_THEME_SET, i);\n    }\n    return y + t_card_h + 10;"
    assert scr_ret in s, "Could not locate draw_sub_screen return in ui_main.c"
    lang_picker = """        gfx_hit_add(g, bx, by, 136, 28, ACT_THEME_SET, i);
    }
    y += t_card_h + 8;

    /* 5. Independent Screen Language Card (简体中文 / 繁體中文 / English) */
    gfx_glass_card(g, 10, y, 300, 78, 16, 0);
    gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22, "语言 / Language", th->txt_main, 255, ALIGN_LEFT);
    static const char *lang_lbls[3] = { "简体中文", "繁體中文", "English" };
    int cur_l = gfx_get_lang();
    for (int li = 0; li < 3; li++) {
        int lx = 20 + li * 96, ly = y + 40;
        int lon = (cur_l == li);
        gfx_round_rect(g, lx, ly, 88, 28, 10,
                       lon ? th->accent : RGB(255, 255, 255), lon ? 230 : 22,
                       RGB(255, 255, 255), lon ? 55 : 28);
        gfx_text_vcenter(g, FONT_UI, 12, lx + 44, ly + 14, lang_lbls[li],
                         lon ? RGB(255, 255, 255) : th->txt_sub, 255, ALIGN_CENTER);
        gfx_hit_add(g, lx, ly, 88, 28, ACT_LANG_SET, li);
    }
    return y + 88;"""
    s = s.replace(scr_ret, lang_picker, 1)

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
        break;
    case ACT_LANG_SET:
        gfx_set_lang(param);
        show_toast(nv, param == 0 ? "简体中文" : (param == 1 ? "繁體中文" : "English"), now_ms);
        break;"""
    s = s.replace(old_act, new_act, 1)

    # 6. Built-in 4-in-1 Touch Arcade (2048, Snake, Flappy Bird, Minesweeper)
    gm_src = CUSTOM_DIR / "u60_games.h"
    if gm_src.is_file():
        (ROOT / "native-screen" / "include" / "u60_games.h").write_text(
            gm_src.read_text(encoding="utf-8"), encoding="utf-8"
        )
        if '#include "u60_games.h"' not in s:
            s = s.replace('#include "touch_input.h"', '#include "touch_input.h"\n#include "u60_games.h"', 1)
            s = s.replace("    SUB_NETMODE    = 19,", "    SUB_NETMODE    = 19,\n    SUB_GAMES      = 80,", 1)
            # Card 5 in draw_sub_tools (SUB_TOOLS)
            old_tools_end = "    gfx_hit_add(g, 246, 374, 64, 86, ACT_VOICE_TOGGLE, 0);\n    return 468;"
            assert old_tools_end in s, "Could not locate draw_sub_tools end in ui_main.c"
            new_tools_end = """    gfx_hit_add(g, 246, 374, 64, 86, ACT_VOICE_TOGGLE, 0);

    /* Card 5: 6-in-1 Liquid Glass Touch Arcade (2048, Snake, Flappy, Mines, Tetris, Ballz) */
    gfx_glass_card(g, 10, 468, 300, 72, 16, 0);
    gfx_round_rect(g, 22, 488, 32, 32, 8, RGB(139, 92, 246), 225, RGB(255, 255, 255), 35);
    gfx_text_vcenter(g, FONT_NUM, 10, 38, 504, "PLAY", RGB(255, 255, 255), 255, ALIGN_CENTER);
    gfx_text_vcenter(g, FONT_UI, 14, 64, 496, "小游戏", th->txt_main, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_UI, 11, 64, 518, "6 款液态玻璃小游戏", th->txt_muted, 235, ALIGN_LEFT);
    gfx_chevron_right(g, 294.0f, 504.0f, 4.5f, th->txt_sub, 245);
    gfx_hit_add(g, 10, 468, 300, 72, ACT_OPEN_SUB, SUB_GAMES);
    return 552;"""
            s = s.replace(old_tools_end, new_tools_end, 1)

            # Title & body dispatch in draw_sub_page
            s = s.replace(
                '    case SUB_TOOLS:     title = "应用"; break;',
                '    case SUB_TOOLS:     title = "应用"; break;\n    case SUB_GAMES:     title = games_title(); if (games_in_game()) { rtag = "重开"; ract = GACT_RESET; } break;',
                1,
            )
            s = s.replace(
                "    case SUB_VOICE_LOG:  end_y = draw_sub_voice_log(g, s, nv, th); break;",
                "    case SUB_VOICE_LOG:  end_y = draw_sub_voice_log(g, s, nv, th); break;\n    case SUB_GAMES:      end_y = games_draw(g, now_ms, th); break;",
                1,
            )

            # Action dispatch & back-to-hub in handle_action
            s = s.replace(
                "static void handle_action(int act, int param, int tap_x, ui_nav_t *nv, u60_state_t *s,\n                          int *screen_on, uint32_t now_ms)\n{\n    switch (act) {",
                "static void handle_action(int act, int param, int tap_x, ui_nav_t *nv, u60_state_t *s,\n                          int *screen_on, uint32_t now_ms)\n{\n    if (games_handle_action(act, param, now_ms)) return;\n    switch (act) {",
                1,
            )
            s = s.replace(
                "    case ACT_BACK_MAIN:\n        if (nv->subpage == SUB_SMS_DETAIL) {",
                "    case ACT_BACK_MAIN:\n        if (nv->subpage == SUB_GAMES && games_back()) {\n            nv->scroll_y = 0;\n            break;\n        }\n        if (nv->subpage == SUB_SMS_DETAIL) {",
                1,
            )

            # High-FPS tick when Snake or Flappy is running
            s = s.replace(
                "                state_nbr_tick(&st, nv.subpage == SUB_NBR, 1, now);",
                "                state_nbr_tick(&st, nv.subpage == SUB_NBR, 1, now);\n                if (nv.subpage == SUB_GAMES && games_needs_tick()) { busy_anim = 1; if (games_tick(now)) dirty = 1; }",
                1,
            )

            # Swipe gesture support inside 2048 & Snake
            old_swipe_hook = "                    } else if (nv.subpage != SUB_NONE && nv.max_scroll_y > 0 &&"
            assert old_swipe_hook in s, "Could not locate subpage swipe hook in ui_main.c"
            new_swipe_hook = """                    } else if (nv.subpage == SUB_GAMES && games_in_game() && (abs(sdx) > 26 || abs(sdy) > 26)) {
                        int gdir = (abs(sdx) > abs(sdy)) ? (sdx > 0 ? 1 : 3) : (sdy > 0 ? 2 : 0);
                        games_swipe(gdir);
                        dirty = 1;
                    } else if (nv.subpage != SUB_NONE && nv.max_scroll_y > 0 &&"""
            s = s.replace(old_swipe_hook, new_swipe_hook, 1)

    # 7. Built-in 5 Power Features (StandBy, 60s Waveform, OTP Popup, New Device Toast+Block, Guest QR)
    ex_src = CUSTOM_DIR / "u60_extras.h"
    if ex_src.is_file():
        (ROOT / "native-screen" / "include" / "u60_extras.h").write_text(
            ex_src.read_text(encoding="utf-8"), encoding="utf-8"
        )
        if '#include "u60_extras.h"' not in s:
            s = s.replace('#include "u60_games.h"', '#include "u60_games.h"\n#include "u60_extras.h"', 1)
            s = s.replace(
                "    SUB_GAMES      = 80,",
                "    SUB_GAMES      = 80,\n    SUB_WAVEFORM   = 81,\n    SUB_GUEST      = 82,",
                1,
            )
            # Two compact half-width cards below Games in draw_sub_tools
            old_gm_ret = "    gfx_hit_add(g, 10, 468, 300, 72, ACT_OPEN_SUB, SUB_GAMES);\n    return 552;"
            assert old_gm_ret in s, "Could not locate Games card end in draw_sub_tools"
            new_gm_ret = """    gfx_hit_add(g, 10, 468, 300, 72, ACT_OPEN_SUB, SUB_GAMES);

    /* Row 6: Live 60s Speed Waveform / StandBy & Timed Guest Wi-Fi QR */
    gfx_glass_card(g, 10, 548, 146, 66, 14, 0);
    gfx_text_vcenter(g, FONT_UI, 13, 22, 570, "实时曲线", th->txt_main, 255, ALIGN_LEFT);
    gfx_chevron_right(g, 144.0f, 570.0f, 3.6f, th->txt_muted, 210);
    gfx_text_vcenter(g, FONT_UI, 10, 22, 594, "60s 波形 · StandBy", th->txt_muted, 235, ALIGN_LEFT);
    gfx_hit_add(g, 10, 548, 146, 66, ACT_OPEN_SUB, SUB_WAVEFORM);

    gfx_glass_card(g, 164, 548, 146, 66, 14, 0);
    gfx_text_vcenter(g, FONT_UI, 13, 176, 570, "访客 Wi-Fi", th->txt_main, 255, ALIGN_LEFT);
    gfx_chevron_right(g, 298.0f, 570.0f, 3.6f, th->txt_muted, 210);
    gfx_text_vcenter(g, FONT_UI, 10, 176, 594, "限时隔离 · 二维码", th->txt_muted, 235, ALIGN_LEFT);
    gfx_hit_add(g, 164, 548, 146, 66, ACT_OPEN_SUB, SUB_GUEST);
    return 626;"""
            s = s.replace(old_gm_ret, new_gm_ret, 1)

            # Auto-StandBy toggle row below Language card in draw_sub_screen()
            old_lang_ret = "        gfx_hit_add(g, lx, ly, 88, 28, ACT_LANG_SET, li);\n    }\n    return y + 88;"
            assert old_lang_ret in s, "Could not locate Language card return in draw_sub_screen"
            new_lang_ret = """        gfx_hit_add(g, lx, ly, 88, 28, ACT_LANG_SET, li);
    }
    y += 86;
    ex_load_prefs();
    gfx_glass_card(g, 10, y, 300, 48, 14, g_ex.standby_auto);
    gfx_text_vcenter(g, FONT_UI, 13, 22, y + 24, "充电时钟", th->txt_main, 255, ALIGN_LEFT);
    gfx_switch(g, 252, y + 12, g_ex.standby_auto, th->accent);
    gfx_hit_add(g, 10, y, 300, 48, EX_ACT_STANDBY_AUTO, 0);
    return y + 58;"""
            s = s.replace(old_lang_ret, new_lang_ret, 1)

            # 1-Tap Block/Unblock pill button on wireless clients in draw_sub_clients()
            old_cli_top = "static int draw_sub_clients(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{\n    char buf[96], hfit[48];"
            assert old_cli_top in s, "Could not locate draw_sub_clients in ui_main.c"
            s = s.replace(
                old_cli_top,
                old_cli_top + "\n    ex_reload_blocked(0, 0);",
                1,
            )
            old_cli_end = "        gfx_text_vcenter(g, FONT_UI, 11, 296, y + 43, buf, th->txt_sub, 240, ALIGN_RIGHT);\n        y += 72;"
            assert old_cli_end in s, "Could not locate draw_sub_clients loop end in ui_main.c"
            new_cli_end = """        if (!cl->wired && cl->mac[0]) {
            int is_blk = ex_is_mac_blocked(cl->mac);
            gfx_round_rect(g, 246, y + 32, 54, 24, 10,
                           is_blk ? RGB(100, 116, 139) : RGB(239, 68, 68), is_blk ? 60 : 55,
                           is_blk ? RGB(148, 163, 184) : RGB(248, 113, 113), 130);
            gfx_text_vcenter(g, FONT_UI, 11, 273, y + 44, is_blk ? "已拉黑" : "拉黑",
                             is_blk ? RGB(226, 232, 240) : RGB(254, 202, 202), 255, ALIGN_CENTER);
            gfx_hit_add(g, 240, y + 26, 66, 34, EX_ACT_CLIENT_BLOCK, i);
        } else {
            gfx_text_vcenter(g, FONT_UI, 11, 296, y + 43, buf, th->txt_sub, 240, ALIGN_RIGHT);
        }
        y += 72;"""
            s = s.replace(old_cli_end, new_cli_end, 1)

            # Title & body dispatch for SUB_WAVEFORM and SUB_GUEST
            s = s.replace(
                '    case SUB_GAMES:     title = games_title(); if (games_in_game()) { rtag = "重开"; ract = GACT_RESET; } break;',
                '    case SUB_GAMES:     title = games_title(); if (games_in_game()) { rtag = "重开"; ract = GACT_RESET; } break;\n    case SUB_WAVEFORM:  title = "实时网速曲线"; break;\n    case SUB_GUEST:     title = "访客 Wi-Fi"; break;',
                1,
            )
            s = s.replace(
                "    case SUB_GAMES:      end_y = games_draw(g, now_ms, th); break;",
                "    case SUB_GAMES:      end_y = games_draw(g, now_ms, th); break;\n    case SUB_WAVEFORM:   end_y = ex_draw_sub_waveform(g, s, th); break;\n    case SUB_GUEST:      end_y = ex_draw_sub_guest(g, now_ms, th); break;",
                1,
            )

            # Overlays in render_frame (dev toast -> OTP popup -> StandBy Desk Clock)
            old_toast_draw = "    if (nv->toast[0] && ms_before(now_ms, nv->toast_until)) {"
            assert old_toast_draw in s, "Could not locate toast render in ui_main.c"
            new_toast_draw = """    ex_draw_dev_toast(g, now_ms);
    ex_draw_otp_overlay(g, now_ms, th);
    if (g_ex.standby_on && !is_voice_call_active(s)) ex_draw_standby(g, s, th);

    if (nv->toast[0] && ms_before(now_ms, nv->toast_until)) {"""
            s = s.replace(old_toast_draw, new_toast_draw, 1)

            # Action dispatch in handle_action
            s = s.replace(
                "    if (games_handle_action(act, param, now_ms)) return;",
                "    ex_note_input(now_ms);\n    if (act == EX_ACT_DEV_TOAST) { g_ex.dev_toast_until = 0; nv->subpage = SUB_CLIENTS; nv->scroll_y = 0; return; }\n    if (ex_handle_action(act, param, s, now_ms)) return;\n    if (games_handle_action(act, param, now_ms)) return;",
                1,
            )

            # Fix Net page 3-column quick tiles (Neighbors | Band Lock | Net Ctrl) so title never overlaps '>'
            s = s.replace(
                'gfx_text_vcenter(g, FONT_UI, 14, cx + 11, 169, a_t[i], th->txt_main, 255, ALIGN_LEFT);',
                'gfx_text_vcenter(g, FONT_UI, 13, cx + 10, 169, a_t[i], th->txt_main, 255, ALIGN_LEFT);',
                1,
            )

            # Dynamic spinner positioning in draw_sub_ipcheck so English "Checking..." never overlaps spinner
            s = s.replace(
                'gfx_spinner(g, 248.0f, (float)(y + 21), 4.6f, 1.6f, now_ms, RGB(52, 211, 153));',
                'gfx_spinner(g, 296.0f - (float)gfx_text_width(FONT_UI, 11, "查询中") - 10.0f, (float)(y + 21), 4.6f, 1.6f, now_ms, RGB(52, 211, 153));',
                1,
            )
            s = s.replace(
                'gfx_spinner(g, 248.0f, (float)(y + 21), 4.6f, 1.6f, now_ms, RGB(96, 165, 250));',
                'gfx_spinner(g, 296.0f - (float)gfx_text_width(FONT_UI, 11, "查询中") - 10.0f, (float)(y + 21), 4.6f, 1.6f, now_ms, RGB(96, 165, 250));',
                1,
            )
            s = s.replace(
                'gfx_spinner(g, 100.0f, (float)(y + 24), 6.0f, 1.8f, now_ms, RGB(147, 197, 253));',
                'gfx_spinner(g, 168.0f - (float)gfx_text_width(FONT_UI, 14, "正在刷新出口 IP...") * 0.5f - 12.0f, (float)(y + 24), 6.0f, 1.8f, now_ms, RGB(147, 197, 253));',
                1,
            )

            # 1s background tick for 60s waveform, auto-StandBy, OTP & new device detection
            s = s.replace(
                "                if (nv.subpage == SUB_GAMES && games_needs_tick()) { busy_anim = 1; if (games_tick(now)) dirty = 1; }",
                "                if (nv.subpage == SUB_GAMES && games_needs_tick()) { busy_anim = 1; if (games_tick(now)) dirty = 1; }\n                if (ex_tick(&st, now, nv.locked || nv.pin_edit || nv.subpage == SUB_GAMES || is_voice_call_active(&st))) dirty = 1;",
                1,
            )

    um.write_text(s, encoding="utf-8")
    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        srcs = [
            str(ROOT / "native-screen" / "src" / "state.c"),
            str(ROOT / "native-screen" / "src" / "ui_main.c"),
        ]
        if inc_ft:
            srcs.append(str(ROOT / "native-screen" / "src" / "gfx.c"))
        subprocess.run(
            [
                "gcc",
                "-std=c11",
                "-fsyntax-only",
                "-Wall",
                "-Wextra",
                "-Wno-unused-parameter",
                "-D_GNU_SOURCE",
                f"-I{ROOT / 'native-screen' / 'include'}",
                *[f"-I{p}" for p in inc_ft],
                *srcs,
            ],
            check=True,
        )
        print(f"[OK] GCC syntax/type preflight passed for {len(srcs)} native-screen C units!")
    print("[OK] Patched native-screen (2-level OpenClash + trilingual LCD + 4-in-1 Games + 5 Power Features)")


# ---------------------------------------------------------------------------
# 8. In-place upgrade script fix (auto-detect 25.12 + unique build version dir)
# ---------------------------------------------------------------------------
def patch_installer():
    run_num = os.environ.get("GITHUB_RUN_NUMBER", "custom")
    rel_url = f"https://github.com/Jasper2026AI/openwrt-Mu5250/releases/download/build-{run_num}"
    inst = ROOT / "boot-takeover" / "u60-install.sh.in"
    if inst.is_file():
        s = inst.read_text(encoding="utf-8")
        # Preserve upstream 8f4534c A/B slot auto-cleanup; just ensure 25.12-SNAPSHOT is auto-detected
        s = s.replace("grep -q '25\\.12\\.6' /etc/openwrt_release", "grep -q '25\\.12' /etc/openwrt_release", 1)
        inst.write_text(s, encoding="utf-8")
    bfs = ROOT / "scripts" / "build-from-source.sh"
    if bfs.is_file():
        s = bfs.read_text(encoding="utf-8")
        s = s.replace('BASE_URL="http://192.168.0.2:8000"', f'BASE_URL="{rel_url}"', 1)
        bfs.write_text(s, encoding="utf-8")
    print(f"[OK] Patched installer (A/B slots preserved, auto-detect 25.12, DEFAULT_BASE_URL={rel_url})")


# ---------------------------------------------------------------------------
# 9. SMS / user data is never translated + complete English coverage
#    - Anything inside an element with translate="no" is left untouched by the
#      LuCI (u60-tr.js) and mobile (/u60/i18n.js) translators; the LCD uses
#      gfx_lang_raw(). SMS bodies, senders, drafts and push history are marked.
#    - Extra zh->en phrases (i18n-en-extra.json) are merged into all three engines.
# ---------------------------------------------------------------------------
def _sub1(s, old, new, what):
    assert old in s, f"Could not locate {what}"
    return s.replace(old, new, 1)



# ---------------------------------------------------------------------------
# 9z. Speed test page (upstream luci-app-speedtest Lua template): English menu title and
#     runtime translation through u60-tr.js. The page is a plain .htm, so the translator is
#     loaded with L.require and run over the panel's text, placeholders and labels, then
#     kept on with a MutationObserver. Backend log and node names are data and stay as is.
# ---------------------------------------------------------------------------
SPEEDTEST_TR_JS = r"""<script>
(function () {
	if (!window.L || !L.require) return;
	L.require('u60-tr').then(function () {
		var api = window._u60_tr_api;
		if (!api || api.getMode() === 'cn') return;
		var en = api.getMode() === 'en', HZ = /[\u4e00-\u9fff]/;
		var root = document.getElementById('BETTER_SPEEDTEST_panel') || document.getElementById('maincontent') || document.body;
		function raw(n) {
			var el = n.nodeType === 1 ? n : n.parentElement;
			return !el || !!el.closest('script,style,textarea,pre,code,[translate="no"]');
		}
		function whole(n) {   /* node slot: shows the source name before a test, a node name after */
			var el = n.nodeType === 1 ? n : n.parentElement;
			return !!el && el.id === 'BETTER_SPEEDTEST_ns';
		}
		function t(v) {
			var o = api.tr(v);
			return (en && HZ.test(o)) ? v : o;   /* half-translated data (node names) stays as it is */
		}
		function attrs(el) {
			['placeholder', 'title', 'aria-label'].forEach(function (a) {
				var v = el.getAttribute(a);
				if (v && HZ.test(v)) { var o = t(v); if (o !== v) el.setAttribute(a, o); }
			});
		}
		function walk(n) {
			if (n.nodeType === 3) {
				if (HZ.test(n.data) && (!raw(n) || whole(n))) { var o = t(n.data); if (o !== n.data) n.data = o; }
				return;
			}
			if (n.nodeType !== 1 || (raw(n) && !whole(n))) return;
			attrs(n);
			for (var c = n.firstChild; c; c = c.nextSibling) walk(c);
		}
		walk(root);
		document.title = t(document.title);
		new MutationObserver(function (ms) {
			ms.forEach(function (m) {
				if (m.type === 'childList') m.addedNodes.forEach(walk);
				else if (m.type === 'characterData') walk(m.target);
				else if (m.type === 'attributes') attrs(m.target);
			});
		}).observe(root, { childList: true, subtree: true, characterData: true,
		                   attributes: true, attributeFilter: ['placeholder', 'title', 'aria-label'] });
	}).catch(function () {});
})();
</script>
"""


def patch_speedtest_i18n():
    ctl = OVERLAY / "usr" / "lib" / "lua" / "luci" / "controller" / "speedtest.lua"
    if ctl.is_file():
        s = ctl.read_text(encoding="utf-8")
        if '_("网络测速")' in s:
            ctl.write_text(_sub1(s, '_("网络测速")', '_("Speed Test")', "speedtest menu title"), encoding="utf-8")
    htm = OVERLAY / "usr" / "lib" / "lua" / "luci" / "view" / "speedtest" / "index.htm"
    if not htm.is_file():
        print("[SKIP] speedtest page not present")
        return
    s = htm.read_text(encoding="utf-8")
    if "_u60_tr_api" not in s:
        s = _sub1(s, '<div class="st-logbody" id="BETTER_SPEEDTEST_logbody">',
                  '<div class="st-logbody" id="BETTER_SPEEDTEST_logbody" translate="no">', "speedtest log raw")
        s = _sub1(s, '<span class="st-ns" id="BETTER_SPEEDTEST_ns">',
                  '<span class="st-ns" id="BETTER_SPEEDTEST_ns" translate="no">', "speedtest node raw")
        s = _sub1(s, "</script>\n<%+footer%>", "</script>\n" + SPEEDTEST_TR_JS + "<%+footer%>", "speedtest tr hook")
        htm.write_text(s, encoding="utf-8")
    print("[OK] speed test page: English menu title + runtime translation")



# ---------------------------------------------------------------------------
# 9y. IPA hardware offload must not change the user's OpenClash settings.
#     Upstream turns on OpenClash's mainland bypass (china_ip_route / china_ip6_route,
#     domain source mrs) once at boot in /etc/init.d/u60-ipacm, and again every time
#     offload is turned on in u60-ipa-accel (which also restarts OpenClash). Here both
#     become no-ops: offload still runs, OpenClash stays exactly as the user set it. With
#     the bypass off, mainland traffic simply keeps going through OpenClash and is not
#     offloaded; the Kernel Modules page already says so.
# ---------------------------------------------------------------------------
def patch_ipa_keep_openclash():
    init = OVERLAY / "etc" / "init.d" / "u60-ipacm"
    if init.is_file():
        s = init.read_text(encoding="utf-8")
        if "\tseed_openclash_cn_fastpath\n" in s:
            s = _sub1(s, "\tseed_openclash_cn_fastpath\n",
                      "\t# seed_openclash_cn_fastpath   # U60 custom: never change OpenClash settings\n",
                      "u60-ipacm: keep OpenClash settings")
            init.write_text(s, encoding="utf-8")
    acc = OVERLAY / "usr" / "sbin" / "u60-ipa-accel"
    if acc.is_file():
        s = acc.read_text(encoding="utf-8")
        if "\t\tensure_openclash_cn_bypass\n" in s:
            s = _sub1(s, "\t\tensure_openclash_cn_bypass\n",
                      "\t\t# ensure_openclash_cn_bypass   # U60 custom: never change or restart OpenClash\n",
                      "u60-ipa-accel: keep OpenClash settings")
            acc.write_text(s, encoding="utf-8")
    print("[OK] IPA offload leaves OpenClash settings alone")



# ---------------------------------------------------------------------------
# 9x. Wi-Fi TX power: keep the user's setting. Upstream (96d61e3) raised the defaults and the
#     maximum to 30 dBm, and added a one-time migration that rewrites every radio at 23 dBm or
#     less to 30 dBm on upgrade. Keep the new defaults and the 8-30 dBm range, drop the
#     migration: existing settings stay exactly as the user chose them.
# ---------------------------------------------------------------------------
def patch_ipcheck_proxy():
    """9z. Exit IP check, proxy card: ask only overseas services through OpenClash.

    The proxy check used myip.ipip.net as its last fallback. That is a mainland site, so rule mode
    sends it DIRECT and the card showed the cellular IP as the "proxy exit" whenever ip.sb failed
    (Cloudflare often answers 403 to proxy nodes, and a Smart group can take seconds to pick a
    node). Now: ip.sb (5 s), then Cloudflare's trace page (1.1.1.1, 3 s), then ipify (2 s): at most
    10 s, inside the 11 s the check waits. A proxy result equal to the cellular IP is labelled as a DIRECT rule match."""
    f = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = f.read_text(encoding="utf-8")
    if "cf_trace()" in s:
        print("[SKIP] exit IP proxy check already patched")
        return
    old = (
        "\t\t'work_pv4() {',\n"
        "\t\t'\tpx=\"http://127.0.0.1:${HTTP_PORT}\"',\n"
        "\t\t'\tout=\"$(curl -x \"$px\" -4 -f -sS --connect-timeout 3 -m 4 -A Mozilla/5.0 https://api-ipv4.ip.sb/geoip 2>/dev/null)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(curl -x \"$px\" -4 -f -sS --connect-timeout 2 -m 3 -A Mozilla/5.0 https://api-ipv4.ip.sb/ip 2>/dev/null)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(curl -x \"$px\" -4 -f -sS --connect-timeout 2 -m 3 https://myip.ipip.net 2>/dev/null)\"',\n"
    )
    new = (
        "\t\t'# Cloudflare trace through the proxy, printed as JSON: ip + country code',\n"
        "\t\t'cf_trace() {',\n"
        "\t\t'\tt=\"$(curl -x \"$1\" $2 -f -sS --connect-timeout 2 -m 3 -A Mozilla/5.0 \"$3\" 2>/dev/null)\"',\n"
        "\t\t'\tip=\"$(printf \\'%s\\\\n\\' \"$t\" | sed -n \\'s/^ip=//p\\' | head -n 1)\"',\n"
        "\t\t'\tcc=\"$(printf \\'%s\\\\n\\' \"$t\" | sed -n \\'s/^loc=//p\\' | head -n 1)\"',\n"
        "\t\t'\t[ -n \"$ip\" ] && printf \\'{\"ip\":\"%s\",\"country\":\"%s\"}\\\\n\\' \"$ip\" \"$cc\"',\n"
        "\t\t'}',\n"
        "\t\t'',\n"
        "\t\t'work_pv4() {',\n"
        "\t\t'\tpx=\"http://127.0.0.1:${HTTP_PORT}\"',\n"
        "\t\t'\t# overseas services only: a mainland site would match a DIRECT rule and show the cellular IP',\n"
        "\t\t'\tout=\"$(curl -x \"$px\" -4 -f -sS --connect-timeout 4 -m 5 -A Mozilla/5.0 https://api-ipv4.ip.sb/geoip 2>/dev/null)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(cf_trace \"$px\" -4 https://1.1.1.1/cdn-cgi/trace)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(curl -x \"$px\" -4 -f -sS --connect-timeout 2 -m 2 https://api.ipify.org 2>/dev/null)\"',\n"
    )
    s = _sub1(s, old, new, "ip-check work_pv4")
    old = (
        "\t\t'\tout=\"$(curl -x \"$px\" -f -sS --connect-timeout 3 -m 4 -A Mozilla/5.0 https://api-ipv6.ip.sb/geoip 2>/dev/null)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(curl -x \"$px\" -f -sS --connect-timeout 2 -m 3 -A Mozilla/5.0 https://ipv6.icanhazip.com 2>/dev/null)\"',\n"
    )
    new = (
        "\t\t'\tout=\"$(curl -x \"$px\" -f -sS --connect-timeout 4 -m 5 -A Mozilla/5.0 https://api-ipv6.ip.sb/geoip 2>/dev/null)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(cf_trace \"$px\" -6 https://[2606:4700:4700::1111]/cdn-cgi/trace)\"',\n"
        "\t\t'\t[ -z \"$out\" ] && out=\"$(curl -x \"$px\" -f -sS --connect-timeout 2 -m 2 -A Mozilla/5.0 https://ipv6.icanhazip.com 2>/dev/null)\"',\n"
    )
    s = _sub1(s, old, new, "ip-check work_pv6")
    # same address as the cellular exit: the request went DIRECT
    old = "\tif (!res_obj.dv4_done) { res_obj.dv4_done = 1; res_obj.direct_v4_loc = '查询超时'; }\n"
    new = ("\tfor (let fam in ['v4', 'v6']) {\n"
           "\t\tlet pi = res_obj['proxy_' + fam], di = res_obj['direct_' + fam];\n"
           "\t\tif (pi && di && pi == di) res_obj['proxy_' + fam + '_loc'] = '与蜂窝直连相同（规则直连）';\n"
           "\t}\n" + old)
    s = _sub1(s, old, new, "ip-check same-as-direct")
    f.write_text(s, encoding="utf-8")
    print("[OK] exit IP check: proxy card asks overseas services only")


def patch_wifi_keep_txpower():
    f = OVERLAY / "usr" / "sbin" / "u60-wifi-mgr"
    if not f.is_file():
        return
    s = f.read_text(encoding="utf-8")
    if "function migrate_txpower_once(ctx) {\n" not in s or "U60 custom: keep the user's TX power" in s:
        return
    s = _sub1(s, "function migrate_txpower_once(ctx) {\n",
              "function migrate_txpower_once(ctx) {\n"
              "\treturn false;   // U60 custom: keep the user's TX power, never rewrite it on upgrade\n",
              "u60-wifi-mgr: no TX power migration")
    f.write_text(s, encoding="utf-8")
    print("[OK] Wi-Fi: TX power settings kept on upgrade (no 30 dBm migration)")


def patch_sms_raw_and_i18n():
    import json
    extra = load_en_extra()
    res = OVERLAY / "www" / "luci-static" / "resources"

    # 9a. LuCI translator: honour translate="no" + extra English phrases
    trf = res / "u60-tr.js"
    s = trf.read_text(encoding="utf-8")
    if "u60RawNode" not in s:
        s = _sub1(s, "\tfunction wrapE(origE) {\n\t\treturn function (tag, attrs, children) {\n",
                  "\tfunction u60RawNode(n) {\n"
                  "\t\tvar el = n && (n.nodeType === 1 ? n : n.parentElement);\n"
                  "\t\treturn !!(el && el.closest && el.closest('[translate=\"no\"]'));\n"
                  "\t}\n\n"
                  "\tfunction wrapE(origE) {\n\t\treturn function (tag, attrs, children) {\n"
                  "\t\t\tif (attrs && typeof attrs === 'object' && !Array.isArray(attrs) && !(attrs instanceof Node) && attrs.translate === 'no') {\n"
                  "\t\t\t\tif (arguments.length === 2) return origE(tag, attrs);\n"
                  "\t\t\t\treturn origE(tag, attrs, children);\n"
                  "\t\t\t}\n",
                  "u60-tr.js wrapE")
        s = _sub1(s, "if (getMode() !== 'cn' && typeof v === 'string' && /[\\u4e00-\\u9fff]/.test(v)) {\n\t\t\t\t\t\t\tvar tn = this.tagName;",
                  "if (getMode() !== 'cn' && typeof v === 'string' && /[\\u4e00-\\u9fff]/.test(v) && !u60RawNode(this)) {\n\t\t\t\t\t\t\tvar tn = this.tagName;",
                  "u60-tr.js textContent hook")
        _en = s[s.index("var EN_EXACT"):s.index("EN_PHRASES.sort(")]
        have = set(re.findall(r"\['((?:[^'\\]|\\.)*)', '", _en)) | set(re.findall(r"\t'((?:[^'\\]|\\.)*)': '", _en))
        add = [(a, b) for a, b in extra if a not in have]
        js = ",\n".join("\t\t[" + json.dumps(a, ensure_ascii=False) + ", " + json.dumps(b, ensure_ascii=False) + "]" for a, b in add)
        s = _sub1(s, "\t];\n\tEN_PHRASES.sort(", "\t,\n" + js + "\n\t];\n\tEN_PHRASES.sort(", "EN_PHRASES table")
        # Exact entries upstream already has but that read wrong where they are used.
        #   确认恢复: the kernel-module dialog restores the stock boot image, the band dialog
        #   restores default bands - "Restore" fits both, "Confirm Reset" does not.
        for zh, en_old, en_new in (("确认恢复", "Confirm Reset", "Restore"),):
            old = "\t\t'%s': '%s'," % (zh, en_old)
            if old in s:
                s = s.replace(old, "\t\t'%s': '%s'," % (zh, en_new), 1)
        trf.write_text(s, encoding="utf-8")
    # 9a2. Text that reaches the page without going through the views' wrapped E():
    #      ui.showModal / ui.addNotification titles (LuCI builds those nodes itself) and the
    #      browser's own alert / confirm / prompt boxes.
    if "_u60_dialog_hooked" not in s:
        s = _sub1(s, "\troot._u60_tr_api = { getLang: getLang, getMode: getMode, tr: tr, wrapE: wrapE };",
                  "\tfunction trArg(v) {\n"
                  "\t\treturn (getMode() !== 'cn' && typeof v === 'string' && /[\\u4e00-\\u9fff]/.test(v)) ? tr(v) : v;\n"
                  "\t}\n"
                  "\ttry {\n"
                  "\t\tif (!root._u60_dialog_hooked) {\n"
                  "\t\t\troot._u60_dialog_hooked = true;\n"
                  "\t\t\t['alert', 'confirm', 'prompt'].forEach(function (k) {\n"
                  "\t\t\t\tvar orig = root[k];\n"
                  "\t\t\t\tif (typeof orig !== 'function') return;\n"
                  "\t\t\t\troot[k] = function (msg) {\n"
                  "\t\t\t\t\tvar a = Array.prototype.slice.call(arguments);\n"
                  "\t\t\t\t\ta[0] = trArg(msg);\n"
                  "\t\t\t\t\treturn orig.apply(root, a);\n"
                  "\t\t\t\t};\n"
                  "\t\t\t});\n"
                  "\t\t\t/* placeholders / tooltips set directly (el.placeholder = ..., setAttribute) */\n"
                  "\t\t\tvar sa = Element.prototype.setAttribute, ATTR = { placeholder: 1, title: 1, 'aria-label': 1 };\n"
                  "\t\t\tElement.prototype.setAttribute = function (k, v) {\n"
                  "\t\t\t\treturn sa.call(this, k, ATTR[k] ? trArg(v) : v);\n"
                  "\t\t\t};\n"
                  "\t\t\t[[root.HTMLInputElement, 'placeholder'], [root.HTMLTextAreaElement, 'placeholder'], [root.HTMLElement, 'title']].forEach(function (cp) {\n"
                  "\t\t\t\tvar d = cp[0] && Object.getOwnPropertyDescriptor(cp[0].prototype, cp[1]);\n"
                  "\t\t\t\tif (!d || !d.set) return;\n"
                  "\t\t\t\tObject.defineProperty(cp[0].prototype, cp[1], { configurable: true, get: d.get,\n"
                  "\t\t\t\t\tset: function (v) { d.set.call(this, trArg(v)); } });\n"
                  "\t\t\t});\n"
                  "\t\t\tif (root.L && L.require) L.require('ui').then(function (ui) {\n"
                  "\t\t\t\t['showModal', 'addNotification'].forEach(function (k) {\n"
                  "\t\t\t\t\tvar orig = ui[k];\n"
                  "\t\t\t\t\tif (typeof orig !== 'function') return;\n"
                  "\t\t\t\t\tui[k] = function (title) {\n"
                  "\t\t\t\t\t\tvar a = Array.prototype.slice.call(arguments);\n"
                  "\t\t\t\t\t\ta[0] = trArg(title);\n"
                  "\t\t\t\t\t\treturn orig.apply(this, a);\n"
                  "\t\t\t\t\t};\n"
                  "\t\t\t\t});\n"
                  "\t\t\t}).catch(function () {});\n"
                  "\t\t}\n"
                  "\t} catch (e) {}\n\n"
                  "\troot._u60_tr_api = { getLang: getLang, getMode: getMode, tr: tr, wrapE: wrapE };",
                  "u60-tr.js dialog hooks")
        trf.write_text(s, encoding="utf-8")


    # 9b. LuCI SMS inbox + push history: mark user data translate="no"
    tools = res / "view" / "u60" / "tools.js"
    s = tools.read_text(encoding="utf-8")
    if "translate': 'no'" not in s:
        s = _sub1(s, "E('b', { 'style': 'font-size:14.5px;color:var(--ut-text);' }, [ msg.sender || '未知号码' ]),",
                  "(msg.sender ? E('b', { 'style': 'font-size:14.5px;color:var(--ut-text);', 'translate': 'no' }, [ msg.sender ]) : E('b', { 'style': 'font-size:14.5px;color:var(--ut-text);' }, [ '未知号码' ])),",
                  "SMS sender in tools.js")
        s = _sub1(s, "'style': 'font-size:13.5px;line-height:1.6;white-space:pre-wrap;word-break:break-word;color:var(--ut-text);' + (unread ? '' : 'opacity:0.88;')\n\t\t\t\t}, [ msg.text || '' ])",
                  "'style': 'font-size:13.5px;line-height:1.6;white-space:pre-wrap;word-break:break-word;color:var(--ut-text);' + (unread ? '' : 'opacity:0.88;'),\n\t\t\t\t\t'translate': 'no'\n\t\t\t\t}, [ msg.text || '' ])",
                  "SMS body in tools.js")
        s = _sub1(s, "E('b', { 'style': 'color:var(--ut-text);' }, [ h.sender || '' ]),",
                  "E('b', { 'style': 'color:var(--ut-text);', 'translate': 'no' }, [ h.sender || '' ]),",
                  "push history sender")
        s = _sub1(s, "E('div', { 'style': 'color:var(--ut-muted);line-height:1.45;word-break:break-word;' }, [\n\t\t\t\t\t\th.preview || h.detail || ''\n\t\t\t\t\t])",
                  "(h.preview ? E('div', { 'style': 'color:var(--ut-muted);line-height:1.45;word-break:break-word;', 'translate': 'no' }, [ h.preview ])\n\t\t\t\t\t\t: E('div', { 'style': 'color:var(--ut-muted);line-height:1.45;word-break:break-word;' }, [ h.detail || '' ]))",
                  "push history preview")
        tools.write_text(s, encoding="utf-8")

    # 9c. LuCI leftovers outside the u60 views + new upstream menu entries
    for rel, cn, en in [
        ("tools/views.js", "'隐藏中兴例行电源状态 (zte_power)'", "_('Hide ZTE routine power logs (zte_power)')"),
        ("view/status/dmesg.js", "'隐藏中兴例行电源状态 (zte_power)'", "_('Hide ZTE routine power logs (zte_power)')"),
        ("view/system/flash.js", "_('查看当前备份文件列表')", "_('Show current backup file list')"),
    ]:
        f = res / rel
        if f.is_file():
            t = f.read_text(encoding="utf-8")
            if cn in t:
                f.write_text(t.replace(cn, en), encoding="utf-8")

    # 9d. Mobile console: honour translate="no" + extra English phrases
    i18n = OVERLAY / "www" / "u60" / "i18n.js"
    s = i18n.read_text(encoding="utf-8")
    if "trHtmlRaw" not in s:
        s = _sub1(s, "  function trHtml(html) {\n    if (curLang === 'cn' || typeof html !== 'string' || !/[\\u4e00-\\u9fff]/.test(html)) return html;\n",
                  "  function rawNode(n) {\n"
                  "    var el = n && (n.nodeType === 1 ? n : n.parentElement);\n"
                  "    return !!(el && el.closest && el.closest('[translate=\"no\"]'));\n"
                  "  }\n\n"
                  "  /* Same as trHtml, but leaves everything inside translate=\"no\" (SMS bodies, drafts...) untouched */\n"
                  "  function trHtmlRaw(html) {\n"
                  "    var t = document.createElement('template');\n"
                  "    ihDesc.set.call(t, html);\n"
                  "    var keep = { placeholder: 1, title: 1, 'aria-label': 1 };\n"
                  "    var w = document.createTreeWalker(t.content, 5, { acceptNode: function (n) {\n"
                  "      return (n.nodeType === 1 && n.getAttribute('translate') === 'no') ? 2 : 1;\n"
                  "    } });\n"
                  "    var n;\n"
                  "    while ((n = w.nextNode())) {\n"
                  "      if (n.nodeType === 3) {\n"
                  "        if (/[\\u4e00-\\u9fff]/.test(n.nodeValue)) n.nodeValue = tr(n.nodeValue);\n"
                  "      } else {\n"
                  "        for (var k in keep) {\n"
                  "          var v = n.getAttribute(k);\n"
                  "          if (v && /[\\u4e00-\\u9fff]/.test(v)) n.setAttribute(k, tr(v));\n"
                  "        }\n"
                  "      }\n"
                  "    }\n"
                  "    return ihDesc.get.call(t);\n"
                  "  }\n\n"
                  "  function trHtml(html) {\n    if (curLang === 'cn' || typeof html !== 'string' || !/[\\u4e00-\\u9fff]/.test(html)) return html;\n"
                  "    if (html.indexOf('translate=\"no\"') >= 0 && ihDesc && ihDesc.set) return trHtmlRaw(html);\n",
                  "i18n.js trHtml")
        s = _sub1(s, "if (curLang !== 'cn' && typeof v === 'string' && /[\\u4e00-\\u9fff]/.test(v)) {\n            var tn = this.tagName;\n            if (this.id !== 'btn-lang-toggle'",
                  "if (curLang !== 'cn' && typeof v === 'string' && /[\\u4e00-\\u9fff]/.test(v) && !rawNode(this)) {\n            var tn = this.tagName;\n            if (this.id !== 'btn-lang-toggle'",
                  "i18n.js textContent hook")
        # make ihDesc visible to trHtmlRaw (declared later inside try { var ihDesc ... })
        s = _sub1(s, "  function rawNode(n) {", "  var ihDesc;\n  function rawNode(n) {", "i18n.js ihDesc hoist")
        s = _sub1(s, "    var ihDesc = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML');",
                  "    ihDesc = Object.getOwnPropertyDescriptor(Element.prototype, 'innerHTML');",
                  "i18n.js ihDesc assignment")
        s = _sub1(s,
                  "var sels = ['#btn-qr-open', '#tabbar .tab-item span', '#login-modal h2', '#login-modal .muted', '#login-modal button[type=\"submit\"]'];",
                  "var sels = ['#btn-qr-open', '#tabbar .tab-item span', '#login-modal h2', '#login-modal .muted', '#login-modal .login-remember span', '#login-modal button[type=\"submit\"]'];",
                  "i18n.js login-remember static selector")
        # Merge the extra phrases into EN_MAP and apply longest-phrase-first, so a full
        # sentence is matched before any of its fragments (avoids half-translated text).
        _m0 = s.index("var EN_MAP = [")
        _m1 = s.index("];", _m0)
        _blk = s[_m0 + len("var EN_MAP = ["):_m1]
        _ent = re.compile(r"\[\s*(['\"])((?:\\.|(?!\1).)*)\1\s*,\s*(['\"])((?:\\.|(?!\3).)*)\3\s*\]", re.S)
        _js = lambda q, t: json.loads('"' + (re.sub(r'(?<!\\)"', r'\\"', t.replace("\\'", "'")) if q == "'" else t) + '"')
        orig = [(_js(m.group(1), m.group(2)), _js(m.group(3), m.group(4))) for m in _ent.finditer(_blk)]
        assert not re.sub(r"\s|,|//[^\n]*|/\*.*?\*/", "", _ent.sub("", _blk), flags=re.S), "EN_MAP parse mismatch in /u60/i18n.js"
        have = {a for a, _ in orig}
        merged = orig + [(a, b) for a, b in extra if a not in have]
        merged.sort(key=lambda kv: len(kv[0]), reverse=True)
        body = "".join("    [" + json.dumps(a, ensure_ascii=False) + ", " + json.dumps(b, ensure_ascii=False) + "],\n" for a, b in merged)
        s = s[:_m0] + "var EN_MAP = [\n" + body.rstrip(",\n") + "\n  " + s[_m1:]
        i18n.write_text(s, encoding="utf-8")

    # 9e. Mobile console SMS views: mark user data translate="no"
    app = OVERLAY / "www" / "u60" / "app.js"
    s = app.read_text(encoding="utf-8")
    if 'class="sms-snip" translate="no"' not in s:
        s = _sub1(s, '<span class="sms-sender-txt">${esc(m.sender || \'未知号码\')}</span>',
                  '<span class="sms-sender-txt"${m.sender ? \' translate="no"\' : \'\'}>${esc(m.sender || \'未知号码\')}</span>',
                  "SMS list sender in app.js")
        s = _sub1(s, '<div class="sms-snip">${esc(flatSmsPreview(m.text))}</div>',
                  '<div class="sms-snip"${m.text ? \' translate="no"\' : \'\'}>${esc(flatSmsPreview(m.text))}</div>',
                  "SMS list snippet in app.js")
        s = _sub1(s, '<b style="font-size:16px;word-break:break-all;">${esc(sdr || \'未知号码\')}</b>',
                  '<b style="font-size:16px;word-break:break-all;"${sdr ? \' translate="no"\' : \'\'}>${esc(sdr || \'未知号码\')}</b>',
                  "SMS detail sender in app.js")
        s = _sub1(s, 'word-break:break-word;color:#f8fafc;">${esc(m.text || \'(空短信)\')}</div>',
                  'word-break:break-word;color:#f8fafc;"${m.text ? \' translate="no"\' : \'\'}>${esc(m.text || \'(空短信)\')}</div>',
                  "SMS detail body in app.js")
        s = _sub1(s, '<textarea id="sms-reply-txt" class="ios-input sms-textarea" rows="3"',
                  '<textarea id="sms-reply-txt" translate="no" class="ios-input sms-textarea" rows="3"',
                  "SMS reply draft in app.js")
        s = _sub1(s, '<textarea id="sms-txt" class="ios-input sms-textarea" rows="3"',
                  '<textarea id="sms-txt" translate="no" class="ios-input sms-textarea" rows="3"',
                  "SMS compose draft in app.js")
        app.write_text(s, encoding="utf-8")

    # 9f. LCD: draw SMS senders / bodies raw
    um = ROOT / "native-screen" / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "gfx_lang_raw" not in s:
        s = _sub1(s, "    int       sms_idx;   /* >= 0 for SMS items, -1 for non-SMS notifications */\n",
                  "    int       sms_idx;   /* >= 0 for SMS items, -1 for non-SMS notifications */\n"
                  "    int       raw;       /* 1 = title/line1 carry SMS user data: never translate */\n",
                  "cover_notif_t")
        # notification builders (per-message + latest-only fallback)
        s = _sub1(s, 'snprintf(it->title, sizeof(it->title), "短信 · %s", m->sender[0] ? m->sender : "未知号码");',
                  '{ char _l[32], _u[48]; gfx_tr("短信", _l, sizeof(_l)); gfx_tr("未知号码", _u, sizeof(_u));\n'
                  '              snprintf(it->title, sizeof(it->title), "%s · %s", _l, m->sender[0] ? m->sender : _u); }\n'
                  '            it->raw = 1;',
                  "SMS notification title")
        s = _sub1(s, 'const char *raw = m->text[0] ? m->text : "(无内容)";',
                  'char _nc[48];\n                const char *raw = m->text[0] ? m->text : gfx_tr("(无内容)", _nc, sizeof(_nc));',
                  "SMS notification body placeholder")
        s = _sub1(s, 'snprintf(it->title, sizeof(it->title), "短信 · %s",\n                     s->sms_latest_sender[0] ? s->sms_latest_sender : "收件箱");',
                  '{ char _l[32], _u[48]; gfx_tr("短信", _l, sizeof(_l)); gfx_tr("收件箱", _u, sizeof(_u));\n'
                  '              snprintf(it->title, sizeof(it->title), "%s · %s", _l, s->sms_latest_sender[0] ? s->sms_latest_sender : _u); }\n'
                  '            it->raw = 1;',
                  "SMS latest notification title")
        s = _sub1(s, "utf8_fit_px(it->line1, sizeof(it->line1), s->sms_latest_text, FONT_UI, 12, 236);",
                  "gfx_lang_raw(1);\n            utf8_fit_px(it->line1, sizeof(it->line1), s->sms_latest_text, FONT_UI, 12, 236);\n            gfx_lang_raw(0);",
                  "SMS latest notification line1")
        s = _sub1(s, "utf8_fit_px(it->line1, sizeof(it->line1), flat, FONT_UI, 12, 236);",
                  "gfx_lang_raw(1);\n                utf8_fit_px(it->line1, sizeof(it->line1), flat, FONT_UI, 12, 236);\n                gfx_lang_raw(0);",
                  "SMS notification line1")
        # notification renderers (cover card + shade list)
        s = _sub1(s, "        utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 14, 222 - tw_time);",
                  "        gfx_lang_raw(cn->raw);\n        utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 14, 222 - tw_time);",
                  "cover notification title")
        s = _sub1(s, "        utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 12, 228);\n        gfx_text_vcenter(g, FONT_UI, 12, 66, 337, buf, th->txt_sub, 250, ALIGN_LEFT);",
                  "        utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 12, 228);\n        gfx_text_vcenter(g, FONT_UI, 12, 66, 337, buf, th->txt_sub, 250, ALIGN_LEFT);\n        gfx_lang_raw(0);",
                  "cover notification line1")
        s = _sub1(s, "                utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 13, 228 - tw_t);",
                  "                gfx_lang_raw(cn->raw);\n                utf8_fit_px(buf, sizeof(buf), cn->title, FONT_UI, 13, 228 - tw_t);",
                  "shade notification title")
        s = _sub1(s, "                utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 12, 236);\n                gfx_text_vcenter(g, FONT_UI, 12, 60, ry + 41, buf, th->txt_sub, 248, ALIGN_LEFT);",
                  "                utf8_fit_px(buf, sizeof(buf), cn->line1, FONT_UI, 12, 236);\n                gfx_text_vcenter(g, FONT_UI, 12, 60, ry + 41, buf, th->txt_sub, 248, ALIGN_LEFT);\n                gfx_lang_raw(0);",
                  "shade notification line1")
        # home card: "sender: latest text"
        s = _sub1(s, "        utf8_fit_px(snip, sizeof(snip), raw_sms, FONT_UI, 12, 274);\n    } else {",
                  "        gfx_lang_raw(1);\n        utf8_fit_px(snip, sizeof(snip), raw_sms, FONT_UI, 12, 274);\n    } else {",
                  "home SMS card")
        s = _sub1(s, "    gfx_text_vcenter(g, FONT_UI, 12, 22, 332, snip,\n                     unread_sms_n > 0 ? th->txt_main : th->txt_sub, 240, ALIGN_LEFT);",
                  "    gfx_text_vcenter(g, FONT_UI, 12, 22, 332, snip,\n                     unread_sms_n > 0 ? th->txt_main : th->txt_sub, 240, ALIGN_LEFT);\n    gfx_lang_raw(0);",
                  "home SMS card draw")
        # inbox list
        s = _sub1(s, '        utf8_fit_px(sdr, sizeof(sdr), m->sender[0] ? m->sender : "未知号码", FONT_UI, 13, max_sdr_px);\n        gfx_text_vcenter(g, FONT_UI, 13, lx, y + 21, sdr,\n                         unread ? th->txt_main : th->txt_sub, 255, ALIGN_LEFT);',
                  '        gfx_lang_raw(m->sender[0] != 0);\n        utf8_fit_px(sdr, sizeof(sdr), m->sender[0] ? m->sender : "未知号码", FONT_UI, 13, max_sdr_px);\n        gfx_text_vcenter(g, FONT_UI, 13, lx, y + 21, sdr,\n                         unread ? th->txt_main : th->txt_sub, 255, ALIGN_LEFT);\n        gfx_lang_raw(0);',
                  "inbox sender")
        s = _sub1(s, '        utf8_fit_px(snip, sizeof(snip), flat[0] ? flat : "(空短信)", FONT_UI, 12, 278 - lx);\n        gfx_text_vcenter(g, FONT_UI, 12, lx, y + 46, snip,\n                         unread ? th->txt_main : th->txt_muted, unread ? 248 : 225, ALIGN_LEFT);',
                  '        gfx_lang_raw(m->text[0] != 0);\n        utf8_fit_px(snip, sizeof(snip), flat[0] ? flat : "(空短信)", FONT_UI, 12, 278 - lx);\n        gfx_text_vcenter(g, FONT_UI, 12, lx, y + 46, snip,\n                         unread ? th->txt_main : th->txt_muted, unread ? 248 : 225, ALIGN_LEFT);\n        gfx_lang_raw(0);',
                  "inbox snippet")
        # detail page
        s = _sub1(s, '    utf8_fit_px(sdr, sizeof(sdr), m->sender[0] ? m->sender : "未知号码", FONT_UI, 15, 232);\n    gfx_text_vcenter(g, FONT_UI, 15, 58, y + 20, sdr, th->txt_main, 255, ALIGN_LEFT);',
                  '    gfx_lang_raw(m->sender[0] != 0);\n    utf8_fit_px(sdr, sizeof(sdr), m->sender[0] ? m->sender : "未知号码", FONT_UI, 15, 232);\n    gfx_text_vcenter(g, FONT_UI, 15, 58, y + 20, sdr, th->txt_main, 255, ALIGN_LEFT);\n    gfx_lang_raw(0);',
                  "detail sender")
        s = _sub1(s, '    int nl = utf8_wrap_lines(m->text[0] ? m->text : "(空短信)", FONT_UI, 13, 274, wlines, 96);',
                  '    gfx_lang_raw(m->text[0] != 0);\n    int nl = utf8_wrap_lines(m->text[0] ? m->text : "(空短信)", FONT_UI, 13, 274, wlines, 96);',
                  "detail body wrap")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22 + ln * 21, wlines[ln], th->txt_main, 252, ALIGN_LEFT);\n    }\n    return y + body_h + 18;",
                  "        gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22 + ln * 21, wlines[ln], th->txt_main, 252, ALIGN_LEFT);\n    }\n    gfx_lang_raw(0);\n    return y + body_h + 18;",
                  "detail body draw")
        # fallback item built from "latest SMS": translate the placeholder sender up front
        s = _sub1(s, '        snprintf(fallback_out->sender, sizeof(fallback_out->sender), "%s",\n                 s->sms_latest_sender[0] ? s->sms_latest_sender : "收件箱");',
                  '        { char _u[48]; snprintf(fallback_out->sender, sizeof(fallback_out->sender), "%s",\n                 s->sms_latest_sender[0] ? s->sms_latest_sender : gfx_tr("收件箱", _u, sizeof(_u))); }',
                  "SMS fallback sender")
        um.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        srcs = [str(ROOT / "native-screen" / "src" / "ui_main.c")]
        if inc_ft:
            srcs.append(str(ROOT / "native-screen" / "src" / "gfx.c"))
        for src in srcs:
            subprocess.run(
                ["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                 f"-I{ROOT / 'native-screen' / 'include'}", *[f"-I{p}" for p in inc_ft], src],
                check=True,
            )
    print(f"[OK] SMS content kept verbatim in every language (LuCI / mobile / LCD) + {len(extra)} extra EN phrases")


# ---------------------------------------------------------------------------
# 10. LCD: SMS delete, English layout fixes, editable latency targets,
#     English exit-IP geolocation
# ---------------------------------------------------------------------------
ZWSP = "\u200b"   # invisible on the LCD; tags a label that needs a shorter English form

# LCD-only English overrides (the web UIs keep their own wording)
LCD_EN_OVERRIDES = {
    # SIM lock pad / trust prompt buttons (LCD only: too short for the shared web table)
    "确定": "OK",
    "确认": "Confirm",
    "暂不": "Not now",
    "知道了": "Got it",
    "需先解锁": "Locked",
    # UI style card (section 23)
    "经典": "Classic",
    # pixel cat (u60_pet.h)
    "像素小猫": "Pixel cat", "请送我回家": "Take me home",
    # style layouts (u60_styles.h)
    "概览": "Overview", "早上好": "Good morning", "下午好": "Good afternoon", "晚上好": "Good evening",
    "夜深了": "Good night", "网络运行正常": "Network OK", "正在搜索网络": "Searching",
    "没有新通知": "No new notifications", "暂无终端连接": "No clients", "屏幕与锁屏": "Screen & Lock",
    "释放内存": "Free Memory", "重启 · 关机": "Reboot · Off", "锁定频段": "Band Lock", "锁频": "Bands",
    "邻区": "Cells", "工具": "Tools", "频段 / 带宽": "Band / BW", "小区 / PCI": "Cell / PCI",
    "信号 dBm": "Signal dBm", "信号强度 dBm": "Signal dBm", "信噪比 dB": "SINR dB", "信号": "Signal",
    "电量": "Battery", "亮度": "Brightness", "移动数据": "Mobile Data", "已开启": "On", "直供": "Bypass",
    "充电中": "Charging", "放电": "On battery", "台在线": "online", "Wi-Fi 终端": "Wi-Fi clients", "本月": "Month", "产品认证": "Certification", "消息推送": "Notifications", "网络控制": "Network", "电池温度": "Temperature", " 次循环": " cycles", "蜂窝网络": "Cellular", "游戏 · 工具": "Games · Tools", "峰值 ": "Peak ", "融合屏幕黑边": "Blend into bezel", "锁屏时钟": "Lock clock", "双行": "Stacked", "单行": "One line", "错位": "Offset", " 台在线": " online", "当前节点": "Current node", "全部节点": "All nodes", "最快节点": "Fastest nodes", "未测速": "Not tested", "点击下方“节点测速”": "Tap Test nodes below", "节点测速": "Test nodes", "出口 IP": "Exit IP", "规则": "Rule", "全局": "Global", "直连": "Direct", "可达 ": "Reachable ", "平均延迟": "Avg latency", "检测中…": "Testing…", "检测": "Test", "经 OpenClash": "via OpenClash", "蜂窝直连": "Cellular direct", "OpenClash 未运行": "OpenClash is off", "当前为蜂窝网络直连": "Traffic goes direct over cellular", "全部超时": "All timed out", "还没有检测": "Not tested yet", "点右上角“检测”": "Tap Test at the top", "正在检测…": "Testing…", "启动中…": "Starting…", "停止中…": "Stopping…", "网络延迟": "Latency", "表盘": "Dial", "默认": "Default",
    # Better-Speedtest page (upstream 3e7a65a): short labels, LCD only
    "上传": "Upload",
    "下载": "Download",
    "延迟": "Ping",
    "抖动": "Jitter",
    "上下行": "Both",
    "仅上传": "Up only",
    "仅下载": "Down only",
    "全球网测": "Global",
    "多源 CDN": "Multi-CDN",
    "自动择优": "Auto",
    "应用": "Apps",                                  # Apps page / shade tile, not the verb
    "语音留言": "Voicemail",
    "条未读留言": "unread VM",
    "自动评估周边热点干扰并推荐最优空闲信道": "Finds the least congested nearby channel",
    "信道探测" + ZWSP: "Channels",                  # Wi-Fi page tile
    "延迟检测" + ZWSP: "Latency",                   # Apps page tile
    "删除短信": "Delete SMS",
    "再次点击确认删除": "Tap again to delete",
    "短信已删除": "SMS deleted",
    "分析同频/邻频干扰及信道占空比 (约 3 秒)": "Checking interference & airtime (~3 s)",
    # extra-table entries with "%" are not merged into the LCD table, so list them here
    "100% 标准满充": "100% Full Charge",
    "100% 满充": "100% Full",
    "80% 保护": "80% Protect",
    "80% 充电保护": "80% Charge Protection",
    "充至 100% 满电并维持直供保电（已关闭原厂 16 小时自动降电）": "Charges to 100% and holds on USB power (stock 16-hour drop to 80% disabled)",
    "充至 100% 满电并维持直供（关闭 16h 自动降电）": "Charge to 100% and hold (16h auto drop off)",
    "充至或回落至 80% 后自动切入 USB 旁路直供，兼顾续航与寿命": "Charges or drains to 80%, then runs straight from USB to balance runtime and battery life",
    "充至或回落至 80% 后转旁路直供，兼顾续航与寿命": "Holds at 80% and runs from USB to extend battery life",
    "已切换至 100% 标准满充": "Switched to 100% full charge",
    "已启用 80% 充电保护": "80% charge protection enabled",
    "旁路直供 (80% 保护)": "Bypass (80% protect)",
    "旁路直供 (80%)": "Bypass (80%)",
    "旁路直供（80% 久充保护）": "Bypass (80% long-charge protection)",
    "充至 100% 满电并维持直供保电(已关闭原厂 16 小时自动降电)": "Charges to 100% and holds on USB power (stock 16-hour drop to 80% disabled)",
    "充至 100% 满电并维持直供(关闭 16h 自动降电)": "Charge to 100% and hold (16h auto drop off)",
    "充至或回落至 80% 后自动切入 USB 旁路直供,兼顾续航与寿命": "Charges or drains to 80%, then runs straight from USB to balance runtime and battery life",
    "充至或回落至 80% 后转旁路直供,兼顾续航与寿命": "Holds at 80% and runs from USB to extend battery life",
    "旁路直供(80% 久充保护)": "Bypass (80% long-charge protection)",
    # battery page one-line descriptions (276 px at 11 px)
    "启用硬件级旁路直供，立即停止电池充电并由 USB 供电": "Stops charging now and runs straight from USB",
    "启用硬件级旁路直供,立即停止电池充电并由 USB 供电": "Stops charging now and runs straight from USB",
    # online update
    "电量低于 30%，请先接通电源": "Battery below 30%, plug in first",
    # phrases that a shorter, earlier-starting pair used to split ("3 条" / " 在线" / "网络")
    " 条未读留言": " unread VM",
    " 在线终端 ": " Clients ",
    "反向供电：18W 快充模式": "OTG: 18W fast charge",
    "网络设置": "Network",
    "高铁模式": "HSR",                       # 52 px home-page badge
}


def _lcd_en_overrides(pairs):
    out = [(a, LCD_EN_OVERRIDES.get(a, b)) for a, b in pairs]
    have = {a for a, _ in out}
    out.extend((a, b) for a, b in LCD_EN_OVERRIDES.items() if a not in have)
    return out


LAT_DEFAULTS = [
    ("Apple", "https://www.apple.com/library/test/success.html"),
    ("Google", "https://www.google.com/generate_204"),
    ("Telegram", "http://91.108.56.130/api"),   # DC5 Singapore (MTProto HTTP transport, answers 404)
    ("GitHub", "https://github.com/favicon.ico"),
    ("X", "https://abs.twimg.com/favicon.ico"),   # X static CDN edge; x.com goes to the origin
    ("Polymarket", "https://polymarket.com/favicon.ico"),
]


def patch_lcd_polish():
    ns = ROOT / "native-screen"

    # 10a. gfx: translate-aware helper + baseline-stable vertical centring for Latin text
    gf = ns / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "gfx_tr_auto" not in s:
        s = _sub1(s, "/* Translate a UI label once (used to build mixed \"label · raw user data\" strings) */\n",
                  "/* Translate with the current language, honouring gfx_lang_raw() */\n"
                  "const char *gfx_tr_auto(const char *utf8, char *out, size_t cap)\n"
                  "{\n"
                  "    const char *r = gfx_lang_tr(utf8, out, cap);\n"
                  "    if (r != out) snprintf(out, cap, \"%s\", r ? r : \"\");\n"
                  "    return out;\n"
                  "}\n\n"
                  "/* Translate a UI label once (used to build mixed \"label · raw user data\" strings) */\n",
                  "gfx_tr anchor")
        # English: centre Latin text on cap height, so descenders (p, g, y) don't lift the baseline
        s = _sub1(s, "        if (cp == ' ' || cp == ':' || cp == '-' || cp == 0xB7 /* · */) continue;\n"
                     "        const glyph_entry_t *gl = get_glyph(font, size_px, cp);\n",
                  "        if (cp == ' ' || cp == ':' || cp == '-' || cp == 0xB7 /* · */) continue;\n"
                  "        if (en_latin && cp < 0x0250) {\n"
                  "            const glyph_entry_t *hg = get_glyph(font, size_px, 'H');\n"
                  "            if (hg && hg->h > 0) {\n"
                  "                if (hg->top > max_top) max_top = hg->top;\n"
                  "                if (hg->top - (int)hg->h < min_bot) min_bot = hg->top - (int)hg->h;\n"
                  "                any = 1;\n"
                  "                continue;\n"
                  "            }\n"
                  "        }\n"
                  "        const glyph_entry_t *gl = get_glyph(font, size_px, cp);\n",
                  "vcenter glyph loop")
        s = _sub1(s, "    int max_top = -999, min_bot = 999, any = 0;\n",
                  "    int max_top = -999, min_bot = 999, any = 0;\n"
                  "    int en_latin = (gfx_get_lang() == 2 && font != FONT_NUM);\n",
                  "vcenter locals")
        gf.write_text(s, encoding="utf-8")
    gh = ns / "include" / "gfx.h"
    s = gh.read_text(encoding="utf-8")
    if "gfx_tr_auto" not in s:
        s = _sub1(s, "const char *gfx_tr(const char *utf8, char *out, size_t cap);\n",
                  "const char *gfx_tr(const char *utf8, char *out, size_t cap);\n"
                  "const char *gfx_tr_auto(const char *utf8, char *out, size_t cap);\n", "gfx.h gfx_tr")
        gh.write_text(s, encoding="utf-8")

    # 10b. state: SMS ids for deletion + editable latency targets
    sh_ = ns / "include" / "state.h"
    s = sh_.read_text(encoding="utf-8")
    if "lat_names" not in s:
        s = _sub1(s, "    char code[12];\n    char text[2048];\n} u60_sms_t;",
                  "    char code[12];\n    char ids[96];   /* storage:index list for deletion, e.g. uim:3,uim:4 */\n"
                  "    char text[2048];\n} u60_sms_t;", "u60_sms_t")
        s = _sub1(s, "    int       lat_ms[LATENCY_ITEM_CNT];\n",
                  "    int       lat_ms[LATENCY_ITEM_CNT];\n"
                  "    char      lat_names[LATENCY_ITEM_CNT][96];  /* custom names (empty = default) */\n",
                  "state lat_ms")
        s = _sub1(s, "void state_act_speedtest_toggle(u60_state_t *s, uint32_t now_ms);\n",
                  "void state_act_speedtest_toggle(u60_state_t *s, uint32_t now_ms);\n"
                  "void state_act_sms_delete(u60_state_t *s, const char *ids_csv);\n",
                  "state.h prototypes")
        sh_.write_text(s, encoding="utf-8")

    sc = ns / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "state_act_sms_delete" not in s:
        s = _sub1(s, '        json_get(item, "code", m->code, sizeof(m->code));\n',
                  '        json_get(item, "code", m->code, sizeof(m->code));\n'
                  '        {\n'
                  '            char raw_ids[160] = "";\n'
                  '            size_t o = 0;\n'
                  '            if (!json_get(item, "ids", raw_ids, sizeof(raw_ids)) || !raw_ids[0])\n'
                  '                snprintf(raw_ids, sizeof(raw_ids), "%s", m->id);\n'
                  '            for (const char *q = raw_ids; *q && o + 1 < sizeof(m->ids); q++) {\n'
                  '                char c = *q;\n'
                  '                if ((c >= \'0\' && c <= \'9\') || (c >= \'a\' && c <= \'z\') || c == \':\' || c == \',\')\n'
                  '                    m->ids[o++] = c;\n'
                  '            }\n'
                  '            m->ids[o] = 0;\n'
                  '            if (!strchr(m->ids, \':\')) m->ids[0] = 0;\n'
                  '        }\n',
                  "parse_sms_cache ids")
        s = _sub1(s, "void state_request_sms_refresh(void)\n{",
                  "void state_act_sms_delete(u60_state_t *s, const char *ids_csv)\n"
                  "{\n"
                  "    char safe[128];\n"
                  "    size_t o = 0;\n"
                  "    for (const char *q = ids_csv; q && *q && o + 1 < sizeof(safe); q++) {\n"
                  "        char c = *q;\n"
                  "        if ((c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || c == ':' || c == ',') safe[o++] = c;\n"
                  "    }\n"
                  "    safe[o] = 0;\n"
                  "    if (!safe[0]) return;\n"
                  "    /* Drop it from the local list right away so the inbox updates instantly */\n"
                  "    for (int i = 0; i < s->sms_n; i++) {\n"
                  "        if (!strcmp(s->sms[i].ids, safe)) {\n"
                  "            memmove(&s->sms[i], &s->sms[i + 1], (size_t)(s->sms_n - i - 1) * sizeof(s->sms[0]));\n"
                  "            s->sms_n--;\n"
                  "            if (s->sms_total > 0) s->sms_total--;\n"
                  "            break;\n"
                  "        }\n"
                  "    }\n"
                  "    char cmd[384];\n"
                  "    snprintf(cmd, sizeof(cmd), \"/usr/bin/u60-ctl sms-delete '%s' >/dev/null 2>&1; \"\n"
                  "             \"/usr/bin/u60-ctl sms-list > \" SMS_CACHE \".tmp && mv \" SMS_CACHE \".tmp \" SMS_CACHE, safe);\n"
                  "    run_bg(cmd);\n"
                  "}\n\n"
                  "void state_request_sms_refresh(void)\n{",
                  "state_request_sms_refresh")
        # latency target names, reloaded when the config file changes
        s = _sub1(s, "    /* Fast inode/mtime-gated progressive IP check sync (<33ms per-slot update) */\n",
                  "    {\n"
                  "        static time_t lc_sec = -1; static long lc_nsec = -1;\n"
                  "        struct stat lcs;\n"
                  "        time_t sec = 0; long nsec = 0;\n"
                  "        if (stat(\"/data/openwrt-custom/state/latency.json\", &lcs) == 0) { sec = lcs.st_mtim.tv_sec; nsec = lcs.st_mtim.tv_nsec; }\n"
                  "        if (sec != lc_sec || nsec != lc_nsec) {\n"
                  "            lc_sec = sec; lc_nsec = nsec;\n"
                  "            char lcb[2048] = \"\";\n"
                  "            if (sec) read_file_buf(\"/data/openwrt-custom/state/latency.json\", lcb, sizeof(lcb));\n"
                  "            for (int i = 0; i < LATENCY_ITEM_CNT; i++) {\n"
                  "                char k[8];\n"
                  "                snprintf(k, sizeof(k), \"n%d\", i);\n"
                  "                s->lat_names[i][0] = 0;\n"
                  "                if (lcb[0]) json_get(lcb, k, s->lat_names[i], sizeof(s->lat_names[i]));\n"
                  "            }\n"
                  "            changed = 1;\n"
                  "        }\n"
                  "    }\n\n"
                  "    /* Fast inode/mtime-gated progressive IP check sync (<33ms per-slot update) */\n",
                  "state_poll ip check anchor")
        sc.write_text(s, encoding="utf-8")

    # 10c. ui_main
    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "fit_text_vc" not in s:
        # fit/wrap on the translated text, not on the Chinese source
        s = _sub1(s, "    char alias_tmp[256];\n    if (!src || !*src || cap == 0) { if (cap) dst[0] = 0; return; }\n",
                  "    char alias_tmp[256], tr_tmp[512];\n    if (!src || !*src || cap == 0) { if (cap) dst[0] = 0; return; }\n"
                  "    src = gfx_tr_auto(src, tr_tmp, sizeof(tr_tmp));\n",
                  "utf8_fit_px head")
        s = _sub1(s, "    if (!src || !*src || max_lines <= 0) return 0;\n    int n = 0;\n    const char *p = src;\n",
                  "    if (!src || !*src || max_lines <= 0) return 0;\n"
                  "    static char tr_src[2560];\n"
                  "    src = gfx_tr_auto(src, tr_src, sizeof(tr_src));\n"
                  "    int n = 0;\n    const char *p = src;\n",
                  "utf8_wrap_lines head")
        s = _sub1(s, "/* UTF-8 character-boundary & ASCII-word-friendly multi-line pixel wrapper */\n",
                  "/* Draw a label inside max_px: shrink down to min_size, then ellipsize */\n"
                  "static int fit_text_vc(gfx_ctx_t *g, int font, int size, int min_size, int x, int cy, int max_px,\n"
                  "                       const char *text, gfx_col_t col, int alpha, int align)\n"
                  "{\n"
                  "    char tb[256], fb[256];\n"
                  "    const char *t = gfx_tr_auto(text, tb, sizeof(tb));\n"
                  "    int sz = size;\n"
                  "    while (sz > min_size && gfx_text_width(font, sz, t) > max_px) sz--;\n"
                  "    utf8_fit_px(fb, sizeof(fb), t, font, sz, max_px);\n"
                  "    return gfx_text_vcenter(g, font, sz, x, cy, fb, col, alpha, align);\n"
                  "}\n\n"
                  "/* UTF-8 character-boundary & ASCII-word-friendly multi-line pixel wrapper */\n",
                  "wrap helper comment")

        # Wi-Fi page bottom tiles: short English title + fit
        s = _sub1(s, '    const char *t_titles[3] = { "发射功率", "国家地区", "信道探测" };',
                  '    const char *t_titles[3] = { "发射功率", "国家地区", "信道探测' + ZWSP + '" };',
                  "wifi tile titles")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 14, cx + 11, 393, t_titles[i], th->txt_main, 255, ALIGN_LEFT);",
                  "        fit_text_vc(g, FONT_UI, 14, 12, cx + 11, 393, cw - 30, t_titles[i], th->txt_main, 255, ALIGN_LEFT);",
                  "wifi tile title draw")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 12, cx + 11, 417, t_subs[i], th->txt_muted, 255, ALIGN_LEFT);",
                  "        fit_text_vc(g, FONT_UI, 12, 11, cx + 11, 417, cw - 13, t_subs[i], th->txt_muted, 255, ALIGN_LEFT);",
                  "wifi tile sub draw")

        # Apps page quick tiles
        s = _sub1(s, '    const char *tt[3] = { "网速测速", "出口查询", "延迟检测" };',
                  '    const char *tt[3] = { "网速测速", "出口查询", "延迟检测' + ZWSP + '" };', "apps tile titles")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 13, cx + 11, 205, tt[i], th->txt_main, 255, ALIGN_LEFT);",
                  "        fit_text_vc(g, FONT_UI, 13, 11, cx + 11, 205, cw - 32, tt[i], th->txt_main, 255, ALIGN_LEFT);",
                  "apps tile title draw")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 11, cx + 11, 227, ts[i],\n                         t_busy ? RGB(118, 182, 255) : th->txt_muted, 235, ALIGN_LEFT);",
                  "        fit_text_vc(g, FONT_UI, 11, 10, cx + 11, 227, cw - 18, ts[i],\n                    t_busy ? RGB(118, 182, 255) : th->txt_muted, 235, ALIGN_LEFT);",
                  "apps tile sub draw")

        # Channel scan page
        s = _sub1(s, '        gfx_text_vcenter(g, FONT_UI, 13, 52, y + 66, "正在探测周边频谱与底噪...", th->txt_main, 255, ALIGN_LEFT);\n'
                     '        gfx_text_vcenter(g, FONT_UI, 11, 52, y + 86, "分析同频/邻频干扰及信道占空比 (约 3 秒)", th->txt_muted, 235, ALIGN_LEFT);',
                  '        fit_text_vc(g, FONT_UI, 13, 11, 52, y + 66, 244, "正在探测周边频谱与底噪...", th->txt_main, 255, ALIGN_LEFT);\n'
                  '        fit_text_vc(g, FONT_UI, 11, 9, 52, y + 86, 244, "分析同频/邻频干扰及信道占空比 (约 3 秒)", th->txt_muted, 235, ALIGN_LEFT);',
                  "chan scanning text")
        s = _sub1(s, '        gfx_text_vcenter(g, FONT_UI, 13, 160, y + 66, "点击右上角「重扫」开始信道探测", th->txt_sub, 245, ALIGN_CENTER);\n'
                     '        gfx_text_vcenter(g, FONT_UI, 11, 160, y + 86, "自动评估周边热点干扰并推荐最优空闲信道", th->txt_muted, 225, ALIGN_CENTER);',
                  '        fit_text_vc(g, FONT_UI, 13, 11, 160, y + 66, 276, "点击右上角「重扫」开始信道探测", th->txt_sub, 245, ALIGN_CENTER);\n'
                  '        fit_text_vc(g, FONT_UI, 11, 9, 160, y + 86, 276, "自动评估周边热点干扰并推荐最优空闲信道", th->txt_muted, 225, ALIGN_CENTER);',
                  "chan empty text")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 11, 22, y + 92, buf,\n                         scanning ? RGB(118, 182, 255) : th->txt_muted, 240, ALIGN_LEFT);",
                  "        fit_text_vc(g, FONT_UI, 11, 10, 22, y + 92, 276, buf,\n                    scanning ? RGB(118, 182, 255) : th->txt_muted, 240, ALIGN_LEFT);",
                  "chan info line")
        # status pill: width follows the (translated) label, right edge fixed at x=296
        s = _sub1(s, '        if (cfg_busy) {\n'
                     '            gfx_round_rect(g, 214, y + 58, 82, 32, 16, RGB(59, 130, 246), 55, RGB(96, 165, 250), 90);\n'
                     '            gfx_spinner(g, 231.0f, (float)(y + 74), 5.0f, 1.6f, now_ms, RGB(96, 165, 250));\n'
                     '            gfx_text_vcenter(g, FONT_UI, 11, 265, y + 74, "切换中", RGB(147, 197, 253), 255, ALIGN_CENTER);\n'
                     '        } else if (is_opt) {\n'
                     '            gfx_round_rect(g, 218, y + 58, 78, 32, 16, th->ok, 38, th->ok, 75);\n'
                     '            gfx_text_vcenter(g, FONT_UI, 11, 257, y + 74, "已是最优", th->ok, 255, ALIGN_CENTER);\n'
                     '        } else {\n'
                     '            gfx_round_rect(g, 214, y + 58, 82, 32, 16, RGB(37, 99, 235), 235, RGB(147, 197, 253), 85);\n'
                     '            gfx_text_vcenter(g, FONT_UI, 12, 255, y + 74, "一键优化", RGB(255, 255, 255), 255, ALIGN_CENTER);\n'
                     '            gfx_hit_add(g, 210, y + 54, 90, 40, ACT_CHPROBE_APPLY_BEST, bt);\n'
                     '        }',
                  '        if (cfg_busy) {\n'
                  '            int pw = gfx_text_width(FONT_UI, 11, "切换中") + 44;\n'
                  '            if (pw < 82) pw = 82;\n'
                  '            if (pw > 140) pw = 140;\n'
                  '            gfx_round_rect(g, 296 - pw, y + 58, pw, 32, 16, RGB(59, 130, 246), 55, RGB(96, 165, 250), 90);\n'
                  '            gfx_spinner(g, (float)(296 - pw + 17), (float)(y + 74), 5.0f, 1.6f, now_ms, RGB(96, 165, 250));\n'
                  '            fit_text_vc(g, FONT_UI, 11, 9, 296 - pw + 30, y + 74, pw - 38, "切换中", RGB(147, 197, 253), 255, ALIGN_LEFT);\n'
                  '        } else if (is_opt) {\n'
                  '            int pw = gfx_text_width(FONT_UI, 11, "已是最优") + 24;\n'
                  '            if (pw < 78) pw = 78;\n'
                  '            if (pw > 140) pw = 140;\n'
                  '            gfx_round_rect(g, 296 - pw, y + 58, pw, 32, 16, th->ok, 38, th->ok, 75);\n'
                  '            fit_text_vc(g, FONT_UI, 11, 9, 296 - pw / 2, y + 74, pw - 16, "已是最优", th->ok, 255, ALIGN_CENTER);\n'
                  '        } else {\n'
                  '            int pw = gfx_text_width(FONT_UI, 12, "一键优化") + 24;\n'
                  '            if (pw < 82) pw = 82;\n'
                  '            if (pw > 140) pw = 140;\n'
                  '            gfx_round_rect(g, 296 - pw, y + 58, pw, 32, 16, RGB(37, 99, 235), 235, RGB(147, 197, 253), 85);\n'
                  '            fit_text_vc(g, FONT_UI, 12, 10, 296 - pw / 2, y + 74, pw - 16, "一键优化", RGB(255, 255, 255), 255, ALIGN_CENTER);\n'
                  '            gfx_hit_add(g, 296 - pw - 4, y + 54, pw + 8, 40, ACT_CHPROBE_APPLY_BEST, bt);\n'
                  '        }',
                  "chan status pill")
        s = _sub1(s, '        gfx_text_vcenter(g, FONT_UI, 11, 22, y + 19, "各信道拥堵度（点击任一信道可直接切换）", th->txt_muted, 240, ALIGN_LEFT);\n',
                  '        fit_text_vc(g, FONT_UI, 11, 9, 22, y + 19, 276, "各信道拥堵度（点击任一信道可直接切换）", th->txt_muted, 240, ALIGN_LEFT);\n'
                  '        /* Right-aligned columns sized from the translated labels: [tag] [stats] [bar] */\n'
                  '        int tag_w = gfx_text_width(FONT_UI, 11, "当前");\n'
                  '        if (gfx_text_width(FONT_UI, 11, "推荐") > tag_w) tag_w = gfx_text_width(FONT_UI, 11, "推荐");\n'
                  '        if (gfx_text_width(FONT_UI, 11, "切换") > tag_w) tag_w = gfx_text_width(FONT_UI, 11, "切换");\n'
                  '        int stat_w = gfx_text_width(FONT_UI, 11, "99邻 · 100%");\n'
                  '        int stat_x = 294 - tag_w - 8 - stat_w;\n'
                  '        int bar_w = stat_x - 8 - 74;\n'
                  '        if (bar_w > 92) { bar_w = 92; stat_x = 74 + 92 + 8; }\n'
                  '        if (bar_w < 36) bar_w = 36;\n',
                  "chan list header")
        s = _sub1(s, "            gfx_round_rect(g, 74, ry + 13, 92, 8, 4, RGB(255, 255, 255), 26, 0, 0);\n"
                     "            int fw = (92 * sc + 50) / 100;\n"
                     "            if (fw < 5) fw = 5;\n"
                     "            if (fw > 92) fw = 92;\n",
                  "            gfx_round_rect(g, 74, ry + 13, bar_w, 8, 4, RGB(255, 255, 255), 26, 0, 0);\n"
                  "            int fw = (bar_w * sc + 50) / 100;\n"
                  "            if (fw < 5) fw = 5;\n"
                  "            if (fw > bar_w) fw = bar_w;\n",
                  "chan bar")
        s = _sub1(s, "            gfx_text_vcenter(g, FONT_UI, 11, 174, ry + 17, buf, th->txt_sub, 240, ALIGN_LEFT);\n",
                  "            gfx_text_vcenter(g, FONT_UI, 11, stat_x, ry + 17, buf, th->txt_sub, 240, ALIGN_LEFT);\n",
                  "chan stats")

        # Latency page: editable target names + layout that never overlaps
        s = _sub1(s, "    char buf[96], fit[96];\n    int busy = s->lat_loading && ms_before(now_ms, s->lat_pend_until);\n",
                  "    char buf[96], fit[96];\n    int busy = s->lat_loading && ms_before(now_ms, s->lat_pend_until);\n"
                  "    static const gfx_col_t extra_cols[3] = { RGB(167, 139, 250), RGB(45, 212, 191), RGB(251, 146, 60) };\n",
                  "latency locals")
        s = _sub1(s, "    int pw = gfx_text_width(FONT_UI, 10, pill_txt) + 18;\n"
                     "    gfx_round_rect(g, 298 - pw, y + 10, pw, 18, 9, pill_col, 42, pill_col, 72);\n"
                     "    gfx_text_vcenter(g, FONT_UI, 10, 298 - pw / 2, y + 19, pill_txt, pill_col, 255, ALIGN_CENTER);\n",
                  "    int pw = gfx_text_width(FONT_UI, 11, pill_txt) + 20;\n"
                  "    gfx_round_rect(g, 298 - pw, y + 9, pw, 20, 10, pill_col, 42, pill_col, 72);\n"
                  "    gfx_text_vcenter(g, FONT_UI, 11, 298 - pw / 2, y + 19, pill_txt, pill_col, 255, ALIGN_CENTER);\n",
                  "latency summary pill")
        s = _sub1(s, "        gfx_glass_card(g, cx, cy, cw, ch, 14, item_busy);\n"
                     "        gfx_disc(g, (float)(cx + 15), (float)(cy + 19), 3.6f, brand_cols[i], 245);\n"
                     "        gfx_text_vcenter(g, FONT_UI, 13, cx + 24, cy + 19, names[i], th->txt_main, 255, ALIGN_LEFT);\n",
                  "        gfx_glass_card(g, cx, cy, cw, ch, 14, item_busy);\n"
                  "        int custom_nm = s->lat_names[i][0] != 0;\n"
                  "        gfx_disc(g, (float)(cx + 15), (float)(cy + 19), 3.6f, custom_nm ? extra_cols[i % 3] : brand_cols[i], 245);\n"
                  "        gfx_lang_raw(custom_nm);\n"
                  "        fit_text_vc(g, FONT_UI, 13, 11, cx + 24, cy + 19, cw - 34, custom_nm ? s->lat_names[i] : names[i],\n"
                  "                    th->txt_main, 255, ALIGN_LEFT);\n"
                  "        gfx_lang_raw(0);\n",
                  "latency card name")
        s = _sub1(s, "            gfx_spinner(g, (float)(cx + cw - 16), (float)(cy + 19), 4.6f, 1.5f, now_ms, RGB(96, 165, 250));\n",
                  "            gfx_spinner(g, (float)(cx + cw - 16), (float)(cy + 49), 4.6f, 1.5f, now_ms, RGB(96, 165, 250));\n",
                  "latency spinner")
        s = _sub1(s, "            gfx_text_vcenter(g, FONT_UI, 10, cx + cw - 12, cy + 19, q_lbl, q_col, 245, ALIGN_RIGHT);\n",
                  "            fit_text_vc(g, FONT_UI, 11, 9, cx + cw - 12, cy + 50, 60, q_lbl, q_col, 245, ALIGN_RIGHT);\n",
                  "latency quality label")
        s = _sub1(s, '            gfx_text_vcenter(g, FONT_UI, 10, cx + cw - 12, cy + 19, "不可达", th->bad, 245, ALIGN_RIGHT);\n'
                     '            gfx_text_vcenter(g, FONT_UI, 14, cx + 12, cy + 49, "连接超时", th->bad, 245, ALIGN_LEFT);\n',
                  '            fit_text_vc(g, FONT_UI, 13, 11, cx + 12, cy + 49, cw - 24, "连接超时", th->bad, 245, ALIGN_LEFT);\n',
                  "latency unreachable")
        s = _sub1(s, "            gfx_text_vcenter(g, FONT_UI, 10, cx + cw - 12, cy + 19, q_lbl, th->txt_muted, 210, ALIGN_RIGHT);\n",
                  "            gfx_text_vcenter(g, FONT_UI, 11, cx + cw - 12, cy + 50, q_lbl, th->txt_muted, 210, ALIGN_RIGHT);\n",
                  "latency idle label")

        s = _sub1(s, "        gfx_spinner(g, 100.0f, (float)(y + 23), 5.8f, 1.8f, now_ms, RGB(147, 197, 253));\n",
                  "        gfx_spinner(g, 170.0f - (float)gfx_text_width(FONT_UI, 14, \"正在检测网络延迟...\") * 0.5f - 14.0f,\n"
                  "                    (float)(y + 23), 5.8f, 1.8f, now_ms, RGB(147, 197, 253));\n",
                  "latency busy button spinner")

        # Lockscreen stacked-notification shadows follow light/dark themes
        s = _sub1(s, "            gfx_round_rect(g, 26, 314, 268, 76, 15, RGB(18, 24, 36), 145, RGB(255, 255, 255), 20);",
                  "            gfx_round_rect(g, 26, 314, 268, 76, 15, th->is_light ? RGB(255, 255, 255) : RGB(18, 24, 36),\n"
                  "                           th->is_light ? 105 : 145, RGB(255, 255, 255), th->is_light ? 150 : 20);",
                  "cover stack shadow 3")
        s = _sub1(s, "            gfx_round_rect(g, 18, 306, 284, 78, 16, RGB(16, 21, 32), 165, RGB(255, 255, 255), 25);",
                  "            gfx_round_rect(g, 18, 306, 284, 78, 16, th->is_light ? RGB(255, 255, 255) : RGB(16, 21, 32),\n"
                  "                           th->is_light ? 135 : 165, RGB(255, 255, 255), th->is_light ? 170 : 25);",
                  "cover stack shadow 2")

        # SMS detail: two-tap delete button
        s = _sub1(s, "    int      sms_return_parent;\n",
                  "    int      sms_return_parent;\n    uint32_t sms_del_arm_until;\n    char     sms_del_arm_ids[96];\n",
                  "ui_nav_t sms fields")
        s = _sub1(s, "    ACT_SMS_TOGGLE_READ,\n", "    ACT_SMS_TOGGLE_READ,\n    ACT_SMS_DELETE,\n", "ACT enum")
        s = _sub1(s, "        gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22 + ln * 21, wlines[ln], th->txt_main, 252, ALIGN_LEFT);\n"
                     "    }\n    gfx_lang_raw(0);\n    return y + body_h + 18;",
                  "        gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22 + ln * 21, wlines[ln], th->txt_main, 252, ALIGN_LEFT);\n"
                  "    }\n    gfx_lang_raw(0);\n"
                  "    y += body_h + 12;\n"
                  "    if (m->ids[0]) {\n"
                  "        int armed = ms_before(mono_ms(), nv->sms_del_arm_until) && !strcmp(nv->sms_del_arm_ids, m->ids);\n"
                  "        gfx_round_rect(g, 10, y, 300, 44, 14,\n"
                  "                       armed ? RGB(220, 38, 38) : RGB(239, 68, 68), armed ? 232 : 34,\n"
                  "                       RGB(248, 113, 113), armed ? 130 : 95);\n"
                  "        fit_text_vc(g, FONT_UI, 14, 12, 160, y + 22, 270, armed ? \"再次点击确认删除\" : \"删除短信\",\n"
                  "                    armed ? RGB(255, 255, 255) : RGB(248, 113, 113), 255, ALIGN_CENTER);\n"
                  "        gfx_hit_add(g, 10, y, 300, 44, ACT_SMS_DELETE, idx);\n"
                  "        y += 44;\n"
                  "    }\n"
                  "    return y + 18;",
                  "detail body end")
        s = _sub1(s, "    case ACT_SMS_TOGGLE_READ: {\n",
                  "    case ACT_SMS_DELETE: {\n"
                  "        u60_sms_t fallback_sms;\n"
                  "        const u60_sms_t *list = NULL;\n"
                  "        int count = get_sms_items_view(s, &fallback_sms, &list);\n"
                  "        if (param < 0 || param >= count || !list[param].ids[0]) break;\n"
                  "        char ids[96];\n"
                  "        snprintf(ids, sizeof(ids), \"%s\", list[param].ids);\n"
                  "        if (!(ms_before(now_ms, nv->sms_del_arm_until) && !strcmp(nv->sms_del_arm_ids, ids))) {\n"
                  "            snprintf(nv->sms_del_arm_ids, sizeof(nv->sms_del_arm_ids), \"%s\", ids);\n"
                  "            nv->sms_del_arm_until = ms_deadline(now_ms, 3000);\n"
                  "            show_toast(nv, \"再次点击确认删除\", now_ms);\n"
                  "            break;\n"
                  "        }\n"
                  "        nv->sms_del_arm_until = 0;\n"
                  "        nv->sms_del_arm_ids[0] = '\\0';\n"
                  "        state_act_sms_delete(s, ids);\n"
                  "        nv->subpage = SUB_SMS;\n"
                  "        nv->parent_sub = nv->sms_return_parent;\n"
                  "        nv->scroll_y = nv->sms_list_scroll_y;\n"
                  "        nv->sms_sel_idx = 0;\n"
                  "        show_toast(nv, \"短信已删除\", now_ms);\n"
                  "        break;\n"
                  "    }\n"
                  "    case ACT_SMS_TOGGLE_READ: {\n",
                  "ACT_SMS_DELETE handler")
        um.write_text(s, encoding="utf-8")

    # 10c'. battery page: the per-mode description lines (charging policy / reverse power)
    # must stay inside their 300 px card in every mode and language
    s = um.read_text(encoding="utf-8")
    if "fit_text_vc(g, FONT_UI, 11, 10, 22, y + 76, 276, cp_desc" not in s:
        s = _sub1(s, "    gfx_text_vcenter(g, FONT_UI, 11, 22, y + 76, cp_desc, th->txt_muted, 235, ALIGN_LEFT);",
                  "    fit_text_vc(g, FONT_UI, 11, 10, 22, y + 76, 276, cp_desc, th->txt_muted, 235, ALIGN_LEFT);",
                  "charging policy desc")
        s = _sub1(s, "    gfx_text_vcenter(g, FONT_UI, 11, 22, y + 76, rc_desc, th->txt_muted, 235, ALIGN_LEFT);",
                  "    fit_text_vc(g, FONT_UI, 11, 10, 22, y + 76, 276, rc_desc, th->txt_muted, 235, ALIGN_LEFT);",
                  "reverse power desc")
        um.write_text(s, encoding="utf-8")

    # 10d. u60-ctl: editable latency targets + English exit-IP geolocation
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")
    if "latency-get" not in s:
        defs = ",\n".join(f"\t{{ name: '{n}', url: '{u}' }}" for n, u in LAT_DEFAULTS)
        # upstream 027ea82 writes the path as a template under TMP_DIR; accept either form
        sms_c = next((ln for ln in ("const SCR_SMS_CACHE = `${TMP_DIR}/u60-scr-sms.json`;\n",
                                    "const SCR_SMS_CACHE = '/tmp/u60-scr-sms.json';\n") if ln in s),
                     "const SCR_SMS_CACHE = '/tmp/u60-scr-sms.json';\n")
        s = _sub1(s, sms_c,
                  sms_c +
                  "const LAT_CFG       = '/data/openwrt-custom/state/latency.json';\n"
                  f"const LAT_DEFAULTS  = [\n{defs}\n];\n\n"
                  "// Latency targets: defaults unless customised (n<i>/u<i> in LAT_CFG; empty = default)\n"
                  "function lat_sites() {\n"
                  "\tlet raw = fs.readfile(LAT_CFG);\n"
                  "\tlet j = raw ? json(raw) : null;\n"
                  "\tif (type(j) != 'object') j = {};\n"
                  "\tlet out = [];\n"
                  "\tfor (let i = 0; i < 6; i++) {\n"
                  "\t\tlet nm = trim('' + (j[`n${i}`] ?? ''));\n"
                  "\t\tlet url = trim('' + (j[`u${i}`] ?? ''));\n"
                  "\t\tif (url == 'https://telegram.org/favicon.ico' || url == 'https://x.com/favicon.ico') url = '';   // retired defaults\n"
                  "\t\tpush(out, { name: nm || LAT_DEFAULTS[i].name, url: url || LAT_DEFAULTS[i].url, custom_name: nm != '', custom_url: url != '' });\n"
                  "\t}\n"
                  "\treturn out;\n"
                  "}\n",
                  "u60-ctl constants")
        s = _sub1(s, "} else if (cmd == 'latency-check') {\n",
                  "} else if (cmd == 'latency-get') {\n"
                  "\tlet defs = [];\n"
                  "\tfor (let d in LAT_DEFAULTS) push(defs, { name: d.name, url: d.url });\n"
                  "\tprint(sprintf('%J\\n', { ok: true, sites: lat_sites(), defaults: defs }));\n"
                  "} else if (cmd == 'latency-set') {\n"
                  "\tlet p = json(ARGV[1] || '{}');\n"
                  "\tlet src = (type(p) == 'object' && type(p.sites) == 'array') ? p.sites : [];\n"
                  "\tlet o = {};\n"
                  "\tfor (let i = 0; i < 6; i++) {\n"
                  "\t\tlet it = (type(src[i]) == 'object') ? src[i] : {};\n"
                  "\t\tlet nm = replace(trim('' + (it.name ?? '')), /[\"\\\\\\x01-\\x1f]/g, '');\n"
                  "\t\tlet url = replace(trim('' + (it.url ?? '')), /[[:space:]'\"`$<>|;&(){}\\\\]/g, '');\n"
                  "\t\tif (url != '' && !match(url, /^https?:\\/\\//i)) url = 'https://' + url;\n"
                  "\t\tif (nm == LAT_DEFAULTS[i].name) nm = '';\n"
                  "\t\tif (url == LAT_DEFAULTS[i].url) url = '';\n"
                  "\t\tif (length(nm) > 72) { let e = 72; while (e > 0 && (ord(nm, e) & 0xC0) == 0x80) e--; nm = substr(nm, 0, e); }\n"
                  "\t\to[`n${i}`] = nm;\n"
                  "\t\to[`u${i}`] = substr(url, 0, 200);\n"
                  "\t}\n"
                  "\tfs.mkdir('/data/openwrt-custom/state');\n"
                  "\tfs.writefile(LAT_CFG + '.tmp', sprintf('%J\\n', o));\n"
                  "\tfs.rename(LAT_CFG + '.tmp', LAT_CFG);\n"
                  "\tprint(sprintf('%J\\n', { ok: true, sites: lat_sites() }));\n"
                  "} else if (cmd == 'latency-check') {\n",
                  "latency-check head")
        old_probes = ("\t\t'probe_url 0 head \\'https://www.xiaohongshu.com/favicon.ico\\' &',\n"
                      "\t\t'probe_url 1 head \\'https://www.bilibili.com/favicon.ico\\' &',\n"
                      "\t\t'probe_url 2 head \\'https://pvp.qq.com/favicon.ico\\' &',\n"
                      "\t\t'probe_url 3 head \\'https://gp.qq.com/favicon.ico\\' &',\n"
                      "\t\t'probe_url 4 get  \\'https://www.google.com/generate_204\\' &',\n"
                      "\t\t'probe_url 5 get  \\'https://www.youtube.com/generate_204\\' &',\n")
        s = _sub1(s, old_probes, "\t\t'__U60_LAT_PROBES__',\n", "latency probe lines")
        s = _sub1(s, "\tfs.writefile(sh_path, worker_sh);\n\tspawn_detached(`sh ${sq(sh_path)}`);\n\n\tlet elapsed_ms = 0;\n\tlet max_wait_ms = 6000;\n",
                  "\tlet lat_probes = [];\n"
                  "\tlet l_sites = lat_sites();\n"
                  "\tfor (let i = 0; i < 6; i++) {\n"
                  "\t\tlet u = replace(l_sites[i].url, /'/g, '');\n"
                  "\t\tlet md = match(u, /generate_204|^http:\\/\\//) ? 'get ' : 'head';\n"
                  "\t\tpush(lat_probes, `probe_url ${i} ${md} '${u}' &`);\n"
                  "\t}\n"
                  "\tworker_sh = replace(worker_sh, '__U60_LAT_PROBES__', join('\\n', lat_probes));\n"
                  "\tfs.writefile(sh_path, worker_sh);\n\tspawn_detached(`sh ${sq(sh_path)}`);\n\n\tlet elapsed_ms = 0;\n\tlet max_wait_ms = 6000;\n",
                  "latency worker write")
        # English screen: ask ip.sb first (English geodata), ipip.net only as fallback
        s = _sub1(s, "\t\t`HTTP_PORT=${http_port}`,\n\t\t'',\n\t\t'resolve_v4() {',",
                  "\t\t`HTTP_PORT=${http_port}`,\n"
                  "\t\t`IPC_EN=${(trim(fs.readfile('/etc/u60-screen-lang') || '') == '2') ? 1 : 0}`,\n"
                  "\t\t'',\n\t\t'resolve_v4() {',",
                  "ip-check worker vars")
        s = _sub1(s, "\t\t'work_dv4() {',\n\t\t'\tip4=\"$(resolve_v4 myip.ipip.net)\"',",
                  "\t\t'work_dv4() {',\n"
                  "\t\t'\tif [ \"$IPC_EN\" = \"1\" ]; then',\n"
                  "\t\t'\t\tsb4=\"$(resolve_v4 api-ipv4.ip.sb)\"',\n"
                  "\t\t'\t\t[ -z \"$sb4\" ] && sb4=\"$(resolve_v4_doh api-ipv4.ip.sb)\"',\n"
                  "\t\t'\t\trs4=\"\"; [ -n \"$sb4\" ] && rs4=\"--resolve api-ipv4.ip.sb:443:$sb4\"',\n"
                  "\t\t'\t\tout=\"$($D_RUN curl -4 $rs4 -f -sS --connect-timeout 2 -m 4 -A Mozilla/5.0 https://api-ipv4.ip.sb/geoip 2>/dev/null)\"',\n"
                  "\t\t'\t\tcase \"$out\" in *\\\\\"ip\\\\\"*) printf \\'%s\\\\n\\' \"$out\" > \"${P_BASE}-dv4.tmp\"; mv -f \"${P_BASE}-dv4.tmp\" \"${P_BASE}-dv4.done\"; return ;; esac',\n"
                  "\t\t'\tfi',\n"
                  "\t\t'\tip4=\"$(resolve_v4 myip.ipip.net)\"',",
                  "ip-check work_dv4")
        s = _sub1(s, "\t\t'work_dv6() {',\n\t\t'\tusleep 80000 2>/dev/null || true',\n",
                  "\t\t'work_dv6() {',\n\t\t'\tusleep 80000 2>/dev/null || true',\n"
                  "\t\t'\tif [ \"$IPC_EN\" = \"1\" ]; then',\n"
                  "\t\t'\t\tsb6=\"$(resolve_v6_all api-ipv6.ip.sb | head -n 1)\"',\n"
                  "\t\t'\t\t[ -z \"$sb6\" ] && sb6=\"$(resolve_v6_doh api-ipv6.ip.sb | head -n 1)\"',\n"
                  "\t\t'\t\trs6=\"\"; [ -n \"$sb6\" ] && rs6=\"--resolve api-ipv6.ip.sb:443:[$sb6]\"',\n"
                  "\t\t'\t\tout=\"$($D_RUN curl -6 $rs6 -f -sS --connect-timeout 2 -m 4 -A Mozilla/5.0 https://api-ipv6.ip.sb/geoip 2>/dev/null)\"',\n"
                  "\t\t'\t\tcase \"$out\" in *\\\\\"ip\\\\\"*) printf \\'%s\\\\n\\' \"$out\" > \"${P_BASE}-dv6.tmp\"; mv -f \"${P_BASE}-dv6.tmp\" \"${P_BASE}-dv6.done\"; return ;; esac',\n"
                  "\t\t'\tfi',\n",
                  "ip-check work_dv6")
        ctl.write_text(s, encoding="utf-8")

    # 10e. LuCI Tools page: card to edit the 6 latency targets
    tj = OVERLAY / "www" / "luci-static" / "resources" / "view" / "u60" / "tools.js"
    s = tj.read_text(encoding="utf-8")
    if "u60LatencyCard" not in s:
        s = _sub1(s, "return view.extend({\n",
                  "function u60LatencyCard() {\n"
                  "\tvar rows = [ 0, 1, 2, 3, 4, 5 ].map(function(i) {\n"
                  "\t\treturn E('div', {\n"
                  "\t\t\t'style': 'padding:12px 14px;border-radius:12px;background:var(--ut-card-sub);border:1px solid var(--ut-border);display:flex;flex-direction:column;gap:8px;min-width:0;'\n"
                  "\t\t}, [\n"
                  "\t\t\tE('div', { 'style': 'display:flex;justify-content:space-between;align-items:center;gap:10px;' }, [\n"
                  "\t\t\t\tE('span', { 'style': 'font-size:13px;font-weight:700;white-space:nowrap;' }, [ '站点 ' + (i + 1) ]),\n"
                  "\t\t\t\tE('div', { 'style': 'width:150px;' }, [\n"
                  "\t\t\t\t\tE('input', { 'id': 'u60-lat-name-' + i, 'type': 'text', 'class': 'ut-input', 'maxlength': '24',\n"
                  "\t\t\t\t\t\t'style': 'height:32px !important;font-size:12.5px !important;', 'placeholder': '名称' })\n"
                  "\t\t\t\t])\n"
                  "\t\t\t]),\n"
                  "\t\t\tE('input', { 'id': 'u60-lat-url-' + i, 'type': 'text', 'class': 'ut-input ut-mono',\n"
                  "\t\t\t\t'style': 'height:36px !important;font-size:12px !important;', 'placeholder': 'https://...' })\n"
                  "\t\t]);\n"
                  "\t});\n"
                  "\tvar fill = function(sites) {\n"
                  "\t\t(sites || []).forEach(function(st, i) {\n"
                  "\t\t\tvar n = document.getElementById('u60-lat-name-' + i), u = document.getElementById('u60-lat-url-' + i);\n"
                  "\t\t\tif (n) n.value = st.name || '';\n"
                  "\t\t\tif (u) u.value = st.url || '';\n"
                  "\t\t});\n"
                  "\t};\n"
                  "\tvar defaults = [];\n"
                  "\tL.resolveDefault(fs.exec('/usr/bin/u60-ctl', [ 'latency-get' ]), { stdout: '{}' }).then(function(r) {\n"
                  "\t\tvar j = {};\n"
                  "\t\ttry { j = JSON.parse((r && r.stdout) || '{}'); } catch (e) {}\n"
                  "\t\tdefaults = j.defaults || [];\n"
                  "\t\tfill(j.sites);\n"
                  "\t});\n"
                  "\treturn E('div', { 'class': 'ut-card', 'style': 'display:flex;flex-direction:column;gap:16px;grid-column:1 / -1;' }, [\n"
                  "\t\tE('div', {}, [\n"
                  "\t\t\tE('h3', { 'class': 'ut-card-title' }, [ '机身小屏延迟检测站点' ]),\n"
                  "\t\t\tE('p', { 'class': 'ut-card-desc' }, [ '自定义机身屏幕「网络延迟检测」页面的 6 个测试目标，网址可只填域名（如 www.baidu.com）。' ])\n"
                  "\t\t]),\n"
                  "\t\tE('div', { 'style': 'display:grid;grid-template-columns:repeat(auto-fill, minmax(320px, 1fr));gap:10px;' }, rows),\n"
                  "\t\tE('div', { 'style': 'display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;' }, [\n"
                  "\t\t\tE('button', { 'type': 'button', 'class': 'ut-btn', 'click': function() {\n"
                  "\t\t\t\tfill(defaults);\n"
                  "\t\t\t\treturn fs.exec('/usr/bin/u60-ctl', [ 'latency-set', JSON.stringify({ sites: [] }) ]).then(function() {\n"
                  "\t\t\t\t\ttoastInfo('已恢复默认延迟检测站点');\n"
                  "\t\t\t\t});\n"
                  "\t\t\t} }, [ '恢复默认' ]),\n"
                  "\t\t\tE('button', { 'type': 'button', 'class': 'ut-btn ut-btn-primary', 'click': function() {\n"
                  "\t\t\t\tvar sites = [ 0, 1, 2, 3, 4, 5 ].map(function(i) {\n"
                  "\t\t\t\t\treturn {\n"
                  "\t\t\t\t\t\tname: (document.getElementById('u60-lat-name-' + i).value || '').trim(),\n"
                  "\t\t\t\t\t\turl: (document.getElementById('u60-lat-url-' + i).value || '').trim()\n"
                  "\t\t\t\t\t};\n"
                  "\t\t\t\t});\n"
                  "\t\t\t\treturn fs.exec('/usr/bin/u60-ctl', [ 'latency-set', JSON.stringify({ sites: sites }) ]).then(function(r) {\n"
                  "\t\t\t\t\tvar j = {};\n"
                  "\t\t\t\t\ttry { j = JSON.parse((r && r.stdout) || '{}'); } catch (e) {}\n"
                  "\t\t\t\t\tfill(j.sites);\n"
                  "\t\t\t\t\ttoastInfo('延迟检测站点已保存并同步至机身屏幕');\n"
                  "\t\t\t\t});\n"
                  "\t\t\t} }, [ '保存同步至小屏' ])\n"
                  "\t\t])\n"
                  "\t]);\n"
                  "}\n\n"
                  "return view.extend({\n",
                  "tools.js view.extend")
        # device pane: IMEI and speedtest cards share one height, latency card spans the full width below
        s = _sub1(s, "\t\t\tE('div', { 'class': 'ut-two-col' }, [\n\t\t\t\t// Card A: IMEI",
                  "\t\t\tE('div', { 'class': 'ut-two-col', 'style': 'align-items:stretch;' }, [\n\t\t\t\t// Card A: IMEI",
                  "tools.js device two-col")
        s = _sub1(s, "E('div', { 'style': 'display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;' }, [",
                  "E('div', { 'style': 'display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;margin-top:auto;' }, [",
                  "tools.js IMEI buttons")
        s = _sub1(s, "\t\t\t\t\t\t}, [ '保存同步至小屏' ])\n\t\t\t\t\t])\n\t\t\t\t])\n\t\t\t])\n\t\t]);\n\t\tbody.appendChild(paneDevice);",
                  "\t\t\t\t\t\t}, [ '保存同步至小屏' ])\n\t\t\t\t\t])\n\t\t\t\t]),\n\t\t\t\tu60LatencyCard()\n\t\t\t])\n\t\t]);\n\t\tbody.appendChild(paneDevice);",
                  "tools.js device pane end")
        tj.write_text(s, encoding="utf-8")

    # 10f. /u60/ carrier table: the bandwidth column is narrow -> "BW" in English
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    if "<th>带宽" + ZWSP + "</th>" not in s:
        s = _sub1(s, "<th>带宽</th>", "<th>带宽" + ZWSP + "</th>", "mobile carrier table bandwidth header")
        aj.write_text(s, encoding="utf-8")

    # 10g. /u60/ mobile console: edit the LCD latency-test targets (System tab)
    api = OVERLAY / "www" / "cgi-bin" / "u60-api"
    s = api.read_text(encoding="utf-8")
    if "latency_get" not in s:
        s = _sub1(s, "theme_list: 1, traffic_get: 1, speedtest_get: 1, ip_check: 1,",
                  "theme_list: 1, traffic_get: 1, speedtest_get: 1, ip_check: 1, latency_get: 1,", "u60-api read-only list")
        s = _sub1(s, "} else if (action == 'speedtest_get') {",
                  "} else if (action == 'latency_get') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl latency-get'));\n"
                  "} else if (action == 'latency_set') {\n"
                  "\trespond(200, sh_json(`/usr/bin/u60-ctl latency-set ${sq(sprintf('%J', { sites: (type(body.sites) == 'array') ? body.sites : [] }))}`));\n"
                  "} else if (action == 'speedtest_get') {", "u60-api speedtest_get")
        api.write_text(s, encoding="utf-8")
    s = aj.read_text(encoding="utf-8")
    if "lat-save-btn" not in s:
        s = _sub1(s, "    'speedtest_get', 'ip_check', 'voice_status',",
                  "    'speedtest_get', 'ip_check', 'voice_status', 'latency_get',", "mobile read-only actions")
        rows = "".join(
            f'          <div style="display:flex;gap:6px;align-items:center;margin-bottom:8px;">'
            f'<span class="muted" style="min-width:42px;font-size:12px;">站点 {i + 1}</span>'
            f'<input id="lat-n-{i}" class="ios-input" maxlength="24" placeholder="名称" style="width:30%;padding:7px 9px;font-size:13px;">'
            f'<input id="lat-u-{i}" class="ios-input" placeholder="https://..." style="flex:1;min-width:0;padding:7px 9px;font-size:12px;font-family:monospace;">'
            f'</div>\n' for i in range(6))
        s = _sub1(s, '        <button class="btn-primary full" id="sc-save-btn">保存屏幕设置</button>\n      </section>\n',
                  '        <button class="btn-primary full" id="sc-save-btn">保存屏幕设置</button>\n      </section>\n\n'
                  '      <section class="card">\n'
                  '        <h3 class="sec-title">机身小屏延迟检测站点</h3>\n'
                  '        <div class="muted" style="margin-bottom:10px;">自定义机身屏幕「网络延迟检测」页面的 6 个测试目标，网址可只填域名（如 www.baidu.com）。</div>\n'
                  + rows +
                  '        <div class="grid-2" style="margin-top:4px;">\n'
                  '          <button class="btn-soft" id="lat-reset-btn">恢复默认</button>\n'
                  '          <button class="btn-primary" id="lat-save-btn">保存同步至小屏</button>\n'
                  '        </div>\n'
                  '      </section>\n',
                  "mobile screen settings card end")
        s = _sub1(s, "    document.querySelectorAll('.u60-lang-btn').forEach(btn => { btn.onclick = () => { if (window.U60I18N) window.U60I18N.setLang(btn.dataset.lang); }; });\n",
                  "    document.querySelectorAll('.u60-lang-btn').forEach(btn => { btn.onclick = () => { if (window.U60I18N) window.U60I18N.setLang(btn.dataset.lang); }; });\n"
                  "    (function initLatencySites() {\n"
                  "      let latDefaults = [];\n"
                  "      const fill = (sites) => (sites || []).forEach((st, i) => {\n"
                  "        const n = document.getElementById('lat-n-' + i), u = document.getElementById('lat-u-' + i);\n"
                  "        if (n) n.value = st.name || '';\n"
                  "        if (u) u.value = st.url || '';\n"
                  "      });\n"
                  "      api('latency_get').then(r => { if (r && r.ok) { latDefaults = r.defaults || []; fill(r.sites); } }).catch(() => {});\n"
                  "      const save = async (sites, msg) => {\n"
                  "        try {\n"
                  "          const r = await api('latency_set', { sites });\n"
                  "          if (r && r.ok) { fill(r.sites); toast(msg); } else { toast('保存失败', true); }\n"
                  "        } catch (e) {\n"
                  "          if (!e || e.message !== 'AUTH') toast('保存失败', true);\n"
                  "        }\n"
                  "      };\n"
                  "      const sv = document.getElementById('lat-save-btn');\n"
                  "      if (sv) sv.onclick = () => save([0, 1, 2, 3, 4, 5].map(i => ({\n"
                  "        name: ((document.getElementById('lat-n-' + i) || {}).value || '').trim(),\n"
                  "        url: ((document.getElementById('lat-u-' + i) || {}).value || '').trim()\n"
                  "      })), '延迟检测站点已保存并同步至机身屏幕');\n"
                  "      const rs = document.getElementById('lat-reset-btn');\n"
                  "      if (rs) rs.onclick = () => { fill(latDefaults); save([], '已恢复默认延迟检测站点'); };\n"
                  "    })();\n",
                  "mobile renderSys handlers")
        aj.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        srcs = [str(ns / "src" / "ui_main.c"), str(ns / "src" / "state.c")]
        if inc_ft:
            srcs.append(str(ns / "src" / "gfx.c"))
        for src in srcs:
            subprocess.run(
                ["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                 f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], src],
                check=True,
            )
    print("[OK] LCD: SMS delete, English layout fixes, editable latency targets, English exit-IP geo")


# ---------------------------------------------------------------------------
# 11. Six "Obsidian accent" LCD themes (pitch-black base + dim colour glows) with
#     controls that follow the theme colour. They live at theme index 64..69 so the
#     existing custom-theme numbering (4 + n) on the device and in both web UIs is untouched.
# ---------------------------------------------------------------------------
EXT_THEMES = [
    # name, short, card_bg, border, accent, accent2, desc
    ("曜石 · 蓝焰", "蓝焰", (16, 20, 32), (190, 215, 255), (59, 130, 246), (56, 189, 248), "纯黑底色 · 右下暗蓝光与细蓝地平线"),
    ("曜石 · 紫晶", "紫晶", (20, 17, 32), (225, 210, 255), (139, 92, 246), (217, 70, 239), "纯黑底色 · 左上暗紫光点缀洋红"),
    ("曜石 · 翡翠", "翡翠", (14, 22, 24), (200, 255, 230), (16, 185, 129), (45, 212, 191), "纯黑底色 · 底部两缕翡翠极光"),
    ("曜石 · 琥珀", "琥珀", (24, 19, 16), (255, 230, 200), (245, 158, 11), (249, 115, 22), "纯黑底色 · 左下暖橙余烬光"),
    ("曜石 · 霓虹", "霓虹", (17, 17, 28), (220, 240, 255), (34, 211, 238), (236, 72, 153), "纯黑底色 · 青与洋红两道霓虹线"),
    ("曜石 · 极光", "极光", (14, 20, 28), (210, 250, 240), (45, 212, 191), (129, 140, 248), "纯黑底色 · 上方淡青紫极光带"),
    ("液态玻璃", "玻璃", (14, 18, 28), (235, 242, 255), (2, 132, 199), (56, 189, 248), "近黑底色 · 三团柔光透过玻璃卡片"),
    # 71..76: UI styles (section 23), each solid + glass
    ("iOS", "iOS", (28, 28, 30), (255, 255, 255), (10, 132, 255), (100, 210, 255), "iOS 风格 · 纯黑底色与深灰分组卡片"),
    ("iOS · 玻璃", "iOS", (44, 44, 50), (255, 255, 255), (10, 132, 255), (100, 210, 255), "iOS 风格 · 纯黑底色与暗色磨砂玻璃卡片"),
    ("Google", "Google", (29, 32, 38), (196, 198, 208), (88, 140, 235), (242, 184, 230), "Google 风格 · 纯黑底色与 Material 3 色块"),
    ("Google · 玻璃", "Google", (40, 44, 56), (235, 240, 255), (88, 140, 235), (242, 184, 230), "Google 风格 · 纯黑底色与暗色玻璃卡片"),
    ("Nothing", "Nothing", (27, 27, 27), (255, 255, 255), (215, 25, 33), (255, 255, 255), "Nothing 风格 · 纯黑底色、点阵数字与一点红"),
    ("Nothing · 玻璃", "Nothing", (42, 42, 42), (255, 255, 255), (215, 25, 33), (255, 255, 255), "Nothing 风格 · 纯黑底色与烟灰玻璃卡片"),
]
# per-theme card / border alpha (default 208 / 34): the glass theme lets the glow through
EXT_ALPHA = {6: (150, 50), 7: (255, 16), 8: (168, 46), 9: (255, 14), 10: (170, 42), 11: (255, 16), 12: (172, 44)}
# per-theme page background / text / status colours (default: Obsidian values)
EXT_OVR = {
    7: dict(bg=((0, 0, 0), (0, 0, 0)), txt=((255, 255, 255), (199, 199, 204), (142, 142, 147)),
            st=((48, 209, 88), (255, 159, 10), (255, 69, 58))),
    8: dict(bg=((0, 0, 0), (0, 0, 0)), txt=((255, 255, 255), (214, 214, 222), (160, 160, 170)), st=((48, 209, 88), (255, 159, 10), (255, 69, 58))),
    9: dict(bg=((0, 0, 0), (0, 0, 0)), txt=((226, 226, 233), (196, 198, 208), (142, 144, 153)),
            st=((139, 216, 167), (255, 185, 92), (255, 180, 171))),
    10: dict(bg=((0, 0, 0), (0, 0, 0)), txt=((236, 236, 242), (206, 210, 222), (156, 160, 172)), st=((139, 216, 167), (255, 185, 92), (255, 180, 171))),
    11: dict(bg=((0, 0, 0), (0, 0, 0)), txt=((255, 255, 255), (200, 200, 200), (138, 138, 138)),
             st=((120, 220, 140), (255, 184, 0), (235, 60, 60))),
    12: dict(bg=((0, 0, 0), (0, 0, 0)), txt=((255, 255, 255), (206, 206, 206), (146, 146, 146)), st=((120, 220, 140), (255, 184, 0), (235, 60, 60))),
}
GLASS_THEME_ID = 70
EXT_EN = {
    "曜石 · 蓝焰": "Obsidian · Blue", "曜石 · 紫晶": "Obsidian · Amethyst", "曜石 · 翡翠": "Obsidian · Emerald",
    "曜石 · 琥珀": "Obsidian · Amber", "曜石 · 霓虹": "Obsidian · Neon", "曜石 · 极光": "Obsidian · Aurora",
    "蓝焰": "Blue", "紫晶": "Amethyst", "翡翠": "Emerald", "琥珀": "Amber", "霓虹": "Neon",
    "纯黑底色 · 右下暗蓝光与细蓝地平线": "Pitch black · dim blue glow and a thin blue horizon",
    "纯黑底色 · 左上暗紫光点缀洋红": "Pitch black · dim violet glow with a magenta spark",
    "纯黑底色 · 底部两缕翡翠极光": "Pitch black · two faint emerald aurora wisps",
    "纯黑底色 · 左下暖橙余烬光": "Pitch black · warm amber ember glow",
    "纯黑底色 · 青与洋红两道霓虹线": "Pitch black · cyan and magenta neon streaks",
    "纯黑底色 · 上方淡青紫极光带": "Pitch black · faint teal-violet aurora band",
    "液态玻璃": "Liquid Glass", "玻璃": "Glass",
    "近黑底色 · 三团柔光透过玻璃卡片": "Near black · three soft glows through glass cards",
}

EXT_WALLPAPER_C = r'''
/* ---- Obsidian accent wallpapers: pitch-black base + a few dim colour glows / neon lines ---- */
typedef struct { float x, y, r, a; int cr, cg, cb; } bk_glow_t;
typedef struct { float y0, amp, freq, phase, slope, w, a; int cr, cg, cb; } bk_line_t;

static void render_black_accent(const bk_glow_t *gl, int gn, const bk_line_t *ln, int lnn,
                                int star_n, int sr, int sg, int sb, uint32_t seed)
{
    for (int y = 0; y < GFX_H; y++) {
        float v = 4.0f + (float)y * 5.0f / (float)GFX_H;
        for (int x = 0; x < GFX_W; x++) {
            float r = v, g = v + 1.0f, b = v + 5.0f;
            for (int i = 0; i < gn; i++) {
                float dx = (float)x - gl[i].x, dy = (float)y - gl[i].y;
                float w = expf(-(dx * dx + dy * dy) / (2.0f * gl[i].r * gl[i].r)) * gl[i].a;
                r += (float)gl[i].cr * w; g += (float)gl[i].cg * w; b += (float)gl[i].cb * w;
            }
            for (int i = 0; i < lnn; i++) {
                float cy = ln[i].y0 + ln[i].amp * sinf((float)x * ln[i].freq + ln[i].phase) + (float)x * ln[i].slope;
                float dd = (float)y - cy;
                float core = expf(-dd * dd / (ln[i].w * ln[i].w));
                float halo = expf(-dd * dd / (ln[i].w * ln[i].w * 36.0f)) * 0.35f;
                float w = (core + halo) * ln[i].a;
                r += (float)ln[i].cr * w; g += (float)ln[i].cg * w; b += (float)ln[i].cb * w;
            }
            g_wp_sharp[y * GFX_W + x] = RGB(clamp255((int)r), clamp255((int)g), clamp255((int)b));
        }
    }
    for (int i = 0; i < star_n; i++) {
        uint32_t h1 = hash_u32((uint32_t)i * 41u + seed);
        int tint = (h1 >> 8) % 3 == 0;
        add_star(g_wp_sharp, (float)(h1 % 318), (float)((h1 >> 10) % 476), 0.65f,
                 tint ? sr : 210, tint ? sg : 225, tint ? sb : 255, 60);
    }
}

/* Nothing styles: a faint 8 px dot grid on top of the wallpaper */
static void dot_grid_overlay(int add)
{
    for (int y = 4; y < GFX_H; y += 8)
        for (int x = 4; x < GFX_W; x += 8) {
            uint32_t c = g_wp_sharp[y * GFX_W + x];
            g_wp_sharp[y * GFX_W + x] = RGB(clamp255((int)((c >> 16) & 0xff) + add),
                                            clamp255((int)((c >> 8) & 0xff) + add),
                                            clamp255((int)(c & 0xff) + add));
        }
}

/* "Blend into bezel": UI styles draw on pure black. On by default, kept in /etc/u60-screen-bezel */
static int g_bezel_black = -1;
int gfx_bezel_black_get(void)
{
    if (g_bezel_black < 0) {
        int v = 1;
        FILE *fp = fopen("/etc/u60-screen-bezel", "r");
        if (fp) { if (fscanf(fp, "%d", &v) != 1) v = 1; fclose(fp); }
        g_bezel_black = v ? 1 : 0;
    }
    return g_bezel_black;
}
void gfx_bezel_black_set(int on)
{
    g_bezel_black = on ? 1 : 0;
    FILE *fp = fopen("/etc/u60-screen-bezel", "w");
    if (fp) { fprintf(fp, "%d\n", g_bezel_black); fclose(fp); }
    g_wp_built_theme = -1;   /* rebuild wallpaper + blur */
}

static void render_ext_wallpaper(int k)
{
    switch (k) {
    case 0: {   /* 蓝焰 */
        static const bk_glow_t gl[] = { { 300, 470, 120, 0.22f, 37, 99, 235 }, { 20, 40, 90, 0.10f, 56, 189, 248 } };
        static const bk_line_t ln[] = { { 395, 10, 0.012f, 0.5f, -0.10f, 1.6f, 0.55f, 96, 165, 250 } };
        render_black_accent(gl, 2, ln, 1, 80, 147, 197, 253, 404u);
        break; }
    case 1: {   /* 紫晶 */
        static const bk_glow_t gl[] = { { 10, 60, 120, 0.22f, 139, 92, 246 }, { 310, 440, 80, 0.14f, 217, 70, 239 } };
        render_black_accent(gl, 2, NULL, 0, 90, 196, 181, 253, 505u);
        break; }
    case 2: {   /* 翡翠 */
        static const bk_glow_t gl[] = { { 160, 500, 150, 0.16f, 16, 185, 129 } };
        static const bk_line_t ln[] = { { 420, 18, 0.018f, 1.2f, 0.0f, 2.2f, 0.32f, 52, 211, 153 },
                                        { 440, 14, 0.022f, 2.6f, 0.0f, 1.4f, 0.22f, 45, 212, 191 } };
        render_black_accent(gl, 1, ln, 2, 70, 167, 243, 208, 606u);
        break; }
    case 3: {   /* 琥珀 */
        static const bk_glow_t gl[] = { { 0, 480, 130, 0.26f, 245, 120, 11 }, { 320, 0, 70, 0.08f, 251, 191, 36 } };
        render_black_accent(gl, 2, NULL, 0, 60, 253, 230, 138, 707u);
        break; }
    case 4: {   /* 霓虹 */
        static const bk_line_t ln[] = { { 120, 0, 0.0f, 0.0f, 0.55f, 1.3f, 0.60f, 34, 211, 238 },
                                        { 470, 0, 0.0f, 0.0f, -0.48f, 1.3f, 0.50f, 236, 72, 153 } };
        static const bk_glow_t gl[] = { { 320, 300, 90, 0.08f, 34, 211, 238 }, { 0, 330, 90, 0.08f, 236, 72, 153 } };
        render_black_accent(gl, 2, ln, 2, 50, 165, 243, 252, 808u);
        break; }
    case 5: {  /* 极光 */
        static const bk_line_t ln[] = { { 150, 26, 0.016f, 0.3f, 0.06f, 3.0f, 0.26f, 45, 212, 191 },
                                        { 172, 22, 0.019f, 1.9f, 0.04f, 2.2f, 0.20f, 129, 140, 248 } };
        render_black_accent(NULL, 0, ln, 2, 110, 153, 246, 228, 909u);
        break; }
    case 7: case 8: case 9: case 10: case 11: case 12:
        /* UI styles: pure black blends the panel into the bezel (switch in Display) */
        if (gfx_bezel_black_get() || k == 7 || k == 9 || k == 11) {
            render_black_accent(NULL, 0, NULL, 0, 0, 0, 0, 0, 1111u);
            if (k == 11 && !gfx_bezel_black_get()) dot_grid_overlay(14);
            break;
        }
        if (k == 8) {          /* iOS glass */
            static const bk_glow_t gl[] = { { 70, 120, 100, 0.42f, 58, 123, 255 }, { 270, 250, 95, 0.36f, 180, 76, 255 },
                                            { 90, 420, 100, 0.32f, 255, 122, 61 }, { 250, 430, 80, 0.26f, 24, 195, 168 } };
            render_black_accent(gl, 4, NULL, 0, 0, 0, 0, 0, 1212u);
        } else if (k == 10) {  /* Google glass */
            static const bk_glow_t gl[] = { { 60, 130, 105, 0.40f, 47, 107, 255 }, { 270, 260, 95, 0.34f, 192, 77, 176 },
                                            { 120, 430, 100, 0.30f, 0, 163, 163 } };
            render_black_accent(gl, 3, NULL, 0, 0, 0, 0, 0, 1414u);
        } else {               /* Nothing glass */
            static const bk_glow_t gl[] = { { 80, 120, 100, 0.10f, 255, 255, 255 }, { 260, 300, 100, 0.30f, 215, 25, 33 },
                                            { 120, 420, 100, 0.14f, 160, 160, 160 } };
            render_black_accent(gl, 3, NULL, 0, 0, 0, 0, 0, 1616u);
            dot_grid_overlay(12);
        }
        break;
    default: {  /* 液态玻璃: near-black with three soft glows for the glass cards to refract */
        static const bk_glow_t gl[] = { { 20, 150, 95, 0.62f, 56, 189, 248 },
                                        { 330, 300, 90, 0.50f, 168, 85, 247 },
                                        { 170, 520, 95, 0.40f, 16, 185, 129 } };
        render_black_accent(gl, 3, NULL, 0, 0, 0, 0, 0, 1010u);
        break; }
    }
}

'''

EXT_REMAP_C = r'''
/* Obsidian accent themes: the UI's stock blue palette is re-tinted to the theme accent */
static int       g_remap_n = 0;
static gfx_col_t g_remap_src[10], g_remap_dst[10];

static gfx_col_t col_mix(gfx_col_t a, gfx_col_t b, int t /* 0..255 toward b */)
{
    int r = (((a >> 16) & 0xff) * (255 - t) + ((b >> 16) & 0xff) * t) / 255;
    int g = (((a >> 8) & 0xff) * (255 - t) + ((b >> 8) & 0xff) * t) / 255;
    int bl = ((a & 0xff) * (255 - t) + (b & 0xff) * t) / 255;
    return RGB(r, g, bl);
}

static void theme_remap_setup(int theme_idx)
{
    static int built_for = -2;
    if (built_for == theme_idx) return;
    built_for = theme_idx;
    g_remap_n = 0;
    if (theme_idx < EXT_THEME_BASE || theme_idx >= EXT_THEME_BASE + EXT_THEME_CNT) return;
    const gfx_theme_t *th = &THEMES_EXT[theme_idx - EXT_THEME_BASE];
    gfx_col_t a = th->accent, w = RGB(255, 255, 255), k = RGB(0, 0, 0);
    static const gfx_col_t src[10] = {
        RGB(59, 130, 246), RGB(37, 99, 235), RGB(29, 78, 216), RGB(76, 142, 255), RGB(96, 165, 250),
        RGB(118, 182, 255), RGB(147, 197, 253), RGB(191, 219, 254), RGB(92, 168, 255), RGB(56, 189, 248) };
    gfx_col_t dst[10] = {
        a, col_mix(a, k, 38), col_mix(a, k, 70), col_mix(a, w, 30), col_mix(a, w, 70),
        col_mix(a, w, 96), col_mix(a, w, 128), col_mix(a, w, 178), col_mix(a, w, 80), th->accent2 };
    for (int i = 0; i < 10; i++) { g_remap_src[i] = src[i]; g_remap_dst[i] = dst[i]; }
    g_remap_n = 10;
}

static inline gfx_col_t theme_remap(gfx_col_t c)
{
    if (!g_remap_n || (c & 0xff) < 216) return c;   /* every stock blue has B >= 216 */
    for (int i = 0; i < g_remap_n; i++)
        if (g_remap_src[i] == c) return g_remap_dst[i];
    return c;
}

'''


def patch_obsidian_themes():
    import json
    ns = ROOT / "native-screen"
    gf = ns / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "THEMES_EXT" not in s:
        ext_rows = []
        for i, (nm, sh, card, brd, acc, acc2, _d) in enumerate(EXT_THEMES):
            ca, ba = EXT_ALPHA.get(i, (208, 34))
            ov = EXT_OVR.get(i, {})
            bgt, bgb = ov.get("bg", ((4, 5, 9), (3, 4, 7)))
            tm, ts, tmu = ov.get("txt", ((255, 255, 255), (206, 216, 232), (158, 172, 192)))
            sok, swarn, sbad = ov.get("st", ((52, 211, 153), (245, 184, 65), (248, 113, 113)))
            ext_rows.append(
                f"    {{   /* {64 + i}: {nm} */\n"
                f"        .bg_top = RGB{bgt}, .bg_bot = RGB{bgb},\n"
                f"        .card_bg = RGB{card}, .card_alpha = {ca},\n"
                f"        .card_border = RGB{brd}, .border_alpha = {ba},\n"
                f"        .txt_main = RGB{tm}, .txt_sub = RGB{ts}, .txt_muted = RGB{tmu},\n"
                f"        .accent = RGB{acc}, .accent2 = RGB{acc2},\n"
                f"        .ok = RGB{sok}, .warn = RGB{swarn}, .bad = RGB{sbad},\n"
                f"        .is_light = 0, .name = \"{nm}\", .short_name = \"{sh}\"\n"
                f"    }}")
        s = _sub1(s, '        .is_light = 1, .name = "凝霜 · 浅色", .short_name = "凝霜"\n    }\n};\n',
                  '        .is_light = 1, .name = "凝霜 · 浅色", .short_name = "凝霜"\n    }\n};\n\n'
                  f'#define EXT_THEME_BASE 64\n#define EXT_THEME_CNT  {len(EXT_THEMES)}\n'
                  'static const gfx_theme_t THEMES_EXT[EXT_THEME_CNT] = {\n' + ",\n".join(ext_rows) + "\n};\n"
                  + EXT_REMAP_C,
                  "THEMES[] end")
        s = _sub1(s, "const gfx_theme_t *gfx_get_theme(int idx)\n{\n",
                  "const gfx_theme_t *gfx_get_theme(int idx)\n{\n"
                  "    if (idx >= EXT_THEME_BASE && idx < EXT_THEME_BASE + EXT_THEME_CNT)\n"
                  "        return &THEMES_EXT[idx - EXT_THEME_BASE];\n", "gfx_get_theme")
        s = _sub1(s, "int gfx_theme_count(void)\n{\n    return BUILTIN_THEME_CNT + g_custom_theme_n;\n}\n",
                  "int gfx_theme_count(void)\n{\n    return BUILTIN_THEME_CNT + EXT_THEME_CNT + g_custom_theme_n;\n}\n\n"
                  "/* Theme ids: 0..3 classic, 64.. Obsidian accents + Liquid Glass, 4.. custom (LuCI Theme Studio) */\n"
                  "int gfx_theme_valid(int idx)\n{\n"
                  "    return (idx >= 0 && idx < BUILTIN_THEME_CNT + g_custom_theme_n) ||\n"
                  "           (idx >= EXT_THEME_BASE && idx < EXT_THEME_BASE + EXT_THEME_CNT);\n}\n\n"
                  "/* n-th theme in display order: classic, Obsidian accents, then custom */\n"
                  "int gfx_theme_nth(int n)\n{\n"
                  "    if (n < BUILTIN_THEME_CNT) return n;\n"
                  "    if (n < BUILTIN_THEME_CNT + EXT_THEME_CNT) return EXT_THEME_BASE + n - BUILTIN_THEME_CNT;\n"
                  "    return n - EXT_THEME_CNT;\n}\n\n"
                  "int gfx_theme_pos(int idx)\n{\n"
                  "    if (idx >= EXT_THEME_BASE) return BUILTIN_THEME_CNT + idx - EXT_THEME_BASE;\n"
                  "    if (idx < BUILTIN_THEME_CNT) return idx;\n"
                  "    return idx + EXT_THEME_CNT;\n}\n", "gfx_theme_count")
        s = _sub1(s, "static void ensure_wallpaper(int theme_idx)\n{\n    int n = gfx_theme_count();\n"
                     "    if (theme_idx < 0 || theme_idx >= n) theme_idx = 0;\n",
                  EXT_WALLPAPER_C.lstrip("\n") +
                  "static void ensure_wallpaper(int theme_idx)\n{\n    if (!gfx_theme_valid(theme_idx)) theme_idx = 0;\n",
                  "ensure_wallpaper head")
        s = _sub1(s, "    int blur_r = 10;\n    if (theme_idx >= BUILTIN_THEME_CNT) {",
                  "    int blur_r = 10;\n    if (theme_idx >= EXT_THEME_BASE) {\n"
                  "        render_ext_wallpaper(theme_idx - EXT_THEME_BASE);\n"
                  "    } else if (theme_idx >= BUILTIN_THEME_CNT) {", "ensure_wallpaper branch")
        s = _sub1(s, "    ensure_wallpaper(theme_idx);\n    g->active_theme = g_wp_built_theme;\n",
                  "    ensure_wallpaper(theme_idx);\n    g->active_theme = g_wp_built_theme;\n    theme_remap_setup(g->active_theme);\n",
                  "gfx_draw_wallpaper")
        # every blended pixel goes through these two: re-tint the stock blues
        s = _sub1(s, "static inline void blend_px(gfx_ctx_t *g, int x, int y, gfx_col_t col, int a)\n{\n    if (a <= 0) return;\n",
                  "static inline gfx_col_t theme_remap(gfx_col_t c);\n"
                  "static inline void blend_px(gfx_ctx_t *g, int x, int y, gfx_col_t col, int a)\n{\n    if (a <= 0) return;\n"
                  "    col = theme_remap(col);\n", "blend_px")
        s = _sub1(s, "static inline void blend_glyph_px(gfx_ctx_t *g, int x, int y, gfx_col_t col, int a)\n{\n    if (a <= 0) return;\n",
                  "static inline void blend_glyph_px(gfx_ctx_t *g, int x, int y, gfx_col_t col, int a)\n{\n    if (a <= 0) return;\n"
                  "    col = theme_remap(col);\n", "blend_glyph_px")
        gf.write_text(s, encoding="utf-8")

    gh = ns / "include" / "gfx.h"
    s = gh.read_text(encoding="utf-8")
    if "gfx_theme_valid" not in s:
        s = _sub1(s, "int  gfx_theme_count(void);\n",
                  "int  gfx_theme_count(void);\nint  gfx_theme_valid(int idx);\nint  gfx_theme_nth(int n);\nint  gfx_theme_pos(int idx);\n",
                  "gfx.h theme count")
        gh.write_text(s, encoding="utf-8")

    sc = ns / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "gfx_theme_valid" not in s:
        s, n = re.subn(r"\n(\s+)int tc = gfx_theme_count\(\);\n\s+if \(s->theme_idx < 0 \|\| s->theme_idx >= tc\)\n",
                       r"\n\1if (!gfx_theme_valid(s->theme_idx))\n", s)
        assert n == 2, f"state.c theme bounds checks: {n}"
        sc.write_text(s, encoding="utf-8")

    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "gfx_theme_nth" not in s:
        nb = 4 + len(EXT_THEMES)
        s = _sub1(s, '    if (t_cnt > 4) {\n        snprintf(buf, sizeof(buf), "含 %d 款自制", t_cnt - 4);',
                  f'    if (t_cnt > {nb}) {{\n        snprintf(buf, sizeof(buf), "含 %d 款自制", t_cnt - {nb});', "theme picker custom count")
        s = _sub1(s, "        int on = (s->theme_idx == i);\n        const gfx_theme_t *ti = gfx_get_theme(i);\n",
                  "        int tix = gfx_theme_nth(i);\n        int on = (s->theme_idx == tix);\n        const gfx_theme_t *ti = gfx_get_theme(tix);\n",
                  "theme picker item")
        s = _sub1(s, "        gfx_hit_add(g, bx, by, 136, 28, ACT_THEME_SET, i);\n",
                  "        gfx_hit_add(g, bx, by, 136, 28, ACT_THEME_SET, tix);\n", "theme picker hit")
        s = _sub1(s, "        s->theme_idx = (s->theme_idx + 1) % gfx_theme_count();\n",
                  "        s->theme_idx = gfx_theme_nth((gfx_theme_pos(s->theme_idx) + 1) % gfx_theme_count());\n", "theme cycle")
        s = _sub1(s, "    if (dump_theme >= 0 && dump_theme < gfx_theme_count())\n",
                  "    if (gfx_theme_valid(dump_theme))\n", "dump theme")
        um.write_text(s, encoding="utf-8")

    # u60-ctl: deleting a custom theme must not shift the 64+ theme ids
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")
    if "sc.theme < 64" not in s:
        s = _sub1(s, "} else if (sc.theme > 4 + del_idx) {", "} else if (sc.theme > 4 + del_idx && sc.theme < 64) {",
                  "theme-delete shift")
        ctl.write_text(s, encoding="utf-8")

    # LuCI Theme Studio gallery
    sj = OVERLAY / "www" / "luci-static" / "resources" / "view" / "u60" / "screen.js"
    s = sj.read_text(encoding="utf-8")
    if "idx: 64" not in s:
        hx = lambda c: "#%02x%02x%02x" % c
        objs = []
        for i, (nm, sh, card, brd, acc, acc2, desc) in enumerate(EXT_THEMES):
            ca, ba = EXT_ALPHA.get(i, (208, 34))
            objs.append(
                "\t{\n"
                f"\t\tbuiltin: true, idx: {64 + i},\n"
                f"\t\tname: '{nm}', short_name: '{sh}',\n"
                f"\t\tdesc: '{desc}',\n"
                "\t\tis_light: false, wp_style: 'gradient',\n"
                f"\t\tbg_top: '#040509', bg_bot: '#030407',\n"
                f"\t\twp_col1: '#040509', wp_col2: '{hx(tuple(v // 4 for v in acc))}',\n"
                f"\t\tcard_bg: '{hx(card)}', card_alpha: {ca},\n"
                f"\t\tcard_border: '{hx(brd)}', border_alpha: {ba},\n"
                "\t\ttxt_main: '#ffffff', txt_sub: '#ced8e8', txt_muted: '#9eacc0',\n"
                f"\t\taccent: '{hx(acc)}', accent2: '{hx(acc2)}',\n"
                "\t\tok: '#34d399', warn: '#f5b841', bad: '#f87171',\n"
                "\t\tblur_radius: 10, star_pct: 40, wp_dim: 0\n"
                "\t}")
        s = _sub1(s, "\t\tok: '#10b981', warn: '#d97706', bad: '#dc2626',\n\t\tblur_radius: 10, star_pct: 0, wp_dim: 0\n\t}\n];\n",
                  "\t\tok: '#10b981', warn: '#d97706', bad: '#dc2626',\n\t\tblur_radius: 10, star_pct: 0, wp_dim: 0\n\t},\n"
                  + ",\n".join(objs) + "\n];\n", "screen.js BUILTIN_THEMES end")
        sj.write_text(s, encoding="utf-8")

    # /u60/ mobile console theme selector
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    if "[64, '" not in s:
        s = _sub1(s, "      [3, '凝霜 · 浅色']\n    ];",
                  "      [3, '凝霜 · 浅色'],\n" + ",\n".join(f"      [{64 + i}, '{t[0]}']" for i, t in enumerate(EXT_THEMES)) + "\n    ];",
                  "mobile theme list")
        s = _sub1(s, "    if (sel >= 4 && !allThemes.some(([v]) => v === sel)) {",
                  "    if (sel >= 4 && sel < 64 && !allThemes.some(([v]) => v === sel)) {", "mobile theme fallback")
        aj.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        for src in [ns / "src" / "ui_main.c", ns / "src" / "state.c"] + ([ns / "src" / "gfx.c"] if inc_ft else []):
            subprocess.run(["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                            f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], str(src)], check=True)
    print(f"[OK] {len(EXT_THEMES)} Obsidian accent LCD themes (ids 64..{63 + len(EXT_THEMES)}) with theme-tinted controls")


# ---------------------------------------------------------------------------
# 12. Lock screen styles: rings (stock) / capsules / info cards / live speed / minimal.
#     Picked on the LCD (Display page) or in /u60/; stored as cstyle= in screen.conf.
# ---------------------------------------------------------------------------
COVER_STYLE_EN = {
    "锁屏样式": "Lock Screen Style", "圆环": "Rings", "胶囊": "Capsules", "信息卡": "Cards",
    "网速": "Speed", "极简": "Minimal", "蜂窝网络": "Cellular", "实时网速": "Live Speed",
    "机身锁屏样式": "Lock screen style",
    "本月流量": "This Month", "今日": "Today",
}

COVER_WIDGETS_C = r'''
static void cover_capsule(gfx_ctx_t *g, int y, int pct, gfx_col_t col, const char *lbl, const char *val,
                          const gfx_theme_t *th)
{
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    gfx_glass_card(g, 18, y, 284, 30, 15, 0);
    int fw = (280 * pct + 50) / 100;
    if (fw < 30) fw = 30;
    gfx_round_rect(g, 20, y + 2, fw, 26, 13, col, th->is_light ? 120 : 95, col, 160);
    gfx_round_rect(g, 30, y + 4, fw > 40 ? fw - 20 : 20, 3, 2, RGB(255, 255, 255), th->is_light ? 120 : 70, 0, 0);
    int vw = gfx_text_width(FONT_NUM, 15, val);
    fit_text_vc(g, FONT_UI, 13, 11, 34, y + 15, 288 - vw - 12 - 34, lbl, th->txt_main, 255, ALIGN_LEFT);
    gfx_text_vcenter(g, FONT_NUM, 15, 288, y + 15, val, th->txt_main, 255, ALIGN_RIGHT);
}

/* Lock-screen widgets other than the stock three rings (cover_style 1..4) */
static void draw_cover_widgets(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th, const char *rat_s)
{
    char buf[128], tv[16], tu[8], band[96];
    int cpu_pct = s->cpu_pct < 0 ? 0 : (s->cpu_pct > 100 ? 100 : s->cpu_pct);
    int bw_pct = calc_carrier_bw_pct(s);
    int traf_pct = traffic_used_pct(s);
    if (traf_pct < 0) traf_pct = 0;
    if (traf_pct > 100) traf_pct = 100;
    int traf_warn = is_traffic_warn(s);
    fmt_bytes_parts(s->month_bytes, tv, sizeof(tv), tu, sizeof(tu));
    fmt_cover_band_label(s, 0, band, sizeof(band));

    if (s->cover_style == 1) {                 /* liquid capsules */
        snprintf(buf, sizeof(buf), "%d%%", cpu_pct);
        cover_capsule(g, 178, cpu_pct, RGB(139, 92, 246), "CPU", buf, th);
        snprintf(buf, sizeof(buf), "%d MHz", s->bw_mhz > 0 ? s->bw_mhz : 0);
        char l2[128];
        snprintf(l2, sizeof(l2), "%s · %s", rat_s, band);
        cover_capsule(g, 214, bw_pct, RGB(20, 184, 166), l2, buf, th);
        snprintf(buf, sizeof(buf), "%s %s", tv, tu);
        cover_capsule(g, 250, traf_pct, traf_warn ? th->bad : RGB(59, 130, 246), "本月流量", buf, th);
    } else if (s->cover_style == 2) {          /* two info cards */
        gfx_glass_card(g, 12, 176, 144, 102, 20, 0);
        fit_text_vc(g, FONT_UI, 11, 10, 26, 194, 118, "蜂窝网络", th->txt_muted, 240, ALIGN_LEFT);
        gfx_text_base(g, FONT_NUM, 34, 25, 238, rat_s, th->txt_main, 255, ALIGN_LEFT);
        gfx_status_signal(g, 112, 226, s->bars, th->ok);
        fit_text_vc(g, FONT_UI, 11, 10, 26, 252, 118, band, th->txt_sub, 240, ALIGN_LEFT);
        if (s->rsrp < 0) snprintf(buf, sizeof(buf), "SINR %.1f · %d dBm", s->sinr, s->rsrp);
        else snprintf(buf, sizeof(buf), "SINR -- · -- dBm");
        fit_text_vc(g, FONT_NUM, 11, 9, 26, 268, 118, buf, th->txt_muted, 235, ALIGN_LEFT);

        gfx_glass_card(g, 164, 176, 144, 102, 20, 0);
        fit_text_vc(g, FONT_UI, 11, 10, 178, 194, 118, "本月流量", th->txt_muted, 240, ALIGN_LEFT);
        int vw = gfx_text_base(g, FONT_NUM, 34, 177, 238, tv, traf_warn ? th->bad : th->txt_main, 255, ALIGN_LEFT);
        gfx_text_base(g, FONT_UI, 12, 181 + vw, 238, tu, th->txt_sub, 240, ALIGN_LEFT);
        gfx_bar(g, 178, 248, 116, 5, traf_pct < 4 ? 4 : traf_pct, traf_warn ? th->bad : th->accent2,
                th->is_light ? RGB(15, 23, 42) : RGB(255, 255, 255), 30);
        fmt_bytes_parts(s->today_bytes, tv, sizeof(tv), tu, sizeof(tu));
        char tl[32];
        snprintf(tl, sizeof(tl), "%s", gfx_tr("今日", buf, sizeof(buf)));
        snprintf(buf, sizeof(buf), "%s %s %s", tl, tv, tu);
        fit_text_vc(g, FONT_UI, 11, 10, 178, 268, 118, buf, th->txt_muted, 235, ALIGN_LEFT);
    } else if (s->cover_style == 3) {          /* live speed + sparkline */
        gfx_glass_card(g, 12, 176, 296, 102, 20, 0);
        char sv[16], su[12];
        int vmax = 1000;
        for (int i = 0; i < HIST_LEN; i++) if (s->rx_hist[i] > vmax) vmax = s->rx_hist[i];
        gfx_sparkline(g, 150, 190, 144, 74, s->rx_hist, HIST_LEN, vmax + vmax / 5, th->accent2, 70, 1);
        fit_text_vc(g, FONT_UI, 11, 10, 26, 194, 118, "实时网速", th->txt_muted, 240, ALIGN_LEFT);
        fmt_speed_parts(s->rx_bps, s->unit_mb_s, sv, sizeof(sv), su, sizeof(su));
        gfx_text_base(g, FONT_UI, 13, 26, 236, "↓", th->accent2, 255, ALIGN_LEFT);
        gfx_val_unit(g, 40, 238, sv, 30, th->txt_main, 3, su, 11, th->txt_sub, ALIGN_LEFT);
        fmt_speed_parts(s->tx_bps, s->unit_mb_s, sv, sizeof(sv), su, sizeof(su));
        gfx_text_base(g, FONT_UI, 12, 26, 266, "↑", th->warn, 255, ALIGN_LEFT);
        gfx_val_unit(g, 40, 267, sv, 18, th->txt_sub, 3, su, 10, th->txt_muted, ALIGN_LEFT);
    } else {                                   /* minimal: one info pill */
        char seg[48];
        snprintf(seg, sizeof(seg), "%s", gfx_tr(band, buf, sizeof(buf)));
        snprintf(buf, sizeof(buf), "%s · %s  ·  %s %s  ·  CPU %d%%", rat_s, seg, tv, tu, cpu_pct);
        int w = gfx_text_width(FONT_UI, 12, buf) + 32;
        if (w > 296) w = 296;
        gfx_glass_card(g, 160 - w / 2, 212, w, 30, 15, 0);
        fit_text_vc(g, FONT_UI, 12, 11, 160, 227, w - 20, buf, th->txt_sub, 255, ALIGN_CENTER);
    }
}

static void draw_cover_screen(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)'''


def patch_cover_styles():
    ns = ROOT / "native-screen"
    sh_ = ns / "include" / "state.h"
    s = sh_.read_text(encoding="utf-8")
    if "cover_style" not in s:
        s = _sub1(s, "    int  cover_enabled;\n", "    int  cover_enabled;\n    int  cover_style;   /* 0 rings, 1 capsules, 2 cards, 3 speed, 4 minimal */\n",
                  "state.h cover_enabled")
        sh_.write_text(s, encoding="utf-8")
    sc = ns / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "cstyle=" not in s:
        s = _sub1(s, '            else if (sscanf(line, "cover=%d", &v) == 1) s->cover_enabled = (v != 0);\n',
                  '            else if (sscanf(line, "cover=%d", &v) == 1) s->cover_enabled = (v != 0);\n'
                  '            else if (sscanf(line, "cstyle=%d", &v) == 1) s->cover_style = (v >= 0 && v <= 4) ? v : 0;\n',
                  "load_prefs cstyle")
        s = _sub1(s, '            "brightness=%d\\ntimeout=%d\\nlock=%d\\ndt2w=%d\\ntheme=%d\\ncover=%d\\nunit=%d\\nbatpct=%d\\npin=%s\\n",\n'
                     '            s->brightness, s->timeout_sec, s->lock_enabled ? 1 : 0, s->dt2w ? 1 : 0,\n'
                     '            s->theme_idx, s->cover_enabled ? 1 : 0, s->unit_mb_s ? 1 : 0,\n'
                     '            s->show_bat_pct ? 1 : 0, s->pin_code);',
                  '            "brightness=%d\\ntimeout=%d\\nlock=%d\\ndt2w=%d\\ntheme=%d\\ncover=%d\\nunit=%d\\nbatpct=%d\\npin=%s\\ncstyle=%d\\n",\n'
                  '            s->brightness, s->timeout_sec, s->lock_enabled ? 1 : 0, s->dt2w ? 1 : 0,\n'
                  '            s->theme_idx, s->cover_enabled ? 1 : 0, s->unit_mb_s ? 1 : 0,\n'
                  '            s->show_bat_pct ? 1 : 0, s->pin_code, s->cover_style);',
                  "save_prefs cstyle")
        sc.write_text(s, encoding="utf-8")

    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "draw_cover_widgets" not in s:
        s = _sub1(s, "static void draw_cover_screen(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)",
                  COVER_WIDGETS_C.lstrip("\n"), "draw_cover_screen")
        s = _sub1(s, "    if (278 + base_oy > 0) {\n        int cpu_pct = s->cpu_pct;",
                  "    if (278 + base_oy > 0 && s->cover_style > 0) {\n        draw_cover_widgets(g, s, th, rat_s);\n"
                  "    } else if (278 + base_oy > 0) {\n        int cpu_pct = s->cpu_pct;", "cover rings block")
        s = _sub1(s, "    ACT_THEME_CYCLE,\n", "    ACT_THEME_CYCLE,\n    ACT_COVER_STYLE_SET,\n", "ACT enum cover style")
        s = _sub1(s, "    case ACT_THEME_SET:\n        s->theme_idx = param;\n        state_save_prefs(s);\n        break;\n",
                  "    case ACT_THEME_SET:\n        s->theme_idx = param;\n        state_save_prefs(s);\n        break;\n"
                  "    case ACT_COVER_STYLE_SET:\n        if (param >= 0 && param <= 4) { s->cover_style = param; state_save_prefs(s); }\n        break;\n",
                  "ACT_THEME_SET handler")
        s = _sub1(s, "    y += t_card_h + 8;\n\n    /* 5. Independent Screen Language Card",
                  "    y += t_card_h + 8;\n\n"
                  "    /* 4b. Lock screen style */\n"
                  "    gfx_glass_card(g, 10, y, 300, 116, 16, 0);\n"
                  "    gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22, \"锁屏样式\", th->txt_main, 255, ALIGN_LEFT);\n"
                  "    static const char *cs_lbls[5] = { \"圆环\", \"胶囊\", \"信息卡\", \"网速\", \"极简\" };\n"
                  "    for (int ci = 0; ci < 5; ci++) {\n"
                  "        int cx = 20 + (ci % 3) * 96, cy = y + 40 + (ci / 3) * 34;\n"
                  "        int con = (s->cover_style == ci);\n"
                  "        gfx_round_rect(g, cx, cy, 88, 28, 10, con ? th->accent : RGB(255, 255, 255), con ? 230 : 22,\n"
                  "                       RGB(255, 255, 255), con ? 55 : 28);\n"
                  "        fit_text_vc(g, FONT_UI, 12, 10, cx + 44, cy + 14, 80, cs_lbls[ci],\n"
                  "                    con ? RGB(255, 255, 255) : th->txt_sub, 255, ALIGN_CENTER);\n"
                  "        gfx_hit_add(g, cx, cy, 88, 28, ACT_COVER_STYLE_SET, ci);\n"
                  "    }\n"
                  "    y += 124;\n\n"
                  "    /* 5. Independent Screen Language Card",
                  "display page lock style card")
        um.write_text(s, encoding="utf-8")

    # u60-ctl keeps cstyle= when the web UIs rewrite screen.conf; also let 64..69 themes through screen-set
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")
    if "cstyle=" not in s:
        s = _sub1(s, "\tif (th < 0) th = 0; if (th > 15) th = 0;\n",
                  f"\tif (th < 0) th = 0; if (th > 15 && (th < 64 || th > {63 + len(EXT_THEMES)})) th = 0;\n"
                  "\tlet cs = (p.cover_style != null) ? int(p.cover_style, 10) : ((m = match(cur, /cstyle=(\\d+)/)) ? int(m[1], 10) : 0);\n"
                  "\tif (cs < 0 || cs > 4) cs = 0;\n", "screen-set theme bound")
        s = _sub1(s, "\tlet conf_txt = `brightness=${br}\\ntimeout=${to}\\nlock=${lk}\\ndt2w=${dt}\\ntheme=${th}\\ncover=${cv}\\nunit=${un}\\nbatpct=${bp}\\npin=${pin}\\n`;",
                  "\tlet conf_txt = `brightness=${br}\\ntimeout=${to}\\nlock=${lk}\\ndt2w=${dt}\\ntheme=${th}\\ncover=${cv}\\nunit=${un}\\nbatpct=${bp}\\npin=${pin}\\ncstyle=${cs}\\n`;",
                  "screen-set conf_txt")
        s = _sub1(s, "\tif (p.theme != null)\n\t\tsystem('killall -USR1 u60-screen-ui >/dev/null 2>&1 || true');",
                  "\tif (p.theme != null || p.cover_style != null)\n\t\tsystem('killall -USR1 u60-screen-ui >/dev/null 2>&1 || true');",
                  "screen-set redraw")
        s = _sub1(s, "\t\tshow_bat_pct: !!bp,\n\t\tpin\n\t}));", "\t\tshow_bat_pct: !!bp,\n\t\tpin,\n\t\tcover_style: cs\n\t}));",
                  "screen-set result")
        s = _sub1(s, "\t\t\tpin: (m = match(cur, /pin=(\\d{4})/)) ? m[1] : '0000'\n\t\t};",
                  "\t\t\tpin: (m = match(cur, /pin=(\\d{4})/)) ? m[1] : '0000',\n"
                  "\t\t\tcover_style: (m = match(cur, /cstyle=(\\d+)/)) ? int(m[1], 10) : 0\n\t\t};", "load_sconf")
        s = _sub1(s, "batpct=${sc.show_bat_pct}\\npin=${sc.pin}\\n`;",
                  "batpct=${sc.show_bat_pct}\\npin=${sc.pin}\\ncstyle=${sc.cover_style}\\n`;", "save_sconf")
        ctl.write_text(s, encoding="utf-8")

    md = OVERLAY / "usr" / "sbin" / "u60-modemd"
    s = md.read_text(encoding="utf-8")
    if "scr_cs" not in s:
        s = _sub1(s, "\tlet scr_pin = (m = match(sconf, /pin=(\\d{4})/)) ? m[1] : '0000';\n",
                  "\tlet scr_pin = (m = match(sconf, /pin=(\\d{4})/)) ? m[1] : '0000';\n"
                  "\tlet scr_cs = (m = match(sconf, /cstyle=(\\d+)/)) ? int(m[1]) : 0;\n", "modemd screen conf")
        s = _sub1(s, "\t\t\t\tshow_bat_pct: scr_bp,\n\t\t\t\tpin: scr_pin\n",
                  "\t\t\t\tshow_bat_pct: scr_bp,\n\t\t\t\tpin: scr_pin,\n\t\t\t\tcover_style: scr_cs\n", "modemd screen object")
        md.write_text(s, encoding="utf-8")

    # /u60/: selector next to the theme
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    if "sc-cstyle" not in s:
        s = _sub1(s, "            ${buildThemeOptionsHtml(curTheme)}\n          </select>\n        </div>\n",
                  "            ${buildThemeOptionsHtml(curTheme)}\n          </select>\n        </div>\n"
                  "        <div class=\"row-between\" style=\"margin-bottom:12px;\">\n"
                  "          <span>机身锁屏样式</span>\n"
                  "          <select id=\"sc-cstyle\" class=\"ios-select\" style=\"width:168px;padding:6px 10px;\">\n"
                  "            ${[['0', '圆环'], ['1', '胶囊'], ['2', '信息卡'], ['3', '网速'], ['4', '极简']].map(([v, l]) =>\n"
                  "              `<option value=\"${v}\" ${String(scr.cover_style || 0) === v ? 'selected' : ''}>${l}</option>`).join('')}\n"
                  "          </select>\n"
                  "        </div>\n", "mobile theme row")
        s = _sub1(s, "        theme: Number(document.getElementById('sc-theme').value),\n",
                  "        theme: Number(document.getElementById('sc-theme').value),\n"
                  "        cover_style: Number((document.getElementById('sc-cstyle') || {}).value || 0),\n", "mobile save payload")
        aj.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        for src in [ns / "src" / "ui_main.c", ns / "src" / "state.c"]:
            subprocess.run(["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                            f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], str(src)], check=True)
    print("[OK] Lock screen styles: rings / capsules / cards / speed / minimal")


def patch_euicc_hero():
    """13. LuCI eSIM page: the header card fell back to a white background on themes
    without --surface-color, leaving light text on white (unreadable in dark mode)."""
    ej = OVERLAY / "www" / "luci-static" / "resources" / "view" / "u60" / "euicc.js"
    if not ej.exists():
        return
    s = ej.read_text(encoding="utf-8")
    for old in (
        "background-color:var(--eu-hero-bg); background-image:linear-gradient(135deg, rgba(37,99,235,0.10), rgba(16,185,129,0.07));",
        "background-color:var(--surface-color, #ffffff); background-image:linear-gradient(135deg, rgba(37,99,235,0.10), rgba(16,185,129,0.07));",
    ):
        if old in s:
            s = _sub1(s, old,
                      "background-color:rgba(148,163,184,0.06); background-image:linear-gradient(135deg, rgba(37,99,235,0.14), rgba(16,185,129,0.08));",
                      "eSIM hero background")
            ej.write_text(s, encoding="utf-8")
            break
    print("[OK] eSIM page header card readable on dark themes")


# ---------------------------------------------------------------------------
# 14. Online update (OTA): version stamp, u60-ctl ota-check / ota-status / ota-start,
#     a detached download -> verify -> install worker, a daily check that only notifies,
#     and three front ends (LCD Settings > System Update, LuCI System > Online Update, /u60/).
#     Release side: custom-u60/ota/make_manifest.py writes version.json in CI.
# ---------------------------------------------------------------------------
OTA_DIR = ROOT / "custom-u60" / "ota"

OTA_STATE_H = r'''
    /* online update (custom-u60 OTA) */
    int       ota_cur;              /* running build number, 0 = unknown */
    char      ota_cur_date[16];
    int       ota_latest;           /* newest release seen by the last check */
    char      ota_latest_date[16];
    char      ota_size_mb[12];
    int       ota_has_update;
    int       ota_check_ok;
    int       ota_checking;
    long      ota_checked_at;
    int       ota_notes_n;
    char      ota_notes[6][144];
    char      ota_stage[12];        /* idle starting download verify install reboot error */
    int       ota_pct;
    int       ota_job_build;
    long      ota_job_ts;
    char      ota_err[24];
    char      ota_detail[96];
'''

OTA_STATE_POLL = r'''    /* online update: running build (once), last check result and the worker's progress */
    {
        static int ob_loaded = 0;
        if (!ob_loaded) {
            char bb[512] = "";
            const char *p;
            ob_loaded = 1;
            read_file_buf("/etc/u60-build", bb, sizeof(bb));
            p = strstr(bb, "BUILD=");
            s->ota_cur = p ? atoi(p + 6) : 0;
            p = strstr(bb, "DATE=");
            if (p) sscanf(p + 5, "%15s", s->ota_cur_date);
            changed = 1;
        }
        static time_t oc_sec = -1, oj_sec = -1;
        static long oc_nsec = -1, oj_nsec = -1;
        struct stat ost;
        time_t sec = 0; long nsec = 0;
        if (stat("/tmp/u60-ota.json", &ost) == 0) { sec = ost.st_mtim.tv_sec; nsec = ost.st_mtim.tv_nsec; }
        if (sec != oc_sec || nsec != oc_nsec) {
            char ob[4096] = "", tmp[16] = "";
            oc_sec = sec; oc_nsec = nsec;
            if (sec) read_file_buf("/tmp/u60-ota.json", ob, sizeof(ob));
            s->ota_latest = ob[0] ? (int)json_get_int(ob, "latest", 0) : 0;
            s->ota_checked_at = ob[0] ? json_get_int(ob, "checked_at", 0) : 0;
            s->ota_check_ok = !(ob[0] && json_get(ob, "ok", tmp, sizeof(tmp)) && !strcmp(tmp, "false"));
            s->ota_latest_date[0] = s->ota_size_mb[0] = 0;
            s->ota_notes_n = 0;
            if (ob[0]) {
                json_get(ob, "latest_date", s->ota_latest_date, sizeof(s->ota_latest_date));
                json_get(ob, "size_mb", s->ota_size_mb, sizeof(s->ota_size_mb));
                for (int i = 0; i < 6; i++) {
                    char k[8];
                    snprintf(k, sizeof(k), "n%d", i);
                    if (json_get(ob, k, s->ota_notes[s->ota_notes_n], sizeof(s->ota_notes[0])) && s->ota_notes[s->ota_notes_n][0])
                        s->ota_notes_n++;
                }
            }
            changed = 1;
        }
        sec = 0; nsec = 0;
        if (stat("/tmp/u60-ota-job.json", &ost) == 0) { sec = ost.st_mtim.tv_sec; nsec = ost.st_mtim.tv_nsec; }
        if (sec != oj_sec || nsec != oj_nsec) {
            char jb[1024] = "";
            oj_sec = sec; oj_nsec = nsec;
            if (sec) read_file_buf("/tmp/u60-ota-job.json", jb, sizeof(jb));
            snprintf(s->ota_stage, sizeof(s->ota_stage), "idle");
            s->ota_err[0] = s->ota_detail[0] = 0;
            s->ota_pct = 0; s->ota_job_build = 0; s->ota_job_ts = 0;
            if (jb[0]) {
                json_get(jb, "stage", s->ota_stage, sizeof(s->ota_stage));
                json_get(jb, "error", s->ota_err, sizeof(s->ota_err));
                json_get(jb, "detail", s->ota_detail, sizeof(s->ota_detail));
                s->ota_pct = (int)json_get_int(jb, "pct", 0);
                s->ota_job_build = (int)json_get_int(jb, "build", 0);
                s->ota_job_ts = json_get_int(jb, "ts", 0);
            }
            changed = 1;
        }
        {
            int ck = (stat("/tmp/u60-ota-checking", &ost) == 0) && (time(NULL) - ost.st_mtim.tv_sec < 120);
            if (ck != s->ota_checking) { s->ota_checking = ck; changed = 1; }
        }
        s->ota_has_update = s->ota_latest > s->ota_cur;
    }

'''

OTA_STATE_ACTS = r'''void state_act_ota_check(u60_state_t *s)
{
    if (!s || s->ota_checking) return;
    s->ota_checking = 1;
    run_bg("/usr/bin/u60-ctl ota-check >/dev/null 2>&1");
}

void state_act_ota_start(u60_state_t *s)
{
    if (!s) return;
    snprintf(s->ota_stage, sizeof(s->ota_stage), "starting");
    s->ota_pct = 0;
    s->ota_err[0] = 0;
    s->ota_job_ts = (long)time(NULL);
    run_bg("/usr/bin/u60-ctl ota-start >/dev/null 2>&1");
}

'''

OTA_UI_HELPERS = r'''/* ---- online update ---------------------------------------------------- */
static int ota_job_running(const u60_state_t *s)
{
    long age = (long)time(NULL) - s->ota_job_ts;
    if (!strcmp(s->ota_stage, "starting")) return age < 60;
    if (!strcmp(s->ota_stage, "download") || !strcmp(s->ota_stage, "verify")) return age < 180;
    if (!strcmp(s->ota_stage, "install")) return age < 1200;
    return !strcmp(s->ota_stage, "reboot");
}

static int ota_job_failed(const u60_state_t *s)
{
    return !strcmp(s->ota_stage, "error") ||
           (strcmp(s->ota_stage, "idle") && strcmp(s->ota_stage, "reboot") && !ota_job_running(s));
}

static const char *ota_err_text(const char *code)
{
    if (!strcmp(code, "download_failed")) return "下载失败，请检查网络后重试";
    if (!strcmp(code, "sha_mismatch"))    return "文件校验失败，请重试";
    if (!strcmp(code, "no_space"))        return "存储空间不足";
    if (!strcmp(code, "install_failed"))  return "安装失败，系统未改动";
    if (!strcmp(code, "low_battery"))     return "电量低于 30%，请先接通电源";
    return "升级进程意外中断，请重试";
}

static int draw_sub_update(gfx_ctx_t *g, const u60_state_t *s, const ui_nav_t *nv,
                           uint32_t now_ms, const gfx_theme_t *th)
{
    char buf[160];
    int busy = ota_job_running(s);
    int failed = ota_job_failed(s);
    int y = 70;

    /* version card */
    gfx_glass_card(g, 10, y, 300, 112, 16, s->ota_has_update);
    gfx_icon_badge(g, 20, y + 12, 30, RGB(37, 99, 235), ICON_UPDATE);
    if (s->ota_cur > 0) snprintf(buf, sizeof(buf), "build-%d", s->ota_cur);
    else snprintf(buf, sizeof(buf), "%s", "未知版本");
    gfx_lang_raw(s->ota_cur > 0);
    gfx_text_vcenter(g, FONT_UI, 17, 60, y + 20, buf, th->txt_main, 255, ALIGN_LEFT);
    gfx_lang_raw(0);
    {
        const char *tag; gfx_col_t tc;
        if (busy)                                   { tag = "升级中";   tc = th->warn; }
        else if (s->ota_checking)                   { tag = "检查中";   tc = th->warn; }
        else if (s->ota_has_update)                 { tag = "有新版本"; tc = th->accent2; }
        else if (s->ota_checked_at && !s->ota_check_ok) { tag = "检查失败"; tc = th->bad; }
        else if (s->ota_checked_at)                 { tag = "已是最新"; tc = th->ok; }
        else                                        { tag = "未检查";   tc = th->txt_muted; }
        fit_text_vc(g, FONT_UI, 12, 10, 298, y + 20, 92, tag, tc, 250, ALIGN_RIGHT);
    }
    {
        char up[48], tr_up[64];
        snprintf(up, sizeof(up), "已运行 %ldh %ldm", s->uptime_sec / 3600, (s->uptime_sec % 3600) / 60);
        snprintf(buf, sizeof(buf), "%s · %s", s->ota_cur_date[0] ? s->ota_cur_date : "—", gfx_tr_auto(up, tr_up, sizeof(tr_up)));
        gfx_lang_raw(1);
        fit_text_vc(g, FONT_UI, 12, 10, 60, y + 41, 238, buf, th->txt_muted, 240, ALIGN_LEFT);
        gfx_lang_raw(0);
    }
    gfx_fill_rect(g, 22, y + 58, 276, 1, th->txt_muted, 40);
    if (s->ota_checking) {
        fit_text_vc(g, FONT_UI, 12, 10, 22, y + 76, 276, "正在检查最新版本…", th->txt_sub, 245, ALIGN_LEFT);
    } else if (s->ota_has_update) {
        char lbl[48], tr_lbl[96];
        snprintf(lbl, sizeof(lbl), "%s", "发现新版本");
        snprintf(buf, sizeof(buf), "%s build-%d · %s · %s MB", gfx_tr_auto(lbl, tr_lbl, sizeof(tr_lbl)),
                 s->ota_latest, s->ota_latest_date[0] ? s->ota_latest_date : "—", s->ota_size_mb[0] ? s->ota_size_mb : "?");
        gfx_lang_raw(1);
        fit_text_vc(g, FONT_UI, 12, 10, 22, y + 76, 276, buf, th->accent2, 250, ALIGN_LEFT);
        gfx_lang_raw(0);
    } else if (s->ota_checked_at && !s->ota_check_ok) {
        fit_text_vc(g, FONT_UI, 12, 10, 22, y + 76, 276, "无法连接 GitHub，请检查网络后重试", th->bad, 245, ALIGN_LEFT);
    } else if (s->ota_checked_at) {
        long d = (long)time(NULL) - s->ota_checked_at;
        char ago[64], tr_a[64], tr_l[96];
        /* number and unit are translated apart so "25 分钟" never hits a "5 分钟" phrase */
        if (d < 60) snprintf(ago, sizeof(ago), "%s", gfx_tr_auto("刚刚检查", tr_a, sizeof(tr_a)));
        else if (d < 3600) snprintf(ago, sizeof(ago), "%ld%s", d / 60, gfx_tr_auto(" 分钟前检查", tr_a, sizeof(tr_a)));
        else if (d < 86400) snprintf(ago, sizeof(ago), "%ld%s", d / 3600, gfx_tr_auto(" 小时前检查", tr_a, sizeof(tr_a)));
        else snprintf(ago, sizeof(ago), "%ld%s", d / 86400, gfx_tr_auto(" 天前检查", tr_a, sizeof(tr_a)));
        snprintf(buf, sizeof(buf), "%s · %s", gfx_tr_auto("已是最新版本", tr_l, sizeof(tr_l)), ago);
        gfx_lang_raw(1);
        fit_text_vc(g, FONT_UI, 12, 10, 22, y + 76, 276, buf, th->ok, 245, ALIGN_LEFT);
        gfx_lang_raw(0);
    } else {
        fit_text_vc(g, FONT_UI, 12, 10, 22, y + 76, 276, "尚未检查更新", th->txt_sub, 245, ALIGN_LEFT);
    }
    fit_text_vc(g, FONT_UI, 11, 10, 22, y + 96, 276, "每天自动检查一次，有新版本时推送通知", th->txt_muted, 225, ALIGN_LEFT);
    y += 118;

    /* release notes (commit subjects, shown as written) */
    if (s->ota_has_update && s->ota_notes_n > 0) {
        int h = 36 + s->ota_notes_n * 20;
        gfx_glass_card(g, 10, y, 300, h, 16, 0);
        gfx_text_vcenter(g, FONT_UI, 13, 22, y + 18, "更新内容", th->txt_main, 255, ALIGN_LEFT);
        gfx_lang_raw(1);
        for (int i = 0; i < s->ota_notes_n; i++) {
            gfx_disc(g, 25.5f, (float)(y + 39 + i * 20), 1.8f, th->accent2, 230);
            fit_text_vc(g, FONT_UI, 11, 10, 32, y + 39 + i * 20, 266, s->ota_notes[i], th->txt_sub, 240, ALIGN_LEFT);
        }
        gfx_lang_raw(0);
        y += h + 6;
    }

    /* progress / result */
    if (busy || failed) {
        char lbl[96], tr_l[160];
        int pct = 100;
        gfx_col_t col = th->accent2;
        if (!strcmp(s->ota_stage, "download")) {
            pct = s->ota_pct < 0 ? 0 : (s->ota_pct > 100 ? 100 : s->ota_pct);
            snprintf(lbl, sizeof(lbl), "%s", "正在下载");
            snprintf(buf, sizeof(buf), "%s %d%%", gfx_tr_auto(lbl, tr_l, sizeof(tr_l)), pct);
        } else if (!strcmp(s->ota_stage, "starting")) { pct = 0; snprintf(buf, sizeof(buf), "%s", gfx_tr_auto("正在准备…", tr_l, sizeof(tr_l))); }
        else if (!strcmp(s->ota_stage, "verify"))  snprintf(buf, sizeof(buf), "%s", gfx_tr_auto("正在校验文件", tr_l, sizeof(tr_l)));
        else if (!strcmp(s->ota_stage, "install")) snprintf(buf, sizeof(buf), "%s", gfx_tr_auto("正在安装，请勿断电", tr_l, sizeof(tr_l)));
        else if (!strcmp(s->ota_stage, "reboot"))  snprintf(buf, sizeof(buf), "%s", gfx_tr_auto("安装完成，正在重启", tr_l, sizeof(tr_l)));
        else { col = th->bad; snprintf(buf, sizeof(buf), "%s", gfx_tr_auto(ota_err_text(s->ota_err), tr_l, sizeof(tr_l))); }
        gfx_glass_card(g, 10, y, 300, failed ? 46 : 58, 14, 0);
        gfx_lang_raw(1);
        fit_text_vc(g, FONT_UI, 13, 11, 22, y + 22, 276, buf, failed ? th->bad : th->txt_main, 252, ALIGN_LEFT);
        gfx_lang_raw(0);
        if (!failed) gfx_bar(g, 22, y + 40, 276, 6, pct, col, RGB(255, 255, 255), 30);
        y += (failed ? 46 : 58) + 6;
    }

    /* actions */
    {
        int armed = ms_before(now_ms, nv->ota_arm_until);
        int can = s->ota_has_update && !busy && !s->ota_checking;
        gfx_round_rect(g, 10, y, 146, 44, 14, RGB(255, 255, 255), (busy || s->ota_checking) ? 14 : 26,
                       RGB(255, 255, 255), 40);
        fit_text_vc(g, FONT_UI, 14, 11, 83, y + 22, 130, s->ota_checking ? "检查中…" : "检查更新",
                    (busy || s->ota_checking) ? th->txt_muted : th->txt_main, 255, ALIGN_CENTER);
        gfx_hit_add(g, 10, y, 146, 44, ACT_OTA_CHECK, 0);
        gfx_round_rect(g, 164, y, 146, 44, 14,
                       armed ? RGB(234, 88, 12) : th->accent, can ? (armed ? 235 : 215) : 40,
                       RGB(255, 255, 255), can ? 60 : 30);
        fit_text_vc(g, FONT_UI, 14, 10, 237, y + 22, 132,
                    busy ? "升级中…" : (armed ? "再次点击开始升级" : "立即升级"),
                    can ? RGB(255, 255, 255) : th->txt_muted, 255, ALIGN_CENTER);
        gfx_hit_add(g, 164, y, 146, 44, ACT_OTA_START, 0);
        y += 52;
    }
    fit_text_vc(g, FONT_UI, 11, 10, 160, y + 6, 290, "升级会保留设置、密码与已装插件", th->txt_muted, 220, ALIGN_CENTER);
    fit_text_vc(g, FONT_UI, 11, 10, 160, y + 24, 290, "启动失败时先回到上一版", th->txt_muted, 220, ALIGN_CENTER);
    return y + 40;
}

'''

OTA_UI_ACTIONS = r'''    case ACT_OTA_CHECK:
        if (s->ota_checking || ota_job_running(s)) break;
        state_act_ota_check(s);
        break;
    case ACT_OTA_START:
        if (ota_job_running(s)) break;
        if (!s->ota_has_update) { show_toast(nv, "已是最新版本", now_ms); break; }
        if (!s->plugged && s->bat_pct < 30) { show_toast(nv, "电量低于 30%，请先接通电源", now_ms); break; }
        if (!ms_before(now_ms, nv->ota_arm_until)) {
            nv->ota_arm_until = ms_deadline(now_ms, 3000);
            show_toast(nv, "再次点击开始升级", now_ms);
            break;
        }
        nv->ota_arm_until = 0;
        state_act_ota_start(s);
        show_toast(nv, "开始下载新版本", now_ms);
        break;
'''


def patch_ota():
    import stat as _stat
    run_num = os.environ.get("GITHUB_RUN_NUMBER", "")
    sha = os.environ.get("GITHUB_SHA", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "") or "Jasper2026AI/openwrt-Mu5250"
    build = int(run_num) if run_num.isdigit() else 0
    date = __import__("datetime").datetime.now(
        __import__("datetime").timezone(__import__("datetime").timedelta(hours=8))).strftime("%Y-%m-%d")

    # 14a. files: version stamp, worker, daily-check service, LuCI page + menu
    (OVERLAY / "etc").mkdir(parents=True, exist_ok=True)
    (OVERLAY / "etc" / "u60-build").write_text(
        f"BUILD={build}\nCOMMIT={sha[:7]}\nDATE={date}\nREPO={repo}\n", encoding="utf-8")
    for src, dst, mode in (
        ("u60-ota-worker.sh", "usr/libexec/u60-ota-worker.sh", 0o755),
        ("u60-ota.init", "etc/init.d/u60-ota", 0o755),
        ("update.js", "www/luci-static/resources/view/u60/update.js", 0o644),
        ("luci-app-u60-ota.json", "usr/share/luci/menu.d/luci-app-u60-ota.json", 0o644),
    ):
        d = OVERLAY / dst
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(OTA_DIR / src, d)
        d.chmod(mode)
    link = OVERLAY / "etc" / "rc.d" / "S99u60-ota"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to("../init.d/u60-ota")

    # 14b. u60-ctl: ota-check / ota-status / ota-start
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")
    if "ota-check" not in s:
        s = _sub1(s, "} else if (cmd == 'wifi-chan-probe') {\n",
                  (OTA_DIR / "u60-ctl-ota.uc").read_text(encoding="utf-8"), "u60-ctl wifi-chan-probe")
        ctl.write_text(s, encoding="utf-8")

    # 14c. u60-bark: one-off notification to every enabled channel
    bark = OVERLAY / "usr" / "sbin" / "u60-bark"
    s = bark.read_text(encoding="utf-8")
    if "push-note" not in s:
        s = _sub1(s, "} else if (cmd == 'push-call') {\n",
                  "} else if (cmd == 'push-note') {\n"
                  "\tlet cfg = load_cfg();\n"
                  "\tlet chs = active_channel_list(cfg);\n"
                  "\tif (!cfg.enabled || length(chs) == 0) {\n"
                  "\t\tprint('{\"ok\":false,\"skipped\":true}\\n');\n"
                  "\t\texit(0);\n"
                  "\t}\n"
                  "\tlet title = sanitize_utf8(trim('' + (ARGV[1] || 'U60 Pro')));\n"
                  "\tlet body = sanitize_utf8(trim('' + (ARGV[2] || '')));\n"
                  "\tlet now_s = trim(sh(\"date '+%Y-%m-%d %H:%M:%S'\"));\n"
                  "\tlet res = send_all_pushes(cfg, title, now_s, body, '', { sender: 'U60 Pro', msg_time: now_s });\n"
                  "\tpush_hist_entry({ push_time: now_s, channel: res.channel || channel_display_label(chs), sender: 'U60 Pro',\n"
                  "\t\tsms_time: now_s, code: '', preview: utf8_trunc(title, 120), ok: res.ok, http_code: res.http_code, detail: res.message });\n"
                  "\tprint(sprintf('%J\\n', res));\n"
                  "} else if (cmd == 'push-call') {\n", "u60-bark push-call")
        bark.write_text(s, encoding="utf-8")

    # 14d. u60-api (mobile console)
    api = OVERLAY / "www" / "cgi-bin" / "u60-api"
    s = api.read_text(encoding="utf-8")
    if "ota_status" not in s:
        s = _sub1(s, "theme_list: 1, traffic_get: 1, speedtest_get: 1, ip_check: 1, latency_get: 1,",
                  "theme_list: 1, traffic_get: 1, speedtest_get: 1, ip_check: 1, latency_get: 1, ota_status: 1,",
                  "u60-api read-only list (ota)")
        s = _sub1(s, "} else if (action == 'latency_get') {",
                  "} else if (action == 'ota_status') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl ota-status'));\n"
                  "} else if (action == 'ota_check') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl ota-check bg'));\n"
                  "} else if (action == 'ota_start') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl ota-start'));\n"
                  "} else if (action == 'latency_get') {", "u60-api latency_get (ota)")
        api.write_text(s, encoding="utf-8")

    # 14e. /u60/ mobile console: System tab card
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    if "ota-card" not in s:
        s = _sub1(s, "    'speedtest_get', 'ip_check', 'voice_status', 'latency_get',",
                  "    'speedtest_get', 'ip_check', 'voice_status', 'latency_get', 'ota_status',", "mobile read-only actions (ota)")
        s = _sub1(s, "    document.getElementById('main-view').innerHTML = `\n"
                     "      <section class=\"card\">\n"
                     "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                     "          <h3 class=\"sec-title\" style=\"margin:0;\">充电保护策略</h3>",
                  "    document.getElementById('main-view').innerHTML = `\n"
                  "      <section class=\"card\" id=\"ota-card\">\n"
                  "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                  "          <h3 class=\"sec-title\" style=\"margin:0;\">系统更新</h3>\n"
                  "          <span class=\"badge b-blue\" id=\"ota-badge\">…</span>\n"
                  "        </div>\n"
                  "        <div style=\"font-size:20px;font-weight:700;margin-bottom:2px;\" id=\"ota-cur\" translate=\"no\">—</div>\n"
                  "        <div class=\"muted\" id=\"ota-line\" style=\"margin-bottom:8px;\"></div>\n"
                  "        <ul id=\"ota-notes\" translate=\"no\" style=\"display:none;margin:0 0 10px;padding-left:18px;font-size:12px;line-height:1.55;\"></ul>\n"
                  "        <div id=\"ota-prog\" style=\"display:none;margin-bottom:10px;\">\n"
                  "          <div class=\"muted\" id=\"ota-prog-txt\" style=\"margin-bottom:6px;\"></div>\n"
                  "          <div style=\"height:6px;border-radius:99px;background:rgba(148,163,184,.22);overflow:hidden;\"><i id=\"ota-bar\" style=\"display:block;height:100%;width:0;background:linear-gradient(90deg,#2563eb,#22d3ee);transition:width .4s;\"></i></div>\n"
                  "        </div>\n"
                  "        <div class=\"grid-2\">\n"
                  "          <button class=\"btn-soft\" id=\"ota-check-btn\">检查更新</button>\n"
                  "          <button class=\"btn-primary\" id=\"ota-up-btn\" disabled>立即升级</button>\n"
                  "        </div>\n"
                  "        <div class=\"muted\" style=\"margin-top:8px;font-size:11px;\">每天自动检查一次，有新版本时推送通知；升级会保留设置、密码与已装插件。</div>\n"
                  "      </section>\n\n"
                  "      <section class=\"card\">\n"
                  "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                  "          <h3 class=\"sec-title\" style=\"margin:0;\">充电保护策略</h3>", "mobile sys first card (ota)")
        s = _sub1(s, "    (function initLatencySites() {\n",
                  "    (function initOta() {\n"
                  "      const ERR = { network: '无法连接 GitHub，请检查网络后重试', busy: '已有升级任务在进行中', no_update: '已是最新版本',\n"
                  "        low_battery: '电量低于 30%，请先接通电源', no_space: '存储空间不足', download_failed: '下载失败，请检查网络后重试',\n"
                  "        sha_mismatch: '文件校验失败，请重试', install_failed: '安装失败，系统未改动', stalled: '升级进程意外中断，请重试' };\n"
                  "      const RUN = ['starting', 'download', 'verify', 'install', 'reboot'];\n"
                  "      const $ = (id) => document.getElementById(id);\n"
                  "      const T = (v) => (window.U60I18N ? window.U60I18N.tr(String(v)) : String(v));\n"
                  "      let last = null, timer = null;\n"
                  "      const draw = (c) => {\n"
                  "        if (!$('ota-card') || !c || c.cur === undefined) return;\n"
                  "        last = c;\n"
                  "        const j = c.job || {}, busy = RUN.includes(j.stage), hasNew = !!c.has_update;\n"
                  "        $('ota-cur').textContent = c.cur ? ('build-' + c.cur + (c.cur_date ? ' · ' + c.cur_date : '')) : T('未知版本');\n"
                  "        const b = $('ota-badge');\n"
                  "        const [bt, bc] = c.checking ? ['检查中…', 'b-amber'] : busy ? ['升级中', 'b-amber'] : hasNew ? ['有新版本', 'b-blue'] :\n"
                  "          (c.checked_at && c.ok === false) ? ['检查失败', 'b-red'] : c.checked_at ? ['已是最新', 'b-green'] : ['尚未检查', 'b-amber'];\n"
                  "        b.textContent = T(bt); b.className = 'badge ' + bc;\n"
                  "        $('ota-line').textContent = T(c.checking ? '正在检查最新版本…' : (c.checked_at && c.ok === false) ? ERR.network :\n"
                  "          hasNew ? ('发现新版本 build-' + c.latest + ' · ' + (c.latest_date || '') + ' · ' + (c.size_mb || '?') + ' MB') :\n"
                  "          c.checked_at ? '已是最新版本' : '尚未检查更新');\n"
                  "        const ul = $('ota-notes');\n"
                  "        const notes = hasNew && Array.isArray(c.notes) ? c.notes : [];\n"
                  "        ul.style.display = notes.length ? '' : 'none';\n"
                  "        ul.innerHTML = '';\n"
                  "        notes.forEach(n => { const li = document.createElement('li'); li.textContent = n; ul.appendChild(li); });\n"
                  "        const pg = $('ota-prog'), shown = busy || j.stage === 'error';\n"
                  "        pg.style.display = shown ? '' : 'none';\n"
                  "        if (shown) {\n"
                  "          const pct = j.stage === 'download' ? Math.max(0, Math.min(100, j.pct || 0)) : (j.stage === 'starting' ? 0 : 100);\n"
                  "          $('ota-bar').style.width = (j.stage === 'error' ? 0 : pct) + '%';\n"
                  "          $('ota-prog-txt').textContent = T(j.stage === 'download' ? ('正在下载 ' + pct + '%') : j.stage === 'starting' ? '正在准备…' :\n"
                  "            j.stage === 'verify' ? '正在校验文件' : j.stage === 'install' ? '正在安装，约需 1–2 分钟，请勿断电' :\n"
                  "            j.stage === 'reboot' ? '安装完成，设备正在重启，约 1 分钟后刷新本页' : (ERR[j.error] || ERR.stalled));\n"
                  "        }\n"
                  "        $('ota-check-btn').disabled = !!(c.checking || busy);\n"
                  "        const up = $('ota-up-btn');\n"
                  "        up.disabled = !hasNew || busy || !!c.checking;\n"
                  "        up.textContent = T(busy ? '升级中…' : '立即升级');\n"
                  "        clearTimeout(timer);\n"
                  "        timer = setTimeout(poll, (c.checking || busy) ? 1500 : 30000);\n"
                  "      };\n"
                  "      const poll = () => { if ($('ota-card')) api('ota_status').then(draw).catch(() => { timer = setTimeout(poll, 4000); }); };\n"
                  "      $('ota-check-btn').onclick = () => {\n"
                  "        $('ota-check-btn').disabled = true;\n"
                  "        api('ota_check').then(draw).catch(() => {});\n"
                  "      };\n"
                  "      $('ota-up-btn').onclick = async () => {\n"
                  "        const c = last || {};\n"
                  "        if (!c.power_ok) { toast(ERR.low_battery, true); return; }\n"
                  "        if (!confirm(T('确定升级到 build-' + c.latest + '？\\n\\n下载并校验后会自动安装并重启（约 3–5 分钟），设置、密码与已装插件会保留。升级期间请勿断电。'))) return;\n"
                  "        $('ota-up-btn').disabled = true;\n"
                  "        try {\n"
                  "          const r = await api('ota_start');\n"
                  "          if (r && r.ok === false) toast(ERR[r.error] || ERR.stalled, true);\n"
                  "          draw(r);\n"
                  "        } catch (e) { if (!e || e.message !== 'AUTH') toast(ERR.stalled, true); }\n"
                  "      };\n"
                  "      poll();\n"
                  "    })();\n"
                  "    (function initLatencySites() {\n", "mobile renderSys handlers (ota)")
        aj.write_text(s, encoding="utf-8")

    # 14f. LCD: icon, state, Settings card, System Update page
    ns = ROOT / "native-screen"
    gh = ns / "include" / "gfx.h"
    s = gh.read_text(encoding="utf-8")
    if "ICON_UPDATE" not in s:
        s = _sub1(s, "    ICON_REPEATER    = 13,\n", "    ICON_REPEATER    = 13,\n    ICON_UPDATE      = 14,\n", "gfx.h icon enum")
        gh.write_text(s, encoding="utf-8")
    gf = ns / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "case ICON_UPDATE" not in s:
        s = _sub1(s, "    case ICON_REPEATER:\n",
                  "    case ICON_UPDATE:\n"
                  "        /* download arrow into a tray */\n"
                  "        gfx_line_aa(g, cx, cy - 6.2f, cx, cy + 2.4f, 1.8f, w, 252);\n"
                  "        gfx_line_aa(g, cx - 3.8f, cy - 1.2f, cx, cy + 2.8f, 1.8f, w, 252);\n"
                  "        gfx_line_aa(g, cx + 3.8f, cy - 1.2f, cx, cy + 2.8f, 1.8f, w, 252);\n"
                  "        gfx_line_aa(g, cx - 6.2f, cy + 2.6f, cx - 6.2f, cy + 6.2f, 1.8f, w, 252);\n"
                  "        gfx_line_aa(g, cx - 6.2f, cy + 6.2f, cx + 6.2f, cy + 6.2f, 1.8f, w, 252);\n"
                  "        gfx_line_aa(g, cx + 6.2f, cy + 6.2f, cx + 6.2f, cy + 2.6f, 1.8f, w, 252);\n"
                  "        break;\n"
                  "    case ICON_REPEATER:\n", "gfx.c icon case")
        gf.write_text(s, encoding="utf-8")

    sh_ = ns / "include" / "state.h"
    s = sh_.read_text(encoding="utf-8")
    if "ota_cur" not in s:
        s = _sub1(s, "    char      lat_names[LATENCY_ITEM_CNT][96];  /* custom names (empty = default) */\n",
                  "    char      lat_names[LATENCY_ITEM_CNT][96];  /* custom names (empty = default) */\n" + OTA_STATE_H.lstrip("\n"),
                  "state.h ota fields")
        s = _sub1(s, "void state_act_sms_delete(u60_state_t *s, const char *ids_csv);\n",
                  "void state_act_sms_delete(u60_state_t *s, const char *ids_csv);\n"
                  "void state_act_ota_check(u60_state_t *s);\n"
                  "void state_act_ota_start(u60_state_t *s);\n", "state.h ota prototypes")
        sh_.write_text(s, encoding="utf-8")

    sc = ns / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "state_act_ota_check" not in s:
        s = _sub1(s, "    /* Fast inode/mtime-gated progressive IP check sync (<33ms per-slot update) */\n",
                  OTA_STATE_POLL + "    /* Fast inode/mtime-gated progressive IP check sync (<33ms per-slot update) */\n",
                  "state_poll ota")
        s = _sub1(s, "void state_act_sms_delete(u60_state_t *s, const char *ids_csv)\n{",
                  OTA_STATE_ACTS + "void state_act_sms_delete(u60_state_t *s, const char *ids_csv)\n{", "state ota actions")
        sc.write_text(s, encoding="utf-8")

    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "draw_sub_update" not in s:
        s = _sub1(s, "    SUB_LATENCY    = 22,\n", "    SUB_LATENCY    = 22,\n    SUB_UPDATE     = 23,\n", "SUB enum")
        s = _sub1(s, "    ACT_SMS_DELETE,\n", "    ACT_SMS_DELETE,\n    ACT_OTA_CHECK,\n    ACT_OTA_START,\n", "ACT enum (ota)")
        s = _sub1(s, "    char     sms_del_arm_ids[96];\n", "    char     sms_del_arm_ids[96];\n    uint32_t ota_arm_until;\n",
                  "ui_nav_t ota arm")
        s = _sub1(s, "static int draw_sub_settings(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{",
                  OTA_UI_HELPERS + "static int draw_sub_settings(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{",
                  "draw_sub_settings head")
        # Settings: the uptime card becomes System Update (uptime stays as its subtitle)
        s = _sub1(s, "    gfx_glass_card(g, 164, 320, 146, 48, 14, 0);\n"
                     "    gfx_icon_badge(g, 174, 330, 28, RGB(37, 99, 235), ICON_CLOCK);\n"
                     "    gfx_text_vcenter(g, FONT_UI, 14, 210, 335, \"运行时长\", th->txt_main, 255, ALIGN_LEFT);\n"
                     "    snprintf(buf, sizeof(buf), \"已运行 %ldh %ldm\", s->uptime_sec / 3600, (s->uptime_sec % 3600) / 60);\n"
                     "    gfx_text_vcenter(g, FONT_UI, 12, 210, 353, buf, th->txt_muted, 255, ALIGN_LEFT);\n",
                  "    gfx_glass_card(g, 164, 320, 146, 48, 14, s->ota_has_update);\n"
                  "    gfx_icon_badge(g, 174, 330, 28, RGB(37, 99, 235), ICON_UPDATE);\n"
                  "    if (s->ota_has_update || ota_job_running(s))\n"
                  "        gfx_disc(g, 199.0f, 332.0f, 4.0f, RGB(239, 68, 68), 255);\n"
                  "    fit_text_vc(g, FONT_UI, 14, 12, 210, 335, 92, \"系统更新\", th->txt_main, 255, ALIGN_LEFT);\n"
                  "    if (ota_job_running(s)) {\n"
                  "        fit_text_vc(g, FONT_UI, 12, 10, 210, 353, 92, \"升级中…\", th->warn, 255, ALIGN_LEFT);\n"
                  "    } else if (s->ota_has_update) {\n"
                  "        char nb[32], tb[48];\n"
                  "        snprintf(nb, sizeof(nb), \"%s\", \"新版本\");\n"
                  "        snprintf(buf, sizeof(buf), \"%s build-%d\", gfx_tr_auto(nb, tb, sizeof(tb)), s->ota_latest);\n"
                  "        gfx_lang_raw(1);\n"
                  "        fit_text_vc(g, FONT_UI, 12, 10, 210, 353, 92, buf, th->accent2, 255, ALIGN_LEFT);\n"
                  "        gfx_lang_raw(0);\n"
                  "    } else {\n"
                  "        snprintf(buf, sizeof(buf), \"已运行 %ldh %ldm\", s->uptime_sec / 3600, (s->uptime_sec % 3600) / 60);\n"
                  "        fit_text_vc(g, FONT_UI, 12, 10, 210, 353, 92, buf, th->txt_muted, 255, ALIGN_LEFT);\n"
                  "    }\n"
                  "    gfx_hit_add(g, 164, 320, 146, 48, ACT_OPEN_SUB, SUB_UPDATE);\n",
                  "settings uptime card")
        s = _sub1(s, "    case SUB_SETTINGS:  title = \"设置\"; break;\n",
                  "    case SUB_SETTINGS:  title = \"设置\"; break;\n    case SUB_UPDATE:    title = \"系统更新\"; break;\n",
                  "sub title (ota)")
        s = _sub1(s, "    case SUB_SETTINGS:   end_y = draw_sub_settings(g, s, th); break;\n",
                  "    case SUB_SETTINGS:   end_y = draw_sub_settings(g, s, th); break;\n"
                  "    case SUB_UPDATE:     end_y = draw_sub_update(g, s, nv, now_ms, th); break;\n", "sub draw (ota)")
        s = _sub1(s, "        if (param == SUB_LATENCY && !(s->lat_loading && ms_before(now_ms, s->lat_pend_until)))\n",
                  "        if (param == SUB_UPDATE) {\n"
                  "            nv->ota_arm_until = 0;\n"
                  "            if (!s->ota_checking && !ota_job_running(s) && (long)time(NULL) - s->ota_checked_at > 600)\n"
                  "                state_act_ota_check(s);\n"
                  "        }\n"
                  "        if (param == SUB_LATENCY && !(s->lat_loading && ms_before(now_ms, s->lat_pend_until)))\n",
                  "open sub (ota)")
        s = _sub1(s, "    case ACT_SMS_DELETE: {\n", OTA_UI_ACTIONS + "    case ACT_SMS_DELETE: {\n", "actions (ota)")
        um.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        for src in [ns / "src" / "ui_main.c", ns / "src" / "state.c"]:
            subprocess.run(["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                            f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], str(src)], check=True)
    print(f"[OK] Online update: build {build or 'local'} from {repo}, LCD / LuCI / mobile front ends")

# ---------------------------------------------------------------------------
# 15. Liquid Glass look: LCD theme 70 gets a specular top edge on every glass card;
#     the /u60/ mobile console gets the glass layer (custom-u60/liquid-glass/u60-liquid.css);
#     the LuCI Liquid theme gets lq-refine.css (appended to u60-compat.css, which loads last).
# ---------------------------------------------------------------------------
GLASS_HL_C = r'''
    /* Liquid Glass theme: a thin specular rim that follows the top edge of the pane,
     * corners included (a straight line would flatten round buttons) */
    if (ui_glass_of(g->active_theme) && h >= 12 && w >= 24) {
        float r = (float)rad;
        float lit = r * 0.62f;                     /* how far down the corner arcs the rim runs */
        int peak = active_blue ? 120 : 92;
        for (int i = 0; i < w; i++) {
            int px = ox + i;
            if (px < g->clip_x0 || px >= g->clip_x1) continue;
            float fx = (float)i + 0.5f, dx = 0.0f;
            if (fx < r) dx = r - fx;
            else if (fx > (float)w - r) dx = fx - ((float)w - r);
            if (dx >= r - 0.6f) continue;
            float ye = (dx > 0.0f) ? (r - sqrtf(r * r - dx * dx)) : 0.0f;   /* top edge at this column */
            if (ye > lit) continue;
            int py = oy + (int)(ye + 1.0f);
            if (py < g->clip_y0 || py >= g->clip_y1) continue;
            float t = fx / (float)w;
            float mid = (t < 0.5f ? t : 1.0f - t) * 2.0f;                  /* 0 at the sides, 1 in the middle */
            float k = mid * 2.4f;
            if (k > 1.0f) k = 1.0f;
            k *= 1.0f - 0.55f * (ye / (lit + 0.01f));
            int a = (int)((float)peak * k);
            if (a > 0) blend_px(g, px, py, RGB(255, 255, 255), a);
        }
    }
}

void gfx_card(gfx_ctx_t *g, int x, int y, int w, int h, int rad, const gfx_theme_t *th)
'''


def patch_liquid_glass():
    ns = ROOT / "native-screen"
    gf = ns / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "GLASS_THEME_ID" not in s:
        s = _sub1(s, "#define EXT_THEME_BASE 64\n", f"#define EXT_THEME_BASE 64\n#define GLASS_THEME_ID {GLASS_THEME_ID}\n"
                  + UI_STYLE_HELPERS_C, "glass theme id")
        s = _sub1(s, "}\n\nvoid gfx_card(gfx_ctx_t *g, int x, int y, int w, int h, int rad, const gfx_theme_t *th)\n",
                  GLASS_HL_C.lstrip("\n"), "glass card highlight")
        gf.write_text(s, encoding="utf-8")

    css = OVERLAY / "www" / "u60" / "app.css"
    s = css.read_text(encoding="utf-8")
    if "Liquid Glass layer" not in s:
        s = s.rstrip("\n") + "\n" + (ROOT / "custom-u60" / "liquid-glass" / "u60-liquid.css").read_text(encoding="utf-8")
        css.write_text(s, encoding="utf-8")
    # LuCI Liquid theme: same glows / clearer glass / tinted primary buttons (loaded last via u60-compat.css)
    compat = OVERLAY / "www" / "luci-static" / "liquid" / "u60-compat.css"
    s = compat.read_text(encoding="utf-8")
    if "Liquid Glass refinement" not in s:
        s = s.rstrip("\n") + "\n" + (ROOT / "custom-u60" / "liquid-glass" / "lq-refine.css").read_text(encoding="utf-8")
        compat.write_text(s, encoding="utf-8")
    print(f"[OK] Liquid Glass: LCD theme {GLASS_THEME_ID} specular edge, /u60/ glass layer, LuCI refinement")

# ---------------------------------------------------------------------------
# 16. Small fixes for upstream text that our translators cannot reach on their own.
#     Every edit is skipped when upstream changes the line.
# ---------------------------------------------------------------------------
def patch_upstream_i18n_fixes():
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    old = "      if (hstEl.textContent !== hstTxt) hstEl.textContent = hstTxt;\n"
    if old in s:   # c6f8bdb: high-speed-rail badge text is set from a variable, so translate it here
        s = s.replace(old, "      const hstShow = window.U60I18N ? window.U60I18N.tr(hstTxt) : hstTxt;\n"
                           "      if (hstEl.textContent !== hstShow) hstEl.textContent = hstShow;\n", 1)
        aj.write_text(s, encoding="utf-8")
    # LuCI toEN stops as soon as no Chinese is left, so full-width punctuation around a
    # translated phrase ("…30 ms）") stayed full-width; turn it into ASCII on the way out
    trj = OVERLAY / "www" / "luci-static" / "resources" / "u60-tr.js"
    s = trj.read_text(encoding="utf-8")
    old = "\t\t\t\tif (!/[\\u4e00-\\u9fff]/.test(out)) return out;\n"
    if old in s and "u60AsciiPunct" not in s:
        s = s.replace(old, "\t\t\t\tif (!/[\\u4e00-\\u9fff]/.test(out)) return u60AsciiPunct(out);\n", 1)
        s = s.replace("\tfunction toEN(s) {\n",
                      "\tfunction u60AsciiPunct(s) {\n"
                      "\t\treturn s.replace(/\\s*（/g, ' (').replace(/）/g, ')').replace(/，\\s*/g, ', ')\n"
                      "\t\t\t.replace(/：\\s*/g, ': ').replace(/；\\s*/g, '; ').replace(/、\\s*/g, ', ')\n"
                      "\t\t\t.replace(/^ \\(/, '(');\n"
                      "\t}\n\n"
                      "\tfunction toEN(s) {\n", 1)
        trj.write_text(s, encoding="utf-8")
    print("[OK] upstream i18n fixes")


# ---------------------------------------------------------------------------
# 17. Lost-device alerts (custom-u60/lost/): lock-screen Lost & Found note with QR,
#     SIM-swap / power-on / battery-empty alerts through the u60-bark push channels,
#     lost mode (forced screen PIN, hidden lock-screen notifications, location every N min)
#     and SMS commands from trusted numbers. Front ends: LCD lock screen, LuCI
#     Cellular & Modem > Lost Device & SIM Lock, /u60/ System tab.
# ---------------------------------------------------------------------------
LOST_DIR = CUSTOM_DIR / "lost"

LOST_STATE_H = r"""
    /* lost-device alerts (u60-lost writes /tmp/u60-lost-screen) */
    int       lost_active;           /* lost mode: lock screen shows the lost card, PIN enforced */
    int       lost_locknote;         /* show the Lost & Found pill on the lock screen */
    char      lost_note[320];        /* owner's contact note (one line, user text) */
"""

LOST_STATE_POLL = r"""    /* lost-device alerts: /tmp/u60-lost-screen (active=, locknote=, note=) */
    {
        static time_t ls_sec = -1;
        static long ls_nsec = -1;
        struct stat lst;
        time_t sec = 0; long nsec = 0;
        if (stat("/tmp/u60-lost-screen", &lst) == 0) { sec = lst.st_mtim.tv_sec; nsec = lst.st_mtim.tv_nsec; }
        if (sec != ls_sec || nsec != ls_nsec) {
            char lb[640] = "";
            ls_sec = sec; ls_nsec = nsec;
            s->lost_active = s->lost_locknote = 0;
            s->lost_note[0] = 0;
            if (sec && read_file_buf("/tmp/u60-lost-screen", lb, sizeof(lb)) > 0) {
                char *save = NULL;
                for (char *ln = strtok_r(lb, "\n", &save); ln; ln = strtok_r(NULL, "\n", &save)) {
                    if (!strncmp(ln, "active=", 7)) s->lost_active = atoi(ln + 7) != 0;
                    else if (!strncmp(ln, "locknote=", 9)) s->lost_locknote = atoi(ln + 9) != 0;
                    else if (!strncmp(ln, "note=", 5)) snprintf(s->lost_note, sizeof(s->lost_note), "%s", ln + 5);
                }
            }
            changed = 1;
        }
    }
"""

LOST_UI_HELPERS = r"""
/* ---- lost-device alerts: lock-screen card, Lost & Found pill and full-screen card with QR ---- */
static void lost_event(const char *ev)
{
    char cmd[96];
    snprintf(cmd, sizeof(cmd), "(/usr/sbin/u60-lost event %s) </dev/null >/dev/null 2>&1 &", ev);
    if (system(cmd) < 0) {}
}

/* word-wrap user text into at most max_lines lines; the last line ends with an ellipsis if cut */
static int lost_wrap(const char *src, int font, int size, int max_px, char out[][128], int max_lines)
{
    int n = 0;
    const char *p = src;
    while (*p == ' ') p++;
    while (*p && n < max_lines) {
        char line[128];
        size_t len = 0;
        while (p[len]) {
            size_t cl = utf8_safe_clen(p + len);
            if (len + cl >= sizeof(line)) break;
            memcpy(line, p, len + cl);
            line[len + cl] = 0;
            if (gfx_text_width(font, size, line) > max_px) break;
            len += cl;
        }
        if (len == 0) len = utf8_safe_clen(p);
        /* a line must not start with closing punctuation: carry the character before it along */
        for (int tries = 0; tries < 3 && p[len] && len > 0; tries++) {
            static const char *const no_start[] = { "，", "。", "！", "？", "；", "：", "、", "）", "」", "』", "》", "…",
                                                    ",", ".", "!", "?", ";", ":", ")" };
            int hit = 0;
            for (size_t k = 0; k < sizeof(no_start) / sizeof(no_start[0]) && !hit; k++)
                hit = !strncmp(p + len, no_start[k], strlen(no_start[k]));
            if (!hit) break;
            size_t b = len;
            do { b--; } while (b > 0 && ((unsigned char)p[b] & 0xC0) == 0x80);
            if (b == 0) break;
            len = b;
        }
        /* do not split a word or a phone number in two if a space comes earlier on the line */
        if (p[len] && isalnum((unsigned char)p[len]) && len > 0 && isalnum((unsigned char)p[len - 1])) {
            size_t k = len;
            while (k > 0 && p[k - 1] != ' ') k--;
            if (k > len / 3) len = k;
        }
        if (n == max_lines - 1 && p[len]) {
            utf8_fit_px(out[n], 128, p, font, size, max_px);
            return n + 1;
        }
        snprintf(out[n++], 128, "%.*s", (int)len, p);
        p += len;
        while (*p == ' ') p++;
    }
    return n;
}

static void draw_lost_cover_card(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char lines[2][128];
    gfx_glass_card(g, 10, 296, 300, 82, 18, 0);
    gfx_round_rect(g, 10, 296, 300, 82, 18, th->bad, 52, th->bad, 150);
    gfx_icon_badge(g, 22, 310, 34, th->bad, ICON_LOST);
    fit_text_vc(g, FONT_UI, 14, 12, 66, 314, 228, "此设备已丢失", RGB(255, 228, 228), 255, ALIGN_LEFT);
    if (s->lost_note[0]) {
        int n = lost_wrap(s->lost_note, FONT_UI, 12, 228, lines, 2);
        gfx_lang_raw(1);
        for (int i = 0; i < n; i++)
            gfx_text_vcenter(g, FONT_UI, 12, 66, 337 + i * 20, lines[i], th->txt_main, 250, ALIGN_LEFT);
        gfx_lang_raw(0);
    } else {
        fit_text_vc(g, FONT_UI, 12, 10, 66, 337, 228, "已开启定位上报，请联系机主归还", th->txt_sub, 250, ALIGN_LEFT);
    }
    gfx_hit_add(g, 10, 294, 300, 88, ACT_LOST_CARD, 0);
}

static void draw_lost_pill(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char tb[96];
    const char *t = s->lost_active ? "扫码联系机主" : "失物招领 · 点击查看";
    int tw = gfx_text_width(FONT_UI, 12, gfx_tr_auto(t, tb, sizeof(tb)));
    int w = tw + 44;
    if (w > 260) w = 260;
    int x = 160 - w / 2;
    gfx_round_rect(g, x, 386, w, 26, 13, s->lost_active ? th->bad : RGB(18, 24, 36),
                   s->lost_active ? 200 : (th->is_light ? 120 : 150), RGB(255, 255, 255), 40);
    /* small QR glyph */
    gfx_round_rect(g, x + 12, 393, 12, 12, 2, 0, 0, RGB(255, 255, 255), 230);
    gfx_fill_rect(g, x + 15, 396, 3, 3, RGB(255, 255, 255), 240);
    gfx_fill_rect(g, x + 19, 400, 2, 2, RGB(255, 255, 255), 240);
    fit_text_vc(g, FONT_UI, 12, 10, x + 30, 399, w - 40, t,
                s->lost_active ? RGB(255, 255, 255) : th->txt_sub, 255, ALIGN_LEFT);
    gfx_hit_add(g, x - 6, 380, w + 12, 36, ACT_LOST_CARD, 0);
}

static void draw_lost_modal(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char lines[3][128];
    gfx_set_offset(g, 0, 0);
    gfx_reset_clip(g);
    gfx_fill_rect(g, 0, 0, GFX_W, GFX_H, RGB(4, 6, 12), 220);
    gfx_glass_card(g, 16, 40, 288, 400, 22, 1);
    if (s->lost_active)
        gfx_round_rect(g, 16, 40, 288, 400, 22, th->bad, 40, th->bad, 150);
    fit_text_vc(g, FONT_UI, 17, 13, 160, 72, 260, s->lost_active ? "此设备已丢失" : "失物招领",
                s->lost_active ? RGB(255, 228, 228) : th->txt_main, 255, ALIGN_CENTER);
    fit_text_vc(g, FONT_UI, 12, 10, 160, 95, 260, s->lost_active ? "设备已开启丢失模式并定位上报" : "拾到此设备？请联系机主",
                th->txt_sub, 245, ALIGN_CENTER);
    /* QR first, the owner's note under it (centred in the space above the footer) */
    int n = s->lost_note[0] ? lost_wrap(s->lost_note, FONT_UI, 14, 256, lines, 3) : 0;
    if (s->lost_note[0]) {
        gfx_round_rect(g, 70, 112, 180, 180, 14, RGB(255, 255, 255), 255, 0, 0);
        gfx_qr(g, 78, 120, 164, s->lost_note);
    }
    int ny = 352 - (n - 1) * 11;          /* block of n lines centred on y = 352 (QR ends at 292, footer at 418) */
    gfx_lang_raw(1);
    for (int i = 0; i < n; i++)
        gfx_text_vcenter(g, FONT_UI, 14, 160, ny + i * 22, lines[i], th->txt_main, 255, ALIGN_CENTER);
    gfx_lang_raw(0);
    fit_text_vc(g, FONT_UI, 12, 10, 160, 418, 260,
                s->lost_note[0] ? "使用手机相机扫码 · 点击空白处关闭" : "点击空白处关闭", th->txt_sub, 240, ALIGN_CENTER);
    gfx_hit_clear(g);
    gfx_hit_add(g, 0, 0, GFX_W, GFX_H, ACT_CLOSE_MODAL, 0);
}

"""


def patch_lost():
    # 17a. files: daemon, service, LuCI page + menu entry
    for src, dst, mode in (
        ("u60-lost", "usr/sbin/u60-lost", 0o755),
        ("u60-lost.init", "etc/init.d/u60-lost", 0o755),
        ("lost.js", "www/luci-static/resources/view/u60/lost.js", 0o644),
        ("luci-app-u60-lost.json", "usr/share/luci/menu.d/luci-app-u60-lost.json", 0o644),
    ):
        d = OVERLAY / dst
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LOST_DIR / src, d)
        d.chmod(mode)
    link = OVERLAY / "etc" / "rc.d" / "S99u60-lost"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to("../init.d/u60-lost")

    # 17b. u60-ctl: lost-status / lost-set / lost-mode / lost-report
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")
    if "lost-status" not in s:
        s = _sub1(s, "} else if (cmd == 'wifi-chan-probe') {\n",
                  (LOST_DIR / "u60-ctl-lost.uc").read_text(encoding="utf-8"), "u60-ctl wifi-chan-probe (lost)")
        ctl.write_text(s, encoding="utf-8")

    # 17c. u60-bark check runs on every new SMS: let u60-lost look for SMS commands first
    bark = OVERLAY / "usr" / "sbin" / "u60-bark"
    s = bark.read_text(encoding="utf-8")
    if "u60-lost" not in s:
        s = _sub1(s, "} else if (cmd == 'check') {\n\tlet cfg = load_cfg();\n",
                  "} else if (cmd == 'check') {\n"
                  "\tif (fs.access('/data/openwrt-custom/state/lost.json'))\n"
                  "\t\tsystem('/usr/sbin/u60-lost sms-scan </dev/null >/dev/null 2>&1 &');\n"
                  "\tlet cfg = load_cfg();\n", "u60-bark check (lost)")
        bark.write_text(s, encoding="utf-8")

    # 17d. u60-api (mobile console)
    api = OVERLAY / "www" / "cgi-bin" / "u60-api"
    s = api.read_text(encoding="utf-8")
    if "lost_status" not in s:
        s = _sub1(s, "latency_get: 1, ota_status: 1,", "latency_get: 1, ota_status: 1, lost_status: 1,",
                  "u60-api read-only list (lost)")
        s = _sub1(s, "} else if (action == 'ota_status') {",
                  "} else if (action == 'lost_status') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl lost-status'));\n"
                  "} else if (action == 'lost_set') {\n"
                  "\trespond(200, sh_json(`/usr/bin/u60-ctl lost-set ${sq(sprintf('%J', body))}`));\n"
                  "} else if (action == 'lost_mode') {\n"
                  "\trespond(200, sh_json(`/usr/bin/u60-ctl lost-mode ${body.on ? 'on' : 'off'} web`));\n"
                  "} else if (action == 'lost_report') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl lost-report'));\n"
                  "} else if (action == 'ota_status') {", "u60-api actions (lost)")
        api.write_text(s, encoding="utf-8")

    # 17e. /u60/ mobile console: System tab card, under System Update
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    if "lost-card" not in s:
        s = _sub1(s, "'latency_get', 'ota_status',", "'latency_get', 'ota_status', 'lost_status',", "mobile read-only actions (lost)")
        s = _sub1(s, "      <section class=\"card\">\n"
                     "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                     "          <h3 class=\"sec-title\" style=\"margin:0;\">充电保护策略</h3>",
                  (LOST_DIR / "mobile-card.html").read_text(encoding="utf-8") +
                  "      <section class=\"card\">\n"
                  "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                  "          <h3 class=\"sec-title\" style=\"margin:0;\">充电保护策略</h3>", "mobile sys card (lost)")
        s = _sub1(s, "    (function initOta() {\n",
                  (LOST_DIR / "mobile-init.js").read_text(encoding="utf-8") + "    (function initOta() {\n",
                  "mobile renderSys handlers (lost)")
        aj.write_text(s, encoding="utf-8")

    # 17f. LCD
    ns = ROOT / "native-screen"
    gh = ns / "include" / "gfx.h"
    s = gh.read_text(encoding="utf-8")
    if "ICON_LOST" not in s:
        s = _sub1(s, "    ICON_UPDATE      = 14,\n", "    ICON_UPDATE      = 14,\n    ICON_LOST        = 15,\n", "gfx.h icon enum (lost)")
        gh.write_text(s, encoding="utf-8")
    gf = ns / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "case ICON_LOST" not in s:
        s = _sub1(s, "    case ICON_UPDATE:\n",
                  "    case ICON_LOST:\n"
                  "        /* padlock */\n"
                  "        gfx_ring_arc(g, cx, cy - 2.2f, 4.6f, 1.7f, 270.0f, 180.0f, w, 250);\n"
                  "        gfx_line_aa(g, cx - 3.75f, cy - 2.4f, cx - 3.75f, cy + 0.5f, 1.7f, w, 250);\n"
                  "        gfx_line_aa(g, cx + 3.75f, cy - 2.4f, cx + 3.75f, cy + 0.5f, 1.7f, w, 250);\n"
                  "        gfx_round_rect(g, (int)(cx - 6.5f), (int)(cy - 0.5f), 13, 9, 2, w, 250, 0, 0);\n"
                  "        gfx_disc(g, cx, cy + 3.6f, 1.4f, bg, 255);\n"
                  "        break;\n"
                  "    case ICON_UPDATE:\n", "gfx.c icon case (lost)")
        gf.write_text(s, encoding="utf-8")

    sh_ = ns / "include" / "state.h"
    s = sh_.read_text(encoding="utf-8")
    if "lost_active" not in s:
        s = _sub1(s, "    char      lat_names[LATENCY_ITEM_CNT][96];  /* custom names (empty = default) */\n",
                  "    char      lat_names[LATENCY_ITEM_CNT][96];  /* custom names (empty = default) */\n" + LOST_STATE_H.lstrip("\n"),
                  "state.h lost fields")
        sh_.write_text(s, encoding="utf-8")

    sc = ns / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "u60-lost-screen" not in s:
        s = _sub1(s, "    /* Fast inode/mtime-gated progressive IP check sync (<33ms per-slot update) */\n",
                  LOST_STATE_POLL + "    /* Fast inode/mtime-gated progressive IP check sync (<33ms per-slot update) */\n",
                  "state_poll lost")
        sc.write_text(s, encoding="utf-8")

    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "draw_lost_modal" not in s:
        s = _sub1(s, "    ACT_OTA_START,\n", "    ACT_OTA_START,\n    ACT_LOST_CARD,\n", "ACT enum (lost)")
        # lost mode forces the lock screen and the screen PIN (the user's own switches stay as they are)
        s = _sub1(s, "static uint32_t mono_ms(void)\n",
                  "#define COVER_ON(st) ((st)->cover_enabled || (st)->lost_active)\n"
                  "#define LOCK_ON(st)  ((st)->lock_enabled || (st)->lost_active)\n\n"
                  "static uint32_t mono_ms(void)\n", "lost macros")
        for old, new, cnt in (
            ("nv->locked = s->lock_enabled ? 1 : 0;", "nv->locked = LOCK_ON(s) ? 1 : 0;", 1),
            ("if ((nv->in_cover && s->lock_enabled) || nv->locked || nv->pin_edit) {",
             "if ((nv->in_cover && LOCK_ON(s)) || nv->locked || nv->pin_edit) {", 1),
            ("            if (!s->lock_enabled) {\n                apply_cover_target(nv, s, now_ms);",
             "            if (!LOCK_ON(s)) {\n                apply_cover_target(nv, s, now_ms);", 1),
            ("(st->cover_enabled || st->lock_enabled)", "(COVER_ON(st) || LOCK_ON(st))", 1),
            ("st->cover_enabled ? ", "COVER_ON(st) ? ", 4),
            ("(!nv->in_cover && st->lock_enabled)", "(!nv->in_cover && LOCK_ON(st))", 3),
            ("nv.in_cover = st.cover_enabled ? 1 : 0;\n    nv.locked = (!nv.in_cover && st.lock_enabled) ? 1 : 0;",
             "nv.in_cover = COVER_ON(&st) ? 1 : 0;\n    nv.locked = (!nv.in_cover && LOCK_ON(&st)) ? 1 : 0;", 1),
        ):
            assert s.count(old) == cnt, (old, s.count(old))
            s = s.replace(old, new)
        s = _sub1(s, "static void draw_cover_screen(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)\n{",
                  LOST_UI_HELPERS +
                  "static void draw_cover_screen(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)\n{",
                  "draw_cover_screen head (lost)")
        # lock screen: no notifications in lost mode (privacy); lost card + Lost & Found pill
        old = ("    cover_notif_t notifs[MAX_NOTIFS];\n"
               "    int notif_n = build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);\n"
               "    nv->cover_notif_cnt = notif_n;\n"
               "    if (notif_n > 0) {\n"
               "        if (nv->cover_notif_idx < 0 || nv->cover_notif_idx >= notif_n)")
        assert s.count(old) == 1, "cover notifs"
        s = s.replace(old, old.replace("int notif_n = build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);",
                                       "int notif_n = s->lost_active ? 0 : build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);"))
        s = _sub1(s, "    /* Bottom Enter Pill (chevron centered cleanly above auto-width frosted pill) */\n",
                  "    if (s->lost_active) draw_lost_cover_card(g, s, th);\n"
                  "    if (s->lost_note[0] && (s->lost_active || s->lost_locknote)) draw_lost_pill(g, s, th);\n\n"
                  "    /* Bottom Enter Pill (chevron centered cleanly above auto-width frosted pill) */\n", "cover pill (lost)")
        s = _sub1(s, "    int n = build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);\n    if (n <= 0) return;\n"
                     "    int idx = (nv->cover_notif_idx >= 0 && nv->cover_notif_idx < n) ? nv->cover_notif_idx : 0;\n",
                  "    if (s->lost_active) return;\n"
                  "    int n = build_cover_notifs(s, nv, hm, notifs, MAX_NOTIFS);\n    if (n <= 0) return;\n"
                  "    int idx = (nv->cover_notif_idx >= 0 && nv->cover_notif_idx < n) ? nv->cover_notif_idx : 0;\n",
                  "cover swipe (lost)")
        s = _sub1(s, "    if (nv->qr_modal) draw_qr_modal(g, s, nv, th);\n",
                  "    if (nv->qr_modal == 2) draw_lost_modal(g, s, th);\n"
                  "    else if (nv->qr_modal) draw_qr_modal(g, s, nv, th);\n", "render_frame modal (lost)")
        s = _sub1(s, "    case ACT_SMS_DELETE: {\n",
                  "    case ACT_LOST_CARD:\n"
                  "        nv->qr_modal = 2;\n"
                  "        break;\n"
                  "    case ACT_SMS_DELETE: {\n", "actions (lost)")
        # power sheet: no power-off / switch to stock from a locked lost device
        s = _sub1(s, "    case ACT_PWR_OFF:\n        if (nv->pwr_arm_act == act && ms_before(now_ms, nv->pwr_arm_until)) {\n",
                  "    case ACT_PWR_OFF:\n"
                  "        if (act != ACT_PWR_REBOOT && s->lost_active && (nv->in_cover || nv->locked)) {\n"
                  "            nv->pwr_arm_act = 0;\n"
                  "            show_toast(nv, \"丢失模式：请先解锁再关机\", now_ms);\n"
                  "            break;\n"
                  "        }\n"
                  "        if (nv->pwr_arm_act == act && ms_before(now_ms, nv->pwr_arm_until)) {\n", "power guard (lost)")
        # PIN pad: tell the owner when a lost device is unlocked, or after 3 wrong PINs in a row
        s = _sub1(s, "                } else if (!strcmp(nv->pin_buf, s->pin_code)) {\n"
                     "                    nv->locked = 0;\n",
                  "                } else if (!strcmp(nv->pin_buf, s->pin_code)) {\n"
                  "                    if (s->lost_active) lost_event(\"unlock\");\n"
                  "                    g_lost_pin_fails = 0;\n"
                  "                    nv->locked = 0;\n", "pin ok (lost)")
        s = _sub1(s, "                } else {\n                    nv->pin_err = 1;\n                    nv->pin_buf[0] = 0;\n",
                  "                } else {\n"
                  "                    if (s->lost_active && ++g_lost_pin_fails >= 3) {\n"
                  "                        g_lost_pin_fails = 0;\n"
                  "                        lost_event(\"pin_fail\");\n"
                  "                    }\n"
                  "                    nv->pin_err = 1;\n                    nv->pin_buf[0] = 0;\n", "pin fail (lost)")
        s = _sub1(s, "static void lost_event(const char *ev)\n", "static int g_lost_pin_fails = 0;\n\nstatic void lost_event(const char *ev)\n",
                  "pin fail counter (lost)")
        # lost mode switched on while the screen is in use: back to the lock screen
        s = _sub1(s, "                if (state_poll(&st, now)) dirty = 1;\n",
                  "                if (state_poll(&st, now)) dirty = 1;\n"
                  "                {\n"
                  "                    static int prev_lost = -1;\n"
                  "                    if (prev_lost == 0 && st.lost_active && !nv.in_cover) {\n"
                  "                        reset_shade_state(&nv);\n"
                  "                        nv.qr_modal = 0; nv.pwr_sheet = 0; nv.apn_kb_open = 0; nv.pin_edit = 0;\n"
                  "                        nv.in_cover = 1; nv.cover_y = 0.0f; nv.cover_anim = 0; nv.locked = 0;\n"
                  "                        dirty = 1;\n"
                  "                    }\n"
                  "                    prev_lost = st.lost_active;\n"
                  "                }\n", "main loop (lost)")
        um.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        srcs = [ns / "src" / "ui_main.c", ns / "src" / "state.c"]
        if inc_ft:   # gfx.c needs the FreeType headers, which the build runner does not have at this step
            srcs.append(ns / "src" / "gfx.c")
        for src in srcs:
            subprocess.run(["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                            f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], str(src)], check=True)
    print("[OK] Lost-device alerts: u60-lost service, LCD lock screen, LuCI page, /u60/ card")


# ---------------------------------------------------------------------------
# 18. SIM lock (custom-u60/lost/u60-simlock): SIM PIN management with a saved PIN for
#     unlocking at boot (guarded: never on the last try, never twice after a failure),
#     screen PIN / PUK pad, and SIM binding (unknown card in the external slot: client
#     internet cut, lost mode on, SMS to the trusted numbers; trust it with the screen PIN).
# ---------------------------------------------------------------------------
SIMLOCK_STATE_H = r"""
    /* SIM lock (u60-simlock writes /tmp/u60-simlock-screen) */
    int       sl_need;               /* 0 none, 1 PIN required, 2 PUK required, 3 permanently blocked */
    int       sl_retries;
    int       sl_puk_retries;
    int       sl_foreign;            /* SIM binding: an unknown card is in the slot */
    char      sl_ftail[12];
    int       sl_busy;
    char      sl_msg[24];
    long      sl_msgts;
"""

SIMLOCK_STATE_POLL = r"""    /* SIM lock: /tmp/u60-simlock-screen */
    {
        static time_t sl_sec = -1;
        static long sl_nsec = -1;
        struct stat sst;
        time_t sec = 0; long nsec = 0;
        if (stat("/tmp/u60-simlock-screen", &sst) == 0) { sec = sst.st_mtim.tv_sec; nsec = sst.st_mtim.tv_nsec; }
        if (sec != sl_sec || nsec != sl_nsec) {
            char lb[512] = "";
            sl_sec = sec; sl_nsec = nsec;
            s->sl_need = s->sl_retries = s->sl_puk_retries = s->sl_foreign = s->sl_busy = 0;
            s->sl_ftail[0] = s->sl_msg[0] = 0;
            s->sl_msgts = 0;
            if (sec && read_file_buf("/tmp/u60-simlock-screen", lb, sizeof(lb)) > 0) {
                char *save = NULL;
                for (char *ln = strtok_r(lb, "\n", &save); ln; ln = strtok_r(NULL, "\n", &save)) {
                    if (!strncmp(ln, "need=", 5)) s->sl_need = atoi(ln + 5);
                    else if (!strncmp(ln, "retries=", 8)) s->sl_retries = atoi(ln + 8);
                    else if (!strncmp(ln, "pukretries=", 11)) s->sl_puk_retries = atoi(ln + 11);
                    else if (!strncmp(ln, "foreign=", 8)) s->sl_foreign = atoi(ln + 8) != 0;
                    else if (!strncmp(ln, "ftail=", 6)) snprintf(s->sl_ftail, sizeof(s->sl_ftail), "%s", ln + 6);
                    else if (!strncmp(ln, "busy=", 5)) s->sl_busy = atoi(ln + 5) != 0;
                    else if (!strncmp(ln, "msg=", 4)) snprintf(s->sl_msg, sizeof(s->sl_msg), "%s", ln + 4);
                    else if (!strncmp(ln, "msgts=", 6)) s->sl_msgts = atol(ln + 6);
                }
            }
            changed = 1;
        }
    }
"""

SIMLOCK_UI = r"""
/* ---- SIM lock: lock-screen pill, PIN / PUK pad (qr_modal 3), trust prompt (qr_modal 4) ---- */
static void draw_sim_pill(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char tb[96];
    const char *t = (s->sl_need == 2) ? "SIM 卡已锁死 · 点击输入 PUK" : "SIM 卡已锁定 · 点击输入 PIN";
    int w = gfx_text_width(FONT_UI, 12, gfx_tr_auto(t, tb, sizeof(tb))) + 32;
    if (w > 280) w = 280;
    int x = 160 - w / 2;
    gfx_round_rect(g, x, 386, w, 26, 13, th->warn, 215, RGB(255, 255, 255), 40);
    fit_text_vc(g, FONT_UI, 12, 10, 160, 399, w - 24, t, RGB(255, 255, 255), 255, ALIGN_CENTER);
    gfx_hit_add(g, x - 6, 380, w + 12, 36, ACT_SIMPIN_OPEN, 0);
}

static void draw_simpin_modal(gfx_ctx_t *g, const u60_state_t *s, const ui_nav_t *nv, uint32_t now_ms, const gfx_theme_t *th)
{
    char buf[96], tb[64];
    int puk = (s->sl_need == 2), perm = (s->sl_need == 3);
    int waiting = nv->sp_wait || s->sl_busy;
    gfx_set_offset(g, 0, 0);
    gfx_reset_clip(g);
    gfx_fill_rect(g, 0, 0, GFX_W, GFX_H, RGB(4, 6, 12), 248);
    gfx_hit_clear(g);
    gfx_hit_add(g, 0, 0, GFX_W, GFX_H, ACT_NONE, 0);

    const char *title = perm ? "SIM 卡已永久锁定" :
                        (puk ? (nv->sp_stage ? "设置新的 PIN 码" : "SIM 卡已锁死，输入 PUK 码") : "输入 SIM 卡 PIN 码");
    fit_text_vc(g, FONT_UI, 16, 12, 160, 40, 292, title, perm ? th->bad : th->txt_main, 255, ALIGN_CENTER);

    int left = puk ? s->sl_puk_retries : s->sl_retries;
    if (waiting) {
        fit_text_vc(g, FONT_UI, 12, 10, 160, 64, 292, "正在验证…", th->txt_sub, 245, ALIGN_CENTER);
    } else if (perm) {
        fit_text_vc(g, FONT_UI, 12, 10, 160, 64, 292, "请联系运营商更换 SIM 卡", th->txt_sub, 245, ALIGN_CENTER);
    } else if (puk && nv->sp_stage) {
        fit_text_vc(g, FONT_UI, 12, 10, 160, 64, 292, "4–8 位数字", th->txt_sub, 245, ALIGN_CENTER);
    } else {
        snprintf(buf, sizeof(buf), "%s %d", gfx_tr_auto(puk ? "PUK 剩余次数" : "剩余次数", tb, sizeof(tb)), left);
        gfx_lang_raw(1);
        fit_text_vc(g, FONT_UI, 12, 10, 160, 64, 292, buf, left <= 1 ? th->bad : th->txt_sub, 245, ALIGN_CENTER);
        gfx_lang_raw(0);
    }
    if (perm) {
        gfx_glass_card(g, 110, 420, 100, 34, 17, 0);
        fit_text_vc(g, FONT_UI, 13, 11, 160, 437, 90, "知道了", th->txt_main, 255, ALIGN_CENTER);
        gfx_hit_add(g, 100, 412, 120, 50, ACT_CLOSE_MODAL, 0);
        return;
    }

    int n = (int)strlen(nv->sp_buf);
    int slots = (puk && !nv->sp_stage) ? 8 : (n < 4 ? 4 : (n < 8 ? n + 1 : 8));
    float x0 = 160.0f - (float)(slots - 1) * 12.0f;
    for (int i = 0; i < slots; i++) {
        float cx = x0 + (float)i * 24.0f;
        if (i < n) gfx_disc(g, cx, 94.0f, 5.5f, th->txt_main, 255);
        else gfx_ring_arc(g, cx, 94.0f, 6.0f, 1.4f, 0.0f, 360.0f, th->txt_sub, 160);
    }

    int armed = ms_before(now_ms, nv->sp_arm_until);
    for (int idx = 0; idx < 12; idx++) {
        int col = idx % 3, row = idx / 3;
        int bx = 42 + col * 84, by = 118 + row * 66;
        if (idx == 11) {
            gfx_round_rect(g, bx + 5, by - 1, 58, 58, 29, armed ? th->bad : th->accent, waiting ? 110 : 230, RGB(255, 255, 255), 40);
            fit_text_vc(g, FONT_UI, 14, 11, bx + 34, by + 28, 62, armed ? "确认" : "确定", RGB(255, 255, 255), 255, ALIGN_CENTER);
            gfx_hit_add(g, bx, by, 68, 56, ACT_SIMPIN_OK, 0);
            continue;
        }
        gfx_glass_card(g, bx + 5, by - 1, 58, 58, 29, 0);   /* round keys */
        if (idx == 9) {
            gfx_icon_backspace(g, (float)(bx + 34), (float)(by + 28), n > 0 ? th->txt_main : th->txt_sub, n > 0 ? 250 : 195);
            gfx_hit_add(g, bx, by, 68, 56, ACT_SIMPIN_DEL, 0);
        } else {
            int d = (idx == 10) ? 0 : (idx + 1);
            char ds[4];
            snprintf(ds, sizeof(ds), "%d", d);
            gfx_text_vcenter(g, FONT_NUM, 22, bx + 34, by + 28, ds, th->txt_main, 255, ALIGN_CENTER);
            gfx_hit_add(g, bx, by, 68, 56, ACT_SIMPIN_DIGIT, d);
        }
    }

    if (!puk || nv->sp_stage) {
        fit_text_vc(g, FONT_UI, 13, 11, 46, 396, 180, "开机自动解锁", th->txt_main, 250, ALIGN_LEFT);
        gfx_ios_switch(g, 236, 384, 42, 24, nv->sp_save);
        gfx_hit_add(g, 36, 378, 250, 36, ACT_SIMPIN_SAVE, 0);
    }
    gfx_glass_card(g, 110, 428, 100, 32, 16, 0);
    fit_text_vc(g, FONT_UI, 13, 11, 160, 444, 90, "取消", th->txt_sub, 255, ALIGN_CENTER);
    gfx_hit_add(g, 100, 420, 120, 48, ACT_CLOSE_MODAL, 0);
}

static void draw_simtrust_modal(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)
{
    char buf[96], tb[64];
    gfx_set_offset(g, 0, 0);
    gfx_reset_clip(g);
    gfx_fill_rect(g, 0, 0, GFX_W, GFX_H, RGB(4, 6, 12), 220);
    gfx_hit_clear(g);
    gfx_hit_add(g, 0, 0, GFX_W, GFX_H, ACT_NONE, 0);
    gfx_glass_card(g, 20, 120, 280, 228, 22, 1);
    gfx_icon_badge(g, 140, 136, 40, th->warn, ICON_LOST);
    fit_text_vc(g, FONT_UI, 17, 13, 160, 198, 256, "检测到新的 SIM 卡", th->txt_main, 255, ALIGN_CENTER);
    snprintf(buf, sizeof(buf), "%s %s", gfx_tr_auto("SIM 卡尾号", tb, sizeof(tb)), s->sl_ftail);
    gfx_lang_raw(1);
    fit_text_vc(g, FONT_UI, 13, 11, 160, 222, 256, buf, th->txt_sub, 250, ALIGN_CENTER);
    gfx_lang_raw(0);
    fit_text_vc(g, FONT_UI, 12, 10, 160, 244, 256, "已断开客户端上网", th->bad, 250, ALIGN_CENTER);
    fit_text_vc(g, FONT_UI, 12, 10, 160, 266, 256, "信任后恢复上网，并关闭丢失模式", th->txt_sub, 245, ALIGN_CENTER);
    gfx_glass_card(g, 36, 290, 116, 40, 20, 0);
    fit_text_vc(g, FONT_UI, 14, 11, 94, 310, 104, "暂不", th->txt_sub, 255, ALIGN_CENTER);
    gfx_hit_add(g, 36, 290, 116, 40, ACT_CLOSE_MODAL, 0);
    gfx_round_rect(g, 168, 290, 116, 40, 20, th->accent, 235, RGB(255, 255, 255), 40);
    fit_text_vc(g, FONT_UI, 14, 11, 226, 310, 104, "信任此卡", RGB(255, 255, 255), 255, ALIGN_CENTER);
    gfx_hit_add(g, 168, 290, 116, 40, ACT_SIM_TRUST, 0);
}

"""

SIMLOCK_ACTIONS = r"""    case ACT_SIMPIN_OPEN:
        nv->qr_modal = 3;
        nv->sp_buf[0] = nv->sp_puk[0] = 0;
        nv->sp_stage = 0;
        nv->sp_save = 1;
        nv->sp_arm_until = 0;
        break;
    case ACT_SIMPIN_DIGIT: {
        size_t l = strlen(nv->sp_buf);
        size_t max = (s->sl_need == 2 && !nv->sp_stage) ? 8 : 8;
        if (l < max && !nv->sp_wait) {
            nv->sp_buf[l] = (char)('0' + param);
            nv->sp_buf[l + 1] = 0;
        }
        nv->sp_arm_until = 0;
        break;
    }
    case ACT_SIMPIN_DEL: {
        size_t l = strlen(nv->sp_buf);
        if (l > 0) nv->sp_buf[l - 1] = 0;
        nv->sp_arm_until = 0;
        break;
    }
    case ACT_SIMPIN_SAVE:
        nv->sp_save = !nv->sp_save;
        break;
    case ACT_SIMPIN_OK: {
        char cmd[160];
        size_t l = strlen(nv->sp_buf);
        int puk = (s->sl_need == 2);
        if (nv->sp_wait || s->sl_busy || (s->sl_need != 1 && s->sl_need != 2)) break;
        if (puk && !nv->sp_stage) {
            if (l != 8) { show_toast(nv, "PUK 码为 8 位数字", now_ms); break; }
            snprintf(nv->sp_puk, sizeof(nv->sp_puk), "%s", nv->sp_buf);
            nv->sp_buf[0] = 0;
            nv->sp_stage = 1;
            break;
        }
        if (l < 4) { show_toast(nv, "PIN 码为 4–8 位数字", now_ms); break; }
        int last = puk ? (s->sl_puk_retries <= 1) : (s->sl_retries <= 1);
        if (last && !ms_before(now_ms, nv->sp_arm_until)) {
            nv->sp_arm_until = ms_deadline(now_ms, 4000);
            show_toast(nv, "最后 1 次机会，再点一次确认", now_ms);
            break;
        }
        if (puk)
            snprintf(cmd, sizeof(cmd), "(/usr/sbin/u60-simlock lcd-unblock %s %s %d %d) </dev/null >/dev/null 2>&1 &",
                     nv->sp_puk, nv->sp_buf, nv->sp_save ? 1 : 0, last);
        else
            snprintf(cmd, sizeof(cmd), "(/usr/sbin/u60-simlock lcd-verify %s %d %d) </dev/null >/dev/null 2>&1 &",
                     nv->sp_buf, nv->sp_save ? 1 : 0, last);
        if (system(cmd) < 0) {}
        nv->sp_wait = 1;
        nv->sp_wait_ts = s->sl_msgts;
        nv->sp_wait_since = now_ms;
        nv->sp_arm_until = 0;
        nv->sp_buf[0] = 0;
        break;
    }
    case ACT_SIM_TRUST:
        if (system("(/usr/sbin/u60-simlock trust lcd) </dev/null >/dev/null 2>&1 &") < 0) {}
        nv->qr_modal = 0;
        show_toast(nv, "已信任此卡，正在恢复上网", now_ms);
        break;
"""

SIMLOCK_LOOP = r"""                {   /* SIM lock: result of a PIN / PUK entered on the pad; close the pad once the card is unlocked */
                    if (nv.sp_wait && ((st.sl_msgts != nv.sp_wait_ts && !st.sl_busy) || (uint32_t)(now - nv.sp_wait_since) > 45000u)) {
                        nv.sp_wait = 0;
                        if (!strcmp(st.sl_msg, "ok")) { nv.qr_modal = 0; show_toast(&nv, "SIM 卡已解锁", now); }
                        else if (!strcmp(st.sl_msg, "wrong")) { show_toast(&nv, nv.sp_stage ? "PUK 码错误" : "PIN 码错误", now); nv.sp_stage = 0; }
                        else if (!strcmp(st.sl_msg, "blocked")) { show_toast(&nv, "SIM 卡已锁死，请输入 PUK 码", now); nv.sp_stage = 0; }
                        else show_toast(&nv, "操作失败，请重试", now);
                        dirty = 1;
                    }
                    if (nv.qr_modal == 3 && !nv.sp_wait && st.sl_need == 0) { nv.qr_modal = 0; dirty = 1; }
                    if (nv.qr_modal == 4 && !st.sl_foreign) { nv.qr_modal = 0; dirty = 1; }
                }
"""


def patch_simlock():
    # 18a. files
    for src, dst, mode in (
        ("u60-simlock", "usr/sbin/u60-simlock", 0o755),
        ("u60-simlock.init", "etc/init.d/u60-simlock", 0o755),
    ):
        d = OVERLAY / dst
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LOST_DIR / src, d)
        d.chmod(mode)
    link = OVERLAY / "etc" / "rc.d" / "S98u60-simlock"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to("../init.d/u60-simlock")

    # 18b. u60-ctl simlock <status|pin|bind|trust|untrust> ...
    ctl = OVERLAY / "usr" / "bin" / "u60-ctl"
    s = ctl.read_text(encoding="utf-8")
    if "cmd == 'simlock'" not in s:
        s = _sub1(s, "} else if (cmd == 'wifi-chan-probe') {\n",
                  "} else if (cmd == 'simlock') {\n"
                  "\t// SIM lock (/usr/sbin/u60-simlock): PIN management and SIM binding\n"
                  "\tlet sub = ARGV[1] || 'status';\n"
                  "\tif (index([ 'status', 'pin', 'bind', 'trust', 'untrust' ], sub) < 0) {\n"
                  "\t\tprint('{\"ok\":false,\"error\":\"bad_args\"}\\n');\n"
                  "\t\texit(1);\n"
                  "\t}\n"
                  "\tlet args = map(slice(ARGV, 1, 8), a => sq(a));\n"
                  "\tlet out = sh('/usr/sbin/u60-simlock ' + join(' ', args));\n"
                  "\tprint((out != '' ? out : '{\"ok\":false,\"error\":\"unavailable\"}') + '\\n');\n"
                  "} else if (cmd == 'wifi-chan-probe') {\n", "u60-ctl wifi-chan-probe (simlock)")
        ctl.write_text(s, encoding="utf-8")

    # 18c. u60-api (mobile console)
    api = OVERLAY / "www" / "cgi-bin" / "u60-api"
    s = api.read_text(encoding="utf-8")
    if "simlock_status" not in s:
        s = _sub1(s, "ota_status: 1, lost_status: 1,", "ota_status: 1, lost_status: 1, simlock_status: 1,",
                  "u60-api read-only list (simlock)")
        s = _sub1(s, "} else if (action == 'lost_status') {",
                  "} else if (action == 'simlock_status') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl simlock status'));\n"
                  "} else if (action == 'simlock_pin') {\n"
                  "\tlet op = match('' + (body.op || ''), /^(enable|disable|change|verify|unblock|forget)$/) ? body.op : '';\n"
                  "\tlet dig = (v) => match('' + (v ?? ''), /^[0-9]{4,8}$/) ? ('' + v) : '-';\n"
                  "\trespond(200, sh_json(`/usr/bin/u60-ctl simlock pin ${sq(op)} ${dig(body.a)} ${dig(body.b)} ${body.save ? 1 : 0} ${body.confirm ? 1 : 0}`));\n"
                  "} else if (action == 'simlock_bind') {\n"
                  "\trespond(200, sh_json(`/usr/bin/u60-ctl simlock bind ${body.on ? 'on' : 'off'}`));\n"
                  "} else if (action == 'simlock_trust') {\n"
                  "\trespond(200, sh_json('/usr/bin/u60-ctl simlock trust web'));\n"
                  "} else if (action == 'simlock_untrust') {\n"
                  "\trespond(200, sh_json(`/usr/bin/u60-ctl simlock untrust ${sq(replace('' + (body.iccid || ''), /[^0-9]/g, ''))}`));\n"
                  "} else if (action == 'lost_status') {", "u60-api actions (simlock)")
        api.write_text(s, encoding="utf-8")

    # 18d. /u60/ mobile console: card under Lost Device Alerts
    aj = OVERLAY / "www" / "u60" / "app.js"
    s = aj.read_text(encoding="utf-8")
    if "simlock-card" not in s:
        s = _sub1(s, "'ota_status', 'lost_status',", "'ota_status', 'lost_status', 'simlock_status',", "mobile read-only actions (simlock)")
        s = _sub1(s, "      <section class=\"card\">\n"
                     "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                     "          <h3 class=\"sec-title\" style=\"margin:0;\">充电保护策略</h3>",
                  (LOST_DIR / "mobile-simlock.html").read_text(encoding="utf-8") +
                  "      <section class=\"card\">\n"
                  "        <div class=\"row-between\" style=\"margin-bottom:8px;\">\n"
                  "          <h3 class=\"sec-title\" style=\"margin:0;\">充电保护策略</h3>", "mobile sys card (simlock)")
        s = _sub1(s, "    (function initOta() {\n",
                  (LOST_DIR / "mobile-simlock.js").read_text(encoding="utf-8") + "    (function initOta() {\n",
                  "mobile renderSys handlers (simlock)")
        aj.write_text(s, encoding="utf-8")

    # 18e. LCD
    ns = ROOT / "native-screen"
    sh_ = ns / "include" / "state.h"
    s = sh_.read_text(encoding="utf-8")
    if "sl_need" not in s:
        s = _sub1(s, "    char      lost_note[320];        /* owner's contact note (one line, user text) */\n",
                  "    char      lost_note[320];        /* owner's contact note (one line, user text) */\n" + SIMLOCK_STATE_H.lstrip("\n"),
                  "state.h simlock fields")
        sh_.write_text(s, encoding="utf-8")
    sc = ns / "src" / "state.c"
    s = sc.read_text(encoding="utf-8")
    if "u60-simlock-screen" not in s:
        s = _sub1(s, "    /* lost-device alerts: /tmp/u60-lost-screen (active=, locknote=, note=) */\n",
                  SIMLOCK_STATE_POLL + "    /* lost-device alerts: /tmp/u60-lost-screen (active=, locknote=, note=) */\n", "state_poll simlock")
        sc.write_text(s, encoding="utf-8")

    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "draw_simpin_modal" not in s:
        s = _sub1(s, "    ACT_LOST_CARD,\n",
                  "    ACT_LOST_CARD,\n    ACT_SIMPIN_OPEN,\n    ACT_SIMPIN_DIGIT,\n    ACT_SIMPIN_DEL,\n"
                  "    ACT_SIMPIN_SAVE,\n    ACT_SIMPIN_OK,\n    ACT_SIM_TRUST,\n", "ACT enum (simlock)")
        s = _sub1(s, "    char     sms_del_arm_ids[96];\n",
                  "    char     sms_del_arm_ids[96];\n"
                  "    char     sp_buf[12];        /* SIM PIN pad */\n"
                  "    char     sp_puk[12];\n"
                  "    int      sp_stage;          /* PUK flow: 0 = PUK, 1 = new PIN */\n"
                  "    int      sp_save;\n"
                  "    int      sp_wait;\n"
                  "    long     sp_wait_ts;\n"
                  "    uint32_t sp_wait_since;\n"
                  "    uint32_t sp_arm_until;\n", "ui_nav_t simlock")
        # a card waiting for its PIN / PUK keeps the lock screen on so the pill can be seen
        s = _sub1(s, "#define COVER_ON(st) ((st)->cover_enabled || (st)->lost_active)\n",
                  "#define COVER_ON(st) ((st)->cover_enabled || (st)->lost_active || (st)->sl_need == 1 || (st)->sl_need == 2)\n",
                  "cover macro (simlock)")
        s = _sub1(s, "static int g_lost_pin_fails = 0;\n", SIMLOCK_UI + "static int g_lost_pin_fails = 0;\n", "simlock ui helpers")
        # draw helpers come before draw_cover_screen: move the pill call after them
        s = _sub1(s, "    if (s->lost_note[0] && (s->lost_active || s->lost_locknote)) draw_lost_pill(g, s, th);\n",
                  "    if (s->sl_need == 1 || s->sl_need == 2) draw_sim_pill(g, s, th);\n"
                  "    else if (s->lost_note[0] && (s->lost_active || s->lost_locknote)) draw_lost_pill(g, s, th);\n", "cover pill (simlock)")
        s = _sub1(s, "    if (nv->qr_modal == 2) draw_lost_modal(g, s, th);\n",
                  "    if (nv->qr_modal == 3) draw_simpin_modal(g, s, nv, now_ms, th);\n"
                  "    else if (nv->qr_modal == 4) draw_simtrust_modal(g, s, th);\n"
                  "    else if (nv->qr_modal == 2) draw_lost_modal(g, s, th);\n", "render_frame modal (simlock)")
        s = _sub1(s, "    case ACT_LOST_CARD:\n", SIMLOCK_ACTIONS + "    case ACT_LOST_CARD:\n", "actions (simlock)")
        # the owner unlocks the screen with the PIN: offer to trust an unknown card
        s = _sub1(s, "                    g_lost_pin_fails = 0;\n                    nv->locked = 0;\n",
                  "                    g_lost_pin_fails = 0;\n                    nv->locked = 0;\n"
                  "                    if (s->sl_foreign) nv->qr_modal = 4;\n", "pin ok (simlock)")
        s = _sub1(s, "                    prev_lost = st.lost_active;\n                }\n",
                  "                    prev_lost = st.lost_active;\n                }\n" + SIMLOCK_LOOP, "main loop (simlock)")
        # lock-screen PIN pad: round keys like the SIM pad (68x58 capsules looked lopsided under the glass rim)
        s = _sub1(s, "        gfx_glass_card(g, bx, by, 68, 58, 29, 0);\n",
                  "        gfx_glass_card(g, bx + 3, by - 2, 62, 62, 31, 0);\n", "lock pad round keys")
        um.write_text(s, encoding="utf-8")

    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        for src in [ns / "src" / "ui_main.c", ns / "src" / "state.c"]:
            subprocess.run(["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                            f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], str(src)], check=True)
    print("[OK] SIM lock: u60-simlock service, PIN / PUK pad, SIM binding, web UIs")


# ---------------------------------------------------------------------------
# 19. LCD PIN pads: a rounded backspace glyph (rounded tag outline + soft x)
# ---------------------------------------------------------------------------
BACKSPACE_C = r"""static float bs_seg_dist(float px, float py, float ax, float ay, float bx, float by)
{
    float vx = bx - ax, vy = by - ay, wx = px - ax, wy = py - ay;
    float l2 = vx * vx + vy * vy;
    float t = l2 > 0.0f ? (wx * vx + wy * vy) / l2 : 0.0f;
    if (t < 0.0f) t = 0.0f;
    if (t > 1.0f) t = 1.0f;
    float dx = wx - t * vx, dy = wy - t * vy;
    return sqrtf(dx * dx + dy * dy);
}

void gfx_icon_backspace(gfx_ctx_t *g, float cx, float cy, gfx_col_t col, int alpha)
{
    /* Rounded backspace tag: every corner filleted with a quadratic curve, drawn as one
     * anti-aliased stroke (distance to the outline per pixel, so joins never double up),
     * plus an x with round ends. */
    const float vx[5] = { cx - 10.5f, cx - 4.2f, cx + 10.5f, cx + 10.5f, cx - 4.2f };
    const float vy[5] = { cy,         cy - 7.0f, cy - 7.0f,  cy + 7.0f,  cy + 7.0f };
    const float rr[5] = { 2.8f, 2.6f, 3.6f, 3.6f, 2.6f };
    float lx[64], ly[64];
    int n = 0;
    for (int i = 0; i < 5; i++) {
        int a = (i + 4) % 5, b = (i + 1) % 5;
        float ax = vx[a] - vx[i], ay = vy[a] - vy[i], bx = vx[b] - vx[i], by = vy[b] - vy[i];
        float la = sqrtf(ax * ax + ay * ay), lb = sqrtf(bx * bx + by * by);
        float sx = vx[i] + ax / la * rr[i], sy = vy[i] + ay / la * rr[i];
        float ex = vx[i] + bx / lb * rr[i], ey = vy[i] + by / lb * rr[i];
        for (int k = 0; k <= 6; k++) {
            float t = (float)k / 6.0f, u = 1.0f - t;
            lx[n] = u * u * sx + 2.0f * u * t * vx[i] + t * t * ex;
            ly[n] = u * u * sy + 2.0f * u * t * vy[i] + t * t * ey;
            n++;
        }
    }
    const float half = 0.82f;            /* outline half width */
    const float xc = cx + 3.0f, d = 2.9f, xhalf = 0.9f;
    int x0 = (int)floorf(cx - 13.0f) + g->ox, x1 = (int)ceilf(cx + 13.0f) + g->ox;
    int y0 = (int)floorf(cy - 10.0f) + g->oy, y1 = (int)ceilf(cy + 10.0f) + g->oy;
    for (int py = y0; py <= y1; py++) {
        if (py < g->clip_y0 || py >= g->clip_y1) continue;
        for (int px = x0; px <= x1; px++) {
            if (px < g->clip_x0 || px >= g->clip_x1) continue;
            float fx = (float)(px - g->ox) + 0.5f, fy = (float)(py - g->oy) + 0.5f;
            float dm = 99.0f;
            for (int k = 0; k < n; k++) {
                float dd = bs_seg_dist(fx, fy, lx[k], ly[k], lx[(k + 1) % n], ly[(k + 1) % n]);
                if (dd < dm) dm = dd;
            }
            float cov = half + 0.5f - dm;
            float d1 = bs_seg_dist(fx, fy, xc - d, cy - d, xc + d, cy + d);
            float d2 = bs_seg_dist(fx, fy, xc + d, cy - d, xc - d, cy + d);
            float cx2 = xhalf + 0.5f - (d1 < d2 ? d1 : d2);
            if (cx2 > cov) cov = cx2;
            if (cov <= 0.0f) continue;
            if (cov > 1.0f) cov = 1.0f;
            blend_px(g, px, py, col, (int)((float)alpha * cov));
        }
    }
}
"""


def patch_keypad_glyph():
    gf = ROOT / "native-screen" / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "Rounded backspace tag" in s:
        return
    i = s.index("void gfx_icon_backspace(gfx_ctx_t *g, float cx, float cy, gfx_col_t col, int alpha)\n{")
    j = s.index("\n}\n", i) + 3
    s = s[:i] + BACKSPACE_C + s[j:]
    gf.write_text(s, encoding="utf-8")
    print("[OK] LCD PIN pads: rounded backspace glyph")


# ---------------------------------------------------------------------------
# 21. Lock screen: with the screen PIN on (or lost mode), a notification cannot be deleted
#     from the lock screen; the swipe shows a grey "locked" cue and asks to unlock first.
# ---------------------------------------------------------------------------
def patch_cover_locked_delete():
    um = ROOT / "native-screen" / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "请先解锁再删除通知" in s:
        return
    s = _sub1(s, "    if (dx < -34) {\n        /* Swipe LEFT -> Delete current notification */\n",
              "    if (dx < -34 && LOCK_ON(s)) {\n"
              "        /* screen PIN on: the lock screen must not change the inbox */\n"
              "        show_toast(nv, \"请先解锁再删除通知\", now_ms);\n"
              "    } else if (dx < -34) {\n        /* Swipe LEFT -> Delete current notification */\n",
              "cover swipe delete (locked)")
    s = _sub1(s, "        if (card_dx < -22) {\n"
                 "            gfx_round_rect(g, 232, 316, 74, 42, 12, th->bad, 215, RGB(255, 255, 255), 40);\n"
                 "            gfx_text_vcenter(g, FONT_UI, 11, 269, 337, \"松手删除\", RGB(255, 255, 255), 255, ALIGN_CENTER);\n",
              "        if (card_dx < -22 && LOCK_ON(s)) {\n"
              "            gfx_round_rect(g, 232, 316, 74, 42, 12, RGB(100, 116, 139), 215, RGB(255, 255, 255), 40);\n"
              "            gfx_text_vcenter(g, FONT_UI, 11, 269, 337, \"需先解锁\", RGB(255, 255, 255), 255, ALIGN_CENTER);\n"
              "        } else if (card_dx < -22) {\n"
              "            gfx_round_rect(g, 232, 316, 74, 42, 12, th->bad, 215, RGB(255, 255, 255), 40);\n"
              "            gfx_text_vcenter(g, FONT_UI, 11, 269, 337, \"松手删除\", RGB(255, 255, 255), 255, ALIGN_CENTER);\n",
              "cover delete cue (locked)")
    um.write_text(s, encoding="utf-8")
    print("[OK] Lock screen: notifications cannot be deleted while the screen PIN is on")


# ---------------------------------------------------------------------------
# 22. DHCP right after boot: dnsmasq's init skips the DHCP range of an interface whose device is
#     still down (br-lan has no member until Wi-Fi joins it) or where a probe saw another DHCP
#     server, and only an interface event brings it back. Seen on a device: dnsmasq restarted
#     four times without "DHCP, IP range", Wi-Fi clients sent DHCPDISCOVER for minutes with no
#     answer. The LAN is the device's own network, so force the DHCP server on (fresh installs:
#     /etc/config/dhcp; upgrades keep their dhcp config, so a uci-defaults script sets it once).
# ---------------------------------------------------------------------------
DHCP_FORCE_UCI = """#!/bin/sh
# U60 Pro: serve DHCP on the LAN as soon as dnsmasq starts (br-lan may still be without members)
if uci -q get dhcp.lan >/dev/null && [ "$(uci -q get dhcp.lan.force)" != "1" ]; then
	uci set dhcp.lan.force='1'
	uci commit dhcp
fi
exit 0
"""


def patch_dhcp_force():
    dh = OVERLAY / "etc" / "config" / "dhcp"
    s = dh.read_text(encoding="utf-8")
    if "option force '1'" not in s:
        s = _sub1(s, "config dhcp 'lan'\n\toption interface 'lan'\n",
                  "config dhcp 'lan'\n\toption interface 'lan'\n\toption force '1'\n", "dhcp lan force")
        dh.write_text(s, encoding="utf-8")
    ud = OVERLAY / "etc" / "uci-defaults" / "90-u60-dhcp-force"
    ud.parent.mkdir(parents=True, exist_ok=True)
    ud.write_text(DHCP_FORCE_UCI, encoding="utf-8")
    ud.chmod(0o755)
    print("[OK] DHCP: dnsmasq serves the LAN right after boot (dhcp.lan.force=1)")


# ---------------------------------------------------------------------------
# 23. LCD UI styles: iOS / Google / Nothing, each with a glass toggle (themes 71..76).
#     The palettes and wallpapers are EXT_THEMES rows (section 11); this section makes the
#     shared components follow the style: Nothing draws FONT_NUM digits as a 5x7 dot matrix,
#     dotted bars and dotted rings; Google gets wavy progress bars, Material switches and
#     rounder cards; iOS gets green switches. The Display page gets a "UI style" card
#     (Classic / iOS / Google / Nothing + glass switch); the theme grid lists only the
#     classic themes. Defaults: LCD language English, and a one-time switch to the
#     Google (glass) style on the first boot of this firmware (plus English on devices that
#     never had the earlier English + iOS switch).
# ---------------------------------------------------------------------------
UI_STYLE_FIRST = 64 + 7          # 71
UI_STYLE_DEFAULT_THEME = UI_STYLE_FIRST + 3   # Google · glass

UI_STYLE_HELPERS_C = f'''#define UI_STYLE_FIRST {UI_STYLE_FIRST}
/* 0 classic, 1 iOS, 2 Google, 3 Nothing */
static inline int ui_style_of(int t) {{ return (t >= UI_STYLE_FIRST && t < UI_STYLE_FIRST + 6) ? 1 + (t - UI_STYLE_FIRST) / 2 : 0; }}
static inline int ui_glass_of(int t) {{ return t == GLASS_THEME_ID || (ui_style_of(t) && ((t - UI_STYLE_FIRST) & 1)); }}
static int g_ui_style = 0;
'''

UI_DOT_GLYPH_C = r'''
/* ---- Nothing style: FONT_NUM digits as a 5x7 dot matrix ---- */
static const char DOT_CHARS[] = "0123456789.:-%+/G";
static const uint8_t DOT_ROWS[17][7] = {
    {0x0E,0x11,0x13,0x15,0x19,0x11,0x0E}, {0x04,0x0C,0x04,0x04,0x04,0x04,0x0E},
    {0x0E,0x11,0x01,0x02,0x04,0x08,0x1F}, {0x1E,0x01,0x01,0x0E,0x01,0x01,0x1E},
    {0x02,0x06,0x0A,0x12,0x1F,0x02,0x02}, {0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E},
    {0x06,0x08,0x10,0x1E,0x11,0x11,0x0E}, {0x1F,0x01,0x02,0x04,0x08,0x08,0x08},
    {0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E}, {0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C},
    {0,0,0,0,0,0,1}, {0,0,1,0,1,0,0}, {0,0,0,0x07,0,0,0},
    {0x19,0x1A,0x02,0x04,0x08,0x0B,0x13}, {0,0x04,0x04,0x1F,0x04,0x04,0}, {0x01,0x01,0x02,0x04,0x08,0x10,0x10},
    {0x0E,0x11,0x10,0x17,0x11,0x11,0x0F},
};
static const uint8_t DOT_COLS[17] = {5,5,5,5,5,5,5,5,5,5,1,1,3,5,5,5,5};
static glyph_entry_t g_dot_cache[97][17];

static const glyph_entry_t *dot_glyph(int size_px, uint32_t cp)
{
    if (cp > 0x7f) return NULL;
    const char *hit = strchr(DOT_CHARS, (int)cp);
    if (!hit || !cp) return NULL;
    int k = (int)(hit - DOT_CHARS);
    glyph_entry_t *e = &g_dot_cache[size_px][k];
    if (e->alpha) return e;
    int cols = DOT_COLS[k];
    float pitch_y = (float)size_px * 0.70f / 7.0f;
    float pitch_x = (float)size_px * 0.094f;
    float r = (pitch_x < pitch_y ? pitch_x : pitch_y) * 0.44f;
    int w = (int)ceilf((float)cols * pitch_x), h = (int)ceilf(7.0f * pitch_y);
    uint8_t *a = calloc((size_t)(w * h), 1);
    if (!a) return NULL;
    for (int y = 0; y < h; y++) {
        int row = (int)((float)y / pitch_y);
        if (row > 6) row = 6;
        for (int x = 0; x < w; x++) {
            int col = (int)((float)x / pitch_x);
            if (col >= cols) col = cols - 1;
            if (!((DOT_ROWS[k][row] >> (cols - 1 - col)) & 1)) continue;
            float dx = (float)x + 0.5f - ((float)col + 0.5f) * pitch_x;
            float dy = (float)y + 0.5f - ((float)row + 0.5f) * pitch_y;
            float v = (r + 0.5f - sqrtf(dx * dx + dy * dy)) * 255.0f;
            a[y * w + x] = (uint8_t)(v < 0.0f ? 0 : (v > 255.0f ? 255 : v));
        }
    }
    e->key_cp = cp; e->font_id = FONT_NUM; e->size_px = (uint8_t)size_px;
    e->left = 0; e->top = (int16_t)h; e->w = (uint16_t)w; e->h = (uint16_t)h;
    e->advance = (int16_t)lroundf((float)(cols + 1) * pitch_x);
    e->alpha = a; e->used_seq = 1;
    return e;
}

'''

UI_SWITCH_C = r'''
/* Google (Material 3) and Nothing switches */
static void ui_style_switch(gfx_ctx_t *g, int x, int y, int w, int h, int on, const gfx_theme_t *th)
{
    int rad = h / 2;
    float ky = (float)y + (float)h * 0.5f;
    if (g_ui_style == 2) {
        if (on) gfx_round_rect(g, x, y, w, h, rad, th->accent, 250, 0, 0);
        else    gfx_round_rect(g, x, y, w, h, rad, RGB(50, 54, 62), 255, RGB(142, 144, 153), 220);
        float kr = on ? (float)(h - 6) * 0.5f : (float)(h - 12) * 0.5f;
        float kx = on ? (float)(x + w) - (float)h * 0.5f : (float)x + (float)h * 0.5f;
        gfx_disc(g, kx, ky, kr, on ? RGB(255, 255, 255) : RGB(142, 144, 153), 255);
        if (on) {
            gfx_line_aa(g, kx - kr * 0.42f, ky + kr * 0.02f, kx - kr * 0.08f, ky + kr * 0.36f, 1.8f, th->accent, 255);
            gfx_line_aa(g, kx - kr * 0.08f, ky + kr * 0.36f, kx + kr * 0.46f, ky - kr * 0.34f, 1.8f, th->accent, 255);
        }
    } else {
        gfx_round_rect(g, x, y, w, h, rad, on ? RGB(255, 255, 255) : RGB(46, 46, 46), 255,
                       RGB(255, 255, 255), on ? 0 : 40);
        float kr = (float)(h - 6) * 0.5f;
        float kx = on ? (float)(x + w) - kr - 3.0f : (float)x + kr + 3.0f;
        gfx_disc(g, kx, ky, kr, on ? RGB(0, 0, 0) : RGB(150, 150, 150), 255);
        if (on) gfx_disc(g, kx, ky, kr * 0.34f, RGB(215, 25, 33), 255);
    }
}

'''

UI_BAR_C = r'''
    if (g_ui_style == 2 && h >= 3 && h <= 14 && w >= 40) {
        /* Material 3 wavy progress: wave up to the value, flat track after a gap */
        int fw = (w * pct) / 100;
        float th_l = (float)h * 0.62f; if (th_l < 2.4f) th_l = 2.4f;
        float amp = (float)h * 0.42f, cy = (float)y + (float)h * 0.5f, wl = 13.0f;
        if (fw + 6 < w) gfx_line_aa(g, (float)(x + fw + 6), cy, (float)(x + w) - th_l * 0.5f, cy, th_l, track_c, track_a > 90 ? track_a : 90);
        gfx_disc(g, (float)(x + w) - th_l * 0.5f, cy, th_l * 0.5f, fg, 245);
        float px0 = (float)x + th_l * 0.5f, py0 = cy;
        for (float xx = px0 + 1.0f; xx <= (float)(x + fw); xx += 1.0f) {
            float yy = cy + amp * sinf((xx - (float)x) * 6.2832f / wl);
            gfx_line_aa(g, px0, py0, xx, yy, th_l, fg, 245);
            px0 = xx; py0 = yy;
        }
        return;
    }
    if (g_ui_style == 3 && h >= 3 && w >= 24) {
        /* Nothing: a row of dots */
        float d = (float)h, step = d * 1.55f;
        int n = (int)(((float)w - d) / step) + 1, on_n = (n * pct + 50) / 100;
        for (int i = 0; i < n; i++)
            gfx_disc(g, (float)x + d * 0.5f + (float)i * step, (float)y + d * 0.5f, d * 0.5f,
                     i < on_n ? fg : track_c, i < on_n ? 245 : (track_a > 60 ? track_a : 60));
        return;
    }
'''

UI_RING_C = r'''
    if (g_ui_style == 3) {
        /* Nothing: a ring of dots */
        float r_mid = r_outer - thickness * 0.5f, dr = thickness * 0.42f;
        if (dr < 1.4f) dr = 1.4f;
        int n = (int)(6.2832f * r_mid / (dr * 3.2f));
        if (n < 12) n = 12;
        int on_n = (n * pct + 50) / 100;
        for (int i = 0; i < n; i++) {
            float a = (float)i * 6.2832f / (float)n;
            gfx_disc(g, cx + sinf(a) * r_mid, cy - cosf(a) * r_mid, dr,
                     i < on_n ? col : RGB(255, 255, 255), i < on_n ? 245 : 46);
        }
        return;
    }
'''

UI_STYLE_CARD_C = r'''    /* 4a. UI style: Classic / iOS / Google / Nothing, glass switch for the three styles */
    {
        int st_cur = (s->theme_idx >= UI_STYLE_FIRST_ID && s->theme_idx < UI_STYLE_FIRST_ID + 6)
                     ? 1 + (s->theme_idx - UI_STYLE_FIRST_ID) / 2 : 0;
        int gl_cur = st_cur ? ((s->theme_idx - UI_STYLE_FIRST_ID) & 1) : 1;
        int st_h = st_cur ? 222 : 80;
        gfx_glass_card(g, 10, y, 300, st_h, 16, 0);
        gfx_text_vcenter(g, FONT_UI, 13, 22, y + 22, "界面风格", th->txt_main, 255, ALIGN_LEFT);
        static const char *st_lbls[4] = { "经典", "iOS", "Google", "Nothing" };
        for (int si = 0; si < 4; si++) {
            int sx = 20 + si * 70, sy = y + 40;
            int son = (st_cur == si);
            int tgt = si ? UI_STYLE_FIRST_ID + (si - 1) * 2 + gl_cur : (st_cur ? 70 : s->theme_idx);
            gfx_round_rect(g, sx, sy, 64, 28, 10, son ? th->accent : RGB(255, 255, 255), son ? 230 : 22,
                           RGB(255, 255, 255), 32);
            fit_text_vc(g, FONT_UI, 12, 10, sx + 32, sy + 14, 58, st_lbls[si],
                        son ? RGB(255, 255, 255) : th->txt_sub, 255, ALIGN_CENTER);
            gfx_hit_add(g, sx, sy, 64, 28, ACT_THEME_SET, tgt);
        }
        if (st_cur) {
            int gy = y + 78;
            gfx_text_vcenter(g, FONT_UI, 13, 22, gy + 16, "玻璃效果", th->txt_main, 255, ALIGN_LEFT);
            gfx_ios_switch(g, 262, gy + 5, 38, 22, gl_cur);
            gfx_hit_add(g, 164, gy, 146, 32, ACT_THEME_SET, UI_STYLE_FIRST_ID + (st_cur - 1) * 2 + !gl_cur);
            gy += 36;
            int bz = gfx_bezel_black_get();
            gfx_text_vcenter(g, FONT_UI, 13, 22, gy + 16, "融合屏幕黑边", th->txt_main, 255, ALIGN_LEFT);
            gfx_ios_switch(g, 262, gy + 5, 38, 22, bz);
            gfx_hit_add(g, 164, gy, 146, 32, ACT_BEZEL_TOGGLE, 0);
            gy += 36;
            gfx_text_vcenter(g, FONT_UI, 13, 22, gy + 16, "锁屏时钟", th->txt_main, 255, ALIGN_LEFT);
            static const char *ck_lbls[5] = { "默认", "双行", "单行", "错位", "表盘" };
            int ck = sty_clock_kind();
            for (int ci = 0; ci < 5; ci++) {
                int cx = 20 + ci * 56, cy = gy + 32;
                gfx_round_rect(g, cx, cy, 52, 30, 10, ci == ck ? th->accent : RGB(255, 255, 255), ci == ck ? 230 : 22,
                               RGB(255, 255, 255), 32);
                fit_text_vc(g, FONT_UI, 12, 10, cx + 26, cy + 15, 48, ck_lbls[ci],
                            ci == ck ? RGB(255, 255, 255) : th->txt_sub, 255, ALIGN_CENTER);
                gfx_hit_add(g, cx, cy, 52, 30, ACT_CLOCK_STYLE, ci);
            }
        }
        y += st_h + 8;
        if (st_cur) goto ui_style_skip_grid;
    }

'''


def patch_ui_styles():
    ns = ROOT / "native-screen"
    gf = ns / "src" / "gfx.c"
    s = gf.read_text(encoding="utf-8")
    if "dot_glyph" not in s:
        s = _sub1(s, "static const glyph_entry_t *get_glyph(int font_id, int size_px, uint32_t cp)\n{\n",
                  UI_DOT_GLYPH_C.lstrip("\n") +
                  "static const glyph_entry_t *get_glyph(int font_id, int size_px, uint32_t cp)\n{\n", "get_glyph head")
        s = _sub1(s, "    if (size_px > 96) size_px = 96;\n\n    int eff_font = (font_id == FONT_NUM) ? FONT_NUM : FONT_UI;\n",
                  "    if (size_px > 96) size_px = 96;\n\n"
                  "    if (font_id == FONT_NUM && g_ui_style == 3 && size_px >= 22) {\n"
                  "        const glyph_entry_t *dg = dot_glyph(size_px, cp);\n"
                  "        if (dg) return dg;\n    }\n"
                  "    int eff_font = (font_id == FONT_NUM) ? FONT_NUM : FONT_UI;\n", "get_glyph dots")
        s = _sub1(s, "    theme_remap_setup(g->active_theme);\n",
                  "    theme_remap_setup(g->active_theme);\n    g_ui_style = ui_style_of(g->active_theme);\n", "wallpaper style")
        # rounder cards: Google +50 %, Nothing +25 %
        s = _sub1(s, "    int ox = x + g->ox, oy = y + g->oy;\n    if (rad * 2 > w) rad = w / 2;\n    if (rad * 2 > h) rad = h / 2;\n\n"
                     "    int x0 = ox < g->clip_x0 ? g->clip_x0 : ox;\n",
                  "    int ox = x + g->ox, oy = y + g->oy;\n"
                  "    if (g_ui_style == 2) rad = rad * 3 / 2;\n    else if (g_ui_style == 3) rad = rad * 5 / 4;\n"
                  "    if (rad * 2 > w) rad = w / 2;\n    if (rad * 2 > h) rad = h / 2;\n\n"
                  "    int x0 = ox < g->clip_x0 ? g->clip_x0 : ox;\n", "glass card radius")
        s = _sub1(s, "void gfx_ios_switch(gfx_ctx_t *g, int x, int y, int w, int h, int on)\n{\n",
                  UI_SWITCH_C.lstrip("\n") + "void gfx_ios_switch(gfx_ctx_t *g, int x, int y, int w, int h, int on)\n{\n",
                  "switch helper")
        s = _sub1(s, "    gfx_col_t on_col = (g->active_theme < BUILTIN_THEME_CNT) ? RGB(59, 130, 246) : th->accent;\n",
                  "    if (g_ui_style >= 2 && !busy) { ui_style_switch(g, x, y, w, h, on, th); return; }\n"
                  "    gfx_col_t on_col = (g->active_theme < BUILTIN_THEME_CNT) ? RGB(59, 130, 246) : th->accent;\n"
                  "    if (g_ui_style == 1) on_col = RGB(52, 199, 89);\n", "ios switch style")
        s = _sub1(s, "    if (pct < 0) pct = 0;\n    if (pct > 100) pct = 100;\n    int r = h / 2;\n    gfx_round_rect(g, x, y, w, h, r, track_c, track_a, 0, 0);\n",
                  "    if (pct < 0) pct = 0;\n    if (pct > 100) pct = 100;\n" + UI_BAR_C.lstrip("\n") +
                  "    int r = h / 2;\n    gfx_round_rect(g, x, y, w, h, r, track_c, track_a, 0, 0);\n", "gfx_bar style")
        s = _sub1(s, "    if (pct < 4) pct = 4;\n    if (pct > 100) pct = 100;\n    float sweep = (float)pct * 3.6f;\n",
                  "    if (pct < 4) pct = 4;\n    if (pct > 100) pct = 100;\n" + UI_RING_C.lstrip("\n") +
                  "    float sweep = (float)pct * 3.6f;\n", "glow ring style")
        gf.write_text(s, encoding="utf-8")

    # icon badges: shape / colours adjustable per call (style layouts)
    s = gf.read_text(encoding="utf-8")
    if "gfx_badge_rad" not in s:
        s = _sub1(s, "void gfx_icon_badge(gfx_ctx_t *g, int x, int y, int sz, gfx_col_t bg, int icon_type)\n{\n"
                     "    gfx_round_rect(g, x, y, sz, sz, 8, bg, 245, RGB(255, 255, 255), 35);\n",
                  "int gfx_badge_rad = 8, gfx_badge_bg_a = 245, gfx_badge_brd_a = 35;\n"
                  "gfx_col_t gfx_badge_fg = RGB(255, 255, 255);\n"
                  "void gfx_icon_badge(gfx_ctx_t *g, int x, int y, int sz, gfx_col_t bg, int icon_type)\n{\n"
                  "    gfx_round_rect(g, x, y, sz, sz, gfx_badge_rad, bg, gfx_badge_bg_a, RGB(255, 255, 255), gfx_badge_brd_a);\n",
                  "icon badge params")
        s = _sub1(s, "    float cy = (float)y + (float)sz * 0.5f;\n    gfx_col_t w = RGB(255, 255, 255);\n\n    switch (icon_type) {\n",
                  "    float cy = (float)y + (float)sz * 0.5f;\n    gfx_col_t w = gfx_badge_fg;\n\n    switch (icon_type) {\n",
                  "icon badge fg")
        gf.write_text(s, encoding="utf-8")
    gh = ns / "include" / "gfx.h"
    s = gh.read_text(encoding="utf-8")
    if "gfx_badge_rad" not in s:
        s = _sub1(s, "void gfx_icon_badge(gfx_ctx_t *g, int x, int y, int sz, gfx_col_t bg, int icon_type);\n",
                  "void gfx_icon_badge(gfx_ctx_t *g, int x, int y, int sz, gfx_col_t bg, int icon_type);\n"
                  "extern int gfx_badge_rad, gfx_badge_bg_a, gfx_badge_brd_a;\nextern gfx_col_t gfx_badge_fg;\n"
                  "int gfx_bezel_black_get(void);\nvoid gfx_bezel_black_set(int on);\n",
                  "gfx.h badge params")
        gh.write_text(s, encoding="utf-8")

    # page layouts per style (custom-u60/u60_styles.h)
    (ns / "include" / "u60_styles.h").write_text((CUSTOM_DIR / "u60_styles.h").read_text(encoding="utf-8"), encoding="utf-8")
    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if '#include "u60_styles.h"' not in s:
        s = _sub1(s, "static void draw_cover_screen(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)\n{\n",
                  '#include "u60_styles.h"\n\n'
                  "static void draw_cover_screen(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int card_dx, const gfx_theme_t *th)\n{\n"
                  "    if (sty_draw_cover(g, nv, s, card_dx, th)) return;\n", "style cover")
        s = _sub1(s, "                            uint32_t now_ms, const gfx_theme_t *th)\n{\n    char hm[16], date_s[40], buf[96];\n"
                     "    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));\n    int base_oy = g->oy;\n    int vis_h = GFX_H + base_oy;\n",
                  "                            uint32_t now_ms, const gfx_theme_t *th)\n{\n"
                  "    if (sty_draw_shade(g, nv, s, now_ms, th)) return;\n    char hm[16], date_s[40], buf[96];\n"
                  "    fmt_clock(hm, sizeof(hm), date_s, sizeof(date_s));\n    int base_oy = g->oy;\n    int vis_h = GFX_H + base_oy;\n",
                  "style shade")
        s = _sub1(s, "static void draw_page_home(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{\n",
                  "static void draw_page_home(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{\n"
                  "    if (sty_draw_home(g, s, th)) return;\n", "style home")
        s = _sub1(s, "static void draw_page_network(gfx_ctx_t *g, const u60_state_t *s, const ui_nav_t *nv,\n",
                  "static void draw_page_network_classic(gfx_ctx_t *g, const u60_state_t *s, const ui_nav_t *nv,\n                                      uint32_t now_ms, const gfx_theme_t *th);\n"
                  "static void draw_page_network(gfx_ctx_t *g, const u60_state_t *s, const ui_nav_t *nv,\n"
                  "                              uint32_t now_ms, const gfx_theme_t *th)\n{\n"
                  "    if (sty_draw_network(g, s, th)) return;\n    draw_page_network_classic(g, s, nv, now_ms, th);\n}\n\n"
                  "static void draw_page_network_classic(gfx_ctx_t *g, const u60_state_t *s, const ui_nav_t *nv,\n", "style network")
        s = _sub1(s, "static int draw_sub_settings(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{\n",
                  "static int draw_sub_settings(gfx_ctx_t *g, const u60_state_t *s, const gfx_theme_t *th)\n{\n"
                  "    { int sy = sty_draw_settings(g, s, th); if (sy >= 0) return sy; }\n", "style settings")
        s = _sub1(s, "                            int right_act, const gfx_theme_t *th)\n{\n"
                     "    gfx_round_rect(g, 10, 32, 66, 28, 14, RGB(255, 255, 255), 24, RGB(255, 255, 255), 36);\n",
                  "                            int right_act, const gfx_theme_t *th)\n{\n"
                  "    if (sty_draw_sub_header(g, title, right_tag, right_act, th)) return;\n"
                  "    gfx_round_rect(g, 10, 32, 66, 28, 14, RGB(255, 255, 255), 24, RGB(255, 255, 255), 36);\n",
                  "style sub header")
        um.write_text(s, encoding="utf-8")

    um = ns / "src" / "ui_main.c"
    s = um.read_text(encoding="utf-8")
    if "ui_style_skip_grid" not in s:
        nb = 4 + len(EXT_THEMES)
        s = _sub1(s, "    /* 4. Theme Picker Card (Built-in + Custom Themes synced from LuCI Theme Studio) */\n"
                     "    int t_cnt = gfx_theme_count();\n    int t_rows = (t_cnt + 1) / 2;\n",
                  f"#define UI_STYLE_FIRST_ID {UI_STYLE_FIRST}\n" + UI_STYLE_CARD_C +
                  "    /* 4. Theme Picker Card (Built-in + Custom Themes synced from LuCI Theme Studio) */\n"
                  "    int t_cnt = gfx_theme_count();\n    int t_rows = (t_cnt - 6 + 1) / 2;\n", "style card")
        s = _sub1(s, "    for (int i = 0; i < t_cnt; i++) {\n        int col = i % 2, row = i / 2;\n"
                     "        int bx = 20 + col * 144, by = y + 40 + row * 34;\n        int tix = gfx_theme_nth(i);\n",
                  "    for (int i = 0, k = 0; i < t_cnt; i++) {\n        int tix = gfx_theme_nth(i);\n"
                  "        if (tix >= UI_STYLE_FIRST_ID && tix < UI_STYLE_FIRST_ID + 6) continue;\n"
                  "        int col = k % 2, row = k / 2;\n        k++;\n"
                  "        int bx = 20 + col * 144, by = y + 40 + row * 34;\n", "theme grid skip styles")
        s = _sub1(s, "        gfx_hit_add(g, bx, by, 136, 28, ACT_THEME_SET, tix);\n    }\n    y += t_card_h + 8;\n",
                  "        gfx_hit_add(g, bx, by, 136, 28, ACT_THEME_SET, tix);\n    }\n    y += t_card_h + 8;\nui_style_skip_grid:\n",
                  "theme grid end")
        # "当前主题：Google · 锁屏同步" is longer than the old short names: shrink before the chevron
        s = _sub1(s, '    gfx_text_vcenter(g, FONT_UI, 12, 114, 113, buf, th->txt_muted, 255, ALIGN_LEFT);\n',
                  '    fit_text_vc(g, FONT_UI, 12, 10, 114, 113, 168, buf, th->txt_muted, 255, ALIGN_LEFT);\n', "settings theme line")
        um.write_text(s, encoding="utf-8")

    # product certification page (tap the CMIIT row in settings, any style) and the
    # shade brightness drag zone following the slider of the active style
    s = um.read_text(encoding="utf-8")
    if "SUB_CERT" not in s:
        s = _sub1(s, "    SUB_GUEST      = 82,\n", "    SUB_GUEST      = 82,\n    SUB_CERT       = 83,\n", "sub cert enum")
        s = _sub1(s, "    ACT_UNIT_TOGGLE,\n", "    ACT_UNIT_TOGGLE,\n    ACT_BEZEL_TOGGLE,\n", "bezel act enum")
        s = _sub1(s, "    case ACT_UNIT_TOGGLE:\n", "    case ACT_BEZEL_TOGGLE:\n        gfx_bezel_black_set(!gfx_bezel_black_get());\n        break;\n"
                  "    case ACT_UNIT_TOGGLE:\n", "bezel act handler")
        s = _sub1(s, '    case SUB_GUEST:     title = "访客 Wi-Fi"; break;\n',
                  '    case SUB_GUEST:     title = "访客 Wi-Fi"; break;\n    case SUB_CERT:      title = "产品认证"; break;\n', "sub cert title")
        s = _sub1(s, "    case SUB_GUEST:      end_y = ex_draw_sub_guest(g, now_ms, th); break;\n",
                  "    case SUB_GUEST:      end_y = ex_draw_sub_guest(g, now_ms, th); break;\n"
                  "    case SUB_CERT:       end_y = sty_draw_sub_cert(g, th); break;\n", "sub cert body")
        s = _sub1(s, '    gfx_text_vcenter(g, FONT_UI, 11, 160, 452, "产品认证 · CMIIT ID: 24C4401A9361",\n'
                     '                     th->txt_muted, 235, ALIGN_CENTER);\n',
                  '    gfx_text_vcenter(g, FONT_UI, 11, 160, 452, "产品认证 · CMIIT ID: 24C4401A9361",\n'
                  '                     th->txt_muted, 235, ALIGN_CENTER);\n'
                  '    gfx_hit_add(g, 10, 374, 300, 92, ACT_OPEN_SUB, SUB_CERT);\n', "classic cert tap")
        s = _sub1(s, "                    ty >= 96 && ty <= 148 && tx >= 14 && tx <= 306) {\n",
                  "                    ty >= g_shade_br_y0 && ty <= g_shade_br_y1 && tx >= g_shade_br_x0 && tx <= g_shade_br_x1) {\n",
                  "shade brightness zone")
        um.write_text(s, encoding="utf-8")

    # LCD language: English when the device has never chosen one
    s = gf.read_text(encoding="utf-8")
    if "never chosen" not in s:
        s = _sub1(s, "            if (fscanf(fp, \"%d\", &v) == 1 && v >= 0 && v <= 2) g_lcd_lang = v;\n            fclose(fp);\n        }\n",
                  "            if (fscanf(fp, \"%d\", &v) == 1 && v >= 0 && v <= 2) g_lcd_lang = v;\n            fclose(fp);\n"
                  "        } else {\n            g_lcd_lang = 2;   /* never chosen: English */\n        }\n", "lang default")
        gf.write_text(s, encoding="utf-8")

    # keep the LCD language across upgrades, and one-time defaults: English + Google (glass)
    inst = ROOT / "boot-takeover" / "u60-install.sh.in"
    s = inst.read_text(encoding="utf-8")
    if "etc/u60-screen-lang" not in s:
        s = _sub1(s, "\t\tetc/config/uhttpd \\\n", "\t\tetc/config/uhttpd \\\n\t\tetc/u60-screen-lang \\\n", "keep screen lang")
        inst.write_text(s, encoding="utf-8")
    if "etc/u60-screen-clock" not in s:
        s = _sub1(s, "\t\tetc/u60-screen-lang \\\n", "\t\tetc/u60-screen-lang \\\n\t\tetc/u60-screen-clock \\\n", "keep screen clock")
        inst.write_text(s, encoding="utf-8")
    if "etc/u60-screen-bezel" not in s:
        s = _sub1(s, "\t\tetc/u60-screen-lang \\\n", "\t\tetc/u60-screen-lang \\\n\t\tetc/u60-screen-bezel \\\n", "keep screen bezel")
        inst.write_text(s, encoding="utf-8")
    ud = OVERLAY / "etc" / "uci-defaults" / "91-u60-ui-style"
    ud.parent.mkdir(parents=True, exist_ok=True)
    ud.write_text(f"""#!/bin/sh
# One time per device: LCD switches to the Google (glass) UI style. Later choices stick.
# English is set only where the earlier one-time English + iOS switch never ran.
st=/data/openwrt-custom/state
mark=$st/.ui-style-google
[ -e "$mark" ] && exit 0
mkdir -p "$st"
[ -e "$st/.ui-style-ios-en" ] || echo 2 > /etc/u60-screen-lang
conf=/data/openwrt-custom/state/screen.conf
if [ -f "$conf" ] && grep -q '^theme=' "$conf"; then
\tsed -i 's/^theme=.*/theme={UI_STYLE_DEFAULT_THEME}/' "$conf"
else
\techo 'theme={UI_STYLE_DEFAULT_THEME}' >> "$conf"
fi
touch "$mark" "$st/.ui-style-ios-en"
exit 0
""", encoding="utf-8")
    ud.chmod(0o755)

    print(f"[OK] LCD UI styles: iOS / Google / Nothing with glass (themes {UI_STYLE_FIRST}..{UI_STYLE_FIRST + 5}), "
          "English default, one-time Google (glass)")


# ---------------------------------------------------------------------------
# 24. LCD round 2: English for dynamic data (speedtest nodes and messages,
#     exit-IP geodata), and the layout fixes from the UI review.
# ---------------------------------------------------------------------------
DATA_EN_PAIRS = [
    # exit-IP status (u60-ctl ip-check)
    ("查询超时 / 无连接", "Timed out / no connection"),
    ("无连接 / 不支持 IPv6", "No connection / no IPv6"),
    ("当前网络未分配 IPv6", "No IPv6 assigned by network"),
    ("OpenClash 未开启", "OpenClash off"),
    ("与蜂窝直连相同（规则直连）", "Same as cellular (rule sent it DIRECT)"),
    ("查询超时", "Timed out"),
    # better-speedtest progress messages
    ("下载失败(403/0字节),换下一个", "download failed (403/0 bytes), trying next"),
    ("上传失败(0字节),换下一个", "upload failed (0 bytes), trying next"),
    ("下载失败(URL 失效/不可达?)", "download failed (URL dead or unreachable?)"),
    ("下载失败(403/0字节)", "download failed (403/0 bytes)"),
    ("上传失败(0字节)", "upload failed (0 bytes)"),
    ("上传不支持(源不接受 POST)", "upload not supported (no POST)"),
    ("下载源不支持上传,上传改用 ", "source has no upload, uploading via "),
    ("无支持上传的源(CDN 源多不支持上传)", "No source supports upload"),
    ("非中国大陆 → CDN/Speedtest.net 择优", "outside mainland China, best of CDN/Speedtest.net"),
    ("所有就近节点测速失败(见上)", "All nearby nodes failed"),
    ("cnspeed 用全量表(而非就近 mobilematch)", "cnspeed: full node list"),
    ("并发请求 aapq / ipip 定位…", "Locating via aapq / ipip…"),
    ("AT 运营商检测失败,继续定位", "Carrier check failed, locating anyway"),
    ("个源、按实测吞吐择优…", "sources, picking the fastest…"),
    ("正在定位运营商与就近节点…", "Finding carrier and nearby nodes…"),
    ("定位失败,继续测速", "Location failed, testing anyway"),
    ("下载和上传不能都跳过", "Cannot skip both download and upload"),
    ("Speedtest.net 源获取失败: ", "Speedtest.net list failed: "),
    ("Speedtest.net 源跳过(", "Speedtest.net skipped ("),
    ("未返回新的定位信息", "returned no new location"),
    ("该源不支持上传测试", "This source has no upload test"),
    ("请求 cnspeed 定位…", "Locating via cnspeed…"),
    ("使用手动定位覆盖", "Using manual location"),
    ("检测 AT 运营商…", "Checking carrier…"),
    ("无可用测速源", "No test source available"),
    ("无候选节点", "No candidate nodes"),
    ("AT 运营商: ", "Carrier: "),
    ("定位完成: ", "Located: "),
    ("定位失败: ", "location failed: "),
    ("定位成功: ", "located: "),
    ("全量表: ", "Full list: "),
    ("就近节点: ", "Nearby nodes: "),
    ("并发探测 ", "Probing "),
    ("准备测速…", "Preparing test…"),
    ("下载中", "downloading"),
    ("上传中", "uploading"),
    ("不可达", "unreachable"),
    ("连接)", "conn)"),
    (" 等 ", " + "),
    # full-width punctuation
    ("（", " ("), ("）", ")"), ("，", ", "), ("：", ": "), ("、", ", "), ("；", "; "),
]

DATA_EN_C = r'''
/* ---- English for dynamic data: speedtest nodes and messages, exit-IP geodata ----
 * Known messages first, then place names (phrase readings, usual English names),
 * then any other hanzi as toneless pinyin, one capitalised word per run. */
#include "u60_pinyin.h"
typedef struct { const char *zh; const char *en; } u60_data_pair_t;
static const u60_data_pair_t k_data_msg[] = {
__DATA_PAIRS__
};
static const char *py_of(uint32_t cp)
{
    int lo = 0, hi = U60_PY_N - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (k_u60_py[mid].cp == cp) return k_u60_py[mid].py;
        if (k_u60_py[mid].cp < cp) lo = mid + 1; else hi = mid - 1;
    }
    return NULL;
}
static int is_word_end(char c)
{
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == ')';
}
const char *gfx_data_en(const char *in)
{
    static char ring[4][256];
    static int ri = 0;
    if (!in || !*in || gfx_get_lang() != 2) return in;
    int has_mb = 0;
    for (const char *q = in; *q; q++) if ((unsigned char)*q >= 0x80) { has_mb = 1; break; }
    if (!has_mb) return in;
    char *out = ring[ri]; ri = (ri + 1) & 3;
    size_t cap = sizeof(ring[0]), oi = 0;
    int word_open = 0;             /* last thing written was a translated word */
    const char *p = in;
#define PUT_WORD(w) do { const char *w_ = (w); \
        if (oi > 0 && is_word_end(out[oi - 1])) { if (oi + 1 < cap) out[oi++] = ' '; } \
        while (*w_ && oi + 1 < cap) out[oi++] = *w_++; \
        word_open = 1; } while (0)
    while (*p && oi + 1 < cap) {
        int hit = 0;
        for (size_t i = 0; i < sizeof(k_data_msg) / sizeof(k_data_msg[0]); i++) {
            size_t l = strlen(k_data_msg[i].zh);
            if (!strncmp(p, k_data_msg[i].zh, l)) {
                const char *e = k_data_msg[i].en;
                if (*e != ' ' && *e != ')' && *e != ',' && oi > 0 && is_word_end(out[oi - 1])) out[oi++] = ' ';
                for (; *e && oi + 1 < cap; e++) out[oi++] = *e;
                p += l; hit = 1; word_open = 0;
                break;
            }
        }
        if (hit) continue;
        for (int i = 0; i < U60_PLACE_N; i++) {
            size_t l = strlen(k_u60_place[i].zh);
            if (!strncmp(p, k_u60_place[i].zh, l)) {
                PUT_WORD(k_u60_place[i].en);
                p += l; hit = 1;
                /* drop administrative suffixes right after a place name */
                static const char *const suf[] = { "特别行政区", "维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "省", "市" };
                for (size_t k = 0; k < sizeof(suf) / sizeof(suf[0]); k++) {
                    size_t sl = strlen(suf[k]);
                    if (!strncmp(p, suf[k], sl)) { p += sl; break; }
                }
                break;
            }
        }
        if (hit) continue;
        const char *q = p;
        uint32_t cp = next_utf8(&q);
        const char *py = (cp >= 0x4E00 && cp <= 0x9FFF) ? py_of(cp) : NULL;
        if (py) {
            /* one capitalised word per run of hanzi */
            int start = !word_open || oi == 0 || !(out[oi - 1] >= 'a' && out[oi - 1] <= 'z');
            if (start && oi > 0 && is_word_end(out[oi - 1]) && oi + 1 < cap) out[oi++] = ' ';
            for (int k = 0; py[k] && oi + 1 < cap; k++)
                out[oi++] = (k == 0 && start) ? (char)(py[k] - 'a' + 'A') : py[k];
            word_open = 1;
            p = q;
            continue;
        }
        if (cp >= 0x2E80) { p = q; continue; }       /* other CJK: drop */
        if (word_open && is_word_end(*p) && *p != ')' && oi > 0 && is_word_end(out[oi - 1]) && oi + 1 < cap) out[oi++] = ' ';
        word_open = 0;
        while (p < q && oi + 1 < cap) out[oi++] = *p++;
    }
#undef PUT_WORD
    out[oi] = 0;
    /* collapse double spaces */
    char *w = out;
    for (char *r = out; *r; r++) if (!(*r == ' ' && (w == out || w[-1] == ' '))) *w++ = *r;
    while (w > out && w[-1] == ' ') w--;
    *w = 0;
    return out;
}
'''



# ---------------------------------------------------------------------------
# 25. LCD motion (custom-u60/u60_motion.h): one easing curve family and three durations for
#     every animation, time-based so the 60 fps loop only runs while something moves.
#     - live numbers (speed, data used, battery, signal) slide to new values (MO_LONG);
#     - lock cover and pull-down shade use the shared curves (MO_SHORT, scaled to distance);
#     - the page carousel settles into place after a swipe instead of snapping (MO_MEDIUM);
#     - with the battery under 20 % and no charger every animation jumps to its end value.
# ---------------------------------------------------------------------------
MOTION_STATE_FN = r"""
/* U60 motion: the state that render_frame draws from, with numbers mid-slide.
 * Returns the live state untouched when nothing is sliding (no copy at all). */
static const u60_state_t *mo_display_state(const u60_state_t *s, uint32_t now)
{
    static u60_state_t sd;
    g_mo_reduce = (s->bat_pct > 0 && s->bat_pct < 20 && !s->plugged && !s->charging);
    double rx = mo_num(MO_N_RX, (double)s->rx_bps, now);
    double tx = mo_num(MO_N_TX, (double)s->tx_bps, now);
    double td = mo_num(MO_N_TODAY, (double)s->today_bytes, now);
    double mo = mo_num(MO_N_MONTH, (double)s->month_bytes, now);
    double bt = mo_num(MO_N_BAT, (double)s->bat_pct, now);
    /* 0 means "no reading" for the radio values: show it straight away, never slide to it. */
    if (s->rsrp == 0 || g_mo_num[MO_N_RSRP].to == 0) g_mo_num[MO_N_RSRP].init = 0;
    if (s->rsrq == 0 || g_mo_num[MO_N_RSRQ].to == 0) g_mo_num[MO_N_RSRQ].init = 0;
    if (s->sinr == 0 || g_mo_num[MO_N_SINR].to == 0) g_mo_num[MO_N_SINR].init = 0;
    double rp = mo_num(MO_N_RSRP, (double)s->rsrp, now);
    double rq = mo_num(MO_N_RSRQ, (double)s->rsrq, now);
    double sn = mo_num(MO_N_SINR, s->sinr, now);
    if (!mo_nums_running()) return s;
    memcpy(&sd, s, sizeof(sd));
    sd.rx_bps = (long)llround(rx);
    sd.tx_bps = (long)llround(tx);
    sd.today_bytes = (uint64_t)llround(td);
    sd.month_bytes = (uint64_t)llround(mo);
    sd.bat_pct = (int)lround(bt);
    sd.rsrp = (int)lround(rp);
    sd.rsrq = (int)lround(rq);
    sd.sinr = sn;
    return &sd;
}
"""

MOTION_STEP_FNS = r"""
/* U60 motion: lock cover slide (1 = unlock, leaves the top with ease-in; -1 = spring back
 * with ease-out). Returns 1 while the cover is moving. */
static int mo_step_cover(ui_nav_t *nv, u60_state_t *st, uint32_t now)
{
    if (!(nv->in_cover && nv->cover_anim != 0)) { g_mo_cover_dir = 0; return 0; }
    if (g_mo_cover_dir != nv->cover_anim) {
        g_mo_cover_dir = nv->cover_anim;
        float to = (nv->cover_anim == 1) ? -(float)GFX_H : 0.0f;
        mo_start(&g_mo_cover, nv->cover_y, to,
                 mo_dur_for(to - nv->cover_y, (float)GFX_H, MO_SHORT),
                 nv->cover_anim == 1 ? MO_EASE_IN : MO_EASE_OUT, now);
    }
    nv->cover_y = mo_value(&g_mo_cover, now);
    if (nv->cover_anim == 1) {
        if (nv->cover_y <= -(float)(GFX_H - 12)) { g_mo_cover_dir = 0; finish_cover_unlock(nv, st, now); }
    } else if (!g_mo_cover.on) {
        nv->cover_y = 0.0f; nv->cover_anim = 0; g_mo_cover_dir = 0;
    }
    return 1;
}

/* U60 motion: pull-down shade (1 = open with ease-out, -1 = close with ease-in). */
static int mo_step_shade(ui_nav_t *nv, uint32_t now)
{
    if (nv->in_cover || nv->shade_anim == 0) { g_mo_shade_dir = 0; return 0; }
    if (g_mo_shade_dir != nv->shade_anim) {
        g_mo_shade_dir = nv->shade_anim;
        float to = (nv->shade_anim == 1) ? 0.0f : -(float)GFX_H;
        mo_start(&g_mo_shade, nv->shade_y, to,
                 mo_dur_for(to - nv->shade_y, (float)GFX_H, MO_SHORT),
                 nv->shade_anim == 1 ? MO_EASE_OUT : MO_EASE_IN, now);
    }
    nv->shade_y = mo_value(&g_mo_shade, now);
    if (nv->shade_anim == 1) {
        if (!g_mo_shade.on) { nv->shade_y = 0.0f; nv->in_shade = 1; nv->shade_anim = 0; g_mo_shade_dir = 0; }
    } else if (nv->shade_y <= -(float)(GFX_H - 8)) {
        g_mo_shade_dir = 0; reset_shade_state(nv);
    }
    return 1;
}

"""

def patch_ui_motion():
    ns = ROOT / "native-screen"
    (ns / "include" / "u60_motion.h").write_text((CUSTOM_DIR / "u60_motion.h").read_text(encoding="utf-8"), encoding="utf-8")
    f = ns / "src" / "ui_main.c"
    s = f.read_text(encoding="utf-8")
    if "mo_display_state" in s:
        print("[SKIP] LCD motion already applied")
        return
    s = _sub1(s, '#include "u60_styles.h"\n', '#include "u60_styles.h"\n#include "u60_motion.h"\n', "motion include")
    # numbers mid-slide: render_frame draws from the display state
    old = ("static void render_frame(gfx_ctx_t *g, ui_nav_t *nv, const u60_state_t *s, int drag_dx, uint32_t now_ms)\n"
           "{\n    const gfx_theme_t *th = gfx_get_theme(s->theme_idx);\n")
    s = _sub1(s, old, MOTION_STATE_FN + "\n" + old.replace("{\n", "{\n    s = mo_display_state(s, now_ms);\n", 1),
              "render_frame display state")
    # lock cover + shade: shared curves
    i = s.index("            /* Snappy ~110ms 60 FPS cover slide-up with brisk exit acceleration */\n")
    j = s.index("            int call_ui_live = is_voice_call_active(&st);", i)
    block = s[i:j]
    assert "nv.shade_anim" in block and "finish_cover_unlock" in block and block.count("dirty = 1;") == 2, "cover/shade block changed upstream"
    s = s[:i] + ("            /* U60 motion: lock cover and shade on the shared curves (u60_motion.h) */\n"
                 "            if (mo_step_cover(&nv, &st, now)) dirty = 1;\n"
                 "            if (mo_step_shade(&nv, now)) dirty = 1;\n\n") + s[j:]
    s = _sub1(s, "int main(int argc, char **argv)\n", MOTION_STEP_FNS + "int main(int argc, char **argv)\n", "motion step functions")
    # page carousel settle after release
    old = ("                    int fast = (dt < 260 && abs(dx) > 26);\n"
           "                    if (dx < -58 || (fast && dx < 0))\n"
           "                        nv.page = page_step(nv.page, 1);\n"
           "                    else if (dx > 58 || (fast && dx > 0))\n"
           "                        nv.page = page_step(nv.page, -1);\n")
    new = ("                    int fast = (dt < 260 && abs(dx) > 26);\n"
           "                    int settle_from = dx;   /* U60 motion: offset to settle from */\n"
           "                    if (dx < -58 || (fast && dx < 0)) {\n"
           "                        nv.page = page_step(nv.page, 1);\n"
           "                        settle_from = dx + GFX_W;\n"
           "                    } else if (dx > 58 || (fast && dx > 0)) {\n"
           "                        nv.page = page_step(nv.page, -1);\n"
           "                        settle_from = dx - GFX_W;\n"
           "                    }\n"
           "                    mo_start(&g_mo_page, (float)settle_from, 0.0f,\n"
           "                             mo_dur_for((float)settle_from, (float)GFX_W, MO_MEDIUM), MO_EASE_OUT, now);\n")
    s = _sub1(s, old, new, "page settle start")
    old = ("        if (screen_on && dirty && !nv.sleep_req) {\n"
           "            int dx = 0;\n"
           "            if (t_active && drag_mode == 1) {\n"
           "                dx = cur_x - down_x;\n")
    new = ("        if (t_active) g_mo_page.on = 0;   /* a new touch takes over from the settle */\n"
           "        if (screen_on && !nv.sleep_req && mo_pending()) dirty = 1;\n"
           "        if (screen_on && dirty && !nv.sleep_req) {\n"
           "            int dx = 0;\n"
           "            if (!t_active && g_mo_page.on && !nv.in_cover && nv.subpage == SUB_NONE) {\n"
           "                dx = (int)lroundf(mo_value(&g_mo_page, now));\n"
           "            } else if (t_active && drag_mode == 1) {\n"
           "                dx = cur_x - down_x;\n")
    s = _sub1(s, old, new, "page settle render")
    s = _sub1(s, "        int anim_60fps = t_active || (nv.in_cover && nv.cover_anim != 0) || (nv.shade_anim != 0);\n",
              "        int anim_60fps = t_active || (nv.in_cover && nv.cover_anim != 0) || (nv.shade_anim != 0) || mo_pending();\n",
              "motion 60 fps")
    f.write_text(s, encoding="utf-8")
    print("[OK] LCD motion: shared curves, number slides, page settle, battery-saver reduce")



# ---------------------------------------------------------------------------
# 25c. Pixel cat on the LCD (u60_pet.h + generated u60_pet_sprites.h, CC0 sprites in
#      custom-u60/pet/): home page, lock screen, charging, speed test and lost mode.
#      Display -> UI style -> Pixel cat, on by default, kept in /etc/u60-screen-pet.
# ---------------------------------------------------------------------------
def patch_ui_pet():
    ns = ROOT / "native-screen"
    for h in ("u60_pet.h", "u60_pet_sprites.h"):
        (ns / "include" / h).write_text((CUSTOM_DIR / h).read_text(encoding="utf-8"), encoding="utf-8")
    f = ns / "src" / "ui_main.c"
    s = f.read_text(encoding="utf-8")
    if "pet_draw_home" in s:
        print("[SKIP] LCD pixel cat already applied")
        return
    s = _sub1(s, '#include "u60_motion.h"\n', '#include "u60_motion.h"\n#include "u60_pet.h"\n', "pet include")
    # frame bookkeeping
    s = _sub1(s, "    s = mo_display_state(s, now_ms);\n",
              "    s = mo_display_state(s, now_ms);\n    pet_frame_begin(now_ms);\n", "pet frame begin")
    old = ("        gfx_text_vcenter(g, FONT_UI, 12, 160, 439, nv->toast, RGB(248, 250, 255), 255, ALIGN_CENTER);\n"
           "    }\n}\n")
    s = _sub1(s, old, old[:-2] + "    pet_frame_end();\n}\n", "pet frame end")
    # lock screen: style layouts and the classic one
    s = _sub1(s, "    if (sty_draw_cover(g, nv, s, card_dx, th)) return;\n",
              "    if (sty_draw_cover(g, nv, s, card_dx, th)) { pet_draw_cover(g, nv, s); return; }\n", "pet cover styles")
    old = ("    gfx_text_vcenter(g, FONT_UI, 12, 160, 451, \"上滑解锁\", th->txt_sub, 255, ALIGN_CENTER);\n"
           "    gfx_hit_add(g, 40, 416, 240, 60, ACT_EXIT_COVER, 0);\n}\n")
    s = _sub1(s, old, old[:-2] + "    pet_draw_cover(g, nv, s);\n}\n", "pet cover classic")
    # home page
    s = _sub1(s, "    case 1: draw_page_home(g, s, th); break;\n",
              "    case 1: draw_page_home(g, s, th); pet_draw_home(g, s); break;\n", "pet home")
    # speed test: along the chart
    old = "    gfx_sparkline(g, 22, y + 76, 276, 40, s->st_hist, 32, 0, hero_c, 72, 1);\n"
    s = _sub1(s, old, old + "    pet_draw_speed(g, s, y);\n", "pet speed test")
    # Display -> UI style: Pixel cat switch at the bottom of the card
    s = _sub1(s, "        int st_h = st_cur ? 222 : 80;\n", "        int st_h = st_cur ? 258 : 116;\n", "pet style card height")
    old = "        y += st_h + 8;\n        if (st_cur) goto ui_style_skip_grid;\n"
    s = _sub1(s, old,
              "        {   /* pixel cat (u60_pet.h) */\n"
              "            int py = y + st_h - 36;\n"
              "            gfx_text_vcenter(g, FONT_UI, 13, 22, py + 16, \"像素小猫\", th->txt_main, 255, ALIGN_LEFT);\n"
              "            gfx_ios_switch(g, 262, py + 5, 38, 22, pet_enabled());\n"
              "            gfx_hit_add(g, 164, py, 146, 32, ACT_PET_TOGGLE, 0);\n"
              "        }\n" + old, "pet switch")
    s = _sub1(s, "    ACT_CLOCK_STYLE,\n", "    ACT_CLOCK_STYLE,\n    ACT_PET_TOGGLE,\n", "pet act enum")
    s = _sub1(s, "    case ACT_CLOCK_STYLE:\n",
              "    case ACT_PET_TOGGLE:\n        pet_set(!pet_enabled());\n        break;\n    case ACT_CLOCK_STYLE:\n",
              "pet act handler")
    # main loop: redraw when the cat's next frame is due, and sleep no longer than that
    old = "        if (screen_on && !nv.sleep_req && mo_pending()) dirty = 1;\n"
    s = _sub1(s, old, old + "        if (screen_on && !nv.sleep_req && pet_wait(now) == 0) dirty = 1;\n", "pet dirty")
    old = "                         (st.st_running ? 200 : 1000))));\n"
    s = _sub1(s, old, old + ("        if (screen_on && !nv.sleep_req && timeout_ms > 0) {   /* pixel cat */\n"
                             "            int pw = pet_wait(now);\n"
                             "            if (pw >= 0 && pw < timeout_ms) timeout_ms = pw > 0 ? pw : 1;\n"
                             "        }\n"), "pet poll timeout")
    f.write_text(s, encoding="utf-8")

    # keep the switch across upgrades
    inst = ROOT / "boot-takeover" / "u60-install.sh.in"
    t = inst.read_text(encoding="utf-8")
    if "etc/u60-screen-pet" not in t:
        t = _sub1(t, "\t\tetc/u60-screen-lang \\\n", "\t\tetc/u60-screen-lang \\\n\t\tetc/u60-screen-pet \\\n", "keep screen pet")
        inst.write_text(t, encoding="utf-8")
    print("[OK] LCD pixel cat: home, lock screen, charging, speed test, lost mode")


# ---------------------------------------------------------------------------
# 25b. Web motion: live speed numbers slide to new values (300 ms, ease-out) on /u60/ and on
#      the LuCI Overview and Cellular pages; no tween when the browser asks for reduced motion
#      or the tab is hidden. Global prefers-reduced-motion rules live in the Liquid CSS. The
#      /u60/ background poll stays at 3 s: the web phone needs it for incoming calls.
# ---------------------------------------------------------------------------
WEB_TWEEN_LUCI = r"""
/* U60 motion: number that slides from the value shown last time to the new one. The view is
 * rebuilt on every poll, so the last value is remembered per key, not per element. */
var u60Tw = {};
function tweenText(key, target, fmt) {
	target = Number(target || 0);
	var el = E('span', {}, [ fmt(target) ]);
	var s = u60Tw[key], from = s ? s.shown : target;
	if (s && s.raf) window.cancelAnimationFrame(s.raf);
	s = u60Tw[key] = { shown: from, raf: 0 };
	var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
	if (from === target || reduce || document.hidden || !window.requestAnimationFrame) { s.shown = target; return el; }
	el.textContent = fmt(from);
	var t0 = window.performance.now();
	var step = function(now) {
		var k = Math.min(1, Math.max(0, (now - t0) / 300)), e = 1 - Math.pow(1 - k, 3);
		s.shown = from + (target - from) * e;
		el.textContent = fmt(s.shown);
		s.raf = k < 1 ? window.requestAnimationFrame(step) : 0;
	};
	s.raf = window.requestAnimationFrame(step);
	return el;
}
"""

WEB_TWEEN_APP = r"""
  /* U60 motion: number that slides to its new value (300 ms, ease-out). */
  const u60Tw = {};
  function tweenNum(id, target, fmt) {
    const el = document.getElementById(id);
    if (!el) return;
    target = Number(target || 0);
    const s = u60Tw[id] || (u60Tw[id] = { shown: target, to: NaN, el: null, raf: 0 });
    if (s.el === el && s.to === target) return;
    const from = (s.el === el && Number.isFinite(s.shown)) ? s.shown : target;
    s.el = el; s.to = target;
    if (s.raf) cancelAnimationFrame(s.raf);
    s.raf = 0;
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (from === target || reduce || document.visibilityState === 'hidden') {
      s.shown = target;
      const t = fmt(target);
      if (el.textContent !== t) el.textContent = t;
      return;
    }
    const t0 = performance.now();
    const step = (now) => {
      const k = Math.min(1, Math.max(0, (now - t0) / 300)), e = 1 - Math.pow(1 - k, 3);
      s.shown = from + (target - from) * e;
      const t = fmt(s.shown);
      if (el.textContent !== t) el.textContent = t;
      s.raf = k < 1 ? requestAnimationFrame(step) : 0;
    };
    s.raf = requestAnimationFrame(step);
  }
"""

def patch_web_motion():
    app = OVERLAY / "www" / "u60" / "app.js"
    s = app.read_text(encoding="utf-8")
    if "tweenNum(" not in s:
        anchor = "  function fmtBytes(b) {\n"
        s = _sub1(s, anchor, WEB_TWEEN_APP.lstrip("\n") + "\n" + anchor, "/u60/ tween helper")
        s = _sub1(s, "    setTxt('hm-rx', '↓ ' + fmtBps(w.rx_bps));\n    setTxt('hm-tx', '↑ ' + fmtBps(w.tx_bps));\n",
                  "    tweenNum('hm-rx', w.rx_bps, v => '↓ ' + fmtBps(Math.round(v)));\n"
                  "    tweenNum('hm-tx', w.tx_bps, v => '↑ ' + fmtBps(Math.round(v)));\n", "/u60/ speed tween")
        app.write_text(s, encoding="utf-8")
    views = OVERLAY / "www" / "luci-static" / "resources" / "view"
    ov = views / "status" / "include" / "15_u60.js"
    if ov.is_file():
        s = ov.read_text(encoding="utf-8")
        if "tweenText(" not in s:
            s = _sub1(s, "\nfunction fmtBytes(b) {\n", "\n" + WEB_TWEEN_LUCI.lstrip("\n") + "\nfunction fmtBytes(b) {\n", "overview tween helper")
            s = _sub1(s, "\t\t\t\t\t'↓ ' + fmtRate(w.rx_bps) + '  ↑ ' + fmtRate(w.tx_bps)\n",
                      "\t\t\t\t\ttweenText('rx', w.rx_bps, function(v) { return '↓ ' + fmtRate(Math.round(v)); }), '  ',\n"
                      "\t\t\t\t\ttweenText('tx', w.tx_bps, function(v) { return '↑ ' + fmtRate(Math.round(v)); })\n", "overview speed tween")
            ov.write_text(s, encoding="utf-8")
    md = views / "u60" / "modem.js"
    if md.is_file():
        s = md.read_text(encoding="utf-8")
        if "tweenText(" not in s:
            s = _sub1(s, "\nfunction fmtBytes(b) {\n", "\n" + WEB_TWEEN_LUCI.lstrip("\n") + "\nfunction fmtBytes(b) {\n", "modem tween helper")
            s = _sub1(s, "[ '↓ ' + fmtBps(w.rx_bps) ]", "[ tweenText('rx', w.rx_bps, function(v) { return '↓ ' + fmtBps(Math.round(v)); }) ]", "modem rx tween")
            s = _sub1(s, "[ '↑ ' + fmtBps(w.tx_bps) ]", "[ tweenText('tx', w.tx_bps, function(v) { return '↑ ' + fmtBps(Math.round(v)); }) ]", "modem tx tween")
            md.write_text(s, encoding="utf-8")
    print("[OK] Web motion: live speed slides on /u60/, Overview and Cellular; reduced motion honoured")



# ---------------------------------------------------------------------------
# 25c. /u60/ translator: attributes the page shows. Text was translated, but placeholders,
#      tooltips and aria labels set from index.html, by .placeholder / .title / setAttribute,
#      or on a translate="no" input stayed Chinese in English mode. Translate them as they are
#      set, keep the original so switching back to Chinese restores it.
# ---------------------------------------------------------------------------
U60_ATTR_HOOKS_JS = r"""
  /* U60: attributes the page shows (placeholder, title, aria-label) */
  try {
    var U60_ATTRS = { placeholder: 1, title: 1, 'aria-label': 1 };
    var U60_HZ = /[\u4e00-\u9fff]/;
    var saDesc = Element.prototype.setAttribute;
    Element.prototype.setAttribute = function (k, v) {
      if (curLang !== 'cn' && U60_ATTRS[k] && typeof v === 'string' && U60_HZ.test(v)) v = tr(v);
      return saDesc.call(this, k, v);
    };
    var hookProp = function (C, prop) {
      var d = C && Object.getOwnPropertyDescriptor(C.prototype, prop);
      if (!d || !d.set) return;
      Object.defineProperty(C.prototype, prop, { configurable: true, get: d.get,
        set: function (v) { if (curLang !== 'cn' && typeof v === 'string' && U60_HZ.test(v)) v = tr(v); d.set.call(this, v); } });
    };
    hookProp(W.HTMLInputElement, 'placeholder');
    hookProp(W.HTMLTextAreaElement, 'placeholder');
    hookProp(W.HTMLElement, 'title');
    W._u60AttrPass = function () {
      document.querySelectorAll('[placeholder],[title],[aria-label]').forEach(function (el) {
        for (var k in U60_ATTRS) {
          var o = el.getAttribute('data-u60o-' + k);
          if (o == null) {
            o = el.getAttribute(k);
            if (!o || !U60_HZ.test(o)) continue;
            saDesc.call(el, 'data-u60o-' + k, o);
          }
          saDesc.call(el, k, curLang === 'cn' ? o : tr(o));
        }
      });
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', W._u60AttrPass);
    else W._u60AttrPass();
  } catch (e) {}

"""

def patch_u60_attr_i18n():
    f = OVERLAY / "www" / "u60" / "i18n.js"
    if not f.is_file():
        return
    s = f.read_text(encoding="utf-8")
    if "_u60AttrPass" in s:
        return
    s = _sub1(s, "  /* Universal zero-flicker interception for dynamic innerHTML & textContent updates */\n",
              U60_ATTR_HOOKS_JS.lstrip("\n") + "  /* Universal zero-flicker interception for dynamic innerHTML & textContent updates */\n",
              "i18n.js attribute hooks")
    s = _sub1(s, "    applyStatic();\n    if (typeof W._u60Rerender === 'function') W._u60Rerender();\n",
              "    applyStatic();\n    if (typeof W._u60AttrPass === 'function') W._u60AttrPass();\n"
              "    if (typeof W._u60Rerender === 'function') W._u60Rerender();\n", "i18n.js attribute pass on language switch")
    # innerHTML with translate="no": the element's own placeholder / title still gets translated
    s = _sub1(s, "    return ihDesc.get.call(t);\n  }\n\n  function trHtml(html) {",
              "    t.content.querySelectorAll('[translate=\"no\"]').forEach(function (el) {\n"
              "      for (var k in keep) {\n"
              "        var v = el.getAttribute(k);\n"
              "        if (v && /[\\u4e00-\\u9fff]/.test(v)) el.setAttribute(k, tr(v));\n"
              "      }\n"
              "    });\n"
              "    return ihDesc.get.call(t);\n  }\n\n  function trHtml(html) {", "i18n.js translate=no attributes")
    f.write_text(s, encoding="utf-8")
    print("[OK] /u60/ i18n: placeholders, tooltips and aria labels follow the language")


def patch_ui_round2():
    ns = ROOT / "native-screen"
    gf = ns / "src" / "gfx.c"
    gh = ns / "include" / "gfx.h"
    um = ns / "src" / "ui_main.c"

    # 24a. English for dynamic data
    shutil.copy(ROOT / "custom-u60" / "u60_pinyin.h", ns / "include" / "u60_pinyin.h")
    s = gf.read_text(encoding="utf-8")
    if "gfx_data_en" not in s:
        def cq(t):
            return t.replace("\\", "\\\\").replace('"', '\\"')
        pairs = sorted(DATA_EN_PAIRS, key=lambda kv: -len(kv[0].encode()))
        body = "\n".join(f'    {{ "{cq(a)}", "{cq(b)}" }},' for a, b in pairs)
        code = DATA_EN_C.replace("__DATA_PAIRS__", body)
        s = _sub1(s, "/* User data (SMS bodies, senders) must never be translated: callers wrap it in\n",
                  code.lstrip("\n") + "\n/* User data (SMS bodies, senders) must never be translated: callers wrap it in\n",
                  "data_en insert")
        gf.write_text(s, encoding="utf-8")
    s = gh.read_text(encoding="utf-8")
    if "gfx_data_en" not in s:
        s = _sub1(s, "const char *gfx_tr_auto(const char *utf8, char *out, size_t cap);\n",
                  "const char *gfx_tr_auto(const char *utf8, char *out, size_t cap);\n"
                  "const char *gfx_data_en(const char *in);\n", "gfx.h data_en")
        gh.write_text(s, encoding="utf-8")
    s = um.read_text(encoding="utf-8")
    if "gfx_data_en(" not in s:
        for fld in ("st_meta", "st_node", "direct_v4_loc", "direct_v6_loc", "proxy_v4_loc", "proxy_v6_loc"):
            n = s.count(f"s->{fld}[0] ? s->{fld} :")
            assert n >= 1, fld
            s = s.replace(f"s->{fld}[0] ? s->{fld} :", f"s->{fld}[0] ? gfx_data_en(s->{fld}) :")
        s = _sub1(s, "utf8_fit_px(fit, sizeof(fit), s->st_meta, FONT_UI, 10, 116);",
                  "utf8_fit_px(fit, sizeof(fit), gfx_data_en(s->st_meta), FONT_UI, 10, 116);", "st_meta fit")
        um.write_text(s, encoding="utf-8")

    # 24c. sub-pages under a UI style: chips (segmented choices) take the style's shape and
    #      colours, toggle cards drop the blue "on" outline, small tap targets grow to 34 px
    s = gf.read_text(encoding="utf-8")
    if "gfx_hit_min_h" not in s:
        s = _sub1(s, "void gfx_round_rect(gfx_ctx_t *g, int x, int y, int w, int h, int rad,\n"
                     "                    gfx_col_t fill_col, int fill_a, gfx_col_t brd_col, int brd_a)\n"
                     "{\n"
                     "    if (w <= 0 || h <= 0) return;\n",
                  "void gfx_round_rect(gfx_ctx_t *g, int x, int y, int w, int h, int rad,\n"
                  "                    gfx_col_t fill_col, int fill_a, gfx_col_t brd_col, int brd_a)\n"
                  "{\n"
                  "    if (w <= 0 || h <= 0) return;\n"
                  "    /* UI styles: the classic sub-page chips (white 22 / selected blue, thin white border) */\n"
                  "    if (g_ui_style && h >= 18 && h <= 34 && w <= 170 && brd_col == RGB(255, 255, 255) &&\n"
                  "        brd_a >= 26 && brd_a <= 60 && ((fill_col == RGB(255, 255, 255) && fill_a <= 26) || fill_a >= 200)) {\n"
                  "        int sel = fill_a >= 200;\n"
                  "        if (g_ui_style == 2) {          /* Google: pills, secondary container when selected */\n"
                  "            rad = h / 2; brd_a = 0;\n"
                  "            if (sel) { fill_col = RGB(8, 66, 160); fill_a = 255; } else { fill_col = RGB(255, 255, 255); fill_a = 18; }\n"
                  "        } else if (g_ui_style == 1) {   /* iOS: rounded rects, system blue */\n"
                  "            rad = 9; brd_a = 0;\n"
                  "            if (sel) { fill_col = RGB(10, 132, 255); fill_a = 255; } else { fill_col = RGB(255, 255, 255); fill_a = 22; }\n"
                  "        } else {                        /* Nothing: outlined pills, filled grey + white ring when selected */\n"
                  "            rad = h / 2;\n"
                  "            if (sel) { fill_col = RGB(64, 64, 64); fill_a = 255; brd_col = RGB(255, 255, 255); brd_a = 235; }\n"
                  "            else { fill_a = 0; brd_col = RGB(255, 255, 255); brd_a = 80; }\n"
                  "        }\n"
                  "    }\n", "round_rect chip hook")
        s = _sub1(s, "void gfx_glass_card(gfx_ctx_t *g, int x, int y, int w, int h, int rad, int active_blue)\n{\n",
                  "void gfx_glass_card(gfx_ctx_t *g, int x, int y, int w, int h, int rad, int active_blue)\n{\n"
                  "    if (g_ui_style) active_blue = 0;   /* styles show state with the control, not a blue outline */\n",
                  "glass card no outline")
        s = _sub1(s, "void gfx_hit_add(gfx_ctx_t *g, int x, int y, int w, int h, int action_id, int param)\n{\n",
                  "int gfx_hit_min_h = 0;\n"
                  "void gfx_hit_add(gfx_ctx_t *g, int x, int y, int w, int h, int action_id, int param)\n{\n"
                  "    if (gfx_hit_min_h > 0 && h < gfx_hit_min_h && w <= 170) {\n"
                  "        int d = gfx_hit_min_h - h;\n"
                  "        y -= d / 2; h += d;\n"
                  "    }\n", "hit min height")
        gf.write_text(s, encoding="utf-8")
    s = gh.read_text(encoding="utf-8")
    if "gfx_hit_min_h" not in s:
        s = _sub1(s, "const char *gfx_data_en(const char *in);\n",
                  "const char *gfx_data_en(const char *in);\n"
                  "extern int gfx_hit_min_h;   /* >0: small tap targets grow to this height (sub-page bodies) */\n",
                  "gfx.h hit min")
        gh.write_text(s, encoding="utf-8")
    s = um.read_text(encoding="utf-8")
    if "gfx_hit_min_h = " not in s:
        s = _sub1(s, "    int end_y = 72;\n    switch (nv->subpage) {\n",
                  "    int end_y = 72;\n"
                  "    gfx_hit_min_h = (nv->subpage == SUB_GAMES || nv->subpage == SUB_NETMODE) ? 0 : 34;\n"
                  "    switch (nv->subpage) {\n", "sub body hit min on")
        s = _sub1(s, "    int max_sc = end_y - (GFX_H - 8);\n",
                  "    gfx_hit_min_h = 0;\n    int max_sc = end_y - (GFX_H - 8);\n", "sub body hit min off")
        um.write_text(s, encoding="utf-8")

    # 24d. Wi-Fi page: every band shows its bandwidth, the second tile follows 6G when 6G
    #      runs instead of 5G, and the header lists every running band
    s = um.read_text(encoding="utf-8")
    if "wf_hdr_buf" not in s:
        s = _sub1(s, """        else if (s->wf_en[0] && s->wf_en[1]) hdr_st = "2.4G + 5G · 运行中";
        else if (s->wf_en[0] && s->wf_en[2]) hdr_st = "2.4G + 6G · 运行中";
        else if (s->wf_en[1] && s->wf_en[2]) hdr_st = "5G + 6G · 运行中";
        else if (s->wf_en[1]) hdr_st = "5G · 运行中";
        else if (s->wf_en[0]) hdr_st = "2.4G · 运行中";
        else hdr_st = "6G · 运行中";
""", """        else {
            static char wf_hdr_buf[48];
            static const char *const bn[3] = { "2.4G", "5G", "6G" };
            size_t o = 0;
            wf_hdr_buf[0] = 0;
            for (int b = 0; b < 3; b++)
                if (s->wf_en[b])
                    o += (size_t)snprintf(wf_hdr_buf + o, sizeof(wf_hdr_buf) - o, "%s%s", o ? " + " : "", bn[b]);
            snprintf(wf_hdr_buf + o, sizeof(wf_hdr_buf) - o, " · 运行中");
            hdr_st = wf_hdr_buf;
        }
""", "wifi header bands")
        s = _sub1(s, """        if (b < 2) {
            int on = s->wf_en[b];
            int busy = ms_before(now_ms, s->wf_pend_until[b]);
            char bsub[20];
            if (busy) snprintf(bsub, sizeof(bsub), "配置中");
            else if (!on) snprintf(bsub, sizeof(bsub), "已关闭");
            else if (b == 1 && s->wf_bw[1] > 0) snprintf(bsub, sizeof(bsub), "%dM", s->wf_bw[1]);
            else snprintf(bsub, sizeof(bsub), "已启用");

            gfx_glass_card(g, cx, 222, cw, 48, 14, on);
            gfx_text_vcenter(g, FONT_UI, 14, cx + 10, 236, bnames[b], th->txt_main, 255, ALIGN_LEFT);
""", """        if (b < 2) {
            int bi = (b == 1 && s->wf_en[2] && !s->wf_en[1]) ? 2 : b;   /* tile 2 is 6G while 6G runs */
            int on = s->wf_en[bi];
            int busy = ms_before(now_ms, s->wf_pend_until[bi]);
            char bsub[20];
            if (busy) snprintf(bsub, sizeof(bsub), "配置中");
            else if (!on) snprintf(bsub, sizeof(bsub), "已关闭");
            else if (s->wf_bw[bi] > 0) snprintf(bsub, sizeof(bsub), "%dM", s->wf_bw[bi]);
            else snprintf(bsub, sizeof(bsub), "已开启");

            gfx_glass_card(g, cx, 222, cw, 48, 14, on);
            gfx_text_vcenter(g, FONT_UI, 14, cx + 10, 236, bnames[bi], th->txt_main, 255, ALIGN_LEFT);
""", "wifi band tile")
        s = _sub1(s, "            gfx_hit_add(g, cx, 222, cw, 48, ACT_WIFI_BAND, b);\n",
                  "            gfx_hit_add(g, cx, 222, cw, 48, ACT_WIFI_BAND, bi);\n", "wifi band tile hit")
        um.write_text(s, encoding="utf-8")

    # 24e. Lost & Found: the owner's note in bold and larger (lock-screen card and full view)
    s = um.read_text(encoding="utf-8")
    if "lost note bold" not in s:
        s = _sub1(s, "    int n = s->lost_note[0] ? lost_wrap(s->lost_note, FONT_UI, 14, 256, lines, 3) : 0;\n",
                  "    int n = s->lost_note[0] ? lost_wrap(s->lost_note, FONT_UI, 17, 264, lines, 3) : 0;\n",
                  "lost modal wrap")
        s = _sub1(s, "    int ny = 352 - (n - 1) * 11;          /* block of n lines centred on y = 352 (QR ends at 292, footer at 418) */\n"
                     "    gfx_lang_raw(1);\n"
                     "    for (int i = 0; i < n; i++)\n"
                     "        gfx_text_vcenter(g, FONT_UI, 14, 160, ny + i * 22, lines[i], th->txt_main, 255, ALIGN_CENTER);\n",
                  "    int ny = 354 - (n - 1) * 13;          /* block of n lines centred on y = 354 (QR ends at 292, footer at 418) */\n"
                  "    gfx_lang_raw(1);\n"
                  "    for (int i = 0; i < n; i++) {        /* lost note bold: drawn twice, 1 px apart */\n"
                  "        gfx_text_vcenter(g, FONT_UI, 17, 160, ny + i * 26, lines[i], th->txt_main, 255, ALIGN_CENTER);\n"
                  "        gfx_text_vcenter(g, FONT_UI, 17, 161, ny + i * 26, lines[i], th->txt_main, 255, ALIGN_CENTER);\n"
                  "    }\n", "lost modal note")
        s = _sub1(s, "        int n = lost_wrap(s->lost_note, FONT_UI, 12, 228, lines, 2);\n"
                     "        gfx_lang_raw(1);\n"
                     "        for (int i = 0; i < n; i++)\n"
                     "            gfx_text_vcenter(g, FONT_UI, 12, 66, 337 + i * 20, lines[i], th->txt_main, 250, ALIGN_LEFT);\n",
                  "        int n = lost_wrap(s->lost_note, FONT_UI, 14, 226, lines, 2);\n"
                  "        gfx_lang_raw(1);\n"
                  "        for (int i = 0; i < n; i++) {\n"
                  "            gfx_text_vcenter(g, FONT_UI, 14, 66, 338 + i * 20, lines[i], th->txt_main, 255, ALIGN_LEFT);\n"
                  "            gfx_text_vcenter(g, FONT_UI, 14, 67, 338 + i * 20, lines[i], th->txt_main, 255, ALIGN_LEFT);\n"
                  "        }\n", "lost card note")
        um.write_text(s, encoding="utf-8")

    # 24f. wording: battery cycles, and English labels from the review
    s = um.read_text(encoding="utf-8")
    if "次循环" not in s:
        s = _sub1(s, '"%d%% · %d 次", s->bat_health_pct, s->bat_cycles);',
                  '"%d%% · %d 次循环", s->bat_health_pct, s->bat_cycles);', "battery cycles")
        um.write_text(s, encoding="utf-8")

    # 24g. page dots: a 16 px bar for the current page, in the carousel order
    s = um.read_text(encoding="utf-8")
    if "g_page_order" not in s:
        s = _sub1(s, "    int dot_w = 4, act_w = 14, gap = 6;\n", "    int dot_w = 5, act_w = 16, gap = 6;\n", "page dots size")
        s = _sub1(s, "        gfx_round_rect(g, x, y, w, 4, 2, c, a, 0, 0);\n", "        gfx_round_rect(g, x, y, w, 5, 2, c, a, 0, 0);\n",
                  "page dots height")
        um.write_text(s, encoding="utf-8")

    # 24h. main carousel: Network · Latency · OpenClash · Home · Wi-Fi (ids 0 1 2 stay as they were,
    #      3 = OpenClash, 4 = Latency; swiping follows g_page_order)
    s = um.read_text(encoding="utf-8")
    if "g_page_order" not in s:
        s = _sub1(s, "#define NUM_PAGES 3\n",
                  "#define NUM_PAGES 5\n"
                  "#define PAGE_OPENCLASH 3\n"
                  "#define PAGE_LATENCY   4\n"
                  "/* left to right; ids keep their old meaning (0 network, 1 home, 2 Wi-Fi) */\n"
                  "static const int g_page_order[NUM_PAGES] = { 0, PAGE_LATENCY, PAGE_OPENCLASH, 1, 2 };\n"
                  "static int page_step(int page, int dir)\n"
                  "{\n"
                  "    int pos = 0;\n"
                  "    for (int i = 0; i < NUM_PAGES; i++) if (g_page_order[i] == page) { pos = i; break; }\n"
                  "    pos = (pos + (dir > 0 ? 1 : NUM_PAGES - 1)) % NUM_PAGES;\n"
                  "    return g_page_order[pos];\n"
                  "}\n", "num pages")
        s = _sub1(s, "    for (int i = 0; i < NUM_PAGES; i++) {\n"
                     "        int w = (i == active_page) ? act_w : dot_w;\n"
                     "        gfx_col_t c = (i == active_page) ? th->txt_main : th->txt_muted;\n"
                     "        int a = (i == active_page) ? 245 : 95;\n",
                  "    for (int k = 0; k < NUM_PAGES; k++) {\n"
                  "        int i = g_page_order[k];\n"
                  "        int w = (i == active_page) ? act_w : dot_w;\n"
                  "        gfx_col_t c = (i == active_page) ? th->txt_main : th->txt_muted;\n"
                  "        int a = (i == active_page) ? 245 : 95;\n", "page dots order")
        s = _sub1(s, "    case 1: draw_page_home(g, s, th); break;\n",
                  "    case 1: draw_page_home(g, s, th); break;\n"
                  "    case PAGE_OPENCLASH: sty_page_openclash(g, s, now_ms, th); break;\n"
                  "    case PAGE_LATENCY: sty_page_latency(g, s, now_ms, th); break;\n",
                  "main page cases")
        s = _sub1(s, "                ? ((nv->page + 1) % NUM_PAGES)\n"
                     "                : ((nv->page + NUM_PAGES - 1) % NUM_PAGES);\n",
                  "                ? page_step(nv->page, 1)\n"
                  "                : page_step(nv->page, -1);\n", "drag neighbour page")
        s = _sub1(s, "                        nv.page = (nv.page + 1) % NUM_PAGES;\n"
                     "                    else if (dx > 58 || (fast && dx > 0))\n"
                     "                        nv.page = (nv.page + NUM_PAGES - 1) % NUM_PAGES;\n",
                  "                        nv.page = page_step(nv.page, 1);\n"
                  "                    else if (dx > 58 || (fast && dx > 0))\n"
                  "                        nv.page = page_step(nv.page, -1);\n", "swipe release")
        s = _sub1(s, "                        if (sdx < 0) nv.page = (nv.page + 1) % NUM_PAGES;\n"
                     "                        else if (sdx > 0) nv.page = (nv.page + NUM_PAGES - 1) % NUM_PAGES;\n",
                  "                        if (sdx < 0) nv.page = page_step(nv.page, 1);\n"
                  "                        else if (sdx > 0) nv.page = page_step(nv.page, -1);\n", "swipe fling")
        s = _sub1(s, "        int is_game = (i == 2 || i == 3);\n", "        int is_game = 0;   /* default targets have no games */\n",
                  "latency no game thresholds")
        s = _sub1(s, "    ACT_BEZEL_TOGGLE,\n", "    ACT_BEZEL_TOGGLE,\n    ACT_CLOCK_STYLE,\n", "clock act enum")
        s = _sub1(s, "    case ACT_BEZEL_TOGGLE:\n", "    case ACT_CLOCK_STYLE:\n        sty_clock_set(param);\n        break;\n"
                  "    case ACT_BEZEL_TOGGLE:\n", "clock act handler")
        um.write_text(s, encoding="utf-8")

    # 24b. latency page: default targets follow LAT_DEFAULTS (section 10d)
    s = um.read_text(encoding="utf-8")
    if '"Apple", "Google", "Telegram"' not in s:
        s = _sub1(s, '        "小红书", "B站", "王者荣耀", "和平精英", "Google", "YouTube"\n',
                  "        " + ", ".join(f'"{n}"' for n, _ in LAT_DEFAULTS) + "\n", "latency names")
        s = _sub1(s, "        RGB(251, 113, 133), /* 小红书 */\n"
                     "        RGB(56, 189, 248),  /* B站 */\n"
                     "        RGB(251, 191, 36),  /* 王者荣耀 */\n"
                     "        RGB(52, 211, 153),  /* 和平精英 */\n"
                     "        RGB(96, 165, 250),  /* Google */\n"
                     "        RGB(248, 113, 113), /* YouTube */\n",
                  "        RGB(174, 174, 178), /* Apple */\n"
                  "        RGB(96, 165, 250),  /* Google */\n"
                  "        RGB(42, 171, 238),  /* Telegram */\n"
                  "        RGB(163, 113, 247), /* GitHub */\n"
                  "        RGB(236, 236, 240), /* X */\n"
                  "        RGB(99, 132, 255),  /* Polymarket */\n", "latency colours")
        um.write_text(s, encoding="utf-8")

    # syntax check of the patched screen sources (sections 23 and 24)
    if shutil.which("gcc"):
        inc_ft = ["/usr/include/freetype2"] if Path("/usr/include/freetype2").is_dir() else []
        for src in [ns / "src" / "ui_main.c"] + ([ns / "src" / "gfx.c"] if inc_ft else []):
            subprocess.run(["gcc", "-std=c11", "-fsyntax-only", "-Wall", "-Wextra", "-Wno-unused-parameter", "-D_GNU_SOURCE",
                            f"-I{ns / 'include'}", *[f"-I{p}" for p in inc_ft], str(src)], check=True)
    print("[OK] LCD round 2: English data, latency targets")


LUCI_MAX_CONTENT_UCI = """#!/bin/sh
# U60 Pro: raise LuCI HTTP_MAX_CONTENT from 100 KB to 2 MB so large OpenClash YAMLs upload/save in web UI
if [ -f /usr/share/ucode/luci/http.uc ]; then
	sed -i 's/HTTP_MAX_CONTENT = .*;/HTTP_MAX_CONTENT = 2097152;/' /usr/share/ucode/luci/http.uc
fi
exit 0
"""


def patch_luci_max_content():
    ud = OVERLAY / "etc" / "uci-defaults" / "92-u60-luci-max-content"
    ud.parent.mkdir(parents=True, exist_ok=True)
    ud.write_text(LUCI_MAX_CONTENT_UCI, encoding="utf-8")
    ud.chmod(0o755)
    print("[OK] LuCI: raise HTTP_MAX_CONTENT to 2 MB on boot (92-u60-luci-max-content)")


def patch_openclash_dns_preserve():
    """Keep the user's OpenClash YAML exactly as written.
    Upstream's openclash_custom_overwrite.sh runs on every OpenClash start and edits the
    generated config: in Fake-IP mode it forces domestic DNS (unless respect-rules: true),
    appends carrier / speed test domains to fake-ip-filter and deletes fake-ip-range6.
    Make it stop right after reading its argument, in both the live copy and the backup that
    OpenClash restores from. The custom firewall rules script is separate and left alone:
    it only adds nftables rules and never edits the YAML."""
    marker = "# U60 custom: never edit the user's YAML"
    for ow in (OVERLAY / "etc" / "openclash" / "custom" / "openclash_custom_overwrite.sh",
               OVERLAY / "usr" / "share" / "openclash" / "backup" / "openclash_custom_overwrite.sh"):
        if not ow.is_file():
            continue
        s = ow.read_text(encoding="utf-8")
        if marker in s:
            continue
        s = _sub1(s, 'CONFIG_FILE="$1"\n',
                  'CONFIG_FILE="$1"\n' + marker + " (DNS, fake-ip-filter, fake-ip-range6 stay as set).\nexit 0\n",
                  ow.name + " keep user YAML")
        ow.write_text(s, encoding="utf-8")
    print("[OK] OpenClash: custom overwrite script leaves the user's YAML unchanged")


def patch_ambr_cm_apn_alias():
    """Allow China Mobile data APN aliases (cmnet / cmwap / cmiot / cmiot5g) in u60-modemd
    AMBR Guard 3 so live 5G Session-AMBR (which may report dnn=cmnet when dialing CMIOT5G)
    is not falsely discarded as stale."""
    md = OVERLAY / "usr" / "sbin" / "u60-modemd"
    s = md.read_text(encoding="utf-8")
    if "'cm_data'" not in s:
        s = _sub1(
            s,
            "function apn_alias_group(s) {\n"
            "\tif (s == 'ctnet' || s == 'ctlte') return 'ct_data';\n",
            "function apn_alias_group(s) {\n"
            "\tif (s == 'cmnet' || s == 'cmwap' || s == 'cmiot' || s == 'cmiot5g') return 'cm_data';\n"
            "\tif (s == 'ctnet' || s == 'ctlte') return 'ct_data';\n",
            "u60-modemd apn_alias_group",
        )
        md.write_text(s, encoding="utf-8")
    print("[OK] Modem: China Mobile APN alias group (cmnet/cmwap/cmiot/cmiot5g) for AMBR")


def _refuse_git_checkout():
    """The patcher rewrites files in place. In a git checkout that means patched output in
    the working tree, which then gets committed by mistake. Require --in-place there
    (CI passes it); for local tests use tools/patch-test.sh, which patches a throwaway copy."""
    import sys
    if "--in-place" in sys.argv[1:] or not (ROOT / ".git").exists():
        return
    sys.exit(
        "apply_patches.py changes files in place, and " + str(ROOT) + " is a git checkout.\n"
        "Run tools/patch-test.sh to patch a temporary copy instead, or pass --in-place\n"
        "if this checkout is a build tree (CI does this)."
    )


if __name__ == "__main__":
    _refuse_git_checkout()
    patch_config()
    install_liquid_theme()
    install_u60_i18n()
    patch_u60_ctl()
    patch_mobile_console()
    patch_tproxy_table354()
    patch_native_screen()
    patch_ipa_keep_openclash()
    patch_wifi_keep_txpower()
    patch_ipcheck_proxy()
    patch_sms_raw_and_i18n()
    patch_speedtest_i18n()
    patch_lcd_polish()
    patch_obsidian_themes()
    patch_cover_styles()
    patch_euicc_hero()
    patch_ota()
    patch_liquid_glass()
    patch_upstream_i18n_fixes()
    patch_lost()
    patch_simlock()
    patch_keypad_glyph()
    patch_cover_locked_delete()
    patch_dhcp_force()
    patch_ui_styles()
    patch_ui_round2()
    patch_ui_motion()
    patch_ui_pet()
    patch_web_motion()
    patch_u60_attr_i18n()
    patch_luci_max_content()
    patch_openclash_dns_preserve()
    patch_ambr_cm_apn_alias()
    patch_installer()
    print("=== All custom U60 Pro v6 patches applied cleanly! ===")
