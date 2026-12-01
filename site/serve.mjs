import http from 'node:http';
import {readFile,stat} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.join(path.dirname(fileURLToPath(import.meta.url)),'dist');
const raw=await readFile(path.join(root,'_headers'),'utf8'),headers={};
for(const line of raw.split('\n').slice(1)){const at=line.indexOf(':');if(at>0)headers[line.slice(0,at).trim()]=line.slice(at+1).trim();}
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.py':'text/plain; charset=utf-8'};
http.createServer(async(req,res)=>{
  try{const pathname=decodeURIComponent(new URL(req.url,'http://localhost').pathname);const file=path.resolve(root,'.'+(pathname==='/'?'/index.html':pathname));if(!file.startsWith(root+path.sep))throw Error();
    const buffer=await readFile(file);res.writeHead(200,{'Content-Type':types[path.extname(file)]||'application/octet-stream',...headers});res.end(buffer);
  }catch{res.writeHead(404);res.end('Não encontrado');}
}).listen(8771,'127.0.0.1',()=>console.log('Prévia estática com cabeçalhos Netlify: http://127.0.0.1:8771'));
