// Read-only visual verification of the final OOXML, including literal text fixes.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const require=createRequire(import.meta.url);
const {FileBlob,SpreadsheetFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const [file,payloadPath,destination]=process.argv.slice(2);
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(file));
const {sheets}=JSON.parse(await fs.readFile(payloadPath,'utf8'));
function letter(n){let s='';for(n++;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;}
await fs.mkdir(destination,{recursive:true});
for(const [index,spec] of sheets.entries()){
 const range=`A1:${letter(Math.min(spec.columns.length,spec.preview_columns??4)-1)}${Math.min(spec.rows.length+1,6)}`;
 const png=await wb.render({sheetName:spec.name,range,scale:1,format:'png'});
 await fs.writeFile(path.join(destination,`${index}.png`),new Uint8Array(await png.arrayBuffer()));
 console.log('Inspected final workbook:',spec.name);
}
