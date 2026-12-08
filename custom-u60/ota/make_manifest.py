#!/usr/bin/env python3
"""Write dist/version.json (read by `u60-ctl ota-check` on the device) and
release-notes.md next to the dist dir for the GitHub Release.
Usage: make_manifest.py <dist dir> <build number>
Needs GITHUB_REPOSITORY / GITHUB_SHA; commit list comes from the previous release via the REST API."""
import datetime, json, os, pathlib, re, subprocess, sys

dist = pathlib.Path(sys.argv[1])
build = int(sys.argv[2])
repo = os.environ.get("GITHUB_REPOSITORY", "")
sha = os.environ.get("GITHUB_SHA", "")

pkgs = sorted(dist.glob("*.tar.gz"))
assert len(pkgs) == 1, f"expected one package in {dist}, found {pkgs}"
pkg = pkgs[0]
sha256 = (dist / (pkg.name + ".sha256")).read_text().split()[0]


def gh(path):
    try:
        out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True, timeout=60).stdout
        return json.loads(out)
    except Exception as e:  # notes are optional; never fail the release for them
        print(f"[manifest] gh api {path}: {e}", file=sys.stderr)
        return None


CJK = re.compile(r"[\u4e00-\u9fff]")


def note_pair(msg):
    """(english, chinese) for one commit: the subject is the English line, a
    `Release-Note-zh:` trailer in the body gives the Chinese line. A subject that
    is already Chinese only goes into the Chinese list unless `Release-Note-en:` is set."""
    lines = msg.splitlines()
    subj = lines[0].strip() if lines else ""
    en = zh = ""
    for ln in lines[1:]:
        m = re.match(r"\s*Release-Note-(en|zh):\s*(.+)$", ln)
        if m:
            if m.group(1) == "en":
                en = m.group(2).strip()
            else:
                zh = m.group(2).strip()
    if not en and not CJK.search(subj):
        en = subj
    if not zh and CJK.search(subj):
        zh = subj
    return en, zh


notes_en, notes_zh, prev = [], [], None
rel = gh(f"repos/{repo}/releases/latest") if repo else None
if rel and rel.get("tag_name"):
    prev = rel["tag_name"]
    cmp_ = gh(f"repos/{repo}/compare/{prev}...{sha}") if sha else None
    commits = (cmp_ or {}).get("commits", [])
    by_sha = {c["sha"]: c for c in commits}
    # first-parent walk from the new head: our own commits and the upstream merge
    # commits (which summarise the upstream changes), not every upstream commit
    chain, cur = [], sha
    while cur in by_sha:
        chain.append(by_sha[cur])
        parents = by_sha[cur].get("parents") or []
        cur = parents[0]["sha"] if parents else None
    for c in chain:
        msg = c["commit"]["message"]
        if msg.startswith("Merge branch "):
            continue
        en, zh = note_pair(msg)
        if en and en not in notes_en:
            notes_en.append(en)
        if zh and zh not in notes_zh:
            notes_zh.append(zh)
notes_en, notes_zh = notes_en[:20], notes_zh[:20]   # newest first

date = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d")
manifest = {
    "build": build,
    "tag": f"build-{build}",
    "commit": sha[:7],
    "date": date,
    "pkg": pkg.name,
    "sha256": sha256,
    "size": pkg.stat().st_size,
    "previous": prev or "",
    "notes": notes_en,
    "notes_zh": notes_zh,
}
(dist / "version.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

curl = (f"    curl -fsSL https://github.com/{repo}/releases/download/build-{build}/u60-install.sh"
        f" -o /tmp/u60-install.sh && sh /tmp/u60-install.sh -y")
md = [f"U60 Pro OpenWrt 25.12.6 Custom build-{build} ({date}, {sha[:7]})", "", "## English", ""]
if notes_en:
    md += [f"Changes since {prev}:", ""] + [f"- {n}" for n in notes_en] + [""]
md += ["Install or upgrade over SSH:", "", curl, "",
       "Devices that already run a build with System Update can upgrade from the screen "
       "(Settings > System Update) or the web UI.", "", "## 中文", ""]
if notes_zh:
    md += [f"自 {prev} 以来的改动：", ""] + [f"- {n}" for n in notes_zh] + [""]
elif notes_en:
    md += [f"自 {prev} 以来的改动见上方英文部分。", ""]
md += ["通过 SSH 安装或升级：", "", curl, "",
       "已运行带「系统更新」功能版本的设备，可以直接在小屏「设置 → 系统更新」或网页后台「系统 → 在线更新」中升级。"]
(dist.parent / "release-notes.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=1))
