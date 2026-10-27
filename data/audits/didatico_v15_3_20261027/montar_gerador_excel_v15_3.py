"""Gera gerar_excel_estudo_v15_3.py a partir do gerador da v15.2 (data/audits/didatico_v15_2_20261026/gerar_excel_estudo_v15_2.py), por
substituições conferidas: cada trecho tem de aparecer o número de vezes esperado, e ao fim nenhum caminho de entrega da v15.2 pode sobrar.
O desenho e as abas são os da v15.2. Mudam: os insumos (base, estimação e trava v15.3, contra a v15.2; as análises de poucas observações
e de revisões continuam as da v15.2, que a v15.3 não muda); o texto da trava e das células alteradas por causa; a regra do valor de
mercado nas abas Critérios e Limitações; e, na aba Resultados, a tabela do t agrupado por empresa, por data e pelos dois (v15.3).
Executar da raiz: python data/audits/didatico_v15_3_20261027/montar_gerador_excel_v15_3.py
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v15_2_20261026/gerar_excel_estudo_v15_2.py"
DST = ROOT / "data/audits/didatico_v15_3_20261027/gerar_excel_estudo_v15_3.py"

FIXES = [  # applied first, before the v15.2 -> v15.3 paths
    ("Tabelas de robustez em data/audits/estimacao_v15_2_20261026/v15_2:", "Tabelas de robustez em data/audits/estimacao_v15_3_20261027/v15_3:", 1),
    ("data/audits/didatico_v15_2_20261026 (trava_v15_2.json, companhias_poucas_observacoes_v15_2.csv, revisoes_conhecidas_por_linha_v15_2.csv). Painel contábil: ",
     "data/audits/didatico_v15_3_20261027 (trava_v15_3.json, comparacao_resultados_v15_3_v15_2.json, t_agrupamentos_principais_v15_3.csv) e "
     "data/audits/didatico_v15_2_20261026 (companhias_poucas_observacoes_v15_2.csv, revisoes_conhecidas_por_linha_v15_2.csv). Painel contábil: ", 1),
    ("formação: data/audits/formacao_v15_1_20261026. Esta planilha é gerada por ",
     "formação: data/audits/formacao_v15_3_20261027 (a v15.1 com o valor de mercado da capitalização v15.3). Esta planilha é gerada por ", 1),
    ("Gerado por data/audits/didatico_v15_1_20261026/montar_gerador_excel_v15_1.py a partir do gerador da v15.1 (este, do da v15); não editar à mão.",
     "Gerado por data/audits/didatico_v15_3_20261027/montar_gerador_excel_v15_3.py a partir do gerador da v15.2 (este, do da v15.1); não editar à mão.", 1),
]
PATHS = [  # (old, new, expected count; None = at least one)
    ("mestrado_didatico_v15_2_20261026", "mestrado_didatico_v15_3_20261027", None),
    ("estimacao_v15_2_20261026", "estimacao_v15_3_20261027", None),
    ('AUD = ROOT / "data/audits/didatico_v15_2_20261026"',
     'AUD = ROOT / "data/audits/didatico_v15_3_20261027"\n'
     'AUD2 = ROOT / "data/audits/didatico_v15_2_20261026"  # análises da v15.2 que a v15.3 não muda (poucas observações, revisões)', 1),
    ("BASE_ESTUDO_MESTRADO_v15_2.xlsx", "BASE_ESTUDO_MESTRADO_v15_3.xlsx", None),
    ('EST / "v15_2/', 'EST / "v15_3/', 2),
    ('EST / "v15_2_mesma_amostra/', 'EST / "v15_3_mesma_amostra/', 1),
    ("(v15_2 e v15_2_mesma_amostra)", "(v15_3 e v15_3_mesma_amostra)", 1),
    ("data/audits/didatico_v15_2_20261026/gerar_excel_estudo_v15_2.py.", "data/audits/didatico_v15_3_20261027/gerar_excel_estudo_v15_3.py.", 1),
    ("LEIA_ME_BASE_DIDATICA_V15_2.md", "LEIA_ME_BASE_DIDATICA_V15_3.md", 1),
    ("(LEIA_ME da base v15.2)", "(LEIA_ME da base v15.3)", 1),
    ("Gretl (gretl_v15_2.json).", "Gretl (gretl_v15_2.json e gretl_v15_3.json).", 1),
    ("oos_v15_2", "oos_v15_3", None),
]
LOCK_OLD = '''    raw2 = json.loads((AUD / "trava_v15_2.json").read_text("utf8"))
    few = json.loads((AUD / "companhias_poucas_observacoes_v15_2.json").read_text("utf8"))
    known = json.loads((AUD / "revisoes_conhecidas_v15_2.json").read_text("utf8"))
    oos_v15_3 = json.loads((AUD / "comparacao_resultados_v15_2_v15_1.json").read_text("utf8"))["resumo_fora_da_amostra_v15_2"]
'''
LOCK_NEW = '''    raw2 = json.loads((AUD / "trava_v15_3.json").read_text("utf8"))
    few = json.loads((AUD2 / "companhias_poucas_observacoes_v15_2.json").read_text("utf8"))
    known = json.loads((AUD2 / "revisoes_conhecidas_v15_2.json").read_text("utf8"))
    cmp153 = json.loads((AUD / "comparacao_resultados_v15_3_v15_2.json").read_text("utf8"))
    oos_v15_3, clu = cmp153["resumo_fora_da_amostra_v15_3"], cmp153["agrupamento_v15_3"]
    tclu = pd.read_csv(AUD / "t_agrupamentos_principais_v15_3.csv")
'''
ADAPTER_OLD = '''    # v15.2: a trava v15.1 -> v15.2 confere igualdade (mesmas chaves, nenhuma célula diferente); só entram as duas marcas novas
    t2 = raw2["base_principal.parquet"]
    lock = {"linhas_v11_4": t2["linhas"]["v15_1"], "linhas_v12": t2["linhas"]["v15_2"], "companhias_v11_4": t2["companhias"]["v15_1"],
            "companhias_v12": t2["companhias"]["v15_2"], "linhas_novas": {}, "linhas_que_saem": [],
            "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": [], "celulas_alteradas_por_causa": {"outra": sum(t2["celulas_diferentes"].values())}}
'''
ADAPTER_NEW = '''    # v15.3: a trava v15.2 -> v15.3 confere que só muda o que a correção de escala do valor de mercado explica (mesmas chaves)
    t2 = raw2["base_principal.parquet"]
    winsor = {"bm_winsor", "bm_winsor_w25"}
    lock = {"linhas_v11_4": t2["linhas"]["v15_2"], "linhas_v12": t2["linhas"]["v15_3"], "companhias_v11_4": t2["companhias"]["v15_2"],
            "companhias_v12": t2["companhias"]["v15_3"], "linhas_novas": {}, "linhas_que_saem": [],
            "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": sorted(t2["fora_do_permitido"]),
            "celulas_alteradas_por_causa": {"escala_valor_mercado": sum(v for k, v in t2["celulas_diferentes"].items() if k not in winsor),
                                            "limites_bm_por_data": sum(v for k, v in t2["celulas_diferentes"].items() if k in winsor), "outra": 0}}
    LOCK_CAUSES.update({"escala_valor_mercado": "Escala do valor de mercado corrigida (capitalização v15.3): market_value, ln_me, bm e capitalizacao_corrigida das 8 linhas",
                        "limites_bm_por_data": "bm_winsor e bm_winsor_w25 nas datas com linha da formação alterada (limites por data)",
                        "outra": "Outra (sem causa classificada)"})
'''
EDITS = [  # (old, new, expected count), after the paths
    ('"""Planilha didática da base v15.2 para o leitor do estudo', '"""Planilha didática da base v15.3 para o leitor do estudo', 1),
    ('DELIVERY = "26/10/2026"', 'DELIVERY = "27/10/2026"', 1),
    ('f"Base didática v15.2 · {DELIVERY} · a v15.1 (mesmas linhas e valores) com o calendário civil no Gretl, a convenção das revisões "\n'
     '              "contábeis documentada e o período desde 2012 proposto como principal · amostra principal do estudo")',
     'f"Base didática v15.3 · {DELIVERY} · a v15.2 (mesmas linhas) com a escala do valor de mercado corrigida em 8 linhas e o t "\n'
     '              "agrupado por empresa, por data e pelos dois nos resultados · amostra principal do estudo")', 1),
    ('("Linhas na v15.1 → v15.2",', '("Linhas na v15.2 → v15.3",', 1),
    ("cenários com linhas adicionais e trava contra a v15.1", "cenários com linhas adicionais e trava contra a v15.2", 1),
    ('"Coeficientes dentro da amostra (básico, ampliado e mercado; quatro dependentes), desempenho fora da amostra e comparações nas mesmas observações"',
     '"Coeficientes dentro da amostra (básico, ampliado e mercado; quatro dependentes; t agrupado por empresa, por data e pelos dois), desempenho '
     'fora da amostra e comparações nas mesmas observações"', 1),
    ('"Mudança em relação à v15.1 (trava)"', '"Mudança em relação à v15.2 (trava)"', 1),
    ('("Linhas na v15.1", lock["linhas_v11_4"])', '("Linhas na v15.2", lock["linhas_v11_4"])', 1),
    ('("Linhas na v15.2", lock["linhas_v12"])', '("Linhas na v15.3", lock["linhas_v12"])', 1),
    ('("Companhias na v15.1", lock["companhias_v11_4"]), ("Companhias na v15.2", lock["companhias_v12"])',
     '("Companhias na v15.2", lock["companhias_v11_4"]), ("Companhias na v15.3", lock["companhias_v12"])', 1),
    ("marcas por linha, sem exclusão da amostra principal · trava contra a v15.1", "marcas por linha, sem exclusão da amostra principal · trava contra a v15.2", 1),
    ('"Trava contra a v15.1 (chave empresa × data de formação)"', '"Trava contra a v15.2 (chave empresa × data de formação)"', 1),
    ('f"v15.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.2: {br(lock[\'linhas_v12\'])} linhas de "',
     'f"v15.2: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.3: {br(lock[\'linhas_v12\'])} linhas de "', 1),
    ("primeira exclusão na entrega em que não está; células diferentes nas linhas comuns: {lock['celulas_alteradas_por_causa']['outra']} (trava_v15_2.json).",
     "primeira exclusão na entrega em que não está; células diferentes sem causa nas linhas comuns: {lock['celulas_alteradas_por_causa']['outra']} (trava_v15_3.json).", 1),
    ('"A v15.2 usa o painel e a formação da v15.1, com as mesmas regras: nenhuma linha, valor ou limite de winsorização muda. A trava "\n'
     '                    "confere a igualdade e falha com qualquer diferença. Entram duas marcas (formacao_2011, revisao_conhecida_nao_usada), "\n'
     '                    "o cenário sem_revisao_conhecida_nao_usada e o dicionário harmonizado."',
     '"A v15.3 usa o painel e as regras da v15.2; a formação é a v15.1 com o valor de mercado lido da capitalização v15.3, que corrige "\n'
     '                    "a quantidade de ações de 11 companhias lida em unidades quando o documento estava em milhares (ou 100 vezes fora). "\n'
     '                    "Na base mudam o valor de mercado, o ln_me, o bm e a marca capitalizacao_corrigida de 8 linhas (fora do conjunto mercado) e, "\n'
     '                    "pelos limites de winsorização por data, o bm_winsor das datas com linha da formação alterada. A trava confere cada "\n'
     '                    "mudança pelo fator exato e falha com qualquer outra diferença."', 1),
    ('        ("Regressoras de mercado (v12)", "ln do valor de mercado, book-to-market, momento 12-1 e beta CAPM, todos conhecidos na formação; formam com o ampliado o "\n'
     '                                         "conjunto mercado (complete_mercado)."),\n',
     '        ("Regressoras de mercado (v12)", "ln do valor de mercado, book-to-market, momento 12-1 e beta CAPM, todos conhecidos na formação; formam com o ampliado o "\n'
     '                                         "conjunto mercado (complete_mercado)."),\n'
     '        ("Valor de mercado (v15.3)", "Ações em circulação do documento da CVM disponível na data vezes o preço. Quando a quantidade vem 1000 vezes "\n'
     '                                     "(ou 100 vezes) fora, com o preço contínuo e sem evento de capital, ela é corrigida pela potência de 10 "\n'
     '                                     f"(capitalização v15.3; marca capitalizacao_corrigida, {br(int(b.capitalizacao_corrigida.sum()))} linhas com as da v12.3). "\n'
     '                                     "O portão de qualidade alerta formações vizinhas cujo valor muda cerca de 100 ou 1000 vezes além do retorno."),\n', 1),
    ('        ("Cobertura de 2011", f"Só {br(int((pd.to_datetime(b.formation_date).dt.year == 2011).sum()))} formações de 2011 na principal (a "\n',
     '        ("Escala do valor de mercado (v15.3)", "O FF3 não tem como saber a escala de um ITR ou DFP anterior ao primeiro FRE da companhia "\n'
     '                                               "e o lia em unidades: 11 companhias com a quantidade 1000 vezes abaixo (uma 100 vezes acima), "\n'
     '                                               "corrigidas na capitalização v15.3 (data/research/ff3_capitalizacao_v15_3_20261027). Outras "\n'
     '                                               "divergências contra a série de valor de mercado da B3 sem quebra exata ficam listadas no manifesto "\n'
     '                                               "dela, sem correção, à espera de verificação documental."),\n'
     '        ("Erros-padrão (v15.3)", f"O t de antes agrupa por empresa. Os retornos de uma mesma data andam juntos: agrupando por data e "\n'
     '                                 f"pelos dois (Cameron, Gelbach e Miller), {br(clu[\'significativos_5pc\'][\'companhia_e_data\'])} de "\n'
     '                                 f"{br(clu[\'coeficientes\'])} coeficientes dos modelos em painel são significativos a 5%, contra "\n'
     '                                 f"{br(clu[\'significativos_5pc\'][\'companhia\'])} com o agrupamento por empresa; "\n'
     '                                 f"{br(clu[\'deixam_de_ser_com_o_duplo\'])} deixam de ser. Prefira t_duplo para inferência (colunas ep_duplo, "\n'
     '                                 "t_duplo e p_duplo de dentro_da_amostra.csv)."),\n'
     '        ("Cobertura de 2011", f"Só {br(int((pd.to_datetime(b.formation_date).dt.year == 2011).sum()))} formações de 2011 na principal (a "\n', 1),
    ('''    r = write_table(ws, rb, r, formats={"t do ROA: completa": "0.00", "t do ROA: sem as novas da v12": "0.00", "N: completa": "#,##0", "N: sem as novas da v12": "#,##0"},
                    set_widths=False)
''',
     '''    r = write_table(ws, rb, r, formats={"t do ROA: completa": "0.00", "t do ROA: sem as novas da v12": "0.00", "N: completa": "#,##0", "N: sem as novas da v12": "#,##0"},
                    set_widths=False)
    # v15.3: t agrupado por empresa (o de antes), por data e pelos dois, no MQO com efeito de data e nos efeitos fixos
    tc = tclu[tclu.amostra == "completa"].copy()
    tc["conjunto"] = pd.Categorical(tc.conjunto, [s for s, _ in SETS])
    tc = tc.sort_values(["conjunto", "modelo", "variavel"], kind="stable")
    tc = tc.assign(conjunto=tc.conjunto.astype(str).map(set_label), modelo=tc.modelo.map(models), variavel=tc.variavel.map(lambda v: names.get(v, v)),
                   perde=tc.perde_5pc_com_duplo.map({True: "sim", False: ""}))[["conjunto", "modelo", "variavel", "coef", "t", "t_data", "t_duplo", "perde"]]
    tc.columns = ["Conjunto", "Modelo", "Variável", "Coeficiente", "t: empresa", "t: data", "t: empresa e data", "Deixa de ser significativo a 5%"]
    r = section(ws, r, "Agrupamento dos erros-padrão (v15.3): retorno, amostra completa, winsorização 1/99")
    r = write_table(ws, tc, r, formats={"Coeficiente": "0.0000", "t: empresa": "0.00", "t: data": "0.00", "t: empresa e data": "0.00"}, set_widths=False)
    r = para(ws, r, f"Em toda a grade, {br(clu['significativos_5pc']['companhia'])} de {br(clu['coeficientes'])} coeficientes do MQO e dos efeitos fixos "
                    f"são significativos a 5% com o agrupamento por empresa, {br(clu['significativos_5pc']['data'])} por data e "
                    f"{br(clu['significativos_5pc']['companhia_e_data'])} pelos dois; o t duplo é, na mediana, {br(clu['razao_mediana_t_duplo_sobre_t'], 2)} "
                    "do t por empresa. O Fama-MacBeth já trata a correlação entre empresas na data (um corte transversal por data).", ncols=8, height=45)
''', 1),
    ('    zc = same[same.amostra == "completa"]\n',
     '    reading.append(f"Agrupamento (v15.3): com os erros-padrão agrupados por empresa e por data, {br(clu[\'principais\'][\'significativos_duplo\'])} "\n'
     '                   f"dos {br(clu[\'principais\'][\'coeficientes\'])} coeficientes das especificações principais (amostras completa e desde 2012, retorno) "\n'
     '                   f"são significativos a 5%, contra {br(clu[\'principais\'][\'significativos_companhia\'])} só por empresa.")\n'
     '    zc = same[same.amostra == "completa"]\n', 1),
]


def main():
    s = SRC.read_text("utf8")
    for old, new, n in FIXES + PATHS + [(LOCK_OLD, LOCK_NEW, 1), (ADAPTER_OLD, ADAPTER_NEW, 1)] + EDITS:
        c = s.count(old)
        if (n is None and c == 0) or (n is not None and c != n):
            raise SystemExit(f"trecho com {c} ocorrências (esperado {n or '>= 1'}): {old[:90]}")
        s = s.replace(old, new)
    left = [t for t in ("mestrado_didatico_v15_2_20261026", "estimacao_v15_2_20261026", "trava_v15_2", 'AUD / "companhias_poucas', "v15_2_mesma_amostra")
            if t in s]
    if left:
        raise SystemExit(f"referências da v15.2 que sobraram: {left}")
    compile(s, str(DST), "exec")
    DST.write_text(s, encoding="utf8")
    print({"gerador": DST.relative_to(ROOT).as_posix(), "substituicoes": len(FIXES) + len(PATHS) + 2 + len(EDITS)})


if __name__ == "__main__":
    main()
