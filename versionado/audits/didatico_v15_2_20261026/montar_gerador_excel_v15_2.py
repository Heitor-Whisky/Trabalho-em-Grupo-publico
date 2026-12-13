"""Gera gerar_excel_estudo_v15_2.py a partir do gerador da v15.1 (data/audits/didatico_v15_1_20261026/gerar_excel_estudo_v15_1.py), por
substituições conferidas: cada trecho tem de aparecer o número de vezes esperado, e ao fim nenhum caminho de entrega da v15.1 pode sobrar.
O desenho e as abas são os da v15.1. Mudam: os insumos (base, estimação e trava v15.2, contra a v15.1); o texto da comparação; a convenção
das revisões contábeis, o calendário do Gretl, o período desde 2012 e as companhias com poucas observações nas abas Critérios e
Limitações; a leitura do fora da amostra; e dois caminhos que a substituição da v15.1 deixou errados (curadoria c2 e robustez).
Executar da raiz: python data/audits/didatico_v15_2_20261026/montar_gerador_excel_v15_2.py
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v15_1_20261026/gerar_excel_estudo_v15_1.py"
DST = ROOT / "data/audits/didatico_v15_2_20261026/gerar_excel_estudo_v15_2.py"

FIXES = [  # paths the v15.1 substitution left wrong: applied first, before the v15.1 -> v15.2 paths
    ("data/audits/v15_1_20261026/c2/casos_pendentes.json", "data/audits/v15_20261024/c2/casos_pendentes.json", 1),
    ("Tabelas de robustez em data/audits/estimacao_v15_1_20261026/v15:", "Tabelas de robustez em data/audits/estimacao_v15_2_20261026/v15_2:", 1),
    ("e LEIA_ME_BASE_DIDATICA_V15.md. Estimação:", "e LEIA_ME_BASE_DIDATICA_V15_2.md. Estimação:", 1),
    ("(LEIA_ME da base v15).", "(LEIA_ME da base v15.2).", 1),
]
PATHS = [  # (old, new, expected count)
    ("trava_v15_1.json, trava_v15_1_linhas.csv, historico_por_companhia_v15_1.csv",
     "trava_v15_2.json, companhias_poucas_observacoes_v15_2.csv, revisoes_conhecidas_por_linha_v15_2.csv", 1),
    ("Por companhia: data/audits/didatico_v15_1_20261026/historico_por_companhia_v15_1.csv.",
     "Por companhia: data/audits/didatico_v15_1_20261026/historico_por_companhia_v15_1.csv; companhias com menos de 20 linhas, com a "
     "classe (listagem curta no período ou listada com exclusões): data/audits/didatico_v15_2_20261026/companhias_poucas_observacoes_v15_2.csv.", 1),
    ("mestrado_didatico_v15_1_20261026", "mestrado_didatico_v15_2_20261026", None),
    ("estimacao_v15_1_20261026", "estimacao_v15_2_20261026", None),
    ('AUD = ROOT / "data/audits/didatico_v15_1_20261026"', 'AUD = ROOT / "data/audits/didatico_v15_2_20261026"', 1),
    ("data/audits/didatico_v15_1_20261026 (trava_v15_2.json", "data/audits/didatico_v15_2_20261026 (trava_v15_2.json", 1),
    ("BASE_ESTUDO_MESTRADO_v15_1.xlsx", "BASE_ESTUDO_MESTRADO_v15_2.xlsx", None),
    ('EST / "v15_1/', 'EST / "v15_2/', 2),
    ('EST / "v15_1_mesma_amostra/', 'EST / "v15_2_mesma_amostra/', 1),
    ("(v15_1 e v15_1_mesma_amostra)", "(v15_2 e v15_2_mesma_amostra)", 1),
    ("data/audits/didatico_v15_1_20261026/gerar_excel_estudo_v15_1.py.", "data/audits/didatico_v15_2_20261026/gerar_excel_estudo_v15_2.py.", 1),
]
LOCK_OLD = '''    raw2 = json.loads((AUD / "trava_v15_1.json").read_text("utf8"))
    cells13 = pd.read_csv(AUD / "trava_v15_1_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()
'''
LOCK_NEW = '''    raw2 = json.loads((AUD / "trava_v15_2.json").read_text("utf8"))
    few = json.loads((AUD / "companhias_poucas_observacoes_v15_2.json").read_text("utf8"))
    known = json.loads((AUD / "revisoes_conhecidas_v15_2.json").read_text("utf8"))
    oos_v15_2 = json.loads((AUD / "comparacao_resultados_v15_2_v15_1.json").read_text("utf8"))["resumo_fora_da_amostra_v15_2"]
'''
ADAPTER_OLD = '''    lock = {"linhas_v11_4": raw2["linhas"]["v15"], "linhas_v12": raw2["linhas"]["v15_1"], "companhias_v11_4": raw2["companhias"]["v15"],
            "companhias_v12": raw2["companhias"]["v15_1"], "linhas_novas": {"fora da v15 por: " + step(k): v for k, v in raw2["novas_por_causa"].items()},
            "linhas_que_saem": raw2["linhas_que_saem"],
            "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": raw2["colunas_fora_do_permitido"],
            "celulas_alteradas_por_causa": {**cells13, "outra": int(cells13.get("outra", 0)) + raw2["linhas_sem_causa"]}}
'''
ADAPTER_NEW = '''    # v15.2: a trava v15.1 -> v15.2 confere igualdade (mesmas chaves, nenhuma célula diferente); só entram as duas marcas novas
    t2 = raw2["base_principal.parquet"]
    lock = {"linhas_v11_4": t2["linhas"]["v15_1"], "linhas_v12": t2["linhas"]["v15_2"], "companhias_v11_4": t2["companhias"]["v15_1"],
            "companhias_v12": t2["companhias"]["v15_2"], "linhas_novas": {}, "linhas_que_saem": [],
            "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": [], "celulas_alteradas_por_causa": {"outra": sum(t2["celulas_diferentes"].values())}}
'''
EDITS = [  # (old, new, expected count), after the paths
    ('"""Planilha didática da base v15.1 para o leitor do estudo', '"""Planilha didática da base v15.2 para o leitor do estudo', 1),
    ("a partir do gerador da v15 (este, do da v14.1); não editar à mão.", "a partir do gerador da v15.1 (este, do da v15); não editar à mão.", 1),
    ('f"Base didática v15.1 · {DELIVERY} · a v15 (painel com as versões originais do RAD, curadoria documental, regras B1-B11) sem as "\n'
     '              "versões do RAD que não podem ser a informação de uma formação e com o corte estrito dos sinais de mercado · amostra principal do estudo")',
     'f"Base didática v15.2 · {DELIVERY} · a v15.1 (mesmas linhas e valores) com o calendário civil no Gretl, a convenção das revisões "\n'
     '              "contábeis documentada e o período desde 2012 proposto como principal · amostra principal do estudo")', 1),
    ('("Linhas na v15 → v15.1",', '("Linhas na v15.1 → v15.2",', 1),
    ("cenários com linhas adicionais e trava contra a v15", "cenários com linhas adicionais e trava contra a v15.1", 1),
    ('("Linhas na v15.1", lock["linhas_v12"])', '("Linhas na v15.2", lock["linhas_v12"])', 1),
    ('("Companhias na v15", lock["companhias_v11_4"]), ("Companhias na v15.1", lock["companhias_v12"])',
     '("Companhias na v15.1", lock["companhias_v11_4"]), ("Companhias na v15.2", lock["companhias_v12"])', 1),
    ('"Trava contra a v15 (chave empresa × data de formação)"', '"Trava contra a v15.1 (chave empresa × data de formação)"', 1),
    ('"Mudança em relação à v15 (trava)"', '"Mudança em relação à v15.1 (trava)"', 1),
    ('("Linhas na v15", lock["linhas_v11_4"])', '("Linhas na v15.1", lock["linhas_v11_4"])', 1),
    ("marcas por linha, sem exclusão da amostra principal · trava contra a v15", "marcas por linha, sem exclusão da amostra principal · trava contra a v15.1", 1),
    ('f"v15: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.1: {br(lock[\'linhas_v12\'])} linhas de "',
     'f"v15.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.2: {br(lock[\'linhas_v12\'])} linhas de "', 1),
    ("primeira exclusão na entrega em que não está (trava_v15_1_linhas.csv); linhas sem estado na outra entrega: {unexplained}.",
     "primeira exclusão na entrega em que não está; células diferentes nas linhas comuns: {lock['celulas_alteradas_por_causa']['outra']} (trava_v15_2.json).", 1),
    ('"As regras de seleção da principal são as da v15; mudam os insumos: o painel contábil v15.1 (sem as versões do RAD "\n'
     '                    "substituídas antes da primeira formação e a de trimestre que não fecha com o próprio acumulado) e a formação v15.1 "\n'
     '                    "(corte estrito dos sinais de mercado). A trava é um relatório de mudanças e só falha por problema estrutural (chave "\n'
     '                    "duplicada ou nula, coluna ausente). Nenhuma coluna nova."',
     '"A v15.2 usa o painel e a formação da v15.1, com as mesmas regras: nenhuma linha, valor ou limite de winsorização muda. A trava "\n'
     '                    "confere a igualdade e falha com qualquer diferença. Entram duas marcas (formacao_2011, revisao_conhecida_nao_usada), "\n'
     '                    "o cenário sem_revisao_conhecida_nao_usada e o dicionário harmonizado."', 1),
    ('        ("Informação disponível", f"Só demonstrações recebidas pela CVM até a formação (sem informação futura); idade máxima de {config[\'maximum_statement_age_days\']} dias."),\n',
     '        ("Informação disponível", f"Só demonstrações recebidas pela CVM até a formação (sem informação futura); idade máxima de {config[\'maximum_statement_age_days\']} dias."),\n'
     '        ("Revisões contábeis (v15.2)", "O documento da observação é a versão mais recente entregue até a formação. Cada trimestre anterior do "\n'
     '                                       "TTM é o valor aceito no documento em que ele foi a observação (convenção do primeiro divulgado), mesmo "\n'
     '                                       f"quando uma versão posterior já tinha sido entregue: {br(int(b.revisao_conhecida_nao_usada.sum()))} linhas "\n'
     '                                       "(marca revisao_conhecida_nao_usada; cenário sem_revisao_conhecida_nao_usada). Usar a última versão "\n'
     '                                       "disponível também só usaria informação conhecida na data: é escolha metodológica, não correção. Erros "\n'
     '                                       "comprovados (versão substituída antes da primeira formação, trimestre que não fecha com o próprio "\n'
     '                                       "acumulado, escala trocada) saem do painel."),\n'
     '        ("Período principal (v15.2)", "Recomendado: o recorte contínuo desde 31/03/2012 (amostra desde_2012; cenário sem_formacoes_2011; "\n'
     '                                      "no Gretl, smpl ano_2011 == 0 --restrict). 2011 tem só "\n'
     '                                      f"{br(int(b.formacao_2011.sum()))} linhas e nenhuma em 31/12/2011; o Fama-MacBeth já não usa essas "\n'
     '                                      "datas. A base completa fica preservada."),\n', 1),
    ('        ("Cobertura de 2011", f"Só {br(int((pd.to_datetime(b.formation_date).dt.year == 2011).sum()))} formações de 2011 na principal (a "\n'
     '                              "primeira formação possível é de 30/06/2011 e 2011 não forma ativo médio do ano anterior); 2012 tem "\n'
     '                              f"{br(int((pd.to_datetime(b.formation_date).dt.year == 2012).sum()))}. Cenário sem_formacoes_2011; prefira "\n'
     '                              "começar a leitura em 2012."),\n',
     '        ("Cobertura de 2011", f"Só {br(int((pd.to_datetime(b.formation_date).dt.year == 2011).sum()))} formações de 2011 na principal (a "\n'
     '                              "primeira formação possível é de 30/06/2011 e 2011 não forma ativo médio do ano anterior); 2012 tem "\n'
     '                              f"{br(int((pd.to_datetime(b.formation_date).dt.year == 2012).sum()))}. Período principal proposto: desde "\n'
     '                              "2012 (cenário sem_formacoes_2011, amostra desde_2012), com a base completa preservada."),\n'
     '        ("Calendário do Gretl (v15.2)", "time_id é o trimestre civil (2011T2 = 8045). 2011T4 (8047) não tem observação: abrir_no_gretl.inp "\n'
     '                                        "acrescenta calendario_gretl.csv antes de setobs, e o painel fica com 61 períodos; defasagens e "\n'
     '                                        "diferenças respeitam a distância civil e as posições vazias ficam NA, nunca zero. Conferido no "\n'
     '                                        "Gretl (gretl_v15_2.json)."),\n', 1),
    ('        ("Históricos curtos", f"Na v14 não há regra de maturação na principal (a da v13 exigia 4 formações anteriores elegíveis): "\n'
     '                              f"{br(int((b.groupby(\'company_id\').size() < 20).sum()))} companhias têm menos de 20 linhas e "\n'
     '                              f"{br(int((b.groupby(\'company_id\').size() < 8).sum()))} menos de 8.',
     '        ("Históricos curtos", f"Na v14 não há regra de maturação na principal (a da v13 exigia 4 formações anteriores elegíveis): "\n'
     '                              f"{br(int((b.groupby(\'company_id\').size() < 20).sum()))} companhias têm menos de 20 linhas e "\n'
     '                              f"{br(int((b.groupby(\'company_id\').size() < 8).sum()))} menos de 8 ({br(few[\'menos_de_8\'][\'linhas\'])} linhas; "\n'
     '                              f"{br(few[\'menos_de_8\'][\'por_classe\'].get(\'listagem_curta_no_periodo\', 0))} por listagem curta no período e "\n'
     '                              f"{br(few[\'menos_de_8\'][\'por_classe\'].get(\'listada_com_exclusoes\', 0))} listadas por mais tempo, com exclusões; "\n'
     '                              "companhias_poucas_observacoes_v15_2.csv). Poucas linhas finais não é o mesmo que listagem curta: nenhuma "\n'
     '                              "exclusão nova.', 1),
    ('    reading.append(f"Fora da amostra, {\'nenhuma\' if pos == 0 else pos} das {len(out)} especificações (3 conjuntos × 3 modelos × 3 mínimos × 4 dependentes) "\n'
     '                   f"{\'supera\' if pos <= 1 else \'superam\'} a média histórica; "\n'
     '                   f"o maior R² é {br(out.r2_fora.max() * 100, 2)}%. O acerto do sinal fica entre {br(out.acerto_sinal.min() * 100, 1)}% e "\n'
     '                   f"{br(out.acerto_sinal.max() * 100, 1)}%.")\n',
     '    reading.append(f"Fora da amostra, {\'nenhuma\' if pos == 0 else pos} das {len(out)} especificações (3 conjuntos × 3 modelos × 3 mínimos × 4 dependentes) "\n'
     '                   f"{\'tem\' if pos <= 1 else \'têm\'} R² positivo; o maior R² é {br(out.r2_fora.max() * 100, 2)}%. O acerto do sinal fica entre "\n'
     '                   f"{br(out.acerto_sinal.min() * 100, 1)}% e {br(out.acerto_sinal.max() * 100, 1)}%. Na grade inteira, {br(oos_v15_2[\'r2_positivos\'])} de "\n'
     '                   f"{br(oos_v15_2[\'especificacoes\'])} especificações têm R² positivo, o maior é {br(oos_v15_2[\'r2_maximo\'] * 100, 2)}% e a mediana é "\n'
     '                   f"{br(oos_v15_2[\'quantis_r2\'][\'p50\'] * 100, 2)}%: valores perto de zero, que não mostram capacidade preditiva relevante sobre a "\n'
     '                   "média histórica.")\n', 1),
]


def main():
    s = SRC.read_text("utf8")
    for old, new, n in FIXES + PATHS + [(LOCK_OLD, LOCK_NEW, 1), (ADAPTER_OLD, ADAPTER_NEW, 1)] + EDITS:
        c = s.count(old)
        if (n is None and c == 0) or (n is not None and c != n):
            raise SystemExit(f"trecho com {c} ocorrências (esperado {n or '>= 1'}): {old[:90]}")
        s = s.replace(old, new)
    left = [t for t in ("mestrado_didatico_v15_1_20261026", "estimacao_v15_1_20261026", "trava_v15_1", 'AUD / "trava_v15_1') if t in s]
    if left:
        raise SystemExit(f"referências da v15.1 que sobraram: {left}")
    DST.write_text(s, encoding="utf8")
    print({"gerador": str(DST.relative_to(ROOT)), "substituicoes": len(FIXES) + len(PATHS) + 2 + len(EDITS)})


if __name__ == "__main__":
    main()
