"""Deriva gerar_excel_estudo_v17.py de data/audits/didatico_v16_2_20261030/gerar_excel_estudo_v16_2.py por substituição conferida: cada trecho tem de aparecer o número de vezes
declarado. Executar da raiz: python data/audits/didatico_v17_20261030/derivar_excel_v17.py. Só escreve o gerador; não lê dados."""
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/didatico_v16_2_20261030/gerar_excel_estudo_v16_2.py"
TARGET = O / "gerar_excel_estudo_v17.py"

DOCSTRING = '''"""Planilha didática da base v17 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).

Derivada do gerador da v16.2 por derivar_excel_v17.py. Entradas: data/exports/mestrado_didatico_v17_20261030, data/audits/estimacao_v17_20261030/v17 (o módulo marketdata/estimation: grade,
mesma_amostra e analises), data/audits/didatico_v17_20261030 (trava contra a v16.2, comparação de resultados, agrupamentos, níveis do FCO), data/audits/didatico_v15_4_20261028 (versão do
documento da observação) e as análises da v15.2 (poucas observações, revisões). Saída: BASE_ESTUDO_MESTRADO_v17.xlsx.
Data e contagens são calculadas: DELIVERY é o dia do manifesto da estimação, a última etapa que a planilha lê, e nenhuma contagem da v17 é literal.
Especificação principal (docs/pesquisa/ESPECIFICACAO_V17.md): amostra desde 2012, retorno de 3 meses winsorizado 1/99, variante base; nos modelos em painel o t agrupado por empresa e data
(Cameron, Gelbach e Miller) com p pela t de Student (G − 1); no Fama-MacBeth o t de Newey-West (1 defasagem) com p pela t (T − 1). O t por empresa fica como comparação.
Abas: Apresentação, Números-chave, Critérios, Dicionário, Base, Descritivas, Correlações, Cenários, Qualidade, Empresas, Resultados e Limitações.
Executar da raiz: python data/audits/didatico_v17_20261030/gerar_excel_estudo_v17.py
"""
'''

# (trecho da v16.2, trecho da v17, quantas vezes aparece)
REPLACEMENTS = [
    # constantes
    ('ROOT = Path.cwd()\nBASE = ROOT / "data/exports/mestrado_didatico_v16_2_20261030"\nEST = ROOT / "data/audits/estimacao_v16_2_20261030/v16_2"  # saída do módulo: grade, mesma_amostra e analises\n'
     'AUD = ROOT / "data/audits/didatico_v16_2_20261030"\n',
     'ROOT = Path.cwd()\nBASE = ROOT / "data/exports/mestrado_didatico_v17_20261030"\nEST = ROOT / "data/audits/estimacao_v17_20261030/v17"  # saída do módulo: grade, mesma_amostra e analises\n'
     'AUD = ROOT / "data/audits/didatico_v17_20261030"\n', 1),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v16_2.xlsx"\nDELIVERY = "30/10/2026"\n',
     'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v17.xlsx"\nVERSION, PREVIOUS = "v17", "v16.2"\n'
     '# o dia em que a estimação terminou, a última etapa que a planilha lê\n'
     'DELIVERY = pd.Timestamp((EST / "manifest.json").stat().st_mtime, unit="s", tz="UTC").tz_convert("America/Sao_Paulo").strftime("%d/%m/%Y")\n', 1),
    ('               ("BR_CVM_017450", RUMO)]\n',
     '               ("BR_CVM_017450", RUMO), ("BR_CVM_024929", "BR_CVM_017639"), ("BR_CVM_025640", "BR_CVM_018970"), ("BR_CVM_026441", "BR_CVM_023426"),\n'
     '               ("BR_CVM_026620", "BR_CVM_002577"), ("BR_CVM_024252", "BR_CVM_023140")]\n', 1),
    ('("ln_me", "ln(Valor de mercado)", "0.000"), ("bm_winsor", "Book-to-market wins.", "0.000"), ("mom_pct_winsor", "Momento 12-1 wins. (%)", "0.00"),\n',
     '("ln_me", "ln(Valor de mercado)", "0.000"), ("ln_bm_winsor", "ln(B/M) wins.", "0.000"), ("bm_winsor", "Book-to-market wins.", "0.000"),\n'
     '    ("bm_pl_total_winsor", "B/M com PL total wins.", "0.000"), ("mom_pct_winsor", "Momento 12-1 wins. (%)", "0.00"),\n', 1),
    (', ("escala_suspeita", "Escala suspeita", "@"),', ',', 1),
    ('    ("capitalizacao_quantidade_documental", "v15: quantidade documental fora do FF3", "@"),\n]\n',
     '    ("capitalizacao_quantidade_documental", "v15: quantidade documental fora do FF3", "@"),\n'
     '    # v17: marcas das correções (não excluem; cada uma tem o seu cenário)\n'
     '    ("cfo_ponte_substituida", "v17: FCO pela ponte", "@"), ("cfo_ponte_na", "v17: FCO NA", "@"), ("ttm_rotas_divergentes", "v17: TTM com rotas divergentes", "@"),\n'
     '    ("capitalizacao_v17_corrigida", "v17: valor de mercado corrigido", "@"), ("sucessao_v17", "v17: beta com meses da antecessora", "@"),\n]\n', 1),
    ('FLAGS = ["escala_suspeita", "preco_abaixo_1",', 'FLAGS = ["preco_abaixo_1",', 1),
    ('    "sem_datas_alem_do_painel": "Sem datas de formação cujo trimestre anterior não está no painel",\n', '', 1),
    ('    "sem_escala_suspeita": "Sem linhas com ativo mais de 200 vezes acima ou abaixo da mediana da companhia (marca de qualidade v11.4)",\n', '', 1),
    ('    "bm_com_pl_negativo": "B/M também com patrimônio <= 0, como na v12.2 (a principal da v12.3 deixa o B/M nulo; só o conjunto mercado muda)",\n',
     '    "bm_com_pl_negativo": "B/M também com patrimônio <= 0, como na v12.2 (a principal da v12.3 deixa o B/M nulo; só o conjunto mercado muda)",\n'
     '    "bm_pl_total": "B/M com o patrimônio líquido total no numerador, a regra até a v16.2 (só o conjunto mercado muda; colunas bm_pl_total e complete_mercado_anterior na base)",\n'
     '    "bm_nivel_dois_tamanhos": "Conjunto mercado com B/M em nível e os dois tamanhos (ln do ativo e ln do valor de mercado), a especificação até a v16.2",\n', 1),
    # dados lidos
    ('    raw2 = json.loads((AUD / "trava_v16_2.json").read_text("utf8"))\n    lock_cells = pd.read_csv(AUD / "celulas_alteradas_v16_2.csv") if (AUD / "celulas_alteradas_v16_2.csv").exists() else pd.DataFrame(columns=["causa"])\n',
     '    raw2 = json.loads((AUD / "trava_v17.json").read_text("utf8"))\n    lock_cells = pd.read_csv(AUD / "celulas_alteradas_v17.csv")\n'
     '    levels = pd.read_csv(AUD / "niveis_fco_v17.csv")\n', 1),
    ('    cmp16 = json.loads((AUD / "comparacao_resultados_v16_2_v16_1.json").read_text("utf8"))\n', '    cmp16 = json.loads((AUD / "comparacao_resultados_v17_v16_2.json").read_text("utf8"))\n', 1),
    ('    decomp = cmp16["completa_v16_2_contra_completa_v16_1"]\n    tclu = pd.read_csv(AUD / "t_agrupamentos_principais_v16_2.csv")\n',
     '    decomp = cmp16["completa_v17_contra_completa_v16_2"]\n    tclu = pd.read_csv(AUD / "t_agrupamentos_principais_v17.csv")\n', 1),
    ('    lock = {"linhas_v11_4": t2["linhas"]["v15_5"], "linhas_v12": t2["linhas"]["v16"], "companhias_v11_4": t2["companhias"]["v15_5"],\n'
     '            "companhias_v12": t2["companhias"]["v16"],',
     '    lock = {"linhas_v11_4": t2["linhas"]["v16_2"], "linhas_v12": t2["linhas"]["v17"], "companhias_v11_4": t2["companhias"]["v16_2"],\n'
     '            "companhias_v12": t2["companhias"]["v17"],', 1),
    ('    LOCK_CAUSES.update({"rumo": "Rumo Logística (BR_CVM_023450), nova na v16",\n', '    LOCK_CAUSES.update({"pit_v17": "Célula alterada no painel contábil v17 (comparador da rodada)",\n'
     '                        "valor_documentado": "FCO substituído pela ponte em base única (nível 1)", "valor_na": "Valor tornado NA por evidência (nível 2 do FCO, giro e correções da v16)",\n'
     '                        "formacao_capitalizacao": "Valor de mercado corrigido por documento (77 formações da curadoria)",\n'
     '                        "formacao_sucessao": "Sucessoras da v17: sinais e liquidez com a antecessora", "formacao_retorno": "Correções e suspensões de retorno da v17",\n'
     '                        "formacao_regra": "Regras da v17 na formação (fator de janela única, datas de evento estritas, fechamento do índice)",\n'
     '                        "formacao_contabil": "Demonstração alterada, lida na formação", "formacao_demonstracao": "A formação passou a usar outra demonstração da companhia",\n'
     '                        "formacao_retornos": "Tabela de retornos da formação (proveniência do arquivo de correções)", "linhagem_v17": "Linhagem contábil alterada",\n'
     '                        "escopo_b3": "Catálogo da regra B3", "marcas_v17": "Marcas por linha", "alertas_v17": "Alertas de comparabilidade novos",\n'
     '                        "pl_controladores": "B/M com o PL dos controladores no numerador", "crescimento_periodo": "Período do crescimento revisto (D10)",\n'
     '                        "limites_recalculados": "Cópias winsorizadas recalculadas pelos limites da base", "historico_recalculado": "Contagens por companhia recalculadas",\n'
     '                        "rumo": "Rumo Logística (BR_CVM_023450), nova na v16",\n', 1),
    ('                        "outras": "Companhia com demonstração alterada no painel v16.2 (entradas de equivalência estendidas aos fluxos e a nova da Raia 1T16)",\n'
     '                        "contabil_ou_correcao": "Demonstração alterada no painel v16.2 (mesma companhia e referência; entradas de equivalência da v16.2)",\n',
     '                        "com_causa": "Linha nova com célula aceita na trava da formação",\n', 1),
    # apresentação
    ('    # 1. Apresentação\n',
     '    fco_sub, fco_na, cap_rows, succ_rows, ttm_rows = (int(b[c].sum()) for c in ("cfo_ponte_substituida", "cfo_ponte_na", "capitalizacao_v17_corrigida", "sucessao_v17", "ttm_rotas_divergentes"))\n'
     '    level_n = levels.nivel.value_counts().to_dict()\n'
     '    pairs_n = len(config["maturity_predecessors"])\n'
     '    dates_main = b.loc[~b.formacao_2011, "formation_date"].nunique()\n'
     '    critical = student_critical(dates_main - 1)\n'
     '    low_2011 = b[b.formacao_2011].sort_values("equity_assets_pct").iloc[0]\n'
     '    amp = b[b.complete_ampliado]\n'
     '    corr_all = float(amp.equity_assets_pct_winsor.corr(amp.debt_assets_pct_winsor))\n'
     '    corr_2012 = float(amp[~amp.formacao_2011].equity_assets_pct_winsor.corr(amp[~amp.formacao_2011].debt_assets_pct_winsor))\n'
     '\n    # 1. Apresentação\n', 1),
    ('from openpyxl.utils import get_column_letter\n', 'from openpyxl.utils import get_column_letter\n\nfrom marketdata.estimation.core import student_p\n', 1),
    ('def main():\n    b = pd.read_parquet(BASE / "base_principal.parquet")\n',
     'def student_critical(df, p=0.05):\n    """Two-sided critical value of Student\'s t, by bisection on the p-value of the estimation module (the environment has no scipy)."""\n'
     '    low, high = 1.0, 10.0\n    for _ in range(60):\n        mid = (low + high) / 2\n        low, high = (mid, high) if student_p(mid, df) > p else (low, mid)\n    return (low + high) / 2\n\n\n'
     'def main():\n    b = pd.read_parquet(BASE / "base_principal.parquet")\n', 1),
    ('              f"Base didática v16.2 · {DELIVERY} · a v16 (Rumo Logística, correções do motor, comparativos zerados) com 19 entradas de "\n'
     '              "equivalência individual estendidas aos fluxos (12 na v16.1, 7 na v16.2) e uma nova (Raia 1T16); especificação principal da v15.5 (desde 2012, t agrupado por empresa e data) · amostra principal do estudo")\n',
     '              f"Base didática {VERSION} · {DELIVERY} · a {PREVIOUS} com as correções da revisão geral: painel contábil, valor de mercado, sucessões, retornos e FCO; B/M pelo PL dos controladores, "\n'
     '              "ln(B/M) e um só tamanho no conjunto mercado; desde 2012, t agrupado por empresa e data · amostra principal do estudo")\n', 1),
    ('        ("Linhas na v16.1 → v16.2", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),\n', '        (f"Linhas na {PREVIOUS} → {VERSION}", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),\n', 1),
    ('marcas por linha (v11.4 a v16.2), cenários com linhas adicionais e trava contra a v16.1"', 'marcas por linha (v11.4 a v17), cenários com linhas adicionais e trava contra a v16.2"', 1),
    ('"sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V16_2.md. Estimação: "', '"sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V17.md. Estimação: "', 1),
    ('"data/audits/estimacao_v16_2_20261030/v16_2 (grade, mesma_amostra e analises; python -m marketdata estimate examples/estimate_v16_2.json). "', '"data/audits/estimacao_v17_20261030/v17 (grade, mesma_amostra e analises; python -m marketdata estimate examples/estimate_v17.json). "', 1),
    ('"Trava e análises: data/audits/didatico_v16_2_20261030 (trava_v16_2.json, celulas_alteradas_v16_2.csv, comparacao_resultados_v16_2_v16_1.json, "\n'
     '                    "t_agrupamentos_principais_v16_2.csv), data/audits/didatico_v15_4_20261028',
     '"Trava e análises: data/audits/didatico_v17_20261030 (trava_v17.json, celulas_alteradas_v17.csv, comparacao_resultados_v17_v16_2.json, "\n'
     '                    "t_agrupamentos_principais_v17.csv), data/audits/didatico_v15_4_20261028', 1),
    ('"data/audits/v16_2_20261030 (comparacao_v16_2_v16_1.json: toda célula alterada tem causa; a v16.1 em data/audits/v16_1_20261029 e a v16 "\n'
     '                    "em data/audits/v16_20261028); formação: data/audits/formacao_v16_2_20261030 (trava_formacao_v16_2.json). Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v16_2_20261030/gerar_excel_estudo_v16_2.py."',
     '"data/audits/v17_20261030 (comparacao_v17_v16_2.json: toda célula alterada tem causa; a v16.2 em data/audits/v16_2_20261030); capitalização: "\n'
     '                    "data/research/ff3_capitalizacao_v17_20261030; curadoria: data/audits/v17_20261030/curadoria; formação: data/audits/formacao_v17_20261030 (trava_formacao_v17.json). "\n'
     '                    "O FCO antes da ponte está em data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030. Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v17_20261030/gerar_excel_estudo_v17.py."', 1),
    ('"data/exports/mestrado_didatico_v16_2_20261030: base_principal.parquet/.csv', '"data/exports/mestrado_didatico_v17_20261030: base_principal.parquet/.csv', 1),
    # números-chave
    ('    r = section(ws, r, "Mudança em relação à v16.1 (trava)")\n    chg = pd.DataFrame([("Linhas na v16.1", lock["linhas_v11_4"]), ("Linhas que entram", sum(lock_new.values())),\n',
     '    r = section(ws, r, f"Mudança em relação à {PREVIOUS} (trava)")\n    chg = pd.DataFrame([(f"Linhas na {PREVIOUS}", lock["linhas_v11_4"]), ("Linhas que entram", sum(lock_new.values())),\n', 1),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v16.2", lock["linhas_v12"]),\n                        ("Companhias na v16.1", lock["companhias_v11_4"]), ("Companhias na v16.2", lock["companhias_v12"]),\n',
     '                        ("Linhas que saem", len(lock_out)), (f"Linhas na {VERSION}", lock["linhas_v12"]),\n                        (f"Companhias na {PREVIOUS}", lock["companhias_v11_4"]), (f"Companhias na {VERSION}", lock["companhias_v12"]),\n', 1),
    # critérios
    ('"da formação, nas sucessoras " + ", ".join(', '"da formação, nas sucessoras, e a v17 acrescenta 5 pares com relação de troca em documento, nos sinais e na liquidez: " + ", ".join(', 1),
    ('"no Gretl, smpl ano_2011 == 0 --restrict). 2011 tem só "', '"abrir_no_gretl.inp termina com ela ativa). 2011 tem só "', 1),
    ('f"{br(int(b.formacao_2011.sum()))} linhas e nenhuma em 31/12/2011; o Fama-MacBeth já não usa essas "\n'
     '                                      "datas, e uma linha de 2011 (Pró Metalurgia, PL/ativo de −12.423%) sozinha leva a correlação entre PL/ativo e dívida/ativo do "\n'
     '                                      "ampliado de −0,59 para −0,94. A base completa fica preservada, como robustez."',
     'f"{br(int(b.formacao_2011.sum()))} linhas e nenhuma em 31/12/2011; o Fama-MacBeth já não usa essas "\n'
     '                                      f"datas, e uma linha de 2011 ({low_2011[\'name\']}, PL/ativo de {br(float(low_2011.equity_assets_pct))}%) sozinha leva a correlação entre PL/ativo e dívida/ativo do "\n'
     '                                      f"ampliado de {br(corr_2012, 2)} para {br(corr_all, 2)}. A base completa fica preservada, como robustez."', 1),
    ('"valor-p é o da t de Student com G − 1 graus de liberdade (cerca de 57 datas: valor crítico "\n                                                 "2,00). O t por empresa',
     'f"valor-p é o da t de Student com G − 1 graus de liberdade ({dates_main} datas: valor crítico "\n                                                 f"{br(critical, 2)}). O t por empresa', 1),
    ('        ("Regressoras de mercado (v12)", "ln do valor de mercado, book-to-market, momento 12-1 e beta CAPM, todos conhecidos na formação; formam com o ampliado o "\n'
     '                                         "conjunto mercado (complete_mercado)."),\n',
     '        ("Conjunto mercado (v17)", "As regressoras do ampliado sem ln do ativo, mais ln do valor de mercado, ln(B/M), momento 12-1 e beta CAPM, todos conhecidos na formação "\n'
     '                                   "(complete_mercado). O B/M usa o PL dos controladores (2.03 − 2.03.09; 2.03 do individual em escopo individual), porque o valor de mercado só cobre a "\n'
     '                                   "controladora, e fica nulo com esse PL menor ou igual a zero. A especificação anterior (B/M em nível, PL total, dois tamanhos) é robustez: "\n'
     '                                   "complete_mercado_anterior e bm_pl_total. A troca é posterior aos resultados, e assim está declarada em docs/pesquisa/ESPECIFICACAO_V17.md."),\n', 1),
    ('        ("Maturação (v14)", "Sem regra na principal',
     '        ("Valor de mercado (v17)", f"Curadoria por documento entregue até a formação: {br(cap_rows)} linhas corrigidas na capitalização v17 (classe PN fora da soma, quantidade reconstruída, FRE "\n'
     '                                   f"defasado, campo do formulário, marca capitalizacao_v17_corrigida). As outras {br(len(b) - cap_rows)} linhas não foram conferidas uma a uma: o portão compara com a "\n'
     '                                   "série de capitalização (capitalizacao_referencia) e procura excursões de quantidade."),\n'
     '        ("Maturação (v14)", "Sem regra na principal', 1),
    ('        ("Correções de valor (v16)","Valores tornados nulos',
     '        ("Painel contábil (v17)", "Rodada contábil refeita com o detector de comparativos zerados, a política de escopo e o catálogo de controles v8, as correções de escala de Springer e IGB e a "\n'
     '                                  "conta 2.03.09. Toda célula diferente da v16.2 tem causa (data/audits/v17_20261030/comparacao_v17_v16_2.json)."),\n'
     '        ("FCO e ponte (v17)", f"O TTM do FCO soma trimestres de bases diferentes depois de uma reclassificação do DFC. Três níveis (decisão do pesquisador de 30/10/2026): {br(int(level_n.get(1, 0)))} demonstrações "\n'
     '                              f"com o FCO trocado pela ponte em base única, que confere com o reapresentado com erro de até 1,5 pp do ativo ({br(fco_sub)} linhas na base; marca cfo_ponte_substituida); "\n'
     '                              f"{br(int(level_n.get(2, 0)))} com FCO NA, sem valor conhecido na data que confira ({br(fco_na)} linhas; marca cfo_ponte_na); {br(int(level_n.get(3, 0)))} como estavam. "\n'
     '                              "A base com os valores antigos é data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030."),\n'
     '        ("Correções de valor (v16)","Valores tornados nulos', 1),
    # descritivas e cenários
    ('"ln_me": "ln(Valor de mercado)", "bm_winsor": "Book-to-market wins.", "mom_pct_winsor": "Momento 12-1 wins. (%)",\n',
     '"ln_me": "ln(Valor de mercado)", "ln_bm_winsor": "ln(B/M) wins.", "bm_winsor": "Book-to-market wins.", "bm_pl_total_winsor": "B/M com PL total wins.", "mom_pct_winsor": "Momento 12-1 wins. (%)",\n', 1),
    ('    vv = vif.assign(set=vif.set.map(dict(SETS)), variable=', '    vv = vif.assign(set=vif.set.map(dict(SETS)).fillna(vif.set), variable=', 1),
    ('({dict(SETS)[c]}, {br(x, 2)})"', '({dict(SETS).get(c, c)}, {br(x, 2)})"', 1),
    ('f"{br(float(vp[\'desde_2012\', \'ampliado\']), 2)}: uma linha de 2011 (Pró Metalurgia, PL/ativo de −12.423%) faz a colinearidade entre PL/ativo "\n'
     '             f"e dívida/ativo; no mercado ele fica em {br(float(vp[\'desde_2012\', \'mercado\']), 2)}, pela correlação entre ln do ativo e ln do valor de "\n'
     '             "mercado (vif_por_periodo.csv da estimação).")',
     'f"{br(float(vp[\'desde_2012\', \'ampliado\']), 2)}: uma linha de 2011 ({low_2011[\'name\']}, PL/ativo de {br(float(low_2011.equity_assets_pct))}%) faz a colinearidade entre PL/ativo "\n'
     '             f"e dívida/ativo; no mercado, sem ln do ativo, ele fica em {br(float(vp[\'desde_2012\', \'mercado\']), 2)} (vif_por_periodo.csv da estimação).")', 1),
    ('r = title(ws, "Cenários de sensibilidade", "Cada cenário refaz a preparação inteira (filtros e maturação) com uma regra alterada")', 'r = title(ws, "Cenários de sensibilidade", "Cada cenário refaz a preparação inteira com uma regra alterada")', 1),
    ('"Os filtros diretos do Gretl (smpl ... --restrict) só retiram linhas marcadas e não refazem a maturação; para reproduzir um cenário use estes números "\n'
     '                "(sensibilidade.csv). O mínimo de 20 é contado na amostra principal ou dentro da comum. Cenários marcados (v12) são novos nesta versão; "\n'
     '                "sem_escala é a correção de escala documental da v12, sem_escala_suspeita é a marca de qualidade da v11.4."',
     '"Os filtros diretos do Gretl (smpl ... --restrict) só retiram linhas marcadas; para reproduzir um cenário use estes números (sensibilidade.csv). O mínimo de 20 é contado na "\n'
     '                "amostra principal ou dentro da comum. sem_escala é a correção de escala documental da v12. Os valores antigos do FCO estão na base paralela, não aqui: sem_cfo_ponte só "\n'
     '                "conta as linhas sem a marca. O cenário gpa_20201231_asai3_mar21 troca só o retorno de uma linha (+39,27% no lugar de +42,52%), sem mudar a amostra."', 1),
    ('    undescribed = sorted(set(sens.scenario) - set(SCENARIOS))\n',
     '    for r in config["extra_row_scenarios"].get("replaced_rows", []):\n        SCENARIOS.setdefault(r["label"], r["note"])\n    undescribed = sorted(set(sens.scenario) - set(SCENARIOS))\n', 1),
    ('added = extra.groupby("scenario", sort=False)', 'added = extra[extra.replaces_main_row.isna()].groupby("scenario", sort=False)', 1),
    # qualidade
    ('· marcas por linha, sem exclusão da amostra principal · trava contra a v16.1")', f'· marcas por linha, sem exclusão da amostra principal · trava contra a v16.2")', 1),
    ('    r = section(ws, r, "Cenários com linhas adicionais")\n',
     '    r = section(ws, r, "Marcas da v17")\n'
     '    v17m = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()), s, scen_n(s)) for f, s in\n'
     '                         [("cfo_ponte_substituida", "sem_cfo_ponte"), ("cfo_ponte_na", "sem_cfo_ponte_na"), ("ttm_rotas_divergentes", "sem_ttm_rotas_divergentes"),\n'
     '                          ("capitalizacao_v17_corrigida", "sem_capitalizacao_v17_corrigida"), ("sucessao_v17", "sem_sucessao_v17")]],\n'
     '                        columns=["Marca", "Coluna", "Linhas na base", "Empresas na base", "Cenário", "Observações no cenário"])\n'
     '    r = write_table(ws, v17m, r, formats={c: "#,##0" for c in ["Linhas na base", "Empresas na base", "Observações no cenário"]}, set_widths=False)\n'
     '    r = section(ws, r, "Cenários com linhas adicionais")\n', 1),
    ('    r = section(ws, r, "Trava contra a v16.1 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v16.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v16.2: {br(lock[\'linhas_v12\'])} linhas de "\n'
     '                    f"{br(lock[\'companhias_v12\'])} companhias. Entram {br(sum(lock_new.values()))} linhas e saem {br(len(lock_out))}, todas de companhias "\n'
     '                    f"com demonstração alterada no painel v16.2; células sem causa nas linhas comuns: {lock[\'celulas_alteradas_por_causa\'][\'outra\']} "\n'
     '                    "(trava_v16_2.json, celulas_alteradas_v16_2.csv).", ncols=6, height=32)\n'
     '    r = para(ws, r, "A v16.2 refaz a rodada contábil inteira com a política de escopo v16.2 (painel comparado célula a célula com o v16.1), a formação "\n'
     '                    "e a base. A trava confere que cada célula diferente da v16.1 tem uma causa: demonstração alterada da mesma companhia e referência "\n'
     '                    "(mudança no painel, na trilha ou na regra B3), limites de winsorização das datas com mudança, histórico das companhias afetadas ou "\n'
     '                    "renumeração dos identificadores. Sinais de mercado não podem mudar.", ncols=6, height=44)\n',
     '    r = section(ws, r, f"Trava contra a {PREVIOUS} (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"{PREVIOUS}: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; {VERSION}: {br(lock[\'linhas_v12\'])} linhas de "\n'
     '                    f"{br(lock[\'companhias_v12\'])} companhias. Entram {br(sum(lock_new.values()))} linhas e saem {br(len(lock_out))}, todas com causa na trava da formação; "\n'
     '                    f"células sem causa nas linhas comuns: {lock[\'celulas_alteradas_por_causa\'][\'outra\']} (trava_v17.json, celulas_alteradas_v17.csv).", ncols=6, height=32)\n'
     '    r = para(ws, r, f"A {VERSION} refaz painel, formação e base. A trava-mestra (marketdata/validation/delivery_lock.py) confere célula a célula, com causa lida fora da base e limite de "\n'
     '                    "magnitude, e recalcula as cópias winsorizadas e as contagens por companhia em vez de aceitá-las por causa.", ncols=6, height=44)\n', 1),
    # resultados
    ('"O conjunto mercado é o ampliado mais ln do valor de mercado, book-to-market, momento 12-1 e beta CAPM."', '"O conjunto mercado é o ampliado sem ln do ativo, mais ln do valor de mercado, ln(B/M), momento 12-1 e beta CAPM."', 1),
    ('(ins.variavel.isin(["ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]))', '(ins.variavel.isin(["ln_me", "ln_bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]))', 1),
    ('    r = section(ws, r, "Tabela principal (v16.2): desde 2012, retorno de 3 meses, winsorização 1/99, variante base")\n', '    r = section(ws, r, f"Tabela principal ({VERSION}): desde 2012, retorno de 3 meses, winsorização 1/99, variante base")\n', 1),
    ('    reading.append(f"Efeito da v16.2 (7 entradas estendidas aos fluxos e a nova da Raia 1T16): a amostra completa da v16.2 contra a da v16.1, nos "\n'
     '                   f"{br(decomp[\'especificacoes\'])} coeficientes da grade, muda o coeficiente em no máximo {br(gap_main[\'coef\'], 4)} e o t duplo em "\n'
     '                   f"no máximo {br(gap_main[\'t_duplo\'], 2)} (comparacao_resultados_v16_2_v16_1.json).")\n',
     '    reading.append(f"Efeito dos dados da {VERSION}: a amostra completa contra a da {PREVIOUS}, nos {br(decomp[\'especificacoes\'])} coeficientes dos conjuntos básico e ampliado, muda o coeficiente "\n'
     '                   f"em no máximo {br(gap_main[\'coef\'], 4)} e o t duplo em no máximo {br(gap_main[\'t_duplo\'], 2)} (comparacao_resultados_v17_v16_2.json). O conjunto mercado tem outra "\n'
     '                   "especificação: a decomposição fica na estimação da especificação anterior sobre a base v17.")\n'
     '    if "p_holm" in principal:\n'
     '        fam = principal[principal.p_holm.notna()]\n'
     '        reading.append(f"Família declarada antes de estimar ({len(fam)} testes, docs/pesquisa/ESPECIFICACAO_V17.md): {int((fam.p_holm < 0.05).sum())} significativos a 5% por Holm e "\n'
     '                       f"{int((fam.p_bh < 0.05).sum())} por Benjamini-Hochberg.")\n', 1),
    # limitações
    ('" linhas na base. Cada uma tem o seu cenário sem_*."', '" linhas na base. Cada uma tem o seu cenário sem_*, menos Mills, cujo cenário saiu na v17 (a coluna fica)."', 1),
    ('"(antecessora da Rumo S.A. de 2015 a 2017) entra na v16 como emissora própria, e a maturação continua só com os três pares "\n                          "antigos (a Rumo S.A. já é madura pelo histórico da ALLL3). A continuidade econômica no retorno continua só como "\n',
     '"(antecessora da Rumo S.A. de 2015 a 2017) entra na v16 como emissora própria, e desde a v17 a contagem da maturação alinha os "\n                          f"{pairs_n} pares de sucessão. A continuidade econômica no retorno continua só como "\n', 1),
    ('"documento) ficam NA. Continuam fora da base Raia Drogasil 2012-06 a 2012-12 e Mater Dei 2022-06."),\n',
     '"documento) ficam NA. A v17 troca a regra por um detector mecânico com critério único, e Raia 2012 e Mater Dei voltam com alerta de comparabilidade (Mater Dei 2021-12 fica NA)."),\n', 1),
    ('"Descritivos, sem ajuste para múltiplos testes nem custos de transação; não constituem estratégia de investimento."', '"Descritivos, sem custos de transação; a família declarada tem Holm e Benjamini-Hochberg (docs/pesquisa/ESPECIFICACAO_V17.md). Não constituem estratégia de investimento."', 1),
    ('f"{br(int((pd.to_datetime(b.formation_date).dt.year == 2012).sum()))}. Período principal proposto: desde "\n                              "2012 (cenário sem_formacoes_2011, amostra desde_2012), com a base completa preservada."',
     'f"{br(int((pd.to_datetime(b.formation_date).dt.year == 2012).sum()))}. Período principal: desde "\n                              "2012 (cenário sem_formacoes_2011, amostra desde_2012), com a base completa preservada."', 1),
    ('"acrescenta calendario_gretl.csv antes de setobs, e o painel fica com 61 períodos; defasagens e "\n                                        "diferenças respeitam a distância civil e as posições vazias ficam NA, nunca zero. Conferido no "\n                                        "Gretl (gretl_v15_2.json a gretl_v16_2.json)."',
     'f"acrescenta calendario_gretl.csv antes de setobs, e o painel fica com {dates_n} períodos; defasagens e "\n                                        "diferenças respeitam a distância civil e as posições vazias ficam NA, nunca zero. Conferido no "\n                                        "Gretl (gretl_v17.json). O script termina com a amostra principal ativa."', 1),
    ('"fim do NEFIN (LEIA_ME da base v16.2)."', '"fim do NEFIN (LEIA_ME da base v17)."', 1),
    ('"Tabelas de robustez em data/audits/estimacao_v16_2_20261030/v16_2/grade:', '"Tabelas de robustez em data/audits/estimacao_v17_20261030/v17/grade:', 1),
    ('        ("Universo", "Amplo para não financeiras negociadas,',
     '        ("Ponte do FCO (v17)", f"O valor substituído só usa documentos conhecidos na formação, mas a escolha das {br(int(level_n.get(1, 0)))} demonstrações usou o reapresentado, informação posterior: é validação "\n'
     '                               "curada, não regra mecânica, e assim deve ser declarada no texto. As 20 divergências que são falso positivo ficam como estão, sem marca, e as 3 da AGRO3 sem explicação."),\n'
     '        ("Soma aceita com rotas divergentes (v17)", f"A soma aceita fica no TTM mesmo com rotas divergentes (B5 encerrada, decisão do pesquisador). {br(ttm_rows)} linhas têm a marca ttm_rotas_divergentes, "\n'
     '                                                    "contada por demonstração sobre as variáveis TTM da revisão; parte das células é de ebit_ttm e do lucro dos controladores, que não entram em regressora."),\n'
     '        ("Capitalização não examinada (v17)", "A curadoria de quantidade de ações não leu todas as linhas: 194 da triagem acima de 2× e as excursões listadas em curadoria/capitalizacao/LEIA_ME.md seguem sem conferência "\n'
     '                                              "documental. O gerador do FF3 fica fora deste repositório: os três defeitos de lógica achados foram corrigidos por entradas, não no leitor."),\n'
     '        ("Sucessões (v17)", f"5 pares ligados pelos sinais e pela liquidez ({br(succ_rows)} linhas com a marca sucessao_v17). Das classes da antecessora, entra a de maior liquidez no fim (TIET11, CESP6); "\n'
     '                            "o momento só volta na TIMS3: os demais precisariam de ponte de preço pela relação de troca, código que não existe."),\n'
     '        ("Janelas e rótulos (v17)", "Janelas do E10 suspensas por coerência (KLBN4, ENEV3, PRIO3) e GPA 31/12/2020 mantido em +42,52%; a alternativa de +39,27% (ASAI3 de 01/03/2021) é o cenário gpa_20201231_asai3_mar21. "\n'
     '                                    "Os rótulos de janela continuam os da v12.1 (curadoria/retornos/rotulos_reaplicar.csv)."),\n'
     '        ("Universo", "Amplo para não financeiras negociadas,', 1),
]


def main():
    text = SOURCE.read_text("utf8")
    head, sep, tail = text.partition("import json\n")
    if not sep or not head.startswith('"""Planilha didática da base v16.2'):
        raise SystemExit("gerador da v16.2 inesperado")
    out = DOCSTRING + sep + tail
    for old, new, count in REPLACEMENTS:
        found = out.count(old)
        if found != count:
            raise SystemExit(f"{found} ocorrências, esperadas {count}: {old[:90]!r}")
        out = out.replace(old, new)
    stale = [s for s in ('trava_v16_2.json', 'celulas_alteradas_v16_2', 'estimate_v16_2', 'mestrado_didatico_v16_2_20261030', 'estimacao_v16_2', 'DELIVERY = "') if s in out]
    if stale:
        raise SystemExit(f"resta texto da v16.2: {stale}")
    TARGET.write_text(out, encoding="utf8")
    print(f"{len(REPLACEMENTS)} substituições conferidas; {TARGET.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
