/* Sessions stay in HttpOnly cookies. Only a session-bound CSRF value lives in memory. */
let betaUser=null,betaCsrf='',betaFile=null,betaReport=null,betaEpoch=0,betaMode='login';
const betaSleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));

async function betaRequest(url,options={}){
  const epoch=betaEpoch;
  const response=await fetch(url,{credentials:'same-origin',...options,headers:{'X-Piter-Client':'beta',...(betaCsrf?{'X-CSRF-Token':betaCsrf}:{}),...(options.headers||{})}});
  if(epoch!==betaEpoch)throw Error('Sessão alterada.');
  const data=await response.json();
  if(epoch!==betaEpoch)throw Error('Sessão alterada.');
  if(!response.ok){if(response.status===401&&betaUser)betaShowAuth();throw Error(typeof data.detail==='string'?data.detail:'Não foi possível concluir.');}
  return data;
}

function betaShowAuth(){
  betaEpoch++;betaUser=null;betaCsrf='';betaFile=null;betaReport=null;
  pinned=null;current=null;doc=null;reset();lock(false);
  $('workspace').hidden=true;$('appview').hidden=true;$('account').hidden=true;$('authview').hidden=false;
  $('filelist').replaceChildren();$('reportlist').replaceChildren();$('authpassword').value='';
  $('accountname').textContent='';$('authmessage').textContent='';$('authemail').value='';$('authname').value='';betaSetMode('login');
}

async function betaSignedIn(data){
  betaEpoch++;betaUser=data.user;betaCsrf=data.csrf;
  $('authpassword').value='';$('authview').hidden=true;$('appview').hidden=false;$('account').hidden=false;
  $('accountname').textContent=data.user.name+' · Beta gratuito';
  status('Conta conectada. Importe um arquivo ou abra sua biblioteca.');
  await betaLibrary();
  const activity=await betaRequest('/api/jobs');
  const active=activity.jobs.find(j=>['queued','running'].includes(j.status));
  if(active){lock(true);try{await betaWait(active.id,active.file_id)}catch(e){status(e.message)}finally{lock(false)}}
}

function betaSetMode(mode){
  betaMode=mode;$('namewrap').hidden=mode!=='register';$('authname').required=mode==='register';
  $('authpassword').minLength=mode==='register'?12:1;
  $('authpassword').autocomplete=mode==='register'?'new-password':'current-password';
  $('authtitle').textContent=mode==='register'?'Sua biblioteca começa aqui':'Bem-vindo de volta';
  $('authsubtitle').textContent=mode==='register'?'Crie sua conta para experimentar o beta gratuito.':'Entre para acessar seus arquivos e relatórios.';
  $('authsubmit').textContent=mode==='register'?'Criar minha conta gratuita':'Entrar na minha conta';
  $('loginmode').classList.toggle('active',mode==='login');$('registermode').classList.toggle('active',mode==='register');
  $('authmessage').textContent='';
}
$('loginmode').onclick=()=>betaSetMode('login');$('registermode').onclick=()=>betaSetMode('register');
$('authform').onsubmit=async event=>{
  event.preventDefault();$('authsubmit').disabled=true;$('authmessage').textContent='Conectando…';
  try{const data=await betaRequest('/api/auth/'+betaMode,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:$('authname').value,email:$('authemail').value,password:$('authpassword').value})});await betaSignedIn(data);}
  catch(e){$('authmessage').textContent=e.message;}
  finally{$('authsubmit').disabled=false;}
};
$('logout').onclick=async()=>{try{await betaRequest('/api/auth/logout',{method:'POST'});betaShowAuth();}catch(e){status(e.message)}};

function betaElement(tag,text,className){const el=document.createElement(tag);if(text!=null)el.textContent=text;if(className)el.className=className;return el}
function betaLink(url,text){const el=betaElement('a',text,'resource-link');el.href=url;return el}
function betaDate(timestamp){return new Date(timestamp*1000).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'})}

async function betaLibrary(){
  const [files,reports]=await Promise.all([betaRequest('/api/files'),betaRequest('/api/reports')]);
  $('usage').textContent=`${files.files.length}/${files.max_files} arquivos · ${fmt(files.usage_bytes/1024**2)} de ${fmt(files.quota_bytes/1024**2)} MB · até ${fmt(files.max_upload/1024**2)} MB por envio`;
  $('filelist').replaceChildren();$('reportlist').replaceChildren();
  if(!files.files.length)$('filelist').append(betaElement('p','Sua biblioteca está vazia. Importe seu primeiro 3MF ou G-code.','empty'));
  for(const file of files.files){
    const row=betaElement('article',null,'resource');row.append(betaElement('strong',file.name));
    row.append(betaElement('small',`${file.bytes<1048576?fmt(file.bytes/1024,' KB'):fmt(file.bytes/1048576,' MB')} · ${betaDate(file.created_at)} · ${{ready:'Pronto',processing:'Importando',error:'Revisar arquivo'}[file.status]||file.status}`));
    const actions=betaElement('div',null,'resource-actions');
    if(file.status==='ready'){const open=betaElement('button','Abrir');open.onclick=()=>betaOpenFile(file.id).catch(e=>status(e.message));actions.append(open)}
    actions.append(betaLink(`/api/files/${file.id}/download`,'Baixar original'));
    const remove=betaElement('button','Excluir');remove.disabled=file.status==='processing';
    remove.onclick=async()=>{if(!confirm(`Excluir “${file.name}” e seus relatórios da sua conta?`))return;
      try{await betaRequest('/api/files/'+file.id,{method:'DELETE'});if(betaFile===file.id){betaFile=null;betaReport=null;current=null;reset();$('workspace').hidden=true;}await betaLibrary();status('Seu arquivo e seus relatórios foram excluídos.');}catch(e){status(e.message)}};
    actions.append(remove);row.append(actions);$('filelist').append(row);
  }
  if(!reports.reports.length)$('reportlist').append(betaElement('p','Seus relatórios aparecerão aqui depois de analisar uma bandeja.','empty'));
  for(const report of reports.reports){
    const row=betaElement('article',null,'resource');row.append(betaElement('strong',report.file_name));
    row.append(betaElement('small',`Bandeja ${report.plate} · ${report.mode==='slicer'?'Só fatiador':'Geometria + dados'} · ${betaDate(report.created_at)}`));
    const actions=betaElement('div',null,'resource-actions'),open=betaElement('button','Ver relatório');
    open.onclick=()=>betaOpenReport(report.id,report.file_id).catch(e=>status(e.message));
    actions.append(open,betaLink(`/api/reports/${report.id}/download`,'Baixar JSON'));row.append(actions);$('reportlist').append(row);
  }
}
$('refreshlibrary').onclick=()=>betaLibrary().catch(e=>status(e.message));

async function betaOpenFile(id){
  const file=await betaRequest('/api/files/'+id);
  if(!file.catalog)throw Error('O arquivo ainda não está pronto.');
  betaFile=id;betaReport=null;current=null;reset();catalog(file.catalog);status('Arquivo selecionado. Escolha a bandeja e o modo de análise.');
}

async function betaOpenReport(id,fileId){
  const payload=await betaRequest('/api/reports/'+id);
  if(fileId){const file=await betaRequest('/api/files/'+fileId);catalog(file.catalog);betaFile=fileId;}
  else{doc={name:payload.file,sha256:payload.sha256};$('workspace').hidden=false;$('filename').textContent=payload.file;}
  betaReport=id;current=payload.analysis;
  $('plate').value=String(current.plate.id);render();status(Number.isFinite(current.stats?.seconds)&&Number.isFinite(current.stats?.grams)?'Relatório da sua conta carregado. Impressão física não validada.':'Arquivo sem estimativas gravadas. Veja acima como importar o fatiamento.');
}

async function betaWait(jobId,fileId){
  const epoch=betaEpoch;
  for(;;){
    if(epoch!==betaEpoch)return;
    const job=await betaRequest('/api/jobs/'+jobId);
    if(job.status==='error'){await betaLibrary();throw Error(job.error||'Não foi possível analisar.');}
    if(job.status==='done'){
      await betaLibrary();
      if(job.report_id)await betaOpenReport(job.report_id,fileId);
      else await betaOpenFile(fileId);
      return;
    }
    status(job.status==='queued'?'Sua tarefa está na fila.':'Analisando seu arquivo… uma tarefa por vez.');
    await betaSleep(900);
  }
}

async function betaImport(file,name){
  if(busy)return;
  if(file.size>160*1024**2){status('Limite de importação: 160 MB.');return;}
  lock(true);
  try{status('Enviando para sua biblioteca…');const data=await betaRequest('/api/files',{method:'POST',body:file,headers:{'X-File-Name':encodeURIComponent(name)}});await betaLibrary();await betaWait(data.job.id,data.file_id);}
  catch(e){status(e.message)}finally{lock(false)}
}
$('file').onchange=()=>{const file=$('file').files[0];$('file').value='';if(file)betaImport(file,file.name)};
$('demo').onclick=async()=>{if(busy)return;try{const response=await fetch('/api/example',{credentials:'same-origin'});if(!response.ok)throw Error('Entre novamente para importar a amostra.');const blob=await response.blob();if(!betaUser)return;await betaImport(blob,'Amostra-GPiter3D.3mf')}catch(e){status(e.message)}};
async function betaAnalyze(mode){
  if(busy||!betaFile)return;
  lock(true);betaReport=null;
  try{const data=await betaRequest(`/api/files/${betaFile}/analyses`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({plate:+$('plate').value,mode})});await betaWait(data.job.id,betaFile)}
  catch(e){status(e.message)}finally{lock(false)}
}
$('analyze').onclick=()=>betaAnalyze('full');$('slicer').onclick=()=>betaAnalyze('slicer');
$('report').onclick=()=>{if(!betaReport)return;const link=betaLink(`/api/reports/${betaReport}/download`,'');link.click()};

(async()=>{try{await betaSignedIn(await betaRequest('/api/auth/me'))}catch(e){betaShowAuth();if(e.message!=='Entre na sua conta para continuar.')$('authmessage').textContent=e.message}})();
