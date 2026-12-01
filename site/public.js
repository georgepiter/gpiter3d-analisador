let publicWorker=null,publicRequest=null,publicSequence=0,publicFile=null,publicReport=null;
const publicFiles=new Map(),publicReports=[],publicLimit=40*1024**2;
function publicTerminate(message='Análise cancelada. Seus arquivos originais não foram alterados.'){
  if(publicWorker)publicWorker.terminate();publicWorker=null;
  if(publicRequest){clearTimeout(publicRequest.timer);publicRequest.reject(Error(message));publicRequest=null;}
  status(message);$('cancel').hidden=true;
}
function publicEngine(action,file,params={}){
  return new Promise(async(resolve,reject)=>{
    if(publicRequest){reject(Error('Aguarde a análise atual.'));return;}
    if(!publicWorker){
      publicWorker=new Worker('/public-worker.mjs',{type:'module'});
      publicWorker.onmessage=({data})=>{
        if(data.progress){status(data.progress);return;}
        if(!publicRequest||data.id!==publicRequest.id)return;
        const pending=publicRequest;clearTimeout(pending.timer);publicRequest=null;$('cancel').hidden=true;
        if(data.ok){try{pending.resolve(JSON.parse(data.payload))}catch{pending.reject(Error('Resultado inválido. Tente novamente.'))}}
        else pending.reject(Error(data.error||'Não foi possível analisar.'));
      };
      publicWorker.onerror=()=>publicTerminate('Não foi possível iniciar o motor. Confira a conexão e tente novamente.');
    }
    const id=++publicSequence;
    const timer=setTimeout(()=>publicTerminate('Análise interrompida por tempo. Use um arquivo menor ou só dados do fatiador.'),120000);
    publicRequest={id,resolve,reject,timer};$('cancel').hidden=false;
    try{const buffer=await file.arrayBuffer();if(!publicRequest||publicRequest.id!==id)return;publicWorker.postMessage({id,action,name:file.name,buffer,...params},[buffer]);}
    catch(error){clearTimeout(timer);publicRequest=null;reject(error);}
  });
}
function publicText(tag,text,className){const el=document.createElement(tag);el.textContent=text;if(className)el.className=className;return el}
function publicSize(bytes){return bytes<1048576?fmt(bytes/1024,' KB'):fmt(bytes/1048576,' MB')}
function publicLibrary(){
  $('usage').textContent=`${publicFiles.size}/3 arquivos nesta sessão · até 40 MB por arquivo · nada é enviado ao servidor`;
  $('filelist').replaceChildren();$('reportlist').replaceChildren();
  if(!publicFiles.size)$('filelist').append(publicText('p','Abra um 3MF, .gcode.3mf ou G-code para começar.','empty'));
  for(const [id,item]of publicFiles){
    const row=publicText('article','','resource');row.append(publicText('strong',item.file.name),publicText('small',publicSize(item.file.size)));
    const open=publicText('button','Abrir');open.disabled=busy;open.onclick=()=>publicOpen(id);
    const remove=publicText('button','Remover da sessão');remove.disabled=busy;
    remove.onclick=()=>{publicFiles.delete(id);for(let i=publicReports.length-1;i>=0;i--)if(publicReports[i].fileId===id)publicReports.splice(i,1);if(publicFile===id){publicFile=null;publicReport=null;current=null;reset();$('workspace').hidden=true;}publicLibrary()};
    const actions=publicText('div','','resource-actions');actions.append(open,remove);row.append(actions);$('filelist').append(row);
  }
  if(!publicReports.length)$('reportlist').append(publicText('p','Analise uma bandeja para gerar um relatório.','empty'));
  for(const report of [...publicReports].reverse()){
    const row=publicText('article','','resource');row.append(publicText('strong',report.payload.file),publicText('small',`Bandeja ${report.payload.analysis.plate.id} · ${report.mode==='slicer'?'Só dados do fatiador':'Geometria + dados'}`));
    const open=publicText('button','Ver relatório');open.disabled=busy;open.onclick=()=>publicShow(report);
    const download=publicText('button','Baixar JSON');download.onclick=()=>publicDownload(report);
    const actions=publicText('div','','resource-actions');actions.append(open,download);row.append(actions);$('reportlist').append(row);
  }
}
function publicOpen(id){if(busy)return;const item=publicFiles.get(id);if(!item)return;publicFile=id;publicReport=null;current=null;reset();catalog(item.catalog);status('Escolha a bandeja e o modo de análise.');}
function publicShow(report){
  const item=publicFiles.get(report.fileId);if(!item)return;
  publicFile=report.fileId;publicReport=report;catalog(item.catalog);current=report.payload.analysis;
  $('plate').value=String(current.plate.id);render();
  status(Number.isFinite(current.stats?.seconds)&&Number.isFinite(current.stats?.grams)?'Análise concluída no navegador. Impressão física não validada.':'O arquivo não contém estimativas gravadas. Veja como importar o fatiamento acima.');
}
async function publicImport(file){
  if(busy)return;
  if(!/\.(3mf|gcode)$/i.test(file.name)){status('Escolha um arquivo .3mf, .gcode.3mf ou .gcode.');return;}
  if(file.size>publicLimit){status('Limite de 40 MB para proteger o navegador. Exporte uma bandeja por vez.');return;}
  if(publicFiles.size>=3){status('Remova um arquivo da sessão para abrir outro.');return;}
  lock(true);publicLibrary();
  try{const data=await publicEngine('catalog',file);const id=crypto.randomUUID();publicFiles.set(id,{file,catalog:data.catalog});lock(false);publicOpen(id);publicLibrary();}
  catch(error){status(error.message)}finally{lock(false);publicLibrary();}
}
async function publicAnalyze(mode){
  if(busy||!publicFile)return;
  if(publicReports.length>=5){status('Baixe seus relatórios e limpe a sessão para criar mais. Limite: 5 relatórios.');return;}
  const fileId=publicFile,item=publicFiles.get(fileId);lock(true);publicLibrary();
  try{const payload=await publicEngine('analyze',item.file,{plate:+$('plate').value,mode});const report={fileId,payload,mode};publicReports.push(report);publicShow(report);}
  catch(error){status(error.message)}finally{lock(false);publicLibrary();}
}
function publicDownload(report){
  const data=structuredClone(report.payload),r=data.analysis;
  delete r.triangles;if(r.contact)delete r.contact.image;if(r.gcode)delete r.gcode.segments;
  data.credits='George Piter Dev · GPiter 3D';
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;
  const date=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date()).replace(' ','-').replace(':','');
  a.download=`GPiter3D-relatorio-${date.slice(11)}-${date.slice(0,10)}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('file').onchange=()=>{const file=$('file').files[0];$('file').value='';if(file)publicImport(file)};
$('analyze').onclick=()=>publicAnalyze('full');$('slicer').onclick=()=>publicAnalyze('slicer');
$('demo').onclick=async()=>{try{const response=await fetch('/exemplo.3mf');if(!response.ok)throw Error('Amostra indisponível.');publicImport(new File([await response.blob()],'Amostra-GPiter3D.3mf'))}catch(e){status(e.message)}};
$('cancel').onclick=()=>publicTerminate();
$('clear').onclick=()=>{if(busy){status('Cancele ou aguarde a análise antes de limpar a sessão.');return;}publicFiles.clear();publicReports.length=0;publicFile=null;publicReport=null;pinned=null;current=null;doc=null;reset();$('workspace').hidden=true;publicTerminate('Sessão limpa. Nenhum arquivo original foi apagado.');publicLibrary()};
$('report').onclick=()=>{if(publicReport)publicDownload(publicReport)};
publicLibrary();
