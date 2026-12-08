} else if (cmd == 'ota-check' || cmd == 'ota-status' || cmd == 'ota-start') {
	// Online update. Release side: version.json written by custom-u60/ota/make_manifest.py.
	const OTA_CACHE = '/tmp/u60-ota.json', OTA_JOB = '/tmp/u60-ota-job.json', OTA_BUSY = '/tmp/u60-ota-checking';
	let kv = {};
	for (let ln in split(fs.readfile('/etc/u60-build') || '', '\n')) {
		let m = match(ln, /^([A-Z_]+)=(.*)$/);
		if (m) kv[m[1]] = trim(m[2]);
	}
	let repo = match(kv.REPO || '', /^[A-Za-z0-9._-]+\/[A-Za-z0-9._-]+$/) ? kv.REPO : 'Jasper2026AI/openwrt-Mu5250';
	let cur = int(kv.BUILD || '0', 10) || 0;
	let bat = int(trim(fs.readfile('/sys/class/power_supply/battery/capacity') || '100'), 10);
	let usb = int(trim(fs.readfile('/sys/class/power_supply/usb/online') || '0'), 10) > 0 ||
	          int(trim(fs.readfile('/sys/class/power_supply/usb/voltage_now') || '0'), 10) >= 4000000;
	let read_job = function() {
		let j = safe_json(fs.readfile(OTA_JOB), null);
		if (type(j) != 'object') return { stage: 'idle', pct: 0 };
		let age = time() - (j.ts || 0);
		let st = j.stage;
		// a worker that stopped reporting (killed, power loss) must not block the next attempt
		if ((st == 'starting' && age > 60) || ((st == 'download' || st == 'verify') && age > 180) || (st == 'install' && age > 1200))
			return { ...j, stage: 'error', error: 'stalled' };
		return j;
	};
	let check_busy = function() {
		let bs = fs.stat(OTA_BUSY);
		return !!(bs && time() - bs.mtime < 120);
	};
	let job_running = function(j) {
		return j.stage == 'starting' || j.stage == 'download' || j.stage == 'verify' || j.stage == 'install' || j.stage == 'reboot';
	};
	let snapshot = function() {
		let c = safe_json(fs.readfile(OTA_CACHE), null);
		if (type(c) != 'object') c = { ok: true, checked_at: 0, cur, cur_commit: kv.COMMIT || '', cur_date: kv.DATE || '', latest: 0, has_update: 0, notes: [] };
		c.cur = cur; c.cur_commit = kv.COMMIT || ''; c.cur_date = kv.DATE || '';
		c.has_update = (c.latest > cur) ? 1 : 0;
		c.checking = check_busy() ? 1 : 0;
		c.repo = repo;
		c.bat_pct = bat; c.usb = usb ? 1 : 0;
		c.power_ok = (usb || bat >= 30) ? 1 : 0;
		c.job = read_job();
		return c;
	};

	if (cmd == 'ota-status') {
		print(sprintf('%J\n', snapshot()));
		exit(0);
	}

	if (cmd == 'ota-check' && ARGV[1] == 'bg') {
		// web front ends: return at once and poll ota-status (a check can take up to ~45 s offline)
		if (!check_busy()) {
			fs.writefile(OTA_BUSY, '' + time());
			spawn_detached('/usr/bin/u60-ctl ota-check');
		}
		print(sprintf('%J\n', snapshot()));
		exit(0);
	}

	if (cmd == 'ota-check') {
		let auto = (ARGV[1] == 'auto');
		fs.writefile(OTA_BUSY, '' + time());
		let tmp = '/tmp/u60-ota-version.json';
		let got = null, err = '';
		for (let pfx in [ '', 'https://ghfast.top/', 'https://gh-proxy.com/' ]) {
			fs.unlink(tmp);
			system(`curl -fsSL --connect-timeout 8 --max-time 15 -o ${tmp} ${sq(pfx + 'https://github.com/' + repo + '/releases/latest/download/version.json')} >/dev/null 2>&1`);
			got = safe_json(fs.readfile(tmp), null);
			if (type(got) == 'object' && int(got.build ?? 0, 10) > 0 && match('' + got.sha256, /^[0-9a-f]{64}$/) && match('' + got.pkg, /^[A-Za-z0-9._-]+\.tar\.gz$/))
				break;
			got = null;
		}
		fs.unlink(tmp);
		let c = safe_json(fs.readfile(OTA_CACHE), null);
		if (type(c) != 'object') c = { latest: 0, notes: [] };
		if (got) {
			let notes = [];
			// screen language picks the list: Chinese (0 / 1) or English (2); either falls back to the other
			let zh_ui = trim(fs.readfile('/etc/u60-screen-lang') || '') != '2';
			let src = (zh_ui && type(got.notes_zh) == 'array' && length(got.notes_zh)) ? got.notes_zh
				: ((type(got.notes) == 'array' && length(got.notes)) ? got.notes
				: (type(got.notes_zh) == 'array' ? got.notes_zh : []));
			for (let n in src)
				if (length(notes) < 12) push(notes, substr(replace('' + n, /[\x01-\x1f]/g, ' '), 0, 140));
			c = {
				ok: true, checked_at: time(), error: '',
				latest: int(got.build, 10), latest_date: '' + (got.date || ''), latest_commit: '' + (got.commit || ''),
				pkg: got.pkg, sha256: got.sha256, size: int(got.size ?? 0, 10) || 0,
				size_mb: sprintf('%.1f', (int(got.size ?? 0, 10) || 0) / 1048576.0),
				notes, notes_n: length(notes)
			};
			for (let i = 0; i < 6; i++) c[`n${i}`] = (i < length(notes)) ? notes[i] : '';
		} else {
			c.ok = false; c.error = 'network'; c.checked_at = time();
		}
		fs.writefile(OTA_CACHE + '.tmp', sprintf('%J\n', c));
		fs.rename(OTA_CACHE + '.tmp', OTA_CACHE);
		fs.unlink(OTA_BUSY);

		// daily check: tell the push channels once per new build (never installs by itself)
		if (auto && got && c.latest > cur) {
			let seen = int(trim(fs.readfile('/data/openwrt-custom/state/ota-notified') || '0'), 10);
			if (seen != c.latest) {
				let en = trim(fs.readfile('/etc/u60-screen-lang') || '') == '2';
				let title = en ? `🆕 U60 Pro firmware update build-${c.latest}` : `🆕 U60 Pro 固件更新 build-${c.latest}`;
				let body = en
					? `Running build-${cur || '?'}; build-${c.latest} (${c.latest_date}) is available. Install it from the screen (Settings > System Update) or the web UI.`
					: `当前 build-${cur || '?'}，可升级到 build-${c.latest}（${c.latest_date}）。在机身屏幕「设置 → 系统更新」或网页后台确认后安装。`;
				if (length(c.notes)) body += '\n' + join('\n', map(slice(c.notes, 0, 5), n => '· ' + n));
				system(`/usr/sbin/u60-bark push-note ${sq(title)} ${sq(body)} >/dev/null 2>&1`);
				fs.writefile('/data/openwrt-custom/state/ota-notified', `${c.latest}\n`);
			}
		}
		print(sprintf('%J\n', snapshot()));
		exit(0);
	}

	// ota-start
	let c = snapshot();
	let fail = function(code) {
		print(sprintf('%J\n', { ...c, ok: false, error: code }));
		exit(1);
	};
	if (job_running(c.job)) fail('busy');
	if (!(c.latest > cur) || !c.pkg || !c.sha256) fail('no_update');
	if (!c.power_ok) fail('low_battery');
	let base = `https://github.com/${repo}/releases/download/build-${c.latest}`;
	fs.writefile(OTA_JOB, sprintf('%J\n', { stage: 'starting', pct: 0, build: c.latest, error: '', detail: '', ts: time() }));
	spawn_detached(`flock -n /tmp/u60-ota.lock sh /usr/libexec/u60-ota-worker.sh ${c.latest} ${sq(base)} ${sq(c.pkg)} ${sq(c.sha256)} ${c.size || 0}`,
	               '/tmp/u60-ota-worker.log');
	print(sprintf('%J\n', { ...snapshot(), ok: true }));
} else if (cmd == 'wifi-chan-probe') {
