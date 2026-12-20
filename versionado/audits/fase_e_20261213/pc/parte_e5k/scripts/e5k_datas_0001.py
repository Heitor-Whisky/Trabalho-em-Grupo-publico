"""E5k: posições de tesouraria do FRE com data de referência 0001-01-01: quantas, de qual fonte (dados abertos ou trecho do RAD), o que o documento traz no campo e se alguma linha da tabela as usa.
Uso: e5k_datas_0001.py <pacote e5k> <trechos do RAD> <staging>"""
import json, re, sys
from pathlib import Path
import polars as pl
N, TR, E = [Path(x) for x in sys.argv[1:4]]; c = pl.col; S = E / 'leitura'; res = {}
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').filter(c('tipo_doc') == 'FRE_tesouraria').with_columns(c('doc_id').cast(pl.String))
z = P.filter(c('data_ref').dt.year() < 1900)
A = pl.read_parquet(N / 'camada_dados/dados/fre_tesouraria.parquet').with_columns(c('ID_Documento').cast(pl.String))
ids = set(A['ID_Documento'].to_list())
o = []
for r in z.iter_rows(named=True):
    campo, outros = set(), set()
    for p in sorted((TR / r['doc_id']).glob('*MovimentacaoValoresMobiliariosMantidosTesouraria*')):
        b = p.read_bytes().decode('utf8', 'replace')
        for x in re.findall(r'<DataFimExercicioSocial>([^<]*)<', b):
            (campo if x[:4] == '0001' else outros).add(x)
    ab = A.filter((c('ID_Documento') == r['doc_id']) & c('Data_Fim_Exercicio_Social').str.starts_with('0001')).height
    o.append({'company_id': r['company_id'], 'especie': r['especie'], 'doc_id': r['doc_id'], 'data_ref': str(r['data_ref']), 'data_pub': str(r['data_pub']), 'tesouraria': r['tesouraria'],
              'nos_dados_abertos': r['doc_id'] in ids, 'linhas_0001_dados_abertos': ab, 'campo_no_rad': ' '.join(sorted(campo)) or None, 'outros_exercicios_no_rad': ' '.join(sorted(x[:10] for x in outros)) or None})
O = pl.DataFrame(o, infer_schema_length=None).sort('company_id', 'especie', 'data_pub'); O.write_csv(S / 'posicoes_data_0001.csv')
res['total'] = {'posicoes': O.height, 'documentos': O['doc_id'].n_unique(), 'companhias': O['company_id'].n_unique(), 'com_saldo': O.filter(c('tesouraria') != 0).height, 'datas': O['data_ref'].unique().to_list()}
res['fonte'] = O.group_by('nos_dados_abertos', c('campo_no_rad').is_not_null().alias('data_0001_no_xml_do_rad'), (c('linhas_0001_dados_abertos') > 0).alias('data_0001_nos_dados_abertos')).len().to_dicts()
res['por_companhia'] = O.group_by('company_id', 'especie').agg(pl.len(), c('tesouraria').min().alias('min'), c('tesouraria').max().alias('max'), c('data_pub').min().alias('de'), c('data_pub').max().alias('ate'), c('outros_exercicios_no_rad').first()).sort('company_id').to_dicts()
res['dados_abertos_brutos_0001'] = {'linhas': A.filter(c('Data_Fim_Exercicio_Social').str.starts_with('0001')).height}
T = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet')
res['linhas_da_tabela_que_usam'] = {k: T.filter(c(f'tes_ref_original_{k}').cast(pl.Date, strict=False).dt.year() < 1900).height for k in ('ON', 'PN')}
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').filter(c('data_ref').dt.year() < 1900)
res['na_lista_de_leitura'] = L.group_by('causa_leitura', 'company_id').len().to_dicts()
(S / 'resumo_datas_0001.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
