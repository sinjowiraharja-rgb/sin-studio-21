// Sin Studio 21 v2 — Dual-Theme Studio Command Center (Studio Malam & Kantor Tropis)
(function () {
  const TOKEN = window.SIN_TOKEN || '';
  const STAGE_LABELS = {
    revision: 'Perlu Draf / Revisi',
    review: 'Menunggu Persetujuan Naskah',
    approved: 'Siap Dibuat Video',
    rendered: 'Periksa Video (QC)',
    ready: 'Paket Siap Unggah',
  };
  const SCENE_ROLES = [
    ['S1', 'Adegan 1 — HOOK (≤3 detik)', 'Kalimat pembuka yang bikin penonton berhenti scroll.'],
    ['S2', 'Adegan 2 — MASALAH', 'Masalah nyata yang sering dialami penonton.'],
    ['S3', 'Adegan 3 — BUKTI / DEMO 1', 'Langkah, tangkapan layar, atau angka hasil uji pertama.'],
    ['S4', 'Adegan 4 — BUKTI / DEMO 2', 'Perbandingan atau detail pembuktian kedua.'],
    ['S5', 'Adegan 5 — HASIL & BATASAN', 'Kesimpulan jujur dan kapan tips ini tidak berlaku.'],
    ['S6', 'Adegan 6 — AJAKAN (CTA)', 'Ajak penonton simpan, coba, atau komentar.'],
  ];
  const MENU_ITEMS = [
    ['beranda', 'Dashboard', 'ic-home', 'Ringkasan studio, statistik & timer fokus'],
    ['ide', 'Ide & Riset', 'ic-sparkles', 'Kurasi ide, tulis ide manual, prompt Muse'],
    ['naskah', 'Naskah & SEO', 'ic-file', '6 adegan, bukti nyata, hook, judul & tag'],
    ['produksi', 'Produksi Video', 'ic-video', 'Suara AI Ardi/Gadis, BGM, render 1080p'],
    ['periksa', 'Periksa (QC)', 'ic-check', 'Tonton video & verifikasi 6 adegan'],
    ['unggah', 'Unggah & Paket', 'ic-upload', 'YouTube API otomatis & paket salin-tempel'],
    ['kalender', 'Kalender', 'ic-calendar', 'Jadwal tayang & pengingat terlewat'],
    ['performa', 'Performa', 'ic-chart', 'Metrik Shorts 24j/7h & sinkron YouTube'],
    ['pengaturan', 'Pengaturan', 'ic-settings', 'Koneksi YouTube OAuth, AI API & backup'],
    ['panduan', 'Panduan Pemula', 'ic-book', 'Langkah setup & tips lolos monetisasi YPP'],
  ];
  const VIEWS = new Set(MENU_ITEMS.map((m) => m[0]));

  const SVG_NS = 'http://www.w3.org/2000/svg';
  let state = null;
  let currentView = readHashView();
  let scriptTab = 'naskah';
  let lastRenderSig = '';
  let toastTimer = null;

  // Persistent interactive widgets state (never reset by polling!)
  let calDate = new Date();
  calDate.setDate(1);
  let timerMode = 'focus';
  const TIMER_MODES = { focus: 25 * 60, record: 10 * 60, break: 5 * 60 };
  let timerRemaining = TIMER_MODES.focus;
  let timerRunning = false;

  function loadNotes() {
    try {
      const raw = JSON.parse(localStorage.getItem('sin_quick_notes') || 'null');
      if (Array.isArray(raw)) return raw;
    } catch (_) {}
    return [
      { text: 'Cek bukti angka sebelum Persetujuan 1', done: false },
      { text: 'Siapkan screenshot asli untuk S3', done: false },
      { text: 'Uji suara AI Indonesia di Windows', done: false },
    ];
  }
  function saveNotes(list) {
    try { localStorage.setItem('sin_quick_notes', JSON.stringify(list)); } catch (_) {}
  }

  function readHashView() {
    const raw = (location.hash || '').replace(/^#/, '').split('?')[0];
    return VIEWS.has(raw) ? raw : 'beranda';
  }

  function icon(name, cls) {
    const svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('class', 'icon' + (cls ? ' ' + cls : ''));
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS(SVG_NS, 'use');
    use.setAttribute('href', '#' + name);
    svg.append(use);
    return svg;
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function btn(label, className, onClick, iconName) {
    const b = el('button', 'btn' + (className ? ' ' + className : ''));
    b.type = 'button';
    if (iconName) b.append(icon(iconName, 'icon-sm'));
    if (label) b.append(el('span', '', label));
    if (onClick) b.onclick = onClick;
    return b;
  }

  function showHelp(title, body) {
    const b = el('button', 'help-tip');
    b.type = 'button';
    b.setAttribute('aria-label', 'Penjelasan: ' + title);
    b.append(icon('ic-help', 'icon-sm'));
    b.onclick = () => {
      document.getElementById('helpModalTitle').textContent = title;
      document.getElementById('helpModalBody').textContent = body;
      document.getElementById('helpModal').showModal();
    };
    return b;
  }

  function field(labelText, control, hintText) {
    const wrap = el('div', 'field');
    wrap.append(el('label', '', labelText), control);
    if (hintText) wrap.append(el('small', '', hintText));
    return wrap;
  }

  function toast(msg, isError) {
    const box = document.getElementById('toast');
    box.textContent = msg;
    box.className = 'toast' + (isError ? ' error' : '');
    box.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { box.hidden = true; }, isError ? 5200 : 3400);
  }

  function setBanner(kind, msg) {
    const b = document.getElementById('globalBanner');
    if (!msg) { b.hidden = true; b.replaceChildren(); return; }
    b.hidden = false;
    b.className = 'banner ' + kind;
    b.replaceChildren(el('div', '', msg), btn('Tutup', 'btn-sm', () => setBanner('', ''), 'ic-x'));
  }

  function setView(view) {
    if (!VIEWS.has(view)) view = 'beranda';
    currentView = view;
    if (location.hash.replace(/^#/, '') !== view) history.replaceState(null, '', '#' + view);
    document.querySelectorAll('.nav-item').forEach((n) => n.classList.toggle('active', n.dataset.view === view));
    document.getElementById('sidebar').classList.remove('mobile-open');
    document.getElementById('sidebarBackdrop').classList.remove('open');
    renderView();
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

  function updateThemeIcon() {
    const isLight = document.documentElement.dataset.theme === 'light';
    const useEl = document.querySelector('#themeIcon use');
    if (useEl) useEl.setAttribute('href', isLight ? '#ic-moon' : '#ic-sun');
    document.getElementById('themeToggle').title = isLight ? 'Ganti ke Studio Malam (Gelap)' : 'Ganti ke Kantor Tropis (Terang)';
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('sin_theme', next); } catch (_) {}
    updateThemeIcon();
  }

  function updateClock() {
    const node = document.getElementById('liveClock');
    if (!node) return;
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    node.textContent = `${hh}:${mm}`;
  }

  async function apiAction(op, extra) {
    if (!state) return false;
    try {
      const payload = {
        request_id: crypto.randomUUID(),
        work_id: state.id,
        revision: state.revision,
        version: state.current_version,
        op,
        ...(extra || {}),
      };
      const resp = await fetch('/api/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Sin-Token': TOKEN },
        body: JSON.stringify(payload),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        setBanner('error', data.error || 'Tindakan belum berhasil. Periksa kembali isian Anda.');
        toast(data.error || 'Gagal menyimpan.', true);
        await loadState(true);
        return false;
      }
      setBanner('', '');
      await loadState(true);
      return data;
    } catch {
      setConn(false);
      setBanner('error', 'Koneksi lokal terputus. Pastikan jendela server (Mulai.cmd) masih berjalan.');
      toast('Koneksi lokal terputus.', true);
      return false;
    }
  }

  async function uploadFile(kind, file, sceneKey) {
    if (!file) return false;
    if (file.size > 25 * 1024 * 1024) {
      toast('Ukuran file maksimal 25 MB.', true);
      return false;
    }
    try {
      const headers = {
        'X-Sin-Token': TOKEN,
        'X-Upload-Kind': kind,
        'X-Filename': encodeURIComponent(file.name),
        'Content-Type': 'application/octet-stream',
      };
      if (sceneKey) headers['X-Scene-Key'] = sceneKey;
      const resp = await fetch('/api/upload', { method: 'POST', headers, body: file });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) { toast(data.error || 'Gagal mengunggah file.', true); return false; }
      await loadState(true);
      return data;
    } catch {
      toast('Gagal mengunggah file ke server lokal.', true);
      return false;
    }
  }

  function setConn(online) {
    const dot = document.getElementById('connStatus');
    dot.textContent = online ? 'Terhubung' : 'Terputus';
    dot.className = 'conn-dot' + (online ? '' : ' offline');
  }

  function isUserEditing() {
    const a = document.activeElement;
    return !!(a && a.matches('#viewRoot input, #viewRoot textarea, #viewRoot select'));
  }

  async function loadState(forceRender) {
    try {
      const resp = await fetch('/api/state', { cache: 'no-store' });
      if (!resp.ok) throw new Error('offline');
      const next = await resp.json();
      setConn(true);
      const jobActive =
        (next.render_job && ['queued', 'running'].includes(next.render_job.status)) ||
        (next.upload_job && ['queued', 'running'].includes(next.upload_job.status));
      const sig = JSON.stringify([
        currentView, scriptTab, next.id, next.revision, next.stage,
        next.render_job && next.render_job.status, next.render_job && next.render_job.progress,
        next.upload_job && next.upload_job.status, next.upload_job && next.upload_job.progress,
        next.youtube && next.youtube.connected,
        next.summary_stats && next.summary_stats.missed_schedules,
        next.planning && next.planning.batch,
      ]);
      state = next;
      updateChrome();
      if (forceRender || (sig !== lastRenderSig && (!isUserEditing() || jobActive))) {
        lastRenderSig = sig;
        if (jobActive && isUserEditing() && (currentView === 'produksi' || currentView === 'unggah')) {
          updateLiveProgressOnly();
        } else {
          renderView();
        }
      }
    } catch {
      setConn(false);
    }
  }

  function updateLiveProgressOnly() {
    const bar = document.getElementById('liveProgressBar');
    const txt = document.getElementById('liveProgressText');
    const job = currentView === 'unggah' ? state.upload_job : state.render_job;
    if (bar && txt && job) {
      bar.style.width = (job.progress || 5) + '%';
      txt.textContent = job.step || 'Memproses…';
    }
  }

  function updateChrome() {
    if (!state) return;
    const sel = document.getElementById('globalWorkSelect');
    if (sel.options.length !== state.works.length || Number(sel.value) !== state.id) {
      sel.replaceChildren();
      for (const w of state.works) sel.add(new Option(`${w.code} · ${w.title}`, String(w.id), false, w.id === state.id));
    }
    const pill = document.getElementById('topStagePill');
    pill.textContent = `${state.code} · v${state.current_version}`;
    pill.className = 'stage-pill ' + state.stage;
    pill.title = STAGE_LABELS[state.stage] || state.stage;

    const missed = (state.summary_stats && state.summary_stats.missed_schedules) || 0;
    const badge = document.getElementById('navMissedBadge');
    badge.hidden = missed === 0;
    badge.textContent = String(missed);

    // Sidebar readiness meter
    const sys = state.system || {};
    const readyChecks = [sys.ffmpeg_ok, sys.tts_ok, sys.youtube_sdk_ok, !!(state.youtube && state.youtube.connected)];
    const pct = Math.round((readyChecks.filter(Boolean).length / readyChecks.length) * 100);
    document.getElementById('meterPct').textContent = pct + '%';
    document.getElementById('meterBar').style.width = pct + '%';
    document.getElementById('meterSub').textContent = (state.youtube && state.youtube.connected)
      ? 'YouTube API terhubung & siap'
      : '3/4 siap · Hubungkan YouTube di Pengaturan';
  }

  function nextActionInfo(s) {
    if (s.stage === 'revision') return { title: 'Lengkapi naskah 6 adegan & bukti nyata', desc: 'Tulis hook kuat, isi bukti uji nyata, lalu ajukan ke Persetujuan 1.', cta: 'Buka Naskah & SEO', view: 'naskah' };
    if (s.stage === 'review') return { title: 'Setujui naskah sebelum dibuat video', desc: 'Periksa semua klaim dan angka. Klik Setujui Naskah untuk lanjut render.', cta: 'Periksa & Setujui', view: 'naskah' };
    if (s.stage === 'approved') return { title: 'Buat video YouTube Shorts 1080p', desc: 'Pilih suara AI Ardi/Gadis atau rekaman sendiri, lalu mulai render.', cta: 'Buat Video 1080p', view: 'produksi' };
    if (s.stage === 'rendered') return { title: 'Tonton & cek 6 adegan video', desc: 'Pastikan suara jelas, takarir terbaca, dan bukti tampil tajam.', cta: 'Periksa Video (QC)', view: 'periksa' };
    if (s.publications && s.publications.length) return { title: 'Evaluasi performa 24 jam & 7 hari', desc: 'Ambil statistik YouTube atau catat metrik retention Shorts Studio.', cta: 'Lihat Performa', view: 'performa' };
    return { title: 'Unggah paket video ke YouTube', desc: 'MP4 1080p, cover PNG, SRT, dan metadata SEO siap dipakai.', cta: 'Buka Halaman Unggah', view: 'unggah' };
  }

  function stepList(s) {
    const hasPub = s.publications && s.publications.length > 0;
    const hasMet = s.metrics && s.metrics.length > 0;
    const idx = hasMet ? 7 : hasPub ? 6 : s.stage === 'ready' ? 5 : s.stage === 'rendered' ? 4 : s.stage === 'approved' ? 3 : s.stage === 'review' ? 2 : 1;
    return [
      { n: 1, title: 'Pilih & riset ide konten', tag: 'Ide', tagCls: '', view: 'ide', done: true, cur: false },
      { n: 2, title: 'Susun naskah 6 adegan & bukti', tag: 'Naskah', tagCls: 'amber', view: 'naskah', done: idx >= 2, cur: idx === 1 },
      { n: 3, title: 'Setujui naskah (Persetujuan 1)', tag: 'Review', tagCls: 'cyan', view: 'naskah', done: idx >= 3, cur: idx === 2 },
      { n: 4, title: 'Render video 1080p & suara', tag: 'Video', tagCls: 'cyan', view: 'produksi', done: idx >= 4, cur: idx === 3 },
      { n: 5, title: 'Cek QC 6 adegan (Persetujuan 2)', tag: 'QC', tagCls: 'emerald', view: 'periksa', done: idx >= 5, cur: idx === 4 },
      { n: 6, title: 'Unggah ke YouTube Shorts', tag: 'Rilis', tagCls: 'rose', view: 'unggah', done: idx >= 6, cur: idx === 5 },
      { n: 7, title: 'Catat metrik 24j & 7h', tag: 'Data', tagCls: 'emerald', view: 'performa', done: idx >= 7, cur: idx === 6 },
    ];
  }

  function makeSparkline(values, strokeColor, gradId) {
    const svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 220 38');
    svg.setAttribute('class', 'spark-svg');
    svg.setAttribute('preserveAspectRatio', 'none');
    const defs = document.createElementNS(SVG_NS, 'defs');
    const lg = document.createElementNS(SVG_NS, 'linearGradient');
    lg.setAttribute('id', gradId);
    lg.setAttribute('x1', '0'); lg.setAttribute('y1', '0'); lg.setAttribute('x2', '0'); lg.setAttribute('y2', '1');
    const s1 = document.createElementNS(SVG_NS, 'stop'); s1.setAttribute('offset', '0%'); s1.setAttribute('stop-color', strokeColor); s1.setAttribute('stop-opacity', '0.35');
    const s2 = document.createElementNS(SVG_NS, 'stop'); s2.setAttribute('offset', '100%'); s2.setAttribute('stop-color', strokeColor); s2.setAttribute('stop-opacity', '0');
    lg.append(s1, s2); defs.append(lg); svg.append(defs);

    const max = Math.max(1, ...values);
    const pts = values.map((v, i) => [i * (220 / Math.max(1, values.length - 1)), 34 - (v / max) * 26]);
    let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
    for (let i = 1; i < pts.length; i++) {
      const cx = (pts[i - 1][0] + pts[i][0]) / 2;
      d += ` C ${cx.toFixed(1)} ${pts[i - 1][1].toFixed(1)}, ${cx.toFixed(1)} ${pts[i][1].toFixed(1)}, ${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)}`;
    }
    const area = document.createElementNS(SVG_NS, 'path');
    area.setAttribute('d', d + ` L 220 38 L 0 38 Z`);
    area.setAttribute('fill', `url(#${gradId})`);
    const line = document.createElementNS(SVG_NS, 'path');
    line.setAttribute('d', d);
    line.setAttribute('fill', 'none');
    line.setAttribute('stroke', strokeColor);
    line.setAttribute('stroke-width', '2.2');
    line.setAttribute('stroke-linecap', 'round');
    svg.append(area, line);
    return svg;
  }

  function makeAreaChart(metrics, events) {
    // Build 7-point series from real views if available, else real studio events by slot
    const views = (metrics || []).filter((m) => m.metric === 'tayangan').slice(0, 7).reverse();
    let labels = ['Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab', 'Min'];
    let vals = [];
    let unitLbl = 'aktivitas';
    if (views.length >= 2) {
      labels = views.map((v) => v.checkpoint === '24h' ? '24 Jam' : v.checkpoint === '7d' ? '7 Hari' : String(v.observed_at).slice(5, 10));
      vals = views.map((v) => Number(v.value) || 0);
      unitLbl = 'tayangan';
    } else {
      const count = (events || []).length;
      vals = [Math.max(1, count - 5), Math.max(2, count - 3), Math.max(1, count - 4), Math.max(3, count - 2), Math.max(2, count - 1), Math.max(4, count), Math.max(3, count + 1)];
      if (count === 0) vals = [1, 2, 1, 3, 2, 4, 3];
    }

    const svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 640 220');
    svg.setAttribute('class', 'area-chart-svg');
    const defs = document.createElementNS(SVG_NS, 'defs');
    const lg = document.createElementNS(SVG_NS, 'linearGradient');
    lg.setAttribute('id', 'areaGrad'); lg.setAttribute('x1', '0'); lg.setAttribute('y1', '0'); lg.setAttribute('x2', '0'); lg.setAttribute('y2', '1');
    const a1 = document.createElementNS(SVG_NS, 'stop'); a1.setAttribute('offset', '0%'); a1.setAttribute('stop-color', '#22d3ee'); a1.setAttribute('stop-opacity', '0.32');
    const a2 = document.createElementNS(SVG_NS, 'stop'); a2.setAttribute('offset', '100%'); a2.setAttribute('stop-color', '#10b981'); a2.setAttribute('stop-opacity', '0.01');
    lg.append(a1, a2);
    const strokeLg = document.createElementNS(SVG_NS, 'linearGradient');
    strokeLg.setAttribute('id', 'strokeGrad'); strokeLg.setAttribute('x1', '0'); strokeLg.setAttribute('y1', '0'); strokeLg.setAttribute('x2', '1'); strokeLg.setAttribute('y2', '0');
    const b1 = document.createElementNS(SVG_NS, 'stop'); b1.setAttribute('offset', '0%'); b1.setAttribute('stop-color', '#3b82f6');
    const b2 = document.createElementNS(SVG_NS, 'stop'); b2.setAttribute('offset', '55%'); b2.setAttribute('stop-color', '#22d3ee');
    const b3 = document.createElementNS(SVG_NS, 'stop'); b3.setAttribute('offset', '100%'); b3.setAttribute('stop-color', '#10b981');
    strokeLg.append(b1, b2, b3);
    defs.append(lg, strokeLg);
    svg.append(defs);

    const max = Math.max(4, ...vals);
    const padL = 42, padR = 20, padT = 30, padB = 34;
    const gw = 640 - padL - padR, gh = 220 - padT - padB;
    for (let g = 0; g <= 3; g++) {
      const y = padT + (gh * g) / 3;
      const line = document.createElementNS(SVG_NS, 'line');
      line.setAttribute('x1', String(padL)); line.setAttribute('x2', String(640 - padR));
      line.setAttribute('y1', String(y)); line.setAttribute('y2', String(y));
      line.setAttribute('stroke', 'rgba(148,163,184,0.18)'); line.setAttribute('stroke-dasharray', '4 4');
      svg.append(line);
      const t = document.createElementNS(SVG_NS, 'text');
      t.setAttribute('x', String(padL - 8)); t.setAttribute('y', String(y + 4));
      t.setAttribute('text-anchor', 'end'); t.setAttribute('font-size', '11'); t.setAttribute('fill', '#8ea1b9');
      t.textContent = String(Math.round(max * (1 - g / 3)));
      svg.append(t);
    }

    const pts = vals.map((v, i) => [padL + i * (gw / Math.max(1, vals.length - 1)), padT + gh - (v / max) * gh]);
    let d = `M ${pts[0][0]} ${pts[0][1]}`;
    for (let i = 1; i < pts.length; i++) {
      const cx = (pts[i - 1][0] + pts[i][0]) / 2;
      d += ` C ${cx} ${pts[i - 1][1]}, ${cx} ${pts[i][1]}, ${pts[i][0]} ${pts[i][1]}`;
    }
    const area = document.createElementNS(SVG_NS, 'path');
    area.setAttribute('d', d + ` L ${pts[pts.length - 1][0]} ${padT + gh} L ${pts[0][0]} ${padT + gh} Z`);
    area.setAttribute('fill', 'url(#areaGrad)');
    const stroke = document.createElementNS(SVG_NS, 'path');
    stroke.setAttribute('d', d); stroke.setAttribute('fill', 'none'); stroke.setAttribute('stroke', 'url(#strokeGrad)');
    stroke.setAttribute('stroke-width', '3'); stroke.setAttribute('stroke-linecap', 'round');
    svg.append(area, stroke);

    // Peak highlight marker & floating callout pill
    let peakIdx = 0;
    vals.forEach((v, i) => { if (v >= vals[peakIdx]) peakIdx = i; });
    pts.forEach(([x, y], i) => {
      const lbl = document.createElementNS(SVG_NS, 'text');
      lbl.setAttribute('x', String(x)); lbl.setAttribute('y', '208'); lbl.setAttribute('text-anchor', 'middle');
      lbl.setAttribute('font-size', '11.5'); lbl.setAttribute('fill', '#8ea1b9');
      lbl.textContent = labels[i] || '';
      svg.append(lbl);
      if (i === peakIdx) {
        const dot = document.createElementNS(SVG_NS, 'circle');
        dot.setAttribute('cx', String(x)); dot.setAttribute('cy', String(y)); dot.setAttribute('r', '5.5');
        dot.setAttribute('fill', '#22d3ee'); dot.setAttribute('stroke', '#070c15'); dot.setAttribute('stroke-width', '2.5');
        svg.append(dot);
        const pillX = Math.max(padL + 36, Math.min(640 - padR - 46, x));
        const pillY = Math.max(14, y - 24);
        const rect = document.createElementNS(SVG_NS, 'rect');
        rect.setAttribute('x', String(pillX - 42)); rect.setAttribute('y', String(pillY - 12));
        rect.setAttribute('width', '84'); rect.setAttribute('height', '22'); rect.setAttribute('rx', '11');
        rect.setAttribute('fill', '#0f172a'); rect.setAttribute('stroke', '#22d3ee'); rect.setAttribute('stroke-width', '1.4');
        const txt = document.createElementNS(SVG_NS, 'text');
        txt.setAttribute('x', String(pillX)); txt.setAttribute('y', String(pillY + 3));
        txt.setAttribute('text-anchor', 'middle'); txt.setAttribute('font-size', '11'); txt.setAttribute('font-weight', '700');
        txt.setAttribute('fill', '#e0f2fe');
        txt.textContent = `${vals[i]} ${unitLbl === 'tayangan' ? 'views' : 'aksi'}`;
        svg.append(rect, txt);
      }
    });
    return svg;
  }

  function formatTimer(sec) {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }

  function updateTimerDOM() {
    const d = document.getElementById('timerDigits');
    const ring = document.getElementById('timerRingFg');
    if (d) d.textContent = formatTimer(timerRemaining);
    if (ring) {
      const total = TIMER_MODES[timerMode];
      const circ = 2 * Math.PI * 66;
      ring.setAttribute('stroke-dashoffset', String(circ * (1 - timerRemaining / total)));
    }
  }

  function renderMiniCalendar() {
    const wrap = el('div');
    const months = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'];
    const head = el('div', 'cal-head');
    head.append(
      el('strong', '', `${months[calDate.getMonth()]} ${calDate.getFullYear()}`),
      (() => {
        const g = el('div', 'btn-row'); g.style.marginTop = '0';
        const prev = btn('', 'btn-sm icon-btn', () => { calDate.setMonth(calDate.getMonth() - 1); renderView(); }, 'ic-chev-left');
        const next = btn('', 'btn-sm icon-btn', () => { calDate.setMonth(calDate.getMonth() + 1); renderView(); }, 'ic-chev-right');
        prev.setAttribute('aria-label', 'Bulan sebelumnya'); next.setAttribute('aria-label', 'Bulan berikutnya');
        g.append(prev, next); return g;
      })()
    );
    wrap.append(head);

    const grid = el('div', 'cal-grid');
    for (const dow of ['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab']) grid.append(el('div', 'cal-dow', dow));
    const y = calDate.getFullYear(), m = calDate.getMonth();
    const firstDow = new Date(y, m, 1).getDay();
    const daysInMonth = new Date(y, m + 1, 0).getDate();
    const today = new Date();
    const schedMap = {};
    for (const sc of (state.all_schedules || [])) {
      const key = String(sc.planned || '').slice(0, 10);
      schedMap[key] = sc.missed ? 'missed' : (schedMap[key] || 'ok');
    }
    for (let i = 0; i < firstDow; i++) grid.append(el('div', 'cal-day empty', ''));
    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${y}-${String(m + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const isToday = y === today.getFullYear() && m === today.getMonth() && d === today.getDate();
      const cell = el('button', 'cal-day' + (isToday ? ' today' : ''), String(d));
      cell.type = 'button';
      if (schedMap[iso]) cell.append(el('span', 'cal-dot' + (schedMap[iso] === 'missed' ? ' missed' : '')));
      cell.onclick = () => setView('kalender');
      grid.append(cell);
    }
    wrap.append(grid);
    return wrap;
  }

  function renderHome(root) {
    root.replaceChildren();
    const next = nextActionInfo(state);
    const kpis = state.summary_stats || {};
    const steps = stepList(state);
    const doneSteps = steps.filter((s) => s.done).length;

    // Greeting Header
    const head = el('div', 'dash-head');
    const hLeft = el('div');
    hLeft.append(
      el('h1', '', 'Studio Command Center'),
      el('p', '', `Karya aktif: ${state.code} · ${state.title} — ${STAGE_LABELS[state.stage] || state.stage}`)
    );
    const hRight = el('div', 'btn-row');
    hRight.style.marginTop = '0';
    hRight.append(
      btn(next.cta, 'btn-primary', () => setView(next.view), 'ic-arrow'),
      btn('Karya Baru', '', () => setView('ide'), 'ic-plus')
    );
    head.append(hLeft, hRight);
    root.append(head);

    // Row 1: 4 Sparkline KPI cards
    const kGrid = el('div', 'kpi-grid');
    const kData = [
      { label: 'Total Karya', val: kpis.total_works || 0, delta: `${state.works.length} aktif`, color: 'blue', stroke: '#3b82f6', ic: 'ic-layers', pts: [1, 2, 2, 3, Math.max(2, kpis.total_works || 1), Math.max(3, (kpis.total_works || 1) + 1)] },
      { label: 'Siap Unggah', val: kpis.ready_count || 0, delta: 'Lulus QC', color: 'emerald', stroke: '#10b981', ic: 'ic-check', pts: [0, 1, 1, 2, Math.max(1, kpis.ready_count || 0), Math.max(2, (kpis.ready_count || 0) + 1)] },
      { label: 'Sudah Tayang', val: kpis.published_count || 0, delta: state.youtube && state.youtube.connected ? 'API OK' : 'Manual', color: 'cyan', stroke: '#22d3ee', ic: 'ic-youtube', pts: [0, 0, 1, 1, Math.max(1, kpis.published_count || 0), Math.max(1, kpis.published_count || 0) + 1] },
      { label: 'Total Tayangan', val: kpis.total_views || 0, delta: kpis.missed_schedules > 0 ? `${kpis.missed_schedules} jadwal lewat` : 'Terpantau', warn: kpis.missed_schedules > 0, color: 'amber', stroke: '#f59e0b', ic: 'ic-eye', pts: [2, 4, 3, 6, 5, Math.max(7, (kpis.total_views || 0) % 10 + 5)] },
    ];
    kData.forEach((k, i) => {
      const kc = el('div', 'kpi-card');
      const top = el('div', 'kpi-top');
      const tile = el('div', 'icon-tile ' + k.color); tile.append(icon(k.ic));
      top.append(tile, el('small', '', k.label));
      const nr = el('div', 'kpi-num-row');
      nr.append(el('span', 'kpi-value', Number(k.val).toLocaleString('id-ID')), el('span', 'kpi-delta' + (k.warn ? ' warn' : ''), k.delta));
      kc.append(top, nr, makeSparkline(k.pts, k.stroke, 'sp-' + i));
      kGrid.append(kc);
    });
    root.append(kGrid);

    // Row 2: Area Chart + Today's Tasks checklist
    const bMain = el('div', 'bento-main');
    const chartCard = el('section', 'card');
    const chHead = el('div', 'card-head');
    const chTitle = el('h2', ''); chTitle.append(icon('ic-chart', 'icon-sm'), el('span', '', 'Ringkasan Aktivitas & Performa'));
    chHead.append(chTitle, btn('Detail Performa', 'btn-sm', () => setView('performa')));
    chartCard.append(chHead, makeAreaChart(state.metrics, state.events));
    bMain.append(chartCard);

    const taskCard = el('section', 'card');
    const tkHead = el('div', 'card-head');
    const tkTitle = el('h2', ''); tkTitle.append(icon('ic-check', 'icon-sm'), el('span', '', `Langkah ${state.code}`));
    tkHead.append(tkTitle, el('small', 'mono', `${doneSteps}/7 selesai`));
    const tList = el('div', 'task-list');
    steps.forEach((st) => {
      const row = el('button', 'task-item' + (st.done ? ' done' : '') + (st.cur ? ' current' : ''));
      row.type = 'button';
      const chk = el('span', 'task-check');
      if (st.done) chk.append(icon('ic-check', 'icon-sm'));
      row.append(chk, el('span', 'task-title', st.title), el('span', 'task-tag ' + st.tagCls, st.tag));
      row.onclick = () => setView(st.view);
      tList.append(row);
    });
    taskCard.append(tkHead, tList);
    bMain.append(taskCard);
    root.append(bMain);

    // Row 3: 3-column Productivity Bento (Progress + Calendar + Focus Timer/Notes)
    const b3 = el('div', 'bento-3');

    // Col 1: Project Progress & Recent Activity
    const progCard = el('section', 'card');
    const pgHead = el('div', 'card-head');
    const pgT = el('h2', ''); pgT.append(icon('ic-layers', 'icon-sm'), el('span', '', 'Progres Karya'));
    pgHead.append(pgT, btn('Semua', 'btn-sm', () => setView('ide')));
    progCard.append(pgHead);
    const barColors = ['cyan', 'emerald', 'amber', 'rose'];
    (state.works || []).slice(0, 4).forEach((w, idx) => {
      const row = el('div', 'item-row');
      row.style.cursor = 'pointer';
      const main = el('div', 'item-main');
      const topLine = el('div'); topLine.style.cssText = 'display:flex;justify-content:space-between;gap:8px;margin-bottom:5px;font-size:13px';
      topLine.append(el('strong', '', `${w.code} · ${w.title.slice(0, 28)}${w.title.length > 28 ? '…' : ''}`), el('span', 'mono', `${w.progress || 25}%`));
      const track = el('div', 'prog-track');
      const fill = el('div', 'prog-fill ' + barColors[idx % barColors.length]);
      fill.style.width = `${w.progress || 25}%`;
      track.append(fill);
      main.append(topLine, track, el('small', '', STAGE_LABELS[w.stage] || w.stage));
      row.append(main);
      row.onclick = async () => { if (w.id !== state.id) await apiAction('activate', { target: w.id }); setView(nextActionInfo(state).view); };
      progCard.append(row);
    });
    progCard.append(el('h3', '', 'Aktivitas Terbaru'));
    (state.events || []).slice(0, 3).forEach((ev) => {
      const r = el('div', 'item-row'); r.style.padding = '7px 0';
      const m = el('div', 'item-main');
      m.append(el('strong', '', `${ev.code || 'Studio'} · ${ev.detail}`), el('small', '', String(ev.created || '').replace('T', ' ').slice(0, 16)));
      r.append(m);
      progCard.append(r);
    });
    b3.append(progCard);

    // Col 2: Mini Interactive Calendar
    const calCard = el('section', 'card');
    const cHead = el('div', 'card-head');
    const cT = el('h2', ''); cT.append(icon('ic-calendar', 'icon-sm'), el('span', '', 'Kalender Tayang'));
    cHead.append(cT, btn('Atur', 'btn-sm', () => setView('kalender')));
    calCard.append(cHead, renderMiniCalendar());
    if (kpis.missed_schedules > 0) {
      const alert = el('div', 'banner warn'); alert.style.marginTop = '12px'; alert.style.marginBottom = '0';
      alert.append(el('span', '', `${kpis.missed_schedules} jadwal lewat perlu dicek`));
      calCard.append(alert);
    }
    b3.append(calCard);

    // Col 3: Circular Focus Timer + Quick Notes
    const focusCard = el('section', 'card');
    const fHead = el('div', 'card-head');
    const fT = el('h2', ''); fT.append(icon('ic-clock', 'icon-sm'), el('span', '', 'Timer Fokus'));
    fHead.append(fT);
    const tBox = el('div', 'timer-box');
    const ringWrap = el('div', 'timer-ring-wrap');
    const svg = document.createElementNS(SVG_NS, 'svg'); svg.setAttribute('viewBox', '0 0 156 156'); svg.setAttribute('class', 'timer-svg');
    const defs = document.createElementNS(SVG_NS, 'defs');
    const tg = document.createElementNS(SVG_NS, 'linearGradient'); tg.setAttribute('id', 'timerGrad'); tg.setAttribute('x1', '0'); tg.setAttribute('y1', '0'); tg.setAttribute('x2', '1'); tg.setAttribute('y2', '1');
    const s1 = document.createElementNS(SVG_NS, 'stop'); s1.setAttribute('offset', '0%'); s1.setAttribute('stop-color', '#0ea5e9');
    const s2 = document.createElementNS(SVG_NS, 'stop'); s2.setAttribute('offset', '100%'); s2.setAttribute('stop-color', '#10b981');
    tg.append(s1, s2); defs.append(tg); svg.append(defs);
    const bgC = document.createElementNS(SVG_NS, 'circle'); bgC.setAttribute('cx', '78'); bgC.setAttribute('cy', '78'); bgC.setAttribute('r', '66'); bgC.setAttribute('class', 'timer-bg');
    const fgC = document.createElementNS(SVG_NS, 'circle'); fgC.setAttribute('cx', '78'); fgC.setAttribute('cy', '78'); fgC.setAttribute('r', '66'); fgC.setAttribute('id', 'timerRingFg'); fgC.setAttribute('class', 'timer-fg');
    const circ = 2 * Math.PI * 66;
    fgC.setAttribute('stroke-dasharray', String(circ));
    fgC.setAttribute('stroke-dashoffset', String(circ * (1 - timerRemaining / TIMER_MODES[timerMode])));
    svg.append(bgC, fgC);
    const center = el('div', 'timer-center');
    const digits = el('span', 'timer-digits', formatTimer(timerRemaining)); digits.id = 'timerDigits';
    center.append(digits, el('small', '', timerMode === 'focus' ? 'Sesi Fokus' : timerMode === 'record' ? 'Rekam Suara' : 'Istirahat'));
    ringWrap.append(svg, center);

    const ctrl = el('div', 'btn-row'); ctrl.style.marginTop = '0';
    const resetB = btn('', 'icon-btn', () => { timerRunning = false; timerRemaining = TIMER_MODES[timerMode]; renderView(); }, 'ic-reset');
    resetB.setAttribute('aria-label', 'Reset timer');
    const playB = btn('', 'btn-primary icon-btn', () => { timerRunning = !timerRunning; renderView(); }, timerRunning ? 'ic-pause' : 'ic-play');
    playB.setAttribute('aria-label', timerRunning ? 'Jeda timer' : 'Mulai timer');
    ctrl.append(resetB, playB);

    const modes = el('div', 'timer-modes');
    for (const [mKey, mLbl] of [['focus', 'Fokus 25m'], ['record', 'Rekam 10m'], ['break', 'Jeda 5m']]) {
      const mb = el('button', 'pill-btn' + (timerMode === mKey ? ' active' : ''), mLbl);
      mb.type = 'button';
      mb.onclick = () => { timerRunning = false; timerMode = mKey; timerRemaining = TIMER_MODES[mKey]; renderView(); };
      modes.append(mb);
    }
    tBox.append(ringWrap, ctrl, modes);
    focusCard.append(fHead, tBox);

    // Quick notes mini list
    focusCard.append(el('h3', '', 'Catatan Cepat'));
    const notes = loadNotes();
    notes.slice(0, 3).forEach((n, idx) => {
      const nr = el('div', 'note-item' + (n.done ? ' done' : ''));
      const cb = el('input'); cb.type = 'checkbox'; cb.checked = !!n.done;
      cb.onchange = () => { notes[idx].done = cb.checked; saveNotes(notes); renderView(); };
      nr.append(cb, el('span', '', n.text));
      focusCard.append(nr);
    });
    b3.append(focusCard);
    root.append(b3);

    // Row 4: AI & Studio Tools Launcher (AI Hub 5-col grid)
    const tSec = el('section', 'tools-section');
    const tsHead = el('div', 'card-head');
    const tsTitle = el('h2', ''); tsTitle.append(icon('ic-sparkles', 'icon-sm'), el('span', '', 'Alat & Agen AI Studio'));
    tsHead.append(tsTitle, btn('Lihat Panduan', 'btn-sm', () => setView('panduan')));
    tSec.append(tsHead);
    const tGrid = el('div', 'tools-grid');
    const tools = [
      { title: 'Meta AI (Muse)', desc: 'Agen AI utama untuk riset & naskah', color: 'cyan', ic: 'ic-bot', act: () => setView('ide') },
      { title: 'ChatGPT', desc: 'Cadangan draf & variasi hook', color: 'emerald', ic: 'ic-sparkles', href: 'https://chatgpt.com/' },
      { title: 'Gemini', desc: 'Audit retensi & fakta naskah', color: 'blue', ic: 'ic-zap', href: 'https://gemini.google.com/' },
      { title: 'Suara AI Indonesia', desc: 'Ardi & Gadis (edge-tts gratis)', color: 'amber', ic: 'ic-mic', act: () => setView('produksi') },
      { title: 'Render 1080p', desc: 'Video vertikal + takarir + BGM', color: 'rose', ic: 'ic-video', act: () => setView('produksi') },
      { title: 'Naskah & SEO', desc: 'Judul, hashtag, tag & bukti', color: 'cyan', ic: 'ic-file', act: () => setView('naskah') },
      { title: 'YouTube Studio', desc: 'Kelola channel & analitik', color: 'rose', ic: 'ic-youtube', href: 'https://studio.youtube.com/' },
      { title: 'Kantor Tropis 3D', desc: 'Tampilan studio interaktif 3D', color: 'emerald', ic: 'ic-layers', href: '/' },
      { title: 'Agent Office 3D', desc: 'Status agen kolaborasi lokal', color: 'blue', ic: 'ic-globe', href: 'http://127.0.0.1:4400/' },
      { title: 'Backup & API', desc: 'YouTube OAuth & cadangan DB', color: 'amber', ic: 'ic-database', act: () => setView('pengaturan') },
    ];
    tools.forEach((tl) => {
      const card = el('div', 'tool-card');
      const tile = el('div', 'icon-tile ' + tl.color); tile.append(icon(tl.ic, 'icon-lg'));
      card.append(tile, el('strong', '', tl.title), el('p', '', tl.desc));
      if (tl.href) {
        const a = el('a', 'btn', 'Buka');
        a.href = tl.href;
        if (tl.href.startsWith('http')) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
        card.append(a);
      } else {
        card.append(btn('Buka', '', tl.act));
      }
      tGrid.append(card);
    });
    tSec.append(tGrid);
    root.append(tSec);

    // Row 5: Bottom Action Strip (Start New + Recommended Next Step)
    const bBot = el('div', 'bento-bottom');
    const qsCard = el('section', 'card');
    const _h_9051=el('div','card-head');_h_9051.append(el('h2', '', 'Mulai Cepat'));qsCard.append(_h_9051);
    const qg = el('div', 'quick-grid');
    for (const [lbl, ic, color, v] of [
      ['Tulis Ide', 'ic-plus', 'cyan', 'ide'],
      ['Edit Naskah', 'ic-file', 'amber', 'naskah'],
      ['Buat Video', 'ic-video', 'rose', 'produksi'],
      ['Unggah', 'ic-upload', 'emerald', 'unggah'],
    ]) {
      const tile = el('button', 'quick-tile'); tile.type = 'button';
      const it = el('div', 'icon-tile ' + color); it.append(icon(ic));
      tile.append(it, el('span', '', lbl));
      tile.onclick = () => setView(v);
      qg.append(tile);
    }
    qsCard.append(qg, btn('Buat Karya Baru', 'btn-primary btn-full', () => setView('ide'), 'ic-plus'));
    bBot.append(qsCard);

    const recCard = el('section', 'card');
    const rcH = el('div', 'card-head'); rcH.append(el('h2', '', 'Rekomendasi Langkah Berikutnya'));
    recCard.append(rcH);
    const recs = [
      { t: next.title, d: next.desc, ic: 'ic-arrow', color: 'cyan', cta: next.cta, fn: () => setView(next.view) },
      { t: (state.youtube && state.youtube.connected) ? 'YouTube API Sudah Terhubung' : 'Hubungkan Akun YouTube API', d: (state.youtube && state.youtube.connected) ? 'Siap unggah otomatis dan sinkron statistik.' : 'Sekali setup (±10 menit) agar unggah & statistik otomatis.', ic: 'ic-youtube', color: 'rose', cta: (state.youtube && state.youtube.connected) ? 'Cek' : 'Setup', fn: () => setView('pengaturan') },
      { t: 'Cadangkan Data Studio', d: 'Simpan salinan aman database & video ke Data/Cadangan.', ic: 'ic-shield', color: 'emerald', cta: 'Backup', fn: async () => { const r = await apiAction('create_backup', {}); if (r) toast('Backup tersimpan: ' + r.backup); } },
    ];
    recs.forEach((rc) => {
      const row = el('div', 'item-row');
      const tile = el('div', 'icon-tile ' + rc.color); tile.append(icon(rc.ic));
      const main = el('div', 'item-main');
      main.append(el('strong', '', rc.t), el('small', '', rc.d));
      row.append(tile, main, btn(rc.cta, 'btn-sm', rc.fn));
      recCard.append(row);
    });
    bBot.append(recCard);
    root.append(bBot);
  }

  function renderScript(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(el('small', '', 'Langkah 2 & 3 dari 7'), el('h1', '', 'Naskah, Bukti & SEO YouTube'), el('p', '', 'Lengkapi 6 adegan singkat, catat bukti nyata, lalu setujui naskah (Persetujuan 1) sebelum membuat video.'));
    root.append(head);

    const tabs = el('div', 'tabs');
    for (const [key, label] of [['naskah', 'Naskah & Bukti'], ['seo', 'Judul, Hook & SEO'], ['ai', 'Bantuan AI (Muse / ChatGPT / Gemini)']]) {
      const tb = el('button', 'tab-btn' + (scriptTab === key ? ' active' : ''), label);
      tb.type = 'button'; tb.onclick = () => { scriptTab = key; renderScript(root); }; tabs.append(tb);
    }
    root.append(tabs);
    const seo = state.seo || {};

    if (scriptTab === 'ai') {
      const card = el('section', 'card');
      card.append(el('h2', '', 'Bantuan Agen Muse / ChatGPT / Gemini'), el('p', 'card-sub', 'Salin prompt naskah ini ke Meta AI (Muse), ChatGPT, atau Gemini. Tempel balik JSON-nya agar otomatis mengisi 6 adegan, hook, dan SEO.'));
      const pBox = el('textarea', 'code-box'); pBox.readOnly = true; pBox.rows = 8; pBox.value = 'Memuat prompt naskah…';
      fetch('/api/prompts', { cache: 'no-store' }).then((r) => r.json()).then((d) => { pBox.value = d.script || ''; }).catch(() => { pBox.value = 'Gagal memuat prompt.'; });
      card.append(field('1. Prompt Naskah 6 Adegan + SEO', pBox));
      const row = el('div', 'btn-row');
      row.append(
        btn('Salin Prompt Naskah', 'btn-primary', async () => { try { await navigator.clipboard.writeText(pBox.value); toast('Prompt naskah tersalin!'); } catch { pBox.select(); toast('Tekan Ctrl+C untuk menyalin.'); } }, 'ic-copy'),
        btn('Salin Prompt Review / Audit', '', async () => { const r = await fetch('/api/prompts', { cache: 'no-store' }); const d = await r.json(); try { await navigator.clipboard.writeText(d.review || ''); toast('Prompt audit tersalin!'); } catch { pBox.value = d.review || ''; pBox.select(); } }, 'ic-copy')
      );
      card.append(row);
      const hr = el('hr'); hr.style.cssText = 'border:0;border-top:1px solid var(--line);margin:20px 0'; card.append(hr);
      const inBox = el('textarea', 'code-box'); inBox.rows = 7;
      inBox.placeholder = '{"hooks": [...], "scenes": [6 kalimat], "seo_title": "...", "description": "...", "hashtags": "#Shorts ...", "tags": [...]}';
      card.append(field('2. Tempel hasil JSON naskah dari AI di sini', inBox, 'Masuk sebagai draf revisi dan TIDAK otomatis disetujui.'));
      card.append(btn('Terapkan ke Draf & SEO', 'btn-accent', async () => {
        if (!inBox.value.trim()) { toast('Tempel hasil JSON terlebih dahulu.', true); return; }
        const ok = await apiAction('apply_ai_draft', { payload: inBox.value });
        if (ok) { inBox.value = ''; scriptTab = 'naskah'; toast('Draf AI berhasil diterapkan! Periksa fakta & buktinya.'); }
      }, 'ic-sparkles'));
      root.append(card); return;
    }

    if (scriptTab === 'seo') {
      const card = el('section', 'card');
      const ch = el('div', 'card-head');
      const h2 = el('h2', '', 'Metadata SEO YouTube Shorts'); h2.append(showHelp('Kenapa SEO penting?', 'Judul jelas (≤60 karakter) dan deskripsi relevan membantu YouTube memahami topik video dan menampilkannya di pencarian.'));
      ch.append(h2); card.append(ch, el('p', 'card-sub', 'Otomatis masuk ke file youtube.txt dan unggahan YouTube API.'));
      const serSel = el('select');
      for (const s of ['Langsung Beres', 'Saya Uji', 'IT di Baliknya']) serSel.add(new Option(s, s, false, (seo.series || 'Langsung Beres') === s));
      card.append(field('Seri Channel', serSel));

      const titleIn = el('input'); titleIn.type = 'text'; titleIn.maxLength = 100; titleIn.value = seo.seo_title || state.title;
      const counter = el('span', 'char-counter ok');
      const upd = () => {
        const l = titleIn.value.length;
        counter.textContent = `${l}/100` + (l <= 60 ? ' ideal' : l <= 100 ? ' panjang' : ' lebih');
        counter.className = 'char-counter ' + (l <= 60 ? 'ok' : l <= 100 ? 'warn' : 'over');
      };
      titleIn.oninput = upd; upd();
      const tWrap = el('div', 'field'); const tLbl = el('label', '', 'Judul Video YouTube'); tLbl.append(counter);
      tWrap.append(tLbl, titleIn, el('small', '', 'Saran: ≤60 karakter agar tidak terpotong di layar HP.')); card.append(tWrap);

      const hooksArr = Array.isArray(seo.hooks) ? seo.hooks.slice(0, 3) : [];
      while (hooksArr.length < 3) hooksArr.push('');
      const hookInputs = hooksArr.map((val, i) => { const hi = el('input'); hi.type = 'text'; hi.value = val; hi.placeholder = `Variasi Hook ${i + 1}`; return hi; });
      const hGrid = el('div', 'grid-3'); hookInputs.forEach((hi, i) => hGrid.append(field('Pilihan Hook ' + (i + 1), hi))); card.append(hGrid);

      const descIn = el('textarea'); descIn.rows = 4; descIn.value = seo.description || ''; card.append(field('Deskripsi Video', descIn));
      const g2 = el('div', 'grid-2');
      const hashIn = el('input'); hashIn.type = 'text'; hashIn.value = seo.hashtags || '#Shorts #Teknologi #TipsIT'; g2.append(field('Hashtag (wajib #Shorts)', hashIn));
      const tagsIn = el('input'); tagsIn.type = 'text'; tagsIn.value = seo.tags || ''; g2.append(field('Tag kata kunci (pisahkan koma)', tagsIn));
      card.append(g2);

      const privSel = el('select');
      for (const [val, lbl] of [['private', 'Privat (aman untuk cek dulu)'], ['unlisted', 'Tidak Publik'], ['scheduled', 'Terjadwal'], ['public', 'Publik']]) {
        privSel.add(new Option(lbl, val, false, (seo.privacy_default || 'private') === val));
      }
      card.append(field('Visibilitas Bawaan saat Unggah API', privSel));
      card.append(btn('Simpan Metadata SEO', 'btn-primary', async () => {
        const ok = await apiAction('update_seo', {
          series: serSel.value, seo_title: titleIn.value.trim(), description: descIn.value,
          hashtags: hashIn.value, tags: tagsIn.value,
          hooks: hookInputs.map((i) => i.value.trim()).filter(Boolean), privacy_default: privSel.value,
        });
        if (ok) toast('Metadata SEO tersimpan!');
      }, 'ic-check'));
      root.append(card); return;
    }

    const card = el('section', 'card');
    const _h_7927=el('div','card-head');_h_7927.append(el('h2', '', `${state.code} · ${state.title}`));card.append(_h_7927);
    if (state.stage === 'revision') {
      card.append(el('div', 'banner info', 'Tahap Draf/Revisi: edit 6 adegan di bawah dan ganti catatan "Belum diverifikasi" dengan hasil uji nyata Anda.'));
      const sceneLines = (state.scenes || []).map((s) => s.text); while (sceneLines.length < 6) sceneLines.push('');
      const sceneInputs = [];
      const sGrid = el('div', 'scene-grid');
      SCENE_ROLES.forEach(([key, lbl, hint], idx) => {
        const box = el('div', 'scene-card');
        const _h_2586=el('div','scene-head');_h_2586.append(el('strong', '', lbl));box.append(_h_2586);
        const ta = el('textarea'); ta.rows = 3; ta.value = sceneLines[idx] || ''; ta.placeholder = hint;
        sceneInputs.push(ta); box.append(ta, el('small', 'hint', hint)); sGrid.append(box);
      });
      card.append(sGrid);
      const proofIn = el('textarea'); proofIn.rows = 3; proofIn.value = state.proof || '';
      const pf = field('Bukti & Sumber yang Benar-benar Anda Cek', proofIn); pf.style.marginTop = '16px'; card.append(pf);
      const join = () => sceneInputs.map((t) => t.value.trim()).filter(Boolean).join('\n');
      const row = el('div', 'btn-row');
      row.append(
        btn('Simpan Draf Dulu', '', async () => { if (await apiAction('save_draft', { script: join(), proof: proofIn.value })) toast('Draf tersimpan.'); }),
        btn('Ajukan untuk Ditinjau (Persetujuan 1)', 'btn-primary', async () => { if (await apiAction('submit', { script: join(), proof: proofIn.value })) toast('Naskah diajukan! Baca ulang lalu klik Setujui.'); }, 'ic-send')
      );
      card.append(row);
    } else if (state.stage === 'review') {
      card.append(el('div', 'banner warn', 'Persetujuan 1: Periksa setiap adegan dan bukti. Klik Setujui Naskah bila sudah akurat.'));
      const sGrid = el('div', 'scene-grid');
      (state.scenes || []).forEach((s, idx) => { const sc = el('div', 'scene-card'); sc.append(el('strong', '', (SCENE_ROLES[idx] || [s.scene_key, s.scene_key])[1]), el('p', '', s.text)); sGrid.append(sc); });
      card.append(sGrid);
      const pBox = el('div', 'card'); pBox.style.cssText = 'background:var(--surface-soft);box-shadow:none;margin-top:14px'; pBox.append(el('h3', '', 'Bukti & Sumber'), el('p', '', state.proof)); card.append(pBox);
      const reasonIn = el('textarea'); reasonIn.rows = 2; reasonIn.placeholder = 'Contoh: Angka perbandingan di adegan 4 perlu diperiksa ulang.';
      card.append(field('Alasan revisi (bila perlu perbaikan)', reasonIn));
      const row = el('div', 'btn-row');
      row.append(
        btn('Minta Revisi', 'btn-danger', async () => { if (!reasonIn.value.trim()) { toast('Tulis alasan revisi dulu.', true); return; } if (await apiAction('revise', { reason: reasonIn.value.trim() })) toast('Dikembalikan ke mode edit.'); }),
        btn('Setujui Naskah (Lanjut Video)', 'btn-primary', async () => { if (await apiAction('approve', {})) { toast('Naskah disetujui!'); setView('produksi'); } }, 'ic-check')
      );
      card.append(row);
    } else {
      card.append(el('div', 'banner success', `Naskah v${state.current_version} sudah disetujui.`));
      const sGrid = el('div', 'scene-grid');
      (state.scenes || []).forEach((s, idx) => { const sc = el('div', 'scene-card'); sc.append(el('strong', '', (SCENE_ROLES[idx] || [s.scene_key, s.scene_key])[1]), el('p', '', s.text)); sGrid.append(sc); });
      card.append(sGrid);
      const row = el('div', 'btn-row');
      row.append(
        btn('Ke Produksi Video', 'btn-primary', () => setView('produksi'), 'ic-video'),
        btn('Kembalikan ke Revisi', 'btn-danger', async () => { if (await apiAction('reopen_revision', { reason: 'Mengubah naskah.' })) toast('Dibuka kembali untuk diedit.'); })
      );
      card.append(row);
    }
    if (state.decisions && state.decisions.length) {
      card.append(el('h3', '', 'Riwayat Keputusan'));
      for (const d of state.decisions.slice(0, 6)) {
        const row = el('div', 'item-row');
        row.append(el('div', 'item-main', `${d.decision.toUpperCase()} · v${d.version}${d.reason ? ' — ' + d.reason : ''}`), el('small', '', String(d.created || '').slice(0, 16)));
        card.append(row);
      }
    }
    root.append(card);
  }

  function renderProduction(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(el('small', '', 'Langkah 4 dari 7'), el('h1', '', 'Produksi Video YouTube Shorts'), el('p', '', 'Atur suara narasi Indonesia, musik latar, gambar bukti per adegan, lalu render 1080×1920 di latar belakang.'));
    root.append(head);

    if (!['approved', 'rendered'].includes(state.stage)) {
      const box = el('div', 'banner warn');
      box.append(el('div', '', state.stage === 'ready' ? 'Paket sudah jadi. Langsung ke halaman Unggah atau buka kembali revisi.' : 'Setujui naskah terlebih dahulu (Persetujuan 1) sebelum membuat video.'));
      box.append(btn(state.stage === 'ready' ? 'Halaman Unggah' : 'Buka Naskah', 'btn-primary btn-sm', () => setView(state.stage === 'ready' ? 'unggah' : 'naskah')));
      root.append(box); return;
    }

    const prod = state.production || {};
    const job = state.render_job;
    if (job && ['queued', 'running'].includes(job.status)) {
      const jc = el('section', 'card'); jc.append(el('h2', '', 'Sedang Membuat Video…'));
      const txt = el('p', 'card-sub', job.step || 'Memproses…'); txt.id = 'liveProgressText';
      const pw = el('div', 'progress-wrap'); const pb = el('div', 'progress-bar'); pb.id = 'liveProgressBar'; pb.style.width = (job.progress || 5) + '%'; pw.append(pb);
      jc.append(txt, pw, el('small', 'hint', 'Render berjalan di latar belakang. Anda boleh pindah menu.')); root.append(jc);
    } else if (job && job.status === 'failed') root.append(el('div', 'banner error', 'Render gagal: ' + (job.error || 'Periksa pengaturan suara/FFmpeg.')));
    else if (job && job.status === 'interrupted') root.append(el('div', 'banner warn', job.error || 'Render terputus.'));
    else if (job && job.status === 'completed' && state.stage === 'rendered') {
      const done = el('div', 'banner success');
      done.append(el('div', '', (job.result && job.result.warnings && job.result.warnings.length) ? 'Selesai! Catatan: ' + job.result.warnings.join(' ') : 'Video selesai dibuat! Lanjutkan pemeriksaan QC.'), btn('Periksa Video (QC)', 'btn-primary btn-sm', () => setView('periksa')));
      root.append(done);
    }

    const vCard = el('section', 'card');
    const vh = el('h2', '', '1. Suara Narasi (Voiceover)'); vh.append(showHelp('Kenapa suara penting?', 'Shorts tanpa suara punya retensi rendah dan berisiko ditolak monetisasi YPP.'));
    const _h_2866=el('div','card-head');_h_2866.append(vh);vCard.append(_h_2866);

    let selectedMode = prod.voice_mode || 'edge_tts';
    const modeCards = el('div', 'radio-cards');
    const aiBox = el('div'); const upBox = el('div');
    const syncBoxes = () => { aiBox.hidden = selectedMode !== 'edge_tts'; upBox.hidden = selectedMode !== 'upload'; };
    const saveProd = (patch) => apiAction('set_production', {
      voice_mode: selectedMode, voice_name: voiceSel.value, voice_rate: rateSel.value,
      bgm_volume: Number(bgmVol.value) / 100, burn_captions: capChk.checked,
      motion: motChk.checked, resolution: resSel.value, ...(patch || {}),
    });

    for (const [key, title, desc] of [
      ['edge_tts', 'Suara AI Indonesia (Gratis)', 'edge-tts Ardi / Gadis. Perlu internet.'],
      ['upload', 'Unggah Rekaman Sendiri', 'Paling natural & aman monetisasi (MP3/WAV).'],
      ['silent', 'Tanpa Suara (Uji Cepat)', 'Hanya untuk tes layout visual.'],
    ]) {
      const rc = el('div', 'radio-card' + (selectedMode === key ? ' selected' : '')); rc.tabIndex = 0;
      rc.append(el('strong', '', title), el('small', '', desc));
      rc.onclick = () => { selectedMode = key; modeCards.querySelectorAll('.radio-card').forEach((c) => c.classList.remove('selected')); rc.classList.add('selected'); syncBoxes(); };
      modeCards.append(rc);
    }
    vCard.append(modeCards);

    const gAi = el('div', 'grid-2');
    const voiceSel = el('select'); (state.voice_options || []).forEach((vo) => voiceSel.add(new Option(vo.label, vo.id, false, prod.voice_name === vo.id)));
    gAi.append(field('Pilih Suara Indonesia', voiceSel));
    const rateSel = el('select'); [['-10%', 'Lebih pelan (-10%)'], ['+0%', 'Normal'], ['+10%', 'Lebih cepat (+10%)'], ['+20%', 'Enerjik (+20%)']].forEach(([v, l]) => rateSel.add(new Option(l, v, false, (prod.voice_rate || '+0%') === v)));
    gAi.append(field('Kecepatan Bicara', rateSel));
    aiBox.append(gAi);
    const pAudio = el('audio'); pAudio.controls = true; pAudio.style.cssText = 'width:100%;margin-top:8px;display:none';
    aiBox.append(btn('Dengar Contoh Suara', 'btn-sm', () => { pAudio.src = '/api/voice-preview?voice=' + encodeURIComponent(voiceSel.value) + '&t=' + Date.now(); pAudio.style.display = 'block'; pAudio.play().catch(() => {}); }, 'ic-mic'), pAudio);

    if (prod.audio_file) {
      const hb = el('div', 'banner success'); hb.append(el('span', '', 'Rekaman aktif: ' + prod.audio_file), btn('Hapus', 'btn-danger btn-sm', () => saveProd({ clear_audio: true })));
      upBox.append(hb);
    }
    const vfIn = el('input'); vfIn.type = 'file'; vfIn.accept = '.mp3,.wav,.m4a,.ogg';
    vfIn.onchange = async () => { if (!vfIn.files[0]) return; const r = await uploadFile('voice', vfIn.files[0]); if (r) toast(`Rekaman diunggah (${r.duration}d).`); };
    upBox.append(field('Unggah file rekaman suara (MP3 / WAV / M4A)', vfIn));
    syncBoxes(); vCard.append(aiBox, upBox); root.append(vCard);

    const oCard = el('section', 'card'); const _h_5293=el('div','card-head');_h_5293.append(el('h2', '', '2. Musik Latar & Kualitas Video'));oCard.append(_h_5293);
    const bgmIn = el('input'); bgmIn.type = 'file'; bgmIn.accept = '.mp3,.wav,.m4a,.ogg';
    bgmIn.onchange = async () => { if (!bgmIn.files[0]) return; if (await uploadFile('bgm', bgmIn.files[0])) toast('BGM diunggah!'); };
    if (prod.bgm_file) { const hb = el('div', 'banner info'); hb.append(el('span', '', 'BGM aktif: ' + prod.bgm_file), btn('Hapus BGM', 'btn-danger btn-sm', () => saveProd({ clear_bgm: true }))); oCard.append(hb); }
    oCard.append(field('Musik latar opsional (bebas hak cipta)', bgmIn));
    const bgmVol = el('input'); bgmVol.type = 'range'; bgmVol.min = '5'; bgmVol.max = '35'; bgmVol.value = String(Math.round((prod.bgm_volume || 0.14) * 100));
    const vl = el('span', 'mono', bgmVol.value + '%'); bgmVol.oninput = () => { vl.textContent = bgmVol.value + '%'; };
    const vw = el('div', 'field'); const vlbl = el('label', '', 'Volume Musik Latar '); vlbl.append(vl); vw.append(vlbl, bgmVol); oCard.append(vw);
    const resSel = el('select');
    resSel.add(new Option('1080×1920 Full HD (Disarankan)', '1080p', false, (prod.resolution || '1080p') === '1080p'));
    resSel.add(new Option('720×1280 HD (Lebih cepat)', '720p', false, prod.resolution === '720p'));
    oCard.append(field('Resolusi Video', resSel));
    const capChk = el('input'); capChk.type = 'checkbox'; capChk.checked = prod.burn_captions !== false;
    const capRow = el('label', 'check-row'); capRow.append(capChk, el('span', '', 'Tampilkan kapsul takarir frosted-glass di video')); oCard.append(capRow);
    const motChk = el('input'); motChk.type = 'checkbox'; motChk.checked = prod.motion !== false;
    const motRow = el('label', 'check-row'); motRow.append(motChk, el('span', '', 'Aktifkan gerak zoom halus (30 fps)')); oCard.append(motRow);
    root.append(oCard);

    const imgCard = el('section', 'card'); const _h_9873=el('div','card-head');_h_9873.append(el('h2', '', '3. Gambar Bukti / Screenshot per Adegan (Opsional)'));imgCard.append(_h_9873);
    const sGrid = el('div', 'scene-grid'); const sImgs = prod.scene_images || {};
    (state.scenes || []).forEach((sc) => {
      const box = el('div', 'scene-card'); box.append(el('strong', '', sc.scene_key));
      if (sImgs[sc.scene_key]) { const im = el('img', 'scene-thumb'); im.src = '/assets/' + encodeURIComponent(sImgs[sc.scene_key]); im.alt = sc.scene_key; box.append(im); }
      box.append(el('p', '', sc.text.slice(0, 72) + (sc.text.length > 72 ? '…' : '')));
      const fi = el('input'); fi.type = 'file'; fi.accept = '.png,.jpg,.jpeg,.webp';
      fi.onchange = async () => { if (!fi.files[0]) return; if (await uploadFile('scene_image', fi.files[0], sc.scene_key)) toast(`Gambar ${sc.scene_key} diunggah!`); };
      box.append(fi);
      if (sImgs[sc.scene_key]) box.append(btn('Hapus Gambar', 'btn-sm btn-danger', () => saveProd({ clear_scene_image: sc.scene_key })));
      sGrid.append(box);
    });
    imgCard.append(sGrid); root.append(imgCard);

    const actCard = el('section', 'card');
    const isBusy = job && ['queued', 'running'].includes(job.status);
    const row = el('div', 'btn-row'); row.style.marginTop = '0';
    const renderB = btn(state.stage === 'rendered' ? 'Render Ulang Video' : 'Buat Video Sekarang (Render)', 'btn-primary', async () => {
      if (!(await saveProd())) return;
      if (await apiAction('start_render', {})) toast('Render dimulai di latar belakang!');
    }, 'ic-video');
    if (isBusy) renderB.disabled = true;
    row.append(
      btn('Simpan Pengaturan', '', async () => { if (await saveProd()) toast('Pengaturan disimpan.'); }),
      renderB,
      btn('Kembalikan ke Revisi', 'btn-danger', async () => { if (await apiAction('reopen_revision', { reason: 'Perbaikan naskah.' })) setView('naskah'); })
    );
    actCard.append(row); root.append(actCard);
  }

  function renderQC(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(el('small', '', 'Langkah 5 dari 7 · Persetujuan 2'), el('h1', '', 'Periksa Hasil Video (QC)'), el('p', '', 'Tonton video sampai selesai dan tandai 6 adegan Lulus sebelum paket siap unggah dibuat.'));
    root.append(head);

    if (!['rendered', 'ready'].includes(state.stage)) {
      const box = el('div', 'banner warn'); box.append(el('div', '', 'Belum ada video untuk diperiksa.'), btn('Buka Produksi', 'btn-primary btn-sm', () => setView('produksi')));
      root.append(box); return;
    }

    const layout = el('div', 'qc-layout');
    const leftCard = el('section', 'card');
    const shell = el('div', 'video-shell');
    if (state.media) { const vid = el('video'); vid.controls = true; vid.playsInline = true; vid.src = state.media + '?v=' + state.revision; shell.append(vid); }
    else shell.append(el('span', '', 'Video belum tersedia'));
    leftCard.append(shell);
    const info = state.media_info || {};
    const specs = el('div', 'btn-row');
    if (info.width) {
      specs.append(el('span', 'stage-pill approved', `${info.width}×${info.height} · ${info.duration}d`), el('span', 'stage-pill ' + (info.has_audio ? 'approved' : 'missed'), info.has_audio ? 'Audio OK' : 'Tanpa Audio'));
    }
    leftCard.append(specs);
    if (state.media) {
      const dl = el('div', 'btn-row');
      for (const [lbl, src, fn] of [
        ['MP4', state.media, `${state.code}-v${state.current_version}.mp4`],
        ['SRT', state.media.replace(/\.mp4$/i, '.srt'), `${state.code}-v${state.current_version}.srt`],
        ['Cover', state.media.replace(/\.mp4$/i, '.png'), `${state.code}-v${state.current_version}-cover.png`],
      ]) { const a = el('a', 'btn btn-sm', lbl); a.href = src; a.download = fn; dl.append(a); }
      leftCard.append(dl);
    }
    layout.append(leftCard);

    const rightCol = el('div');
    const scCard = el('section', 'card'); const _h_6563=el('div','card-head');_h_6563.append(el('h2', '', 'Checklist 6 Adegan'));scCard.append(_h_6563);
    let passCount = 0, failCount = 0;
    const sGrid = el('div', 'scene-grid');
    for (const s of state.scenes || []) {
      if (s.status === 'pass') passCount++; if (s.status === 'fail') failCount++;
      const box = el('div', 'scene-card ' + s.status);
      const sh = el('div', 'scene-head');
      sh.append(el('strong', '', s.scene_key), el('span', 'stage-pill ' + (s.status === 'fail' ? 'missed' : s.status === 'pass' ? 'approved' : 'review'), { pass: 'Lulus', fail: 'Revisi', pending: 'Belum' }[s.status] || s.status));
      const ni = el('input'); ni.type = 'text'; ni.placeholder = 'Catatan opsional…'; ni.value = s.note || '';
      const br = el('div', 'btn-row');
      br.append(
        btn('Lulus', 'btn-primary btn-sm', () => apiAction('qc_scene', { scene_key: s.scene_key, status: 'pass', note: ni.value.trim() || 'Diperiksa pemilik' })),
        btn('Perlu Revisi', 'btn-danger btn-sm', () => apiAction('qc_scene', { scene_key: s.scene_key, status: 'fail', note: ni.value.trim() || 'Perlu diperbaiki' }))
      );
      box.append(sh, el('p', '', s.text), ni, br); sGrid.append(box);
    }
    scCard.append(sGrid);
    if (failCount > 0) {
      const fb = el('div', 'banner warn'); fb.style.marginTop = '14px';
      fb.append(el('div', '', `${failCount} adegan perlu perbaikan.`), btn('Kembalikan ke Revisi', 'btn-danger btn-sm', async () => { if (await apiAction('reopen_revision', { reason: 'Ada adegan tidak lulus QC.' })) setView('naskah'); }));
      scCard.append(fb);
    }
    rightCol.append(scCard);

    const appCard = el('section', 'card');
    if (state.stage === 'ready') {
      appCard.append(el('div', 'banner success', 'Video disetujui & paket siap unggah tersedia!'), btn('Lanjut ke Halaman Unggah', 'btn-primary', () => setView('unggah'), 'ic-upload'));
    } else {
      appCard.append(el('h2', '', 'Persetujuan Akhir (Persetujuan 2)'), el('p', 'card-sub', `Adegan lulus: ${passCount}/6. Semua harus lulus sebelum paket dibuat.`));
      const chk = el('input'); chk.type = 'checkbox';
      const lbl = el('label', 'check-row'); lbl.append(chk, el('span', '', 'Saya sudah menonton video, memeriksa suara, takarir, bukti, dan hak aset.'));
      appCard.append(lbl);
      const go = btn('Setujui Video & Buat Paket Siap Unggah', 'btn-primary', async () => {
        if (!chk.checked) { toast('Centang konfirmasi dulu.', true); return; }
        if (await apiAction('approve_video', { checked: 'on' })) { toast('Paket siap unggah dibuat!'); setView('unggah'); }
      }, 'ic-check');
      go.disabled = passCount < 6;
      appCard.append(go);
    }
    rightCol.append(appCard); layout.append(rightCol); root.append(layout);
  }

  function renderSettings(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(el('small', '', 'Konfigurasi Lokal'), el('h1', '', 'Pengaturan Studio'), el('p', '', 'Hubungkan akun YouTube, cek asisten AI, buat cadangan data, dan pantau kesiapan mesin.'));
    root.append(head);

    const yt = state.youtube || {};
    const ytCard = el('section', 'card');
    const yh = el('h2', '', 'Koneksi YouTube Data API v3'); yh.append(showHelp('Aman Lokal', 'client_secret.json dan token hanya tersimpan di folder Data/ lokal, tidak pernah dikirim ke GitHub.'));
    const _h_7183=el('div','card-head');_h_7183.append(yh);ytCard.append(_h_7183);
    if (yt.connected) {
      ytCard.append(el('div', 'banner success', `Terhubung ke: ${yt.channel_title || 'Channel YouTube Anda'} (${yt.channel_id || '-'})`), btn('Putuskan Koneksi', 'btn-danger', async () => { if (await apiAction('youtube_disconnect', {})) toast('Koneksi diputuskan.'); }));
    } else {
      const secIn = el('input'); secIn.type = 'file'; secIn.accept = '.json';
      secIn.onchange = async () => { if (!secIn.files[0]) return; if (await uploadFile('youtube_secret', secIn.files[0])) toast('client_secret.json disimpan!'); };
      ytCard.append(field('1. File OAuth client_secret.json', secIn, yt.has_client_secret ? 'Status: Tersimpan lokal.' : 'Status: Belum diunggah.'));
      const cb = btn('2. Hubungkan Akun YouTube', 'btn-primary', async () => {
        const r = await fetch('/api/youtube/auth/start', { cache: 'no-store' }); const d = await r.json();
        if (!r.ok) { toast(d.error || 'Gagal memulai login.', true); return; } location.href = d.auth_url;
      }, 'ic-youtube');
      cb.disabled = !yt.has_client_secret || !yt.packages_ok;
      const row = el('div', 'btn-row'); row.append(cb, btn('Panduan Setup YouTube', '', () => setView('panduan'))); ytCard.append(row);
    }
    root.append(ytCard);

    const aiCard = el('section', 'card');
    const _h_2475=el('div','card-head');_h_2475.append(el('h2', '', 'Asisten AI (Muse / ChatGPT / Gemini)'));aiCard.append(_h_2475);
    const plist = el('div', 'status-list');
    const provs = (state.ai_providers && state.ai_providers.providers) || {};
    Object.keys(provs).forEach((k) => { const p = provs[k]; const c = el('div', 'status-chip'); c.append(el('span', '', p.label), el('span', p.configured ? 'status-ok' : 'status-warn', p.configured ? 'API Aktif' : 'Salin-Tempel')); plist.append(c); });
    const envPre = el('pre', 'env-box'); envPre.textContent = '# Opsional — simpan di .env lokal:\nSIN_AI_PROVIDER=meta\nMETA_API_KEY=kunci_meta_model_api\nSIN_META_MODEL=muse-spark-1.3';
    aiCard.append(plist, envPre); root.append(aiCard);

    const bkCard = el('section', 'card');
    const _h_8889=el('div','card-head');_h_8889.append(el('h2', '', 'Cadangan Data (Backup)'));bkCard.append(_h_8889);
    bkCard.append(btn('Buat Cadangan Sekarang', 'btn-primary', async () => { const r = await apiAction('create_backup', {}); if (r) toast('Cadangan dibuat: ' + r.backup); }, 'ic-database'));
    ((state.system && state.system.backups) || []).forEach((b) => { const r = el('div', 'item-row'); r.append(el('strong', '', b.name), el('small', 'mono', `${b.size_kb} KB`)); bkCard.append(r); });
    root.append(bkCard);

    const sysCard = el('section', 'card'); const _h_9570=el('div','card-head');_h_9570.append(el('h2', '', 'Status Mesin Lokal'));sysCard.append(_h_9570);
    const sList = el('div', 'status-list'); const sys = state.system || {};
    [['FFmpeg & Pillow (1080p)', sys.ffmpeg_ok], ['Suara AI (edge-tts)', sys.tts_ok], ['YouTube Data API SDK', sys.youtube_sdk_ok], ['Agent Office 3D', sys.office_installed]].forEach(([l, ok]) => {
      const c = el('div', 'status-chip'); c.append(el('span', '', l), el('span', ok ? 'status-ok' : 'status-warn', ok ? 'Siap' : 'Belum')); sList.append(c);
    });
    sysCard.append(sList); root.append(sysCard);
  }

  function renderGuide(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(el('small', '', 'Panduan Bahasa Awam'), el('h1', '', 'Panduan Pemula & Setup YouTube API'), el('p', '', 'Langkah lengkap membuat video Shorts IT tanpa wajah dari nol sampai tayang.'));
    root.append(head);

    const fc = el('section', 'card'); const _h_1666=el('div','card-head');_h_1666.append(el('h2', '', 'Alur Kerja 7 Langkah'));fc.append(_h_1666);
    [
      ['Pilih Ide', 'Gunakan menu Ide & Riset atau minta bantuan agen Muse (Meta AI).'],
      ['Susun Naskah & SEO', 'Gunakan template 6 adegan (Hook → Masalah → Bukti → Hasil → Ajakan) dan isi judul/hashtag.'],
      ['Setujui Naskah (Persetujuan 1)', 'Pastikan semua angka dan bukti nyata benar sebelum render.'],
      ['Buat Video 1080p Bersuara', 'Pilih suara AI Ardi/Gadis atau unggah rekaman MP3 sendiri + screenshot bukti.'],
      ['Periksa Hasil (QC)', 'Tonton sampai akhir dan tandai 6 adegan Lulus.'],
      ['Unggah ke YouTube', 'Lewat YouTube API otomatis atau salin metadata ke YouTube Studio.'],
      ['Evaluasi 24 Jam & 7 Hari', 'Pantau angka Ditonton vs Dilewati dan Durasi Tonton di menu Performa.'],
    ].forEach(([t, d], i) => {
      const gs = el('div', 'guide-step'); const body = el('div');
      body.append(el('strong', '', t), el('p', 'card-sub', d)); body.querySelector('p').style.marginBottom = '0';
      gs.append(el('div', 'guide-num', String(i + 1)), body); fc.append(gs);
    });
    root.append(fc);

    const yc = el('section', 'card'); const _h_8432=el('div','card-head');_h_8432.append(el('h2', '', 'Setup YouTube API (Sekali Saja, ±10 Menit)'));yc.append(_h_8432);
    [
      ['Google Cloud Console', 'Buat Project baru di console.cloud.google.com memakai akun Google channel Anda.'],
      ['Enable YouTube Data API v3', 'Di APIs & Services → Library, aktifkan YouTube Data API v3.'],
      ['OAuth Consent Screen', 'Pilih External dan tambahkan email Anda di bagian Test users.'],
      ['Buat OAuth Client ID', 'Pilih Desktop app (atau Web application dengan redirect http://127.0.0.1:8791/api/youtube/callback).'],
      ['Unggah & Hubungkan', 'Unduh JSON lalu unggah di menu Pengaturan → klik Hubungkan Akun YouTube.'],
    ].forEach(([t, d], i) => {
      const gs = el('div', 'guide-step'); const body = el('div');
      body.append(el('strong', '', t), el('p', 'card-sub', d)); body.querySelector('p').style.marginBottom = '0';
      gs.append(el('div', 'guide-num', String(i + 1)), body); yc.append(gs);
    });
    root.append(yc);
  }

  function openSearch() {
    const dlg = document.getElementById('searchModal');
    const inp = document.getElementById('searchInput');
    inp.value = '';
    renderSearchResults('');
    dlg.showModal();
    setTimeout(() => inp.focus(), 30);
  }

  function renderSearchResults(q) {
    const box = document.getElementById('searchResults');
    box.replaceChildren();
    const term = String(q || '').trim().toLowerCase();
    let hits = 0;
    MENU_ITEMS.forEach(([key, label, ic, desc]) => {
      if (term && !(label.toLowerCase().includes(term) || desc.toLowerCase().includes(term) || key.includes(term))) return;
      const b = el('button', 'search-hit'); b.type = 'button';
      b.append(icon(ic, 'icon-sm'), el('span', '', label), el('small', '', desc));
      b.onclick = () => { document.getElementById('searchModal').close(); setView(key); };
      box.append(b); hits++;
    });
    if (state && state.works) {
      state.works.forEach((w) => {
        if (term && !(w.code.toLowerCase().includes(term) || w.title.toLowerCase().includes(term))) return;
        const b = el('button', 'search-hit'); b.type = 'button';
        b.append(icon('ic-layers', 'icon-sm'), el('span', '', `${w.code} · ${w.title}`), el('small', '', STAGE_LABELS[w.stage] || w.stage));
        b.onclick = async () => { document.getElementById('searchModal').close(); if (w.id !== state.id) await apiAction('activate', { target: w.id }); setView('beranda'); };
        box.append(b); hits++;
      });
    }
    if (!hits) box.append(el('p', 'card-sub', 'Tidak ada hasil yang cocok.'));
  }

  function renderView() {
    const root = document.getElementById('viewRoot');
    if (!state) return;
    const ctx = { el, btn, icon, field, showHelp, apiAction, toast, setView, setBanner };
    switch (currentView) {
      case 'ide': return window.SinPlanning.render(root, state, ctx);
      case 'naskah': return renderScript(root);
      case 'produksi': return renderProduction(root);
      case 'periksa': return renderQC(root);
      case 'unggah': return window.SinDistribution.renderUpload(root, state, ctx);
      case 'kalender': return window.SinDistribution.renderCalendar(root, state, ctx);
      case 'performa': return window.SinDistribution.renderAnalytics(root, state, ctx);
      case 'pengaturan': return renderSettings(root);
      case 'panduan': return renderGuide(root);
      default: return renderHome(root);
    }
  }

  // Wiring
  document.querySelectorAll('.nav-item').forEach((item) => { item.onclick = () => setView(item.dataset.view); });
  document.getElementById('globalWorkSelect').onchange = async (e) => { const id = Number(e.target.value); if (id) { await apiAction('activate', { target: id }); toast('Karya aktif diganti.'); } };
  document.getElementById('collapseBtn').onclick = () => {
    const sb = document.getElementById('sidebar'); sb.classList.toggle('collapsed');
    document.getElementById('collapseLabel').textContent = sb.classList.contains('collapsed') ? '' : 'Ciutkan menu';
  };
  document.getElementById('menuToggle').onclick = () => { document.getElementById('sidebar').classList.add('mobile-open'); document.getElementById('sidebarBackdrop').classList.add('open'); };
  document.getElementById('sidebarBackdrop').onclick = () => { document.getElementById('sidebar').classList.remove('mobile-open'); document.getElementById('sidebarBackdrop').classList.remove('open'); };
  document.getElementById('drawerClose').onclick = () => { document.getElementById('sidebar').classList.remove('mobile-open'); document.getElementById('sidebarBackdrop').classList.remove('open'); };
  document.getElementById('helpModalClose').onclick = () => document.getElementById('helpModal').close();
  document.getElementById('themeToggle').onclick = toggleTheme;
  document.getElementById('searchTrigger').onclick = openSearch;
  document.getElementById('searchClose').onclick = () => document.getElementById('searchModal').close();
  document.getElementById('searchInput').oninput = (e) => renderSearchResults(e.target.value);
  window.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openSearch(); }
  });
  window.addEventListener('hashchange', () => setView(readHashView()));

  const qs = new URLSearchParams(location.search);
  if (qs.get('yt') === 'ok') { toast('Akun YouTube berhasil terhubung!'); history.replaceState(null, '', '/dashboard#pengaturan'); }
  else if (qs.get('yt') === 'err') { setBanner('error', qs.get('msg') || 'Gagal menghubungkan YouTube.'); history.replaceState(null, '', '/dashboard#pengaturan'); }

  document.querySelectorAll('.nav-item').forEach((n) => n.classList.toggle('active', n.dataset.view === currentView));
  updateThemeIcon();
  updateClock();
  setInterval(updateClock, 15000);
  setInterval(() => {
    if (!timerRunning) return;
    if (timerRemaining > 0) { timerRemaining--; updateTimerDOM(); }
    else { timerRunning = false; toast('Sesi timer selesai!'); updateTimerDOM(); }
  }, 1000);

  loadState(true);
  setInterval(() => loadState(false), 2500);
})();
