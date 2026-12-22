"""E5ar: efeito no me_documental do que os documentos no disco dizem, linha a linha, com os preços e a tesouraria do próprio e04 (_e5aq). Só leitura.
Uso: e5ar_efeitos.py <pacote_e5aq> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full")
c = pl.col
P, OUT = sys.argv[1:3]
cd = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet')


def linha(cvm, m, f='mensal'):
    return cd.filter(c('company_id') == 'BR_CVM_' + cvm, c('ano_mes') == m, c('finalidade') == f).row(0, named=True)


out = []


def reg(caso, cvm, m, f, hoje, novo, como):
    r = linha(cvm, m, f)
    ef = None if hoje is None or novo is None else novo / hoje - 1
    out.append({'caso': caso, 'company_id': cvm, 'ano_mes': m, 'finalidade': f, 'me_documental_hoje': hoje, 'me_documental_pelo_documento': novo, 'efeito': ef,
                'mktcap_serie_v2': r['mktcap_serie_v2'], 'como': como})


# 1. 021636: conversão de 1.627.706 ON em PN registrada pelo escriturador em 24/03/2020 (comunicado 748234): 31.352.518 ON e 10.367.206 PN desde então
for m in ('2020-03', '2020-04', '2020-05'):
    r = linha('021636', m)
    reg(1, '021636', m, 'mensal', r['me_documental'], 31352518 * r['p_ON'] + 10367206 * r['p_PN'], '31.352.518 ON e 10.367.206 PN desde 24/03/2020 (748234)')
r = linha('021636', '2019-12', 'dezembro_formacao')
reg(1, '021636', '2019-12', 'dezembro_formacao', r['me_documental'], 32980224 * r['p_ON'] + 8739500 * r['p_PN'], '32.980.224 ON e 8.739.500 PN em 30/12/2019 (a conversão é de 24/03/2020)')
# 2. 004537 06/2020: tesouraria da versão 2 do ITR de 03/2020 (entregue em 09/07/2020): 23.100 ON e 297.600 PN; emitidas do FRE 94077
r = linha('004537', '2020-06')
reg(2, '004537', '2020-06', 'mensal', r['me_documental'], (8174413 - 23100) * r['p_ON'] + (11926570 - 297600) * r['p_PN'], 'tesouraria da versão 2 do ITR de 03/2020 (09/07/2020)')
# 3. 016101 09/2024: 115.936.297 ON integralizadas, autorização de 19/09/2024 (FRE 142424, 17.1); tesouraria do e04 (0)
r = linha('016101', '2024-09')
reg(3, '016101', '2024-09', 'mensal', r['me_documental'], (115936297 - (r['tes_ON'] or 0)) * r['p_ON'], '115.936.297 ON desde 19/09/2024 (FRE 142424, homologação no índice do IPE)')
r = linha('016101', '2024-09')
reg(3, '016101', '2024-09', 'mensal', r['me_documental'], (115936297 - 32913) * r['p_ON'], '115.936.297 ON e tesouraria de 32.913 na posição de 30/09/2024 (ITR do 3T24, entregue em 13/11/2024)')
# 4. 022799 formação de 12/2014: emitidas de 11.787.203 (homologação de 30/08/2013; decisão de 11/12/2026, a ação conta desde a homologação, paga ou não), tesouraria de 432.300
r = linha('022799', '2014-12', 'dezembro_formacao')
reg(4, '022799', '2014-12', 'dezembro_formacao', r['me_documental'], (11787203 - r['tes_ON']) * r['p_ON'], '11.787.203 ON emitidas (FRE 45818 e 48531), tesouraria de 432.300 (FRE 48531)')
r = linha('020710', '2018-12', 'dezembro_formacao')
reg(4, '020710', '2018-12', 'dezembro_formacao', r['me_documental'], r['me_documental'], 'sem mudança: tesouraria de 1.218.772 sem aquisição nem cancelamento em 2018 (FRE 85152)')
# 6. 011312: 328.544.466 ON integralizadas com data de 28/10/2024 (FRE 143542); 11 e 12/2024 já as contam. 10/2024 (d = 31/10/2024) não
for m in ('2024-10', '2024-11', '2024-12'):
    r = linha('011312', m)
    novo = (328544466 - r['tes_ON']) * r['p_ON'] + r['me_PN'] if m == '2024-10' else r['me_documental']
    reg(6, '011312', m, 'mensal', r['me_documental'], novo, 'com 328.544.466 ON se já existissem em 31/10/2024' if m == '2024-10' else 'já conta 328.544.466 ON (FRE 143542, 28/10/2024)')
X = pl.DataFrame(out)
X.write_csv(OUT + '/e5ar_efeitos.csv')
print(X.write_csv())
