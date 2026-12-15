# tools

Checks for working on this repository. Neither changes your working tree.

| Script | What it does |
|---|---|
| `patch-test.sh [--lcd] [--keep]` | Patches a temporary copy of the checkout with `custom-u60/apply_patches.py`, then runs `i18n-check.js`. `--lcd` also builds the LCD UI on the host. Run it before every commit that touches `custom-u60/` or `rootfs-overlay/`, and after every upstream merge. |
| `i18n-check.js` | Run from the root of a patched tree. Lists LuCI views, LuCI templates and `/u60/` strings that stay Chinese in English mode and exits 1 if there are any. `--str '文字' …` shows how single strings translate. CI runs it in the `lcd-preview` job. |
| `i18n-allow.txt` | Chinese strings that are meant to stay Chinese (language names, data patterns). |

Missing English goes into `custom-u60/i18n-en-extra.json` as `["中文", "English"]` pairs.

`apply_patches.py` refuses to run in a git checkout unless you pass `--in-place`, because it
rewrites files in place and the patched output would end up in a commit.
