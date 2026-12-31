// Sin Studio 21 v2 — Modul Ide & Riset (Manual, Kurasi Lokal, dan Bantuan AI Muse/ChatGPT/Gemini)
window.SinPlanning = (function () {
  let activeTab = 'kurasi';
  let cachedFocus = 'IT untuk audiens Indonesia';

  function render(root, state, ctx) {
    const { el, btn, field, showHelp, apiAction, toast, setView } = ctx;
    root.replaceChildren();

    const head = el('div', 'page-head');
    head.append(
      el('small', '', 'Langkah 1 dari 7'),
      el('h1', '', 'Ide & Riset Konten'),
      el('p', '', 'Pilih topik teknologi yang dekat dengan masalah penonton Indonesia. Anda bisa menulis ide sendiri, memilih kurasi lokal, atau meminta bantuan agen Muse (Meta AI), ChatGPT, atau Gemini.')
    );
    root.append(head);

    const tabs = el('div', 'tabs');
    for (const [key, label] of [
      ['kurasi', 'Ide Kurasi Lokal'],
      ['manual', 'Tulis Ide Sendiri'],
      ['ai', 'Bantuan AI (Muse / ChatGPT / Gemini)'],
    ]) {
      const tb = el('button', 'tab-btn' + (activeTab === key ? ' active' : ''), label);
      tb.type = 'button';
      tb.onclick = () => {
        activeTab = key;
        render(root, state, ctx);
      };
      tabs.append(tb);
    }
    root.append(tabs);

    if (activeTab === 'manual') {
      const card = el('section', 'card');
      const h2 = el('h2', '', 'Buat Karya dari Ide Sendiri');
      h2.append(showHelp('Ide Manual', 'Gunakan formulir ini jika Anda punya pertanyaan penonton, masalah HP/laptop sehari-hari, atau tips IT yang ingin dibuktikan langsung.'));
      card.append(h2, el('p', 'card-sub', 'Cukup isi judul singkat. Sistem akan membuat kartu kerja baru dengan template naskah YouTube Shorts.'));

      const titleIn = el('input');
      titleIn.type = 'text';
      titleIn.placeholder = 'Contoh: Kenapa penyimpanan HP penuh padahal foto sedikit?';
      card.append(field('Judul / Pertanyaan Utama', titleIn, 'Maksimal 180 karakter. Tulis seperti kalimat yang dicari orang.'));

      const grid = el('div', 'grid-2');
      const catSel = el('select');
      for (const c of ['Tips IT', 'Data', 'Keamanan digital', 'Produktivitas', 'AI', 'Perangkat', 'Pemrograman', 'Web']) {
        catSel.add(new Option(c, c));
      }
      grid.append(field('Kategori IT', catSel));

      const serSel = el('select');
      for (const s of ['Langsung Beres', 'Saya Uji', 'IT di Baliknya']) {
        serSel.add(new Option(s, s));
      }
      grid.append(field('Seri Konten', serSel, 'Langsung Beres = tutorial cepat, Saya Uji = perbandingan, IT di Baliknya = penjelasan.'));
      card.append(grid);

      const angleIn = el('textarea');
      angleIn.placeholder = 'Contoh: Tunjukkan cara mengecek folder cache WhatsApp dan bandingkan ukuran sebelum & sesudah dibersihkan.';
      card.append(field('Sudut Bahasan (Apa yang akan ditunjukkan)', angleIn));

      const verIn = el('input');
      verIn.type = 'text';
      verIn.placeholder = 'Contoh: Uji langsung di HP Android saya dan catat ukuran MB.';
      card.append(field('Rencana Bukti Nyata', verIn, 'Bukti asli melindungi channel Anda dari penolakan monetisasi (konten massal).'));

      const createBtn = btn('Buat Karya Baru', 'btn-primary', async () => {
        if (titleIn.value.trim().length < 5) {
          toast('Judul minimal 5 karakter.', true);
          return;
        }
        createBtn.disabled = true;
        const ok = await apiAction('create_work', {
          title: titleIn.value.trim(),
          category: catSel.value,
          series: serSel.value,
          angle: angleIn.value.trim(),
          verification: verIn.value.trim(),
        });
        createBtn.disabled = false;
        if (ok) {
          toast('Karya baru berhasil dibuat. Lanjutkan menulis naskah.');
          setView('naskah');
        }
      });
      card.append(createBtn);
      root.append(card);
      return;
    }

    if (activeTab === 'ai') {
      const card = el('section', 'card');
      const h2 = el('h2', '', 'Riset Ide dengan Agen Muse / ChatGPT / Gemini');
      h2.append(showHelp('Mode Salin-Tempel Gratis', 'Anda tidak wajib membayar API. Klik Salin Prompt, tempel ke agen Muse (Meta AI), ChatGPT, atau Gemini favorit Anda, lalu tempel balik hasilnya (blok JSON) di kotak bawah.'));
      card.append(h2, el('p', 'card-sub', 'Mode bawaan gratis (salin-tempel). Hasil tetap Anda periksa sebelum dipakai sebagai naskah.'));

      const focusIn = el('input');
      focusIn.type = 'text';
      focusIn.value = cachedFocus;
      focusIn.placeholder = 'Contoh: trik Excel & Google Sheets untuk pemula Indonesia';
      focusIn.oninput = () => {
        cachedFocus = focusIn.value;
      };
      card.append(field('Fokus Topik yang Dicari', focusIn));

      const promptBox = el('textarea', 'code-box');
      promptBox.readOnly = true;
      promptBox.rows = 6;
      promptBox.value = 'Klik "Siapkan Prompt" atau "Salin Prompt untuk AI"…';

      const loadPrompt = async () => {
        const q = encodeURIComponent(focusIn.value.trim() || 'IT untuk audiens Indonesia');
        const r = await fetch('/api/prompts?focus=' + q, { cache: 'no-store' });
        if (!r.ok) return '';
        const data = await r.json();
        promptBox.value = data.ideas;
        return data.ideas;
      };
      loadPrompt();

      const btnRow = el('div', 'btn-row');
      btnRow.append(
        btn('Salin Prompt untuk AI', 'btn-primary', async () => {
          const text = await loadPrompt();
          if (!text) return;
          try {
            await navigator.clipboard.writeText(text);
            toast('Prompt tersalin! Tempel ke Muse, ChatGPT, atau Gemini.');
          } catch {
            promptBox.select();
            toast('Prompt siap di kotak teks. Tekan Ctrl+C untuk menyalin.');
          }
        })
      );
      for (const [label, url] of [
        ['Buka Meta AI (Muse) ↗', 'https://www.meta.ai/'],
        ['Buka ChatGPT ↗', 'https://chatgpt.com/'],
        ['Buka Gemini ↗', 'https://gemini.google.com/'],
      ]) {
        const link = el('a', 'btn btn-sm', label);
        link.href = url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        btnRow.append(link);
      }
      card.append(field('1. Salin prompt ini ke agen AI Anda', promptBox), btnRow);

      const hr = el('hr');
      hr.style.cssText = 'border:0;border-top:1px solid var(--line);margin:20px 0';
      card.append(hr);

      const importBox = el('textarea', 'code-box');
      importBox.rows = 7;
      importBox.placeholder = '{"ideas": [ ... ]}  (Boleh dengan atau tanpa ```json```)';
      card.append(field('2. Tempel hasil JSON dari AI di sini', importBox, 'Harus berisi tepat 5 ide sesuai format yang diminta di prompt.'));

      const importBtn = btn('Impor 5 Ide ke Studio', 'btn-accent', async () => {
        if (!importBox.value.trim()) {
          toast('Tempel hasil JSON terlebih dahulu.', true);
          return;
        }
        importBtn.disabled = true;
        const ok = await apiAction('import_ideas', { payload: importBox.value });
        importBtn.disabled = false;
        if (ok) {
          importBox.value = '';
          activeTab = 'kurasi';
          toast('5 ide baru berhasil diimpor dari AI!');
        }
      });
      card.append(importBtn);

      if (state.ai && state.ai.enabled) {
        const apiCard = el('section', 'card');
        apiCard.append(
          el('h2', '', 'Mode Cepat: OpenAI API Aktif'),
          el('p', 'card-sub', 'Konfigurasi OpenAI API terdeteksi di komputer ini. Setiap permintaan dan pencarian web dapat dikenai biaya di akun OpenAI Anda.')
        );
        const consent = el('input');
        consent.type = 'checkbox';
        const consentRow = el('label', 'check-row');
        consentRow.append(consent, el('span', '', 'Saya memahami permintaan ini memakai kuota berbayar OpenAI API.'));
        apiCard.append(consentRow);
        const genBtn = btn('Cari 5 Ide via OpenAI API', 'btn-primary', async () => {
          if (!consent.checked) {
            toast('Centang persetujuan biaya terlebih dahulu.', true);
            return;
          }
          genBtn.disabled = true;
          const ok = await apiAction('generate_ideas', {
            focus: focusIn.value.trim() || 'IT untuk audiens Indonesia',
            confirm_cost: true,
          });
          genBtn.disabled = false;
          if (ok) {
            activeTab = 'kurasi';
            toast('5 ide dari OpenAI API berhasil dimuat.');
          }
        });
        apiCard.append(genBtn);
        root.append(card, apiCard);
      } else {
        root.append(card);
      }
      return;
    }

    // Default tab: Curated local / imported idea pool
    const card = el('section', 'card');
    const headRow = el('div', 'item-row');
    headRow.style.paddingTop = '0';
    headRow.style.borderBottom = '1px solid var(--line)';
    const left = el('div', 'item-main');
    left.append(
      el('strong', '', 'Pilihan Kelompok Ide #' + state.planning.batch + ' — Sumber: ' + state.planning.source),
      el('small', '', 'Klik "Pilih Ide Ini" untuk membuat draf karya baru dan membuka editor naskah.')
    );
    const nextBtn = btn('Tampilkan 5 Ide Lainnya', '', async () => {
      nextBtn.disabled = true;
      await apiAction('next_ideas', {});
      nextBtn.disabled = false;
    });
    headRow.append(left, nextBtn);
    card.append(headRow);

    const grid = el('div', 'idea-grid');
    grid.style.marginTop = '16px';
    for (const idea of state.planning.options) {
      const ic = el('article', 'idea-card');
      const meta = el('small', '', idea.category + ' · ' + idea.channel);
      meta.style.cssText = 'font-weight:700;color:var(--leaf);text-transform:uppercase;font-size:11.5px;letter-spacing:0.05em';
      ic.append(meta, el('h3', '', idea.title), el('p', '', idea.angle));
      const ver = el('p', '', 'Rencana bukti: ' + idea.verification);
      ver.style.color = 'var(--ink)';
      ic.append(ver);
      if (idea.monetization) {
        const mon = el('p', '', 'Peluang monetisasi: ' + idea.monetization);
        mon.style.fontSize = '12.5px';
        ic.append(mon);
      }
      if (idea.sources && idea.sources.length) {
        const srcWrap = el('div');
        for (const s of idea.sources) {
          const a = el('a', '', s.title);
          a.href = s.url;
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          a.style.cssText = 'display:block;font-size:12.5px;overflow-wrap:anywhere';
          srcWrap.append(a);
        }
        ic.append(srcWrap);
      }
      const chooseBtn = btn(idea.work_id ? 'Buka Karya Ini' : 'Pilih Ide Ini', idea.work_id ? '' : 'btn-primary', async () => {
        chooseBtn.disabled = true;
        const ok = idea.work_id
          ? await apiAction('activate', { target: idea.work_id })
          : await apiAction('select_idea', { batch: state.planning.batch, slot: idea.slot });
        chooseBtn.disabled = false;
        if (ok) {
          toast(idea.work_id ? 'Karya dibuka.' : 'Ide dipilih! Silakan lengkapi naskah & bukti.');
          setView('naskah');
        }
      });
      ic.append(chooseBtn);
      grid.append(ic);
    }
    card.append(grid);
    root.append(card);
  }

  return { render };
})();
