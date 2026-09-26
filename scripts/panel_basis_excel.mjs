import fs from 'node:fs/promises';
import { Workbook, SpreadsheetFile } from 'file:///C:/Users/hcarr/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';

const root=process.argv[2]??'data/exports/mestrado_20260916_200025/painel_corrigido_v2';
const sheets=JSON.parse(await fs.readFile(`${root}/excel_data.json`,'utf8'));
const wb=Workbook.create();
await fs.mkdir(`${root}/visual`,{recursive:true});
function letter(n){let s='';for(n++;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;}
const evidence=[];
for(const [index,data] of sheets.entries()){
  const s=wb.worksheets.add(data.name);const count=data.rows.length;const width=data.columns.length;
  const dateCols=data.formats.map((f,i)=>f?.includes('yyyy')?i:-1).filter(i=>i>=0);
  for(const row of data.rows)for(const col of dateCols)if(typeof row[col]==='string'&&/^\d{4}-\d{2}-\d{2}/.test(row[col]))row[col]=new Date(row[col].slice(0,10)+'T00:00:00Z');
  s.getRangeByIndexes(0,0,1,width).values=[data.columns];
  for(let start=0;start<count;start+=500)s.getRangeByIndexes(start+1,0,Math.min(500,count-start),width).values=data.rows.slice(start,start+500);
  s.showGridLines=false;s.freezePanes.freezeRows(1);if(data.name==='Painel')s.freezePanes.freezeColumns(2);
  const header=s.getRangeByIndexes(0,0,1,width);
  header.format={fill:'#17365D',font:{name:'Calibri',size:11,bold:true,color:'#FFFFFF'},wrapText:true,verticalAlignment:'center',rowHeight:54};
  for(let i=0;i<width;i++){
    const col=s.getRangeByIndexes(0,i,count+1,1);col.format.columnWidth=26;
    if(count)s.getRangeByIndexes(1,i,count,1).setNumberFormat(data.formats[i]??'General');
  }
  if(['Conciliacoes','Correcao documental','Revisao escala'].includes(data.name)){
    for(let i=0;i<width;i++){
      if(['control','status','name','classification','decision','page','source_url','sha256'].includes(data.columns[i])){
        s.getRangeByIndexes(0,i,count+1,1).format.columnWidth=data.columns[i]==='source_url'?80:52;
      }
    }
    if(count)s.getRangeByIndexes(1,0,count,width).format={wrapText:true,rowHeight:44,verticalAlignment:'center'};
  }
  if(data.name==='Leia primeiro'){
    s.getRange('A:A').format.columnWidth=22;s.getRange('B:B').format.columnWidth=115;
    s.getRange(`A2:B${count+1}`).format.wrapText=true;s.getRange(`A2:B${count+1}`).format.rowHeight=48;
  }else if(data.name==='Dicionario'){
    [42,48,18,28,80,85].forEach((v,i)=>{s.getRangeByIndexes(0,i,count+1,1).format.columnWidth=v;});
    s.getRangeByIndexes(1,0,count,width).format.wrapText=true;s.getRangeByIndexes(1,0,count,width).format.rowHeight=64;
    s.getRangeByIndexes(1,0,count,width).format.verticalAlignment='top';
  }else if(data.name==='Receitas negativas'){
    s.getRange('F:F').format.columnWidth=75;s.getRange(`F2:F${count+1}`).format.wrapText=true;
    s.getRangeByIndexes(1,0,count,width).format.rowHeight=42;
  }else if(data.name==='Conjuntos e liquidez')s.getRange('B:B').format.columnWidth=46;
  else if(data.name==='Alteracoes por indicador'||data.name==='Cobertura indicadores')s.getRange('A:A').format.columnWidth=48;
  else if(data.name==='Alertas retornos'){s.getRange('H:H').format.columnWidth=80;s.getRange(`H2:H${count+1}`).format.wrapText=true;}
  else if(data.name==='Empresas'||data.name==='Excluidas'){
    s.getRange('C:C').format.columnWidth=64;
    s.getRange('D:E').format.columnWidth=36;
    s.getRangeByIndexes(1,0,count,width).format.wrapText=true;
    s.getRangeByIndexes(1,0,count,width).format.rowHeight=60;
    s.getRangeByIndexes(1,0,count,width).format.verticalAlignment='top';
  }
  if(data.name!=='Leia primeiro')s.tables.add(`A1:${letter(width-1)}${count+1}`,true,`Dados${index+1}`);
  evidence.push({sheet:data.name,rows:count,columns:width});console.log('Built',data.name,count,width);
}
const file=await SpreadsheetFile.exportXlsx(wb);
await file.save(`${root}/PAINEL_MESTRADO_CORRIGIDO.xlsx`);console.log('Workbook saved');
for(const [i,d] of sheets.entries()){
  const range=`A1:${letter(Math.min(d.columns.length,6)-1)}${Math.min(d.rows.length+1,7)}`;
  const png=await wb.render({sheetName:d.name,range,scale:1,format:'png'});
  await fs.writeFile(`${root}/visual/${i}.png`,new Uint8Array(await png.arrayBuffer()));
}
const inspected=await wb.inspect({kind:'table',range:"'Leia primeiro'!A1:B4",include:'values',tableMaxRows:4,tableMaxCols:2,maxChars:1800});
await fs.writeFile(`${root}/visual/inspection.json`,inspected.ndjson);
await fs.writeFile(`${root}/excel_authoring.json`,JSON.stringify({tool:'@oai/artifact-tool',sheets:evidence,formula_policy:'Frozen corrected service results, not spreadsheet recalculation',preview_scope:'First seven rows and up to six columns of every sheet'},null,2));
console.log('Rendered all sheets');
