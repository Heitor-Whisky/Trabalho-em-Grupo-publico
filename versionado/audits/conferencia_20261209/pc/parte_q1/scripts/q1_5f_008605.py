"""Q1 passo 5f: 008605 (Metalgráfica Iguaçu), 2022-09 a 2022-12, pelas decisões do pesquisador de 11/12/2026: regra A (conta desde a
homologação), data do ato (cartão "Date of the act", 23:18 UTC) e "New quantity x 23.00" (23:20 UTC).

A ata do CA de 06/09/2022 (IPE 1020734) emite 122.110.092 ON a R$ 1,09, "neste ato" integralmente subscritas pela Prada; o capital passa a
122.351.436 ações, 122.190.540 ON e 160.896 PN. Desde 06/09/2022 a quantidade certa é essa. O preço é o da linha (o último negócio da MTIG4
até o fim do mês, que a linha já dá às duas classes): 25,00 em 2022-09 (29/09/2022) e 23,00 de 2022-10 a 2022-12 (20/10/2022, o último).
- mensal 2022-09..12: erro provado na camada conferencia_q1_20261211, antes = me_documental;
- dezembro_formacao 2022-12: a camada conferencia_p11_20261211 deixou NA; a camada nova encadeia com ela (antes vazio, o depois da P11).
Valida com os leitores do master, sozinha e somada ao registro e às outras propostas Q1 (Renova e regra A), aplica nas duas tabelas e monta
uma cópia do motor do master (motor_q1m_q1) com o registro somado, para medir a base inteira (q1_4b_base_inteira.py).
Uso: q1_5f_008605.py."""
import hashlib, json, re, shutil, sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); M = B / 'motor_q1m'; S = B / 'saida' / 'q1_5'; R = S / 'rascunho_008605'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import capitalizacao as cap  # noqa: E402
REG = M / 'data/live/capitalizacao'; CAMADA = 'conferencia_q1_20261211'; CID = 'BR_CVM_008605'; K = ['company_id', 'ano_mes']
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
pdf = B / 'baixados_ipe/1020734.pdf'; sha_pdf = hashlib.sha256(pdf.read_bytes()).hexdigest()
assert sha_pdf == '27849a36c35d47327222990381f3e03741c9c503050073b674c945320b20f429'
t = re.sub(r'\s+', ' ', (B / 'saida/textos_ipe/1020734.txt').read_text('utf-8'))
for f in ['Realizada em 06 de setembro de 2022', 'mediante a emissão de 122.110.092', 'neste ato, são integralmente subscritas pela única acionista',
          '122.351.436', 'sendo 122.190.540', 'e 160.896']: assert f in t, f
zc = Path('C:/motor_execucoes/cotahist_20261208/COTAHIST_A2022.ZIP'); sha_zc = hashlib.sha256(zc.read_bytes()).hexdigest()
cot = pl.read_parquet('C:/motor_execucoes/cotahist_20261208/cotahist_vista_2010_2026.parquet').filter(c('codneg').str.starts_with('MTIG') & (c('data') >= pl.date(2022, 9, 1)))
ult = {'2022-09': ('2022-09-29', 25.0), '2022-10': ('2022-10-20', 23.0), '2022-11': ('2022-10-20', 23.0), '2022-12': ('2022-10-20', 23.0)}
for am, (d, p) in ult.items():
    x = cot.filter(c('data').cast(pl.String) <= f'{am}-31').sort('data')[-1]
    assert str(x['data'][0]) == d and x['preult'][0] == p and x['codneg'][0] == 'MTIG4', (am, x)
assert cot['data'].max().isoformat() == '2022-10-20'
Q_ON, Q_PN = 122190540, 160896
mestre, mestre_dez = cap.ler_erro_provado(REG), cap.ler_erro_provado_dezembro(REG)
p11 = mestre_dez.filter((c('company_id') == CID) & (c('ano_mes') == '2022-12')); assert p11.height == 1 and p11['depois'][0] in (None, '') and p11['camada'][0] == 'conferencia_p11_20261211'
tabs = {n: pl.read_parquet(p) for n, p in TAB.items()}
doc = (f'IPE 1020734 (RAD, ata do CA de 06/09/2022, entregue 2022-10-07), 1020734.pdf em C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe'
       f' | COTAHIST_A2022.ZIP (C:/motor_execucoes/cotahist_20261208), negócios da MTIG4')
mens, dez = [], []
for am, (d, preco) in ult.items():
    for fin in ('mensal', 'dezembro_formacao'):
        r = {n: x.filter((c('company_id') == CID) & (c('ano_mes') == am) & (c('finalidade') == fin)) for n, x in tabs.items()}
        if not r['v15_3'].height: continue
        a, b = r['v2_24_bruta'].row(0, named=True), r['v15_3'].row(0, named=True)
        assert a['me_documental'] == b['me_documental'] and a['preco_mais_liquida'] == preco == b['preco_mais_liquida'], (am, fin, a, b)
        depois = (Q_ON + Q_PN) * preco
        base = (f"quantidade_antes_da_homologacao, ao contrário (conferência Q1, regra A do pesquisador de 11/12/2026: toda ação emitida conta, paga ou não, "
                f"desde a data do ato que a homologa): a ata do CA de 06/09/2022 (IPE 1020734, entregue em 07/10/2022) emite 122.110.092 ON a R$ 1,09, "
                f"integralmente subscritas pela Prada no próprio ato; o capital passa a 122.190.540 ON e 160.896 PN. A linha de {am} tem "
                f"{a['q_ON']:,.0f} ON e {a['q_PN_total']:,.0f} PN. Preço (decisão do pesquisador de 11/12/2026, \"New quantity x 23.00\"): o último negócio "
                f"da MTIG4 até o fim do mês, {preco:.2f} em {d} (COTAHIST), o mesmo que a linha já dá às duas classes. Depois = 122.351.436 × {preco:.2f}.").replace(',', '.')
        if fin == 'mensal':
            mens.append({'company_id': CID, 'ano_mes': am, 'antes': repr(a['me_documental']), 'depois': repr(depois), 'documento': doc,
                         'sha256': f'{sha_pdf} | {sha_zc}', 'motivo': base + f' Variação {depois / a["me_documental"] - 1:+.2%}.', 'camada': CAMADA})
        else:
            dez.append({'company_id': CID, 'ano_mes': am, 'antes': '', 'depois': repr(depois), 'documento': doc, 'sha256': f'{sha_pdf} | {sha_zc}',
                        'motivo': base + f" Encadeia com a camada conferencia_p11_20261211, que deixou a linha NA (antes {a['me_documental']:.0f}, as 91.418.464 ON "
                                  "integralizadas do DFP 2022); a regra A tira a base daquela NA.", 'camada': CAMADA})
pm, pd_ = pl.DataFrame(mens), pl.DataFrame(dez)
for x in (pm, pd_): cap.validar_erro_provado(x)
pm.write_csv(S / 'erro_provado_008605_proposto.csv'); pd_.write_csv(S / 'erro_provado_dezembro_008605_proposto.csv')
rd = lambda p: pl.read_csv(p, infer_schema_length=0)
outros_m = pl.concat([rd(B / 'saida/q1_6/erro_provado_proposto_q1.csv'), rd(S / 'erro_provado_regra_a_proposto.csv')])
outros_d = pl.concat([rd(B / 'saida/q1_6/erro_provado_dezembro_proposto_q1.csv'), rd(S / 'erro_provado_dezembro_regra_a_proposto.csv')])
som_m, som_d = pl.concat([mestre, outros_m, pm]), pl.concat([mestre_dez, outros_d, pd_])
if R.exists(): shutil.rmtree(R)
for x, (m, dd) in {'sozinha': (pm, pd_), 'somada': (som_m, som_d)}.items():
    (R / x).mkdir(parents=True); m.write_csv(R / x / cap.ERRO_PROVADO); dd.write_csv(R / x / cap.ERRO_PROVADO_DEZEMBRO)
reg_m, reg_d = cap.ler_erro_provado(R / 'somada'), cap.ler_erro_provado_dezembro(R / 'somada')
res = {'propostas': [pm.height, pd_.height], 'leitor_sozinha': [cap.ler_erro_provado(R / 'sozinha').height, cap.ler_erro_provado_dezembro(R / 'sozinha').height],
       'leitor_somada_tudo_q1': [reg_m.height, reg_d.height], 'master': [mestre.height, mestre_dez.height], 'linhas': {}, 'tabelas': {}}
for n, x in tabs.items():
    fm, _, dm, _ = cap.erro_provado_base_inteira(x, reg_m); fd, _, ddv, _ = cap.erro_provado_base_inteira(x, reg_d, 'dezembro_formacao')
    res['tabelas'][n] = {'aplicadas_registro_somado': [fm.height, fd.height], 'divergentes': [dm.height, ddv.height]}
    for f, fin in ((fm, 'mensal'), (fd, 'dezembro_formacao')):
        for r in f.filter(c('company_id') == CID).iter_rows(named=True): res['linhas'][f"{n} {r['ano_mes']} {fin}"] = {k: r[k] for k in ('antes', 'depois', 'camada') if k in r}
# Cópia do motor do master com o registro somado (data/live da cópia, não o do repositório), para a base inteira.
MC = B / 'motor_q1m_q1'
if MC.exists(): shutil.rmtree(MC)
shutil.copytree(M, MC); som_m.write_csv(MC / 'data/live/capitalizacao' / cap.ERRO_PROVADO); som_d.write_csv(MC / 'data/live/capitalizacao' / cap.ERRO_PROVADO_DEZEMBRO)
json.dump(res, open(S / 'validacao_008605.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str); print(json.dumps(res, ensure_ascii=False, default=str))
