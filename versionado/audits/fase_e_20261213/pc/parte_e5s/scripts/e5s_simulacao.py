"""E5s: as linhas que mudam contra a simulação da E5o (13 meses) e contra a E5r (conversões sem a regra da posição mais recente).
Uso: e5s_simulacao.py <linhas_que_mudam.csv da E5s> <simulacao_linhas_que_mudam.csv> <pasta dos pacotes>"""
import sys; import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; L, S = [pl.read_csv(x, infer_schema_length=None) for x in sys.argv[1:3]]; V = L.filter(c('tipo') == 'valor')
j = V.join(S.select(*K, 'tes_ON_com', 'me_e5o', 'efeito'), on=K, how='full', coalesce=True).sort(K)
print('linhas com valor:', V.height, 'simuladas:', S.height, 'tesouraria igual:', j.filter(c('tes_ON_com') == c('tes_ON_depois')).height, 'valor antes igual ao da E5o:', j.filter(c('valor_antes') == c('me_e5o')).height)
print('maior diferença de variação (p.p.):', j.select((c('variacao_pct') - c('efeito') * 100).abs().max()).item()); print('fora da simulação ou só nela:', j.filter(c('tes_ON_com').is_null() | c('tes_ON_depois').is_null()).select(*K, 'variacao_pct').rows())
B = sys.argv[3]; f = '/dados/capitalizacao_documental.parquet'; r = pl.read_parquet(f'{B}/ff3_pacote_v2_25_e5r{f}', columns=[*K, 'me_documental', 'tes_ON']); s = pl.read_parquet(f'{B}/ff3_pacote_v2_25_e5s{f}', columns=[*K, 'me_documental', 'tes_ON'])
x = L.select(K).join(r, on=K, how='left').join(s, on=K, how='left', suffix='_e5s'); print('E5r e E5s com o mesmo valor nas linhas que mudam:', x.filter(c('me_documental').eq_missing(c('me_documental_e5s'))).height, 'de', x.height)
