import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL,fileURLToPath} from 'node:url';
const root=path.dirname(fileURLToPath(import.meta.url));
const require=createRequire('C:/Users/hcarr/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/package.json');
const {FileBlob,SpreadsheetFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(path.join(root,'visual_excerpt.xlsx')));
const names=['Comece aqui','Painel de Fundamentos','Dicionário','Cobertura por variável','Seleção','Retornos futuros','EBITDA validado e estimado','Estimativas e valores'];
await fs.mkdir(path.join(root,'visual'),{recursive:true});
for(let i=0;i<names.length;i++){
 const range=i===0?'A1:B6':i===4?'A1:D6':'A1:H6';
 const image=await wb.render({sheetName:names[i],range,scale:1,format:'png'});
 await fs.writeFile(path.join(root,'visual',`${i+1}.png`),new Uint8Array(await image.arrayBuffer()));
 console.log(names[i],range);
}
