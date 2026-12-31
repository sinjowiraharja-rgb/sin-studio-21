// Local planning controls. All displayed copy is inserted as text.
const planningPanel=document.createElement('section');
planningPanel.id='planning';
const planningHeading=document.createElement('h2');
planningHeading.textContent='Pilihan ide konten';
const planningIntro=document.createElement('p');
planningIntro.textContent='Lima ide kurasi lokal. Pilih untuk membuat draf yang perlu diverifikasi dan disetujui.';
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
planningPanel.append(planningHeading,planningIntro,planningCards,nextIdeas,planningMessage,
  document.createElement('hr'),workLabel,openWork);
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
  planningCards.replaceChildren();
  for(const idea of work.planning.options){
    const card=document.createElement('article');card.className='scene';
    addPlanningText(card,'small',idea.category+' · '+idea.channel);
    addPlanningText(card,'h3',idea.title);
    addPlanningText(card,'p',idea.angle);
    addPlanningText(card,'p','Verifikasi: '+idea.verification);
    addPlanningText(card,'p','Potensi monetisasi: '+idea.monetization);
    const button=addPlanningText(card,'button',idea.work_id?'Buka draf':'Pilih ide');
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
  planningBusy=true;planningMessage.textContent='Menyimpan…';
  try{
    const d={request_id:crypto.randomUUID(),work_id:work.id,revision:work.revision,
      version:work.current_version,op,...extra};
    const r=await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-Sin-Token':token},body:JSON.stringify(d)});
    const result=await r.json();
    if(!r.ok){planningMessage.textContent=result.error||'Gagal menyimpan.';await load();return}
    await load();
    planningMessage.textContent=open?'Karya dibuka. Periksa naskah dan bukti sebelum mengajukan.':'Kelompok ide diperbarui.';
    if(open)document.querySelector('main article:not(.scene)')?.scrollIntoView({block:'start'});
  }catch{planningMessage.textContent='Koneksi lokal terputus. Muat ulang untuk memeriksa hasil.'}
  finally{planningBusy=false}
}
