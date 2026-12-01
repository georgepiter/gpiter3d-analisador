// Model bytes stay inside this browser worker. There is no upload endpoint.
let engine;
async function ready(){
  if(!engine)engine=(async()=>{
    self.postMessage({progress:'Preparando o motor no navegador… a primeira vez pode demorar.'});
    const {loadPyodide}=await import('https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs');
    const py=await loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/'});
    self.postMessage({progress:'Carregando ferramentas de análise…'});
    await py.loadPackage(['numpy','pillow']);
    const response=await fetch('/analyzer.py');if(!response.ok)throw Error('Motor indisponível. Atualize a página.');
    py.FS.writeFile('/home/pyodide/analyzer.py',await response.text());
    py.runPython(`
import sys,json,gc,zipfile
sys.path.insert(0,'/home/pyodide')
import analyzer
analyzer.MAX_MEMBER=16*1024**2
analyzer.MAX_TOTAL=200*1024**2
analyzer.MAX_FACES=120_000
analyzer.MAX_PLATE_FACES=180_000
`);
    return py;
  })();
  return engine;
}
self.onmessage=async({data})=>{
  const id=data.id;
  try{
    const py=await ready();
    if(data.action==='selftest'){
      for(const name of ['fixtures.py','test_analyzer.py']){
        const response=await fetch('/qa/'+name);if(!response.ok)throw Error('Testes indisponíveis.');
        py.FS.writeFile('/home/pyodide/'+name,await response.text());
      }
      const result=py.runPython(`
import unittest,io
test_output=io.StringIO()
test_result=unittest.TextTestRunner(stream=test_output,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName('test_analyzer'))
json.dumps({'ok':test_result.wasSuccessful(),'tests':test_result.testsRun,'output':test_output.getvalue()})
`);
      self.postMessage({id,ok:true,payload:result});return;
    }
    if(!['catalog','analyze'].includes(data.action))throw Error('Operação inválida.');
    if(!(data.buffer instanceof ArrayBuffer)||data.buffer.byteLength>40*1024**2)throw Error('Limite de 40 MB por arquivo.');
    for(const path of ['/input.3mf','/input.gcode']){try{py.FS.unlink(path)}catch{}}
    const path=data.name.toLowerCase().endsWith('.gcode')?'/input.gcode':'/input.3mf';
    py.FS.writeFile(path,new Uint8Array(data.buffer));
    py.globals.set('request_json',JSON.stringify({action:data.action,plate:data.plate||1,mode:data.mode||'full',path,name:data.name}));
    self.postMessage({progress:data.action==='catalog'?'Lendo as bandejas do arquivo…':'Analisando no seu dispositivo…'});
    const result=py.runPython(`
request=json.loads(request_json)
document=analyzer.catalog(request['path'])
document['name']=request['name']
if request['action']=='catalog':
    document.pop('objects',None)
    payload={'catalog':document}
else:
    function=analyzer.analyze_slicer_data if request['mode']=='slicer' else analyzer.analyze_plate
    analysis=function(request['path'],request['plate'],document)
    payload={'file':document['name'],'sha256':document['sha256'],'limitations':document['limitations'],'version':'3.0-public-browser','analysis':analysis}
result_json=json.dumps(payload,ensure_ascii=False,allow_nan=False)
del document,payload
if 'analysis' in globals():del analysis
gc.collect()
result_json
`);
    if(result.length>24*1024**2)throw Error('Resultado muito grande. Analise um arquivo menor.');
    py.FS.unlink(path);
    self.postMessage({id,ok:true,payload:result});
    py.runPython('del result_json;gc.collect()');
  }catch(error){
    const text=String(error.message||error),match=text.match(/ValueError:\s*([^\n]+)/);
    self.postMessage({id,ok:false,error:match?match[1]:(text.includes('BadZipFile')?'Arquivo 3MF inválido.':text.includes('Failed to fetch')?'Não foi possível baixar o motor. Confira a conexão.':text.slice(-500))});
  }
};
