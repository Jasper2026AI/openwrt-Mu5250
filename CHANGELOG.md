# Changelog / 更新记录

Changes in [Jasper2026AI/openwrt-Mu5250](https://github.com/Jasper2026AI/openwrt-Mu5250), one entry per GitHub Release (`build-<run number>`), newest first. Run numbers with no release were failed or cancelled builds; their changes are in the next release. Dates are China time (UTC+8). What the fork adds overall: [docs/FORK.md](./docs/FORK.md).

[English](#english) · [简体中文](#简体中文)

---

## English

### Next build
- Upstream sync to 25f30c7 (Jack-bin183/openwrt-Mu5250):
  - Dual-SIM / Internal SIM (Slot 2) fix (Issue 59): explicitly bind WDS subscription (`SUB=1/2` instead of `SUB=0`) when both SIMs are provisioned, read IMSI from the active UIM slot for auto APN, and wait on secondary NAS registration when `SUB=2`; `u60-nas-ctl` adds `QMI_NAS_BIND_SUBSCRIPTION` / `QMI_WMS_BIND_SUBSCRIPTION` and `nas-poll` so `u60-modemd`, `u60-ctl` and `u60-qmi-diag` query `SECONDARY_GW` on Slot 2; active slot detection prioritizes live `WDS_SUBSCRIPTION` so a removed SIM cannot poison it; fix `type()` guard in `u60-modemd`.
  - Signaling capture P3-F (community PR 60): decode NSA uplink embedded NR RRC and NB-IoT RRC (`*_NB` channels) with strict UPER fallback for unmapped OTA versions; tiered retention budgets (`Raw (full)` / `Smart compact` / `Key events first`) with Paging/AUX sampling and first MIB/SIB safeguard; per-cell quality and source health stats; default polling profile switched to Performance (`10 µs` idle wait), readable protocol labels next to Log IDs, and simplified LuCI & `/u60/` capture UI.
- English for 75 new signaling P3-F UI strings in LuCI and `/u60/`.
- Session-AMBR (contracted speed) on China Mobile IoT/5G SIMs: add `cmnet` / `cmwap` / `cmiot` / `cmiot5g` to `u60-modemd`'s APN alias group so live 5G AMBR packets reporting `dnn: cmnet` while dialed on `APN=CMIOT5G` are no longer discarded as stale.

### build-62 (2026-12-19)
- Upstream sync to 027ea82 (Jack-bin183/openwrt-Mu5250):
  - Slot 2 IMEI (IMEI2): read from the modem's second subscription (DMS sub 2), shown on /u60/, written and restored from LuCI Tools, with a factory backup.
  - VoLTE/VoWiFi calls: INVITE retransmissions and late CANCEL handled without dropping a connected call's audio; SIP rport filled in; audio reordered by RTP timestamp; better G.711 downsampling.
  - Push notifications: SMS delivery is tracked per destination, so a failed channel is retried and the SMS is only auto-deleted after it reached every destination.
  - Signaling capture (community PR 50): NR and LTE RRC configuration, measurement and bearer evidence, NAS snapshots told apart from over-the-air messages, clock domains, B821 cadence; large signaling reads stream in LuCI and the neighbor page keeps working if the signaling list fails.
  - Fixes: IPA settings are read line by line so u60-modemd no longer misreads them; the phone page no longer mistakes scrolling for the keyboard opening.
- English for 111 new strings (signaling flow chart, IMEI2, neighbor page).
- Exit IP check, proxy card: shows the OpenClash exit instead of the cellular IP. When ip.sb failed through the proxy, the check fell back to myip.ipip.net, a mainland site that rule mode sends DIRECT, so the card often showed the cellular IP. It now asks only overseas services (ip.sb, then Cloudflare's trace page, then ipify), waits longer for the first answer so Smart groups can pick a node, and says so when a rule still sends the request DIRECT (same address as the cellular exit).
- LCD OpenClash page: lists up to 96 policy groups and 64 nodes per group. It stopped at 48 groups and 32 nodes, so large configs lost their last groups (for example everything after Speedtest) and the end of the GLOBAL list.

### build-61 (2026-12-19)
- Liquid theme: keep inactive LuCI CBI tab panels hidden (`overflow: hidden` + `pointer-events: none`) and scope `overflow: visible` to the active tab (`[data-tab-active="true"]`) only. Fixes transparent overflow from preceding inactive tabs blocking clicks on inputs in multi-tab pages (such as OpenClash Overwrite Settings → Smart Settings → Policy Priority), while preserving the dropdown clipping fix near the bottom of cards.

### build-60 (2026-12-18)
- Pixel cat on the LCD: an orange pixel cat (CC0 sprites from LuizMelo's Pet Cats Pack) lives on the screen.
  - Home page (iOS, Google and Nothing styles): it sits next to the greeting and follows the device. It stretches when the screen wakes, walks with traffic and runs on fast downloads, lies down on the charger, meows for a new SMS or an incoming call, sleeps at night and in airplane mode, and sits with a question mark when there is no signal.
  - Lock screen: it walks in, stretches, sits for a while, then lies down and falls asleep above "Swipe up to unlock". On the charger it dozes next to a battery that shows the charge.
  - Speed test: it runs along the chart as the test progresses, faster on faster links, and meows when the test is done.
  - Lost mode: it sits on the lost card and asks to be taken home.
  - Turn it off in Display → UI style → Pixel cat. The setting is kept across upgrades.
  - Battery: the cat animates only while the screen is on and it is on screen, at about 2 to 18 frames a second depending on the pose. It stays still with the battery under 20 % and no charger, after half a minute asleep, and after a minute of sitting idle.

### build-59 (2026-12-17)
- Upstream sync to 4533ec5 (Jack-bin183/openwrt-Mu5250):
  - Installs no longer roll back when the build machine used a restrictive umask: file modes are normalized when building, packaging and installing, and rollback reports show more.
  - Hardware offload: IPv4 upload NAT is offloaded again; Wi-Fi uses the stock AP-mode IPA setting (gIPAConfig 0x6d), which fixes Wi-Fi receive buffer starvation and offloads both directions. Single-user TX beamforming stays on.
  - The router's TCP receive buffer can grow to 16 MB again (faster proxied downloads); incoming TCP MSS is clamped to 1360 / 1340 for carriers with a 1400-byte MTU.
  - Wi-Fi TX power: new default 30 dBm on every band and an 8–30 dBm range. The driver still limits it to the legal maximum for the country and channel. Your current TX power settings are kept: upstream's one-time upgrade to 30 dBm is not applied here.
- English for the two new TX power messages.

### build-58 (2026-12-17)
- /u60/ and LuCI in English: no more half-translated text. The IPA hardware offload card read "纯Software forwarding", "Unload" and "透明m流"; it is now fully English, as are 30 other strings in signaling capture, email push, eSIM and the speed test page.
- Placeholders, tooltips and accessibility labels follow the language too (for example the APN, idle wait and Lost & Found note fields, and the Wi-Fi QR button). Switching /u60/ back to Chinese restores them.
- Messages from the device (IPA offload errors, signaling decoder notes) are translated.
- The English check now reads HTML templates, attributes and device messages, and was confirmed by loading /u60/ in a browser and opening every tab.

### build-57 (2026-12-17)
- LCD motion: live speed, data used, battery and signal numbers slide to new values (0.3 s) instead of jumping; the page carousel settles into place after a swipe (and springs back on a short swipe); the lock cover and the pull-down shade use the same curves, ease-in when leaving and ease-out when arriving. The screen only runs at 60 fps while something moves.
- With the battery under 20 % and no charger, LCD animations are skipped and values change at once.
- Web: live speed slides to new values on /u60/ and on the LuCI Overview and Cellular pages. With "reduce motion" turned on in the phone or computer, /u60/ and LuCI play no animations or transitions.
- Each GitHub Release has an animated GIF of the LCD pages (lock screen unlock and every home page), rendered in CI with the same code as the device. docs/FORK.md shows the latest one.

### build-56 (2026-12-17)
- Upstream sync to dd40d3f (Jack-bin183/openwrt-Mu5250): Wi-Fi hardware offload.
  - Qualcomm IPAv5.5 + WCN7851 WDI3 hardware forwarding is on by default for Wi-Fi clients: after the first 5 packets of a connection, direct (non-proxied) IPv4 NAT and IPv6 traffic is forwarded by the IPA coprocessor instead of the CPU. USB tethering stays on software CDC-NCM, which works on every OS without drivers.
  - Proxied traffic still goes through OpenClash TPROXY; nftables raw notrack keeps it out of the offload path.
  - Your OpenClash settings are left alone. Upstream turns on OpenClash's mainland bypass when offload starts and restarts OpenClash; this build does neither. With the bypass off, mainland traffic keeps going through OpenClash and is simply not offloaded.
  - Offloaded bytes are added to the home page live speed and the data quota. The live speed keeps our window of at least 0.9 s, which now also restarts when the offload counters reset.
  - Turn offload on or off without a restart on the Kernel Modules page or in /u60/.
- English for the 37 new offload strings.
- OpenClash keeps your YAML as written: the firmware's custom overwrite script no longer edits it on every start. It used to append carrier and speed test domains to fake-ip-filter and delete fake-ip-range6 (and, without respect-rules: true, replace the DNS servers). The custom firewall rules script stays; it only adds nftables rules and does not touch the YAML.

- Upstream sync to 1509f65 (Jack-bin183/openwrt-Mu5250):
  - Email forwarding: SMS, calls and voicemails can be forwarded by SMTP email (SSL 465 / STARTTLS 587, several recipients, server settings filled in from the address for QQ, 163, 139, Gmail, Outlook and iCloud). Set it up under SMS & Tools → Push Notify, next to WeCom, Telegram, Webhook and Bark.
  - HD voice: VoNR / VoLTE calls, the web phone and voicemail now run at 16 kHz wideband instead of 8 kHz. SIP extensions can use G.722 wideband and fall back to G.711 automatically.
  - Signaling capture: new "5G NR · RRC only" and "5G NR · standalone NAS" modes, steadier ordering of DIAG batches, NAS embedded in RRC is linked to its container, and a new sequence diagram of NR / LTE procedures (registration, attach, PDU session, RRC setup and so on) in LuCI and /u60/.
  - Optional slow-gap trace for signaling capture (diagnostics only, off by default).
- English for the 128 new strings (email push, voice, signaling modes and the sequence diagram). The English check now also covers /u60/sig-flow.js.

- LuCI in English: confirmation dialogs are translated too. Dialog titles (for example "Enable external kernel module support") and the browser's own confirm / prompt boxes used to stay Chinese, and the kernel module dialog's button read "ConfirmEnable"; it now reads "Enable" / "Restore".
- English for messages that come back from the device: kernel module upload / unload / delete errors, full band scan progress, speed test errors, eUICC busy notice, USB Ethernet client names, default custom theme names.
- The English check in CI also flags translations that join two words without a space.

### build-54 (2026-12-16)
- Upstream sync to c79f8eb (Jack-bin183/openwrt-Mu5250), mostly signaling capture:
  - 4G LTE signaling is read from the DCI plaintext queue: no 1016-byte truncation and no QMI polling. A new "4G LTE only" capture mode uses only that queue.
  - Sturdier DIAG capture: safer start and stop, zlog recovery after bursts, large RRC messages assembled correctly, duplicate records removed.
  - Polling policy for signaling capture: Power saving / Balanced / Performance (1500 / 750 / 250 µs idle wait), or your own value from 0 to 5000 µs. Polling speeds up for six seconds after each re-registration.
  - New stats in the Signaling and Neighbors pages: DIAG observed vs. matched, header-only records, slot and poll interval P99, ring queue drops, per-log counters.
  - Neighbors and signaling capture no longer fight over the DIAG channel: while capture runs, neighbor measurement and full scan wait and the page says why (community PR 46).
  - Modem daemon timers use the monotonic clock, so a clock jump (NTP sync, time zone) no longer stalls or floods traffic saving, USB rebind, charge policy and battery reads.
  - /u60/ app cache key bumped so phones load the new app.js.
- English for the 53 new signaling and neighbor strings in LuCI and /u60/.

### build-53 (2026-12-14)
- Upstream sync to 56fd3a4 (Jack-bin183/openwrt-Mu5250):
  - APN: a manual APN no longer locks you out after a SIM swap, eSIM switch or MBN refresh. The modem's default data profile is only written after it is read back and verified; IMS / SOS / emergency profiles are never touched (community PR 42).
  - Dual-stack WDS: IPv4 and IPv6 sessions start and stop in order, and a restart waits for the old sessions to close before redialling (community PR 43).
  - Ethernet PDP type: dial parameters are fixed and AT data activation is guarded (community PR 44).
  - Upstream's own fix for the procd `libc-compat.h` build error replaces ours, and a changed procd patch now forces a procd rebuild.
- English for the new APN message.

### build-52 (2026-12-14)
- Latency page: Telegram is measured against its Singapore data centre (DC5, `http://91.108.56.130/api`) instead of the telegram.org website in Europe, which showed far higher latency than the app sees. A saved telegram.org target from earlier builds switches to the new default.
- Speed Test page is now in English: the menu entry, all labels, buttons, settings and status messages. The backend log and node names stay as reported. The Kernel modules menu entry is in English too.
- Latency page: X is measured against its static CDN (`https://abs.twimg.com/favicon.ico`, about 140 ms through the proxy) instead of x.com (about 220 ms). A saved x.com target from earlier builds switches to the new default.

### build-51 (2026-12-13)
- Upstream sync to 6053dcd (Jack-bin183/openwrt-Mu5250):
  - Signaling capture: high-rate 4G/5G RRC and NAS capture with capture modes (all / plain NAS / RRC / NR / LTE), SHT labels, optional local NAS decryption with your own keys, JSONL and Wireshark PCAP / PCAPNG export (community PR 36). Polling backs off when the link is quiet.
  - New LuCI page Services → Kernel modules: load external 5.15 .ko modules (BBR + fq, r8152 USB Ethernet, USB serial and others), install your own .ko and export an on-device SDK. Enabling it re-signs the boot partition of the active slot after a stock backup; it stays off until you turn it on.
  - SMS: the oldest messages are archived to /data before the modem's 50-slot SMS store fills up, so incoming SMS are no longer rejected.
  - Band locking keeps bands that are not shown and the NSA band mask, and unlock / reset results are checked strictly.
  - Wi-Fi repeater waits for the STA link before asking for an address; boot fixes for permissions and B-slot support; iOS home-screen web app safe area; voicemail marked read when played.
- English for the new kernel modules, signaling and band locking texts (269 phrases).
- Build fix: the updated procd patch from upstream called `ignore()` in `state.c` without including `libc-compat.h`, which fails with `-Werror` (build 50 failed there).

### build-48 (2026-12-13)
- OpenClash on the LCD and in /u60/: Smart proxy groups (for example `TW01_SMART`) are listed with the other groups.
- OpenClash DNS: when your YAML sets `respect-rules: true`, the fork's overwrite script no longer forces `respect-rules: false` and the AliDNS / DNSPod nameservers, so the DNS setup in your YAML survives restarts and upgrades. The domestic speed test `fake-ip-filter` entries are still added.

### build-46 (2026-12-13)
- LuCI accepts forms and uploads up to 2 MB (was 100 KB), so large OpenClash YAML files upload and save in the web UI. A first-boot script (`/etc/uci-defaults/92-u60-luci-max-content`) raises `HTTP_MAX_CONTENT` in LuCI's `http.uc`.

### build-45 (2026-12-13)
- LuCI Liquid theme: dropdowns near the bottom of a page (for example OpenClash "GitHub Address Proxy") open in full instead of a squashed strip.

### build-44 (2026-12-12)
- LuCI SMS & Tools → IMEI & Speedtest: the speed test card and page title are fully English in English mode (they were half translated).

### build-43 (2026-12-12)
- LCD carousel gets two pages: Network · Latency · OpenClash · Home · Wi-Fi.
  - OpenClash: on/off switch, current node with group and delay, rule / global / direct, the three fastest nodes (tap to switch), node test and exit IP.
  - Latency: average, reachable count and route, six targets with quality.
- Default latency targets: Apple, Google, Telegram, GitHub, X, Polymarket. Targets changed in LuCI are kept.
- Lock clock styles (Display → UI style → Lock clock, kept across upgrades): default, stacked, one line, offset, dial.
- LCD default UI style is now Google (glass). The first boot of this build switches the LCD to it once; a style chosen afterwards sticks.
- English LCD: speedtest nodes and messages and exit-IP locations are shown in English (known places and messages, pinyin for the rest).
- Live speed: the rate is measured over at least 0.9 s and restarts when the WAN interface changes, so short reads no longer inflate peaks. The Google home bar follows the live value and shows the recent peak.
- Wi-Fi page: 2.4G and 5G both show their bandwidth; the header lists every running band, and the second tile becomes 6G when 6G runs instead of 5G.
- Network page: the Auto / 5G only / 4G shortcuts and the tool buttons share one style, as they all open a page.
- Lost & Found: the owner's note is larger and bold.
- UI review fixes:
  - Sub-page choice buttons follow the style, and small tap targets are at least 34 px tall.
  - Toggle cards lose the blue outline.
  - Shade: the Apps tile reads "Games · Tools", and the list fades out at the bottom.
  - iOS lock rings: labels sit under the rings.
  - Google: lock screen centred, lock icon inline with the hint, one icon colour in settings, Wi-Fi glyph in the clients card.
  - Nothing: darker label on the white card.
  - Larger page dots.
  - English wording: Notifications, Network, Temperature, cycles, "1 online".

### build-42 (2026-12-11)
- LCD "Blend into bezel" switch (Display → UI style, on by default, kept across upgrades): on draws the iOS / Google / Nothing styles on pure black; off brings back the coloured glow wallpapers behind the glass, full screen. The edge fade to black is gone, so the whole screen is usable again.
- LCD pull-down shade (UI styles): the brightness drag area now matches the slider. Before, it covered the lower toggles (bypass power, apps, settings), so taps there changed the brightness.
- LCD settings: tapping the certification row opens a full-size CCC mark with the CMIIT ID, in every UI style and in Classic.

### build-41 (2026-12-11)
- LCD UI styles get their own page layouts instead of re-coloured classic pages: lock screen, home, pull-down shade, network page and settings are redrawn for iOS, Google (Material 3) and Nothing, and every sub-page header follows the style.
  - iOS: bold clock with four ring widgets, home widgets (speed bars, activity-style data rings, battery, clients, carrier), Control Centre style shade, grouped lists.
  - Google: two-tone clock, greeting, primary-colour speed card with a wavy bar, wavy data ring, cookie-shaped clients card, pill buttons and one-piece rounded lists.
  - Nothing: dot-matrix clock and numbers, dot rings and dot bars, white signal card, dotted separators.
- Glass variants are dark glass: dimmer glows kept away from the edges and a fade to black at the borders.

### build-40 (2026-12-11)
- Changelog: this file.
- Upstream 32450d5 / a1fe400 / 0a74e21 / 706a686:
  - Uploads through OpenClash (TPROXY) to fast Wi-Fi 7 clients no longer stall at 0 Mbps for a few seconds.
  - China Telecom AMBR and 5QI/QCI are shown.
  - Upgrades and rollbacks are more robust.
  - Fixed a modem (MPSS) crash loop caused by the QoS query.
  - An NR secondary carrier that is configured but not active shows "Inactive" instead of -140 dBm.
- CI: the toolchain cache follows the OpenWrt version the build checks out. Upstream now builds from the v25.12.6 tag instead of the openwrt-25.12 branch.
- LCD UI styles: iOS, Google (Material 3) and Nothing, each with a glass effect switch (themes 71–76), under Display → UI style. Classic keeps every existing theme.
  - Nothing draws large numbers as a dot matrix, with dotted bars and rings.
  - Google has wavy progress bars, Material switches and rounder cards.
  - iOS has green switches and iOS colours.
- The LCD defaults to English when no language was ever chosen, and keeps the chosen language across upgrades. The first boot of this build switches the LCD to English and the iOS glass style once.

### build-39 (2026-12-10)
- `/u60/`: the "Remember login" label is translated, and no stray Chinese is left in "… minutes ago" style times.

### build-38 (2026-12-10)
- LCD arcade redesigned in Liquid Glass style, now six games:
  - 2048, Snake, Flappy and Minesweeper are redrawn.
  - Tetris and Ballz are new.

### build-37 (2026-12-10)
- Upstream 8e6c7b1:
  - 5 GHz "minus" channels (40, 48, …, 153, 161) get their full 80/160 MHz, and channel 165 is held at 20 MHz. This replaces our own HT40 patch.
  - Type-C USB network adapters survive being unplugged and plugged back in.
  - Carrier aggregation (SCC) state refreshes live.
- LuCI Status → Overview → Port status shows the ports as wide tiles packed from the left. Each tile has the name on top, the port icon and link state on the left, TX/RX on the right and the zone colour bar along the bottom.
- New fork guide: docs/FORK.md (features and where to find them, getting builds and online updates, building from source). The README links to it.

### build-35 (2026-12-09)
- DHCP serves the LAN right after boot (`dhcp.lan.force=1`). After a reboot, Wi-Fi clients could wait minutes for an address and the web console would not open.
- With the screen PIN on, notifications can no longer be deleted on the lock screen. The swipe shows a grey "Locked" cue and asks you to unlock first.
- Upstream 3e7a65a: new speed test page on the LCD, "Remember login", and a fix for a USB host-mode bridge crash. The new text has English translations.

### build-34 (2026-12-09)
- LuCI opens in English by default. Switch the language under System → System → Language and Style.
- Fixed 5 GHz falling back to 20 MHz on channels 40, 48, …, 153 and 161.
- LCD Lost & Found card: QR code on top, the owner's note under it.
- Upstream 5a89e41: shortcut-fe unload, upload stall fix, 6 GHz regulatory rules. The Wi-Fi country code now uses upstream's code and applies without a reboot.
- CI: ccache up to 6 GB.

### build-33 (2026-12-09)
- SIM binding could not be turned on. Fixed two causes:
  - ICCIDs with letters (China Mobile) are now read correctly.
  - Debug output from the helper tool no longer gets in the way.
- Faster builds: host tools and the cross toolchain are cached, and ccache now hits for the cross compiler. A build takes about 20 minutes.

### build-32 (2026-12-09)
- **Lost-device alerts:**
  - Lost & Found note and QR code on the lock screen.
  - Alerts with the cell location when the SIM is swapped, the device powers on, or the battery runs out.
  - Lost mode: forced screen PIN, hidden notifications, PIN needed to power off, location reports at a set interval.
  - SMS commands from trusted numbers.
- **SIM lock:**
  - SIM PIN on/off, change, and unblock with the PUK.
  - Optional saved PIN to unlock at boot. It is not tried when only one attempt is left.
  - PIN/PUK pad on the LCD.
  - SIM binding: a card that is not trusted cuts client internet, turns on lost mode and sends an SMS to the trusted numbers. Trust a new card with the screen PIN.
- LCD Liquid Glass: round PIN-pad keys, a rounded backspace key, and a glass highlight that follows the rounded corners.
- LCD English: the swipe-to-delete cue fits its red box. The layout audit now also covers swipes, pop-ups, PIN pads and toasts.
- CI: gfx.c is only syntax-checked where the FreeType headers are installed.

### build-30 (2026-12-09)
- Upstream 2fef4b3: USB Ethernet bridging, signaling capture truncation, LTE-only network mode fix.
- English for the signaling capture page (DIAG statistics, truncated records, timing hints). No more full-width brackets on English screens.
- CI: the download and ccache caches actually work now.

### build-29 (2026-12-08)
- Release notes have an English section first, then a Chinese one. The update screen on the device follows the LCD language.
- Fixed half-translated English on the web console and the LCD.
- Upstream 41a7dcb: high-speed rail mode, and a fix for false 5G NSA in 4G-only mode. English everywhere, with an "HSR" badge on the LCD.

### build-28 (2026-12-08)
- **Liquid Glass look:**
  - LCD theme 70.
  - `/u60/` mobile console: glass cards and a floating tab bar.
  - LuCI Liquid theme, redesigned to match.
- Update pages say that a build that fails to boot rolls back to the previous one first.
- Upstream 73f0257: screen-settings crash fix, eUICC refresh.

### build-25 (2026-12-08)
- Online update: fixed a false "not enough space" error caused by BusyBox `df` line wrapping.

### build-24 (2026-12-08)
- Upstream db86663: Ethernet PDU sessions, A/B rollback, 5G/5G-A carrier aggregation stability, USB 3.x SSP. The new text has English translations.

### build-23 (2026-12-07)
- **Online update (OTA):**
  - Check, get notified of and install new builds from the LCD (Settings → System Update), LuCI (System → Online Update) or `/u60/`.
  - The download is checked with SHA-256. Settings are kept.
  - Needs ≥ 30 % battery or USB power.
- Upstream cef2598: shared Wi-Fi status cache, no `wlan.ko` log spam, Argon CSS fixes.
- LuCI eSIM header card stays readable on dark themes.
- LCD battery page: English mode descriptions stay inside their card.

### build-21 (2026-12-07)
- Upstream 9364e24: three-mode charging policy, Wi-Fi apply fix, eSIM page header, reboot error messages. English for the charging and power states.

### build-20 (2026-12-06)
- Five lock screen styles on the LCD: rings, capsules, info cards, live speed, minimal.
- LuCI Tools: layout fixes for the latency-site rows and the device tab cards.
- CI catches Chinese left on English screens and Simplified characters on Traditional screens.
- CI moved to Node 24 actions. The download cache lives outside the clone.

### build-18 (2026-12-06)
- Six *Obsidian accent* LCD themes with controls tinted to match.
- CI builds on every push, with download and ccache caches and an LCD screenshot audit job.
- LCD: two-tap SMS delete, English labels that fit, editable latency-test targets (also in `/u60/`), light-theme lock screen shadows, Traditional Chinese fixes.
- Upstream eec108b: full NR/LTE secondary-cell signal metrics and a mobile carrier table layout, with English labels.

### build-17 (2026-12-05)
- SMS text and other user content are never translated, in every language. The English UI is complete.
- Upstream 7785c02: built-in eUICC (eSIM) writer, live NR/LTE signaling, PLMN lock, APN scoping.

### build-16 (2026-12-04)
- Source files updated in bulk (upload).

### build-15 (2026-12-04)
- English clean-up across the LuCI locks page, `/u60/` and the LCD network-control layout.

### build-14 (2026-12-04)
- Liquid theme CSS fixes, SFE/OpenClash direct traffic fix, guest Wi-Fi and client blocking, network control, `/u60/` English, IP check spinner.

### build-13 (2026-12-04)
- LCD: StandBy desk clock, 60-second traffic waveform, SMS one-time-code pop-up, client blocking, timed guest Wi-Fi with QR code.
- Wi-Fi live status in English; LCD tap-to-wake and exit-IP layout; vector D-pad arrows.
- Build fix for a screen ID clash with upstream, plus a quick compiler pre-check.

### build-10 (2026-12-03)
- Four games on the LCD: 2048, Snake, Flappy, Minesweeper.
- Polished LCD lock screen, PIN pad and Settings; version display and `/u60/` cache fixes.

### build-8 (2026-12-03)
- No Chinese left in English mode across LuCI, `/u60/` and the LCD.
- Upstream sync: A/B slots, CDC-NCM.

### build-7 (2026-12-02)
- English for ten LuCI pages, a full English LCD, and flicker-free `/u60/`.

### build-6 (2026-12-02)
- Liquid theme v5. Simplified Chinese / Traditional Chinese / English for the web console, `/u60/` and the LCD. Collapsible OpenClash groups.

### build-5 (2026-12-01)
- First build with this fork's patches: Liquid theme, three languages, the full OpenClash UI on the LCD, the TPROXY rule fix, and OpenClash and Mihomo bundled.

### build-2 (2026-12-01)
- First cloud build of upstream with GitHub Actions.

---

## 简体中文

### 下一个版本
- 同步上游 25f30c7（Jack-bin183/openwrt-Mu5250）：
  - 双卡 / 内置 SIM（卡槽 2）拨号与信号修复（Issue 59）：双卡在位时明确绑定 WDS 订阅（`SUB=1/2` 取代 `SUB=0`），从当前启用卡槽读取 IMSI 自动匹配 APN，并在 `SUB=2` 时等待副卡 NAS 注册；`u60-nas-ctl` 新增 `QMI_NAS_BIND_SUBSCRIPTION` / `QMI_WMS_BIND_SUBSCRIPTION` 与 `nas-poll`，让 `u60-modemd`、`u60-ctl`、`u60-qmi-diag` 使用内置卡时正确查询 `SECONDARY_GW`；优先依据实时 `WDS_SUBSCRIPTION` 判定启用卡槽，防止拔除实体卡后残留状态干扰；修正 `u60-modemd` 的 `type()` 语法。
  - 信令采集 P3-F（社区 PR 60）：支持解码 NSA 上行内嵌 NR RRC 与 NB-IoT RRC（`*_NB` 通道），未知 OTA 版本号改为 UPER 严格往返尝试解码；新增分级保存策略（原始完整 / 智能精简 / 关键事件优先）、寻呼与 AUX 抽样及首份 MIB/SIB 保底；新增小区质量与来源健康度统计；默认轮询改为高性能（`10 µs`），统计表 Log ID 旁增加协议标签，并简化 LuCI 与 `/u60/` 采集界面。
- 补齐 LuCI 与 `/u60/` 新增的 75 条信令 P3-F 英文翻译。
- 签约速率（Session-AMBR）兼容移动物联/5G APN：在 `u60-modemd` 的 APN 别名组补充 `cmnet` / `cmwap` / `cmiot` / `cmiot5g`，修复使用 `CMIOT5G` 拨号而 5G 核心网下发 `dnn: cmnet` 时签约速率与 QCI 被误判过期而隐藏的问题。

### build-62（2026-12-19）
- 同步上游 027ea82（Jack-bin183/openwrt-Mu5250）：
  - 第二卡槽 IMEI（IMEI2）：从基带第二订阅（DMS sub 2）读取真实值，/u60/ 显示，可在 LuCI 工具页写入或恢复，并保留出厂备份。
  - VoLTE/VoWiFi 通话：正确处理 INVITE 重传和延迟 CANCEL，已接通的通话不再丢声音；补填 SIP rport；音频按 RTP 时间戳重排；G.711 降采样效果更好。
  - 消息推送：按推送渠道分别追踪短信送达，失败的渠道会重试，全部送达后才自动删除短信。
  - 信令采集（社区 PR 50）：解析 NR / LTE 的 RRC 配置、测量和承载证据，区分 NAS 快照与空口消息、时钟域和 B821 节奏；LuCI 大文件信令改为流式读取，信令列表出错时邻区页仍可用。
  - 修复：u60-modemd 逐行读取 IPA 设置，不再解析出错；手机网页滚动时不再误判软键盘弹出。
- 新增 111 条英文（信令时序图、IMEI2、邻区页）。
- 出口 IP 查询的“代理出口”卡片：显示 OpenClash 的出口，不再误显示蜂窝 IP。之前经代理查 ip.sb 失败时会改查 myip.ipip.net，这是国内网站，规则模式下走直连，所以卡片经常显示蜂窝 IP。现在只查海外服务（依次为 ip.sb、Cloudflare trace、ipify），第一个请求等得更久，给 Smart 组留出选节点的时间；若请求仍被规则送去直连（与蜂窝出口相同），会直接标明。
- 小屏 OpenClash 页：策略组最多显示 96 个，每组节点最多 64 个。之前上限是 48 个组、32 个节点，策略组多的配置会丢掉后面的组（例如 Speedtest 之后的全部）和 GLOBAL 列表后半部分。

### build-61（2026-12-19）
- Liquid 主题：仅对当前启用的 LuCI 标签页（`[data-tab-active="true"]`）应用 `overflow: visible`，对未启用的隐藏标签页强制保持 `overflow: hidden` 与 `pointer-events: none`。修复此前为防底部下拉框裁切而放开所有标签容器溢出后，隐藏标签页透明覆盖在当前页上方拦截点击的问题（如 OpenClash「覆写设置 → Smart 设置 → Policy Priority」输入框无法点击编辑），同时保留底部下拉框防裁切效果。

### build-60（2026-12-18）
- 小屏像素小猫：屏幕上住进一只橘色像素猫（素材来自 LuizMelo 的 Pet Cats Pack，CC0 授权）。
  - 主页（iOS、Google、Nothing 风格）：坐在问候语旁边，动作跟着设备状态变化。亮屏时伸懒腰，有流量时走路，高速下载时奔跑，充电时趴下，收到新短信或来电时喵叫，夜间和飞行模式下睡觉，没信号时坐着冒问号。
  - 锁屏：从左边走进来，伸个懒腰，坐一会儿，然后趴在“上滑解锁”上方睡觉。插着充电器时，它靠在显示电量的电池旁打盹。
  - 测速：沿着曲线跟随测速进度奔跑，网速越快跑得越快，测完喵一声。
  - 防丢模式：坐在丢失卡片上，请捡到的人送它回家。
  - 可在“显示 → 界面风格 → 像素小猫”关闭，升级后设置保留。
  - 耗电：只在亮屏且小猫在画面上时才动，按动作每秒约 2～18 帧。电量低于 20% 且未充电、睡着半分钟后、坐着一分钟没事做时，小猫保持静止。

### build-59（2026-12-17）
- 同步上游 4533ec5（Jack-bin183/openwrt-Mu5250）：
  - 编译机文件权限设置异常时，安装后不会再自动回滚：编译、打包、安装三个环节都会修正文件权限，回滚报告信息也更完整。
  - 硬件转发：IPv4 上行 NAT 恢复硬件转发；Wi-Fi 改用原厂 AP 模式的 IPA 参数（gIPAConfig 0x6d），修复无线接收缓冲不足，上下行都能走硬件。单用户波束成形保持开启。
  - 路由器 TCP 接收缓冲上限恢复到 16 MB（走代理下载更快）；入站 TCP MSS 限制为 1360 / 1340，适配 1400 字节 MTU 的运营商网络。
  - Wi-Fi 发射功率：新设备默认 30 dBm，可调范围 8–30 dBm，驱动仍会按国家和信道的法规上限自动限制。你现有的发射功率设置保持不变：上游升级时统一改成 30 dBm 的迁移在本固件中不执行。
- 新增的两条发射功率提示补齐英文。

### build-58（2026-12-17）
- /u60/ 和 LuCI 英文界面不再出现半中半英：IPA 硬件转发卡片之前显示“纯Software forwarding”“Unload”“透明m流”，现已全部改为英文；信令采集、邮件推送、eSIM、测速页另有 30 条文字一并补齐。
- 输入框提示、悬停提示和无障碍标签也随语言切换（如 APN、空闲等待、防丢留言输入框和 Wi-Fi 二维码按钮）。/u60/ 切回中文时会恢复原文。
- 设备返回的提示（IPA 硬件转发错误、信令解码说明）补齐英文。
- 英文检查现在会读取 HTML 模板、属性和设备返回的提示，并在浏览器中打开 /u60/ 逐个标签页核对过。

### build-57（2026-12-17）
- 小屏动效：实时网速、已用流量、电量和信号数值会在 0.3 秒内平滑过渡到新值，不再跳变；左右滑动切页后页面会顺滑归位（滑动距离短时回弹）；锁屏和下拉通知栏使用统一的动画曲线，离开时加速、到位时减速。只有画面在动时才以 60 fps 刷新。
- 电量低于 20% 且未接充电器时，小屏不播放动画，数值直接切换。
- 网页：/u60/ 和 LuCI 概览、蜂窝页的实时网速平滑过渡。手机或电脑开启“减弱动态效果”时，/u60/ 和 LuCI 不播放任何动画与过渡。
- 每个 GitHub Release 附带小屏页面动图（锁屏解锁和各主页），由 CI 用和设备相同的代码生成；docs/FORK.md 显示最新一版。

### build-56（2026-12-17）
- 同步上游 dd40d3f（Jack-bin183/openwrt-Mu5250）：Wi-Fi 硬件转发加速。
  - 高通 IPAv5.5 + WCN7851 WDI3 硬件转发默认对 Wi-Fi 客户端开启：每个连接的前 5 个包之后，不走代理的 IPv4 NAT 和 IPv6 流量改由 IPA 协处理器转发，不再占用 CPU。USB 共享仍用软件 CDC-NCM，所有系统都免驱。
  - 走代理的流量仍经 OpenClash TPROXY；nftables raw notrack 让它不进入硬件转发。
  - 不会改动你的 OpenClash 设置。上游在启用硬件转发时会打开 OpenClash 的“大陆白名单绕行”并重启 OpenClash，本固件两样都不做。绕行关着时，国内流量照常经过 OpenClash，只是不走硬件转发。
  - 硬件转发的流量会计入首页实时网速和流量配额。实时网速保留我们至少 0.9 秒的统计窗口，硬件计数器重置时也会重新开始统计。
  - 可在“内核模块”页或 /u60/ 里免重启开关硬件转发。
- 新增的 37 条硬件转发文字补齐英文。
- OpenClash 完全按你的 YAML 运行：固件自带的自定义覆写脚本不再在每次启动时修改配置。它之前会往 fake-ip-filter 里追加运营商和测速域名、删除 fake-ip-range6（没有 respect-rules: true 时还会替换 DNS 服务器）。自定义防火墙规则脚本保留，它只添加 nftables 规则，不改 YAML。

- 同步上游 1509f65（Jack-bin183/openwrt-Mu5250）：
  - 邮件转发：短信、来电和语音留言可以通过 SMTP 邮件转发（SSL 465 / STARTTLS 587，支持多个收件人；QQ、163、139、Gmail、Outlook、iCloud 邮箱会自动填好服务器）。在“短信与工具 → 消息推送”里设置，和企业微信、Telegram、Webhook、Bark 并列。
  - 高清语音：VoNR / VoLTE 通话、网页电话和语音留言从 8 kHz 升级为 16 kHz 宽频；SIP 分机支持 G.722 宽频，并能自动回退到 G.711。
  - 信令采集：新增“5G NR · 仅 RRC”和“5G NR · 独立 NAS”模式，DIAG 批次顺序更稳，RRC 里内嵌的 NAS 会关联到对应容器，并新增 NR / LTE 流程时序图（注册、附着、PDU 会话、RRC 建链等），LuCI 和 /u60/ 都能看。
  - 信令采集新增可选的慢间隔追踪（仅用于诊断，默认关闭）。
- 新增的 128 条文字补齐英文（邮件推送、语音、信令模式和时序图）。英文检查也覆盖了 /u60/sig-flow.js。

- LuCI 英文界面：确认对话框也会翻译了。之前对话框标题（如“确认启用外部内核模块支持”）和浏览器自带的确认、输入框仍是中文，内核模块对话框的按钮显示为 “ConfirmEnable”；现在显示为 “Enable” / “Restore”。
- 设备返回的提示补齐英文：内核模块上传、卸载、删除的错误，全频扫描进度，测速错误，eUICC 处理中提示，USB 有线网卡的客户端名称，自定义主题默认名称。
- CI 的英文检查也会找出两个单词没有空格、被连在一起的译文。

### build-54（2026-12-16）
- 同步上游 c79f8eb（Jack-bin183/openwrt-Mu5250），以信令采集为主：
  - 4G LTE 信令改从 DCI 明文队列读取，不再有 1016 字节截断，也不占用 QMI 轮询。新增“仅 4G LTE”采集模式，只用这个队列。
  - DIAG 采集更稳：启停更安全、突发后能恢复 zlog、大 RRC 消息能正确拼装、重复记录会去掉。
  - 信令采集新增轮询策略：省电 / 均衡 / 高性能（空闲等待 1500 / 750 / 250 µs），也可自填 0–5000 µs。每次重新注册网络后自动加速轮询 6 秒。
  - 信令页和邻区页新增统计：DIAG 观测与匹配数、仅日志头记录、槽间隔和轮询 P99、环队列丢弃、分日志计数。
  - 邻区测量和信令采集不再抢 DIAG 通道：采集期间邻区测量和全频扫描会等待，页面会说明原因（社区 PR 46）。
  - 基带守护进程的计时改用单调时钟，系统时间跳变（NTP 同步、改时区）不会再让流量保存、USB 重连、充电策略和电池读数卡住或狂刷。
  - /u60/ 页面更新缓存版本号，手机会加载新的 app.js。
- LuCI 和 /u60/ 新增的 53 条信令、邻区文字补齐英文。

### build-53（2026-12-14）
- 同步上游 56fd3a4（Jack-bin183/openwrt-Mu5250）：
  - APN：换 SIM 卡、切换 eSIM 或 MBN 刷新后，手动 APN 不会再导致无法联网。基带默认数据配置只在回读校验通过后才写入，IMS / SOS / 紧急呼叫配置不会被改动（社区 PR 42）。
  - 双栈 WDS：IPv4 和 IPv6 会话按顺序启动和关闭，重启时等旧会话关闭后再重拨（社区 PR 43）。
  - Ethernet 类型 PDP：修正拨号参数，并为 AT 数据激活加了防护（社区 PR 44）。
  - procd `libc-compat.h` 编译问题改用上游自己的修复，procd 补丁变化时会强制重新编译 procd。
- 新增 APN 提示的英文。

### build-52（2026-12-14）
- 延迟页：Telegram 改为测新加坡数据中心（DC5，`http://91.108.56.130/api`），不再测欧洲的 telegram.org 官网，后者测出的延迟远高于 App 实际体验。之前保存过 telegram.org 的会自动换成新默认值。
- 网络测速页面支持英文：菜单名、所有标签、按钮、设置和状态提示。后端日志和节点名称按原样显示。“内核模块管理”菜单项也改为英文。
- 延迟页：X 改为测其静态 CDN（`https://abs.twimg.com/favicon.ico`，走代理约 140 ms），不再测 x.com（约 220 ms）。之前保存过 x.com 的会自动换成新默认值。

### build-51（2026-12-13）
- 同步上游 6053dcd（Jack-bin183/openwrt-Mu5250）：
  - 信令抓取：4G/5G RRC 与 NAS 高频采集，可选采集模式（全部 / 仅明文 NAS / RRC / NR / LTE），标注 SHT，可用自己的密钥本地解密 NAS，支持导出 JSONL 和 Wireshark PCAP / PCAPNG（社区 PR 36）。信令空闲时自动降低轮询频率。
  - LuCI 新增“服务 → 内核模块管理”：加载外部 5.15 内核模块（BBR + fq、r8152 USB 网卡、USB 串口等），可安装自己编译的 .ko，并导出本机 SDK。启用时会先备份原厂 boot，再重新签名当前槽位的 boot 分区；不手动开启就不会改动。
  - 短信：基带 50 个短信存储位将满时，自动把最旧的短信归档到 /data，不再拒收新短信。
  - 锁频：保留未显示的频段和 NSA 频段设置，解锁和重置结果严格校验。
  - Wi-Fi 中继等 STA 连接就绪后再获取地址；启动权限修复并支持 B 槽；iOS 主屏网页 App 底部安全区；语音信箱播放后标记已读。
- 内核模块、信令和锁频新增文字的英文（269 条）。
- 编译修复：上游更新的 procd 补丁在 `state.c` 里用了 `ignore()` 却没有引入 `libc-compat.h`，开启 `-Werror` 时编译失败（build 50 因此失败）。

### build-48（2026-12-13）
- 小屏和 /u60/ 的 OpenClash：Smart 类型策略组（例如 `TW01_SMART`）也会列出来。
- OpenClash DNS：YAML 里设置了 `respect-rules: true` 时，覆写脚本不再强制改成 `respect-rules: false` 和阿里 / 腾讯 DNS，重启或升级后仍按你 YAML 里的 DNS 设置走。国内测速域名的 `fake-ip-filter` 仍会加上。

### build-46（2026-12-13）
- LuCI 表单和上传上限从 100 KB 放宽到 2 MB，大体积 OpenClash YAML 可以在网页里上传和保存。由首次开机脚本（`/etc/uci-defaults/92-u60-luci-max-content`）修改 LuCI `http.uc` 里的 `HTTP_MAX_CONTENT`。

### build-45（2026-12-13）
- LuCI Liquid 主题：页面底部的下拉框（例如 OpenClash 的“GitHub 代理地址”）能完整展开，不再被压扁。

### build-44（2026-12-12）
- LuCI 短信与工具 → IMEI 与测速：英文模式下测速卡片和页面标题完整显示英文（之前只翻了一半）。

### build-43（2026-12-12）
- 小屏左右滑动新增两页，顺序为：网络 · 延迟 · OpenClash · 首页 · Wi-Fi。
  - OpenClash 页：开关、当前节点（策略组、延迟）、规则 / 全局 / 直连、最快的 3 个节点（点击切换）、节点测速和出口 IP。
  - 延迟页：平均延迟、可达数量和线路，六个目标的延迟与评级。
- 默认延迟目标改为 Apple、Google、Telegram、GitHub、X、Polymarket，在 LuCI 里改过的目标保留。
- 锁屏时钟样式（显示设置 → 界面风格 → 锁屏时钟，升级后保留）：默认、双行、单行、错位、表盘。
- 小屏默认界面风格改为 Google（玻璃）。这个版本首次开机时切换一次，之后自己选的风格会保留。
- 英文小屏：测速节点、测速提示和出口 IP 归属地显示为英文（常见地名和提示有固定译名，其余转拼音）。
- 实时网速：至少按 0.9 秒计算速率，WAN 接口切换时重新计算，不会再因读取间隔太短而虚高。Google 首页进度条跟随实时值，并标出最近的峰值。
- Wi-Fi 页：2.4G 和 5G 都显示频宽；顶部列出所有在运行的频段；开 6G 而不是 5G 时，第二个开关块显示 6G。
- 网络页：自动 / 仅 5G / 4G 和工具按钮改为同一种样式，它们都只是打开页面。
- 失物招领：机主留言改为更大的粗体。
- 界面评审修改：
  - 二级页面的选择按钮跟随风格，小按钮点击区域至少 34 像素高。
  - 开关卡片去掉蓝色描边。
  - 下拉菜单：“应用”副标题改为“游戏 · 工具”，通知列表底部渐隐。
  - iOS 锁屏圆环：文字移到圆环下方。
  - Google：锁屏居中，小锁与“上滑解锁”同一行，设置页图标统一颜色，终端卡片加 Wi-Fi 图标。
  - Nothing：白色卡片上的标签加深。
  - 翻页圆点加大。
  - 英文用词：Notifications、Network、Temperature、cycles、“1 online”。

### build-42（2026-12-11）
- 小屏新增“融合屏幕黑边”开关（显示设置 → 界面风格，默认开启，升级后保留）：开启时 iOS / Google / Nothing 风格用纯黑底色；关闭时恢复玻璃后面的彩色光晕壁纸，铺满全屏。去掉了四周渐变到黑色的处理，可视范围恢复完整。
- 小屏下拉菜单（界面风格）：亮度拖动区域和滑条对齐。之前拖动区域盖住了下面一排按钮（直供电、应用、设置），点这些按钮会误调亮度。
- 小屏设置：点“产品认证”一行可打开完整的 CCC 标志和 CMIIT ID，所有界面风格和经典界面都有。

### build-41（2026-12-11）
- 小屏界面风格改为各自独立的页面排版，不再是给经典页面换颜色：锁屏、首页、下拉菜单、网络页、设置页按 iOS、Google（Material 3）、Nothing 分别重画，所有二级页面的标题栏也跟随风格。
  - iOS：粗体大时钟加四个圆环小组件；首页小组件（网速柱状图、健身圆环样式的流量、电池、终端、运营商）；控制中心样式的下拉菜单；分组列表。
  - Google：双色时钟、问候语、主色网速卡片加波浪进度条、波浪流量圆环、花瓣形终端卡片、胶囊按钮、整块圆角列表。
  - Nothing：点阵时钟和数字、圆点圆环和圆点进度条、白色信号卡片、虚线分隔。
- 玻璃版改为暗色玻璃：光晕调暗并远离边缘，四周渐变到纯黑。

### build-40（2026-12-11）
- 新增本更新记录文档。
- 同步上游 32450d5 / a1fe400 / 0a74e21 / 706a686：
  - Wi-Fi 7 设备经 OpenClash（TPROXY）上传时，不再出现几秒的 0 Mbps 卡顿。
  - 支持显示中国电信的 AMBR 与 5QI/QCI。
  - 升级与回退更稳。
  - 修复 QoS 查询导致基带（MPSS）反复崩溃的问题。
  - 已配置但未激活的 5G 辅载波显示「未激活」（英文 Inactive），不再显示 -140 dBm。
- 编译缓存跟随实际检出的 OpenWrt 版本。上游改为从 v25.12.6 标签编译，不再用 openwrt-25.12 分支。
- 小屏新增三种界面风格：iOS、Google（Material 3）、Nothing，每种都有「玻璃效果」开关（主题 71–76），在「屏幕与外观 → 界面风格」里切换。「经典」保留原来全部主题。
  - Nothing：大数字用点阵显示，进度条和圆环也是圆点。
  - Google：波浪进度条、Material 开关、更圆的卡片。
  - iOS：绿色开关和 iOS 配色。
- 小屏从未选过语言时默认英文，升级后保留所选语言。刷入这个版本后第一次开机，会把小屏一次性切到英文和 iOS 玻璃风格。

### build-39（2026-12-10）
- `/u60/`：「记住登录」已翻译成英文，「… 分钟前」这类时间不再残留「前」字。

### build-38（2026-12-10）
- 小屏小游戏改为液态玻璃风格，共六款：
  - 重绘 2048、贪吃蛇、飞跃、扫雷。
  - 新增俄罗斯方块和弹珠消块。

### build-37（2026-12-10）
- 同步上游 8e6c7b1：
  - 5GHz 40/48/…/153/161 信道恢复 80/160MHz，165 信道固定为 20MHz，替代了我们自己的补丁。
  - Type-C USB 网卡拔插更稳定。
  - 载波聚合（SCC）状态实时刷新。
- LuCI「状态 → 概览 → 端口状态」改为横向宽卡片，靠左排列。每张卡片上方是名称，左侧是端口图标与连接状态，右侧是收发流量，底部是区域色条。
- 新增本分支说明文档 docs/FORK.md，内容包括功能与入口、固件获取与在线更新、从源码编译。README 顶部加了链接。

### build-35（2026-12-09）
- 开机后立即提供 DHCP（`dhcp.lan.force=1`）。修复了重启后 Wi-Fi 设备长时间拿不到 IP、后台打不开的问题。
- 开启锁屏密码时，不能在锁屏上左滑删除通知。滑动时会显示灰色的「需先解锁」，并提示先解锁。
- 同步上游 3e7a65a：小屏新测速页、「记住登录」，并修复 USB 主机模式下网桥崩溃的问题。新增文字已补齐英文。

### build-34（2026-12-09）
- LuCI 后台默认显示英文，可在「系统 → 系统 → 语言和界面」中切换。
- 修复 5GHz 在 40/48/…/153/161 信道上只能跑 20MHz 的问题。
- 小屏「失物招领」卡片：二维码在上，联系方式在下。
- 同步上游 5a89e41：shortcut-fe 卸载、上传卡顿修复、6GHz 法规。Wi-Fi 国家代码改用上游的实现，修改后无需重启即可生效。
- 编译缓存上限提高到 6GB。

### build-33（2026-12-09）
- 修复机卡绑定无法开启的问题，有两个原因：
  - 含字母的中国移动 ICCID 之前读不出来，现在能正确识别。
  - 辅助工具的调试输出不再干扰读取。
- 编译加速：缓存主机工具与交叉编译链，并修正 ccache 对交叉编译器的命中判断。一次编译约 20 分钟。

### build-32（2026-12-09）
- **丢失提醒：**
  - 锁屏显示「失物招领」联系方式与二维码。
  - 换卡、开机、电量耗尽时推送基站位置。
  - 丢失模式：强制锁屏密码、隐藏通知、关机需要解锁、定时推送位置。
  - 信任号码可以用短信指令远程操作。
- **SIM 卡锁：**
  - PIN 码开启/关闭、修改，以及用 PUK 解锁。
  - 可以保存 PIN，开机自动解锁。只剩最后 1 次机会时不会自动尝试。
  - 小屏上输入 PIN/PUK。
  - 机卡绑定：插入陌生卡时，断开客户端上网、开启丢失模式，并给信任号码发短信。输入锁屏密码可以信任新卡。
- 小屏液态玻璃主题：密码键盘改为正圆按键，退格键改为圆润图标，玻璃高光沿圆角走。
- 小屏英文：左滑删除的提示不再超出红色框。排版检查新增覆盖滑动、弹窗、密码键盘和提示条。
- 编译：只在装有 FreeType 头文件的环境里预检 gfx.c。

### build-30（2026-12-09）
- 同步上游 2fef4b3：USB 网卡桥接、信令抓包截断、仅 LTE 制式修复。
- 补齐信令抓包页的英文，包括 DIAG 统计、截断记录和时序提示。英文界面不再残留全角括号。
- 修复编译缓存一直没生效的问题。

### build-29（2026-12-08）
- 发布说明改为先英文、后中文两个独立部分。设备上显示的更新内容跟随小屏语言。
- 修复网页后台和小屏英文界面里半翻译的文字。
- 同步上游 41a7dcb：高铁模式，并修复仅 4G 时误显示 5G NSA 的问题。各界面已补齐英文，小屏徽标显示 HSR。

### build-28（2026-12-08）
- **液态玻璃外观：**
  - 小屏主题 70。
  - `/u60/` 手机后台：玻璃卡片、悬浮标签栏。
  - LuCI Liquid 主题随之重新设计。
- 更新页面说明：新版本启动失败时，会先回退到上一个版本。
- 同步上游 73f0257：修复屏幕设置崩溃，eUICC 刷新。

### build-25（2026-12-08）
- 在线更新：修复 BusyBox `df` 输出换行导致误报「空间不足」的问题。

### build-24（2026-12-08）
- 同步上游 db86663：以太网 PDU 会话、A/B 回滚、5G/5G-A 载波聚合稳定性、USB 3.x SSP。新增文字已补齐英文。

### build-23（2026-12-07）
- **在线更新（OTA）：**
  - 可以在小屏（设置 → 系统更新）、LuCI（系统 → 在线更新）或 `/u60/` 检查新版本、接收提醒并安装。
  - 下载后做 SHA-256 校验，并保留设置。
  - 需要电量 ≥ 30% 或接着 USB 电源。
- 同步上游 cef2598：共享 Wi-Fi 状态缓存，`wlan.ko` 不再刷日志，Argon 主题样式修复。
- LuCI eSIM 页顶部卡片在深色主题下也能看清。
- 小屏电池页的英文模式说明不再超出卡片。

### build-21（2026-12-07）
- 同步上游 9364e24：三档充电策略、Wi-Fi 应用修复、eSIM 页标题、重启错误提示。充电和供电状态已补齐英文。

### build-20（2026-12-06）
- 小屏锁屏样式五种可选：圆环、胶囊、信息卡片、实时网速、极简。
- LuCI 工具页：修复延迟测试站点行和设备页卡片的排版。
- CI 会检查英文界面是否残留中文、繁体界面是否出现简体字。
- CI 升级到 Node 24 版本的 Actions，下载缓存移到克隆目录之外。

### build-18（2026-12-06）
- 小屏新增六款「黑曜石」配色主题，控件颜色随主题变化。
- 每次推送都会自动编译，带下载缓存、ccache 和小屏截图检查任务。
- 小屏：
  - 删除短信需要点两下确认
  - 英文文字都能放进框里
  - 延迟测试目标可以修改（`/u60/` 也可以改）
  - 浅色主题锁屏加了阴影
  - 修正繁体文字
- 同步上游 eec108b：NR/LTE 辅载波信号指标更完整，手机后台运营商表格重新排版。已补齐英文。

### build-17（2026-12-05）
- 短信内容等用户数据在所有语言下都原样显示，不会被翻译。英文界面已补齐。
- 同步上游 7785c02：内置 eUICC（eSIM）写卡、NR/LTE 实时信令、PLMN 锁定、APN 作用范围。

### build-16（2026-12-04）
- 批量更新源码文件（上传）。

### build-15（2026-12-04）
- 清理 LuCI 锁频页和 `/u60/` 里残留的中文，调整小屏网络控制页的排版。

### build-14（2026-12-04）
- 以下几项的修复与完善：
  - Liquid 主题样式
  - SFE/OpenClash 直连流量
  - 访客 Wi-Fi 与终端拉黑
  - 网络控制
  - `/u60/` 英文
  - IP 检测加载动画

### build-13（2026-12-04）
- 小屏新增：
  - StandBy 桌面时钟
  - 60 秒流量波形
  - 短信验证码弹窗
  - 终端拉黑
  - 限时访客 Wi-Fi 二维码
- Wi-Fi 实时状态英文；小屏轻点唤醒和出口 IP 的排版；矢量方向键箭头。
- 修复与上游屏幕编号冲突导致的编译问题，并增加编译器快速预检。

### build-10（2026-12-03）
- 小屏四款小游戏：2048、贪吃蛇、Flappy、扫雷。
- 小屏锁屏、密码键盘和设置页打磨；修复版本显示和 `/u60/` 缓存问题。

### build-8（2026-12-03）
- LuCI、`/u60/` 和小屏的英文模式不再残留中文。
- 同步上游：A/B 分区、CDC-NCM。

### build-7（2026-12-02）
- LuCI 十个页面补齐英文，小屏全英文，`/u60/` 切换时不再闪烁。

### build-6（2026-12-02）
- Liquid 主题 v5。网页后台、`/u60/` 和小屏支持简体、繁体和英文三种语言。OpenClash 策略组可以折叠。

### build-5（2026-12-01）
- 第一个带本分支补丁的版本：
  - Liquid 主题
  - 三种语言
  - 小屏完整的 OpenClash 界面
  - TPROXY 规则修复
  - 内置 OpenClash 与 Mihomo

### build-2（2026-12-01）
- 第一次用 GitHub Actions 云端编译上游代码。
