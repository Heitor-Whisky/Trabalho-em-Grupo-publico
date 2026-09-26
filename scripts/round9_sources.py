"""Reproduce only round9's bounded official source downloads; valid cache reused."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import probe_round8 as probe

probe.ROOT=Path('data/research/round9/sources')
probe.URLS={f'COTAHIST_M{m:02}2025.ZIP':f'https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_M{m:02}2025.ZIP' for m in (2,3,4,5,7,8,9,10,11)}
probe.URLS.update({
 'cpc09_r1.pdf':'https://www.cpc.org.br/Arquivos/Documentos/632_CPC%2009%20R1.pdf',
 'weg_df2023.pdf':'https://api.mziq.com/mzfilemanager/v2/d/50c1bd3e-8ac6-42d9-884f-b9d69f690602/b159e7de-c239-856d-26e8-f2a98c995924?origin=1',
 'petrobras_original_nov2023.pdf':'https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1160576&numSequencia=685302&numVersao=1'})
if __name__=='__main__':
 probe.main()
 # Response cookies are unnecessary for reproducibility and never exported.
 path=probe.ROOT/'access_log.json';records=json.loads(path.read_text(encoding='utf8'))
 for r in records:
  if 'headers' in r:r['headers']={k:v for k,v in r['headers'].items() if k.lower() not in ('set-cookie','authorization','cookie')}
 path.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
