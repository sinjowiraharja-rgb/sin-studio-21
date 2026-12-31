// Local planning controls. All displayed copy is inserted as text.
const planningPanel=document.createElement('section');
planningPanel.id='planning';
const planningHeading=document.createElement('h2');
planningHeading.textContent='Pilihan ide konten';
const planningIntro=document.createElement('p');
planningIntro.textContent='Pilih satu dari lima ide untuk membuat draf yang perlu diverifikasi dan disetujui.';
const planningCards=document.createElement('div');
planningCards.className='scenes';
const planningMessage=document.createElement('p');
planningMessage.setAttribute('role','status');
const nextIdeas=document.createElement('button');
nextIdeas.textContent='Tampilkan kelompok berikutnya';
nextIdeas.onclick=()=>planningAction('next_ideas');
const workLabel=document.createElement('label');
workLabel.textContent='Karya aktif ';
const workSelect=document.createElement('select');
workSelect.id='workSelect';
workLabel.append(workSelect);
const openWork=document.createElement('button');
openWork.textContent='Buka karya';
openWork.onclick=()=>planningAction('activate',{target:Number(workSelect.value)});
const aiPanel=document.createElement('details');
const aiSummary=document.createElement('summary');aiSummary.textContent='Riset AI dan impor ide';
const aiHelp=document.createElement('p');
aiHelp.textContent='Salin prompt ke akun AI pilihan Anda, lalu tempel hasil JSON. Sumber perlu diperiksa sebelum produksi.';
const focusInput=document.createElement('input');focusInput.value='IT untuk audiens Indonesia';focusInput.maxLength=300;
const focusLabel=document.createElement('label');focusLabel.textContent='Fokus riset ';focusLabel.append(focusInput);
const promptBox=document.createElement('textarea');promptBox.readOnly=true;promptBox.setAttribute('aria-label','Prompt riset');
function updatePrompt(){promptBox.value=(work?.ai.prompt||'')+(focusInput.value==='IT untuk audiens Indonesia'?'':'\nFokus tambahan: '+focusInput.value)}
focusInput.oninput=updatePrompt;
const copyPrompt=document.createElement('button');copyPrompt.textContent='Salin prompt';
copyPrompt.onclick=async()=>{updatePrompt();try{await navigator.clipboard.writeText(promptBox.value);planningMessage.textContent='Prompt disalin.'}
  catch{promptBox.focus();promptBox.select();planningMessage.textContent='Prompt dipilih. Gunakan Ctrl+C.'}};
const importBox=document.createElement('textarea');importBox.placeholder='Tempel JSON berisi lima ide';importBox.setAttribute('aria-label','JSON hasil AI');
const importButton=document.createElement('button');importButton.textContent='Impor lima ide';
importButton.onclick=()=>planningAction('import_ideas',{payload:importBox.value});
const costCheck=document.createElement('input');costCheck.type='checkbox';
const costLabel=document.createElement('label');costLabel.append(costCheck,document.createTextNode(' Saya menyetujui penggunaan API berbayar dan pencarian web.'));
const generateButton=document.createElement('button');generateButton.textContent='Riset dengan OpenAI API';
generateButton.onclick=async()=>{if(!costCheck.checked){planningMessage.textContent='Centang persetujuan biaya terlebih dahulu.';return}
  costCheck.checked=false;await planningAction('generate_ideas',{focus:focusInput.value,confirm_cost:true})};
const apiStatus=document.createElement('p');
aiPanel.append(aiSummary,aiHelp,focusLabel,promptBox,copyPrompt,importBox,importButton,apiStatus,costLabel,generateButton);
planningPanel.append(planningHeading,planningIntro,planningCards,nextIdeas,planningMessage,
  aiPanel,document.createElement('hr'),workLabel,openWork);
document.querySelector('main article').before(planningPanel);
let planningSignature='',planningBusy=false;
function addPlanningText(parent,tag,text){
  const node=document.createElement(tag);node.textContent=text;parent.append(node);return node;
}
window.drawPlanning=function(){
  if(!work)return;
  const signature=JSON.stringify([work.id,work.planning,work.works]);
  if(signature===planningSignature)return;
  planningSignature=signature;
  updatePrompt();
  generateButton.disabled=!work.ai.enabled;
  costLabel.hidden=!work.ai.enabled;
  apiStatus.textContent=work.ai.enabled?'API dikonfigurasi. Permintaan dan pencarian dapat dikenai biaya.':'API belum dikonfigurasi. Impor manual tetap tersedia.';
  planningIntro.textContent='Sumber kelompok: '+work.planning.source+'. Pilih ide untuk membuat draf.';
  planningCards.replaceChildren();
  for(const idea of work.planning.options){
    const card=document.createElement('article');card.className='scene';
    addPlanningText(card,'small',idea.category+' · '+idea.channel);
    addPlanningText(card,'h3',idea.title);
    addPlanningText(card,'p',idea.angle);
    addPlanningText(card,'p','Verifikasi: '+idea.verification);
    addPlanningText(card,'p','Potensi monetisasi: '+idea.monetization);
    if(idea.research_note)addPlanningText(card,'p','Catatan riset: '+idea.research_note);
    for(const source of idea.sources||[]){
      const link=document.createElement('a');link.textContent=source.title;link.href=source.url;
      link.target='_blank';link.rel='noopener noreferrer';card.append(link,document.createElement('br'));
    }
    const button=addPlanningText(card,'button',idea.work_id?'Buka karya':'Pilih ide');
    button.onclick=()=>idea.work_id
      ?planningAction('activate',{target:idea.work_id},true)
      :planningAction('select_idea',{batch:work.planning.batch,slot:idea.slot},true);
    planningCards.append(card);
  }
  workSelect.replaceChildren();
  for(const w of work.works)workSelect.add(new Option(w.code+' · '+w.title,String(w.id),false,w.id===work.id));
};
async function planningAction(op,extra={},open=false){
  if(!work||planningBusy)return;
  planningBusy=true;planningMessage.textContent=op==='generate_ideas'?'Riset API berjalan. Ini dapat memakan waktu dan dikenai biaya.':'Menyimpan…';
  try{
    const d={request_id:crypto.randomUUID(),work_id:work.id,revision:work.revision,
      version:work.current_version,op,...extra};
    const r=await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-Sin-Token':token},body:JSON.stringify(d)});
    const result=await r.json();
    if(!r.ok){planningMessage.textContent=result.error||'Gagal menyimpan.';await load();return}
    await load();
    planningMessage.textContent=open?'Karya dibuka. Periksa naskah dan bukti sebelum mengajukan.':'Kelompok ide diperbarui.';
    if(op==='import_ideas')importBox.value='';
    if(open)document.querySelector('main article:not(.scene)')?.scrollIntoView({block:'start'});
  }catch{planningMessage.textContent='Koneksi lokal terputus. Muat ulang untuk memeriksa hasil.'}
  finally{planningBusy=false}
}
