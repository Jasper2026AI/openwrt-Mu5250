'use strict';
'require view';
'require dom';
'require fs';
'require ui';
'require u60-tr as _u60t';
var E = _u60t.wrapE(window.E);

// System > Online Update: check GitHub Releases and install a new build (u60-ctl ota-*).

var OTA_CSS = [
	'.u60-ota { display:flex; flex-direction:column; gap:16px; max-width:980px; }',
	'.u60-ota-card { padding:20px 22px; border-radius:14px; border:1px solid rgba(148,163,184,0.26); background:rgba(148,163,184,0.06); display:flex; flex-direction:column; gap:12px; }',
	'.u60-ota-card.is-new { border-color:rgba(59,130,246,0.55); background-image:linear-gradient(135deg, rgba(37,99,235,0.14), rgba(16,185,129,0.06)); }',
	'.u60-ota-row { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }',
	'.u60-ota-title { font-size:16px; font-weight:700; line-height:1.35; margin:0; }',
	'.u60-ota-ver { font-size:24px; font-weight:700; letter-spacing:0.2px; }',
	'.u60-ota-sub { font-size:12.5px; opacity:0.75; line-height:1.6; margin:0; }',
	'.u60-ota-meta { display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:10px; }',
	'.u60-ota-box { padding:10px 14px; border-radius:11px; border:1px solid rgba(148,163,184,0.22); background:rgba(148,163,184,0.05); display:flex; flex-direction:column; gap:3px; min-width:0; }',
	'.u60-ota-box b { font-size:14px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }',
	'.u60-ota-badge { display:inline-flex; align-items:center; padding:3px 11px; border-radius:999px; font-size:12px; font-weight:600; }',
	'.u60-ota-badge.ok { background:rgba(16,185,129,0.16); color:#10b981; border:1px solid rgba(16,185,129,0.35); }',
	'.u60-ota-badge.new { background:rgba(59,130,246,0.18); color:#3b82f6; border:1px solid rgba(59,130,246,0.4); }',
	'.u60-ota-badge.warn { background:rgba(245,158,11,0.16); color:#f59e0b; border:1px solid rgba(245,158,11,0.38); }',
	'.u60-ota-badge.err { background:rgba(239,68,68,0.14); color:#ef4444; border:1px solid rgba(239,68,68,0.36); }',
	'.u60-ota-notes { margin:0; padding-left:18px; display:flex; flex-direction:column; gap:4px; font-size:13px; line-height:1.5; }',
	'.u60-ota-bar { height:8px; border-radius:999px; background:rgba(148,163,184,0.2); overflow:hidden; }',
	'.u60-ota-bar > i { display:block; height:100%; background:linear-gradient(90deg, #2563eb, #22d3ee); border-radius:999px; transition:width .4s ease; }',
	'.u60-ota-btns { display:flex; gap:10px; flex-wrap:wrap; justify-content:flex-end; }',
	'.u60-ota-btns .btn { min-width:118px; }'
].join('\n');

var ERRORS = {
	network: '无法连接 GitHub，请检查网络后重试',
	busy: '已有升级任务在进行中',
	no_update: '已是最新版本',
	low_battery: '电量低于 30%，请先接通电源',
	no_space: '/data 剩余空间不足',
	download_failed: '下载失败，请检查网络后重试',
	sha_mismatch: '文件校验失败（下载不完整），请重试',
	install_failed: '安装失败，系统未改动',
	stalled: '升级进程意外中断，请重试',
	bad_args: '更新信息无效，请重新检查'
};

function errText(code) { return ERRORS[code] || ('升级失败：' + (code || '未知错误')); }

function ago(ts) {
	if (!ts) return '尚未检查';
	var d = Math.max(0, Math.floor(Date.now() / 1000) - ts);
	if (d < 60) return '刚刚检查';
	// number and unit translated apart ("25 分钟" must not hit a "5 分钟" phrase)
	if (d < 3600) return Math.floor(d / 60) + _u60t.tr(' 分钟前检查');
	if (d < 86400) return Math.floor(d / 3600) + _u60t.tr(' 小时前检查');
	return Math.floor(d / 86400) + _u60t.tr(' 天前检查');
}

function running(j) {
	return j && [ 'starting', 'download', 'verify', 'install', 'reboot' ].indexOf(j.stage) >= 0;
}

function ctl(args) {
	return fs.exec('/usr/bin/u60-ctl', args).then(function(r) {
		try { return JSON.parse((r && r.stdout) || '{}'); } catch (e) { return {}; }
	}).catch(function() { return {}; });
}

return view.extend({
	load: function() { return ctl([ 'ota-status' ]); },

	render: function(st) {
		var self = this;
		var root = E('div', { 'class': 'u60-ota' });
		document.head.appendChild(E('style', {}, OTA_CSS));

		var draw = function(c) {
			c = c || {};
			var j = c.job || {};
			var busy = running(j);
			var hasNew = !!c.has_update;
			var badge;
			if (c.checking) badge = E('span', { 'class': 'u60-ota-badge warn' }, '检查中…');
			else if (busy) badge = E('span', { 'class': 'u60-ota-badge warn' }, '升级中');
			else if (hasNew) badge = E('span', { 'class': 'u60-ota-badge new' }, '有新版本');
			else if (c.checked_at && c.ok === false) badge = E('span', { 'class': 'u60-ota-badge err' }, '检查失败');
			else if (c.checked_at) badge = E('span', { 'class': 'u60-ota-badge ok' }, '已是最新');
			else badge = E('span', { 'class': 'u60-ota-badge warn' }, '尚未检查');

			var cards = [];
			cards.push(E('div', { 'class': 'u60-ota-card' + (hasNew ? ' is-new' : '') }, [
				E('div', { 'class': 'u60-ota-row' }, [
					E('div', {}, [
						E('p', { 'class': 'u60-ota-sub' }, '当前版本'),
						E('div', { 'class': 'u60-ota-ver', 'translate': 'no' }, c.cur ? ('build-' + c.cur) : '未知版本')
					]),
					badge
				]),
				E('div', { 'class': 'u60-ota-meta' }, [
					E('div', { 'class': 'u60-ota-box' }, [ E('span', { 'class': 'u60-ota-sub' }, '编译日期'), E('b', { 'translate': 'no' }, c.cur_date || '—') ]),
					E('div', { 'class': 'u60-ota-box' }, [ E('span', { 'class': 'u60-ota-sub' }, '提交版本'), E('b', { 'translate': 'no' }, c.cur_commit || '—') ]),
					E('div', { 'class': 'u60-ota-box' }, [ E('span', { 'class': 'u60-ota-sub' }, '最新版本'), E('b', { 'translate': 'no' }, c.latest ? ('build-' + c.latest + (c.latest_date ? ' · ' + c.latest_date : '')) : '—') ]),
					E('div', { 'class': 'u60-ota-box' }, [ E('span', { 'class': 'u60-ota-sub' }, '更新源'), E('b', { 'translate': 'no' }, c.repo || '—') ])
				]),
				E('p', { 'class': 'u60-ota-sub' }, [
					c.checking ? '正在检查 GitHub 上的最新版本…' :
						((c.checked_at && c.ok === false) ? errText(c.error || 'network') :
						(hasNew ? ('发现新版本 build-' + c.latest + ' · ' + (c.size_mb || '?') + ' MB') : '已是最新版本')),
					' · ', ago(c.checked_at), ' · ', '每天自动检查一次，有新版本时通过消息推送通知'
				])
			]));

			if (hasNew && c.notes && c.notes.length) {
				cards.push(E('div', { 'class': 'u60-ota-card' }, [
					E('h3', { 'class': 'u60-ota-title' }, '更新内容'),
					E('ul', { 'class': 'u60-ota-notes', 'translate': 'no' }, c.notes.map(function(n) { return E('li', {}, n); }))
				]));
			}

			if (j.stage && j.stage !== 'idle') {
				var label, pct = 100;
				if (j.stage === 'starting') label = '正在准备…';
				else if (j.stage === 'download') { pct = Math.max(0, Math.min(100, j.pct || 0)); label = '正在下载 ' + pct + '%'; }
				else if (j.stage === 'verify') label = '正在校验文件';
				else if (j.stage === 'install') label = '正在安装，约需 1–2 分钟，请勿断电';
				else if (j.stage === 'reboot') label = '安装完成，设备正在重启，约 1 分钟后刷新本页';
				else label = errText(j.error) + (j.detail ? '（' + j.detail + '）' : '');
				cards.push(E('div', { 'class': 'u60-ota-card' }, [
					E('div', { 'class': 'u60-ota-row' }, [
						E('h3', { 'class': 'u60-ota-title' }, '升级进度' + (j.build ? ' · build-' + j.build : '')),
						E('span', { 'class': 'u60-ota-badge ' + (j.stage === 'error' ? 'err' : 'warn') }, j.stage === 'error' ? '升级失败' : '升级进行中')
					]),
					j.stage === 'error' ? '' : E('div', { 'class': 'u60-ota-bar' }, E('i', { 'style': 'width:' + pct + '%' })),
					E('p', { 'class': 'u60-ota-sub' }, label)
				]));
			}

			var btnCheck = E('button', {
				'class': 'btn cbi-button',
				'disabled': (c.checking || busy) ? '' : null,
				'click': function() {
					btnCheck.disabled = true;
					ctl([ 'ota-check', 'bg' ]).then(draw);
				}
			}, '检查更新');
			var btnUp = E('button', {
				'class': 'btn cbi-button cbi-button-apply',
				'disabled': (!hasNew || busy || c.checking) ? '' : null,
				'click': function() {
					if (!c.power_ok) { ui.addNotification(null, E('p', _u60t.tr('电量低于 30%，请先接通电源')), 'warning'); return; }
					if (!window.confirm(_u60t.tr('确定升级到 build-' + c.latest + '？\n\n下载并校验后会自动安装并重启（约 3–5 分钟），设置、密码与已装插件会保留。升级期间请勿断电。'))) return;
					btnUp.disabled = true;
					ctl([ 'ota-start' ]).then(function(r) {
						if (r && r.ok === false) ui.addNotification(null, E('p', _u60t.tr(errText(r.error))), 'warning');
						draw(r);
					});
				}
			}, busy ? '升级中…' : '立即升级');

			cards.push(E('div', { 'class': 'u60-ota-card' }, [
				E('div', { 'class': 'u60-ota-row' }, [
					E('p', { 'class': 'u60-ota-sub', 'style': 'flex:1;min-width:240px;' },
						'升级会保留网络、Wi-Fi、密码与已装插件等设置；新系统启动失败时会先自动切回上一版，仍失败才回到原厂系统。也可以在机身屏幕「设置 → 系统更新」中操作。'),
					E('div', { 'class': 'u60-ota-btns' }, [ btnCheck, btnUp ])
				])
			]));

			dom.content(root, cards);
			self.schedule(c);
		};

		this.draw = draw;
		draw(st);
		return E('div', {}, [
			E('h2', {}, '在线更新'),
			E('div', { 'class': 'cbi-map-descr' }, '从 GitHub Releases 检查并安装新版本固件。'),
			root
		]);
	},

	// poll quickly while something is happening, slowly otherwise; reload after a reboot
	schedule: function(c) {
		var self = this;
		if (this.timer) window.clearTimeout(this.timer);
		var j = (c && c.job) || {};
		var fast = (c && c.checking) || running(j);
		this.timer = window.setTimeout(function() {
			ctl([ 'ota-status' ]).then(function(n) {
				if (j.stage === 'reboot' && (!n || !n.cur)) return self.schedule(c);
				self.draw(n && n.cur !== undefined ? n : c);
			});
		}, fast ? 1500 : 30000);
	},

	handleSaveApply: null,
	handleSave: null,
	handleReset: null
});
