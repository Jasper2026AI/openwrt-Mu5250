#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# u60-ota-worker: download -> verify -> install one release, reporting progress to
# /tmp/u60-ota-job.json. Started detached by `u60-ctl ota-start`; never run twice at once.
# Usage: u60-ota-worker.sh <build> <release base url> <package name> <sha256> <size bytes>

BUILD="$1"
BASE="$2"
PKG="$3"
SHA="$4"
SIZE="$5"

JOB=/tmp/u60-ota-job.json
WORK=/data/openwrt-custom/.ota
LOG="$WORK/install.log"

job() {   # job <stage> <pct> [error code] [detail]
	_d="$(printf '%s' "${4:-}" | tr -d '"\\' | tr -c ' -~' ' ' | cut -c1-160)"
	printf '{"stage":"%s","pct":%d,"build":%d,"error":"%s","detail":"%s","ts":%d}\n' \
		"$1" "$2" "$BUILD" "${3:-}" "$_d" "$(date +%s)" > "$JOB.tmp" && mv -f "$JOB.tmp" "$JOB"
}

fail() {
	job error 0 "$1" "$2"
	rm -f "$WORK/pkg.tar.gz" "$WORK/u60-install.sh"
	exit 1
}

case "$BUILD" in ''|*[!0-9]*) fail bad_args ;; esac
case "$SHA" in *[!0-9a-f]*|'') fail bad_args ;; esac
case "$SIZE" in ''|*[!0-9]*) SIZE=0 ;; esac
case "$BASE$PKG" in *[!A-Za-z0-9._/:-]*) fail bad_args ;; esac

mkdir -p "$WORK" || fail no_space
rm -f "$WORK/pkg.tar.gz" "$WORK/u60-install.sh" "$LOG"

# Free space on /data: the package plus what the installer itself needs for an upgrade (180 MB)
AVAIL_KB="$(df -Pk /data 2>/dev/null | awk 'NR==2 {print $4}')"
case "$AVAIL_KB" in ''|*[!0-9]*) AVAIL_KB=0 ;; esac
NEED_KB=$(( SIZE / 1024 + 194560 ))
if [ "$AVAIL_KB" -lt "$NEED_KB" ] && [ -d /data/openwrt-custom/versions ]; then
	_cur="$(readlink /data/openwrt-custom/current 2>/dev/null || :)"
	for _v in /data/openwrt-custom/versions/*; do
		[ -e "$_v" ] || continue
		[ "$_v" = "$_cur" ] && continue
		[ / -ef "$_v" ] 2>/dev/null && continue
		rm -rf "$_v" 2>/dev/null || :
	done
	AVAIL_KB="$(df -Pk /data 2>/dev/null | awk 'NR==2 {print $4}')"
	case "$AVAIL_KB" in ''|*[!0-9]*) AVAIL_KB=0 ;; esac
fi
[ "$AVAIL_KB" -ge "$NEED_KB" ] || fail no_space "$((AVAIL_KB / 1024)) MB free"

# download <url> <out> : direct first, then the same mirrors the installer uses
fetch() {
	for _pfx in "" "https://ghfast.top/" "https://gh-proxy.com/"; do
		rm -f "$2"
		curl -fsSL --connect-timeout 15 --max-time 1800 --retry 2 -o "$2" "${_pfx}$1" &
		_cp=$!
		while kill -0 "$_cp" 2>/dev/null; do
			if [ "$3" = "progress" ] && [ "$SIZE" -gt 0 ]; then
				_got="$(wc -c < "$2" 2>/dev/null || echo 0)"
				job download $(( _got * 100 / SIZE ))
			fi
			sleep 1
		done
		wait "$_cp" && [ -s "$2" ] && return 0
	done
	return 1
}

job download 0
fetch "$BASE/$PKG" "$WORK/pkg.tar.gz" progress || fail download_failed
fetch "$BASE/u60-install.sh" "$WORK/u60-install.sh" || fail download_failed

job verify 100
GOT="$(sha256sum "$WORK/pkg.tar.gz" | awk '{print $1}')"
[ "$GOT" = "$SHA" ] || fail sha_mismatch "$GOT"
grep -q "$SHA" "$WORK/u60-install.sh" || fail sha_mismatch installer
sh -n "$WORK/u60-install.sh" || fail download_failed installer

job install 100
# The installer keeps settings, password, SSH keys and extra packages on upgrade
if ! sh "$WORK/u60-install.sh" -y --no-reboot --file "$WORK/pkg.tar.gz" > "$LOG" 2>&1 </dev/null; then
	fail install_failed "$(grep -v '^[[:space:]]*$' "$LOG" | tail -n 1 | sed 's/\x1b\[[0-9;]*m//g')"
fi
rm -f "$WORK/pkg.tar.gz" "$WORK/u60-install.sh"
echo "$BUILD" > /data/openwrt-custom/state/ota-installed

job reboot 100
sync
sleep 4
reboot
