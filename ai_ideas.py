"""Validate external idea batches and optionally request OpenAI web research."""
import json
import os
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

def prompt(focus='IT untuk audiens Indonesia'):
    return ('Anda membantu editor Sin Studio 21. Cari lima ide video pendek IT yang beragam. '
            'Utamakan manfaat praktis, pertumbuhan audiens, dan peluang monetisasi yang wajar. '
            'Bedakan fakta dari hipotesis. Sertakan rencana verifikasi dan tautan sumber primer '
            'yang benar-benar ditemukan. Jika tidak bisa menelusuri web, jelaskan keterbatasan '
            'di research_note dan gunakan sources kosong. Jangan mengarang sumber atau angka. '
            'Kembalikan hanya JSON sesuai skema ini. Setiap ide harus memiliki semua kolom. '
            'channel gunakan YouTube Shorts, TikTok, Instagram Reels, atau Facebook Reels.\n'
            'Fokus: ' + focus + '\nSkema JSON:\n' + json.dumps(SCHEMA, ensure_ascii=False))

def configuration():
    return {'enabled': os.environ.get('SIN_OPENAI_ENABLED') == '1' and
            bool(os.environ.get('OPENAI_API_KEY')) and bool(os.environ.get('SIN_OPENAI_MODEL')),
            'model': os.environ.get('SIN_OPENAI_MODEL', '')}

def validate(payload):
    if isinstance(payload, str):
        if len(payload) > 45000: raise ValueError('JSON terlalu panjang.')
        try: payload = json.loads(payload)
        except json.JSONDecodeError as exc: raise ValueError('JSON tidak valid. Tempel objek JSON tanpa blok kode.') from exc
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
        if clean['title'].casefold() in titles: raise ValueError('Judul ide harus berbeda.')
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

def generate(focus):
    cfg = configuration()
    if not cfg['enabled']: raise ValueError('OpenAI API belum dikonfigurasi.')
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
        if len(raw) > 2_000_000: raise ValueError('Respons API terlalu besar.')
        data = json.loads(raw)
    except urllib.error.HTTPError as exc:
        raise ValueError('OpenAI API menolak permintaan (HTTP ' + str(exc.code) + '). Periksa konfigurasi dan kuota.') from None
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError('OpenAI API tidak dapat dihubungi atau respons tidak valid.') from exc
    if data.get('status') != 'completed': raise ValueError('Respons API belum selesai. Periksa penggunaan API sebelum mencoba lagi.')
    outputs = data.get('output', [])
    searches = [o for o in outputs if o.get('type') == 'web_search_call' and o.get('status') == 'completed']
    if not searches: raise ValueError('Pencarian web tidak selesai. Hasil tidak disimpan.')
    known = {s.get('url', '').rstrip('/') for o in searches for s in o.get('action', {}).get('sources', []) if isinstance(s, dict)}
    texts = []
    for o in outputs:
        if o.get('type') != 'message': continue
        for part in o.get('content', []):
            if part.get('type') == 'refusal': raise ValueError('Permintaan ditolak oleh model.')
            if part.get('type') == 'output_text':
                texts.append(part.get('text', ''))
                known.update(a.get('url', '').rstrip('/') for a in part.get('annotations', []) if a.get('type') == 'url_citation')
    result = validate(''.join(texts))
    if any(not idea['sources'] for idea in result):
        raise ValueError('Setiap ide riset API harus menyertakan setidaknya satu sumber.')
    if any(s['url'].rstrip('/') not in known for idea in result for s in idea['sources']):
        raise ValueError('Ada tautan yang tidak cocok dengan hasil pencarian. Hasil tidak disimpan.')
    return result
