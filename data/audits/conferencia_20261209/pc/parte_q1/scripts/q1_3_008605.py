"""Q1 passo 3 (b): 008605 (Metalgráfica Iguaçu). Houve grupamento em 2015? As linhas de 2015/2016 têm quantidade e preço
na mesma base? Lê o 17.1 do FRE 47733 (entregue 2015-05-26), o aviso IPE 467181, o COTAHIST de 2015 e 2016 (MTIG3/MTIG4)
e as duas tabelas. Só leitura."""
import csv, io, re, sys, zipfile
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); S = B / 'saida' / 'q1_3'; S.mkdir(parents=True, exist_ok=True)
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
fre = (B / 'saida' / 'textos' / '47733.txt').read_text('utf-8')
blocos = re.findall(r'DataAutorizacaoCapital=(\S+)\s+ValorCapitalSocial=\S+\s+QuantidadeAcoesOrdinarias=(\d+)\s+QuantidadeAcoesPreferenciais=(\d+)', fre)
assert ('2015-04-29T00:00:00', '2083440', '4166880') in blocos and ('2014-04-22T00:00:00', '104172000', '208344000') in blocos, blocos[:4]
aviso = re.sub(r'\s+', ' ', (B / 'saida' / 'textos_ipe' / '467181.txt').read_text('utf-8'))
assert 'negociadas grupadas a partir do primeiro pregão em 29 de maio de 2015' in aviso
assert 104172000 // 50 == 2083440 and 208344000 // 50 == 4166880

cot = []
for ano in (2015, 2016):
    with zipfile.ZipFile(f'C:/motor_execucoes/cotahist_20261208/COTAHIST_A{ano}.ZIP') as z:
        for ln in io.TextIOWrapper(z.open(z.namelist()[0]), encoding='latin-1'):
            cod = ln[12:24].strip()
            if ln[:2] == '01' and cod[:4] == 'MTIG':
                cot.append(dict(data=ln[2:10], codneg=cod, especi=ln[39:49].strip(), preult=int(ln[108:121]) / 100,
                                totneg=int(ln[147:152]), quatot=int(ln[152:170]), fatcot=int(ln[210:217]), isin=ln[230:242]))
cot = pl.DataFrame(cot)
cot.write_csv(S / 'cotahist_mtig_2015_2016.csv')
eg = cot.filter(pl.col('especi').str.contains(' EG'))
print('marcador EG:', eg['data'].min(), '..', eg['data'].max(), sorted(set(eg['codneg'])))
antes = cot.filter((pl.col('codneg') == 'MTIG4') & (pl.col('data') < '20150529')).sort('data').tail(1)
depois = cot.filter((pl.col('codneg') == 'MTIG4') & (pl.col('data') >= '20150529')).sort('data').head(1)
print('MTIG4 último antes / primeiro depois:', antes.select('data', 'preult', 'especi').rows(), depois.select('data', 'preult', 'especi').rows())

linhas = []
for nome, p in TAB.items():
    d = pl.read_parquet(p).filter((pl.col('company_id') == 'BR_CVM_008605') & pl.col('ano_mes').is_between(pl.lit('2015-01'), pl.lit('2016-12')))
    for r in d.sort('ano_mes', 'finalidade').iter_rows(named=True):
        q_pn = sum((r.get(c) or 0) for c in ('q_PN', 'q_PNA', 'q_PNB'))
        base_q = 'pos_grupamento_2015' if r['q_ON'] == 2083440 else ('pre_grupamento_2015' if r['q_ON'] == 104172000 else 'outra')
        linhas.append(dict(tabela=nome, ano_mes=r['ano_mes'], finalidade=r['finalidade'], q_ON=r['q_ON'], q_PN=q_pn, p_ON=r.get('p_ON'), p_PN=r.get('p_PN'),
                           me_documental=r['me_documental'], base_quantidade=base_q))
pl.DataFrame(linhas).write_csv(S / 'linhas_008605_2015_2016.csv')
for l in linhas:
    if l['tabela'] == 'v15_3': print(l)
