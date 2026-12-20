"""E5j: as formações de dezembro da lista e a trava da posição superada. A data de corte `a` da formação é meses depois de dezembro, então a trava acusa também o ITR do ano seguinte
(por desenho a formação usa a posição de dezembro); aqui só vale posição superadora com data até 31/12. Entrada: e5g_medir_dezembro.py.
Uso: e5j_dezembros.py <staging> <fre_tesouraria usado na medição> <fre_tesouraria do pacote>"""
import json, sys
from pathlib import Path
import polars as pl
E = Path(sys.argv[1]); c = pl.col; K = ['company_id', 'ano_mes', 'classe']
z = pl.read_csv(E / 'e5g_dez/data/classes_e5g.csv', infer_schema_length=None).filter((c('tabela') == 'v2_25') & c('trava_ajustada')).with_columns(ate_dez=c('pos_data').cast(pl.String).str.slice(0, 7) <= c('ano_mes'))
t = pl.read_csv(E / 'leitura/linhas_travadas_com_caso.csv', infer_schema_length=None).filter(c('finalidade') != 'mensal').join(z.filter(c('ate_dez')).select(*K, 'pos_documento', 'pos_data', 'pos_quantidade'), on=K, how='left')
t = t.with_columns(travada=c('pos_documento').is_not_null(), sem_documento=c('doc_usado').is_null(), valor=c('me_e5j').is_not_null())
t.write_csv(E / 'leitura/dezembros_da_lista.csv')
res = {'classes_travadas_com_qualquer_data': z.height, 'classes_travadas_com_posicao_ate_dezembro': int(z['ate_dez'].sum()),
       'formacoes': [{'travada': r[0], 'sem_documento': r[1], 'tem_valor': r[2], 'formacoes': r[3], 'quais': ' '.join(sorted(r[4]))} for r in t.group_by('travada', 'sem_documento', 'valor').agg(pl.struct('company_id', 'ano_mes').n_unique().alias('n'), (c('company_id').str.slice(-6) + '/' + c('ano_mes').str.slice(0, 4) + '/' + c('classe')).alias('q')).rows()],
       'fora_da_lista': z.filter(c('ate_dez')).join(t.select(K), on=K, how='anti').select(*K, 'pos_documento', 'pos_data', 'pos_quantidade', 'tesouraria_tabela').to_dicts()}
a, b = pl.read_parquet(sys.argv[2]), pl.read_parquet(sys.argv[3])
res['fre_tesouraria'] = {'linhas': [a.height, b.height], 'mesmas_colunas': a.columns == b.columns, 'conteudo_igual': a.columns == b.columns and a.sort(a.columns).equals(b.sort(a.columns))}
(E / 'leitura/resumo_dezembros.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
