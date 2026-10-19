"""Gera gerar_excel_estudo_v14_1.py a partir do gerador da planilha da v14, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v14_1_20261019/montar_gerador_excel_v14_1.py
O desenho, as abas e a conferência final da aba Base são os da v14. Muda:
- entradas: entrega v14.1, estimação v14.1 (grade principal) e trava_v14_1.json (contra a v14);
- colunas novas na aba Base: capitalizacao_unit e capitalizacao_unit_alupar;
- critérios: a redação da liquidez conferida no código (presença de pelo menos 90% e pelo menos 182 dias, só quando nenhum papel passa
  na regra principal) e o significado de full_history;
- cenários e limitações: capitalização por units (atenção à Alupar), cenário conjunto dos critérios anteriores, cobertura de 2011,
  NEFIN e as três medidas de histórico.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v14_20261019/gerar_excel_estudo_v14.py"
DST = ROOT / "data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py"
LIQ = "presença de pelo menos 90% e pelo menos 182 dias de listagem"

EDITS = [
    ('"""Planilha didática da base v14 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v14_20261019/montar_gerador_excel_v14.py a partir do gerador da v13; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v14_20261019, data/audits/estimacao_v14_20261019/v14* (grade principal), trava_v14.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v14.xlsx. Texto do gerador da v13: Gerado a partir do gerador da v12.3.\n',
     '"""Planilha didática da base v14.1 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v14_1_20261019/montar_gerador_excel_v14_1.py a partir do gerador da v14; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v14_1_20261019, data/audits/estimacao_v14_1_20261019/v14_1* (grade principal), trava_v14_1.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v14_1.xlsx. Texto do gerador da v14: Gerado a partir do gerador da v13.\n'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v14_20261019"', 'BASE = ROOT / "data/exports/mestrado_didatico_v14_1_20261019"'),
    ('EST = ROOT / "data/audits/estimacao_v14_20261019"', 'EST = ROOT / "data/audits/estimacao_v14_1_20261019"'),
    ('AUD = ROOT / "data/audits/didatico_v14_20261019"', 'AUD = ROOT / "data/audits/didatico_v14_1_20261019"'),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v14.xlsx"', 'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v14_1.xlsx"'),
    ('    ("ativo_anterior_individual", "v14: ativo anterior no escopo individual", "@"), ("contexto_restrito_superado", "v14: rota antes bloqueada por linha restrita", "@"),\n',
     '    ("ativo_anterior_individual", "v14: ativo anterior no escopo individual", "@"), ("contexto_restrito_superado", "v14: rota antes bloqueada por linha restrita", "@"),\n'
     '    # v14.1: valor de mercado pela unit (hipótese de preço igual por ação dentro da unit)\n'
     '    ("capitalizacao_unit", "v14.1: valor de mercado pela unit", "@"), ("capitalizacao_unit_alupar", "v14.1: Alupar pela unit", "@"),\n'),
    ('    "sem_contexto_restrito_superado": "Sem as rotas antes bloqueadas por linha restrita do mesmo período (hipótese da v14)",\n',
     '    "sem_contexto_restrito_superado": "Sem as rotas antes bloqueadas por linha restrita do mesmo período (hipótese da v14)",\n'
     '    "sem_capitalizacao_unit": "Sem as linhas com valor de mercado pela unit (Santos Brasil, Taesa, Alupar, Somos; v14.1)",\n'
     '    "sem_capitalizacao_unit_alupar": "Sem as linhas da Alupar com valor de mercado pela unit (convenção ~10% abaixo do valor das classes)",\n'
     '    "criterios_anteriores": "Critérios anteriores combinados: maturação de 4 formações elegíveis (recontada), liquidez da v13 e sem ativo anterior individual",\n'
     '    "sem_formacoes_2011": "Sem as formações de 2011 (5 linhas na v14; cobertura inicial reduzida)",\n'
     '    "minimo_8_obs": "Mínimo de 8 observações por companhia na principal (ex post, descritivo)",\n'
     '    "minimo_8_obs_comum": "Mínimo de 8 observações por companhia na amostra comum (ex post, descritivo)",\n'),
    ('    "formacao:liquidez_v14": "Liquidez pelo nível flexível (presença de 90% ou 6 meses de listagem)",\n',
     '    "formacao:liquidez_v14": "Liquidez pelo nível flexível (' + LIQ + ')",\n'
     '    "painel_contabil_v14_1": "Mudança documentada no painel contábil v14.1 (documento posterior da mesma referência)",\n'
     '    "proveniencia_formacao_v14_1": "Identificação dos arquivos da formação v14.1 (retorno igual)",\n'),
    ('    inside = main_grid(pd.read_csv(EST / "v14/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v14/fora_da_amostra.csv"))\n',
     '    inside = main_grid(pd.read_csv(EST / "v14_1/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v14_1/fora_da_amostra.csv"))\n'),
    ('EST / "v14_mesma_amostra/comparacao_mesma_amostra.csv"', 'EST / "v14_1_mesma_amostra/comparacao_mesma_amostra.csv"'),
    ('    raw2 = json.loads((AUD / "trava_v14.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v14_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()\n',
     '    raw2 = json.loads((AUD / "trava_v14_1.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v14_1_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()\n'),
    ('    lock = {"linhas_v11_4": raw2["linhas"]["v13"], "linhas_v12": raw2["linhas"]["v14"], "companhias_v11_4": raw2["companhias"]["v13"],\n'
     '            "companhias_v12": raw2["companhias"]["v14"],',
     '    # v14.1: a trava v14 -> v14.1 no mesmo formato (linhas_v11_4 = versão anterior, aqui a v14)\n'
     '    lock = {"linhas_v11_4": raw2["linhas"]["v14"], "linhas_v12": raw2["linhas"]["v14_1"], "companhias_v11_4": raw2["companhias"]["v14"],\n'
     '            "companhias_v12": raw2["companhias"]["v14_1"],'),
    ('              f"Base didática v14 · {DELIVERY} · a v13 depois da avaliação dos gaps: sem regra de maturação, liquidez em dois níveis, JSL pela "\n'
     '              "série B3, candidatos corrigidos e as hipóteses marcadas do painel contábil v14 · painel contábil v14 e formação v14")',
     '              f"Base didática v14.1 · {DELIVERY} · a v14 depois da auditoria independente: FCO da Sinqia pela regra uniforme do documento "\n'
     '              "posterior da mesma referência, capitalização por units marcada e cenário conjunto dos critérios anteriores · painel contábil v14.1 e formação v14.1")'),
    ('        ("Linhas na v13 → v14", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v14 → v14.1", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v14), cenários com linhas adicionais e trava contra a v13"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v14.1), cenários com linhas adicionais e trava contra a v14"),'),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v14_20261019: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v14_1_20261019: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "'),
    ('cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V14.md. Estimação: "',
     'cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V14_1.md; cenário conjunto em mestrado_didatico_v14_1_criterios_anteriores_20261019. Estimação: "'),
    ('                    "data/audits/estimacao_v14_20261019 (v14, com as dimensões winsorizacao e variante, e v14_mesma_amostra). Trava e análises: "\n'
     '                    "data/audits/didatico_v14_20261019 (trava_v14.json, mudancas_de_linhas_v14.csv, mudancas_de_conjunto_v14.csv). Painel contábil: "\n'
     '                    "data/audits/v14_20261019; avaliação dos gaps: data/audits/avaliacao_gaps_v13_20261019. Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v14_20261019/gerar_excel_estudo_v14.py.", ncols=2, height=60)',
     '                    "data/audits/estimacao_v14_1_20261019 (v14_1, criterios_anteriores, v14_1_mesma_amostra e a comparação). Trava e análises: "\n'
     '                    "data/audits/didatico_v14_1_20261019 (trava_v14_1.json, historico_por_companhia_v14_1.csv). Painel contábil: "\n'
     '                    "data/audits/v14_1_20261019; auditoria independente: data/audits/auditoria_independente_v14_20261019. Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py.", ncols=2, height=60)'),
    ('    r = section(ws, r, "Mudança em relação à v13 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v13", lock["linhas_v11_4"]),',
     '    r = section(ws, r, "Mudança em relação à v14 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v14", lock["linhas_v11_4"]),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v14", lock["linhas_v12"]),\n'
     '                        ("Companhias na v13", lock["companhias_v11_4"]), ("Companhias na v14", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v14.1", lock["linhas_v12"]),\n'
     '                        ("Companhias na v14", lock["companhias_v11_4"]), ("Companhias na v14.1", lock["companhias_v12"]),'),
    ('                             "listagem. Só quando nenhum papel da companhia passa nessa regra vale o nível flexível (v14): presença de 90% ou 6 "\n'
     '                             f"meses de listagem, medida na janela que o papel tem ({br(int(b.liquidez_flexivel.sum()))} linhas, marca "\n'
     '                             "liquidez_flexivel; cenário liquidez_v13). O nível flexível nunca troca o papel de uma linha da regra principal."),',
     '                             "listagem. Só quando nenhum papel da companhia passa nessa regra vale o nível flexível (v14): " + "' + LIQ + ', "\n'
     '                             f"com a presença medida na janela que o papel tem ({br(int(b.liquidez_flexivel.sum()))} linhas, marca "\n'
     '                             "liquidez_flexivel; cenário liquidez_v13). O nível flexível nunca troca o papel de uma linha da regra principal. "\n'
     '                             "full_history verdadeiro quer dizer histórico suficiente para o nível que escolheu o papel: no nível flexível, "\n'
     '                             "não necessariamente 12 meses completos."),'),
    ('        ("Maturação (v14)", "Sem regra na principal (decisão do pesquisador de 19/10/2026): TTM e ativo médio já carregam o histórico que os "\n'
     '                            "indicadores pedem. A regra da v13 (4 formações anteriores elegíveis) é o cenário com_maturacao_4; a avaliação fora da "\n'
     '                            "amostra conta o histórico ex ante (prior_eligible_formations)."),',
     '        ("Maturação (v14)", "Sem regra na principal (decisão do pesquisador de 19/10/2026, mantida na v14.1): TTM e ativo médio já carregam o "\n'
     '                            "histórico que os indicadores pedem. A regra da v13 (4 formações anteriores elegíveis) é o cenário com_maturacao_4; o "\n'
     '                            "cenário conjunto dos critérios anteriores é uma entrega própria. A avaliação fora da amostra conta o histórico ex ante."),\n'
     '        ("Três medidas de histórico (v14.1)", "Tempo de listagem na formação (formation_date - occurrence_start; a liquidez exige um ano ou "\n'
     '                                              "182 dias no nível flexível), histórico disponível na formação (prior_eligible_formations; a "\n'
     '                                              "maturação da v13 exigia 4) e observações finais da companhia (company_rows_main; ex post, só "\n'
     '                                              "descreve o painel). Por companhia: data/audits/didatico_v14_1_20261019/historico_por_companhia_v14_1.csv."),'),
    ('    r = section(ws, r, "Trava contra a v13 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v13: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v14: {br(lock[\'linhas_v12\'])} linhas de "',
     '    r = section(ws, r, "Trava contra a v14 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v14: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v14.1: {br(lock[\'linhas_v12\'])} linhas de "'),
    ('    r = para(ws, r, "Nenhuma linha sai. Cada linha nova tem todos os motivos de exclusão da v13 explicados: a maturação (fora da principal), a "\n'
     '                    "liquidez do nível flexível, os candidatos corrigidos, a JSL pela série B3 ou a hipótese do ativo anterior individual "\n'
     '                    "(mudancas_de_linhas_v14.csv); a disponibilidade de cada regressora é conferida (mudancas_de_conjunto_v14.csv). Nas linhas "\n'
     '                    "comuns, os fundamentos só mudam nas companhias documentadas e os sinais só nas linhas alteradas na formação.", ncols=6, height=44)',
     '    r = para(ws, r, "Nenhuma linha entra nem sai: as regras de seleção da principal são as da v14. Os fundamentos só mudam nas companhias "\n'
     '                    "documentadas no painel v14.1 (o FCO da Sinqia de 03/2022, disponível em 18/03/2022), e as cópias winsorizadas só nas datas "\n'
     '                    "com valor alterado. As colunas novas são as marcas da capitalização por units.", ncols=6, height=44)'),
    ('        ("Liquidez e maturação (v14)", "Decisões do pesquisador de 19/10/2026: sem regra de maturação na principal (cenário com_maturacao_4) e "\n'
     '                                       "liquidez afrouxada só como nível flexível (cenário liquidez_v13). Linhas de pouco histórico entram na "\n'
     '                                       "principal: use os cenários e o mínimo ex ante na avaliação fora da amostra."),',
     '        ("Liquidez e maturação (v14)", "Decisões do pesquisador de 19/10/2026, mantidas na v14.1: sem regra de maturação na principal "\n'
     '                                       "(cenário com_maturacao_4) e liquidez afrouxada só como nível flexível (cenário liquidez_v13). Das 26 "\n'
     '                                       "companhias novas da v14, a maioria tem menos de 8 observações finais. O cenário conjunto dos critérios "\n'
     '                                       "anteriores é uma entrega própria, estimada com os próprios limites: compare os resultados nos dois."),\n'
     '        ("Capitalização por units (v14.1)", "Nos meses em que só a unit negocia, cada ação vale o preço da unit dividido pelas ações da unit "\n'
     '                                            "(Santos Brasil, Taesa, Alupar, Somos; marca capitalizacao_unit). É hipótese econômica, não preço "\n'
     '                                            "observado; afeta só ln_me e B/M. Na Alupar a ON negocia ~18% acima de unit/3 e a PN ~9% abaixo: "\n'
     '                                            "o valor de mercado fica ~10% abaixo do das classes (ln_me ~0,10 menor, B/M ~11% maior). Cenários "\n'
     '                                            "sem_capitalizacao_unit e sem_capitalizacao_unit_alupar."),\n'
     '        ("Cobertura de 2011", "Só 5 formações de 2011 na principal (a primeira formação é de 30/06/2011 e 2011 não forma ativo médio do ano "\n'
     '                              "anterior); 2012 tem cerca de 600. Cenário sem_formacoes_2011; prefira começar a leitura em 2012."),'),
    ('        ("Pendências (v14)", "Ficam fora, com a causa documentada: os eventos não registrados na série B3 (os proventos da JBS de 2020 a 2025 "\n'
     '                             "não estão na API da B3), as pontas sem negócio (definição do retorno), Sinqia 03/2022, ROA tardios cuja primeira "\n'
     '                             "versão só existe nos metadados da CVM, casos com reapresentação sem ponte ou escopo misto e as janelas com saída "\n'
     '                             "depois do fim do NEFIN (LEIA_ME da base v14 e relatório da avaliação dos gaps)."),',
     '        ("Pendências (v14.1)", "Ficam fora, com a causa documentada: os eventos não registrados na série B3 (os proventos da JBS de 2020 a 2025 "\n'
     '                               "não estão na API da B3), as pontas sem negócio (definição do retorno), ROA tardios cuja primeira versão só existe "\n'
     '                               "nos metadados da CVM, casos com reapresentação sem ponte ou escopo misto e as janelas com saída depois do fim do "\n'
     '                               "NEFIN, que não publicou safra nova (LEIA_ME da base v14.1)."),'),
    ('        ("Robustez (v12.3 a v14)", "Tabelas de robustez em data/audits/estimacao_v14_20261019/v14:',
     '        ("Robustez (v12.3 a v14.1)", "Tabelas de robustez em data/audits/estimacao_v14_1_20261019/v14_1:'),
]


def main():
    text = SRC.read_text("utf8").replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError(f"trecho encontrado {text.count(old)} vezes: {old[:90]!r}")
        text = text.replace(old, new, 1)
    DST.write_text(text, encoding="utf8", newline="\n")
    print(DST)


if __name__ == "__main__":
    main()
