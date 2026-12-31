// Publication records and metrics linked to a specific published URL.
const publicationPanel=document.createElement('section');
const publicationTitle=document.createElement('h2');publicationTitle.textContent='Konten yang sudah tayang';
const publicationList=document.createElement('div');
const publicationForm=document.createElement('div');
const publicationMessage=document.createElement('p');publicationMessage.setAttribute('role','status');
publicationPanel.append(publicationTitle,publicationList,publicationForm,publicationMessage);
document.getElementById('calendar').after(publicationPanel);
function distributionLabel(parent,label,control){const row=document.createElement('label');row.textContent=label+' ';row.append(control);parent.append(row);return control}
function distributionSelect(rows){const select=document.createElement('select');for(const [value,label] of rows)select.add(new Option(label,value));return select}
function publicationLink(pub){const link=document.createElement('a');link.href=pub.url;link.textContent=pub.url;link.target='_blank';link.rel='noopener noreferrer';return link}
function renderPublications(){
  if(!work)return;
  publicationList.replaceChildren();
  if(!work.publications.length){const p=document.createElement('p');p.textContent='Belum ada URL tayang untuk karya ini.';publicationList.append(p)}
  for(const pub of work.publications){const article=document.createElement('article');const name=document.createElement('b');
    name.textContent=pub.channel+' · v'+pub.version+' · '+pub.published_at;article.append(name,document.createElement('br'),publicationLink(pub));publicationList.append(article)}
  publicationForm.replaceChildren();
  if(work.stage!=='ready')return;
  const title=document.createElement('h3');title.textContent='Catat unggahan';publicationForm.append(title);
  const channel=distributionLabel(publicationForm,'Kanal',distributionSelect(['YouTube Shorts','TikTok','Instagram Reels','Facebook Reels'].map(x=>[x,x])));
  const url=distributionLabel(publicationForm,'URL tayang',document.createElement('input'));url.type='url';url.placeholder='https://…';url.style.width='min(100%,500px)';
  const date=distributionLabel(publicationForm,'Waktu tayang',document.createElement('input'));date.type='datetime-local';
  const save=document.createElement('button');save.textContent='Simpan URL tayang';publicationForm.append(save);
  save.onclick=async()=>{
    const d={request_id:crypto.randomUUID(),work_id:work.id,revision:work.revision,version:work.current_version,
      op:'publish',channel:channel.value,url:url.value,published_at:date.value};
    const response=await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-Sin-Token':token},body:JSON.stringify(d)});
    const result=await response.json();publicationMessage.textContent=response.ok?'URL tayang tersimpan.':result.error;
    if(response.ok)await load();
  };
}
const previousDrawExtras=window.drawExtras;
window.drawExtras=function(){previousDrawExtras();renderPublications();
  document.querySelectorAll('#metrics article').forEach((article,i)=>{const pub=work.publications.find(x=>x.id===work.metrics[i].publication_id);
    if(pub){const p=document.createElement('p');p.textContent='URL tayang ';p.append(publicationLink(pub));article.append(p)}})};
window.metricForm=function(){
  let form=document.getElementById('metricForm');if(!form){form=document.createElement('div');form.id='metricForm';document.getElementById('analytics').append(form)}
  form.replaceChildren();
  if(!work.publications.length){const p=document.createElement('p');p.textContent='Catat URL tayang terlebih dahulu.';form.append(p);return}
  const pub=distributionLabel(form,'Konten tayang',distributionSelect(work.publications.map(x=>[String(x.id),x.channel+' · '+x.url])));pub.id='metricPublication';
  const metric=distributionLabel(form,'Metrik',distributionSelect([['tayangan','Tayangan'],['tayangan_terlibat','Tayangan terlibat'],['persen_ditonton','Persentase ditonton'],['subscriber_baru','Subscriber baru'],['pendapatan','Pendapatan']]));metric.id='metricName';
  const value=distributionLabel(form,'Nilai',document.createElement('input'));value.type='number';value.min='0';value.step='0.01';value.id='metricValue';
  const observed=distributionLabel(form,'Waktu pengamatan',document.createElement('input'));observed.type='datetime-local';observed.id='metricDate';
  const save=document.createElement('button');save.textContent='Simpan metrik';save.onclick=()=>saveMetric();form.append(save);
};
window.saveMetric=async function(){
  const name=el('metricName').value;
  const d={request_id:crypto.randomUUID(),work_id:work.id,revision:work.revision,version:work.current_version,
    op:'metric',publication_id:Number(el('metricPublication').value),metric:name,value:el('metricValue').value,
    unit:name==='pendapatan'?'IDR':name==='persen_ditonton'?'percent':'count',observed_at:el('metricDate').value};
  const response=await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-Sin-Token':token},body:JSON.stringify(d)});
  const result=await response.json();el('error').textContent=response.ok?'':result.error;if(response.ok)await load();
};
if(work)renderPublications();
