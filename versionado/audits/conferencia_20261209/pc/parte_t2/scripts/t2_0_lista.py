"""T2 passo 0: a lista da trava de tesouraria em escala trocada, refeita com o master público (2d18583, com o PR 62) nas duas tabelas da P16.
Para cada tabela: tesouraria_escala_suspeita (todas as suspeitas) e conferir_tesouraria_escala com o registro do master (as que ainda param).
Grava lista_<tabela>.csv (suspeitas, com pendente), linhas_<tabela>.parquet (as colunas da linha que a proposta usa), docs_todos_<tabela>.csv
(tesouraria e emitidas de todo documento por classe, para os vizinhos) e docs_pendentes.csv (a união dos documentos pendentes nas duas tabelas)."""
import sys
from pathlib import Path
B = Path('C:/motor_execucoes/conferencia_t2_20261211'); M = B / 'codigo'; S = B / 'saida'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve()), marketdata.__file__
import polars as pl  # noqa: E402
from marketdata.live import capitalizacao as cap  # noqa: E402
c = pl.col
TAB = {'v15_3': Path('C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet'),
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
REG = M / 'data/live/capitalizacao'
P16 = M / 'data/audits/conferencia_20261209/pc/parte_p16'
KS = ('ON', 'PN')
POR_CLASSE = ['tes', 'tes_doc', 'emitidas', 'doc', 'q', 'p', 'estimada', 'escala_x1000', 'escala_evidencia', 'tes_pub_versao', 'tipo_doc', 'versao',
              'tes_ref', 'ref', 'tes_pub', 'pub']
S.mkdir(parents=True, exist_ok=True)
regras, conferidos = cap.ler_regras(REG)
ep = cap.ler_erro_provado(REG)
print('registro do master:', ep.height, 'linhas;', ep.filter(c('motivo').str.to_lowercase().str.contains('tesouraria')).height, 'tratam da tesouraria;',
      len(conferidos.get(cap.TESOURARIA_CONFERIDA, [])), 'tesouraria_conferida')
pend = []
for n, p in TAB.items():
    nomes = pl.read_parquet_schema(p).names()
    cols = (['company_id', 'ano_mes', 'finalidade', 'd', 'a', 'me_documental'] + [f'{x}_{k}' for k in KS for x in POR_CLASSE if f'{x}_{k}' in nomes]
            + [f'{x}_{k}' for k in ('PNA', 'PNB', 'PNC', 'PND') for x in ('q', 'p', 'estimada') if f'{x}_{k}' in nomes])
    t = pl.read_parquet(p, columns=cols)
    sus = cap.tesouraria_escala_suspeita(t)
    try:
        res = cap.conferir_tesouraria_escala(t, ep, conferidos)
        falta = sus.head(0)
        print(n, 'nada para: resolvidas', res.height)
    except cap.TesourariaEscalaSuspeita as e:
        falta = e.lista
    chave = ['company_id', 'ano_mes', 'classe', 'documento']
    sus = sus.join(falta.select(chave).with_columns(pl.lit(True).alias('pendente')), on=chave, how='left').with_columns(c('pendente').fill_null(False))
    sus.write_csv(S / f'lista_{n}.csv')
    falta.write_csv(S / f'passos_{n}_tesouraria_escala_master.csv')
    p16 = pl.read_csv(P16 / f'passos_{n}_tesouraria_escala.csv', infer_schema_length=0)
    print(n, 'suspeitas', sus.height, 'pendentes', falta.height, 'docs', falta.select('company_id', 'documento').unique().height,
          'cias', falta['company_id'].n_unique(), '| P16:', p16.height, p16.select('company_id', 'documento').unique().height)
    mensal = t.filter(c('finalidade') == 'mensal')
    mensal.join(sus.select('company_id', 'ano_mes').unique(), on=['company_id', 'ano_mes'], how='semi').write_parquet(S / f'linhas_{n}.parquet')
    todos = []
    for k in KS:
        doc = pl.coalesce(c(f'tes_doc_{k}').cast(pl.String), c(f'doc_{k}').cast(pl.String))
        todos.append(mensal.select('company_id', 'ano_mes', doc.alias('documento'), pl.lit(k).alias('classe'), c(f'emitidas_{k}').cast(pl.Float64).alias('emitidas'),
                                   c(f'tes_{k}').cast(pl.Float64).alias('tesouraria'), c(f'escala_x1000_{k}').cast(pl.String).alias('escala_x1000'),
                                   c(f'tipo_doc_{k}').cast(pl.String).alias('tipo_doc_quantidade'), c(f'doc_{k}').cast(pl.String).alias('doc_quantidade'))
                     .filter(c('documento').is_not_null() & c('emitidas').is_not_null()))
    todos = pl.concat(todos)
    (todos.group_by('company_id', 'documento', 'classe', maintain_order=True)
     .agg(c('emitidas').first(), c('tesouraria').first(), c('emitidas').n_unique().alias('n_emitidas'), c('tesouraria').n_unique().alias('n_tesouraria'),
          c('escala_x1000').first(), c('tipo_doc_quantidade').first(), c('doc_quantidade').first(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'))
     .write_csv(S / f'docs_todos_{n}.csv'))
    pend.append(falta.with_columns(pl.lit(n).alias('tabela')))
pend = pl.concat(pend)
docs = (pend.group_by('company_id', 'documento', 'classe').agg(
    c('emitidas').first(), c('tesouraria').first(), c('emitidas').n_unique().alias('n_emitidas'), c('tesouraria').n_unique().alias('n_tesouraria'),
    c('documento_vizinho').first(), c('tesouraria_vizinho').first(),
    (c('tabela') == 'v15_3').sum().alias('linhas_v15_3'), (c('tabela') == 'v2_24_bruta').sum().alias('linhas_v2_24_bruta'),
    c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id', 'documento', 'classe'))
docs.write_csv(S / 'docs_pendentes.csv')
print('união: documentos-classe', docs.height, 'documentos', docs.select('company_id', 'documento').unique().height, 'companhias', docs['company_id'].n_unique())
