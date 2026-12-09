'use strict';
'require view';
'require dom';
'require fs';
'require ui';
'require u60-tr as _u60t';
var E = _u60t.wrapE(window.E);

// Cellular > Lost Device & SIM Lock: lock-screen note, SIM / power-on / battery alerts, lost mode, SMS commands,
// SIM PIN management and SIM binding
// (/usr/sbin/u60-lost through u60-ctl lost-*).

var LOST_CSS = [
	'.u60-lost { display:flex; flex-direction:column; gap:16px; max-width:980px; }',
	'.u60-lost-card { padding:20px 22px; border-radius:14px; border:1px solid rgba(148,163,184,0.26); background:rgba(148,163,184,0.06); display:flex; flex-direction:column; gap:12px; }',
	'.u60-lost-card.is-on { border-color:rgba(239,68,68,0.55); background-image:linear-gradient(135deg, rgba(239,68,68,0.16), rgba(245,158,11,0.06)); }',
	'.u60-lost-row { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }',
	'.u60-lost-title { font-size:16px; font-weight:700; line-height:1.35; margin:0; }',
	'.u60-lost-big { font-size:22px; font-weight:700; }',
	'.u60-lost-sub { font-size:12.5px; opacity:0.75; line-height:1.6; margin:0; }',
	'.u60-lost-badge { display:inline-flex; align-items:center; padding:3px 11px; border-radius:999px; font-size:12px; font-weight:600; }',
	'.u60-lost-badge.ok { background:rgba(16,185,129,0.16); color:#10b981; border:1px solid rgba(16,185,129,0.35); }',
	'.u60-lost-badge.off { background:rgba(148,163,184,0.16); color:#94a3b8; border:1px solid rgba(148,163,184,0.35); }',
	'.u60-lost-badge.warn { background:rgba(245,158,11,0.16); color:#f59e0b; border:1px solid rgba(245,158,11,0.38); }',
	'.u60-lost-badge.err { background:rgba(239,68,68,0.14); color:#ef4444; border:1px solid rgba(239,68,68,0.36); }',
	'.u60-lost-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:10px 18px; }',
	'.u60-lost-field { display:flex; flex-direction:column; gap:5px; min-width:0; }',
	'.u60-lost-field > span { font-size:12.5px; opacity:0.8; }',
	'.u60-lost-field input, .u60-lost-field select { width:100%; box-sizing:border-box; }',
	'.u60-lost-check { display:flex; align-items:center; gap:8px; font-size:13.5px; cursor:pointer; }',
	'.u60-lost-check input { margin:0; }',
	'.u60-lost-box { padding:10px 14px; border-radius:11px; border:1px solid rgba(148,163,184,0.22); background:rgba(148,163,184,0.05); font-size:13px; line-height:1.7; }',
	'.u60-lost-code { font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12.5px; padding:1px 6px; border-radius:6px; background:rgba(148,163,184,0.16); }',
	'.u60-lost-btns { display:flex; gap:10px; flex-wrap:wrap; justify-content:flex-end; }',
	'.u60-lost-btns .btn { min-width:118px; }'
].join('\n');

function ctl(args) {
	return fs.exec('/usr/bin/u60-ctl', args).then(function(r) {
		try { return JSON.parse((r && r.stdout) || '{}'); } catch (e) { return {}; }
	}).catch(function() { return {}; });
}

function hm(ts) {
	if (!ts) return '—';
	var d = new Date(ts * 1000);
	var p = function(n) { return (n < 10 ? '0' : '') + n; };
	return p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
}

function cellLine(sn) {
	if (!sn || !sn.cell_id) return _u60t.tr('暂无（未注册网络）');
	return sn.mcc + '-' + sn.mnc + ' · TAC ' + (sn.tac || '?') + ' · CI ' + sn.cell_id +
		(sn.rat ? ' · ' + sn.rat + (sn.band && sn.band !== '--' ? ' ' + sn.band : '') : '') +
		(sn.pci > 0 ? ' · PCI ' + sn.pci : '') + (sn.rsrp < 0 ? ' · ' + sn.rsrp + ' dBm' : '');
}

function stat(label, val) {
	return E('div', { 'class': 'u60-lost-box' }, [
		E('div', { 'class': 'u60-lost-sub' }, label), E('b', { 'translate': 'no', 'style': 'font-size:15px;' }, val)
	]);
}

var SIM_ERR = {
	wrong: 'PIN 码错误', blocked: 'SIM 卡已锁死，请输入 PUK 码', perm_blocked: 'SIM 卡已永久锁定', no_card: '未检测到 SIM 卡',
	bad_input: 'PIN 码为 4–8 位数字，PUK 码为 8 位数字', screen_pin_default: '请先在小屏把锁屏密码从 0000 改成别的',
	already_enabled: 'PIN 码已开启', not_enabled: 'PIN 码未开启', not_needed: 'SIM 卡无需解锁', busy: '操作进行中，请稍候'
};
var PIN_TXT = { disabled: 'SIM 卡 PIN 未开启', 'enabled-verified': 'SIM 卡 PIN 已开启', 'enabled-not-verified': '等待输入 PIN 码',
	blocked: '已锁死（需 PUK 码）', 'permanently-blocked': '已永久锁定', unknown: '状态未知' };

// SIM lock cards (u60-ctl simlock ...): PIN state and operations, SIM binding
function simCards(root) {
	var last = null;
	var draw = function(r) {
		if (!r || !r.card) r = last || { card: {}, bind: {} };
		last = r;
		var c = r.card, b = r.bind || {};
		var val = function(id) { var e = document.getElementById(id); return e ? e.value : ''; };
		var run = function(op, a, bb) {
			var left = op === 'unblock' ? c.puk_retries : c.retries;
			var args = [ 'simlock', 'pin', op, a || '-', bb || '-', document.getElementById('sl-save').checked ? '1' : '0', '0' ];
			if (left <= 1 && c.pin1 !== 'disabled') {
				if (!window.confirm(_u60t.tr('这是最后 1 次机会，输错 SIM 卡将被锁死。确定继续？'))) return;
				args[6] = '1';
			}
			ctl(args).then(function(x) {
				ui.addNotification(null, E('p', x && x.ok === false ? (SIM_ERR[x.error] || '操作失败，请重试') : '操作成功'), x && x.ok === false ? 'warning' : 'info');
				draw(x);
			});
		};
		var cards = [];
		var pinOn = c.pin1 === 'enabled-verified';
		var line = !r.qmi_ok ? '无法读取 SIM 卡状态' : (!c.present ? '未检测到 SIM 卡' : null);
		cards.push(E('div', { 'class': 'u60-lost-card' + (c.need ? ' is-on' : '') }, [
			E('div', { 'class': 'u60-lost-row' }, [
				E('div', {}, [
					E('p', { 'class': 'u60-lost-sub' }, c.slot === 'internal' ? '内置 eSIM' : '外插 SIM 卡'),
					E('div', { 'class': 'u60-lost-big' }, line || PIN_TXT[c.pin1] || c.pin1)
				]),
				E('span', { 'class': 'u60-lost-badge ' + (c.need ? 'err' : (pinOn ? 'ok' : 'off')) }, c.need ? 'SIM 卡已锁定' : (pinOn ? '保护已开启' : '保护未开启'))
			]),
			c.present ? E('div', { 'class': 'u60-lost-grid' }, [
				stat('卡号尾号', c.tail || '—'),
				stat('剩余次数', c.pin1 === 'disabled' ? '—' : String(c.need === 2 ? c.puk_retries : c.retries)),
				stat('开机自动解锁', c.saved ? (c.saved_bad ? _u60t.tr('保存的 PIN 码不正确') : _u60t.tr('已保存')) : _u60t.tr('未保存 PIN 码'))
			]) : '',
			(c.need === 1 || c.need === 2) ? E('div', { 'class': 'u60-lost-grid' }, [
				E('label', { 'class': 'u60-lost-field' }, [ E('span', {}, c.need === 2 ? 'PUK 码（8 位）' : 'SIM 卡 PIN 码'),
					E('input', { 'type': 'password', 'class': 'cbi-input-password', 'id': 'sl-a', 'inputmode': 'numeric', 'maxlength': 8, 'autocomplete': 'off' }) ]),
				c.need === 2 ? E('label', { 'class': 'u60-lost-field' }, [ E('span', {}, '新 PIN 码'),
					E('input', { 'type': 'password', 'class': 'cbi-input-password', 'id': 'sl-b', 'inputmode': 'numeric', 'maxlength': 8, 'autocomplete': 'off' }) ]) : '',
				E('div', { 'class': 'u60-lost-btns', 'style': 'align-items:flex-end;' }, [
					E('button', { 'class': 'btn cbi-button cbi-button-apply', 'click': function() {
						if (c.need === 2) run('unblock', val('sl-a'), val('sl-b')); else run('verify', val('sl-a'));
					} }, '解锁 SIM 卡')
				])
			]) : '',
			(c.present && !c.need) ? E('div', { 'class': 'u60-lost-grid' }, [
				E('label', { 'class': 'u60-lost-field' }, [ E('span', {}, '当前 PIN 码'),
					E('input', { 'type': 'password', 'class': 'cbi-input-password', 'id': 'sl-a', 'inputmode': 'numeric', 'maxlength': 8, 'autocomplete': 'off' }) ]),
				E('label', { 'class': 'u60-lost-field' }, [ E('span', {}, '新 PIN 码（仅修改时填写）'),
					E('input', { 'type': 'password', 'class': 'cbi-input-password', 'id': 'sl-b', 'inputmode': 'numeric', 'maxlength': 8, 'autocomplete': 'off' }) ]),
				E('div', { 'class': 'u60-lost-btns', 'style': 'align-items:flex-end;' }, [
					E('button', { 'class': 'btn cbi-button', 'disabled': pinOn ? null : '', 'click': function() { run('change', val('sl-a'), val('sl-b')); } }, '修改 PIN 码'),
					E('button', { 'class': 'btn cbi-button ' + (pinOn ? 'cbi-button-negative' : 'cbi-button-apply'), 'click': function() { run(pinOn ? 'disable' : 'enable', val('sl-a')); } },
						pinOn ? '关闭 PIN 码' : '开启 PIN 码')
				])
			]) : '',
			check('sl-save', '保存 PIN 码，开机时自动解锁（剩最后 1 次机会时不会自动尝试）', true),
			E('p', { 'class': 'u60-lost-sub' }, '运营商初始 PIN 码多为 1234。输错 3 次需要 PUK 码（在 SIM 卡卡托上或向运营商查询），PUK 输错 10 次 SIM 卡将永久报废。')
		]));

		var list = (b.trusted || []).map(function(t) {
			return E('div', { 'class': 'u60-lost-row u60-lost-box' }, [
				E('span', { 'translate': 'no' }, (t.label ? t.label + ' · ' : '') + '…' + t.tail + (t.current ? ' ✓' : '')),
				E('button', { 'class': 'btn cbi-button cbi-button-negative', 'click': function() {
					if (window.confirm(_u60t.tr('移除这张信任的卡？'))) ctl([ 'simlock', 'untrust', t.iccid ]).then(draw);
				} }, '移除信任')
			]);
		});
		cards.push(E('div', { 'class': 'u60-lost-card' + (b.foreign ? ' is-on' : '') }, [
			E('div', { 'class': 'u60-lost-row' }, [
				E('h3', { 'class': 'u60-lost-title' }, '机卡绑定（只认信任的卡）'),
				E('label', { 'class': 'u60-lost-check' }, [
					E('input', { 'type': 'checkbox', 'checked': b.on ? '' : null, 'change': function(ev) {
						var on = ev.target.checked;
						ctl([ 'simlock', 'bind', on ? 'on' : 'off' ]).then(function(x) {
							if (x && x.ok === false) ui.addNotification(null, E('p', SIM_ERR[x.error] || '操作失败，请重试'), 'warning');
							draw(x);
						});
					} }), E('span', {}, '启用')
				])
			]),
			E('p', { 'class': 'u60-lost-sub' }, '开启时会记住当前插着的卡。插入陌生 SIM 卡时：断开所有客户端上网（设备本身仍可推送提醒）、暂停 OpenClash、开启丢失模式，并用该卡向丢失提醒里的信任号码发短信（对方号码即发件人）。用小屏锁屏密码解锁后可选择信任新卡。只管外插卡槽，内置 eSIM 不受影响。'),
			b.foreign ? E('p', { 'class': 'u60-lost-sub', 'style': 'color:#ef4444;opacity:1;' }, [ _u60t.tr('检测到陌生 SIM 卡，已断开客户端上网'), ' · ', E('span', { 'translate': 'no' }, b.ftail) ]) : '',
			r.screen_pin_default ? E('p', { 'class': 'u60-lost-sub', 'style': 'color:#f59e0b;opacity:1;' }, '小屏锁屏密码还是默认的 0000，请先在小屏「设置 → 屏幕」里修改，否则无法开启机卡绑定。') : '',
			list.length ? E('div', { 'style': 'display:flex;flex-direction:column;gap:8px;' }, list) : '',
			(b.on && c.present && !c.need && !c.trusted && c.slot === 'external') ? E('div', { 'class': 'u60-lost-btns' }, [
				E('button', { 'class': 'btn cbi-button cbi-button-apply', 'click': function() { ctl([ 'simlock', 'trust', 'web' ]).then(draw); } }, '信任当前卡')
			]) : ''
		]));
		dom.content(root, cards);
	};
	return draw;
}

function check(id, label, on) {
	return E('label', { 'class': 'u60-lost-check' }, [
		E('input', { 'type': 'checkbox', 'id': id, 'checked': on ? '' : null }), E('span', {}, label)
	]);
}

return view.extend({
	load: function() { return Promise.all([ ctl([ 'lost-status' ]), ctl([ 'simlock', 'status' ]) ]); },

	render: function(data) {
		var self = this;
		var st = data[0];
		var root = E('div', { 'class': 'u60-lost' });
		var simRoot = E('div', { 'class': 'u60-lost' });
		document.head.appendChild(E('style', {}, LOST_CSS));

		var draw = function(r) {
			if (!r || !r.config) r = self.last || { config: {}, state: {}, snapshot: {} };
			self.last = r;
			var c = r.config, s = r.state || {}, on = !!s.active;
			var cards = [];

			// 1. lost mode
			var btnMode = E('button', {
				'class': 'btn cbi-button ' + (on ? 'cbi-button-apply' : 'cbi-button-negative'),
				'click': function() {
					if (!on && !window.confirm(_u60t.tr('开启丢失模式？\n\n小屏会显示「此设备已丢失」和联系方式并强制锁屏密码，隐藏锁屏通知，关机与切换原厂需先解锁；设备会定时推送基站位置。'))) return;
					btnMode.disabled = true;
					ctl([ 'lost-mode', on ? 'off' : 'on', 'web' ]).then(draw);
				}
			}, on ? '关闭丢失模式' : '开启丢失模式');
			var btnReport = E('button', {
				'class': 'btn cbi-button',
				'click': function() {
					btnReport.disabled = true;
					ctl([ 'lost-report' ]).then(function(x) {
						ui.addNotification(null, E('p', x && x.sent ? '位置已推送' : '推送失败，网络恢复后会自动重试'), x && x.sent ? 'info' : 'warning');
						draw(x);
					});
				}
			}, '立即推送位置');
			cards.push(E('div', { 'class': 'u60-lost-card' + (on ? ' is-on' : '') }, [
				E('div', { 'class': 'u60-lost-row' }, [
					E('div', {}, [
						E('p', { 'class': 'u60-lost-sub' }, '丢失模式'),
						E('div', { 'class': 'u60-lost-big' }, on ? '丢失模式已开启' : '丢失模式未开启')
					]),
					r.push_ready ? E('span', { 'class': 'u60-lost-badge ' + (on ? 'err' : 'ok') }, on ? '定时推送位置中' : '推送通道已就绪')
						: E('span', { 'class': 'u60-lost-badge warn' }, '未设置推送通道')
				]),
				on ? E('div', { 'class': 'u60-lost-grid' }, [
					stat('开启时间', hm(s.since)), stat('已推送位置', String(s.reports || 0)), stat('最近推送', hm(s.last_report))
				]) : E('p', { 'class': 'u60-lost-sub' },
					'设备丢失后开启：小屏显示「此设备已丢失」和下方的联系方式并强制锁屏密码，按设定间隔推送基站位置；关机与切换原厂需先解锁。也可以用短信指令远程开启。'),
				r.push_ready ? '' : E('p', { 'class': 'u60-lost-sub' },
					'提醒通过「短信与工具 → 消息推送」里设置的通道发送（企业微信、Telegram、Bark、Webhook 等），请先在那里开启至少一个通道。'),
				E('div', { 'class': 'u60-lost-box' }, [
					E('b', {}, '当前基站'), ' ', E('span', { 'translate': 'no' }, cellLine(r.snapshot)),
					E('br'), E('span', { 'class': 'u60-lost-sub' }, '设备没有 GPS，位置以基站为准（城市中约几百米），可在 CellMapper / OpenCellID 按基站编号查询。')
				]),
				E('div', { 'class': 'u60-lost-btns' }, [ btnReport, btnMode ])
			]));

			// 2. note + alerts
			var iv = (r.intervals || [ 5, 10, 15, 30, 60 ]).map(function(m) {
				return E('option', { 'value': m, 'selected': m === c.interval_min ? '' : null }, String(m));
			});
			cards.push(E('div', { 'class': 'u60-lost-card' }, [
				E('h3', { 'class': 'u60-lost-title' }, '锁屏联系方式与自动提醒'),
				E('label', { 'class': 'u60-lost-field' }, [
					E('span', {}, '锁屏联系方式（最多 96 字，捡到的人不用解锁就能看到并扫码）'),
					E('input', { 'type': 'text', 'class': 'cbi-input-text', 'id': 'lost-note', 'maxlength': 96, 'translate': 'no',
						'placeholder': _u60t.tr('例如：拾到请联系 138xxxx，必有酬谢'), 'value': c.note || '' })
				]),
				E('div', { 'class': 'u60-lost-grid' }, [
					check('lost-locknote', '平时也在锁屏显示「失物招领」', c.note_on_lock),
					check('lost-sim', '换卡提醒（插入其他 SIM 卡时推送）', c.alert_sim),
					check('lost-boot', '开机提醒（每次开机推送位置）', c.alert_boot),
					check('lost-bat', '电量低于 5% 时推送最后位置', c.alert_lowbat),
					check('lost-awake', '丢失模式下保持唤醒（按时推送，更耗电）', c.keep_awake),
					E('label', { 'class': 'u60-lost-field' }, [
						E('span', {}, '丢失模式推送间隔（分钟）'),
						E('select', { 'class': 'cbi-input-select', 'id': 'lost-iv' }, iv)
					])
				])
			]));

			// 3. SMS commands
			cards.push(E('div', { 'class': 'u60-lost-card' }, [
				E('div', { 'class': 'u60-lost-row' }, [
					E('h3', { 'class': 'u60-lost-title' }, '短信远程指令'),
					check('lost-sms', '启用', c.sms_cmd)
				]),
				E('p', { 'class': 'u60-lost-sub' }, '只接受信任号码发来、且带正确密码的指令；执行后会回复短信，并删除含密码的指令短信。设备没有数据网络时也能用。'),
				E('div', { 'class': 'u60-lost-grid' }, [
					E('label', { 'class': 'u60-lost-field' }, [
						E('span', {}, '信任号码（最多 3 个，用逗号分隔）'),
						E('input', { 'type': 'text', 'class': 'cbi-input-text', 'id': 'lost-nums', 'translate': 'no',
							'placeholder': '13800001234', 'value': (c.sms_numbers || []).join(', ') })
					]),
					E('label', { 'class': 'u60-lost-field' }, [
						E('span', {}, c.has_pwd ? '指令密码（已设置，留空表示不修改）' : '指令密码（4–32 位，不含空格）'),
						E('input', { 'type': 'password', 'class': 'cbi-input-password', 'id': 'lost-pwd', 'autocomplete': 'new-password',
							'placeholder': c.has_pwd ? '••••••' : '' })
					])
				]),
				E('div', { 'class': 'u60-lost-box', 'translate': 'no' }, [
					E('span', { 'class': 'u60-lost-code' }, '#U60LOST ' + _u60t.tr('<指令密码>')), ' → ', _u60t.tr('开启丢失模式'), E('br'),
					E('span', { 'class': 'u60-lost-code' }, '#U60FOUND ' + _u60t.tr('<指令密码>')), ' → ', _u60t.tr('关闭丢失模式'), E('br'),
					E('span', { 'class': 'u60-lost-code' }, '#U60WHERE ' + _u60t.tr('<指令密码>')), ' → ', _u60t.tr('回复当前基站位置')
				])
			]));

			var btnSave = E('button', {
				'class': 'btn cbi-button cbi-button-apply',
				'click': function() {
					var q = function(id) { return document.getElementById(id); };
					var body = {
						note: q('lost-note').value,
						note_on_lock: q('lost-locknote').checked, alert_sim: q('lost-sim').checked,
						alert_boot: q('lost-boot').checked, alert_lowbat: q('lost-bat').checked,
						keep_awake: q('lost-awake').checked, interval_min: +q('lost-iv').value,
						sms_cmd: q('lost-sms').checked, sms_numbers: q('lost-nums').value
					};
					var pwd = q('lost-pwd').value;
					if (pwd) body.pwd = pwd;
					if (body.sms_cmd && !pwd && !c.has_pwd) {
						ui.addNotification(null, E('p', '请先设置指令密码'), 'warning');
						return;
					}
					btnSave.disabled = true;
					ctl([ 'lost-set', JSON.stringify(body) ]).then(function(x) {
						btnSave.disabled = false;
						if (x && x.ok === false) {
							ui.addNotification(null, E('p', x.error === 'bad_pwd' ? '密码需为 4–32 位且不含空格' : '保存失败'), 'warning');
							return;
						}
						ui.addNotification(null, E('p', '已保存'), 'info');
						draw(x);
					});
				}
			}, '保存设置');
			cards.push(E('div', { 'class': 'u60-lost-btns' }, [ btnSave ]));

			dom.content(root, cards);
			self.schedule();
		};

		this.draw = draw;
		draw(st);
		this.drawSim = simCards(simRoot);
		this.drawSim(data[1]);
		return E('div', {}, [
			E('h2', {}, '丢失提醒与 SIM 卡锁'),
			E('div', { 'class': 'cbi-map-descr' }, '锁屏显示联系方式；换卡、开机、电量耗尽时推送基站位置；丢失模式定时上报位置，可用短信远程开关。SIM 卡 PIN 码防止卡被拔走后使用，机卡绑定让陌生 SIM 卡无法上网。'),
			root,
			E('h3', { 'style': 'margin:26px 0 12px;' }, 'SIM 卡锁'),
			simRoot
		]);
	},

	// keep the status line fresh while lost mode is on (the form is redrawn only when it is not being edited)
	schedule: function() {
		var self = this;
		if (this.timer) window.clearTimeout(this.timer);
		this.timer = window.setTimeout(function() {
			var a = document.activeElement;
			if (a && a.closest && a.closest('.u60-lost') && /^(INPUT|SELECT)$/.test(a.tagName)) return self.schedule();
			ctl([ 'lost-status' ]).then(function(n) {
				var l = self.last || {};
				if (n && n.state && l.state && n.state.active === l.state.active && n.state.reports === l.state.reports) return self.schedule();
				self.draw(n);
			});
		}, 30000);
	},

	handleSaveApply: null,
	handleSave: null,
	handleReset: null
});
