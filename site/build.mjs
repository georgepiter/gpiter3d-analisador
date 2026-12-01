import {mkdir,copyFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.dirname(fileURLToPath(import.meta.url));
await mkdir(path.join(root,'dist','qa'),{recursive:true});
for(const asset of ['index.html','app.js','style.css','public.css','public.js','public-worker.mjs','qa.html','qa.js','_headers'])await copyFile(path.join(root,asset),path.join(root,'dist',asset));
for(const asset of ['analyzer.py','exemplo.3mf'])await copyFile(path.join(root,'..',asset),path.join(root,'dist',asset));
for(const asset of ['test_analyzer.py','fixtures.py'])await copyFile(path.join(root,'..',asset),path.join(root,'dist','qa',asset));
console.log('Site pronto em site/dist. Sem contas, bancos ou arquivos privados.');
