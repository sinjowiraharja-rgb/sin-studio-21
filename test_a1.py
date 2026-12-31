import os,sys,tempfile,unittest
from pathlib import Path
temp=tempfile.mkdtemp(prefix='sin-a1-')
os.environ['SIN_DATA']=temp
os.environ['SIN_BRIDGE']='0'
import server as s
import bridge
class A1(unittest.TestCase):
  @unittest.skipUnless(__import__('shutil').which('node'),'Node.js diperlukan untuk uji Agent Office')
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
    s.render_work(dict(stage='approved',current_version=2,script=script))
   lines=render.call_args.args[0]['lines']
   self.assertEqual(len(lines),6)
   self.assertEqual(' '.join(lines),script)
  def setUp(self):
   Path(s.DB).unlink(missing_ok=True)
   s.initialize()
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
   w=s.get_state()
   s.act(dict(request_id='metric-test-1',revision=w['revision'],version=w['current_version'],op='metric',channel='YouTube Shorts',metric='tayangan',value=123,unit='count',observed_at='2099-01-01T12:00'))
   self.assertEqual(s.get_state()['metrics'][0]['value'],123)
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
