    (function initLost() {
      const $ = (id) => document.getElementById(id);
      const T = (v) => (window.U60I18N ? window.U60I18N.tr(String(v)) : String(v));
      const p2 = (n) => (n < 10 ? '0' : '') + n;
      const hm = (ts) => { if (!ts) return '—'; const d = new Date(ts * 1000); return p2(d.getMonth() + 1) + '-' + p2(d.getDate()) + ' ' + p2(d.getHours()) + ':' + p2(d.getMinutes()); };
      const cell = (sn) => (!sn || !sn.cell_id) ? T('暂无（未注册网络）') :
        sn.mcc + '-' + sn.mnc + ' · TAC ' + (sn.tac || '?') + ' · CI ' + sn.cell_id + (sn.rat ? ' · ' + sn.rat + (sn.band && sn.band !== '--' ? ' ' + sn.band : '') : '');
      let last = null, timer = null, filled = false;
      const draw = (r) => {
        if (!$('lost-card') || !r || !r.config) return;
        last = r;
        const c = r.config, s = r.state || {}, on = !!s.active;
        const b = $('lost-badge');
        b.textContent = T(on ? '丢失模式中' : (r.push_ready ? '未开启' : '未设置推送通道'));
        b.className = 'badge ' + (on ? 'b-red' : (r.push_ready ? 'b-gray' : 'b-amber'));
        $('lost-warn').style.display = r.push_ready ? 'none' : '';
        $('lost-st').style.display = on ? '' : 'none';
        $('lost-since').textContent = hm(s.since);
        $('lost-reports').textContent = String(s.reports || 0);
        $('lost-cell').textContent = cell(r.snapshot);
        const mb = $('lost-mode-btn');
        mb.textContent = T(on ? '关闭丢失模式' : '开启丢失模式');
        mb.className = on ? 'btn-primary' : 'btn-danger';
        mb.disabled = false;
        if (!filled) {   // the form is filled once; later polls only refresh the status
          filled = true;
          $('lost-note').value = c.note || '';
          $('lost-locknote').checked = !!c.note_on_lock;
          $('lost-sim').checked = !!c.alert_sim;
          $('lost-boot').checked = !!c.alert_boot;
          $('lost-bat').checked = !!c.alert_lowbat;
          $('lost-awake').checked = !!c.keep_awake;
          $('lost-iv').value = String(c.interval_min || 15);
          $('lost-sms').checked = !!c.sms_cmd;
          $('lost-nums').value = (c.sms_numbers || []).join(', ');
          $('lost-sms-box').style.display = c.sms_cmd ? '' : 'none';
        }
        $('lost-pwd-lbl').textContent = T(c.has_pwd ? '指令密码（已设置，留空表示不修改）' : '指令密码（4–32 位，不含空格）');
        $('lost-pwd').placeholder = c.has_pwd ? '••••••' : '';
        clearTimeout(timer);
        timer = setTimeout(poll, 30000);
      };
      const poll = () => { if ($('lost-card')) api('lost_status').then(draw).catch(() => { timer = setTimeout(poll, 8000); }); };
      $('lost-sms').onchange = () => { $('lost-sms-box').style.display = $('lost-sms').checked ? '' : 'none'; };
      $('lost-mode-btn').onclick = async () => {
        const on = !!(last && last.state && last.state.active);
        if (!on && !confirm(T('开启丢失模式？\n\n小屏会显示「此设备已丢失」和联系方式并强制锁屏密码，隐藏锁屏通知，关机与切换原厂需先解锁；设备会定时推送基站位置。'))) return;
        $('lost-mode-btn').disabled = true;
        try { draw(await api('lost_mode', { on: !on })); } catch (e) { $('lost-mode-btn').disabled = false; }
      };
      $('lost-report-btn').onclick = async () => {
        $('lost-report-btn').disabled = true;
        try {
          const r = await api('lost_report');
          toast(r && r.sent ? '位置已推送' : '推送失败，网络恢复后会自动重试', !(r && r.sent));
          draw(r);
        } catch (e) {}
        $('lost-report-btn').disabled = false;
      };
      $('lost-save-btn').onclick = async () => {
        const body = {
          note: $('lost-note').value, note_on_lock: $('lost-locknote').checked, alert_sim: $('lost-sim').checked,
          alert_boot: $('lost-boot').checked, alert_lowbat: $('lost-bat').checked, keep_awake: $('lost-awake').checked,
          interval_min: +$('lost-iv').value, sms_cmd: $('lost-sms').checked, sms_numbers: $('lost-nums').value
        };
        const pwd = $('lost-pwd').value;
        if (pwd) body.pwd = pwd;
        if (body.sms_cmd && !pwd && !(last && last.config && last.config.has_pwd)) { toast('请先设置指令密码', true); return; }
        $('lost-save-btn').disabled = true;
        try {
          const r = await api('lost_set', body);
          if (r && r.ok === false) toast(r.error === 'bad_pwd' ? '密码需为 4–32 位且不含空格' : '保存失败', true);
          else { toast('已保存'); $('lost-pwd').value = ''; filled = false; draw(r); }
        } catch (e) {}
        $('lost-save-btn').disabled = false;
      };
      poll();
    })();
