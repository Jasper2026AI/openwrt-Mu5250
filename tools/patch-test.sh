#!/bin/bash
# Patch a throwaway copy of this checkout and check the result, without touching the
# working tree. Uses the committed tree plus your uncommitted custom-u60/ and
# rootfs-overlay/ changes.
#   tools/patch-test.sh           apply patches + English UI check
#   tools/patch-test.sh --lcd     also build the LCD UI on the host (needs gcc, freetype)
#   tools/patch-test.sh --keep    keep the patched copy (path is printed)
set -e
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LCD=0; KEEP=0
for a in "$@"; do case "$a" in --lcd) LCD=1 ;; --keep) KEEP=1 ;; *) echo "unknown option: $a" >&2; exit 2 ;; esac; done

WT="$(mktemp -d "${TMPDIR:-/tmp}/u60-patch-test.XXXXXX")"
cleanup() { [ "$KEEP" = 1 ] && return; git -C "$REPO" worktree remove --force "$WT" >/dev/null 2>&1 || rm -rf "$WT"; }
trap cleanup EXIT
rmdir "$WT"
git -C "$REPO" worktree add -q --detach "$WT" HEAD
cp -r "$REPO/custom-u60/." "$WT/custom-u60/"
cp -r "$REPO/rootfs-overlay/." "$WT/rootfs-overlay/"
[ -d "$REPO/tools" ] && cp -r "$REPO/tools/." "$WT/tools/"

cd "$WT"
echo "==> apply_patches.py"
if ! python3 custom-u60/apply_patches.py --in-place >apply.log 2>&1; then
	grep -v '^\[OK\]' apply.log; echo "apply_patches.py failed: the checks below would run on a half-patched tree" >&2; exit 1
fi
grep -v '^\[OK\]' apply.log || true
echo "==> English UI check"
node tools/i18n-check.js

if [ "$LCD" = 1 ]; then
	echo "==> LCD UI host build"
	W="$WT/build/lcdbin"; mkdir -p "$W/o"; cp -r native-screen "$W/ns"
	python3 custom-u60/lcd-preview/instrument.py "$W/ns" >/dev/null
	for s in backlight drm_disp json key_input qrcodegen touch_input gfx state ui_main; do
		gcc -std=c11 -O1 -D_GNU_SOURCE -Wall -Wno-unused-function -Wno-unused-parameter -Wno-unused-variable \
			-I"$W/ns/include" $(pkg-config --cflags freetype2) -c "$W/ns/src/$s.c" -o "$W/o/$s.o" 2>"$W/$s.log" ||
			{ cat "$W/$s.log"; exit 1; }
		grep -E 'warning: (implicit|incompatible)' "$W/$s.log" || true   # the kinds that break the target build
	done
	gcc "$W"/o/*.o $(pkg-config --libs freetype2) -lm -lz -o "$W/ui"
	echo "LCD UI built: $W/ui"
fi
[ "$KEEP" = 1 ] && echo "Patched copy kept at $WT"
echo "==> OK"
