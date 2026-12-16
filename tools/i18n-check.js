#!/usr/bin/env node
// Finds Chinese UI strings that stay Chinese in English mode.
// Run after custom-u60/apply_patches.py, from the repository root:
//   node tools/i18n-check.js              check everything, exit 1 on new misses
//   node tools/i18n-check.js --str '文字'  show how strings translate (LuCI table)
// Accepted leftovers (language names, data patterns) live in tools/i18n-allow.txt.
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = process.cwd();
const OV = path.join(ROOT, 'rootfs-overlay');
const LUCI_TR = path.join(OV, 'www/luci-static/resources/u60-tr.js');
const APP_I18N = path.join(OV, 'www/u60/i18n.js');
const HZ = /[\u4e00-\u9fff]/;
// Two translated pieces joined without a space ("ConfirmEnable"): a lowercase letter right
// before an uppercase one, in a word the Chinese source did not already contain.
// Names and units that are written this way on purpose.
const CAMEL_OK = new Set(['eSIM', 'eSIMs', 'eUICC', 'QoS', 'IoT', 'WeCom', 'WeChat', 'DingTalk', 'ServerChan',
	'PushPlus', 'mA', 'mAh', 'MeasGap', 'OpenClash', 'iPhone', 'iOS', 'macOS', 'GitHub', 'IPv4', 'IPv6',
	'WiFi', 'LuCI', 'OpenWrt', 'TikTok', 'YouTube', 'PayPal', 'WhatsApp', 'LinkedIn', 'JavaScript']);
function glued(src, out) {
	return (out.match(/[A-Za-z0-9]*[a-z][A-Z][A-Za-z0-9]*/g) || [])
		.filter(w => !src.includes(w) && !CAMEL_OK.has(w));
}

function luciToEN() {
	const src = fs.readFileSync(LUCI_TR, 'utf8');
	let body = src.slice(src.indexOf('(function (root) {'));
	body = body.slice(0, body.lastIndexOf('})(window);') + 11);
	body = body.replace('function tr(v) {', 'root.__toEN = toEN; function tr(v) {');
	const window = { L: { env: { lang: 'en' } } };
	const document = { documentElement: { lang: 'en' } };
	const root = {};
	eval(body.replace(/\}\)\(window\);$/, '})(root);'));
	if (!root.__toEN) throw new Error('toEN not found in u60-tr.js');
	return root.__toEN;
}

function appToEN() {
	const src = fs.readFileSync(APP_I18N, 'utf8');
	const W = {};
	const window = W;
	const document = { documentElement: {}, querySelectorAll: () => [], addEventListener() {} };
	const localStorage = { getItem() { return 'en'; }, setItem() {} };
	const navigator = { language: 'en' };
	eval(src.replace('function tr(s) {', 'W.__toEN = toEN; function tr(s) {'));
	if (!W.__toEN) throw new Error('toEN not found in /u60/i18n.js');
	return W.__toEN;
}

function walk(dir, ext, out = []) {
	if (!fs.existsSync(dir)) return out;
	for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
		const p = path.join(dir, e.name);
		if (e.isDirectory()) walk(p, ext, out);
		else if (p.endsWith(ext)) out.push(p);
	}
	return out;
}

function candidates(text, html) {
	const out = [];
	const q = /(['"`])((?:\\.|(?!\1).)*?[一-鿿](?:\\.|(?!\1).)*?)\1/g;
	let m;
	while ((m = q.exec(text))) out.push(m[2]);
	if (html) {
		const t = />([^<>]*[一-鿿][^<>]*)</g;
		while ((m = t.exec(text))) out.push(m[1].trim());
	}
	return out
		.filter(s => !s.includes('${') && !s.includes('<'))
		.map(s => s.replace(/\\n/g, '\n'));
}

function loadAllow() {
	const f = path.join(__dirname, 'i18n-allow.txt');
	if (!fs.existsSync(f)) return new Set();
	return new Set(fs.readFileSync(f, 'utf8').split('\n')
		.filter(l => l && !l.startsWith('#')).map(l => JSON.parse(l)));
}

const args = process.argv.slice(2);
if (args[0] === '--str') {
	const t = luciToEN();
	for (const s of args.slice(1)) console.log(JSON.stringify(s), '=>', JSON.stringify(t(s)));
	process.exit(0);
}

const groups = [
	{ name: 'LuCI views', tr: luciToEN(), html: false,
	  files: walk(path.join(OV, 'www/luci-static/resources/view'), '.js') },
	{ name: 'LuCI templates', tr: null, html: true,
	  files: walk(path.join(OV, 'usr/lib/lua/luci/view'), '.htm') },
	{ name: '/u60/ app', tr: appToEN(), html: false,
	  files: ['www/u60/app.js', 'www/u60/sig-flow.js'].map(f => path.join(OV, f)).filter(f => fs.existsSync(f)) },
];
groups[1].tr = groups[0].tr;

const allow = loadAllow();
let missing = 0;
for (const g of groups) {
	const seen = new Map();
	for (const f of g.files) {
		for (const s of candidates(fs.readFileSync(f, 'utf8'), g.html)) {
			if (seen.has(s) || allow.has(s)) continue;
			const o = g.tr(s);
			if (HZ.test(o)) seen.set(s, path.relative(ROOT, f) + ': ' + o);
			else if (glued(s, o).length) seen.set(s, path.relative(ROOT, f) + ': ' + o + '   [joined: ' + glued(s, o).join(', ') + ']');
		}
	}
	console.log(`## ${g.name}: ${g.files.length} files, ${seen.size} untranslated`);
	for (const [s, o] of seen) console.log('  ' + JSON.stringify(s) + '  =>  ' + o);
	missing += seen.size;
}
if (missing) {
	console.log(`\n${missing} string(s) stay Chinese, or come out with words joined together, in English mode.`);
	console.log('Add them to custom-u60/i18n-en-extra.json, or to tools/i18n-allow.txt if they are data.');
	process.exit(1);
}
console.log('\nAll UI strings have English.');
