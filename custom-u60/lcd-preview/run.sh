#!/usr/bin/env bash
# Host build of the LCD UI + screenshots and layout audit in zh-CN / zh-TW / English.
# Run after custom-u60/apply_patches.py. Output: build/lcd-preview/
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$REPO/build/lcd-preview"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
rm -rf "$OUT"; mkdir -p "$OUT"

pick() { for f in "$@"; do [ -f "$f" ] && { echo "$f"; return; }; done; fc-match -f '%{file}' "${@: -1}" ; }
mkdir -p /tmp/preview-fonts
cp "$(pick /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc 'Noto Sans CJK SC')" /tmp/preview-fonts/ui.ttf
cp "$(pick /usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-Regular.ttf /usr/share/fonts/truetype/roboto/hinted/Roboto-Regular.ttf 'Roboto')" /tmp/preview-fonts/latin.ttf
cp "$(pick /usr/share/fonts/truetype/roboto/unhinted/RobotoCondensedTTF/RobotoCondensed-Regular.ttf /usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/RobotoCondensed-Regular.ttf /usr/share/fonts/truetype/roboto/hinted/RobotoCondensed-Regular.ttf 'Roboto Condensed')" /tmp/preview-fonts/num.ttf

cp -r "$REPO/native-screen" "$WORK/ns"
python3 "$REPO/custom-u60/lcd-preview/instrument.py" "$WORK/ns"
mkdir -p "$WORK/o"
for s in backlight drm_disp json key_input qrcodegen touch_input gfx state ui_main; do
    gcc -std=c11 -O1 -D_GNU_SOURCE -w -I"$WORK/ns/include" $(pkg-config --cflags freetype2) \
        -c "$WORK/ns/src/$s.c" -o "$WORK/o/$s.o"
done
gcc "$WORK"/o/*.o $(pkg-config --libs freetype2) -lm -lz -o "$WORK/u60-screen-ui"

REPORT="$OUT/report.md"
: > "$REPORT"
for lang in 0:zh-CN 1:zh-TW 2:en; do
    echo "${lang%%:*}" | sudo -n tee /etc/u60-screen-lang >/dev/null 2>&1 || echo "${lang%%:*}" > /etc/u60-screen-lang
    python3 "$REPO/custom-u60/lcd-preview/audit.py" "$WORK/u60-screen-ui" "$OUT/${lang##*:}" "${lang##*:}" \
        '{"U60_X_CHAN":"2","U60_X_IP":"China · Guangzhou · China Mobile"}' >> "$REPORT"
done
cat "$REPORT"

# Animated carousel (lock screen unlock + every home page with the real settle animation),
# rendered with the same motion code as the device. Attached to each GitHub Release.
for lang in 0:zh-CN 2:en; do
    echo "${lang%%:*}" | sudo -n tee /etc/u60-screen-lang >/dev/null 2>&1 || echo "${lang%%:*}" > /etc/u60-screen-lang
    SEQ="$WORK/seq-${lang##*:}"; mkdir -p "$SEQ"
    U60_TLOG=/dev/null U60_X_SEQ=carousel U60_X_SEQ_DIR="$SEQ" "$WORK/u60-screen-ui" --demo --dump-bmp "$WORK/seq.bmp" --page 1 >/dev/null 2>&1 || true
    python3 "$REPO/custom-u60/lcd-preview/make_gif.py" "$SEQ" "$OUT/lcd-carousel-${lang##*:}.gif" 0.75 || true
done
