#!/usr/bin/env python3
"""Write dist/version.json (read by `u60-ctl ota-check` on the device) and
release-notes.md next to the dist dir for the GitHub Release.
Usage: make_manifest.py <dist dir> <build number>
Needs GITHUB_REPOSITORY / GITHUB_SHA; commit list comes from the previous release via the REST API."""
import datetime, json, os, pathlib, subprocess, sys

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


notes, prev = [], None
rel = gh(f"repos/{repo}/releases/latest") if repo else None
if rel and rel.get("tag_name"):
    prev = rel["tag_name"]
    cmp_ = gh(f"repos/{repo}/compare/{prev}...{sha}") if sha else None
    for c in (cmp_ or {}).get("commits", []):
        subj = c["commit"]["message"].splitlines()[0].strip()
        if subj and not subj.startswith("Merge ") and subj not in notes:
            notes.append(subj)
notes = notes[-20:][::-1]   # newest first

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
    "notes": notes,
}
(dist / "version.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

md = [f"U60 Pro OpenWrt 25.12.6 Custom build-{build} ({date}, {sha[:7]})", ""]
if notes:
    md += [f"Changes since {prev}:", ""] + [f"- {n}" for n in notes]
md += ["", "Install or upgrade over SSH:", "",
       f"    curl -fsSL https://github.com/{repo}/releases/download/build-{build}/u60-install.sh -o /tmp/u60-install.sh && sh /tmp/u60-install.sh -y",
       "", "Devices that already run a build with System Update can upgrade from the screen (Settings > System Update) or the web UI."]
(dist.parent / "release-notes.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=1))
