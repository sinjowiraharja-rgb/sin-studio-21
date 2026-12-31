import os,sys,tempfile,unittest
from pathlib import Path
temp=tempfile.mkdtemp(prefix='sin-a1-')
os.environ['SIN_DATA']=temp
os.environ['SIN_BRIDGE']='0'
import server as s
import bridge
class A1(unittest.TestCase):
  def test_unverified_idea_cannot_advance(self):
   w=s.get_state()
   s.act(dict(op='select_idea',request_id='choose-unverified-1',work_id=w['id'],revision=w['revision'],
              version=w['current_version'],batch=1,slot=0))
   draft=s.get_state()
   with self.assertRaisesRegex(ValueError,'Belum diverifikasi'):
    s.act(dict(op='submit',request_id='submit-unverified-1',work_id=draft['id'],
               revision=draft['revision'],version=draft['current_version'],script='Contoh hasil uji saya dibuat dengan data latihan dan dicatat.',proof=draft['proof']))
   with self.assertRaisesRegex(ValueError,'Lengkapi contoh'):
    s.act(dict(op='submit',request_id='submit-template-1',work_id=draft['id'],
               revision=draft['revision'],version=draft['current_version'],script=draft['script'],proof='Hasil uji dicatat.'))
   self.assertEqual(s.get_state()['stage'],'revision')
   with s.conn() as c:
    c.execute("UPDATE work SET stage='review' WHERE id=?",(draft['id'],))
    c.execute('UPDATE script_versions SET script=? WHERE work_id=? AND version=?',('Naskah contoh ini berisi hasil uji yang dicatat dengan jelas.',draft['id'],draft['current_version']))
   review=s.get_state()
   with self.assertRaisesRegex(ValueError,'Belum diverifikasi'):
    s.act(dict(op='approve',request_id='approve-unverified-1',work_id=review['id'],
               revision=review['revision'],version=review['current_version']))
  def test_ai_import_and_selection(self):
   import ai_ideas, json, uuid
   items=[dict(category='Data',title=f'Ide {i}',angle='Contoh pengujian lokal',
               verification='Periksa dokumentasi',channel='YouTube Shorts',
               monetization='Seri edukasi',research_note='Perlu ditinjau',
               sources=[dict(title='Dokumentasi',url='https://example.org/docs')]) for i in range(5)]
   def action(op,**extra):
    w=s.get_state()
    return s.act(dict(op=op,request_id=uuid.uuid4().hex,work_id=w['id'],
                      revision=w['revision'],version=w['current_version'],**extra))
   action('import_ideas',payload=json.dumps({'ideas':items}))
   plan=s.get_state()['planning']
   self.assertEqual(plan['source'],'Impor manual')
   action('select_idea',batch=plan['batch'],slot=0)
   self.assertIn('https://example.org/docs',s.get_state()['proof'])
   with self.assertRaises(ValueError):ai_ideas.validate('{"ideas":[]}')
   items[0]['sources'][0]['url']='javascript:alert(1)'
   with self.assertRaises(ValueError):ai_ideas.validate({'ideas':items})
  def test_ai_generation_requires_consent_and_valid_sources(self):
   import ai_ideas, json, io, uuid
   from unittest.mock import patch
   items=[dict(category='Data',title=f'Ide {i}',angle='Contoh',verification='Cek',
               channel='YouTube Shorts',monetization='Seri',research_note='Catatan',
               sources=[dict(title='Dokumen',url='https://example.org/docs')]) for i in range(5)]
   response={'status':'completed','output':[
    {'type':'web_search_call','status':'completed','action':{'sources':[{'url':'https://example.org/docs'}]}},
    {'type':'message','content':[{'type':'output_text','text':json.dumps({'ideas':items})}]}]}
   env={'SIN_OPENAI_ENABLED':'1','OPENAI_API_KEY':'test-key','SIN_OPENAI_MODEL':'test-model'}
   with patch.dict(os.environ,env), patch('urllib.request.urlopen') as call:
    call.side_effect=lambda *a,**kw:io.BytesIO(json.dumps(response).encode())
    w=s.get_state()
    d=dict(op='generate_ideas',request_id=uuid.uuid4().hex,work_id=w['id'],
           revision=w['revision'],version=w['current_version'],focus='Data Indonesia',confirm_cost=False)
    with self.assertRaises(ValueError):s.act(d)
    call.assert_not_called()
    d['confirm_cost']=True
    s.act(d);s.act(d)
    self.assertEqual(call.call_count,1)
    self.assertEqual(s.get_state()['planning']['source'],'OpenAI + pencarian web')
    response['output'][0]['action']['sources']=[]
    with self.assertRaises(ValueError):ai_ideas.generate('Data Indonesia')
  def test_office_setup_links(self):
   import setup_office
   with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/'site/js').mkdir(parents=True)
    (root/'site/index.html').write_text('<div id="pdoing"></div>',encoding='utf8')
    (root/'site/js/main.js').write_text("  $('ptask').textContent = asker === d ? d.text : `${asker.name}: ${asker.text}`;",encoding='utf8')
    setup_office.add_links(root)
    setup_office.add_links(root)
    self.assertEqual((root/'site/index.html').read_text(encoding='utf8').count('id="sinlink"'),1)
    self.assertEqual((root/'site/js/main.js').read_text(encoding='utf8').count(setup_office.JS),1)
  @unittest.skipUnless(__import__('shutil').which('node') and (Path(__file__).parent/'agents_office_app/server/state.mjs').is_file(),'Node.js dan Agent Office diperlukan untuk uji transisi')
  def test_office_state_transitions(self):
   import subprocess,json
   root=Path(__file__).resolve().parent/'agents_office_app'/'server'
   code="""import {State} from %s; import {clean} from %s;
   let s=new State();let data='';for await (const c of process.stdin) data+=c;
   let out=[];for (const batch of JSON.parse(data)){for (const e of batch){const v=clean(e);if(v)s.apply(v)}
   out.push([...s.agents.values()].filter(a=>a.need).map(a=>a.id).sort())}console.log(JSON.stringify(out));""" % (json.dumps((root/'state.mjs').as_uri()),json.dumps((root/'events.mjs').as_uri()))
   batches=[bridge.snapshot(dict(code='IT-001',current_version=1,stage=stage)) for stage in ('review','revision','approved','rendered','ready')]
   p=subprocess.run(['node','--input-type=module','-e',code],input=json.dumps(batches),text=True,capture_output=True,check=True)
   self.assertEqual(json.loads(p.stdout),[['sin-studio-21-1'],['sin-studio-21-1'],['sin-studio-21-1'],['sin-studio-21-3'],['sin-studio-21-2']])
  def test_render_uses_approved_script(self):
   from unittest.mock import patch
   script='Satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas dua belas.'
   with patch.object(s,'available',return_value=True), patch.object(s,'render') as render:
    s.render_work(dict(stage='approved',current_version=2,code='IT-002',script=script))
   lines=render.call_args.args[0]['lines']
   self.assertEqual(len(lines),6)
   self.assertEqual(' '.join(lines),script)
  def setUp(self):
   Path(s.DB).unlink(missing_ok=True)
   s.initialize()
  def test_idea_selection_and_work_isolation(self):
   def action(op,**extra):
    w=s.get_state()
    return s.act(dict(op=op,request_id=__import__('uuid').uuid4().hex,work_id=w['id'],
                      revision=w['revision'],version=w['current_version'],**extra))
   original=s.get_state()
   self.assertEqual(len(original['planning']['options']),5)
   action('select_idea',batch=1,slot=1)
   chosen=s.get_state()
   self.assertEqual((chosen['code'],chosen['stage']),('IT-002','revision'))
   self.assertIn('Belum diverifikasi',chosen['proof'])
   action('select_idea',batch=1,slot=1)
   self.assertEqual(len(s.get_state()['works']),2)
   with self.assertRaises(s.Conflict):
    s.act(dict(op='approve',request_id='stale-original',work_id=1,revision=1,version=1))
   action('submit',script='Ini contoh naskah latihan dengan enam kata lengkap.',proof='Bukti uji lokal.')
   action('approve')
   self.assertEqual(s.get_state()['stage'],'approved')
   action('render')
   self.assertTrue(s.media_path(s.get_state()['current_version'],'IT-002').is_file())
   self.assertFalse(s.media_path(s.get_state()['current_version'],'IT-001').is_file())
   action('activate',target=1)
   self.assertEqual(s.get_state()['stage'],original['stage'])
   action('next_ideas')
   self.assertEqual(s.get_state()['planning']['batch'],2)
  @classmethod
  def setUpClass(cls):s.initialize()
  def test_revision_and_stale_decision(self):
   first=s.get_state()
   d=dict(op='revise',request_id='request-01',revision=first['revision'],version=first['current_version'],reason='Tukar angka S5')
   self.assertTrue(s.act(d)['ok'])
   self.assertTrue(s.act(d)['ok'])
   with self.assertRaises(s.Conflict):s.act(dict(op='approve',request_id='request-02',revision=first['revision'],version=first['current_version']))
   second=s.get_state()
   with self.assertRaises(s.Conflict):s.act(dict(op='render',request_id='request-03',revision=second['revision'],version=second['current_version']))
   s.act(dict(op='submit',request_id='request-04',revision=second['revision'],version=second['current_version'],script='Angka A 20.078 dan B 1.121 byte.',proof=second['proof']))
   third=s.get_state()
   self.assertEqual((third['stage'],third['current_version']),('review',2))
   with self.assertRaises(s.Conflict):s.act(dict(op='approve',request_id='request-05',revision=second['revision'],version=1))
   s.act(dict(op='approve',request_id='request-06',revision=third['revision'],version=2))
   final=s.get_state()
   self.assertEqual(final['stage'],'approved')
   self.assertEqual(final['decisions'][0]['version'],2)
   self.assertEqual(len(final['decisions']),2)
  def test_bridge_states(self):
   base={'code':'IT-001','current_version':2}
   waiting=bridge.snapshot(dict(base,stage='review'))
   self.assertEqual(len([x for x in waiting if x['type']=='agent.arrive']),6)
   self.assertEqual(len([x for x in waiting if x['type']=='input.needed']),1)
   self.assertEqual(waiting[-1]['agent'],'sin-studio-21-1')
   for stage,agent in [('revision','sin-studio-21-1'),('approved','sin-studio-21-1'),('rendered','sin-studio-21-3'),('ready','sin-studio-21-2')]:
    events=bridge.snapshot(dict(base,stage=stage))
    self.assertEqual([x['agent'] for x in events if x['type']=='input.needed'],[agent])
    self.assertTrue(any(x['type']=='input.cleared' for x in events))
   scheduled=bridge.snapshot(dict(base,stage='ready',schedules=[dict(version=2)]))
   self.assertFalse(any(x['type']=='input.needed' for x in scheduled))
   self.assertEqual(bridge.render_event(base,'turn.start')[0]['type'],'turn.start')
  def test_metric_is_stored(self):
   import datetime as dt
   w=s.get_state()
   with self.assertRaisesRegex(ValueError,'URL konten'):
    s.act(dict(request_id='metric-no-url',revision=w['revision'],version=w['current_version'],op='metric',publication_id=1,metric='tayangan',value=123,unit='count',observed_at=dt.datetime.now().isoformat(timespec='minutes')))
   with s.conn() as c:c.execute("UPDATE work SET stage='ready' WHERE id=1")
   w=s.get_state()
   s.act(dict(request_id='publish-test-1',revision=w['revision'],version=w['current_version'],op='publish',channel='YouTube Shorts',url='https://www.youtube.com/shorts/test',published_at=(dt.datetime.now()-dt.timedelta(days=1)).isoformat(timespec='minutes')))
   w=s.get_state();publication=w['publications'][0]
   s.act(dict(request_id='metric-test-1',revision=w['revision'],version=w['current_version'],op='metric',publication_id=publication['id'],metric='tayangan',value=123,unit='count',observed_at=dt.datetime.now().isoformat(timespec='minutes')))
   self.assertEqual(s.get_state()['metrics'][0]['value'],123)
   self.assertEqual(s.get_state()['metrics'][0]['publication_id'],publication['id'])
   current=s.get_state()
   with self.assertRaisesRegex(ValueError,'rentang'):
    s.act(dict(request_id='metric-bad-percent',revision=current['revision'],version=current['current_version'],op='metric',publication_id=publication['id'],metric='persen_ditonton',value=120,unit='percent',observed_at=dt.datetime.now().isoformat(timespec='minutes')))
  def test_render_requires_approval_then_creates_media(self):
   first=s.get_state()
   if first['stage']=='review':
    s.act(dict(op='approve',request_id='render-approve',revision=first['revision'],version=first['current_version']))
   current=s.get_state()
   self.assertEqual(current['stage'],'approved')
   result=s.act(dict(op='render',request_id='render-start',revision=current['revision'],version=current['current_version']))
   self.assertTrue(result['ok'])
   self.assertEqual(s.get_state()['stage'],'rendered')
   with self.assertRaises(ValueError):
    s.act(dict(op='approve_video',request_id='video-no-check',revision=s.get_state()['revision'],version=1,checked=''))
   with self.assertRaises(s.Conflict):
    s.act(dict(op='approve_video',request_id='video-check',revision=s.get_state()['revision'],version=1,checked='on'))
   for i in range(1,7):
    s.act(dict(op='qc_scene',request_id=f'qc-scene-{i}',revision=s.get_state()['revision'],version=1,scene_key=f'S{i}',status='pass',note='Diperiksa'))
   s.act(dict(op='approve_video',request_id='video-check-ok',revision=s.get_state()['revision'],version=1,checked='on'))
   self.assertEqual(s.get_state()['stage'],'ready')
   self.assertTrue((Path(s.DATA)/'Siap unggah'/'IT-001-v1'/'siap.json').is_file())
   cues=(Path(s.DATA)/'media'/'IT-001-v1.srt').read_text(encoding='utf8').count('\n\n')
   self.assertEqual(cues,6)
   s.act(dict(op='schedule',request_id='schedule-1',revision=s.get_state()['revision'],version=1,channel='YouTube Shorts',planned='2099-01-01T19:00'))
   self.assertEqual(len(s.get_state()['schedules']),1)
if __name__=='__main__':unittest.main()
