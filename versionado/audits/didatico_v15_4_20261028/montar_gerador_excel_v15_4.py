"""Gera gerar_excel_estudo_v15_4.py a partir do gerador da v15.3 (data/audits/didatico_v15_3_20261027/gerar_excel_estudo_v15_3.py), por
substituições conferidas: cada trecho tem de aparecer o número de vezes esperado, e ao fim nenhum caminho da base v15.3 pode sobrar.
O desenho, as abas e os números são os da v15.3. Mudam: a base (v15.4, os mesmos dados da v15.3 com o dicionário corrigido), a trava (v15.4
contra a v15.3); o texto da versão do documento da observação na aba Critérios; e o período desde 2012 e o agrupamento duplo apresentados
como propostas metodológicas, não aplicadas. A estimação, a comparação de resultados e a tabela de agrupamentos continuam as da v15.3
(dados iguais, conferidos pela trava).
Executar da raiz: python data/audits/didatico_v15_4_20261028/montar_gerador_excel_v15_4.py
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v15_3_20261027/gerar_excel_estudo_v15_3.py"
DST = ROOT / "data/audits/didatico_v15_4_20261028/gerar_excel_estudo_v15_4.py"

FIXES = [  # applied first, before the v15.3 -> v15.4 paths
    ('"""Planilha didática da base v15.3 para o leitor do estudo', '"""Planilha didática da base v15.4 para o leitor do estudo', 1),
    ("Gerado por data/audits/didatico_v15_3_20261027/montar_gerador_excel_v15_3.py a partir do gerador da v15.2 (este, do da v15.1); não editar à mão.",
     "Gerado por data/audits/didatico_v15_4_20261028/montar_gerador_excel_v15_4.py a partir do gerador da v15.3 (este, do da v15.2); não editar à mão.", 1),
    ("data/audits/didatico_v15_3_20261027/gerar_excel_estudo_v15_3.py.", "data/audits/didatico_v15_4_20261028/gerar_excel_estudo_v15_4.py.", 1),
    ("data/audits/didatico_v15_3_20261027 (trava_v15_3.json, comparacao_resultados_v15_3_v15_2.json, t_agrupamentos_principais_v15_3.csv) e ",
     "data/audits/didatico_v15_4_20261028 (trava_v15_4.json, documento_observacao_versao_anterior_v15_4.csv), "
     "data/audits/didatico_v15_3_20261027 (comparacao_resultados_v15_3_v15_2.json, t_agrupamentos_principais_v15_3.csv) e ", 1),
    ('"sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V15_3.md. Estimação: "\n'
     '                    "data/audits/estimacao_v15_3_20261027 (v15_3 e v15_3_mesma_amostra). Trava e análises: "',
     '"sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V15_4.md. Estimação: "\n'
     '                    "data/audits/estimacao_v15_3_20261027 (v15_3 e v15_3_mesma_amostra; a da v15.3, que vale para a v15.4, com os mesmos dados). Trava e análises: "', 1),
]
PATHS = [  # (old, new, expected count; None = at least one)
    ("mestrado_didatico_v15_3_20261027", "mestrado_didatico_v15_4_20261028", None),
    ('AUD = ROOT / "data/audits/didatico_v15_3_20261027"',
     'AUD = ROOT / "data/audits/didatico_v15_4_20261028"\n'
     'AUD3 = ROOT / "data/audits/didatico_v15_3_20261027"  # comparação de resultados e agrupamentos da v15.3, que valem para a v15.4', 1),
    ("BASE_ESTUDO_MESTRADO_v15_3.xlsx", "BASE_ESTUDO_MESTRADO_v15_4.xlsx", None),
    ("(LEIA_ME da base v15.3)", "(LEIA_ME da base v15.4)", 1),
    ("Gretl (gretl_v15_2.json e gretl_v15_3.json).", "Gretl (gretl_v15_2.json, gretl_v15_3.json e gretl_v15_4.json).", 1),
]
LOCK_OLD = '''    raw2 = json.loads((AUD / "trava_v15_3.json").read_text("utf8"))
    few = json.loads((AUD2 / "companhias_poucas_observacoes_v15_2.json").read_text("utf8"))
    known = json.loads((AUD2 / "revisoes_conhecidas_v15_2.json").read_text("utf8"))
    cmp153 = json.loads((AUD / "comparacao_resultados_v15_3_v15_2.json").read_text("utf8"))
    oos_v15_3, clu = cmp153["resumo_fora_da_amostra_v15_3"], cmp153["agrupamento_v15_3"]
    tclu = pd.read_csv(AUD / "t_agrupamentos_principais_v15_3.csv")
'''
LOCK_NEW = '''    raw2 = json.loads((AUD / "trava_v15_4.json").read_text("utf8"))
    few = json.loads((AUD2 / "companhias_poucas_observacoes_v15_2.json").read_text("utf8"))
    known = json.loads((AUD2 / "revisoes_conhecidas_v15_2.json").read_text("utf8"))
    cmp153 = json.loads((AUD3 / "comparacao_resultados_v15_3_v15_2.json").read_text("utf8"))
    oos_v15_3, clu = cmp153["resumo_fora_da_amostra_v15_3"], cmp153["agrupamento_v15_3"]
    tclu = pd.read_csv(AUD3 / "t_agrupamentos_principais_v15_3.csv")
    obsdoc = json.loads((AUD / "documento_observacao_versao_anterior_v15_4.json").read_text("utf8"))
'''
ADAPTER_OLD = '''    # v15.3: a trava v15.2 -> v15.3 confere que só muda o que a correção de escala do valor de mercado explica (mesmas chaves)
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
ADAPTER_NEW = '''    # v15.4: a trava v15.3 -> v15.4 confere a igualdade dos dados (mesmas chaves, nenhuma célula diferente); muda só o texto do dicionário
    t2 = raw2["base_principal.parquet"]
    lock = {"linhas_v11_4": t2["linhas"]["v15_3"], "linhas_v12": t2["linhas"]["v15_4"], "companhias_v11_4": t2["companhias"]["v15_3"],
            "companhias_v12": t2["companhias"]["v15_4"], "linhas_novas": {}, "linhas_que_saem": [],
            "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": sorted(t2["celulas_diferentes"]),
            "celulas_alteradas_por_causa": {"outra": sum(t2["celulas_diferentes"].values())}}
    LOCK_CAUSES.update({"outra": "Outra (sem causa classificada)"})
'''
FOUR = ('"Tecnosolo 30/06/2012, Blue Tech 31/03/2018, Marisa 30/06/2024 e Grupo Toky 30/06/2026"')
EDITS = [  # (old, new, expected count), after the paths
    ('DELIVERY = "27/10/2026"', 'DELIVERY = "28/10/2026"', 1),
    ('f"Base didática v15.3 · {DELIVERY} · a v15.2 (mesmas linhas) com a escala do valor de mercado corrigida em 8 linhas e o t "\n'
     '              "agrupado por empresa, por data e pelos dois nos resultados · amostra principal do estudo")',
     'f"Base didática v15.4 · {DELIVERY} · os dados e resultados da v15.3, com a descrição da versão do documento da observação "\n'
     '              "corrigida e as propostas metodológicas separadas · amostra principal do estudo")', 1),
    ('("Linhas na v15.2 → v15.3",', '("Linhas na v15.3 → v15.4",', 1),
    ("cenários com linhas adicionais e trava contra a v15.2", "cenários com linhas adicionais e trava contra a v15.3", 1),
    ('"Mudança em relação à v15.2 (trava)"', '"Mudança em relação à v15.3 (trava)"', 1),
    ('("Linhas na v15.3", lock["linhas_v12"])', '("Linhas na v15.4", lock["linhas_v12"])', 1),
    ('("Companhias na v15.2", lock["companhias_v11_4"]), ("Companhias na v15.3", lock["companhias_v12"])',
     '("Companhias na v15.3", lock["companhias_v11_4"]), ("Companhias na v15.4", lock["companhias_v12"])', 1),
    ("marcas por linha, sem exclusão da amostra principal · trava contra a v15.2", "marcas por linha, sem exclusão da amostra principal · trava contra a v15.3", 1),
    ('"Trava contra a v15.2 (chave empresa × data de formação)"', '"Trava contra a v15.3 (chave empresa × data de formação)"', 1),
    ('f"v15.2: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.3: {br(lock[\'linhas_v12\'])} linhas de "',
     'f"v15.3: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.4: {br(lock[\'linhas_v12\'])} linhas de "', 1),
    ("células diferentes sem causa nas linhas comuns: {lock['celulas_alteradas_por_causa']['outra']} (trava_v15_3.json).",
     "células diferentes nas linhas comuns: {lock['celulas_alteradas_por_causa']['outra']} (trava_v15_4.json).", 1),
    ('"A v15.3 usa o painel e as regras da v15.2; a formação é a v15.1 com o valor de mercado lido da capitalização v15.3, que corrige "\n'
     '                    "a quantidade de ações de 11 companhias lida em unidades quando o documento estava em milhares (ou 100 vezes fora). "\n'
     '                    "Na base mudam o valor de mercado, o ln_me, o bm e a marca capitalizacao_corrigida de 8 linhas (fora do conjunto mercado) e, "\n'
     '                    "pelos limites de winsorização por data, o bm_winsor das datas com linha da formação alterada. A trava confere cada "\n'
     '                    "mudança pelo fator exato e falha com qualquer outra diferença."',
     '"A v15.4 usa o painel, a formação, as marcas e as regras da v15.3: nenhuma linha, valor ou limite de winsorização muda, e a "\n'
     '                    "estimação da v15.3 vale para ela. A trava confere a igualdade de cada tabela da entrega e falha com qualquer diferença "\n'
     '                    "além do texto do dicionário (formation_date, filing_version, observation_document, net_income_total_ttm e "\n'
     '                    "revisao_conhecida_nao_usada) e do texto do cenário sem_revisao_conhecida_nao_usada. A v15.3 trouxe a escala do "\n'
     '                    "valor de mercado corrigida em 8 linhas (capitalização v15.3) e o t agrupado por data e pelos dois."', 1),
    ('        ("Revisões contábeis (v15.2)", "O documento da observação é a versão mais recente entregue até a formação. Cada trimestre anterior do "\n'
     '                                       "TTM é o valor aceito no documento em que ele foi a observação (convenção do primeiro divulgado), mesmo "\n'
     '                                       f"quando uma versão posterior já tinha sido entregue: {br(int(b.revisao_conhecida_nao_usada.sum()))} linhas "\n'
     '                                       "(marca revisao_conhecida_nao_usada; cenário sem_revisao_conhecida_nao_usada). Usar a última versão "\n'
     '                                       "disponível também só usaria informação conhecida na data: é escolha metodológica, não correção. Erros "\n'
     '                                       "comprovados (versão substituída antes da primeira formação, trimestre que não fecha com o próprio "\n'
     '                                       "acumulado, escala trocada) saem do painel."),\n',
     '        ("Revisões contábeis (v15.2; v15.4)", "Convenção do primeiro divulgado, por referência: cada trimestre tem a versão entregue "\n'
     '                                       "primeiro entre as que ficam, e esse valor vale nas formações seguintes. Vale para os trimestres "\n'
     '                                       "anteriores do TTM e também para o próprio documento da observação quando a companhia não entrega "\n'
     '                                       "o período seguinte a tempo e a mesma referência volta a ser a observação: "\n'
     f'                                       f"{{br(obsdoc[\'casos_na_base\'])}} linhas da base (" {FOUR} "). Nas demais, o documento da observação "\n'
     '                                       "é a versão mais recente entregue até a formação. Uma versão posterior entregue antes da formação não "\n'
     '                                       f"substitui o valor: {br(int(b.revisao_conhecida_nao_usada.sum()))} linhas "\n'
     '                                       "(marca revisao_conhecida_nao_usada; cenário sem_revisao_conhecida_nao_usada). Usar a última versão "\n'
     '                                       "disponível também só usaria informação conhecida na data: é escolha metodológica, não correção. Erros "\n'
     '                                       "comprovados (versão substituída antes da primeira formação, trimestre que não fecha com o próprio "\n'
     '                                       "acumulado, escala trocada) saem do painel."),\n', 1),
    ('        ("Período principal (v15.2)", "Recomendado: o recorte contínuo desde 31/03/2012 (amostra desde_2012; cenário sem_formacoes_2011; "\n',
     '        ("Período principal (proposta metodológica)", "Proposta, não aplicada à base: o recorte contínuo desde 31/03/2012 (amostra desde_2012; cenário sem_formacoes_2011; "\n', 1),
    ('"datas. A base completa fica preservada."),\n',
     '"datas. A base completa fica preservada, e a decisão é do pesquisador."),\n'
     '        ("Erros-padrão (proposta metodológica)", "Proposta, não aplicada à base: relatar como principal o t agrupado por empresa e por data "\n'
     '                                                 "(t_duplo, Cameron, Gelbach e Miller) no MQO com efeito de data e nos efeitos fixos, e o t por "\n'
     '                                                 "empresa como comparação com as versões anteriores. As duas colunas estão nos resultados; a "\n'
     '                                                 "decisão é do pesquisador."),\n', 1),
    ('f"{br(clu[\'deixam_de_ser_com_o_duplo\'])} deixam de ser. Prefira t_duplo para inferência (colunas ep_duplo, "\n'
     '                                 "t_duplo e p_duplo de dentro_da_amostra.csv)."),',
     'f"{br(clu[\'deixam_de_ser_com_o_duplo\'])} deixam de ser. Proposta, não aplicada: relatar t_duplo como principal (colunas ep_duplo, "\n'
     '                                 "t_duplo e p_duplo de dentro_da_amostra.csv; aba Critérios)."),', 1),
]


def main():
    s = SRC.read_text("utf8")
    for old, new, n in FIXES + PATHS + [(LOCK_OLD, LOCK_NEW, 1), (ADAPTER_OLD, ADAPTER_NEW, 1)] + EDITS:
        c = s.count(old)
        if (n is None and c == 0) or (n is not None and c != n):
            raise SystemExit(f"trecho com {c} ocorrências (esperado {n or '>= 1'}): {old[:90]}")
        s = s.replace(old, new)
    left = [t for t in ("mestrado_didatico_v15_3_20261027", "trava_v15_3", "BASE_ESTUDO_MESTRADO_v15_3", "LEIA_ME_BASE_DIDATICA_V15_3",
                        'AUD / "comparacao', 'AUD / "t_agrup') if t in s]
    if left:
        raise SystemExit(f"referências da v15.3 que sobraram: {left}")
    compile(s, str(DST), "exec")
    DST.write_text(s, encoding="utf8")
    print({"gerador": DST.relative_to(ROOT).as_posix(), "substituicoes": len(FIXES) + len(PATHS) + 2 + len(EDITS)})


if __name__ == "__main__":
    main()
