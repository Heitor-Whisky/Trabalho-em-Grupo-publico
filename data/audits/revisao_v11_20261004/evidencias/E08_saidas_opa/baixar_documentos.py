"""E08 - passo 3: baixa do RAD/CVM (links do IPE) os documentos das OPAs (edital, fatos relevantes, avisos e
comunicados sobre preço, leilão, liquidação, aquisições supervenientes e resgate) e um documento-chave de cada
saída que não é OPA. Extrai o texto com pdftotext (-layout) para fontes/txt/. Rodar da raiz do projeto."""
import re
import sys
import subprocess
import datetime as dt
from pathlib import Path
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from fontes_util import baixar, OUT, FONTES, total_mb

ipe = pl.read_csv(OUT / 'ipe_companhias_saida.csv', infer_schema_length=0).with_columns(
    pl.col('Data_Entrega').str.to_date(strict=False).alias('entrega'))

# casos de OPA: (cvm, ticker, início, fim) do intervalo de busca dos documentos
OPA = [('6815', 'IGBR3', '2023-03-25', '2023-06-20'), ('9539', 'PTNT4', '2026-01-10', '2026-06-20'),
       ('14176', 'ELPL3', '2019-06-20', '2019-12-10'), ('15539', 'NEOE3', '2025-11-20', '2026-05-15'),
       ('19763', 'ENBR3', '2023-03-01', '2023-09-10'), ('19771', 'ARTR3', '2016-03-01', '2016-06-25'),
       ('19925', 'BRPR3', '2023-07-10', '2023-11-05'), ('20451', 'RDNI3', '2025-08-10', '2025-12-31'),
       ('22136', 'TERI3', '2016-06-20', '2016-10-10'), ('22454', 'SHOW3', '2026-03-25', '2026-09-10'),
       ('22551', 'SEDU3', '2018-11-05', '2019-05-30'), ('25569', 'ELMD3', '2025-01-15', '2025-07-05'),
       ('19569', 'GOLL54', '2026-01-20', '2026-04-10'), ('17892', 'STBP3', '2025-08-05', '2025-10-15'),
       ('20842', 'MAGG3', '2018-11-05', '2019-01-30'), ('21482', 'PRML3', '2018-02-01', '2018-05-10'),
       ('21946', 'MPLU3', '2019-02-25', '2019-05-10'), ('24317', 'ZAMP3', '2025-08-01', '2025-12-10'),
       ('25399', 'NGRD3', '2026-05-01', '2026-07-20')]
KW = re.compile(r'OPA|Oferta|Leil|Pre[cç]o|Resgate|Liquida|Squeeze|Superveniente|Put|Cancelamento|Convers|Edital|'
                r'Resultado|Remanescente|Sucesso|Deslist', re.I)
CATS = ['OPA - Edital de Oferta Pública de Ações', 'Fato Relevante', 'Aviso aos Acionistas', 'Comunicado ao Mercado']

# saídas que não são OPA: (cvm, ticker, data de entrega, regex do assunto) do documento-chave
OUTRAS = [('2577', 'CESP3', '2022-03-24', 'Conclus'), ('8087', 'LAME3', '2021-11-03', 'Reorganiza'),
          ('10472', 'SLED4', '2023-10-04', 'Autofal'), ('12793', 'FIBR3', '2019-01-14', 'Conclus'),
          ('14761', 'HGTX3', '2021-09-17', 'Fechamento'), ('16292', 'BRFS3', '2025-09-22', 'Reorganiza'),
          ('17639', 'TIMP3', '2020-09-28', 'conclus'), ('17914', 'MMXM3', '2021-05-20', 'Suspens'),
          ('18970', 'TIET3', '2021-03-23', 'Efetiva'), ('18970', 'GETI3', '2015-10-26', 'Incorpora'),
          ('19909', 'BRML3', '2023-01-06', 'Consuma'), ('20168', 'OGXP3', '2018-11-26', 'Aprova'),
          ('20184', 'CCXC3', '2020-01-03', 'Cancelamento'), ('20354', 'TESA3', '2021-08-02', 'CONCLUS'),
          ('20494', 'IGTA3', '2021-11-19', 'Homologa'), ('20575', 'JBSS3', '2025-06-06', 'Conclus'),
          ('21300', 'ALSC3', '2019-07-30', 'Recesso'), ('22365', 'ENAT3', '2024-08-01', 'Consuma'),
          ('22500', 'BPHA3', '2019-06-11', 'Fal'), ('22691', 'LCAM3', '2022-07-01', 'Consuma'),
          ('22799', 'SQIA3', '2023-11-01', 'Consuma'), ('22845', 'BSEV3', '2021-05-11', 'Incorpora'),
          ('23426', 'OMGE3', '2021-12-23', 'Reorganiza'), ('23485', 'RLOG3', '2021-03-01', 'Reorganiza'),
          ('24090', 'PARD3', '2023-04-13', 'Condi'), ('24171', 'CRFB3', '2025-05-30', 'Fechamento'),
          ('24783', 'NTCO3', '2025-06-23', 'Fechamento'), ('25089', 'PETZ3', '2026-01-02', 'Fechamento'),
          ('2461', 'CLSC6', '2011-12-12', 'Estatuto'), ('8672', 'JPSA4', '2018-01-18', 'convers'),
          ('13986', 'SUZB5', '2017-11-06', 'Novo Mercado'), ('14176', 'ELPL4', '2017-11-22', 'Convers'),
          ('14826', 'PCAR4', '2020-02-21', 'Migra'), ('17892', 'STBP11', '2016-08-16', 'Migra'),
          ('17973', 'KROT11', '2012-12-05', 'Migra'), ('18465', 'UGPA4', '2011-08-01', 'convers'),
          ('19100', 'CTAX11', '2016-04-20', 'Convers'), ('19100', 'LIQO3', '2020-03-09', 'Raz'),
          ('22551', 'ABRE11', '2014-09-08', 'Aprova'), ('24112', 'AZUL4', '2025-12-19', 'Convers'),
          ('19569', 'GOLL4', '2025-06-06', 'Conclui'), ('27740', 'DMMO3', '2023-01-06', '.')]


def nome(r, tk):
    prot = re.search(r'numProtocolo=(\d+)', r['Link_Download']).group(1)
    cat = {'OPA - Edital de Oferta Pública de Ações': 'edital', 'Fato Relevante': 'fr', 'Aviso aos Acionistas': 'aviso',
           'Comunicado ao Mercado': 'comunicado'}.get(r['Categoria'], 'doc')
    return f"{tk}_{r['Data_Entrega']}_{cat}_{prot}.pdf"


def pegar(r, tk, papel):
    arq = nome(r, tk)
    desc = f"RAD/CVM {r['Categoria']} - {r['Nome_Companhia']} - {r['Assunto'] or ''} ({papel})".strip()
    try:
        p = baixar(r['Link_Download'], arq, desc, r['Data_Entrega'])
    except Exception as e:  # registra a falha e segue
        print('FALHA', arq, e)
        return None
    txt = FONTES / 'txt' / (p.stem + '.txt')
    txt.parent.mkdir(exist_ok=True)
    if not txt.exists():
        head = p.read_bytes()[:5]
        if head.startswith(b'%PDF'):
            subprocess.run(['pdftotext', '-layout', str(p), str(txt)], check=False)
        else:
            txt.write_bytes(p.read_bytes())
    return arq


lista = []
for cvm, tk, a, b in OPA:
    s = ipe.filter((pl.col('cvm') == cvm) & (pl.col('entrega') >= dt.date.fromisoformat(a))
                   & (pl.col('entrega') <= dt.date.fromisoformat(b)) & pl.col('Categoria').is_in(CATS))
    for r in s.sort('entrega').iter_rows(named=True):
        ass = r['Assunto'] or ''
        if r['Categoria'].startswith('OPA') or KW.search(ass) or (not ass.strip() and r['Categoria'] != 'Fato Relevante'):
            arq = pegar(r, tk, 'OPA')
            lista.append(dict(cvm=cvm, ticker=tk, papel='OPA', entrega=r['Data_Entrega'], categoria=r['Categoria'],
                              assunto=ass, arquivo=arq, url=r['Link_Download']))
for cvm, tk, data, rx in OUTRAS:
    s = ipe.filter((pl.col('cvm') == cvm) & (pl.col('Data_Entrega') == data)
                   & pl.col('Categoria').is_in(['Fato Relevante', 'Assembleia', 'Comunicado ao Mercado'])
                   & pl.col('Assunto').fill_null('').str.contains(rx))
    if not len(s):
        print('sem documento', tk, data, rx)
        continue
    r = s.sort('Categoria', descending=True).row(0, named=True)
    arq = pegar(r, tk, 'saida_nao_OPA')
    lista.append(dict(cvm=cvm, ticker=tk, papel='saida_nao_OPA', entrega=r['Data_Entrega'], categoria=r['Categoria'],
                      assunto=r['Assunto'], arquivo=arq, url=r['Link_Download']))
pl.DataFrame(lista).write_csv(OUT / 'documentos_baixados.csv')
print(len(lista), 'documentos;', round(total_mb(), 1), 'MB registrados')
