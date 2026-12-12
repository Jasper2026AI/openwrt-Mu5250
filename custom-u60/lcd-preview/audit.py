#!/usr/bin/env python3
"""Render every LCD page with the instrumented host build and flag text that
overflows its box, runs off-screen, or overlaps other text / chevrons.
Usage: audit.py <binary> <out_dir> <label> [extra env as JSON]
Writes <out_dir>/*.png, <out_dir>/sheet-*.png and prints a report."""
import hashlib, json, os, re, subprocess, sys
from PIL import Image, ImageDraw

B, OUT, LABEL = sys.argv[1], sys.argv[2], sys.argv[3]
EXTRA = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
os.makedirs(OUT, exist_ok=True)

PAGES = [(p, 0) for p in (0, 1, 2, 3, 4, -1, -2, -5)]
for sub in list(range(1, 24)) + [80, 81, 82, 83]:
    for sc in (0, 380, 760):
        PAGES.append((sub + 10, sc))
PAGES += [(-1, 0, {"U60_COVER_STYLE": str(cs)}) for cs in range(1, 5)]   # lock screen styles
# charging policy / reverse power modes: battery page, home, lock screen, shade
for k, v in (("U60_X_CPOL", "1"), ("U60_X_CPOL", "2"), ("U60_X_RCM", "1"), ("U60_X_RCM", "2")):
    PAGES += [(p, 0, {k: v}) for p in (0, -1, -2, 16)] + [(16, 380, {k: v})]
# high-speed rail mode: status bar, home badge, network line
PAGES += [(p, 0, {"U60_X_HST": "1"}) for p in (0, 1, 2)]
# online update states: Settings card + System Update page
for v in ("1", "2", "3", "4"):
    PAGES += [(26, 0, {"U60_X_OTA": v}), (33, 0, {"U60_X_OTA": v}), (33, 380, {"U60_X_OTA": v})]
# transient states: lock-screen card swipe cues, shade row swipe, modals, armed buttons, PIN pad
PAGES += [(-1, 0, {"U60_X_DX": "-60"}), (-1, 0, {"U60_X_DX": "60"}), (-2, 0, {"U60_X_SHSWIPE": "1"})]
PAGES += [(-1, 0, {"U60_X_DX": "-90", "U60_X_LOCK": "1"}), (0, 0, {"U60_X_TOAST": "请先解锁再删除通知"})]
PAGES += [(0, 0, {"U60_X_PWR": str(k)}) for k in range(1, 5)] + [(12, 0, {"U60_X_QR": "1"})]
PAGES += [(-5, 0, {"U60_X_PIN": str(k)}) for k in range(1, 4)]
# lost-device alerts: Lost & Found pill, lost card, full-screen card with QR, PIN pad, every lock-screen style
for k in ("1", "2", "3"):
    PAGES += [(-1, 0, {"U60_X_LOST": k}), (-1, 0, {"U60_X_LOST": k, "U60_X_QR": "2"})]
PAGES += [(-1, 0, {"U60_X_LOST": "2", "U60_COVER_STYLE": str(cs)}) for cs in range(1, 5)]
PAGES += [(-1, 0, {"U60_X_LOST": "1", "U60_COVER_STYLE": str(cs)}) for cs in range(1, 5)]
PAGES += [(-1, 0, {"U60_X_LOST": "2", "U60_X_QR": "2", "U60_X_NOTE": "Found it? Call +86 138 0013 8000 or mail owner@example.com - reward offered, thank you very much!"})]
PAGES += [(-5, 0, {"U60_X_LOST": "2"}), (0, 0, {"U60_X_TOAST": "丢失模式：请先解锁再关机"})]
# SIM lock: PIN / PUK pad, last-try arm, blocked card, trust prompt, lock-screen pills
PAGES += [(0, 0, {"U60_X_SIM": str(k)}) for k in range(1, 7)] + [(-1, 0, {"U60_X_SIM": "7"}), (-1, 0, {"U60_X_SIM": "8"})]
PAGES += [(-1, 0, {"U60_X_SIM": "7", "U60_X_LOST": "2"})]
# every literal toast message
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../native-screen/src/ui_main.c"), encoding="utf-8").read()
TOASTS = sorted(set(re.findall(r'show_toast\(nv, "([^"%]+)"', _src)))
PAGES += [(0, 0, {"U60_X_TOAST": t}) for t in TOASTS]
# Chinese that is allowed to stay on an English screen (language names, the bilingual title)
EN_KEEP = {"简体中文", "繁體中文", "语言 / Language"}
CJK = re.compile(r"[\u3400-\u9fff]")
# chart axis labels that scroll out of view on purpose
INTENTIONAL_CLIP = re.compile(r"^(\d+/\d+|\d+(\.\d+)?[KMG]?)$")


def parse(path):
    T, R, C = [], [], []
    for ln in open(path, encoding="utf-8", errors="replace"):
        k = ln[0]
        if k == "M":            # an overlay starts: what is underneath does not count
            T, R, C = [], [], []
        elif k == "T":
            a, txt = ln[2:].rstrip("\n").split("|", 1)
            v = list(map(int, a.split()))
            T.append((v[0], v[1], v[2], v[3], txt, v[5] if len(v) > 5 else 0))
        elif k == "R":
            R.append(tuple(map(int, ln[2:].split())))
        elif k == "C":
            C.append(tuple(map(int, ln[2:].split())))
    return T, R, C


def ov(a, b, m=1):
    return min(a[2], b[2]) - max(a[0], b[0]) > m and min(a[3], b[3]) - max(a[1], b[1]) > m


seen, report, shots = set(), {}, []
for pg in PAGES:
    p, sc = pg[0], pg[1]
    xenv = pg[2] if len(pg) > 2 else {}
    tag = "".join("_" + k.replace("U60_", "").replace("X_", "").replace("COVER_STYLE", "cs").lower()
                  + (hashlib.md5(v.encode()).hexdigest()[:6] if k in ("U60_X_TOAST", "U60_X_NOTE") else v)
                  for k, v in xenv.items())
    name = f"p{p}_s{sc}" + tag
    bmp, log = f"{OUT}/{name}.bmp", f"{OUT}/{name}.log"
    env = dict(os.environ, U60_TLOG=log, **EXTRA)
    env.update(xenv)
    subprocess.run([B, "--demo", "--dump-bmp", bmp, "--page", str(p), "--scroll", str(sc)],
                   env=env, timeout=60, capture_output=True)
    if not os.path.exists(bmp):
        continue
    im = Image.open(bmp).convert("RGB")
    os.remove(bmp)
    h = hashlib.md5(im.tobytes()).hexdigest()
    if h in seen:
        os.remove(log)
        continue
    seen.add(h)
    im.save(f"{OUT}/{name}.png")
    shots.append(name)
    T, R, C = parse(log)
    os.remove(log)
    # status bar / page header stay fixed while content scrolls underneath them
    T = [t for t in T if t[3] > 52 and t[1] < 480 and (sc == 0 or t[1] > 86)]
    issues = []
    for x0, y0, x1, y1, txt, raw in T:
        if LABEL == "en" and not raw and CJK.search(txt) and txt not in EN_KEEP:
            issues.append(f"chinese      [{txt}]")
        if (x0 < 1 or x1 > 319) and not INTENTIONAL_CLIP.match(txt):
            issues.append(f"off-screen   [{txt}] x={x0}..{x1}")
        cy = (y0 + y1) // 2
        boxes = [r for r in R if r[1] <= cy <= r[3] and (r[3] - r[1]) >= (y1 - y0) - 2
                 and min(x1, r[2]) - max(x0, r[0]) >= (x1 - x0) * 0.5 and r[2] - r[0] < 318]
        if boxes:
            r = min(boxes, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
            if x0 < r[0] - 2 or x1 > r[2] + 2:
                issues.append(f"overflow     [{txt}] x={x0}..{x1} box={r[0]}..{r[2]}")
        for c in C:
            if ov((x0, y0, x1, y1), c, 0):
                issues.append(f"on-chevron   [{txt}] x={x0}..{x1}")
    if "U60_X_DX" in xenv or "U60_X_SHSWIPE" in xenv:   # the swiped card slides off-screen on purpose
        def _cue(i):   # keep findings for the small swipe cue only (box narrower than 100 px)
            m = re.search(r"box=(\d+)\.\.(\d+)", i)
            return i.startswith("overflow") and m and int(m.group(2)) - int(m.group(1)) < 100
        issues = [i for i in issues if not i.startswith(("off-screen", "overflow")) or _cue(i)]
    if p != -2:   # shade rows are spaced by design; overlap check is for pages and overlays
        for i in range(len(T)):
            for j in range(i + 1, len(T)):
                a, b = T[i], T[j]
                if a[4] != b[4] and ov(a[:4], b[:4], 1):
                    issues.append(f"overlap      [{a[4]}] vs [{b[4]}]")
    if issues:
        report[name] = sorted(set(issues))

# contact sheets, 6 screens per sheet
for k in range(0, len(shots), 6):
    part = shots[k:k + 6]
    sheet = Image.new("RGB", (len(part) * 330, 500), "white")
    d = ImageDraw.Draw(sheet)
    for i, n in enumerate(part):
        sheet.paste(Image.open(f"{OUT}/{n}.png"), (i * 330, 20))
        d.text((i * 330 + 4, 4), n, fill="black")
    sheet.save(f"{OUT}/sheet-{k // 6:02d}.png")

total = sum(len(v) for v in report.values())
print(f"## LCD layout audit: {LABEL} - {len(shots)} screens, {total} findings")
for k, v in report.items():
    print(f"- {k}")
    for x in v:
        print(f"    {x}")
