# Jasper2026AI/openwrt-Mu5250: what this fork adds

[English](#english) · [简体中文](#简体中文)

---

## English

This fork tracks [Jack-bin183/openwrt-Mu5250](https://github.com/Jack-bin183/openwrt-Mu5250) and layers its own changes on top at build time. Upstream files are left as they are: everything this fork changes is applied by [`custom-u60/apply_patches.py`](../custom-u60/apply_patches.py) during the build, so upstream updates merge cleanly. Each upstream sync is a real merge commit named `Merge upstream Jack-bin183/openwrt-Mu5250@<commit>`.

![LCD pages of the latest build](https://github.com/Jasper2026AI/openwrt-Mu5250/releases/latest/download/lcd-carousel-en.gif)

*The LCD pages of the latest build, rendered in CI with the same drawing and animation code as the device.*

### Getting a build

- Every push to `main` is built by GitHub Actions ([`.github/workflows/build.yml`](../.github/workflows/build.yml)) and published as a GitHub Release tagged `build-<run number>`.
- Release notes list the changes since the previous build, English first, then Chinese. The full history is in [CHANGELOG.md](../CHANGELOG.md).
- Install the first time as described in the main [README](../README.md) (section 5), using the files from the Release.
- After that, update on the device: LCD **Settings → System Update**, LuCI **System → Online Update**, or the `/u60/` mobile console. The update keeps your settings, including Wi-Fi, network, DHCP, firewall, OpenClash, system, SSH and web server.

### Features

**Language and look**
- Simplified Chinese, Traditional Chinese and English across LuCI, the `/u60/` mobile console and the LCD. Each has its own language setting.
- LuCI opens in English by default. Change it under **System → System → Language and Style**.
- SMS text and other user content are never translated.
- **Liquid Glass** theme for LuCI (the default), `/u60/` and the LCD (theme 70).
- Six *Obsidian accent* LCD themes.
- UI styles on the LCD: Classic (all the themes above), iOS, Google (Material 3) and Nothing, each with a glass effect switch. Display → UI style.
- Five lock screen styles: rings, capsules, info cards, live speed, minimal.
- Status → Overview → Port status shows the ports as wide tiles.

**OpenClash**
- OpenClash and the Mihomo core are bundled in every build.
- The LCD and `/u60/` show proxy groups in the YAML order, collapsible, with per-provider delay tests.
- The TPROXY rule is limited to `192.168.0.0/24`, so a home WireGuard network on another `192.168.x.0/24` still works.

**Lost device and SIM lock** (LuCI **Cellular & Modem → Lost Device & SIM Lock**, `/u60/` System tab, LCD lock screen)
- *Lost & Found* card on the lock screen: a QR code with your contact note under it.
- Alerts through the existing push channels (Bark etc.) when:
  - the SIM card is swapped,
  - the device powers on,
  - the battery is about to run out.
  
  Each alert includes the serving cell location. Alerts that cannot be sent are retried for up to 6 hours.
- **Lost mode:**
  - forces the screen PIN,
  - hides notifications on the lock screen,
  - needs the PIN to power off,
  - reports the location every N minutes.
- **SMS commands** from up to three trusted numbers. Each command carries the password you set; the message is removed from the inbox once it is handled.
  - `#U60LOST <password>` turns lost mode on,
  - `#U60FOUND <password>` turns it off,
  - `#U60WHERE <password>` asks for the location.
- **SIM PIN management:**
  - turn the PIN on or off, change it, or unblock it with the PUK,
  - PIN/PUK pad on the LCD,
  - optional saved PIN to unlock at boot. It is not tried when only one attempt is left.
- **SIM binding:** a card that is not trusted cuts client internet access, pauses OpenClash, turns on lost mode and sends an SMS to your trusted numbers. Trust a new card with the screen PIN.
- Defaults: no screen PIN, lost mode off, SIM binding off.

**LCD**
- Swiping left on the lock screen cannot delete notifications while the screen PIN is on.
- SMS delete takes two taps.
- Round PIN-pad keys and a rounded backspace key.
- English labels sized to fit their boxes.
- Editable latency-test targets, set on the LuCI **SMS & Tools** page.
- Arcade with six games in Liquid Glass style: 2048, Snake, Flappy, Minesweeper, Tetris, Ballz.

**Network fixes**
- DHCP serves the LAN right after boot (`dhcp.lan.force=1`). Without it, clients could wait minutes for an address after a reboot.
- 5 GHz runs 80/160 MHz on the "minus" channels (40, 48, …, 153, 161). This fork found the problem; it has been fixed upstream since `8e6c7b1`.

**Build and CI**
- Cached downloads, ccache, and a cached host-tools/toolchain tree keyed on the OpenWrt branch head. A build takes about 20 minutes when the cache hits.
- A screenshot audit job renders every LCD screen in all three languages. It flags text that overflows, Chinese left on English screens, and Simplified characters on Traditional screens.

### Building from source

Same steps as the main [README](../README.md) (section 4), but clone this fork and apply its patches first. OpenClash and Mihomo are downloaded only by CI (the "Pre-bundle OpenClash & Mihomo arm64 core" step in `build.yml`); repeat that step if you want them in a local build.

```bash
git clone https://github.com/Jasper2026AI/openwrt-Mu5250.git
cd openwrt-Mu5250
python3 custom-u60/apply_patches.py
./scripts/build-from-source.sh
```

### Where things live

| Path | What |
| :--- | :--- |
| `custom-u60/apply_patches.py` | Every change this fork makes, in numbered sections (the list at the top of the file) |
| `custom-u60/i18n-en-extra.json` | Shared English phrase table |
| `custom-u60/lost/` | Lost-device alerts and SIM lock: `u60-lost`, `u60-simlock`, LuCI page, `/u60/` card |
| `custom-u60/ota/` | Online update: manifest, release notes, device worker, LuCI page |
| `custom-u60/liquid-glass/`, `liquid-theme.tar.gz` | Liquid Glass LuCI theme and its refinements |
| `custom-u60/lcd-preview/` | Host build of the LCD UI for screenshots and the layout audit |

---

## 简体中文

本分支跟随上游 [Jack-bin183/openwrt-Mu5250](https://github.com/Jack-bin183/openwrt-Mu5250)，在编译时叠加自己的修改。本分支不直接改上游的文件，所有改动都由 [`custom-u60/apply_patches.py`](../custom-u60/apply_patches.py) 在编译时打上去，所以同步上游时不容易冲突。每次同步上游都是一个真正的合并提交，名称为 `Merge upstream Jack-bin183/openwrt-Mu5250@<提交>`。

![最新版本的小屏页面](https://github.com/Jasper2026AI/openwrt-Mu5250/releases/latest/download/lcd-carousel-zh-CN.gif)

*最新版本的小屏页面，由 CI 用和设备相同的绘制与动画代码生成。*

### 获取固件

- 每次推送到 `main` 分支，GitHub Actions（[`.github/workflows/build.yml`](../.github/workflows/build.yml)）都会自动编译，并发布为 GitHub Release，标签为 `build-<编译序号>`。
- 发布说明列出相对上一个版本的改动，先英文、后中文。完整的更新记录见 [CHANGELOG.md](../CHANGELOG.md#简体中文)。
- 第一次安装请按主 [README](../README.md) 第五节操作，安装文件从 Release 下载。
- 之后可以直接在设备上更新：
  - 小屏「设置 → 系统更新」
  - LuCI「系统 → 在线更新」
  - `/u60/` 手机后台
- 更新会保留设置，包括 Wi-Fi、网络、DHCP、防火墙、OpenClash、系统、SSH、Web 服务器等。

### 功能

**语言与外观**
- LuCI、`/u60/` 手机后台和小屏都支持简体中文、繁体中文和英文，各自单独设置语言。
- LuCI 默认显示英文，可在「系统 → 系统 → 语言和界面」中切换。
- 短信内容等用户数据始终原样显示，不会被翻译。
- **液态玻璃**主题：
  - LuCI（默认主题）
  - `/u60/` 手机后台
  - 小屏（主题 70）
- 小屏另有六款「黑曜石」配色主题。
- 小屏界面风格：经典（上面这些主题）、iOS、Google（Material 3）、Nothing，每种都有「玻璃效果」开关。入口：屏幕与外观 → 界面风格。
- 锁屏样式五种：圆环、胶囊、信息卡片、实时网速、极简。
- LuCI「状态 → 概览 → 端口状态」改为横向宽卡片。

**OpenClash**
- 每个版本都内置 OpenClash 和 Mihomo 内核。
- 小屏和 `/u60/` 按 YAML 中的顺序显示策略组，可以折叠和展开，可以对每个订阅分别测延迟。
- TPROXY 规则只作用于 `192.168.0.0/24`，所以家里其他 `192.168.x.0/24` 网段的 WireGuard 仍然可以访问。

**防丢与 SIM 卡锁**

入口：
- LuCI「蜂窝与基带 → 防丢与 SIM 卡锁」
- `/u60/` 系统页
- 小屏锁屏

功能：
- 锁屏「失物招领」卡片：上方是二维码，下方是你的联系方式。
- 以下情况会通过已有的推送渠道（Bark 等）发提醒，并附带基站位置。发送失败的提醒会在 6 小时内持续重试。
  - 换卡
  - 开机
  - 电量即将耗尽
- **丢失模式**：
  - 强制锁屏密码
  - 锁屏隐藏通知
  - 关机需要先解锁
  - 每隔 N 分钟推送一次位置
- **短信指令**（最多三个信任号码）。每条指令都要带上你设置的密码，处理后这条短信会从收件箱删除。
  - `#U60LOST <密码>`：开启丢失模式
  - `#U60FOUND <密码>`：关闭丢失模式
  - `#U60WHERE <密码>`：查询位置
- **SIM 卡 PIN 码**：
  - 开启、关闭、修改，或用 PUK 解锁
  - 小屏上输入 PIN/PUK
  - 可以保存 PIN，开机时自动解锁。只剩最后 1 次机会时不会自动尝试。
- **机卡绑定**：插入陌生卡时，会断开客户端上网、暂停 OpenClash、开启丢失模式，并用这张卡给信任号码发短信。输入锁屏密码可以信任新卡。
- 默认状态：没有锁屏密码，丢失模式关闭，机卡绑定关闭。

**小屏**
- 锁屏密码开启时，不能在锁屏上左滑删除通知。
- 删除短信需要点两下确认。
- 密码键盘改为正圆按键，退格键为圆润图标。
- 英文文字都能放进各自的框里。
- 延迟测试的目标地址可以修改，在 LuCI「短信与工具」页面里设置。
- 小游戏六款，液态玻璃风格：2048、贪吃蛇、飞跃、扫雷、俄罗斯方块、弹珠消块。

**网络修复**
- 开机后立即提供 DHCP（`dhcp.lan.force=1`）。以前重启后，客户端可能要等几分钟才能拿到 IP。
- 5GHz 在 40/48/…/153/161 这些信道上也能跑 80/160MHz。这个问题由本分支发现，上游已在 `8e6c7b1` 中修复。

**编译与 CI**
- 缓存了下载文件、ccache，以及主机工具和交叉编译链。编译链缓存按 OpenWrt 分支的最新提交区分。缓存命中时一次编译约 20 分钟。
- 有一个截图检查任务，用三种语言渲染小屏的每一个界面，并检查三类问题：
  - 文字超出框
  - 英文界面残留中文
  - 繁体界面出现简体字

### 从源码编译

步骤和主 [README](../README.md) 第四节相同，只是克隆本分支，并先打上本分支的补丁。OpenClash 和 Mihomo 只在 CI 里下载（`build.yml` 中的「Pre-bundle OpenClash & Mihomo arm64 core」步骤）；本地编译如果需要它们，请照这一步操作。

```bash
git clone https://github.com/Jasper2026AI/openwrt-Mu5250.git
cd openwrt-Mu5250
python3 custom-u60/apply_patches.py
./scripts/build-from-source.sh
```

### 文件位置

| 路径 | 内容 |
| :--- | :--- |
| `custom-u60/apply_patches.py` | 本分支的全部改动，按编号分节（文件开头有清单） |
| `custom-u60/i18n-en-extra.json` | 共用的英文词条表 |
| `custom-u60/lost/` | 防丢与 SIM 卡锁：`u60-lost`、`u60-simlock`、LuCI 页面、`/u60/` 卡片 |
| `custom-u60/ota/` | 在线更新：版本清单、发布说明、设备端更新程序、LuCI 页面 |
| `custom-u60/liquid-glass/`、`liquid-theme.tar.gz` | LuCI 液态玻璃主题及其微调 |
| `custom-u60/lcd-preview/` | 在电脑上编译小屏界面，用于截图和排版检查 |
