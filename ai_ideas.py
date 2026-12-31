"""Validate AI idea/script batches and optionally call OpenAI-compatible APIs (Meta Muse, OpenAI, Gemini)."""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

FIELDS = ('category', 'title', 'angle', 'verification', 'channel', 'monetization', 'research_note')
SOURCE_SCHEMA = {'type': 'object', 'properties': {'title': {'type': 'string'}, 'url': {'type': 'string'}},
                 'required': ['title', 'url'], 'additionalProperties': False}
IDEA_SCHEMA = {'type': 'object', 'properties': {
    **{k: {'type': 'string'} for k in FIELDS},
    'sources': {'type': 'array', 'items': SOURCE_SCHEMA}},
    'required': [*FIELDS, 'sources'], 'additionalProperties': False}
SCHEMA = {'type': 'object', 'properties': {'ideas': {'type': 'array', 'items': IDEA_SCHEMA}},
          'required': ['ideas'], 'additionalProperties': False}

SCRIPT_DRAFT_SCHEMA = {
    'type': 'object',
    'properties': {
        'hooks': {'type': 'array', 'items': {'type': 'string'}},
        'scenes': {'type': 'array', 'items': {'type': 'string'}},
        'visual_notes': {'type': 'array', 'items': {'type': 'string'}},
        'proof_checklist': {'type': 'array', 'items': {'type': 'string'}},
        'seo_title': {'type': 'string'},
        'description': {'type': 'string'},
        'hashtags': {'type': 'string'},
        'tags': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['hooks', 'scenes', 'seo_title', 'description', 'hashtags', 'tags'],
    'additionalProperties': False,
}


def strip_code_fences(raw):
    """Strip optional ```json ... ``` markdown fences pasted from AI chat apps."""
    text = str(raw or '').strip()
    match = re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```', text, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text


def prompt(focus='IT untuk audiens Indonesia'):
    return (
        'Anda membantu editor Sin Studio 21 (channel YouTube Shorts IT/teknologi Indonesia, tanpa wajah). '
        'Cari lima ide video pendek IT yang beragam dan dicari orang Indonesia. '
        'Utamakan manfaat praktis, potensi pencarian (SEO), hook kuat 3 detik pertama, bukti demo nyata '
        '(agar aman dari kebijakan konten inautentik YouTube YPP), pertumbuhan audiens, dan peluang monetisasi yang wajar. '
        'Bedakan fakta dari hipotesis. Sertakan rencana verifikasi dan tautan sumber primer '
        'yang benar-benar ditemukan. Jika tidak bisa menelusuri web, jelaskan keterbatasan '
        'di research_note dan gunakan sources kosong. Jangan mengarang sumber atau angka. '
        'Kembalikan hanya objek JSON sesuai skema berikut (setiap ide wajib memiliki semua kolom). '
        'channel gunakan YouTube Shorts, TikTok, Instagram Reels, atau Facebook Reels.\n'
        'Fokus: ' + str(focus or 'IT untuk audiens Indonesia').strip() + '\nSkema JSON:\n'
        + json.dumps(SCHEMA, ensure_ascii=False)
    )


def script_prompt(work):
    """Prompt for Muse / Meta AI, ChatGPT, or Gemini to draft a 6-scene YouTube Shorts script + SEO pack."""
    title = str(work.get('title') or '').strip()
    code = str(work.get('code') or 'IT-001')
    proof = str(work.get('proof') or '').strip()
    script = str(work.get('script') or '').strip()
    series = str((work.get('seo') or {}).get('series') or 'Langsung Beres')
    return (
        f'Anda adalah penulis naskah senior YouTube Shorts Indonesia untuk Sin Studio 21 ({code}, seri: {series}). '
        'Susun draf naskah 6 adegan yang padat (target baca 30–50 detik, bahasa santai tapi akurat, tanpa basa-basi) '
        'serta paket SEO siap tempel ke YouTube Studio.\n'
        'Aturan wajib:\n'
        '1. Adegan 1 = HOOK (maks 12 kata, memicu rasa penasaran di 3 detik pertama).\n'
        '2. Adegan 2 = MASALAH nyata pengguna HP/laptop Indonesia.\n'
        '3. Adegan 3 = DEMO/BUKTI 1 (langkah atau angka dari bahan yang benar-benar ada; tandai dengan jelas jika masih perlu diuji).\n'
        '4. Adegan 4 = DEMO/BUKTI 2 atau perbandingan.\n'
        '5. Adegan 5 = HASIL & BATASAN jujur (kapan tips ini tidak berlaku).\n'
        '6. Adegan 6 = AJAKAN (CTA singkat untuk simpan/komentar/follow).\n'
        '7. Jangan mengarang hasil uji, angka, atau tautan sumber.\n'
        '8. Buat 3 variasi hook, 1 judul SEO (<=60 karakter ideal, maks 100), deskripsi singkat, '
        'hashtag (#Shorts + 2–3 relevan), dan 5–10 tag.\n'
        '9. Kembalikan HANYA objek JSON valid sesuai skema di bawah.\n\n'
        f'Topik/Judul: {title}\n'
        f'Catatan Bukti Saat Ini:\n{proof}\n\n'
        f'Draf Saat Ini:\n{script}\n\n'
        'Skema JSON:\n' + json.dumps(SCRIPT_DRAFT_SCHEMA, ensure_ascii=False)
    )


def review_prompt(work):
    """Prompt to ask Muse / ChatGPT / Gemini to audit hook, retention, clarity, and factual claims."""
    title = str(work.get('title') or '').strip()
    script = str(work.get('script') or '').strip()
    proof = str(work.get('proof') or '').strip()
    seo = work.get('seo') or {}
    return (
        'Anda adalah analis senior YouTube Shorts Indonesia. Evaluasi draf video berikut secara jujur dan praktis:\n'
        '1. Kekuatan HOOK 3 detik pertama (apakah orang berhenti scroll?). Beri 2 usulan perbaikan.\n'
        '2. Retensi & alur (kalimat mana yang terlalu panjang, bertele-tele, atau membingungkan bagi orang awam?).\n'
        '3. Akurasi & bukti (klaim mana yang belum didukung bukti nyata atau berisiko dianggap konten massal YPP?).\n'
        '4. Judul SEO & hashtag (apakah jelas, menarik, dan tidak clickbait kosong?).\n'
        '5. Beri 1 saran visual/screenshot paling kuat untuk membuktikan isi video.\n\n'
        f'Judul Karya: {title}\n'
        f'Judul SEO: {seo.get("seo_title", "")}\n'
        f'Hashtag: {seo.get("hashtags", "")}\n'
        f'Bukti:\n{proof}\n\n'
        f'Naskah:\n{script}\n'
    )


def configuration():
    """Legacy OpenAI configuration check kept compatible with existing tests."""
    return {'enabled': os.environ.get('SIN_OPENAI_ENABLED') == '1' and
            bool(os.environ.get('OPENAI_API_KEY')) and bool(os.environ.get('SIN_OPENAI_MODEL')),
            'model': os.environ.get('SIN_OPENAI_MODEL', '')}


def provider_status():
    """Detect optional direct API providers (Meta Model API / Muse, OpenAI, Gemini)."""
    meta_key = os.environ.get('META_API_KEY') or os.environ.get('MODEL_API_KEY') or ''
    gemini_key = os.environ.get('GEMINI_API_KEY') or ''
    openai_cfg = configuration()
    selected = os.environ.get('SIN_AI_PROVIDER', '').strip().lower()

    providers = {
        'meta': {
            'label': 'Meta Model API (Muse)',
            'configured': bool(meta_key),
            'model': os.environ.get('SIN_META_MODEL', 'muse-spark-1.3'),
            'base_url': os.environ.get('SIN_META_BASE_URL', 'https://api.meta.ai/v1').rstrip('/'),
            'note': 'Public preview Meta Model API (ketersediaan di luar AS dapat terbatas). Mode salin-tempel Muse tetap tersedia gratis.',
        },
        'openai': {
            'label': 'OpenAI API',
            'configured': openai_cfg['enabled'],
            'model': openai_cfg['model'],
            'base_url': 'https://api.openai.com/v1',
            'note': 'Mendukung pencarian web otomatis untuk riset ide.',
        },
        'gemini': {
            'label': 'Google Gemini API',
            'configured': bool(gemini_key),
            'model': os.environ.get('SIN_GEMINI_MODEL', 'gemini-2.5-flash'),
            'base_url': 'https://generativelanguage.googleapis.com/v1beta/openai',
            'note': 'Mendukung endpoint OpenAI-compatible untuk draf naskah & SEO.',
        },
    }

    active = None
    if selected in providers and providers[selected]['configured']:
        active = selected
    else:
        for key in ('meta', 'openai', 'gemini'):
            if providers[key]['configured']:
                active = key
                break

    return {
        'mode': 'api' if active else 'manual',
        'active_provider': active or '',
        'providers': providers,
    }


def call_api_json(system_prompt, user_prompt, provider=None):
    """Call an OpenAI-compatible /chat/completions endpoint for Meta Muse, OpenAI, or Gemini."""
    st = provider_status()
    chosen = (provider or st['active_provider'] or '').strip().lower()
    if chosen not in st['providers'] or not st['providers'][chosen]['configured']:
        raise ValueError(
            'API AI belum dikonfigurasi. Gunakan mode salin-tempel gratis ke Muse, ChatGPT, atau Gemini, '
            'atau isi kunci API di file .env lokal.'
        )
    info = st['providers'][chosen]
    if chosen == 'meta':
        api_key = os.environ.get('META_API_KEY') or os.environ.get('MODEL_API_KEY')
    elif chosen == 'gemini':
        api_key = os.environ.get('GEMINI_API_KEY')
    else:
        api_key = os.environ.get('OPENAI_API_KEY')

    body = {
        'model': info['model'],
        'messages': [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_prompt},
        ],
        'temperature': 0.5,
    }
    url = info['base_url'] + '/chat/completions'
    req = urllib.request.Request(
        url,
        json.dumps(body).encode('utf-8'),
        {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError('Respons API terlalu besar.')
        data = json.loads(raw)
    except urllib.error.HTTPError as exc:
        raise ValueError(f'{info["label"]} menolak permintaan (HTTP {exc.code}). Periksa kunci API, region, atau kuota.') from None
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f'{info["label"]} tidak dapat dihubungi atau respons tidak valid.') from exc

    choices = data.get('choices') or []
    if not choices:
        raise ValueError(f'{info["label"]} tidak mengembalikan jawaban.')
    content = (choices[0].get('message') or {}).get('content', '')
    if not content:
        raise ValueError('Jawaban API kosong.')
    return content


def validate(payload):
    if isinstance(payload, str):
        payload = strip_code_fences(payload)
        if len(payload) > 45000:
            raise ValueError('JSON terlalu panjang.')
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError('JSON tidak valid. Salin objek JSON hasil dari AI (Muse, ChatGPT, atau Gemini).') from exc
    if not isinstance(payload, dict) or set(payload) != {'ideas'} or not isinstance(payload['ideas'], list) or len(payload['ideas']) != 5:
        raise ValueError('JSON harus berisi tepat lima ide pada kolom ideas.')
    result, titles = [], set()
    limits = dict(category=60, title=180, angle=700, verification=700, channel=40, monetization=500, research_note=1000)
    for item in payload['ideas']:
        if not isinstance(item, dict) or set(item) != set(FIELDS) | {'sources'}:
            raise ValueError('Kolom ide tidak sesuai skema.')
        clean = {}
        for field in FIELDS:
            value = item[field]
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > limits[field]:
                raise ValueError('Kolom tidak valid: ' + field)
            clean[field] = value.strip()
        if clean['channel'] not in ('YouTube Shorts', 'TikTok', 'Instagram Reels', 'Facebook Reels'):
            raise ValueError('Kanal ide tidak valid.')
        if clean['title'].casefold() in titles:
            raise ValueError('Judul ide harus berbeda.')
        titles.add(clean['title'].casefold())
        if not isinstance(item['sources'], list) or len(item['sources']) > 6:
            raise ValueError('Maksimal enam sumber per ide.')
        clean['sources'] = []
        for source in item['sources']:
            if not isinstance(source, dict) or set(source) != {'title', 'url'}:
                raise ValueError('Format sumber tidak valid.')
            title, url = source['title'], source['url']
            if not isinstance(title, str) or not title.strip() or len(title) > 200 or not isinstance(url, str) or len(url) > 2000:
                raise ValueError('Judul atau URL sumber tidak valid.')
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('Sumber harus berupa URL HTTP atau HTTPS tanpa kredensial.')
            clean['sources'].append({'title': title.strip(), 'url': url})
        result.append(clean)
    return result


def validate_script_draft(payload):
    """Validate a pasted 6-scene YouTube script + SEO JSON draft from Muse/ChatGPT/Gemini."""
    if isinstance(payload, str):
        payload = strip_code_fences(payload)
        if len(payload) > 45000:
            raise ValueError('JSON terlalu panjang.')
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError('JSON naskah tidak valid. Tempel seluruh blok JSON dari AI Anda.') from exc
    if not isinstance(payload, dict):
        raise ValueError('Format JSON harus berupa objek.')
    scenes = payload.get('scenes')
    if not isinstance(scenes, list) or len(scenes) != 6 or any(not isinstance(x, str) or not x.strip() for x in scenes):
        raise ValueError('Kolom scenes harus berisi tepat 6 kalimat/adegan yang tidak kosong.')
    clean_scenes = [' '.join(s.split())[:700] for s in scenes]

    raw_hooks = payload.get('hooks') or []
    if not isinstance(raw_hooks, list):
        raise ValueError('Kolom hooks harus berupa daftar teks.')
    hooks = [' '.join(str(h).split())[:180] for h in raw_hooks if str(h).strip()][:3]
    if not hooks:
        hooks = [clean_scenes[0][:180]]

    seo_title = str(payload.get('seo_title') or '').strip()
    if not seo_title:
        seo_title = hooks[0]
    seo_title = seo_title[:100]

    description = str(payload.get('description') or '').strip()[:5000]
    hashtags = str(payload.get('hashtags') or '#Shorts #Teknologi #TipsIT').strip()[:400]
    if '#shorts' not in hashtags.casefold():
        hashtags = ('#Shorts ' + hashtags).strip()[:400]

    raw_tags = payload.get('tags') or []
    if isinstance(raw_tags, str):
        tags = [t.strip().lstrip('#')[:60] for t in raw_tags.split(',') if t.strip()][:15]
    elif isinstance(raw_tags, list):
        tags = [str(t).strip().lstrip('#')[:60] for t in raw_tags if str(t).strip()][:15]
    else:
        tags = []

    raw_visuals = payload.get('visual_notes') or []
    visual_notes = []
    if isinstance(raw_visuals, list):
        visual_notes = [' '.join(str(v).split())[:300] for v in raw_visuals][:6]
    while len(visual_notes) < 6:
        visual_notes.append('')

    raw_checks = payload.get('proof_checklist') or []
    proof_checklist = []
    if isinstance(raw_checks, list):
        proof_checklist = [' '.join(str(c).split())[:240] for c in raw_checks if str(c).strip()][:8]

    return {
        'hooks': hooks,
        'scenes': clean_scenes,
        'visual_notes': visual_notes,
        'proof_checklist': proof_checklist,
        'seo_title': seo_title,
        'description': description,
        'hashtags': hashtags,
        'tags': tags,
    }


def generate(focus):
    cfg = configuration()
    if not cfg['enabled']:
        raise ValueError('OpenAI API belum dikonfigurasi.')
    if not isinstance(focus, str) or not 3 <= len(focus.strip()) <= 300:
        raise ValueError('Fokus harus 3 sampai 300 karakter.')
    body = {'model': cfg['model'], 'input': prompt(focus.strip()) + '\nGunakan pencarian web sebelum menyusun ide.',
            'tools': [{'type': 'web_search'}], 'tool_choice': 'required', 'max_tool_calls': 3,
            'max_output_tokens': 6000, 'store': False,
            'include': ['web_search_call.action.sources'],
            'text': {'format': {'type': 'json_schema', 'name': 'studio_ideas', 'strict': True, 'schema': SCHEMA}}}
    req = urllib.request.Request('https://api.openai.com/v1/responses', json.dumps(body).encode(),
                                 {'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY'],
                                  'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError('Respons API terlalu besar.')
        data = json.loads(raw)
    except urllib.error.HTTPError as exc:
        raise ValueError('OpenAI API menolak permintaan (HTTP ' + str(exc.code) + '). Periksa konfigurasi dan kuota.') from None
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError('OpenAI API tidak dapat dihubungi atau respons tidak valid.') from exc
    if data.get('status') != 'completed':
        raise ValueError('Respons API belum selesai. Periksa penggunaan API sebelum mencoba lagi.')
    outputs = data.get('output', [])
    searches = [o for o in outputs if o.get('type') == 'web_search_call' and o.get('status') == 'completed']
    if not searches:
        raise ValueError('Pencarian web tidak selesai. Hasil tidak disimpan.')
    known = {s.get('url', '').rstrip('/') for o in searches for s in o.get('action', {}).get('sources', []) if isinstance(s, dict)}
    texts = []
    for o in outputs:
        if o.get('type') != 'message':
            continue
        for part in o.get('content', []):
            if part.get('type') == 'refusal':
                raise ValueError('Permintaan ditolak oleh model.')
            if part.get('type') == 'output_text':
                texts.append(part.get('text', ''))
                known.update(a.get('url', '').rstrip('/') for a in part.get('annotations', []) if a.get('type') == 'url_citation')
    result = validate(''.join(texts))
    if any(not idea['sources'] for idea in result):
        raise ValueError('Setiap ide riset API harus menyertakan setidaknya satu sumber.')
    if any(s['url'].rstrip('/') not in known for idea in result for s in idea['sources']):
        raise ValueError('Ada tautan yang tidak cocok dengan hasil pencarian. Hasil tidak disimpan.')
    return result
