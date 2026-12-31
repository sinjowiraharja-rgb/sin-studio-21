// Sin Studio 21 v2 — Modul Unggah YouTube, Paket Manual, Kalender, dan Performa Shorts
window.SinDistribution = (function () {
  const METRICS = [
    ['tayangan', 'Tayangan (Views)', 'count'],
    ['ditonton_vs_dilewati', 'Ditonton vs Dilewati (%)', 'percent'],
    ['durasi_rata_detik', 'Rata-rata Durasi Tonton (detik)', 'seconds'],
    ['persen_ditonton', 'Persentase Rata-rata Ditonton (%)', 'percent'],
    ['tayangan_terlibat', 'Tayangan Terlibat', 'count'],
    ['suka', 'Suka (Likes)', 'count'],
    ['komentar', 'Komentar', 'count'],
    ['subscriber_baru', 'Subscriber Baru', 'count'],
    ['pendapatan', 'Estimasi Pendapatan (IDR)', 'IDR'],
  ];

  function copyText(text, label, toast) {
    navigator.clipboard.writeText(text || '').then(
      () => toast(label + ' berhasil disalin!'),
      () => toast('Gagal menyalin otomatis. Salin manual dari kotak teks.', true)
    );
  }

  function formatDateTime(iso) {
    if (!iso) return '-';
    return String(iso).replace('T', ' ').slice(0, 16);
  }

  function localNowInput(offsetMinutes) {
    const d = new Date(Date.now() + (offsetMinutes || 0) * 60000);
    const pad = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function renderUpload(root, state, ctx) {
    const { el, btn, field, showHelp, apiAction, toast, setView } = ctx;
    root.replaceChildren();

    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Langkah 6 dari 7'),
      el('h1', '', 'Unggah & Paket Siap Pakai'),
      el('p', '', 'Unggah video langsung ke YouTube lewat API atau salin-tempel metadata secara manual ke YouTube Studio.')
    );
    root.append(head);

    if (state.stage !== 'ready') {
      const warn = el('div', 'banner warn');
      warn.append(
        el('div', '', 'Paket belum siap diunggah. Selesaikan pemeriksaan video (QC 6 adegan) dan centang persetujuan akhir terlebih dahulu.')
      );
      warn.append(btn('Buka Pemeriksaan (QC)', 'btn-primary btn-sm', () => setView('periksa')));
      root.append(warn);
      return;
    }

    const seo = state.seo || {};
    const yt = state.youtube || {};
    const ujob = state.upload_job;

    // 1. Auto upload via YouTube Data API
    const ytCard = el('section', 'card');
    const ytHead = el('h2', '', 'Jalur Otomatis: Unggah ke YouTube');
    ytHead.append(showHelp('Unggah YouTube API', 'Fitur ini memakai YouTube Data API v3 resmi milik akun Google Anda sendiri. Video hanya diunggah setelah Anda mencentang konfirmasi dan menekan tombol unggah.'));
    ytCard.append(ytHead);

    if (!yt.connected) {
      ytCard.append(el('p', 'card-sub', 'Akun YouTube belum dihubungkan. Pengaturan awal hanya sekali (sekitar 10 menit).'));
      const row = el('div', 'btn-row');
      row.append(
        btn('Hubungkan YouTube di Pengaturan', 'btn-primary', () => setView('pengaturan')),
        btn('Baca Panduan Setup API', '', () => setView('panduan'))
      );
      ytCard.append(row);
    } else {
      ytCard.append(el('p', 'card-sub', 'Terhubung ke channel: ' + (yt.channel_title || 'Channel YouTube Anda') + '. File video, cover, dan takarir SRT akan dikirim sesuai pilihan di bawah.'));

      if (ujob && (ujob.status === 'queued' || ujob.status === 'running')) {
        const box = el('div', 'banner info');
        const inner = el('div');
        inner.style.flex = '1';
        inner.append(el('strong', '', ujob.step || 'Mengunggah…'));
        const pw = el('div', 'progress-wrap');
        pw.style.marginTop = '8px';
        const pb = el('div', 'progress-bar');
        pb.style.width = (ujob.progress || 5) + '%';
        pw.append(pb);
        inner.append(pw);
        box.append(inner);
        ytCard.append(box);
      } else if (ujob && ujob.status === 'completed' && ujob.result && ujob.result.url) {
        const okBox = el('div', 'banner success');
        const info = el('div');
        info.append(el('strong', '', 'Video berhasil diunggah ke YouTube! '), el('br'));
        const link = el('a', '', ujob.result.url);
        link.href = ujob.result.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        info.append(link);
        if (ujob.result.warnings && ujob.result.warnings.length) {
          info.append(el('div', 'hint', 'Catatan: ' + ujob.result.warnings.join(' ')));
        }
        okBox.append(info);
        ytCard.append(okBox);
      } else if (ujob && ujob.status === 'failed') {
        ytCard.append(el('div', 'banner error', 'Unggah terakhir gagal: ' + (ujob.error || 'Periksa koneksi atau sesi YouTube.')));
      }

      const titleIn = el('input');
      titleIn.type = 'text';
      titleIn.maxLength = 100;
      titleIn.value = seo.seo_title || state.title;
      ytCard.append(field('Judul YouTube (maks 100 karakter)', titleIn));

      const descIn = el('textarea');
      descIn.rows = 3;
      descIn.value = seo.description || '';
      ytCard.append(field('Deskripsi Video', descIn));

      const grid = el('div', 'grid-2');
      const hashIn = el('input');
      hashIn.type = 'text';
      hashIn.value = seo.hashtags || '#Shorts #Teknologi #TipsIT';
      grid.append(field('Hashtag', hashIn));

      const tagsIn = el('input');
      tagsIn.type = 'text';
      tagsIn.value = seo.tags || '';
      grid.append(field('Tag (pisahkan koma)', tagsIn));
      ytCard.append(grid);

      const grid2 = el('div', 'grid-2');
      const privSel = el('select');
      for (const [v, lbl] of [
        ['private', 'Privat (disarankan untuk cek dulu)'],
        ['unlisted', 'Tidak Publik (hanya yang punya link)'],
        ['scheduled', 'Terjadwal (otomatis tayang di jam pilihan)'],
        ['public', 'Publik (langsung tayang)'],
      ]) {
        privSel.add(new Option(lbl, v, false, (seo.privacy_default || 'private') === v));
      }
      grid2.append(field('Visibilitas Video', privSel));

      const schedIn = el('input');
      schedIn.type = 'datetime-local';
      schedIn.value = localNowInput(120);
      const schedWrap = field('Jadwal Tayang (bila pilih Terjadwal)', schedIn);
      schedWrap.hidden = privSel.value !== 'scheduled';
      privSel.onchange = () => {
        schedWrap.hidden = privSel.value !== 'scheduled';
      };
      grid2.append(schedWrap);
      ytCard.append(grid2);

      const coverChk = el('input');
      coverChk.type = 'checkbox';
      coverChk.checked = true;
      const coverLbl = el('label', 'check-row');
      coverLbl.append(coverChk, el('span', '', 'Ikut unggah gambar Cover (thumbnail PNG)'));
      ytCard.append(coverLbl);

      const capChk = el('input');
      capChk.type = 'checkbox';
      capChk.checked = true;
      const capLbl = el('label', 'check-row');
      capLbl.append(capChk, el('span', '', 'Ikut unggah file takarir Bahasa Indonesia (SRT)'));
      ytCard.append(capLbl);

      const confirmChk = el('input');
      confirmChk.type = 'checkbox';
      const confirmLbl = el('label', 'check-row');
      confirmLbl.append(confirmChk, el('span', '', 'Saya sudah memeriksa judul, deskripsi, video, dan siap mengunggah ke channel YouTube saya.'));
      ytCard.append(confirmLbl);

      const upBtn = btn('Unggah ke YouTube Sekarang', 'btn-primary', async () => {
        if (!confirmChk.checked) {
          toast('Centang kotak konfirmasi unggah terlebih dahulu.', true);
          return;
        }
        upBtn.disabled = true;
        const ok = await apiAction('youtube_upload', {
          title: titleIn.value.trim(),
          description: descIn.value,
          hashtags: hashIn.value,
          tags: tagsIn.value,
          privacy: privSel.value,
          publish_at: privSel.value === 'scheduled' ? schedIn.value : '',
          upload_cover: coverChk.checked,
          upload_captions: capChk.checked,
          confirm_upload: true,
        });
        upBtn.disabled = false;
        if (ok) toast('Proses unggah ke YouTube dimulai! Pantau progres di atas.');
      });
      ytCard.append(upBtn);
    }
    root.append(ytCard);

    // 2. Manual package card
    const manCard = el('section', 'card');
    manCard.append(
      el('h2', '', 'Jalur Manual: Paket Siap Salin-Tempel'),
      el('p', 'card-sub', 'Folder lokal di komputer Anda: Data/' + (state.package || 'Siap unggah') + ' (berisi video.mp4, cover.png, takarir.srt, youtube.txt, metadata.json).')
    );
    const fullDesc = ((seo.description || '') + '\n\n' + (seo.hashtags || '')).trim();
    const copyRow = el('div', 'btn-row');
    copyRow.append(
      btn('Salin Judul', '', () => copyText(seo.seo_title || state.title, 'Judul', toast)),
      btn('Salin Deskripsi & Hashtag', '', () => copyText(fullDesc, 'Deskripsi & Hashtag', toast)),
      btn('Salin Tag', '', () => copyText(seo.tags || '', 'Tag', toast))
    );
    if (state.media) {
      const dlVid = el('a', 'btn btn-sm', 'Unduh MP4');
      dlVid.href = state.media;
      dlVid.download = state.code + '-v' + state.current_version + '.mp4';
      const dlSrt = el('a', 'btn btn-sm', 'Unduh SRT');
      dlSrt.href = state.media.replace(/\.mp4$/i, '.srt');
      dlSrt.download = state.code + '-v' + state.current_version + '.srt';
      const dlPng = el('a', 'btn btn-sm', 'Unduh Cover PNG');
      dlPng.href = state.media.replace(/\.mp4$/i, '.png');
      dlPng.download = state.code + '-v' + state.current_version + '-cover.png';
      copyRow.append(dlVid, dlSrt, dlPng);
    }
    manCard.append(copyRow);
    root.append(manCard);

    // 3. Record published URL manually
    const pubCard = el('section', 'card');
    pubCard.append(
      el('h2', '', 'Catat URL Tayang (Setelah Unggah Manual)'),
      el('p', 'card-sub', 'Agar performa 24 jam dan 7 hari bisa dihitung, simpan tautan video yang sudah benar-benar tayang.')
    );
    const pGrid = el('div', 'grid-3');
    const pCh = el('select');
    for (const ch of ['YouTube Shorts', 'TikTok', 'Instagram Reels', 'Facebook Reels']) pCh.add(new Option(ch, ch));
    pGrid.append(field('Kanal', pCh));
    const pUrl = el('input');
    pUrl.type = 'url';
    pUrl.placeholder = 'https://www.youtube.com/shorts/...';
    pGrid.append(field('URL Video Tayang', pUrl));
    const pDate = el('input');
    pDate.type = 'datetime-local';
    pDate.value = localNowInput(-5);
    pGrid.append(field('Waktu Tayang (sudah lewat)', pDate));
    pubCard.append(pGrid);
    pubCard.append(
      btn('Simpan URL Tayang', 'btn-primary', async () => {
        const ok = await apiAction('publish', {
          channel: pCh.value,
          url: pUrl.value.trim(),
          published_at: pDate.value,
        });
        if (ok) {
          pUrl.value = '';
          toast('URL tayang tersimpan! Lanjutkan pantau di menu Performa.');
        }
      })
    );
    if (state.publications.length) {
      pubCard.append(el('h3', '', 'Konten yang Sudah Tayang'));
      for (const pub of state.publications) {
        const row = el('div', 'item-row');
        const main = el('div', 'item-main');
        main.append(el('strong', '', pub.channel + ' · v' + pub.version + ' · ' + formatDateTime(pub.published_at)));
        const a = el('a', '', pub.url);
        a.href = pub.url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        main.append(a);
        row.append(main);
        pubCard.append(row);
      }
    }
    root.append(pubCard);

    // 4. Reopen escape hatch
    const revCard = el('section', 'card');
    revCard.append(
      el('h2', '', 'Menemukan Kesalahan di Paket?'),
      el('p', 'card-sub', 'Anda selalu bisa membuka kembali karya ini untuk revisi. Persetujuan lama akan dicatat sebagai riwayat dan tidak hilang.')
    );
    revCard.append(
      btn('Buka Kembali untuk Revisi', 'btn-danger', async () => {
        const ok = await apiAction('reopen_revision', { reason: 'Dibuka kembali dari halaman Unggah untuk perbaikan.' });
        if (ok) {
          toast('Karya dikembalikan ke tahap Revisi Naskah.');
          setView('naskah');
        }
      })
    );
    root.append(revCard);
  }

  function renderCalendar(root, state, ctx) {
    const { el, btn, field, apiAction, toast, setView } = ctx;
    root.replaceChildren();

    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Perencanaan'),
      el('h1', '', 'Kalender Distribusi'),
      el('p', '', 'Pantau jadwal tayang semua karya di satu tempat. Jadwal yang sudah lewat namun belum tercatat tayang akan ditandai merah agar tidak terlewat.')
    );
    root.append(head);

    if (state.stage === 'ready') {
      const addCard = el('section', 'card');
      addCard.append(el('h2', '', 'Tambah Jadwal untuk ' + state.code + ' (v' + state.current_version + ')'));
      const grid = el('div', 'grid-2');
      const chSel = el('select');
      for (const ch of ['YouTube Shorts', 'TikTok', 'Instagram Reels', 'Facebook Reels']) chSel.add(new Option(ch, ch));
      grid.append(field('Kanal', chSel));
      const dtIn = el('input');
      dtIn.type = 'datetime-local';
      dtIn.value = localNowInput(1440);
      grid.append(field('Tanggal & Jam Rencana Tayang', dtIn));
      addCard.append(grid);
      addCard.append(
        btn('Simpan Jadwal', 'btn-primary', async () => {
          const ok = await apiAction('schedule', { channel: chSel.value, planned: dtIn.value });
          if (ok) toast('Jadwal tersimpan!');
        })
      );
      root.append(addCard);
    } else {
      root.append(
        el('div', 'banner info', 'Untuk menambah jadwal baru pada karya aktif (' + state.code + '), selesaikan persetujuan paket terlebih dahulu.')
      );
    }

    const listCard = el('section', 'card');
    listCard.append(el('h2', '', 'Semua Jadwal Tersimpan'));
    const allSched = state.all_schedules || [];
    if (!allSched.length) {
      listCard.append(el('p', 'card-sub', 'Belum ada jadwal lokal tersimpan.'));
    } else {
      for (const s of allSched) {
        const row = el('div', 'item-row');
        const main = el('div', 'item-main');
        const title = el('strong', '', `${s.code} · ${s.channel} · ${formatDateTime(s.planned)}`);
        const sub = el('small', '', s.title + ' (v' + s.version + ')');
        main.append(title, sub);
        const pill = el('span', 'stage-pill ' + (s.missed ? 'missed' : 'approved'), s.missed ? 'Perlu dicek (terlewat)' : s.state);
        const actions = el('div', 'btn-row');
        actions.style.marginTop = '0';
        const openBtn = btn('Buka', 'btn-sm', async () => {
          await apiAction('activate', { target: s.work_id });
          setView('unggah');
        });
        const delBtn = btn('Hapus', 'btn-danger btn-sm', async () => {
          const ok = await apiAction('delete_schedule', { schedule_id: s.id });
          if (ok) toast('Jadwal dihapus.');
        });
        const reschIn = el('input');
        reschIn.type = 'datetime-local';
        reschIn.value = localNowInput(1440);
        reschIn.style.width = 'auto';
        const reschBtn = btn('Jadwal Ulang', 'btn-sm', async () => {
          const ok = await apiAction('update_schedule', { schedule_id: s.id, planned: reschIn.value });
          if (ok) toast('Jadwal diperbarui!');
        });
        actions.append(reschIn, reschBtn, openBtn, delBtn);
        row.append(main, pill, actions);
        listCard.append(row);
      }
    }
    root.append(listCard);
  }

  function renderChart(metrics, el) {
    const views = metrics.filter((m) => m.metric === 'tayangan').slice(0, 8).reverse();
    if (!views.length) {
      return el('p', 'card-sub', 'Belum ada data tayangan untuk ditampilkan di grafik.');
    }
    const maxVal = Math.max(10, ...views.map((v) => Number(v.value) || 0));
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 600 180');
    svg.setAttribute('class', 'bar-chart');
    const barW = Math.min(54, Math.floor(480 / views.length));
    const gap = Math.floor((520 - barW * views.length) / Math.max(1, views.length));
    views.forEach((v, i) => {
      const val = Number(v.value) || 0;
      const h = Math.max(6, Math.round((val / maxVal) * 120));
      const x = 44 + i * (barW + gap);
      const y = 140 - h;
      const rect = document.createElementNS(ns, 'rect');
      rect.setAttribute('x', String(x));
      rect.setAttribute('y', String(y));
      rect.setAttribute('width', String(barW));
      rect.setAttribute('height', String(h));
      rect.setAttribute('rx', '6');
      rect.setAttribute('fill', '#2a7a56');
      svg.append(rect);

      const valTxt = document.createElementNS(ns, 'text');
      valTxt.setAttribute('x', String(x + barW / 2));
      valTxt.setAttribute('y', String(y - 6));
      valTxt.setAttribute('text-anchor', 'middle');
      valTxt.setAttribute('font-size', '12');
      valTxt.setAttribute('font-weight', '700');
      valTxt.setAttribute('fill', '#154734');
      valTxt.textContent = String(Math.round(val));
      svg.append(valTxt);

      const lbl = document.createElementNS(ns, 'text');
      lbl.setAttribute('x', String(x + barW / 2));
      lbl.setAttribute('y', '162');
      lbl.setAttribute('text-anchor', 'middle');
      lbl.setAttribute('font-size', '11');
      lbl.setAttribute('fill', '#53665d');
      lbl.textContent = (v.checkpoint === '24h' ? '24j' : v.checkpoint === '7d' ? '7h' : String(v.observed_at).slice(5, 10));
      svg.append(lbl);
    });
    return svg;
  }

  function renderAnalytics(root, state, ctx) {
    const { el, btn, field, showHelp, apiAction, toast, setView } = ctx;
    root.replaceChildren();

    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Langkah 7 dari 7'),
      el('h1', '', 'Performa & Evaluasi'),
      el('p', '', 'Bandingkan performa video pada usia 24 jam dan 7 hari. Untuk YouTube Shorts, dua angka terpenting adalah "Ditonton vs Dilewati" dan "Rata-rata durasi tonton".')
    );
    root.append(head);

    if (!state.publications.length) {
      const box = el('div', 'banner info');
      box.append(el('div', '', 'Belum ada video yang tercatat tayang untuk ' + state.code + '. Unggah dan simpan URL tayang terlebih dahulu.'));
      box.append(btn('Buka Halaman Unggah', 'btn-primary btn-sm', () => setView('unggah')));
      root.append(box);
      return;
    }

    // Sync from YouTube API
    const ytCard = el('section', 'card');
    const ytH = el('h2', '', 'Ambil Statistik Otomatis dari YouTube');
    ytH.append(showHelp('Statistik Otomatis', 'Mengambil jumlah tayangan, suka, dan komentar langsung dari YouTube Data API v3 untuk URL YouTube yang sudah tersimpan.'));
    ytCard.append(ytH);
    if (state.youtube && state.youtube.connected) {
      for (const pub of state.publications.filter((p) => p.channel === 'YouTube Shorts' || /youtu/i.test(p.url))) {
        const row = el('div', 'item-row');
        const main = el('div', 'item-main');
        main.append(el('strong', '', pub.channel + ' · Tayang ' + formatDateTime(pub.published_at)), el('small', '', pub.url));
        const syncBtn = btn('Ambil Statistik YouTube', 'btn-primary btn-sm', async () => {
          syncBtn.disabled = true;
          const ok = await apiAction('youtube_sync_stats', { publication_id: pub.id });
          syncBtn.disabled = false;
          if (ok) toast('Statistik YouTube berhasil diperbarui!');
        });
        row.append(main, syncBtn);
        ytCard.append(row);
      }
    } else {
      ytCard.append(el('p', 'card-sub', 'Hubungkan akun YouTube di Pengaturan untuk menarik tayangan, suka, dan komentar dengan satu klik.'));
    }
    root.append(ytCard);

    // Chart
    const chartCard = el('section', 'card');
    chartCard.append(el('h2', '', 'Grafik Tayangan ' + state.code), renderChart(state.metrics || [], el));
    root.append(chartCard);

    // Manual entry form
    const formCard = el('section', 'card');
    formCard.append(el('h2', '', 'Catat Metrik Manual (termasuk data Shorts Studio)'));
    const g1 = el('div', 'grid-2');
    const pubSel = el('select');
    for (const p of state.publications) pubSel.add(new Option(`${p.channel} · ${p.url}`, String(p.id)));
    g1.append(field('Konten Tayang', pubSel));

    const cpSel = el('select');
    cpSel.add(new Option('Evaluasi 24 jam', '24h'));
    cpSel.add(new Option('Evaluasi 7 hari', '7d'));
    cpSel.add(new Option('Pengamatan lainnya', 'manual'));
    g1.append(field('Titik Pengamatan', cpSel));
    formCard.append(g1);

    const g2 = el('div', 'grid-3');
    const metSel = el('select');
    for (const [key, label] of METRICS) metSel.add(new Option(label, key));
    g2.append(field('Jenis Metrik', metSel));

    const valIn = el('input');
    valIn.type = 'number';
    valIn.min = '0';
    valIn.step = '0.01';
    valIn.placeholder = 'Contoh: 1250';
    g2.append(field('Nilai Angka', valIn));

    const obsIn = el('input');
    obsIn.type = 'datetime-local';
    obsIn.value = localNowInput(0);
    g2.append(field('Waktu Pengamatan', obsIn));
    formCard.append(g2);

    formCard.append(
      btn('Simpan Metrik', 'btn-primary', async () => {
        const chosen = METRICS.find((m) => m[0] === metSel.value) || METRICS[0];
        if (valIn.value === '') {
          toast('Isi nilai angka terlebih dahulu.', true);
          return;
        }
        const ok = await apiAction('metric', {
          publication_id: Number(pubSel.value),
          metric: chosen[0],
          unit: chosen[2],
          value: valIn.value,
          observed_at: obsIn.value,
          checkpoint: cpSel.value,
        });
        if (ok) {
          valIn.value = '';
          toast('Metrik berhasil disimpan!');
        }
      })
    );
    root.append(formCard);

    // History table
    const histCard = el('section', 'card');
    histCard.append(el('h2', '', 'Riwayat Pengamatan'));
    if (!state.metrics.length) {
      histCard.append(el('p', 'card-sub', 'Belum ada catatan metrik.'));
    } else {
      for (const m of state.metrics) {
        const row = el('div', 'item-row');
        const lbl = (METRICS.find((x) => x[0] === m.metric) || [m.metric, m.metric])[1];
        const main = el('div', 'item-main');
        main.append(
          el('strong', '', `${lbl}: ${m.value} ${m.unit}`),
          el('small', '', `${m.channel} · ${formatDateTime(m.observed_at)} · Sumber: ${m.source === 'youtube_api' ? 'YouTube API' : 'Manual'} · ${m.checkpoint || 'manual'}`)
        );
        row.append(main);
        histCard.append(row);
      }
    }
    root.append(histCard);
  }

  return { renderUpload, renderCalendar, renderAnalytics };
})();
