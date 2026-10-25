"""Gera gerar_excel_estudo_v15.py a partir do gerador da planilha da v14.1, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v15_20261025/montar_gerador_excel_v15.py
O desenho, as abas e a conferência final da aba Base são os da v14.1 (data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py,
gerado do da v14). Muda:
- entradas: entrega v15, estimação v15 (v15 e v15_mesma_amostra) e trava_v15.json (contra a v14.1); saída BASE_ESTUDO_MESTRADO_v15.xlsx;
- a trava da v15 é um relatório de mudanças: linhas que entram (pela primeira exclusão na v14.1) e que saem (pela primeira exclusão na
  v15), lidas do trava_v15.json; o texto deixa de afirmar que nenhuma linha entra nem sai;
- coluna nova na aba Base: capitalizacao_quantidade_documental (Azul 2018-03 e 2026-03), com cenário e limitação;
- sai o cenário conjunto dos critérios anteriores (cenário, entrega, estimação e comparação, nos textos);
- a cobertura de 2011 passa a ser contada na base.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py"
DST = ROOT / "data/audits/didatico_v15_20261025/gerar_excel_estudo_v15.py"

EDITS = [
    ('"""Planilha didática da base v14.1 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v14_1_20261019/montar_gerador_excel_v14_1.py a partir do gerador da v14; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v14_1_20261019, data/audits/estimacao_v14_1_20261019/v14_1* (grade principal), trava_v14_1.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v14_1.xlsx. Texto do gerador da v14: Gerado a partir do gerador da v13.\n',
     '"""Planilha didática da base v15 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v15_20261025/montar_gerador_excel_v15.py a partir do gerador da v14.1; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v15_20261025, data/audits/estimacao_v15_20261025/v15* (grade principal), trava_v15.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v15.xlsx. Texto do gerador da v14.1: Gerado a partir do gerador da v14, e este do da v13.\n'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v14_1_20261019"\n'
     'EST = ROOT / "data/audits/estimacao_v14_1_20261019"\n'
     'AUD = ROOT / "data/audits/didatico_v14_1_20261019"\n'
     'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v14_1.xlsx"\n'
     'DELIVERY = "19/10/2026"\n',
     'BASE = ROOT / "data/exports/mestrado_didatico_v15_20261025"\n'
     'EST = ROOT / "data/audits/estimacao_v15_20261025"\n'
     'AUD = ROOT / "data/audits/didatico_v15_20261025"\n'
     'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v15.xlsx"\n'
     'DELIVERY = "25/10/2026"\n'),
    ('    ("capitalizacao_unit", "v14.1: valor de mercado pela unit", "@"), ("capitalizacao_unit_alupar", "v14.1: Alupar pela unit", "@"),\n',
     '    ("capitalizacao_unit", "v14.1: valor de mercado pela unit", "@"), ("capitalizacao_unit_alupar", "v14.1: Alupar pela unit", "@"),\n'
     '    # v15: quantidade de ações de documento da CVM fora do acervo do FF3 (Azul)\n'
     '    ("capitalizacao_quantidade_documental", "v15: quantidade documental fora do FF3", "@"),\n'),
    ('    "criterios_anteriores": "Critérios anteriores combinados: maturação de 4 formações elegíveis (recontada), liquidez da v13 e sem ativo anterior individual",\n'
     '    "sem_formacoes_2011": "Sem as formações de 2011 (5 linhas na v14; cobertura inicial reduzida)",\n',
     '    "sem_capitalizacao_quantidade_documental": "Sem as linhas com valor de mercado por quantidade de documento da CVM fora do FF3 (Azul 2018-03 e 2026-03; v15)",\n'
     '    "sem_formacoes_2011": "Sem as formações de 2011 (cobertura inicial reduzida)",\n'),
    ('    "proveniencia_formacao_v14_1": "Identificação dos arquivos da formação v14.1 (retorno igual)",\n',
     '    "proveniencia_formacao_v14_1": "Identificação dos arquivos da formação v14.1 (retorno igual)",\n'
     '    # v15 (trava como relatório de mudanças)\n'
     '    "proveniencia_formacao_v15": "Identificação dos arquivos da formação v15",\n'
     '    "painel_contabil_v15": "Mudança no painel contábil v15, só nas companhias documentadas no release-panel",\n'
     '    "formacao_ou_painel_v15": "Formação v15 (regras B1-B11, séries B3 v15, capitalização) ou painel contábil v15",\n'),
    ('    inside = main_grid(pd.read_csv(EST / "v14_1/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v14_1/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v14_1_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v14_1.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v14_1_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()\n',
     '    inside = main_grid(pd.read_csv(EST / "v15/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v15/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v15_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v15.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v15_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()\n'),
    ('    lock = {"linhas_v11_4": raw2["linhas"]["v14"], "linhas_v12": raw2["linhas"]["v14_1"], "companhias_v11_4": raw2["companhias"]["v14"],\n'
     '            "companhias_v12": raw2["companhias"]["v14_1"], "linhas_novas": raw2["novas_por_causa"], "linhas_que_saem": [],\n',
     '    # v15: a trava v14.1 -> v15 é relatório de mudanças; causa da linha nova = primeira exclusão na v14.1 (v14_1:<etapa>), da que sai =\n'
     '    # primeira exclusão na v15 (v15:<etapa>); "outra" = linhas sem estado na outra entrega (linhas_sem_causa)\n'
     '    step = lambda k: (lambda s: FILTER_LABELS.get(s, s))(k.split(":", 1)[-1])\n'
     '    lock = {"linhas_v11_4": raw2["linhas"]["v14_1"], "linhas_v12": raw2["linhas"]["v15"], "companhias_v11_4": raw2["companhias"]["v14_1"],\n'
     '            "companhias_v12": raw2["companhias"]["v15"], "linhas_novas": {"fora da v14.1 por: " + step(k): v for k, v in raw2["novas_por_causa"].items()},\n'
     '            "linhas_que_saem": raw2["linhas_que_saem"],\n'),
    ('              f"Base didática v14.1 · {DELIVERY} · a v14 depois da auditoria independente: FCO da Sinqia pela regra uniforme do documento "\n'
     '              "posterior da mesma referência, capitalização por units marcada e cenário conjunto dos critérios anteriores · painel contábil v14.1 e formação v14.1")',
     '              f"Base didática v15 · {DELIVERY} · as regras da v14.1 sobre o painel contábil v15 (versões originais do RAD no PIT, curadoria "\n'
     '              "documental, regras B1-B11) e a formação v15 (séries B3 v15, capitalização da Azul) · amostra principal do estudo")'),
    ('        ("Linhas na v14 → v14.1", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v14.1 → v15", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v14.1), cenários com linhas adicionais e trava contra a v14"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v15), cenários com linhas adicionais e trava contra a v14.1"),'),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v14_1_20261019: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V14_1.md; cenário conjunto em mestrado_didatico_v14_1_criterios_anteriores_20261019. Estimação: "\n'
     '                    "data/audits/estimacao_v14_1_20261019 (v14_1, criterios_anteriores, v14_1_mesma_amostra e a comparação). Trava e análises: "\n'
     '                    "data/audits/didatico_v14_1_20261019 (trava_v14_1.json, historico_por_companhia_v14_1.csv). Painel contábil: "\n'
     '                    "data/audits/v14_1_20261019; auditoria independente: data/audits/auditoria_independente_v14_20261019. Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v14_1_20261019/gerar_excel_estudo_v14_1.py.", ncols=2, height=60)',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v15_20261025: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V15.md. Estimação: "\n'
     '                    "data/audits/estimacao_v15_20261025 (v15 e v15_mesma_amostra). Trava e análises: "\n'
     '                    "data/audits/didatico_v15_20261025 (trava_v15.json, trava_v15_linhas.csv, historico_por_companhia_v15.csv). Painel contábil: "\n'
     '                    "data/audits/v15_20261024; formação: data/audits/formacao_v15_20261024. Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v15_20261025/gerar_excel_estudo_v15.py.", ncols=2, height=60)'),
    ('    r = section(ws, r, "Mudança em relação à v14 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v14", lock["linhas_v11_4"]),',
     '    r = section(ws, r, "Mudança em relação à v14.1 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v14.1", lock["linhas_v11_4"]),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v14.1", lock["linhas_v12"]),\n'
     '                        ("Companhias na v14", lock["companhias_v11_4"]), ("Companhias na v14.1", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v15", lock["linhas_v12"]),\n'
     '                        ("Companhias na v14.1", lock["companhias_v11_4"]), ("Companhias na v15", lock["companhias_v12"]),'),
    ('        ("Maturação (v14)", "Sem regra na principal (decisão do pesquisador de 19/10/2026, mantida na v14.1): TTM e ativo médio já carregam o "\n'
     '                            "histórico que os indicadores pedem. A regra da v13 (4 formações anteriores elegíveis) é o cenário com_maturacao_4; o "\n'
     '                            "cenário conjunto dos critérios anteriores é uma entrega própria. A avaliação fora da amostra conta o histórico ex ante."),',
     '        ("Maturação (v14)", "Sem regra na principal (decisão do pesquisador de 19/10/2026, mantida na v14.1 e na v15): TTM e ativo médio já "\n'
     '                            "carregam o histórico que os indicadores pedem. A regra da v13 (4 formações anteriores elegíveis) é o cenário "\n'
     '                            "com_maturacao_4. A avaliação fora da amostra conta o histórico ex ante."),'),
    ('"descreve o painel). Por companhia: data/audits/didatico_v14_1_20261019/historico_por_companhia_v14_1.csv."),',
     '"descreve o painel). Por companhia: data/audits/didatico_v15_20261025/historico_por_companhia_v15.csv."),'),
    ('marcas por linha, sem exclusão da amostra principal · trava contra a v13")',
     'marcas por linha, sem exclusão da amostra principal · trava contra a v14.1")'),
    ('    r = section(ws, r, "Trava contra a v14 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v14: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v14.1: {br(lock[\'linhas_v12\'])} linhas de "\n'
     '                    f"{br(lock[\'companhias_v12\'])} companhias. Toda linha que entra, sai ou muda tem causa classificada; diferenças sem causa: {unexplained}.", ncols=6, height=32)\n'
     '    r = para(ws, r, "Nenhuma linha entra nem sai: as regras de seleção da principal são as da v14. Os fundamentos só mudam nas companhias "\n'
     '                    "documentadas no painel v14.1 (o FCO da Sinqia de 03/2022, disponível em 18/03/2022), e as cópias winsorizadas só nas datas "\n'
     '                    "com valor alterado. As colunas novas são as marcas da capitalização por units.", ncols=6, height=44)\n',
     '    r = section(ws, r, "Trava contra a v14.1 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v14.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15: {br(lock[\'linhas_v12\'])} linhas de "\n'
     '                    f"{br(lock[\'companhias_v12\'])} companhias. Entram {br(sum(lock_new.values()))} linhas e saem {br(len(lock_out))}; cada uma com a "\n'
     '                    f"primeira exclusão na entrega em que não está (trava_v15_linhas.csv); linhas sem estado na outra entrega: {unexplained}.", ncols=6, height=32)\n'
     '    r = para(ws, r, "As regras de seleção da principal são as da v14.1; mudam os insumos: o painel contábil v15 (versões originais do RAD no "\n'
     '                    "PIT, curadoria documental, DFP 2026) e a formação v15 (regras B1-B11, séries B3 v15, capitalização da Azul). Por isso a "\n'
     '                    "trava da v15 é um relatório de mudanças e só falha por problema estrutural (chave duplicada ou nula, coluna ausente). A "\n'
     '                    "coluna nova é a marca da quantidade documental da Azul.", ncols=6, height=44)\n'),
    ('        ("Liquidez e maturação (v14)", "Decisões do pesquisador de 19/10/2026, mantidas na v14.1: sem regra de maturação na principal "\n'
     '                                       "(cenário com_maturacao_4) e liquidez afrouxada só como nível flexível (cenário liquidez_v13). Das 26 "\n'
     '                                       "companhias novas da v14, a maioria tem menos de 8 observações finais. O cenário conjunto dos critérios "\n'
     '                                       "anteriores é uma entrega própria, estimada com os próprios limites: compare os resultados nos dois."),',
     '        ("Liquidez e maturação (v14)", "Decisões do pesquisador de 19/10/2026, mantidas na v14.1 e na v15: sem regra de maturação na "\n'
     '                                       "principal (cenário com_maturacao_4) e liquidez afrouxada só como nível flexível (cenário liquidez_v13). "\n'
     '                                       "Das 26 companhias novas da v14, a maioria tem menos de 8 observações finais. Na v15 sai o cenário "\n'
     '                                       "dos critérios anteriores (decisão do pesquisador): a base v15 é a amostra principal."),'),
    ('        ("Cobertura de 2011", "Só 5 formações de 2011 na principal (a primeira formação é de 30/06/2011 e 2011 não forma ativo médio do ano "\n'
     '                              "anterior); 2012 tem cerca de 600. Cenário sem_formacoes_2011; prefira começar a leitura em 2012."),',
     '        ("Capitalização documental (v15)", "Azul 2018-03 e 2026-03: o valor de mercado usa a quantidade de ações de documentos da CVM "\n'
     '                                           "fora do acervo do FF3 (DFP 72141; atas IPE 1003825/1019989), entregues antes da data; em 2018-03 "\n'
     '                                           f"vale também a razão de direitos econômicos de 75. {br(int(b.capitalizacao_quantidade_documental.sum()))} "\n'
     '                                           "linhas (marca capitalizacao_quantidade_documental); cenário sem_capitalizacao_quantidade_documental."),\n'
     '        ("Cobertura de 2011", f"Só {br(int((pd.to_datetime(b.formation_date).dt.year == 2011).sum()))} formações de 2011 na principal (a "\n'
     '                              "primeira formação possível é de 30/06/2011 e 2011 não forma ativo médio do ano anterior); 2012 tem "\n'
     '                              f"{br(int((pd.to_datetime(b.formation_date).dt.year == 2012).sum()))}. Cenário sem_formacoes_2011; prefira "\n'
     '                              "começar a leitura em 2012."),'),
    ('        ("Pendências (v14.1)", "Ficam fora, com a causa documentada: os eventos não registrados na série B3 (os proventos da JBS de 2020 a 2025 "\n'
     '                               "não estão na API da B3), as pontas sem negócio (definição do retorno), ROA tardios cuja primeira versão só existe "\n'
     '                               "nos metadados da CVM, casos com reapresentação sem ponte ou escopo misto e as janelas com saída depois do fim do "\n'
     '                               "NEFIN, que não publicou safra nova (LEIA_ME da base v14.1)."),',
     '        ("Pendências (v15)", "Ficam fora, com a causa documentada: os eventos não registrados na série B3, as pontas sem negócio além da "\n'
     '                             "rolagem de 3 pregões (definição do retorno), casos com reapresentação sem ponte ou escopo misto, os casos "\n'
     '                             "pendentes da curadoria (data/audits/v15_20261024/c2/casos_pendentes.json) e as janelas com saída depois do "\n'
     '                             "fim do NEFIN (LEIA_ME da base v15)."),'),
    ('        ("Robustez (v12.3 a v14.1)", "Tabelas de robustez em data/audits/estimacao_v14_1_20261019/v14_1:',
     '        ("Robustez (v12.3 a v15)", "Tabelas de robustez em data/audits/estimacao_v15_20261025/v15:'),
]


def main():
    text = SRC.read_text("utf8").replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError(f"trecho encontrado {text.count(old)} vezes: {old[:90]!r}")
        text = text.replace(old, new, 1)
    for left in ("criterios_anteriores", "cenário conjunto"):
        if left in text:
            raise ValueError(f"resto do cenário conjunto no gerador: {left}")
    DST.write_text(text, encoding="utf8", newline="\n")
    print(DST)


if __name__ == "__main__":
    main()
