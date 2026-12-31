// Sin Studio 21 v2 — Dashboard Utama Bertema Kantor Tropis untuk Pemula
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
  const VIEWS = new Set(['beranda', 'ide', 'naskah', 'produksi', 'periksa', 'unggah', 'kalender', 'performa', 'pengaturan', 'panduan']);

  let state = null;
  let currentView = readHashView();
  let scriptTab = 'naskah';
  let lastRenderSig = '';
  let toastTimer = null;

  function readHashView() {
    const raw = (location.hash || '').replace(/^#/, '').split('?')[0];
    return VIEWS.has(raw) ? raw : 'beranda';
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function btn(label, className, onClick) {
    const b = el('button', 'btn' + (className ? ' ' + className : ''), label);
    b.type = 'button';
    if (onClick) b.onclick = onClick;
    return b;
  }

  function showHelp(title, body) {
    const b = el('button', 'help-tip', '?');
    b.type = 'button';
    b.setAttribute('aria-label', 'Penjelasan: ' + title);
    b.onclick = () => {
      document.getElementById('helpModalTitle').textContent = title;
      document.getElementById('helpModalBody').textContent = body;
      document.getElementById('helpModal').showModal();
    };
    return b;
  }

  function field(labelText, control, hintText) {
    const wrap = el('div', 'field');
    const lbl = el('label', '', labelText);
    wrap.append(lbl, control);
    if (hintText) wrap.append(el('small', '', hintText));
    return wrap;
  }

  function toast(msg, isError) {
    const box = document.getElementById('toast');
    box.textContent = msg;
    box.className = 'toast' + (isError ? ' error' : '');
    box.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      box.hidden = true;
    }, isError ? 5200 : 3400);
  }

  function setBanner(kind, msg) {
    const b = document.getElementById('globalBanner');
    if (!msg) {
      b.hidden = true;
      b.replaceChildren();
      return;
    }
    b.hidden = false;
    b.className = 'banner ' + kind;
    b.replaceChildren(el('div', '', msg));
    const close = btn('Tutup', 'btn-sm', () => setBanner('', ''));
    b.append(close);
  }

  function setView(view) {
    if (!VIEWS.has(view)) view = 'beranda';
    currentView = view;
    if (location.hash.replace(/^#/, '') !== view) {
      history.replaceState(null, '', '#' + view);
    }
    document.querySelectorAll('.nav-item').forEach((n) => {
      n.classList.toggle('active', n.dataset.view === view);
    });
    document.getElementById('sidebar').classList.remove('mobile-open');
    document.getElementById('sidebarBackdrop').classList.remove('open');
    renderView(true);
    window.scrollTo({ top: 0, behavior: 'auto' });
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
      const resp = await fetch('/api/upload', {
        method: 'POST',
        headers,
        body: file,
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        toast(data.error || 'Gagal mengunggah file.', true);
        return false;
      }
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
    const active = document.activeElement;
    if (!active) return false;
    return active.matches('#viewRoot input, #viewRoot textarea, #viewRoot select');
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
        currentView,
        scriptTab,
        next.id,
        next.revision,
        next.stage,
        next.render_job && next.render_job.status,
        next.render_job && next.render_job.progress,
        next.upload_job && next.upload_job.status,
        next.upload_job && next.upload_job.progress,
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
          renderView(false);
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
      for (const w of state.works) {
        sel.add(new Option(`${w.code} · ${w.title}`, String(w.id), false, w.id === state.id));
      }
    }
    const pill = document.getElementById('topStagePill');
    pill.textContent = `${state.code} · v${state.current_version} · ${STAGE_LABELS[state.stage] || state.stage}`;
    pill.className = 'stage-pill ' + state.stage;

    const missed = (state.summary_stats && state.summary_stats.missed_schedules) || 0;
    const badge = document.getElementById('navMissedBadge');
    badge.hidden = missed === 0;
    badge.textContent = String(missed);
  }

  function nextActionInfo(s) {
    if (s.stage === 'revision') {
      return {
        eyebrow: 'Langkah berikutnya · ' + s.code,
        title: 'Lengkapi naskah 6 adegan & bukti nyata',
        desc: 'Tulis hook yang kuat, isi bukti uji agar aman monetisasi, lalu ajukan untuk ditinjau. Anda juga bisa meminta bantuan agen Muse gratis.',
        cta: 'Tulis Naskah & SEO',
        view: 'naskah',
      };
    }
    if (s.stage === 'review') {
      return {
        eyebrow: 'Persetujuan 1 · ' + s.code,
        title: 'Tinjau & setujui naskah sebelum dibuat video',
        desc: 'Baca ulang semua klaim, angka, dan bukti. Klik "Setujui Naskah" bila sudah akurat, atau minta revisi jika ada yang kurang tepat.',
        cta: 'Periksa & Setujui Naskah',
        view: 'naskah',
      };
    }
    if (s.stage === 'approved') {
      return {
        eyebrow: 'Langkah berikutnya · ' + s.code,
        title: 'Ubah naskah menjadi video YouTube Shorts 1080p',
        desc: 'Pilih suara AI Indonesia (Ardi/Gadis) atau unggah rekaman sendiri, tambahkan screenshot bukti bila ada, lalu tekan tombol Buat Video.',
        cta: 'Buat Video Sekarang',
        view: 'produksi',
      };
    }
    if (s.stage === 'rendered') {
      return {
        eyebrow: 'Persetujuan 2 · ' + s.code,
        title: 'Tonton hasil video & periksa 6 adegannya',
        desc: 'Pastikan suara jelas, takarir terbaca, dan tidak ada data pribadi yang bocor. Setelah 6 adegan lulus, paket siap diunggah dibuat.',
        cta: 'Tonton & Periksa Video',
        view: 'periksa',
      };
    }
    if (s.publications && s.publications.length) {
      return {
        eyebrow: 'Sudah tayang · ' + s.code,
        title: 'Pantau performa 24 jam & 7 hari',
        desc: 'Video sudah tercatat tayang. Ambil statistik dari YouTube atau catat angka Shorts Studio untuk mengevaluasi eksperimen berikutnya.',
        cta: 'Lihat Performa',
        view: 'performa',
      };
    }
    return {
      eyebrow: 'Siap tayang · ' + s.code,
      title: 'Unggah video ke YouTube',
      desc: 'Paket lengkap (MP4 1080p, cover PNG, SRT, metadata SEO) sudah siap. Unggah otomatis lewat YouTube API atau salin-tempel manual.',
      cta: 'Buka Halaman Unggah',
      view: 'unggah',
    };
  }

  function stepStatuses(s) {
    const hasPub = s.publications && s.publications.length > 0;
    const hasMet = s.metrics && s.metrics.length > 0;
    const idx = hasMet
      ? 7
      : hasPub
        ? 6
        : s.stage === 'ready'
          ? 5
          : s.stage === 'rendered'
            ? 4
            : s.stage === 'approved'
              ? 3
              : s.stage === 'review'
                ? 2
                : 1;
    return [
      { n: 1, label: 'Ide', view: 'ide', st: 'done' },
      { n: 2, label: 'Naskah', view: 'naskah', st: idx >= 2 ? 'done' : 'current' },
      { n: 3, label: 'Setuju 1', view: 'naskah', st: idx >= 3 ? 'done' : idx === 2 ? 'current' : '' },
      { n: 4, label: 'Video', view: 'produksi', st: idx >= 4 ? 'done' : idx === 3 ? 'current' : '' },
      { n: 5, label: 'Cek QC', view: 'periksa', st: idx >= 5 ? 'done' : idx === 4 ? 'current' : '' },
      { n: 6, label: 'Unggah', view: 'unggah', st: idx >= 6 ? 'done' : idx === 5 ? 'current' : '' },
      { n: 7, label: 'Evaluasi', view: 'performa', st: idx >= 7 ? 'done' : idx === 6 ? 'current' : '' },
    ];
  }

  function renderHome(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Sin Studio 21 · Mode Kantor Tropis'),
      el('h1', '', 'Hari ini'),
      el('p', '', 'Ikuti satu langkah besar di kotak hijau di bawah. Anda tidak perlu menghafal istilah teknis.')
    );
    root.append(head);

    const next = nextActionInfo(state);
    const hero = el('section', 'hero-next');
    const heroText = el('div');
    heroText.append(el('small', '', next.eyebrow), el('h2', '', next.title), el('p', '', next.desc));
    const heroBtns = el('div', 'hero-actions');
    heroBtns.append(
      btn(next.cta, 'btn-accent', () => setView(next.view)),
      btn('+ Ide Baru', 'btn', () => setView('ide'))
    );
    hero.append(heroText, heroBtns);
    root.append(hero);

    // 7-step stepper
    const stepper = el('div', 'stepper');
    stepper.setAttribute('role', 'navigation');
    stepper.setAttribute('aria-label', 'Progres 7 langkah');
    for (const st of stepStatuses(state)) {
      const sb = el('button', 'step-btn ' + st.st);
      sb.type = 'button';
      sb.append(el('span', 'step-num', st.st === 'done' ? '✓' : String(st.n)), el('span', '', st.label));
      sb.onclick = () => setView(st.view);
      stepper.append(sb);
    }
    root.append(stepper);

    // KPIs
    const kpis = state.summary_stats || {};
    const kgrid = el('div', 'kpi-grid');
    for (const [label, val, foot] of [
      ['Total Karya', kpis.total_works || 0, 'Video yang dikelola'],
      ['Siap Unggah', kpis.ready_count || 0, 'Lulus QC 6 adegan'],
      ['Sudah Tayang', kpis.published_count || 0, 'URL terverifikasi'],
      ['Total Tayangan', kpis.total_views || 0, 'Dari semua metrik'],
    ]) {
      const kc = el('div', 'kpi-card');
      kc.append(el('small', '', label), el('div', 'kpi-value', Number(val).toLocaleString('id-ID')), el('div', 'kpi-foot', foot));
      kgrid.append(kc);
    }
    root.append(kgrid);

    if (kpis.missed_schedules > 0) {
      const alert = el('div', 'banner warn');
      alert.append(el('div', '', `Ada ${kpis.missed_schedules} jadwal tayang yang sudah lewat dan perlu dicek.`));
      alert.append(btn('Buka Kalender', 'btn-sm', () => setView('kalender')));
      root.append(alert);
    }

    const cols = el('div', 'grid-2');

    // Works list
    const worksCard = el('section', 'card');
    worksCard.append(el('h2', '', 'Daftar Progres Karya'));
    for (const w of state.works) {
      const row = el('div', 'item-row');
      const main = el('div', 'item-main');
      main.append(el('strong', '', `${w.code} · ${w.title}`), el('small', '', STAGE_LABELS[w.stage] || w.stage));
      const pw = el('div', 'progress-wrap');
      pw.style.marginTop = '6px';
      const pb = el('div', 'progress-bar');
      pb.style.width = (w.progress || 20) + '%';
      pw.append(pb);
      main.append(pw);
      const openBtn = btn(w.id === state.id ? 'Aktif' : 'Buka', w.id === state.id ? 'btn-primary btn-sm' : 'btn-sm', async () => {
        if (w.id !== state.id) await apiAction('activate', { target: w.id });
        setView(nextActionInfo(state).view);
      });
      row.append(main, openBtn);
      worksCard.append(row);
    }
    cols.append(worksCard);

    // Recent events
    const actCard = el('section', 'card');
    actCard.append(el('h2', '', 'Aktivitas Terbaru'));
    const evs = state.events || [];
    if (!evs.length) {
      actCard.append(el('p', 'card-sub', 'Belum ada aktivitas tercatat. Mulai dari memilih ide atau menulis naskah.'));
    } else {
      for (const ev of evs.slice(0, 7)) {
        const row = el('div', 'item-row');
        const main = el('div', 'item-main');
        main.append(el('strong', '', `${ev.code || 'Studio'} · ${ev.detail}`), el('small', '', String(ev.created || '').replace('T', ' ').slice(0, 16)));
        row.append(main);
        actCard.append(row);
      }
    }
    cols.append(actCard);
    root.append(cols);
  }

  function renderScript(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Langkah 2 & 3 dari 7'),
      el('h1', '', 'Naskah, Bukti & SEO YouTube'),
      el('p', '', 'Lengkapi 6 adegan singkat, catat bukti nyata, lalu setujui naskah (Persetujuan 1) sebelum membuat video.')
    );
    root.append(head);

    const tabs = el('div', 'tabs');
    for (const [key, label] of [
      ['naskah', 'Naskah & Bukti'],
      ['seo', 'Judul, Hook & SEO'],
      ['ai', 'Bantuan AI (Muse / ChatGPT / Gemini)'],
    ]) {
      const tb = el('button', 'tab-btn' + (scriptTab === key ? ' active' : ''), label);
      tb.type = 'button';
      tb.onclick = () => {
        scriptTab = key;
        renderScript(root);
      };
      tabs.append(tb);
    }
    root.append(tabs);

    const seo = state.seo || {};

    if (scriptTab === 'ai') {
      const card = el('section', 'card');
      card.append(
        el('h2', '', 'Minta Bantuan Muse / ChatGPT / Gemini untuk Naskah & SEO'),
        el('p', 'card-sub', 'Salin prompt naskah ini ke agen Muse (Meta AI), ChatGPT, atau Gemini. Tempel balik JSON-nya agar otomatis mengisi 6 adegan, 3 pilihan hook, judul SEO, deskripsi, dan hashtag.')
      );
      const pBox = el('textarea', 'code-box');
      pBox.readOnly = true;
      pBox.rows = 8;
      pBox.value = 'Memuat prompt naskah…';
      fetch('/api/prompts', { cache: 'no-store' })
        .then((r) => r.json())
        .then((d) => {
          pBox.value = d.script || '';
        });
      card.append(field('1. Prompt Naskah 6 Adegan + SEO', pBox));

      const row = el('div', 'btn-row');
      row.append(
        btn('Salin Prompt Naskah', 'btn-primary', async () => {
          try {
            await navigator.clipboard.writeText(pBox.value);
            toast('Prompt naskah tersalin! Tempel ke Muse / ChatGPT / Gemini.');
          } catch {
            pBox.select();
            toast('Tekan Ctrl+C untuk menyalin.');
          }
        }),
        btn('Salin Prompt Review / Audit', '', async () => {
          const r = await fetch('/api/prompts', { cache: 'no-store' });
          const d = await r.json();
          try {
            await navigator.clipboard.writeText(d.review || '');
            toast('Prompt audit naskah tersalin!');
          } catch {
            pBox.value = d.review || '';
            pBox.select();
          }
        })
      );
      card.append(row);

      const hr = el('hr');
      hr.style.cssText = 'border:0;border-top:1px solid var(--line);margin:20px 0';
      card.append(hr);

      const inBox = el('textarea', 'code-box');
      inBox.rows = 8;
      inBox.placeholder = '{"hooks": [...], "scenes": [6 kalimat], "seo_title": "...", "description": "...", "hashtags": "#Shorts ...", "tags": [...]}';
      card.append(field('2. Tempel hasil JSON naskah dari AI di sini', inBox, 'Hasil akan masuk sebagai draf revisi dan TIDAK otomatis disetujui.'));

      card.append(
        btn('Terapkan ke Draf & SEO', 'btn-accent', async () => {
          if (!inBox.value.trim()) {
            toast('Tempel hasil JSON terlebih dahulu.', true);
            return;
          }
          const ok = await apiAction('apply_ai_draft', { payload: inBox.value });
          if (ok) {
            inBox.value = '';
            scriptTab = 'naskah';
            toast('Draf AI berhasil diterapkan! Periksa kembali fakta & buktinya.');
          }
        })
      );
      root.append(card);
      return;
    }

    if (scriptTab === 'seo') {
      const card = el('section', 'card');
      const h2 = el('h2', '', 'Metadata SEO YouTube Shorts');
      h2.append(showHelp('Kenapa SEO penting?', 'Judul yang jelas (≤60 karakter) dan deskripsi kaya kata kunci membantu YouTube memahami topik video Anda dan menampilkannya di pencarian.'));
      card.append(h2, el('p', 'card-sub', 'Disimpan bersama karya dan otomatis masuk ke file youtube.txt serta unggahan API.'));

      const serSel = el('select');
      for (const s of ['Langsung Beres', 'Saya Uji', 'IT di Baliknya']) {
        serSel.add(new Option(s, s, false, (seo.series || 'Langsung Beres') === s));
      }
      card.append(field('Seri Channel', serSel));

      const titleIn = el('input');
      titleIn.type = 'text';
      titleIn.maxLength = 100;
      titleIn.value = seo.seo_title || state.title;
      const counter = el('span', 'char-counter ok');
      const updateCounter = () => {
        const len = titleIn.value.length;
        counter.textContent = `${len}/100` + (len <= 60 ? ' (ideal)' : len <= 100 ? ' (agak panjang)' : ' (terlalu panjang)');
        counter.className = 'char-counter ' + (len <= 60 ? 'ok' : len <= 100 ? 'warn' : 'over');
      };
      titleIn.oninput = updateCounter;
      updateCounter();
      const tWrap = el('div', 'field');
      const tLbl = el('label', '', 'Judul Video YouTube ');
      tLbl.append(counter);
      tWrap.append(tLbl, titleIn, el('small', '', 'Saran senior YouTube: ≤60 karakter agar tidak terpotong di layar HP.'));
      card.append(tWrap);

      const hooksArr = Array.isArray(seo.hooks) ? seo.hooks.slice(0, 3) : [];
      while (hooksArr.length < 3) hooksArr.push('');
      const hookInputs = hooksArr.map((val, idx) => {
        const hi = el('input');
        hi.type = 'text';
        hi.value = val;
        hi.placeholder = `Variasi Hook ${idx + 1} (kalimat pembuka 3 detik pertama)`;
        return hi;
      });
      const hGrid = el('div', 'grid-3');
      hookInputs.forEach((hi, i) => hGrid.append(field('Pilihan Hook ' + (i + 1), hi)));
      card.append(hGrid);

      const descIn = el('textarea');
      descIn.rows = 4;
      descIn.value = seo.description || '';
      card.append(field('Deskripsi Video', descIn, 'Jelaskan ringkas masalah yang diselesaikan dan sumber uji Anda.'));

      const g2 = el('div', 'grid-2');
      const hashIn = el('input');
      hashIn.type = 'text';
      hashIn.value = seo.hashtags || '#Shorts #Teknologi #TipsIT';
      g2.append(field('Hashtag (wajib #Shorts)', hashIn));
      const tagsIn = el('input');
      tagsIn.type = 'text';
      tagsIn.value = seo.tags || '';
      g2.append(field('Tag kata kunci (pisahkan koma)', tagsIn));
      card.append(g2);

      const privSel = el('select');
      for (const [val, lbl] of [
        ['private', 'Privat (aman untuk cek dulu)'],
        ['unlisted', 'Tidak Publik'],
        ['scheduled', 'Terjadwal'],
        ['public', 'Publik'],
      ]) {
        privSel.add(new Option(lbl, val, false, (seo.privacy_default || 'private') === val));
      }
      card.append(field('Visibilitas Bawaan saat Unggah API', privSel));

      card.append(
        btn('Simpan Metadata SEO', 'btn-primary', async () => {
          const ok = await apiAction('update_seo', {
            series: serSel.value,
            seo_title: titleIn.value.trim(),
            description: descIn.value,
            hashtags: hashIn.value,
            tags: tagsIn.value,
            hooks: hookInputs.map((i) => i.value.trim()).filter(Boolean),
            privacy_default: privSel.value,
          });
          if (ok) toast('Metadata SEO tersimpan!');
        })
      );
      root.append(card);
      return;
    }

    // Default tab: Naskah & Bukti
    const card = el('section', 'card');
    card.append(el('h2', '', `${state.code} · ${state.title}`));

    if (state.stage === 'revision') {
      card.append(
        el('div', 'banner info', 'Anda sedang dalam tahap Draf/Revisi. Edit 6 adegan di bawah dan ganti catatan "Belum diverifikasi" dengan hasil uji nyata Anda.')
      );
      const sceneLines = (state.scenes || []).map((s) => s.text);
      while (sceneLines.length < 6) sceneLines.push('');
      const sceneInputs = [];
      const sGrid = el('div', 'scene-grid');
      SCENE_ROLES.forEach(([key, lbl, hint], idx) => {
        const box = el('div', 'scene-card');
        const headRow = el('div', 'scene-head');
        headRow.append(el('strong', '', lbl));
        box.append(headRow);
        const ta = el('textarea');
        ta.rows = 3;
        ta.value = sceneLines[idx] || '';
        ta.placeholder = hint;
        sceneInputs.push(ta);
        box.append(ta, el('small', 'hint', hint));
        sGrid.append(box);
      });
      card.append(sGrid);

      const proofIn = el('textarea');
      proofIn.rows = 4;
      proofIn.style.marginTop = '8px';
      proofIn.value = state.proof || '';
      const pf = field('Bukti & Sumber yang Benar-benar Anda Cek', proofIn, 'Contoh: Uji di Windows 11, dua CSV 220 KB menghasilkan ZIP 20 KB vs 1,1 KB.');
      pf.style.marginTop = '16px';
      card.append(pf);

      const joinScript = () =>
        sceneInputs
          .map((t) => t.value.trim())
          .filter(Boolean)
          .join('\n');

      const row = el('div', 'btn-row');
      row.append(
        btn('Simpan Draf Dulu', '', async () => {
          const ok = await apiAction('save_draft', { script: joinScript(), proof: proofIn.value });
          if (ok) toast('Draf tersimpan.');
        }),
        btn('Ajukan untuk Ditinjau (Ke Persetujuan 1)', 'btn-primary', async () => {
          const ok = await apiAction('submit', { script: joinScript(), proof: proofIn.value });
          if (ok) toast('Naskah diajukan! Silakan baca ulang lalu klik Setujui Naskah.');
        })
      );
      card.append(row);
    } else if (state.stage === 'review') {
      card.append(
        el('div', 'banner warn', 'Persetujuan 1: Periksa setiap adegan dan bukti di bawah. Kalau sudah akurat dan tidak ada klaim kosong, tekan "Setujui Naskah".')
      );
      const sGrid = el('div', 'scene-grid');
      (state.scenes || []).forEach((s, idx) => {
        const sc = el('div', 'scene-card');
        sc.append(el('strong', '', (SCENE_ROLES[idx] || [s.scene_key, s.scene_key])[1]), el('p', '', s.text));
        sGrid.append(sc);
      });
      card.append(sGrid);

      const proofBox = el('div', 'card');
      proofBox.style.cssText = 'background:var(--surface-soft);box-shadow:none;margin-top:16px';
      proofBox.append(el('h3', '', 'Bukti & Sumber'), el('p', '', state.proof));
      card.append(proofBox);

      const reasonIn = el('textarea');
      reasonIn.rows = 2;
      reasonIn.placeholder = 'Contoh: Angka perbandingan di Adegan 4 perlu diperiksa ulang.';
      card.append(field('Jika perlu perbaikan, tulis alasan revisi:', reasonIn));

      const row = el('div', 'btn-row');
      row.append(
        btn('Minta Revisi', 'btn-danger', async () => {
          if (!reasonIn.value.trim()) {
            toast('Tulis dulu alasan revisi agar jelas bagian mana yang diubah.', true);
            return;
          }
          const ok = await apiAction('revise', { reason: reasonIn.value.trim() });
          if (ok) toast('Naskah dikembalikan ke mode edit revisi.');
        }),
        btn('Setujui Naskah (Lanjut Buat Video)', 'btn-primary', async () => {
          const ok = await apiAction('approve', {});
          if (ok) {
            toast('Naskah disetujui! Lanjut ke Produksi Video.');
            setView('produksi');
          }
        })
      );
      card.append(row);
    } else {
      card.append(el('div', 'banner success', `Naskah v${state.current_version} sudah disetujui.`));
      const sGrid = el('div', 'scene-grid');
      (state.scenes || []).forEach((s, idx) => {
        const sc = el('div', 'scene-card');
        sc.append(el('strong', '', (SCENE_ROLES[idx] || [s.scene_key, s.scene_key])[1]), el('p', '', s.text));
        sGrid.append(sc);
      });
      card.append(sGrid);
      const row = el('div', 'btn-row');
      row.append(
        btn('Ke Produksi Video', 'btn-primary', () => setView('produksi')),
        btn('Kembalikan ke Revisi Naskah', 'btn-danger', async () => {
          const ok = await apiAction('reopen_revision', { reason: 'Mengubah naskah dari halaman Naskah.' });
          if (ok) toast('Naskah dibuka kembali untuk diedit.');
        })
      );
      card.append(row);
    }

    if (state.decisions && state.decisions.length) {
      card.append(el('h3', '', 'Riwayat Keputusan'));
      for (const d of state.decisions.slice(0, 6)) {
        const row = el('div', 'item-row');
        row.append(el('div', 'item-main', `${d.decision.toUpperCase()} · v${d.version}${d.reason ? ' — ' + d.reason : ''}`));
        row.append(el('small', '', String(d.created || '').slice(0, 16)));
        card.append(row);
      }
    }
    root.append(card);
  }

  function renderProduction(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Langkah 4 dari 7'),
      el('h1', '', 'Produksi Video YouTube Shorts'),
      el('p', '', 'Atur suara narasi bahasa Indonesia, musik latar, gambar bukti per adegan, lalu render video 1080×1920 di latar belakang.')
    );
    root.append(head);

    if (!['approved', 'rendered'].includes(state.stage)) {
      const box = el('div', 'banner warn');
      box.append(el('div', '', state.stage === 'ready'
        ? 'Paket sudah jadi. Jika ingin render ulang, buka kembali untuk revisi atau langsung ke halaman Unggah.'
        : 'Setujui naskah terlebih dahulu (Persetujuan 1) sebelum membuat video.'));
      box.append(btn(state.stage === 'ready' ? 'Ke Halaman Unggah' : 'Buka Naskah', 'btn-primary btn-sm', () => setView(state.stage === 'ready' ? 'unggah' : 'naskah')));
      root.append(box);
      return;
    }

    const prod = state.production || {};
    const job = state.render_job;

    // Live job status card
    if (job && ['queued', 'running'].includes(job.status)) {
      const jCard = el('section', 'card');
      jCard.append(el('h2', '', 'Sedang Membuat Video…'));
      const txt = el('p', 'card-sub', job.step || 'Memproses…');
      txt.id = 'liveProgressText';
      const pw = el('div', 'progress-wrap');
      const pb = el('div', 'progress-bar');
      pb.id = 'liveProgressBar';
      pb.style.width = (job.progress || 5) + '%';
      pw.append(pb);
      jCard.append(txt, pw, el('small', 'hint', 'Anda boleh membuka menu lain. Render berjalan di latar belakang.'));
      root.append(jCard);
    } else if (job && job.status === 'failed') {
      root.append(el('div', 'banner error', 'Render terakhir gagal: ' + (job.error || 'Periksa pengaturan suara/FFmpeg.')));
    } else if (job && job.status === 'interrupted') {
      root.append(el('div', 'banner warn', job.error || 'Render sebelumnya terputus saat server dimatikan.'));
    } else if (job && job.status === 'completed' && state.stage === 'rendered') {
      const done = el('div', 'banner success');
      const msg = (job.result && job.result.warnings && job.result.warnings.length)
        ? 'Video selesai dibuat! Catatan: ' + job.result.warnings.join(' ')
        : 'Video selesai dibuat! Lanjutkan menonton dan memeriksa 6 adegan.';
      done.append(el('div', '', msg), btn('Periksa Video (QC)', 'btn-primary btn-sm', () => setView('periksa')));
      root.append(done);
    }

    // Voiceover settings
    const vCard = el('section', 'card');
    const vh = el('h2', '', '1. Suara Narasi (Voiceover)');
    vh.append(showHelp('Kenapa suara penting?', 'Video Shorts tanpa suara memiliki retensi rendah dan berisiko ditolak monetisasi YouTube (konten berulang/massal). Pilih suara AI Indonesia gratis atau unggah rekaman suara Anda sendiri.'));
    vCard.append(vh);

    let selectedMode = prod.voice_mode || 'edge_tts';
    const modeCards = el('div', 'radio-cards');
    const modeDefs = [
      ['edge_tts', 'Suara AI Indonesia (Gratis)', 'Memakai edge-tts (Ardi / Gadis). Perlu internet.'],
      ['upload', 'Unggah Rekaman Sendiri', 'Kualitas paling natural & aman monetisasi (MP3/WAV).'],
      ['silent', 'Tanpa Suara (Uji Cepat)', 'Hanya untuk tes layout; jangan dipakai rilis utama.'],
    ];
    const aiOptsBox = el('div');
    const upOptsBox = el('div');
    const syncModeBoxes = () => {
      aiOptsBox.hidden = selectedMode !== 'edge_tts';
      upOptsBox.hidden = selectedMode !== 'upload';
    };
    const saveProd = async (patch) => {
      return apiAction('set_production', {
        voice_mode: selectedMode,
        voice_name: voiceSel.value,
        voice_rate: rateSel.value,
        bgm_volume: Number(bgmVol.value) / 100,
        burn_captions: capChk.checked,
        motion: motChk.checked,
        resolution: resSel.value,
        ...(patch || {}),
      });
    };

    for (const [key, title, desc] of modeDefs) {
      const rc = el('div', 'radio-card' + (selectedMode === key ? ' selected' : ''));
      rc.setAttribute('role', 'button');
      rc.tabIndex = 0;
      rc.append(el('strong', '', title), el('small', '', desc));
      rc.onclick = () => {
        selectedMode = key;
        modeCards.querySelectorAll('.radio-card').forEach((c) => c.classList.remove('selected'));
        rc.classList.add('selected');
        syncModeBoxes();
      };
      modeCards.append(rc);
    }
    vCard.append(modeCards);

    // AI voice controls
    const gAi = el('div', 'grid-2');
    const voiceSel = el('select');
    for (const vo of state.voice_options || []) {
      voiceSel.add(new Option(vo.label, vo.id, false, prod.voice_name === vo.id));
    }
    gAi.append(field('Pilih Suara Indonesia', voiceSel));
    const rateSel = el('select');
    for (const [val, lbl] of [['-10%', 'Lebih pelan (-10%)'], ['+0%', 'Normal'], ['+10%', 'Lebih cepat (+10%)'], ['+20%', 'Enerjik (+20%)']]) {
      rateSel.add(new Option(lbl, val, false, (prod.voice_rate || '+0%') === val));
    }
    gAi.append(field('Kecepatan Bicara', rateSel));
    aiOptsBox.append(gAi);
    const previewAudio = el('audio');
    previewAudio.controls = true;
    previewAudio.style.cssText = 'width:100%;margin-top:8px;display:none';
    const previewBtn = btn('Dengar Contoh Suara', 'btn-sm', () => {
      previewAudio.src = '/api/voice-preview?voice=' + encodeURIComponent(voiceSel.value) + '&t=' + Date.now();
      previewAudio.style.display = 'block';
      previewAudio.play().catch(() => {});
    });
    aiOptsBox.append(previewBtn, previewAudio);
    if (!state.system.tts_ok) {
      aiOptsBox.append(el('div', 'banner warn', 'Paket edge-tts belum terpasang. Jalankan Siapkan Studio.cmd atau pilih unggah rekaman sendiri.'));
    }

    // Upload voice controls
    if (prod.audio_file) {
      const hasA = el('div', 'banner success');
      hasA.append(el('span', '', 'Rekaman aktif: ' + prod.audio_file));
      hasA.append(btn('Hapus', 'btn-danger btn-sm', () => saveProd({ clear_audio: true })));
      upOptsBox.append(hasA);
    }
    const voiceFileIn = el('input');
    voiceFileIn.type = 'file';
    voiceFileIn.accept = '.mp3,.wav,.m4a,.ogg';
    voiceFileIn.onchange = async () => {
      if (!voiceFileIn.files[0]) return;
      const res = await uploadFile('voice', voiceFileIn.files[0]);
      if (res) toast(`Rekaman suara diunggah (${res.duration} detik).`);
    };
    upOptsBox.append(field('Unggah file rekaman suara (MP3 / WAV / M4A)', voiceFileIn, 'Durasi tiap adegan akan otomatis mengikuti panjang rekaman Anda.'));

    syncModeBoxes();
    vCard.append(aiOptsBox, upOptsBox);
    root.append(vCard);

    // BGM & Visual Options
    const oCard = el('section', 'card');
    oCard.append(el('h2', '', '2. Musik Latar & Kualitas Video'));
    const bgmFileIn = el('input');
    bgmFileIn.type = 'file';
    bgmFileIn.accept = '.mp3,.wav,.m4a,.ogg';
    bgmFileIn.onchange = async () => {
      if (!bgmFileIn.files[0]) return;
      const res = await uploadFile('bgm', bgmFileIn.files[0]);
      if (res) toast('Musik latar berhasil diunggah!');
    };
    if (prod.bgm_file) {
      const hasB = el('div', 'banner info');
      hasB.append(el('span', '', 'Musik latar aktif: ' + prod.bgm_file));
      hasB.append(btn('Hapus BGM', 'btn-danger btn-sm', () => saveProd({ clear_bgm: true })));
      oCard.append(hasB);
    }
    oCard.append(field('Musik latar opsional (file bebas hak cipta milik Anda)', bgmFileIn));

    const bgmVol = el('input');
    bgmVol.type = 'range';
    bgmVol.min = '5';
    bgmVol.max = '35';
    bgmVol.value = String(Math.round((prod.bgm_volume || 0.14) * 100));
    const volLbl = el('span', '', bgmVol.value + '%');
    bgmVol.oninput = () => {
      volLbl.textContent = bgmVol.value + '%';
    };
    const vWrap = el('div', 'field');
    const vl = el('label', '', 'Volume Musik Latar: ');
    vl.append(volLbl);
    vWrap.append(vl, bgmVol, el('small', '', 'Saran: 10%–18% agar suara narasi tetap paling jelas.'));
    oCard.append(vWrap);

    const gVid = el('div', 'grid-2');
    const resSel = el('select');
    resSel.add(new Option('1080×1920 Full HD (Disarankan YouTube)', '1080p', false, (prod.resolution || '1080p') === '1080p'));
    resSel.add(new Option('720×1280 HD (Render lebih cepat)', '720p', false, prod.resolution === '720p'));
    gVid.append(field('Resolusi Video', resSel));
    oCard.append(gVid);

    const capChk = el('input');
    capChk.type = 'checkbox';
    capChk.checked = prod.burn_captions !== false;
    const capRow = el('label', 'check-row');
    capRow.append(capChk, el('span', '', 'Tampilkan takarir besar di dalam video (gaya YouTube Shorts)'));
    oCard.append(capRow);

    const motChk = el('input');
    motChk.type = 'checkbox';
    motChk.checked = prod.motion !== false;
    const motRow = el('label', 'check-row');
    motRow.append(motChk, el('span', '', 'Aktifkan gerak zoom halus agar visual tidak kaku'));
    oCard.append(motRow);
    root.append(oCard);

    // Optional scene proof images
    const imgCard = el('section', 'card');
    imgCard.append(
      el('h2', '', '3. Gambar Bukti / Screenshot per Adegan (Opsional)'),
      el('p', 'card-sub', 'Tambahkan screenshot asli atau grafik hasil uji di adegan mana pun agar video lebih meyakinkan dan aman dari kebijakan konten berulang YPP.')
    );
    const sGrid = el('div', 'scene-grid');
    const sceneImgs = prod.scene_images || {};
    (state.scenes || []).forEach((sc) => {
      const box = el('div', 'scene-card');
      box.append(el('strong', '', sc.scene_key));
      if (sceneImgs[sc.scene_key]) {
        const im = el('img', 'scene-thumb');
        im.src = '/assets/' + encodeURIComponent(sceneImgs[sc.scene_key]);
        im.alt = 'Bukti ' + sc.scene_key;
        box.append(im);
      }
      box.append(el('p', '', sc.text.slice(0, 80) + (sc.text.length > 80 ? '…' : '')));
      const fIn = el('input');
      fIn.type = 'file';
      fIn.accept = '.png,.jpg,.jpeg,.webp';
      fIn.onchange = async () => {
        if (!fIn.files[0]) return;
        const ok = await uploadFile('scene_image', fIn.files[0], sc.scene_key);
        if (ok) toast(`Gambar bukti ${sc.scene_key} diunggah!`);
      };
      box.append(fIn);
      if (sceneImgs[sc.scene_key]) {
        box.append(btn('Hapus Gambar', 'btn-sm btn-danger', () => saveProd({ clear_scene_image: sc.scene_key })));
      }
      sGrid.append(box);
    });
    imgCard.append(sGrid);
    root.append(imgCard);

    // Action bar
    const actCard = el('section', 'card');
    const isBusy = job && ['queued', 'running'].includes(job.status);
    const row = el('div', 'btn-row');
    row.style.marginTop = '0';
    row.append(
      btn('Simpan Pengaturan', '', async () => {
        const ok = await saveProd();
        if (ok) toast('Pengaturan produksi disimpan.');
      }),
      btn(state.stage === 'rendered' ? 'Render Ulang Video' : 'Buat Video Sekarang (Render)', 'btn-primary', async () => {
        const saved = await saveProd();
        if (!saved) return;
        const started = await apiAction('start_render', {});
        if (started) toast('Render dimulai di latar belakang. Tunggu sampai 100%.');
      }),
      btn('Kembalikan ke Revisi Naskah', 'btn-danger', async () => {
        const ok = await apiAction('reopen_revision', { reason: 'Perbaikan naskah sebelum render.' });
        if (ok) {
          toast('Karya kembali ke mode edit naskah.');
          setView('naskah');
        }
      })
    );
    if (isBusy) row.querySelectorAll('button')[1].disabled = true;
    actCard.append(row);
    root.append(actCard);
  }

  function renderQC(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Langkah 5 dari 7 · Persetujuan 2'),
      el('h1', '', 'Periksa Hasil Video (QC)'),
      el('p', '', 'Tonton video sampai selesai. Tandai tiap adegan "Lulus" bila suara, takarir, dan buktinya sudah tepat.')
    );
    root.append(head);

    if (!['rendered', 'ready'].includes(state.stage)) {
      const box = el('div', 'banner warn');
      box.append(el('div', '', 'Belum ada video yang siap diperiksa untuk versi ini.'));
      box.append(btn('Buka Produksi Video', 'btn-primary btn-sm', () => setView('produksi')));
      root.append(box);
      return;
    }

    const layout = el('div', 'qc-layout');

    // Left: Vertical video preview + specs
    const leftCard = el('section', 'card');
    const shell = el('div', 'video-shell');
    if (state.media) {
      const vid = el('video');
      vid.controls = true;
      vid.playsInline = true;
      vid.src = state.media + '?v=' + state.revision;
      shell.append(vid);
    } else {
      shell.append(el('span', '', 'Video belum tersedia'));
    }
    leftCard.append(shell);

    const info = state.media_info || {};
    const specs = el('div', 'btn-row');
    if (info.width) {
      const sPill = el('span', 'stage-pill approved', `${info.width}×${info.height} · ${info.duration}d`);
      const aPill = el('span', 'stage-pill ' + (info.has_audio ? 'approved' : 'missed'), info.has_audio ? 'Audio OK' : 'Tanpa Audio');
      specs.append(sPill, aPill);
    }
    leftCard.append(specs);
    if (info.duration > 60) {
      leftCard.append(el('div', 'banner warn', info.duration > 180
        ? 'Durasi melebihi 3 menit (batas Shorts). Persingkat naskah.'
        : 'Durasi di atas 60 detik. Untuk retensi terbaik, idealnya 30–55 detik.'));
    }
    if (state.media) {
      const dl = el('div', 'btn-row');
      const a1 = el('a', 'btn btn-sm', 'Unduh MP4');
      a1.href = state.media;
      a1.download = `${state.code}-v${state.current_version}.mp4`;
      const a2 = el('a', 'btn btn-sm', 'Unduh SRT');
      a2.href = state.media.replace(/\.mp4$/i, '.srt');
      a2.download = `${state.code}-v${state.current_version}.srt`;
      const a3 = el('a', 'btn btn-sm', 'Cover PNG');
      a3.href = state.media.replace(/\.mp4$/i, '.png');
      a3.download = `${state.code}-v${state.current_version}-cover.png`;
      dl.append(a1, a2, a3);
      leftCard.append(dl);
    }
    layout.append(leftCard);

    // Right: 6 scene checks + escape hatch + final approve
    const rightCol = el('div');
    const scCard = el('section', 'card');
    scCard.append(el('h2', '', 'Checklist 6 Adegan'));

    let failCount = 0;
    let passCount = 0;
    const sGrid = el('div', 'scene-grid');
    for (const s of state.scenes || []) {
      if (s.status === 'fail') failCount += 1;
      if (s.status === 'pass') passCount += 1;
      const box = el('div', 'scene-card ' + s.status);
      const sh = el('div', 'scene-head');
      const stLabel = { pass: 'Lulus', fail: 'Perlu Revisi', pending: 'Belum Dicek' }[s.status] || s.status;
      sh.append(el('strong', '', s.scene_key), el('span', 'stage-pill ' + (s.status === 'fail' ? 'missed' : s.status === 'pass' ? 'approved' : 'review'), stLabel));
      box.append(sh, el('p', '', s.text));
      const noteIn = el('input');
      noteIn.type = 'text';
      noteIn.placeholder = 'Catatan opsional…';
      noteIn.value = s.note || '';
      box.append(noteIn);
      const br = el('div', 'btn-row');
      br.append(
        btn('Lulus', 'btn-primary btn-sm', () => apiAction('qc_scene', { scene_key: s.scene_key, status: 'pass', note: noteIn.value.trim() || 'Diperiksa pemilik' })),
        btn('Perlu Revisi', 'btn-danger btn-sm', () => apiAction('qc_scene', { scene_key: s.scene_key, status: 'fail', note: noteIn.value.trim() || 'Perlu diperbaiki' }))
      );
      box.append(br);
      sGrid.append(box);
    }
    scCard.append(sGrid);

    if (failCount > 0) {
      const fixBox = el('div', 'banner warn');
      fixBox.style.marginTop = '16px';
      fixBox.append(el('div', '', `Ada ${failCount} adegan perlu diperbaiki. Pilih: ubah naskah atau render ulang dengan suara/gambar baru.`));
      const fixBtns = el('div', 'btn-row');
      fixBtns.style.marginTop = '0';
      fixBtns.append(
        btn('Kembalikan ke Revisi Naskah', 'btn-danger btn-sm', async () => {
          const ok = await apiAction('reopen_revision', { reason: 'Ada adegan tidak lulus QC video.' });
          if (ok) {
            toast('Karya dikembalikan ke Revisi Naskah.');
            setView('naskah');
          }
        }),
        btn('Render Ulang Video', 'btn-sm', () => setView('produksi'))
      );
      fixBox.append(fixBtns);
      scCard.append(fixBox);
    }
    rightCol.append(scCard);

    // Final Approval card
    const appCard = el('section', 'card');
    if (state.stage === 'ready') {
      appCard.append(
        el('div', 'banner success', 'Video sudah disetujui dan paket siap unggah tersedia!'),
        btn('Lanjut ke Halaman Unggah', 'btn-primary', () => setView('unggah'))
      );
    } else {
      appCard.append(el('h2', '', 'Persetujuan Akhir (Persetujuan 2)'));
      appCard.append(el('p', 'card-sub', `Adegan lulus: ${passCount} dari 6. Semua 6 adegan harus lulus sebelum paket siap unggah dibuat.`));
      const chk = el('input');
      chk.type = 'checkbox';
      const lbl = el('label', 'check-row');
      lbl.append(chk, el('span', '', 'Saya sudah menonton video, memeriksa suara, takarir, bukti, serta memastikan tidak ada data pribadi/hak cipta yang dilanggar.'));
      appCard.append(lbl);
      const goBtn = btn('Setujui Video & Buat Paket Siap Unggah', 'btn-primary', async () => {
        if (!chk.checked) {
          toast('Centang kotak konfirmasi terlebih dahulu.', true);
          return;
        }
        const ok = await apiAction('approve_video', { checked: 'on' });
        if (ok) {
          toast('Paket siap unggah berhasil dibuat!');
          setView('unggah');
        }
      });
      goBtn.disabled = passCount < 6;
      appCard.append(goBtn);
      const escRow = el('div', 'btn-row');
      escRow.append(
        btn('Render Ulang (Ubah Suara/Visual)', '', () => setView('produksi')),
        btn('Kembalikan ke Revisi Naskah', 'btn-danger', async () => {
          const ok = await apiAction('reopen_revision', { reason: 'Perbaikan naskah saat QC.' });
          if (ok) setView('naskah');
        })
      );
      appCard.append(escRow);
    }
    rightCol.append(appCard);
    layout.append(rightCol);
    root.append(layout);
  }

  function renderSettings(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Konfigurasi Lokal'),
      el('h1', '', 'Pengaturan Studio'),
      el('p', '', 'Hubungkan akun YouTube, cek status asisten AI, buat cadangan data, dan pantau kesiapan mesin lokal Anda.')
    );
    root.append(head);

    // YouTube connection
    const yt = state.youtube || {};
    const ytCard = el('section', 'card');
    const ytH = el('h2', '', 'Koneksi YouTube Data API v3');
    ytH.append(showHelp('Koneksi Aman Lokal', 'File client_secret.json dan token login hanya disimpan di folder Data/ di komputer Anda dan tidak pernah dikirim ke GitHub.'));
    ytCard.append(ytH);

    if (yt.connected) {
      ytCard.append(el('div', 'banner success', `Terhubung ke channel: ${yt.channel_title || 'Channel YouTube Anda'} (${yt.channel_id || '-'})`));
      ytCard.append(
        btn('Putuskan Koneksi YouTube', 'btn-danger', async () => {
          const ok = await apiAction('youtube_disconnect', {});
          if (ok) toast('Koneksi YouTube diputuskan.');
        })
      );
    } else {
      ytCard.append(
        el('p', 'card-sub', 'Unggah file client_secret.json dari Google Cloud Console (lihat Panduan Pemula untuk langkah detailnya), lalu klik Hubungkan.')
      );
      const secIn = el('input');
      secIn.type = 'file';
      secIn.accept = '.json';
      secIn.onchange = async () => {
        if (!secIn.files[0]) return;
        const ok = await uploadFile('youtube_secret', secIn.files[0]);
        if (ok) toast('File client_secret.json berhasil disimpan!');
      };
      ytCard.append(field('1. File OAuth client_secret.json', secIn, yt.has_client_secret ? 'Status: File sudah tersimpan di Data/youtube_client_secret.json.' : 'Status: Belum diunggah.'));

      const row = el('div', 'btn-row');
      const connectBtn = btn('2. Hubungkan Akun YouTube', 'btn-primary', async () => {
        try {
          const r = await fetch('/api/youtube/auth/start', { cache: 'no-store' });
          const d = await r.json();
          if (!r.ok) {
            toast(d.error || 'Gagal memulai login Google.', true);
            return;
          }
          location.href = d.auth_url;
        } catch {
          toast('Gagal menghubungi server lokal.', true);
        }
      });
      connectBtn.disabled = !yt.has_client_secret || !yt.packages_ok;
      row.append(connectBtn, btn('Baca Panduan Setup YouTube', '', () => setView('panduan')));
      ytCard.append(row);
    }
    root.append(ytCard);

    // AI Providers
    const aiCard = el('section', 'card');
    aiCard.append(
      el('h2', '', 'Asisten AI (Muse / ChatGPT / Gemini)'),
      el('p', 'card-sub', state.ai_providers && state.ai_providers.mode === 'api'
        ? 'Mode API aktif: ' + state.ai_providers.active_provider
        : 'Mode saat ini: Salin-Tempel Gratis (berfungsi langsung dengan agen Muse Meta AI, ChatGPT, atau Gemini tanpa API key).')
    );
    const plist = el('div', 'status-list');
    const provs = (state.ai_providers && state.ai_providers.providers) || {};
    for (const key of Object.keys(provs)) {
      const p = provs[key];
      const chip = el('div', 'status-chip');
      chip.append(el('span', '', p.label), el('span', p.configured ? 'status-ok' : 'status-warn', p.configured ? 'API Aktif' : 'Salin-Tempel'));
      plist.append(chip);
    }
    aiCard.append(plist);
    const envPre = el('pre', 'env-box');
    envPre.textContent =
      '# Opsional — simpan di file .env di folder repo (jangan di-commit ke GitHub):\n' +
      'SIN_AI_PROVIDER=meta\n' +
      'META_API_KEY=isi_kunci_meta_model_api\n' +
      'SIN_META_MODEL=muse-spark-1.3\n\n' +
      '# Atau Gemini:\n' +
      '# SIN_AI_PROVIDER=gemini\n' +
      '# GEMINI_API_KEY=isi_kunci_gemini';
    aiCard.append(envPre);
    root.append(aiCard);

    // Backup
    const bkCard = el('section', 'card');
    bkCard.append(
      el('h2', '', 'Cadangan Data (Backup)'),
      el('p', 'card-sub', 'Menyalin database SQLite, video render, dan paket siap unggah ke folder Data/Cadangan.')
    );
    bkCard.append(
      btn('Buat Cadangan Sekarang', 'btn-primary', async () => {
        const res = await apiAction('create_backup', {});
        if (res) toast('Cadangan berhasil dibuat: ' + res.backup);
      })
    );
    const backups = (state.system && state.system.backups) || [];
    if (backups.length) {
      const ul = el('div');
      ul.style.marginTop = '12px';
      for (const b of backups) {
        const row = el('div', 'item-row');
        row.append(el('strong', '', b.name), el('small', '', `${b.size_kb} KB`));
        ul.append(row);
      }
      bkCard.append(ul);
    }
    root.append(bkCard);

    // Local system status
    const sysCard = el('section', 'card');
    sysCard.append(el('h2', '', 'Status Mesin Lokal'));
    const sList = el('div', 'status-list');
    const sys = state.system || {};
    for (const [label, ok] of [
      ['FFmpeg & Pillow (Video 1080p)', sys.ffmpeg_ok],
      ['Suara AI Indonesia (edge-tts)', sys.tts_ok],
      ['YouTube Data API SDK', sys.youtube_sdk_ok],
      ['Agent Office 3D (opsional)', sys.office_installed],
    ]) {
      const chip = el('div', 'status-chip');
      chip.append(el('span', '', label), el('span', ok ? 'status-ok' : 'status-warn', ok ? 'Siap' : 'Belum'));
      sList.append(chip);
    }
    sysCard.append(sList);
    root.append(sysCard);
  }

  function renderGuide(root) {
    root.replaceChildren();
    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Panduan Bahasa Awam'),
      el('h1', '', 'Panduan Pemula & Setup YouTube API'),
      el('p', '', 'Semua langkah ditulis singkat dan jelas agar Anda bisa menjalankan channel YouTube faceless sendiri dari nol.')
    );
    root.append(head);

    const flowCard = el('section', 'card');
    flowCard.append(el('h2', '', 'Alur Kerja 7 Langkah dari 0 Sampai Tayang'));
    const steps = [
      ['1. Pilih Ide', 'Buka menu Ide & Riset. Pilih 1 topik teknologi yang benar-benar bisa Anda buktikan (screenshot, percobaan di HP/laptop).'],
      ['2. Minta Draf ke Muse / ChatGPT / Gemini', 'Di menu Naskah & SEO → tab Bantuan AI, klik Salin Prompt lalu kirim ke Meta AI (Muse). Tempel JSON hasilnya kembali.'],
      ['3. Periksa Fakta & Setujui (Persetujuan 1)', 'Pastikan tidak ada angka karangan. Isi kotak Bukti Nyata, lalu tekan "Ajukan" → "Setujui Naskah".'],
      ['4. Buat Video 1080p Bersuara', 'Buka menu Produksi Video. Pilih suara AI Ardi/Gadis (atau unggah rekaman suara sendiri) dan tambahkan screenshot bukti.'],
      ['5. Periksa Hasil Video (Persetujuan 2)', 'Tonton videonya di menu Periksa (QC). Tandai semua 6 adegan Lulus lalu klik Buat Paket Siap Unggah.'],
      ['6. Unggah ke YouTube', 'Gunakan jalur otomatis (YouTube API) atau salin judul/deskripsi/tag secara manual ke YouTube Studio.'],
      ['7. Evaluasi 24 Jam & 7 Hari', 'Lihat angka "Ditonton vs Dilewati" dan "Durasi Tonton" di menu Performa. Perbaiki hook jika banyak yang skip.'],
    ];
    steps.forEach(([t, d], i) => {
      const gs = el('div', 'guide-step');
      const body = el('div');
      body.append(el('strong', '', t), el('p', 'card-sub', d));
      body.querySelector('p').style.marginBottom = '0';
      gs.append(el('div', 'guide-num', String(i + 1)), body);
      flowCard.append(gs);
    });
    root.append(flowCard);

    const ytSetup = el('section', 'card');
    ytSetup.append(
      el('h2', '', 'Setup Unggah Otomatis YouTube API (Sekali Saja, ±10 Menit)'),
      el('p', 'card-sub', 'Kuota gratis YouTube Data API v3 saat ini: 100 unggahan video per hari.')
    );
    const ytSteps = [
      ['Buka Google Cloud Console', 'Kunjungi console.cloud.google.com, login dengan akun Google yang memiliki channel YouTube Anda, lalu buat Project baru bernama "Sin Studio 21".'],
      ['Aktifkan YouTube Data API v3', 'Di menu APIs & Services → Library, cari "YouTube Data API v3", lalu klik Enable.'],
      ['Atur OAuth Consent Screen', 'Pilih External → isi nama aplikasi "Sin Studio 21" & email Anda. Di bagian Test users, WAJIB tambahkan email Google channel Anda.'],
      ['Buat OAuth Client ID', 'Buka Credentials → Create Credentials → OAuth client ID → pilih tipe Desktop app (atau Web application dengan redirect URI http://127.0.0.1:8791/api/youtube/callback).'],
      ['Unduh & Unggah JSON', 'Klik ikon Download JSON. Buka menu Pengaturan di dashboard ini → unggah file tersebut → klik "Hubungkan Akun YouTube".'],
    ];
    ytSteps.forEach(([t, d], i) => {
      const gs = el('div', 'guide-step');
      const body = el('div');
      body.append(el('strong', '', t), el('p', 'card-sub', d));
      body.querySelector('p').style.marginBottom = '0';
      gs.append(el('div', 'guide-num', String(i + 1)), body);
      ytSetup.append(gs);
    });
    root.append(ytSetup);

    const yppCard = el('section', 'card');
    yppCard.append(el('h2', '', 'Tips Senior YouTube: Aman Monetisasi (YPP) untuk Channel Faceless'));
    for (const tip of [
      'Tambahkan bukti asli (screenshot hasil uji, perbandingan data, rekaman layar Anda sendiri) — jangan hanya slide teks berulang.',
      'Selalu pakai suara narasi yang jelas (suara sendiri paling kuat, suara AI Indonesia juga boleh asal isi orisinal & bernilai).',
      'Jaga Hook 3 detik pertama tetap singkat (≤12 kata) dan langsung tunjukkan masalah atau hasil menarik.',
      'Durasi terbaik Shorts edukasi IT: 30 sampai 55 detik. Hindari intro panjang seperti "Halo guys selamat datang".',
    ]) {
      yppCard.append(el('p', '', '• ' + tip));
    }
    root.append(yppCard);
  }

  function renderView() {
    const root = document.getElementById('viewRoot');
    if (!state) return;
    const ctx = { el, btn, field, showHelp, apiAction, toast, setView, setBanner };
    switch (currentView) {
      case 'ide':
        return window.SinPlanning.render(root, state, ctx);
      case 'naskah':
        return renderScript(root);
      case 'produksi':
        return renderProduction(root);
      case 'periksa':
        return renderQC(root);
      case 'unggah':
        return window.SinDistribution.renderUpload(root, state, ctx);
      case 'kalender':
        return window.SinDistribution.renderCalendar(root, state, ctx);
      case 'performa':
        return window.SinDistribution.renderAnalytics(root, state, ctx);
      case 'pengaturan':
        return renderSettings(root);
      case 'panduan':
        return renderGuide(root);
      default:
        return renderHome(root);
    }
  }

  // Event wiring
  document.querySelectorAll('.nav-item').forEach((item) => {
    item.onclick = () => setView(item.dataset.view);
  });
  document.getElementById('globalWorkSelect').onchange = async (e) => {
    const targetId = Number(e.target.value);
    if (!targetId) return;
    await apiAction('activate', { target: targetId });
    toast('Karya aktif diganti.');
  };
  document.getElementById('collapseBtn').onclick = () => {
    const sb = document.getElementById('sidebar');
    sb.classList.toggle('collapsed');
    document.getElementById('collapseLabel').textContent = sb.classList.contains('collapsed') ? '→' : 'Ciutkan menu';
  };
  document.getElementById('menuToggle').onclick = () => {
    document.getElementById('sidebar').classList.add('mobile-open');
    document.getElementById('sidebarBackdrop').classList.add('open');
  };
  document.getElementById('sidebarBackdrop').onclick = () => {
    document.getElementById('sidebar').classList.remove('mobile-open');
    document.getElementById('sidebarBackdrop').classList.remove('open');
  };
  document.getElementById('drawerClose').onclick = () => {
    document.getElementById('sidebar').classList.remove('mobile-open');
    document.getElementById('sidebarBackdrop').classList.remove('open');
  };
  document.getElementById('helpModalClose').onclick = () => {
    document.getElementById('helpModal').close();
  };
  window.addEventListener('hashchange', () => {
    setView(readHashView());
  });

  // Handle OAuth redirect feedback
  const qs = new URLSearchParams(location.search);
  if (qs.get('yt') === 'ok') {
    toast('Akun YouTube berhasil terhubung!');
    history.replaceState(null, '', '/dashboard#pengaturan');
  } else if (qs.get('yt') === 'err') {
    setBanner('error', qs.get('msg') || 'Gagal menghubungkan akun YouTube.');
    history.replaceState(null, '', '/dashboard#pengaturan');
  }

  // Highlight active nav on boot
  document.querySelectorAll('.nav-item').forEach((n) => {
    n.classList.toggle('active', n.dataset.view === currentView);
  });

  loadState(true);
  setInterval(() => loadState(false), 2500);
})();
