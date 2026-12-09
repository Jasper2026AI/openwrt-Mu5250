    (function initSimlock() {
      const $ = (id) => document.getElementById(id);
      const T = (v) => (window.U60I18N ? window.U60I18N.tr(String(v)) : String(v));
      const ERR = { wrong: 'PIN 码错误', blocked: 'SIM 卡已锁死，请输入 PUK 码', perm_blocked: 'SIM 卡已永久锁定',
        no_card: '未检测到 SIM 卡', bad_input: 'PIN 码为 4–8 位数字，PUK 码为 8 位数字', screen_pin_default: '请先在小屏把锁屏密码从 0000 改成别的',
        already_enabled: 'PIN 码已开启', not_enabled: 'PIN 码未开启', not_needed: 'SIM 卡无需解锁', busy: '操作进行中，请稍候' };
      let last = null, timer = null;
      const PIN_TXT = { disabled: 'SIM 卡 PIN 未开启', 'enabled-verified': 'SIM 卡 PIN 已开启', 'enabled-not-verified': '等待输入 PIN 码',
        blocked: '已锁死（需 PUK 码）', 'permanently-blocked': '已永久锁定', unknown: '状态未知' };
      const draw = (r) => {
        if (!$('simlock-card') || !r || !r.card) return;
        last = r;
        const c = r.card, b = r.bind || {};
        const badge = $('sl-badge');
        const [bt, bc] = b.foreign ? ['陌生 SIM 卡', 'b-red'] : c.need ? ['SIM 卡已锁定', 'b-amber'] :
          (c.pin1 === 'enabled-verified' || b.on) ? ['保护已开启', 'b-green'] : ['保护未开启', 'b-gray'];
        badge.textContent = T(bt); badge.className = 'badge ' + bc;
        $('sl-card').textContent = !r.qmi_ok ? T('无法读取 SIM 卡状态') : !c.present ? T('未检测到 SIM 卡') :
          T(c.slot === 'internal' ? '内置 eSIM' : '外插 SIM 卡') + (c.tail ? ' · ' + c.tail : '') + ' · ' + T(PIN_TXT[c.pin1] || c.pin1) +
          (c.pin1 !== 'disabled' && c.pin1 !== 'unknown' ? ' · ' + T('剩余次数') + ' ' + (c.need === 2 ? c.puk_retries : c.retries) : '') +
          (c.saved ? ' · ' + T(c.saved_bad ? '保存的 PIN 码不正确' : '开机自动解锁') : '');
        const nd = $('sl-need');
        nd.style.display = (c.need === 1 || c.need === 2) ? '' : 'none';
        $('sl-need-lbl').textContent = T(c.need === 2 ? 'SIM 卡已锁死，输入 PUK 码和新 PIN 码' : '输入 SIM 卡 PIN 码');
        $('sl-need-b').style.display = c.need === 2 ? '' : 'none';
        $('sl-need-a').placeholder = c.need === 2 ? 'PUK' : 'PIN';
        $('sl-need-b').placeholder = T('新 PIN 码');
        const on = c.pin1 === 'enabled-verified';
        $('sl-toggle-btn').textContent = T(on ? '关闭 PIN 码' : '开启 PIN 码');
        $('sl-toggle-btn').disabled = !c.present || !!c.need;
        $('sl-change-btn').disabled = !on;
        $('sl-bind').checked = !!b.on;
        const fg = $('sl-foreign');
        fg.style.display = b.foreign ? '' : 'none';
        fg.textContent = b.foreign ? T('检测到陌生 SIM 卡，已断开客户端上网') + ' · ' + b.ftail : '';
        const list = $('sl-list');
        list.innerHTML = '';
        (b.trusted || []).forEach(t => {
          const row = document.createElement('div');
          row.className = 'row-between';
          row.style.cssText = 'padding:6px 0;font-size:13px;';
          const l = document.createElement('span');
          l.setAttribute('translate', 'no');
          l.textContent = (t.label ? t.label + ' · ' : '') + '…' + t.tail + (t.current ? ' ✓' : '');
          const x = document.createElement('button');
          x.className = 'icon-btn'; x.textContent = T('移除信任');
          x.onclick = async () => { if (confirm(T('移除这张信任的卡？'))) draw(await api('simlock_untrust', { iccid: t.iccid })); };
          row.appendChild(l); row.appendChild(x); list.appendChild(row);
        });
        $('sl-trust-btn').style.display = (b.on && c.present && !c.need && !c.trusted && c.slot === 'external') ? '' : 'none';
        clearTimeout(timer);
        timer = setTimeout(poll, c.need ? 8000 : 30000);
      };
      const poll = () => { if ($('simlock-card')) api('simlock_status').then(draw).catch(() => { timer = setTimeout(poll, 8000); }); };
      // PIN operations: ask before using the last try
      const pinOp = async (op, a, b) => {
        const c = (last && last.card) || {};
        const left = op === 'unblock' ? c.puk_retries : c.retries;
        let confirmLast = false;
        if (left <= 1 && c.pin1 !== 'disabled') {
          if (!confirm(T('这是最后 1 次机会，输错 SIM 卡将被锁死。确定继续？'))) return;
          confirmLast = true;
        }
        try {
          const r = await api('simlock_pin', { op, a, b, save: $('sl-save').checked, confirm: confirmLast });
          if (r && r.ok === false) toast(ERR[r.error] || '操作失败，请重试', true);
          else toast('操作成功');
          draw(r);
        } catch (e) {}
      };
      $('sl-need-btn').onclick = () => {
        const c = (last && last.card) || {};
        if (c.need === 2) pinOp('unblock', $('sl-need-a').value, $('sl-need-b').value);
        else pinOp('verify', $('sl-need-a').value);
        $('sl-need-a').value = ''; $('sl-need-b').value = '';
      };
      $('sl-toggle-btn').onclick = () => {
        const on = last && last.card && last.card.pin1 === 'enabled-verified';
        if (!$('sl-pin-a').value) { toast('请输入当前 PIN 码', true); return; }
        pinOp(on ? 'disable' : 'enable', $('sl-pin-a').value);
        $('sl-pin-a').value = '';
      };
      $('sl-change-btn').onclick = () => {
        if (!$('sl-pin-a').value || !$('sl-pin-b').value) { toast('请输入当前 PIN 码和新 PIN 码', true); return; }
        pinOp('change', $('sl-pin-a').value, $('sl-pin-b').value);
        $('sl-pin-a').value = ''; $('sl-pin-b').value = '';
      };
      $('sl-bind').onchange = async () => {
        const on = $('sl-bind').checked;
        try {
          const r = await api('simlock_bind', { on });
          if (r && r.ok === false) { toast(ERR[r.error] || '操作失败，请重试', true); $('sl-bind').checked = !on; }
          draw(r);
        } catch (e) { $('sl-bind').checked = !on; }
      };
      $('sl-trust-btn').onclick = async () => { try { draw(await api('simlock_trust')); toast('已信任此卡'); } catch (e) {} };
      poll();
    })();
