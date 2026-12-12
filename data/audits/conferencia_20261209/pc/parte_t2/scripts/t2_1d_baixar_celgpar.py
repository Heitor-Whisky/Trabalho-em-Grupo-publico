"""T2 passo 1b (Celgpar, ITR/DFP 2015-2019): baixa do RAD os pacotes inteiros (ITR/DFP/FRE) dos documentos que a T2 lê, para rad/<id>.zip, com sha256 em rad/indice.csv.
Liberação de downloads pelo Heitor (brief da T2). Os pacotes são dados não confiáveis: só são lidos depois, com python -I, nunca executados."""
import sys, csv, hashlib, time
from pathlib import Path
B = Path('C:/motor_execucoes/conferencia_t2_20261211'); M = B / 'codigo'; R = B / 'rad'
sys.path.insert(0, str(M))
from marketdata.sources.cvm.rad_versions import RadClient  # noqa: E402
pend = {r['documento'] for r in csv.DictReader(open(B / 'saida/docs_pendentes.csv', encoding='utf-8'))}
extra = {'8318': '008753 FRE 2011 v1 (cancelamento)', '7855': '008753 ITR 1T11', '10840': '008753 ITR 2T11', '12241': '008753 ITR 3T11',
         '14837': '008753 DFP 2011', '17461': '008753 ITR 1T12', '1556': '008753 FRE 2010 v1', '16391': '008753 FRE 2011 v2',
         '86211': 'erro contrário 019909', '136781': 'erro contrário 020044', '109790': 'erro contrário 025070', '16456': 'erro contrário 019100',
         '34778': 'erro contrário 019100', '125782': 'erro contrário 002437'}
for i in ('11539 11929 15041 18774 19277 21557 23969 26849 29406 31631 31634 32850 35769 37860 40526 42391 45516 14400 18877 20303 31396 35129').split():
    extra[i] = '021393 ITR/DFP/FRE vizinho'
extra = {'47423': '021393 ITR/DFP 2015-2019', '50102': '021393 ITR/DFP 2015-2019', '51937': '021393 ITR/DFP 2015-2019', '56414': '021393 ITR/DFP 2015-2019', '58088': '021393 ITR/DFP 2015-2019', '59019': '021393 ITR/DFP 2015-2019', '60970': '021393 ITR/DFP 2015-2019', '65630': '021393 ITR/DFP 2015-2019', '66980': '021393 ITR/DFP 2015-2019', '66989': '021393 ITR/DFP 2015-2019', '68030': '021393 ITR/DFP 2015-2019', '70020': '021393 ITR/DFP 2015-2019', '74658': '021393 ITR/DFP 2015-2019', '75970': '021393 ITR/DFP 2015-2019', '77369': '021393 ITR/DFP 2015-2019', '77371': '021393 ITR/DFP 2015-2019', '79187': '021393 ITR/DFP 2015-2019', '83609': '021393 ITR/DFP 2015-2019', '83934': '021393 ITR/DFP 2015-2019', '86559': '021393 ITR/DFP 2015-2019', '89498': '021393 ITR/DFP 2015-2019', '54518': '021393 ITR/DFP 2015-2019', '63680': '021393 ITR/DFP 2015-2019', '72744': '021393 ITR/DFP 2015-2019', '73334': '021393 ITR/DFP 2015-2019', '81764': '021393 ITR/DFP 2015-2019', '82337': '021393 ITR/DFP 2015-2019', '91957': '021393 ITR/DFP 2015-2019', '92423': '021393 ITR/DFP 2015-2019'}
alvo = sorted(extra, key=int)
idx = R / 'indice.csv'
feitos = {r['id_rad'] for r in csv.DictReader(open(idx, encoding='utf-8'))} if idx.exists() else set()
cli = RadClient(min_interval=1.5)
novo = not idx.exists()
with open(idx, 'a', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    if novo:
        w.writerow(['id_rad', 'motivo', 'bytes', 'sha256', 'baixado_em', 'url'])
    for d in alvo:
        if d in feitos:
            continue
        try:
            b = cli.download(d)
        except Exception as e:  # noqa: BLE001
            print('falhou', d, repr(e)[:200]); continue
        (R / f'{d}.zip').write_bytes(b)
        w.writerow([d, extra.get(d, 'pendente da trava T2'), len(b), hashlib.sha256(b).hexdigest(), time.strftime('%Y-%m-%dT%H:%M:%S'),
                    f'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={d}'])
        f.flush(); print('ok', d, len(b))
print('alvo', len(alvo))
