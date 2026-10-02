import fs from 'node:fs/promises';
import {FileBlob, SpreadsheetFile} from '@oai/artifact-tool';
const root = process.cwd();
const path = root + '/data/audits/v10e_20261002/amostra_publica/coleta.xlsx';
const wb = await SpreadsheetFile.importXlsx(await FileBlob.load(path));
console.log((await wb.inspect({kind:'workbook,sheet,table',maxChars:3500,tableMaxRows:3,tableMaxCols:18})).ndjson);
const sh = wb.worksheets.getItem('coleta');
if (process.argv.includes('--edit')) {
  const changes=JSON.parse(await fs.readFile(root+'/.audit_coleta_work/entries.json','utf8'));
  const original=sh.getUsedRange().values;
  for(let i=1;i<original.length;i++) {
    const r=original[i], entry=changes[String(r[0])];
    if(!entry || (process.argv.includes('--batch2') && (r[0]<11 || r[0]>20))) continue;
    if(process.argv.includes('--batch3') && (r[0]<21 || r[0]>30)) continue;
    const value=entry.values[r[7]];
    if(value===undefined) continue;
    sh.getRange(`L${i+1}:R${i+1}`).values=[['Status Invest',entry.url,'2026-10-02',value,value===null?null:'R$ milhões',entry.capture,entry.notes?.[r[7]]||entry.note||'Coluna anual '+r[6]+'. Valor exibido com sufixo M; sufixo registrado em unidade_site.']];
  }
  console.log((await wb.inspect({kind:'table',range:'coleta!L1:R7',include:'values,formulas',tableMaxRows:7,tableMaxCols:7,maxChars:4000})).ndjson);
  console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},summary:'formula errors'})).ndjson);
  const out=await SpreadsheetFile.exportXlsx(wb);
  await out.save(root+'/.audit_coleta_work/coleta_staged.xlsx');
  console.log('Staged workbook saved.');
} else {
  await fs.writeFile(root+'/.audit_coleta_work/original_values.json',JSON.stringify(sh.getUsedRange().values,null,2));
  console.log(JSON.stringify(sh.getRange('A1:R7').values));
  const preview = await wb.render({sheetName:'coleta',range:'G1:R7',scale:1,format:'png'});
  await fs.writeFile(root+'/.audit_coleta_work/before.png',new Uint8Array(await preview.arrayBuffer()));
}
