"""E5ad: reúne, para as companhias do universo, as fontes já no PC (sem baixar nada): movimentação de tesouraria e reduções de capital dos FRE (dados
abertos e trechos do RAD), item 15.1 dos dados abertos (linha "Ações Tesouraria") e o índice do IPE.
Uso: e5ad_fontes.py <diag_motivos.csv> <fre_capital> <fre_versoes_rad> <pasta_ipe> <saida>"""
import sys, os, io, glob, json, zipfile, re
import xml.etree.ElementTree as ET
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
c = pl.col
DIAG, FREA, RAD, IPE, OUT = sys.argv[1:6]
dg = pl.read_csv(DIAG, infer_schema_length=0).with_columns(c('delta').cast(pl.Float64))
alvo = dg.filter(c('motivo').is_in(['seguinte_nao_confirma', 'seguinte_a_mais_de_400_dias', 'marcada']) & (c('delta') < 0))
cias = sorted(set(alvo['company_id'].to_list()))
cvm = {x.replace('BR_CVM_', '') for x in cias}
print('companhias:', len(cias))


def ler_zip(z, nome):
    with zipfile.ZipFile(z) as f:
        if nome not in f.namelist():
            return None
        return pl.read_csv(io.BytesIO(f.read(nome).decode('latin1').encode('utf8')), separator=';', infer_schema_length=0, quote_char='"', truncate_ragged_lines=True)


# --- dados abertos: índice de documentos (CNPJ, CD_CVM, ID_DOC, entrega) e as tabelas ---
idx, mov, red, redc, pos = [], [], [], [], []
for z in sorted(glob.glob(FREA + '/fre_cia_aberta_*.zip')):
    ano = re.search(r'(\d{4})', os.path.basename(z)).group(1)
    i = ler_zip(z, f'fre_cia_aberta_{ano}.csv')
    if i is not None:
        idx.append(i.select('CNPJ_CIA', 'CD_CVM', 'ID_DOC', 'DT_RECEB', 'VERSAO', 'DT_REFER'))
    for lst, nome in ((mov, 'valor_mobiliario_tesouraria_movimentacao'), (red, 'capital_social_reducao'), (redc, 'capital_social_reducao_classe_acao'), (pos, 'posicao_acionaria')):
        t = ler_zip(z, f'fre_cia_aberta_{nome}_{ano}.csv')
        if t is not None:
            lst.append(t)
IDX = pl.concat(idx, how='diagonal').filter(c('CD_CVM').is_in(list(cvm))).unique()
cnpjs = set(IDX['CNPJ_CIA'].to_list())
ent = IDX.select(c('ID_DOC').alias('ID_Documento'), c('DT_RECEB').alias('entrega'), ('BR_CVM_' + c('CD_CVM')).alias('company_id')).unique('ID_Documento')
ESPA = {'Ordinária': 'ON', 'Preferencial': 'PN'}
M = pl.concat(mov, how='diagonal').filter(c('CNPJ_Companhia').is_in(list(cnpjs)) & (c('Valor_Mobiliario') == 'Ações')).join(ent, on='ID_Documento', how='left')
M = M.select('company_id', c('Especie_Acao').replace_strict(ESPA, default=None).alias('especie'), c('Tipo_Classe_Acao_Preferencial').alias('classe'),
             c('Data_Inicio_Exercicio_Social').str.to_date().alias('ex_ini'), c('Data_Fim_Exercicio_Social').str.to_date().alias('ex_fim'),
             *[c(a).cast(pl.Float64).alias(b) for a, b in (('Quantidade_Inicial', 'inicial'), ('Quantidade_Adquirida', 'aquisicao'), ('Quantidade_Alienada', 'alienacao'),
                                                            ('Quantidade_Cancelada', 'cancelamento'), ('Quantidade_Final', 'final'))],
             c('ID_Documento').alias('doc'), c('Versao').alias('versao'), c('entrega').str.to_date(), pl.lit('dados_abertos').alias('fonte'))
R = pl.concat(red, how='diagonal').filter(c('CNPJ_Companhia').is_in(list(cnpjs))).join(ent, on='ID_Documento', how='left').select(
    'company_id', c('Data_Deliberacao').str.to_date(strict=False).alias('deliberacao'), c('Data_Reducao').str.to_date(strict=False).alias('data_reducao'),
    c('Quantidade_Acoes_Ordinarias').cast(pl.Float64).alias('q_ON'), c('Quantidade_Acoes_Preferenciais').cast(pl.Float64).alias('q_PN'), c('Valor_Total_Reducao').alias('valor'),
    c('Forma_Restituicao').alias('forma'), c('Razao_Reducao').alias('razao'), c('ID_Documento').alias('doc'), c('entrega').str.to_date(), pl.lit('dados_abertos').alias('fonte'))
P = pl.concat(pos, how='diagonal').filter(c('CNPJ_Companhia').is_in(list(cnpjs)) & c('Acionista').str.to_lowercase().str.contains('tesouraria')
                                           & (c('ID_Acionista_Relacionado').is_null() | (c('ID_Acionista_Relacionado') == ''))).join(ent, on='ID_Documento', how='left').select(
    'company_id', c('ID_Documento').alias('doc'), c('Quantidade_Acao_Ordinaria_Circulacao').cast(pl.Float64).alias('tes15_ON'),
    c('Quantidade_Acao_Preferencial_Circulacao').cast(pl.Float64).alias('tes15_PN'), c('entrega').str.to_date(), c('Data_Composicao_Capital_Social').alias('data_composicao'))
print('dados abertos: movimentação', M.height, '| reduções', R.height, '| 15.1 tesouraria', P.height)

# --- trechos do RAD ---
tr = pl.read_csv(RAD + '/trechos.csv', infer_schema_length=0).filter(c('tipo_doc') == 'FRE')
tr = tr.with_columns(cd=c('trechos_sha256').str.extract(r'"(\d{6})\d{8}', 1)).filter(c('cd').is_in(list(cvm)))
print('versões do RAD das companhias:', tr.height)
ESPX = {'1': 'ON', '2': 'PN'}
mx, rx = [], []
for r in tr.iter_rows(named=True):
    pasta = f"{RAD}/trechos/{r['id_rad']}"
    for f in glob.glob(pasta + '/*MovimentacaoValoresMobiliariosMantidosTesouraria.xml'):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for e in root:
            g = lambda t: (e.find('.//' + t).text if e.find('.//' + t) is not None else None)
            if g('CodigoValorMobiliario') not in (None, '1'):
                continue
            mx.append({'company_id': 'BR_CVM_' + r['cd'], 'especie': ESPX.get(g('CodigoEspecieAcao')), 'classe': g('CodigoClasseAcaoPreferencial'),
                       'ex_ini': (g('DataInicioExercicioSocial') or '')[:10], 'ex_fim': (g('DataFimExercicioSocial') or '')[:10],
                       'inicial': g('QuantidadeFisicaSaldoInicial'), 'aquisicao': g('QuantidadeFisicaAquisicao'), 'alienacao': g('QuantidadeFisicaAlienacao'),
                       'cancelamento': g('QuantidadeFisicaCancelamento'), 'final': g('QuantidadeFisicaSaldoFinal'), 'doc': r['id_rad'], 'versao': r['versao_lista'],
                       'entrega': r['data_entrega_lista'], 'fonte': 'rad'})
    for f in glob.glob(pasta + '/*ReducaoCapitalEmissor.xml'):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for e in root:
            g = lambda t: (e.find('.//' + t).text if e.find('.//' + t) is not None else None)
            rx.append({'company_id': 'BR_CVM_' + r['cd'], 'deliberacao': (g('DataDeliberacao') or '')[:10], 'data_reducao': (g('DataReducaoCapital') or '')[:10],
                       'q_ON': g('QuantidadeAcaoOrdinaria'), 'q_PN': g('QuantidadeAcaoPreferencial'), 'valor': g('ValorTotalReducaoCapital'),
                       'forma': g('DescricaoFormaRestituicao'), 'razao': g('RazaoParaReducao'), 'doc': r['id_rad'], 'entrega': r['data_entrega_lista'], 'fonte': 'rad'})
MX = pl.DataFrame(mx, infer_schema_length=None).with_columns(*[c(x).cast(pl.Float64) for x in ('inicial', 'aquisicao', 'alienacao', 'cancelamento', 'final')],
                                                            c('ex_ini').str.to_date(strict=False), c('ex_fim').str.to_date(strict=False), c('entrega').str.to_date(strict=False))
RX = pl.DataFrame(rx, infer_schema_length=None).with_columns(c('q_ON').cast(pl.Float64), c('q_PN').cast(pl.Float64), c('deliberacao').str.to_date(strict=False),
                                                            c('data_reducao').str.to_date(strict=False), c('entrega').str.to_date(strict=False)) if rx else None
print('RAD: movimentação', MX.height, '| reduções', 0 if RX is None else RX.height)
MOV = pl.concat([M.with_columns(c('classe').cast(pl.Utf8), c('versao').cast(pl.Utf8)), MX.with_columns(c('classe').cast(pl.Utf8), c('versao').cast(pl.Utf8))], how='diagonal_relaxed')
RED = pl.concat([R, RX], how='diagonal_relaxed') if RX is not None else R
MOV.write_parquet(OUT + '/f_movimentacao.parquet'); RED.write_parquet(OUT + '/f_reducoes.parquet'); P.write_parquet(OUT + '/f_15_1_tesouraria.parquet')
print('espécies da movimentação:', MOV.group_by('fonte', 'especie').len().sort('fonte', 'especie').rows())

ip = []
for z in sorted(glob.glob(IPE + '/ipe_cia_aberta_*.zip')):
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            ip.append(pl.read_csv(io.BytesIO(f.read(n).decode('latin1').encode('utf8')), separator=';', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True))
I = pl.concat(ip, how='diagonal').with_columns(cd=c('Codigo_CVM').str.zfill(6)).filter(c('cd').is_in(list(cvm)))
I = I.select(('BR_CVM_' + c('cd')).alias('company_id'), c('Data_Referencia').str.to_date(strict=False).alias('data_ref'), c('Data_Entrega').str.to_date(strict=False).alias('entrega'),
             'Categoria', 'Tipo', 'Especie', 'Assunto', c('Protocolo_Entrega').alias('protocolo'), c('Link_Download').str.extract(r'numProtocolo=(\d+)').alias('num_protocolo'))
I.write_parquet(OUT + '/f_ipe.parquet')
print('IPE das companhias:', I.height, '| com "cancel" no assunto/tipo/espécie:', I.filter(pl.concat_str('Categoria', 'Tipo', 'Especie', 'Assunto', separator=' ', ignore_nulls=True).str.to_lowercase().str.contains('cancel')).height)
