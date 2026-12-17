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
		.filter(w => !src.includes(w) && !CAMEL_OK.has(w.replace(/\d+$/, '')));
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

// Pull every string literal out of a JS file: '...', "..." and `...` (template literals,
// including ones nested inside ${...}). In a template literal each ${...} becomes "0", which
// is what the translator sees once the page fills it in. Comments and regex literals are skipped.
function jsLiterals(src) {
	const out = [];
	let i = 0;
	const n = src.length;
	function skipRegex(k) {           // k at '/', returns index after the regex
		let inCls = false;
		for (k++; k < n; k++) {
			const c = src[k];
			if (c === '\\') { k++; continue; }
			if (c === '[') inCls = true;
			else if (c === ']') inCls = false;
			else if (c === '/' && !inCls) { k++; while (k < n && /[a-z]/i.test(src[k])) k++; return k; }
			else if (c === '\n') return k;
		}
		return k;
	}
	function quoted(k, q) {           // k at opening quote
		let v = '';
		for (k++; k < n; k++) {
			const c = src[k];
			if (c === '\\') { v += src[k] + src[k + 1]; k++; continue; }
			if (c === q || c === '\n') break;
			v += c;
		}
		out.push(v);
		return k + 1;
	}
	function template(k) {            // k at opening backtick
		let v = '';
		for (k++; k < n; k++) {
			const c = src[k];
			if (c === '\\') { v += src[k] + src[k + 1]; k++; continue; }
			if (c === '`') break;
			if (c === '$' && src[k + 1] === '{') { v += '0'; k = code(k + 2, true) - 1; continue; }
			v += c;
		}
		out.push(v);
		return k + 1;
	}
	function code(k, inExpr) {        // scan code; inExpr: stop at the matching '}'
		let depth = 0, prev = '';
		while (k < n) {
			const c = src[k];
			if (c === '/' && src[k + 1] === '/') { while (k < n && src[k] !== '\n') k++; continue; }
			if (c === '/' && src[k + 1] === '*') { const e = src.indexOf('*/', k + 2); k = e < 0 ? n : e + 2; continue; }
			if (c === "'" || c === '"') { k = quoted(k, c); prev = 'a'; continue; }
			if (c === '`') { k = template(k); prev = 'a'; continue; }
			if (c === '/' && (prev === '' || /[(,=:[!&|?{};+\-*%<>~^]/.test(prev))) { k = skipRegex(k); prev = 'a'; continue; }
			if (c === '{') depth++;
			if (c === '}') { if (inExpr && depth === 0) return k + 1; depth--; }
			if (!/\s/.test(c)) prev = /[\w$)\]]/.test(c) ? 'a' : c;
			k++;
		}
		return k;
	}
	code(0, false);
	return out;
}

const UI_ATTRS = /\b(?:title|placeholder|aria-label|alt|data-tip)\s*=\s*(["'])(.*?)\1/g;

// What the page shows from one literal: the whole string, or for HTML the text between tags
// plus title / placeholder / aria-label / alt values.
function uiTexts(lit) {
	if (!/[\u4e00-\u9fff]/.test(lit)) return [];
	lit = lit.replace(/\\n/g, '\n').replace(/\\(["'`\\])/g, '$1');
	if (!/<[a-zA-Z\/!]/.test(lit)) return [lit];
	const out = [];
	let m;
	while ((m = UI_ATTRS.exec(lit))) out.push(m[2]);
	for (const seg of lit.replace(/<[^>]*>/g, '\u0001').split('\u0001')) {
		const t = seg.replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>');
		if (/[\u4e00-\u9fff]/.test(t)) out.push(t.trim());
	}
	return out;
}

function candidates(text, html) {
	if (html) {
		// LuCI .htm templates: markup outside <script> plus the literals inside it
		const out = [];
		const scripts = [];
		const markup = text.replace(/<script\b[^>]*>([\s\S]*?)<\/script>/gi, (all, js) => { scripts.push(js); return ' '; })
		                   .replace(/<%[\s\S]*?%>/g, '0');
		out.push(...uiTexts(markup));
		for (const js of scripts) for (const lit of jsLiterals(js)) out.push(...uiTexts(lit));
		return out.filter(Boolean);
	}
	const out = [];
	for (const lit of jsLiterals(text)) out.push(...uiTexts(lit));
	return out.filter(Boolean);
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

// Messages the device scripts send back to LuCI and /u60/ (errors, progress, status). Shown
// through either translator, so both must handle them. Push notification text, SMS keyword
// matching and carrier names are data and go in i18n-allow.txt.
{
	const luci = groups[0].tr, app = groups[2].tr;
	groups.push({ name: 'Device messages', html: false, raw: true,
		tr: v => { const a = luci(v); return /[\u4e00-\u9fff]/.test(a) ? a : app(v); },
		files: ['www/cgi-bin/u60-api', 'usr/bin/u60-ctl', 'usr/sbin/u60-ipa-accel', 'usr/sbin/u60-kmod-ctl',
		        'usr/sbin/u60-wifi-mgr', 'usr/libexec/rpcd/u60.euicc', 'usr/libexec/u60-nbr-sweep.sh',
		        'usr/libexec/luci-speedtest/runner'].map(f => path.join(OV, f)).filter(f => fs.existsSync(f)) });
}

const allow = loadAllow();
let missing = 0;
for (const g of groups) {
	const seen = new Map();
	for (const f of g.files) {
		const body = fs.readFileSync(f, 'utf8');
		const found = g.raw
			? (body.match(/(['"])((?:\\.|(?!\1)[^\n])*?[\u4e00-\u9fff](?:\\.|(?!\1)[^\n])*?)\1/g) || [])
				.map(q => q.slice(1, -1).replace(/\{[^{}]*\}|\$\{[^{}]*\}/g, '0'))
			: candidates(body, g.html);
		for (const s of found) {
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
