document.getElementById('run').onclick=()=>{
  const button=document.getElementById('run'),status=document.getElementById('status'),output=document.getElementById('output');
  button.disabled=true;output.textContent='';
  const worker=new Worker('/public-worker.mjs',{type:'module'});
  const timer=setTimeout(()=>{worker.terminate();status.textContent='Tempo limite excedido.';button.disabled=false},120000);
  worker.onmessage=({data})=>{if(data.progress){status.textContent=data.progress;return}clearTimeout(timer);button.disabled=false;
    if(data.ok){const result=JSON.parse(data.payload);status.textContent=result.ok?`${result.tests} testes passaram no navegador.`:'Há testes com falha.';output.textContent=result.output;}
    else status.textContent=data.error;
    worker.terminate();
  };
  worker.onerror=event=>{clearTimeout(timer);worker.terminate();button.disabled=false;status.textContent='Falha ao iniciar: '+event.message};
  worker.postMessage({id:1,action:'selftest'});
};
