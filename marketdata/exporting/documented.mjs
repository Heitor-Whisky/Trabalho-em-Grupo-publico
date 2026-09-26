import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const require=createRequire(import.meta.url);
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const [input,output]=process.argv.slice(2);
const {sheets}=JSON.parse(await fs.readFile(input,'utf8'));
const wb=Workbook.create();
const evidence=[];
function letter(n){let s='';for(n++;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;}
for(const [index,data] of sheets.entries()){
 const sheet=wb.worksheets.add(data.name),count=data.rows.length,width=data.columns.length;
 for(const row of data.rows)for(let c=0;c<width;c++){
  if(data.formats[c].includes('yyyy')&&typeof row[c]==='string'&&/^\d{4}-\d{2}-\d{2}/.test(row[c]))row[c]=new Date(row[c].slice(0,10)+'T00:00:00Z');
  else if(typeof row[c]==='string'&&row[c].startsWith('='))row[c]="'"+row[c];
 }
 // Text formats must precede assignment, otherwise numeric-looking identifiers
 // can be inferred as numbers before the formatting is applied.
 for(let c=0;c<width;c++)if(count)sheet.getRangeByIndexes(1,c,count,1).setNumberFormat(data.formats[c]);
 sheet.getRangeByIndexes(0,0,1,width).values=[data.columns];
 for(let n=0;n<count;n+=500)sheet.getRangeByIndexes(n+1,0,Math.min(500,count-n),width).values=data.rows.slice(n,n+500);
 sheet.showGridLines=true;
 sheet.getRangeByIndexes(0,0,count+1,width).format.font={name:'Arial',size:10};
 sheet.getRangeByIndexes(0,0,1,width).format={fill:'#253D52',font:{name:'Arial',size:10,bold:true,color:'#FFFFFF'},wrapText:true,rowHeight:data.header_height??56,verticalAlignment:'center'};
 for(let c=0;c<width;c++){
  sheet.getRangeByIndexes(0,c,count+1,1).format.columnWidth=data.widths[c];
  if(count)sheet.getRangeByIndexes(1,c,count,1).setNumberFormat(data.formats[c]);
 }
 if(data.wrap&&count)sheet.getRangeByIndexes(1,0,count,width).format={wrapText:true,rowHeight:data.row_height??65,verticalAlignment:'top'};
 if(data.freeze_rows!==0)sheet.freezePanes.freezeRows(1);
 if(data.freeze_columns)sheet.freezePanes.freezeColumns(data.freeze_columns);
 if(data.table!==false&&count){const table=sheet.tables.add(`A1:${letter(width-1)}${count+1}`,true,`Delivery${index+1}`);table.showFilterButton=true;}
 evidence.push({sheet:data.name,rows:count,columns:width});console.log('Built',data.name,count,width);
}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(output);
// Preview rendering uses a native graphics runtime and can terminate Node.
// Keep it out of the export's critical path; inspect the saved workbook in a
// separate process. Export correctness is verified against canonical tables.
await fs.writeFile(path.join(path.dirname(input),'authoring.json'),JSON.stringify({sheets:evidence,visual_scope:'Preview rendering is a separate optional validation step'},null,2));
if(process.env.MARKETDATA_EXPORT_PREVIEWS==='1'){
const visual=path.join(path.dirname(input),'visual');await fs.mkdir(visual,{recursive:true});
for(const [i,data] of sheets.entries()){
 const range=`A1:${letter(Math.min(data.columns.length,data.preview_columns??4)-1)}${Math.min(data.rows.length+1,6)}`;
 const png=await wb.render({sheetName:data.name,range,scale:1,format:'png'});
 await fs.writeFile(path.join(visual,`${i}.png`),new Uint8Array(await png.arrayBuffer()));
}
}
console.log('Saved',output);
