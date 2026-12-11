"""Q1 passo 5e: valida as propostas da regra A (q1_5c_atas.py) com os leitores do master (motor_q1m), sozinhas e somadas ao registro e
às propostas da Renova (passo 6), e confere que cada uma se aplica nas duas tabelas (erro_provado_base_inteira), sem tocar em data/live.
Uso: q1_5e_validar.py."""
import json, shutil, sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); M = B / 'motor_q1m'; S = B / 'saida' / 'q1_5'; R = S / 'rascunho'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import capitalizacao as cap  # noqa: E402
REG = M / 'data/live/capitalizacao'; K = ['company_id', 'ano_mes']
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
rd = lambda p: pl.read_csv(p, infer_schema_length=0)
am, ad = rd(S / 'erro_provado_regra_a_proposto.csv'), rd(S / 'erro_provado_dezembro_regra_a_proposto.csv')
rm, rdz = rd(B / 'saida/q1_6/erro_provado_proposto_q1.csv'), rd(B / 'saida/q1_6/erro_provado_dezembro_proposto_q1.csv')
mm, md = cap.ler_erro_provado(REG), cap.ler_erro_provado_dezembro(REG)
if R.exists(): shutil.rmtree(R)
for x, (m, d) in {'sozinha': (am, ad), 'somada': (pl.concat([mm, rm, am]), pl.concat([md, rdz, ad]))}.items():
    (R / x).mkdir(parents=True); m.write_csv(R / x / cap.ERRO_PROVADO); d.write_csv(R / x / cap.ERRO_PROVADO_DEZEMBRO)
res = {'propostas': [am.height, ad.height], 'leitor_sozinha': [cap.ler_erro_provado(R / 'sozinha').height, cap.ler_erro_provado_dezembro(R / 'sozinha').height],
       'leitor_somada_master_renova_regra_a': [cap.ler_erro_provado(R / 'somada').height, cap.ler_erro_provado_dezembro(R / 'somada').height],
       'master': [mm.height, md.height], 'renova': [rm.height, rdz.height],
       'ja_no_master': mm.join(am.select(K), on=K, how='semi').height + md.join(ad.select(K), on=K, how='semi').height, 'tabelas': {}}
for n, p in TAB.items():
    t = pl.read_parquet(p)
    fm, jm, dm, nm = cap.erro_provado_base_inteira(t, am); fd, jd, dd, nd = cap.erro_provado_base_inteira(t, ad, 'dezembro_formacao')
    res['tabelas'][n] = {'aplicadas': [fm.height, fd.height], 'ja_na_base': [jm.height, jd.height], 'divergentes': [dm.height, dd.height], 'ainda_nao_aplicavel': [nm.height, nd.height]}
json.dump(res, open(S / 'validacao_regra_a.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False))
