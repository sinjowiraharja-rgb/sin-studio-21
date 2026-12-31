import os, sqlite3, json, threading, secrets, re, shutil, datetime as dt, math
from urllib.parse import urlsplit
from contextlib import contextmanager
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import bridge
import ideas
import ai_ideas
from media import render, available
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('SIN_DATA',ROOT/'Data'))
DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'studio.sqlite'
PORT=int(os.environ.get('SIN_PORT','8791'))
HOST=f'127.0.0.1:{PORT}'
TOKEN=secrets.token_urlsafe(24)
LOCK=threading.RLock()
RENDERING=threading.Event()
GENERATION_LOCK=threading.Lock()
SCRIPT='Dua tabel ini sama besar. Kenapa ukuran ZIP-nya beda jauh? Pada data latihan, ZIP A acak 20.078 byte dan ZIP B terurut 1.121 byte. Keduanya menggunakan DEFLATE tingkat 6. Hasil ini berlaku untuk data yang diuji.'
PROOF='Dua CSV masing-masing 220.021 byte. ZIP A acak 20.078 byte dan ZIP B terurut 1.121 byte. DEFLATE tingkat 6.'
@contextmanager
def conn():
 c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row
 c.execute('PRAGMA foreign_keys=ON')
 try:
  yield c
  c.commit()
 finally: c.close()
def initialize():
 with conn() as c:
  c.executescript("""CREATE TABLE IF NOT EXISTS work(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, title TEXT NOT NULL, current_version INTEGER NOT NULL, revision INTEGER NOT NULL, stage TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS script_versions(work_id INTEGER NOT NULL REFERENCES work(id),version INTEGER NOT NULL,script TEXT NOT NULL,proof TEXT NOT NULL,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(work_id,version));
  CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY,work_id INTEGER NOT NULL REFERENCES work(id),version INTEGER NOT NULL,decision TEXT NOT NULL,reason TEXT NOT NULL DEFAULT '',created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
  CREATE TABLE IF NOT EXISTS requests(request_id TEXT PRIMARY KEY,body TEXT NOT NULL,result TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,work_id INTEGER NOT NULL,kind TEXT NOT NULL,version INTEGER NOT NULL,detail TEXT NOT NULL,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);""")
  c.execute("CREATE TABLE IF NOT EXISTS scene_checks(work_id INTEGER NOT NULL,version INTEGER NOT NULL,scene_key TEXT NOT NULL,status TEXT NOT NULL,note TEXT NOT NULL DEFAULT '',updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(work_id,version,scene_key))")
  c.execute("CREATE TABLE IF NOT EXISTS schedules(id INTEGER PRIMARY KEY,work_id INTEGER NOT NULL,version INTEGER NOT NULL,channel TEXT NOT NULL,planned TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'rencana',UNIQUE(work_id,version,channel,planned))")
  c.execute("CREATE TABLE IF NOT EXISTS metrics(id INTEGER PRIMARY KEY,work_id INTEGER NOT NULL,channel TEXT NOT NULL,metric TEXT NOT NULL,value REAL,unit TEXT NOT NULL,observed_at TEXT NOT NULL,source TEXT NOT NULL DEFAULT 'manual')")
  c.execute("CREATE TABLE IF NOT EXISTS publications(id INTEGER PRIMARY KEY,work_id INTEGER NOT NULL,version INTEGER NOT NULL,channel TEXT NOT NULL,url TEXT NOT NULL UNIQUE,published_at TEXT NOT NULL)")
  if not any(x['name']=='publication_id' for x in c.execute('PRAGMA table_info(metrics)')):
   c.execute('ALTER TABLE metrics ADD COLUMN publication_id INTEGER REFERENCES publications(id)')
  c.execute('CREATE TABLE IF NOT EXISTS studio_settings(id INTEGER PRIMARY KEY,active_work INTEGER NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS idea_batches(id INTEGER PRIMARY KEY,options TEXT NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS idea_selections(batch INTEGER NOT NULL,slot INTEGER NOT NULL,work_id INTEGER NOT NULL,PRIMARY KEY(batch,slot))')
  c.execute('CREATE TABLE IF NOT EXISTS idea_batch_meta(batch INTEGER PRIMARY KEY,source TEXT NOT NULL)')
  c.execute('INSERT OR IGNORE INTO studio_settings VALUES(1,1)')
  c.execute('INSERT OR IGNORE INTO idea_batches VALUES(1,?)',(json.dumps(ideas.options(1),ensure_ascii=False),))
  for batch in c.execute('SELECT id,options FROM idea_batches').fetchall():
   if c.execute('SELECT 1 FROM idea_batch_meta WHERE batch=?',(batch['id'],)).fetchone():continue
   options=json.loads(batch['options']);changed=False
   for idea in options:
    if idea.get('monetization')==ideas.OLD_MONETIZATION:
     idea['monetization']=ideas.MONETIZATION.get(idea.get('category'),ideas.OLD_MONETIZATION);changed=True
   if changed:c.execute('UPDATE idea_batches SET options=? WHERE id=?',(json.dumps(options,ensure_ascii=False),batch['id']))
  if not c.execute('SELECT 1 FROM work WHERE id=1').fetchone():
   c.execute("INSERT INTO work VALUES(1,'IT-001','Ukuran CSV sama, kok ZIP-nya beda jauh?',1,1,'review')")
   c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(1,1,?,?)',(SCRIPT,PROOF))
def script_scenes(script):
 # Keep the six QC slots aligned with the approved script, including revisions.
 parts=[p.strip() for p in re.split(r'(?<=[.!?])\s+|\n+',script) if p.strip()]
 if len(script.split())<6:raise ValueError('Naskah perlu minimal enam kata untuk enam adegan.')
 while len(parts)>6:
  i=min(range(len(parts)-1),key=lambda n:len((parts[n]+' '+parts[n+1]).split()))
  parts[i:i+2]=[parts[i]+' '+parts[i+1]]
 while len(parts)<6:
  i=max(range(len(parts)),key=lambda n:len(parts[n].split()))
  words=parts[i].split();mid=len(words)//2
  parts[i:i+1]=[' '.join(words[:mid]),' '.join(words[mid:])]
 return parts
def active_id(c):
 return c.execute('SELECT active_work FROM studio_settings WHERE id=1').fetchone()[0]
def get_state(work_id=None):
 with conn() as c:
  wid=active_id(c) if work_id is None else int(work_id)
  row=c.execute('SELECT * FROM work WHERE id=?',(wid,)).fetchone()
  if not row:raise ValueError('Karya tidak ditemukan.')
  w=dict(row)
  ver=c.execute('SELECT script,proof FROM script_versions WHERE work_id=? AND version=?',(wid,w['current_version'])).fetchone()
  w.update(dict(ver));w['media']=f'/media/{w["code"]}-v{w["current_version"]}.mp4' if media_path(w['current_version'],w['code']).is_file() else ''
  pkg=DATA/'Siap unggah'/f'{w["code"]}-v{w["current_version"]}';w['package']=str(pkg.relative_to(DATA)) if pkg.is_dir() else ''
  w['decisions']=[dict(x) for x in c.execute('SELECT version,decision,reason,created FROM decisions WHERE work_id=? ORDER BY id DESC LIMIT 20',(wid,))]
  scene_lines=script_scenes(w['script'])
  checks={r['scene_key']:dict(r) for r in c.execute('SELECT scene_key,status,note FROM scene_checks WHERE work_id=? AND version=?',(wid,w['current_version']))}
  w['scenes']=[dict(scene_key=f'S{i+1}',text=t,**{k:checks.get(f'S{i+1}',{}).get(k,v) for k,v in [('status','pending'),('note','')]}) for i,t in enumerate(scene_lines)]
  w['schedules']=[dict(x) for x in c.execute('SELECT version,channel,planned,state FROM schedules WHERE work_id=? ORDER BY planned',(wid,))]
  w['publications']=[dict(x) for x in c.execute('SELECT id,version,channel,url,published_at FROM publications WHERE work_id=? ORDER BY published_at DESC',(wid,))]
  w['metrics']=[dict(x) for x in c.execute('SELECT publication_id,channel,metric,value,unit,observed_at,source FROM metrics WHERE work_id=? ORDER BY observed_at DESC',(wid,))]
  w['works']=[dict(x) for x in c.execute('SELECT id,code,title,stage FROM work ORDER BY id DESC')]
  batch=c.execute('SELECT * FROM idea_batches ORDER BY id DESC LIMIT 1').fetchone()
  selected={r['slot']:r['work_id'] for r in c.execute('SELECT slot,work_id FROM idea_selections WHERE batch=?',(batch['id'],))}
  meta=c.execute('SELECT source FROM idea_batch_meta WHERE batch=?',(batch['id'],)).fetchone()
  w['planning']={'batch':batch['id'],'source':meta['source'] if meta else 'Kurasi lokal',
                 'options':[dict(x,slot=i,work_id=selected.get(i)) for i,x in enumerate(json.loads(batch['options']))]}
  w['ai']={'enabled':ai_ideas.configuration()['enabled'],'prompt':ai_ideas.prompt()}
  return w
def media_path(version=1,code='IT-001'):
 return DATA/'media'/f'{code}-v{version}.mp4'
def require_verified_proof(proof):
 if proof.strip().casefold().startswith('belum diverifikasi'):
  raise ValueError('Ganti catatan Belum diverifikasi dengan hasil pemeriksaan dan sumber yang benar-benar Anda cek.')
def require_specific_script(script):
 if any(marker in script for marker in ('[Masukkan ', '[Jelaskan ', '[Tutup ', 'Tunjukkan contoh langkah demi langkah. Jelaskan hasil yang benar-benar diamati.')):
  raise ValueError('Lengkapi contoh, hasil, dan batasan pada naskah. Hapus semua kalimat panduan.')
def render_work(w):
 if w['stage']!='approved':raise Conflict('Render ditolak. Setujui versi naskah terlebih dahulu.')
 if not available():raise ValueError('FFmpeg atau Pillow belum tersedia.')
 parts=script_scenes(w['script'])
 out=media_path(w['current_version'],w['code']);out.parent.mkdir(parents=True,exist_ok=True)
 render(dict(brand='Sin Studio 21',lines=parts,seconds=28),out)
 return out
class Conflict(Exception):pass
def generate_batch(d):
 if not isinstance(d.get('request_id'),str) or not 8<=len(d['request_id'])<=80:raise ValueError('Permintaan tidak valid.')
 if d.get('confirm_cost') is not True:raise ValueError('Konfirmasi biaya API diperlukan.')
 if not GENERATION_LOCK.acquire(blocking=False):raise Conflict('Riset API lain sedang berjalan.')
 try:
  with conn() as c:
   old=c.execute('SELECT body,result FROM requests WHERE request_id=?',(d['request_id'],)).fetchone()
   if old:
    if old['body']!=json.dumps(d,sort_keys=True,ensure_ascii=False):raise Conflict('ID permintaan sudah dipakai.')
    return json.loads(old['result'])
   w=c.execute('SELECT * FROM work WHERE id=?',(active_id(c),)).fetchone()
   if d.get('work_id')!=w['id'] or d.get('revision')!=w['revision'] or d.get('version')!=w['current_version']:
    raise Conflict('Karya aktif berubah. Muat ulang.')
  generated=ai_ideas.generate(d.get('focus'))
  return act(d,generated=generated)
 finally:GENERATION_LOCK.release()
def act(d,generated=None):
 if isinstance(d,dict) and d.get('op')=='generate_ideas' and generated is None:return generate_batch(d)
 if not isinstance(d,dict) or not isinstance(d.get('request_id'),str) or not 8<=len(d['request_id'])<=80:raise ValueError('Permintaan tidak valid.')
 with LOCK,conn() as c:
  c.execute('BEGIN IMMEDIATE')
  old=c.execute('SELECT body,result FROM requests WHERE request_id=?',(d['request_id'],)).fetchone()
  body=json.dumps(d,sort_keys=True,ensure_ascii=False)
  if old:
   if old['body']!=body:raise Conflict('ID permintaan sudah dipakai untuk tindakan lain.')
   return json.loads(old['result'])
  wid=active_id(c)
  w=c.execute('SELECT * FROM work WHERE id=?',(wid,)).fetchone()
  if d.get('work_id',wid)!=wid:raise Conflict('Karya aktif berubah. Muat ulang sebelum melanjutkan.')
  if d.get('revision')!=w['revision'] or d.get('version')!=w['current_version']:raise Conflict('Versi telah berubah. Muat ulang dan periksa versi terbaru.')
  op=d.get('op')
  if op in ('import_ideas','generate_ideas'):
   options=generated if op=='generate_ideas' else ai_ideas.validate(d.get('payload'))
   if options is None:raise ValueError('Hasil riset kosong.')
   batch=c.execute('SELECT MAX(id)+1 FROM idea_batches').fetchone()[0]
   c.execute('INSERT INTO idea_batches VALUES(?,?)',(batch,json.dumps(options,ensure_ascii=False)))
   source='OpenAI + pencarian web' if op=='generate_ideas' else 'Impor manual'
   c.execute('INSERT INTO idea_batch_meta VALUES(?,?)',(batch,source))
  elif op=='next_ideas':
   batch=c.execute('SELECT MAX(id)+1 FROM idea_batches').fetchone()[0]
   c.execute('INSERT INTO idea_batches VALUES(?,?)',(batch,json.dumps(ideas.options(batch),ensure_ascii=False)))
  elif op=='select_idea':
   batch,slot=d.get('batch'),d.get('slot')
   latest=c.execute('SELECT * FROM idea_batches ORDER BY id DESC LIMIT 1').fetchone()
   if batch!=latest['id'] or type(slot) is not int or not 0<=slot<5:raise Conflict('Pilihan ide berubah. Muat ulang.')
   picked=c.execute('SELECT work_id FROM idea_selections WHERE batch=? AND slot=?',(batch,slot)).fetchone()
   if picked:target=picked['work_id']
   else:
    idea=json.loads(latest['options'])[slot]
    target=c.execute('SELECT COALESCE(MAX(id),0)+1 FROM work').fetchone()[0]
    code=f'IT-{target:03}'
    script,proof=ideas.draft(idea)
    c.execute("INSERT INTO work VALUES(?,?,?,1,1,'revision')",(target,code,idea['title']))
    c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(?,1,?,?)',(target,script,proof))
    c.execute('INSERT INTO idea_selections VALUES(?,?,?)',(batch,slot,target))
    c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'idea_selected',1,?)",(target,idea['category']))
   c.execute('UPDATE studio_settings SET active_work=? WHERE id=1',(target,))
  elif op=='activate':
   target=d.get('target')
   if type(target) is not int or not c.execute('SELECT 1 FROM work WHERE id=?',(target,)).fetchone():raise ValueError('Karya tidak ditemukan.')
   c.execute('UPDATE studio_settings SET active_work=? WHERE id=1',(target,))
  elif op=='revise':
   reason=str(d.get('reason','')).strip()
   if not reason or len(reason)>500:raise ValueError('Isi alasan revisi, maksimal 500 karakter.')
   if w['stage']!='review':raise Conflict('Naskah tidak sedang menunggu tinjauan.')
   c.execute("INSERT INTO decisions(work_id,version,decision,reason) VALUES(?,?,'revisi',?)",(wid,w['current_version'],reason))
   c.execute("UPDATE work SET stage='revision',revision=revision+1 WHERE id=?",(wid,))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'revision',?,?)",(wid,w['current_version'],reason))
  elif op=='submit':
   if w['stage']!='revision':raise Conflict('Karya tidak dalam revisi.')
   script=str(d.get('script','')).strip();proof=str(d.get('proof','')).strip()
   if len(script.split())<6 or not proof or len(script)>5000 or len(proof)>3000:raise ValueError('Lengkapi naskah (minimal enam kata) dan bukti.')
   require_specific_script(script)
   require_verified_proof(proof)
   version=w['current_version']+1
   c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(?,?,?,?)',(wid,version,script,proof))
   c.execute("UPDATE work SET stage='review',current_version=?,revision=revision+1 WHERE id=?",(version,wid))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'submit',?,'Naskah diajukan kembali')",(wid,version))
  elif op=='approve':
   if w['stage']!='review':raise Conflict('Naskah tidak sedang menunggu tinjauan.')
   proof=c.execute('SELECT proof FROM script_versions WHERE work_id=? AND version=?',(wid,w['current_version'])).fetchone()['proof']
   script=c.execute('SELECT script FROM script_versions WHERE work_id=? AND version=?',(wid,w['current_version'])).fetchone()['script']
   require_specific_script(script)
   require_verified_proof(proof)
   c.execute("INSERT INTO decisions(work_id,version,decision) VALUES(?,?,'setuju')",(wid,w['current_version']))
   c.execute("UPDATE work SET stage='approved',revision=revision+1 WHERE id=?",(wid,))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'approve',?,'Naskah disetujui')",(wid,w['current_version']))
  elif op=='render':
   render_state=dict(w,script=c.execute('SELECT script FROM script_versions WHERE work_id=? AND version=?',(wid,w['current_version'])).fetchone()['script'])
   if w['stage']!='approved':raise Conflict('Render ditolak. Setujui versi naskah terlebih dahulu.')
   RENDERING.set()
   try:
    if os.environ.get('SIN_BRIDGE','1')=='1':bridge.send(bridge.render_event(render_state,'turn.start'))
    out=render_work(render_state)
   except Exception:
    if os.environ.get('SIN_BRIDGE','1')=='1':bridge.send(bridge.render_event(render_state,'turn.failed'))
    raise
   finally:RENDERING.clear()
   c.execute("UPDATE work SET stage='rendered',revision=revision+1 WHERE id=?",(wid,))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'render',?,?)",(wid,w['current_version'],str(out.name)))
   for i in range(1,7):c.execute("INSERT OR REPLACE INTO scene_checks(work_id,version,scene_key,status,note) VALUES(?,?,?,'pending','')",(wid,w['current_version'],f'S{i}'))
  elif op=='qc_scene':
   if w['stage'] not in ('rendered','ready'):raise Conflict('QC adegan tersedia setelah render.')
   key=str(d.get('scene_key',''));status=str(d.get('status',''));note=str(d.get('note','')).strip()
   if key not in {f'S{i}' for i in range(1,7)} or status not in ('pass','fail'):raise ValueError('Adegan atau status QC tidak valid.')
   c.execute("INSERT OR REPLACE INTO scene_checks(work_id,version,scene_key,status,note) VALUES(?,?,?,?,?)",(wid,w['current_version'],key,status,note))
   c.execute("UPDATE work SET stage='rendered',revision=revision+1 WHERE id=?",(wid,))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'qc_scene',?,?)",(wid,w['current_version'],key+' '+status))
  elif op=='approve_video':
   if w['stage']!='rendered':raise Conflict('Video belum selesai dirender.')
   if d.get('checked')!='on':raise ValueError('Konfirmasi peninjauan video diperlukan.')
   qc=[x['status'] for x in c.execute('SELECT status FROM scene_checks WHERE work_id=? AND version=?',(wid,w['current_version']))]
   if len(qc)!=6 or any(x!='pass' for x in qc):raise Conflict('Semua enam adegan harus lulus QC sebelum paket disetujui.')
   out=media_path(w['current_version'],w['code']);folder=DATA/'Siap unggah'/f'{w["code"]}-v{w["current_version"]}';folder.mkdir(parents=True,exist_ok=True)
   for ext in ('.mp4','.srt','.png'):shutil.copyfile(out.with_suffix(ext),folder/f'video{ext}')
   script_text=c.execute('SELECT script FROM script_versions WHERE work_id=? AND version=?',(wid,w['current_version'])).fetchone()['script']
   (folder/'teks.txt').write_text(w['title']+'\n\n'+script_text,encoding='utf-8')
   (folder/'siap.json').write_text(json.dumps({'code':w['code'],'version':w['current_version'],'approved':dt.datetime.now().isoformat(timespec='minutes')},ensure_ascii=False,indent=2),encoding='utf-8')
   c.execute("UPDATE work SET stage='ready',revision=revision+1 WHERE id=?",(wid,))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'approve_video',?,'Paket siap unggah')",(wid,w['current_version']))
  elif op=='schedule':
   if w['stage']!='ready':raise Conflict('Buat paket siap unggah terlebih dahulu.')
   channel=str(d.get('channel','')).strip();planned=str(d.get('planned','')).strip()
   if channel not in ('YouTube Shorts','TikTok','Instagram Reels','Facebook Reels') or not planned:raise ValueError('Kanal dan waktu wajib diisi.')
   if dt.datetime.fromisoformat(planned)<=dt.datetime.now():raise ValueError('Pilih waktu yang akan datang.')
   c.execute('INSERT INTO schedules(work_id,version,channel,planned) VALUES(?,?,?,?)',(wid,w['current_version'],channel,planned))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'schedule',?,?)",(wid,w['current_version'],channel+' '+planned))
   c.execute('UPDATE work SET revision=revision+1 WHERE id=?',(wid,))
  elif op=='publish':
   if w['stage']!='ready':raise Conflict('Setujui paket sebelum mencatat unggahan.')
   channel=str(d.get('channel','')).strip();url=str(d.get('url','')).strip();published=str(d.get('published_at','')).strip()
   if channel not in ('YouTube Shorts','TikTok','Instagram Reels','Facebook Reels'):raise ValueError('Kanal tidak valid.')
   try:
    parsed=urlsplit(url);published_time=dt.datetime.fromisoformat(published)
   except ValueError as e:raise ValueError('URL atau waktu tayang tidak valid.') from e
   if len(url)>2048 or parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:
    raise ValueError('URL tayang harus HTTP atau HTTPS tanpa kredensial.')
   if published_time.tzinfo or published_time>dt.datetime.now():raise ValueError('Waktu tayang harus waktu lokal yang sudah berlalu.')
   c.execute('INSERT INTO publications(work_id,version,channel,url,published_at) VALUES(?,?,?,?,?)',(wid,w['current_version'],channel,url,published))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'publish',?,?)",(wid,w['current_version'],channel))
   c.execute('UPDATE work SET revision=revision+1 WHERE id=?',(wid,))
  elif op=='metric':
   publication=c.execute('SELECT * FROM publications WHERE id=? AND work_id=?',(d.get('publication_id'),wid)).fetchone()
   if not publication:raise ValueError('Pilih URL konten yang sudah tayang.')
   channel=publication['channel'];metric=str(d.get('metric','')).strip();unit=str(d.get('unit','')).strip();observed=str(d.get('observed_at','')).strip()
   if metric not in ('tayangan','tayangan_terlibat','persen_ditonton','subscriber_baru','pendapatan'):raise ValueError('Metrik tidak valid.')
   if unit not in ('count','percent','IDR'):raise ValueError('Satuan tidak valid.')
   expected='IDR' if metric=='pendapatan' else 'percent' if metric=='persen_ditonton' else 'count'
   if unit!=expected or not observed or d.get('value','')=='':raise ValueError('Satuan, waktu dan nilai wajib sesuai metrik.')
   try:value=float(d['value']);observed_time=dt.datetime.fromisoformat(observed)
   except ValueError as e:raise ValueError('Nilai atau waktu pengamatan tidak valid.') from e
   if not math.isfinite(value) or value<0 or (unit=='percent' and value>100) or (unit=='count' and not value.is_integer()):
    raise ValueError('Nilai metrik di luar rentang yang valid.')
   if observed_time.tzinfo or observed_time>dt.datetime.now() or observed_time<dt.datetime.fromisoformat(publication['published_at']):
    raise ValueError('Waktu pengamatan harus setelah tayang dan tidak di masa depan.')
   c.execute('INSERT INTO metrics(work_id,channel,metric,value,unit,observed_at,publication_id) VALUES(?,?,?,?,?,?,?)',(wid,channel,metric,value,unit,observed,publication['id']))
   c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'metric',?,?)",(wid,w['current_version'],'Metrik '+metric))
   c.execute('UPDATE work SET revision=revision+1 WHERE id=?',(wid,))
  else:raise ValueError('Tindakan tidak dikenal.')
  result={'ok':True}
  c.execute('INSERT INTO requests VALUES(?,?,?)',(d['request_id'],body,json.dumps(result)))
 if os.environ.get('SIN_BRIDGE','1')=='1':bridge.send(bridge.snapshot(get_state()))
 return result
class Handler(BaseHTTPRequestHandler):
 def reply(self,b,code=200,kind='application/json; charset=utf-8'):
  if not isinstance(b,bytes):b=json.dumps(b,ensure_ascii=False).encode()
  self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.headers.get('Host')!=HOST:return self.send_error(403)
  if self.path=='/':
   b=(ROOT/'office.html').read_text(encoding='utf-8').replace('</body>',(ROOT/'integration.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN)+'</body>')
   return self.reply(b.encode(),kind='text/html; charset=utf-8')
  if self.path=='/api/state':return self.reply(get_state())
  if self.path.startswith('/media/'):
   target=(DATA/'media'/Path(self.path.removeprefix('/media/')).name)
   if target.is_file():
    kinds={'.mp4':'video/mp4','.srt':'application/x-subrip','.png':'image/png'}
    return self.reply(target.read_bytes(),kind=kinds.get(target.suffix,'application/octet-stream'))
  if self.path=='/dashboard':return self.reply((ROOT/'dashboard.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).encode(),kind='text/html; charset=utf-8')
  if self.path=='/dashboard.css':return self.reply((ROOT/'dashboard.css').read_bytes(),kind='text/css; charset=utf-8')
  if self.path=='/planning.js':return self.reply((ROOT/'planning.js').read_bytes(),kind='text/javascript; charset=utf-8')
  if self.path=='/distribution.js':return self.reply((ROOT/'distribution.js').read_bytes(),kind='text/javascript; charset=utf-8')
  self.send_error(404)
 def do_POST(self):
  if self.path!='/api/action' or self.headers.get('Host')!=HOST or self.headers.get('Origin')!='http://'+HOST or self.headers.get('X-Sin-Token')!=TOKEN or self.headers.get('Content-Type')!='application/json':return self.reply({'error':'Sesi server berubah. Muat ulang halaman sebelum melanjutkan.'},403)
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=100000:raise ValueError('Ukuran permintaan tidak valid.')
   self.reply(act(json.loads(self.rfile.read(n))))
  except Conflict as e:self.reply({'error':str(e)},409)
  except (ValueError,TypeError,json.JSONDecodeError) as e:self.reply({'error':str(e)},400)
 def log_message(self,*args):pass
if __name__=='__main__':
 initialize()
 if os.environ.get('SIN_BRIDGE','1')=='1':
  bridge.send(bridge.snapshot(get_state()))
  def keep_office_updated():
   import time
   while True:
    time.sleep(300)
    if not RENDERING.is_set():bridge.send(bridge.snapshot(get_state()))
  threading.Thread(target=keep_office_updated,daemon=True).start()
 print('Sin Studio 21 · http://'+HOST,flush=True)
 ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
