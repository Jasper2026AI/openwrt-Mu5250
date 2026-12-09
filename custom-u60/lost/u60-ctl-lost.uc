} else if (cmd == 'lost-status' || cmd == 'lost-set' || cmd == 'lost-mode' || cmd == 'lost-report') {
	// Lost-device alerts (/usr/sbin/u60-lost): web UIs and the screen go through here.
	let sub = { 'lost-status': 'status', 'lost-set': 'set', 'lost-mode': 'mode', 'lost-report': 'report' }[cmd];
	let args = [ sub ];
	if (cmd == 'lost-set') push(args, ARGV[1] || '{}');
	if (cmd == 'lost-mode') push(args, ARGV[1] == 'on' ? 'on' : 'off', match(ARGV[2] || '', /^(web|lcd|sms)$/) ? ARGV[2] : 'web');
	let out = sh('/usr/sbin/u60-lost ' + join(' ', map(args, sq)));
	print((out != '' ? out : '{"ok":false,"error":"unavailable"}') + '\n');
} else if (cmd == 'wifi-chan-probe') {
