"""Gera gerar_excel_estudo_v13.py a partir do gerador da planilha da v12.3, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v13_20261018/montar_gerador_excel_v13.py
O desenho, as abas e a conferência final da aba Base são os da v12.3 (data/audits/didatico_v12_3_20261018/gerar_excel_estudo_v12_3.py).
A v12.4 não teve planilha própria; a planilha da v13 descreve as duas revisões. Muda:
- entradas: entrega v13, estimação v13 (grade principal) e trava_v13.json (formato novo: linhas novas por causa, células por causa);
- textos da trava: contra a v12.4, com as causas da v13;
- colunas novas na aba Base: preco_bruto_abaixo_1, entry/exit_traded_b3_3m e beta_months_predecessor;
- limitações: pontas e barras comprovadas pela B3 (v12.4 e v13), painel contábil v13 (waiver, invariância do DFC, correções documentais)
  e pendências que permanecem.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_3_20261018/gerar_excel_estudo_v12_3.py"
DST = ROOT / "data/audits/didatico_v13_20261018/gerar_excel_estudo_v13.py"

EDITS = [
    ('DELIVERY = "18/10/2026"', 'DELIVERY = "19/10/2026"'),
    ('"""Planilha didática da base v12.3 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v12_3_20261018/montar_gerador_excel_v12_3.py a partir do gerador da v12.2; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v12_3_20261018, data/audits/estimacao_v12_3_20261018/v12_3* (grade principal), trava_v12_3.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v12_3.xlsx. Texto do gerador da v12.2: Gerado a partir do gerador da v12.1.\n',
     '"""Planilha didática da base v13 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v13_20261018/montar_gerador_excel_v13.py a partir do gerador da v12.3; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v13_20261018, data/audits/estimacao_v13_20261018/v13* (grade principal), trava_v13.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v13.xlsx. Texto do gerador da v12.3: Gerado a partir do gerador da v12.2.\n'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v12_3_20261018"', 'BASE = ROOT / "data/exports/mestrado_didatico_v13_20261018"'),
    ('EST = ROOT / "data/audits/estimacao_v12_3_20261018"', 'EST = ROOT / "data/audits/estimacao_v13_20261018"'),
    ('AUD = ROOT / "data/audits/didatico_v12_3_20261018"', 'AUD = ROOT / "data/audits/didatico_v13_20261018"'),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12_3.xlsx"', 'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v13.xlsx"'),
    ('    ("capitalizacao_restrita", "v12.3: valor de mercado restrito", "@"), ("evento_societario_sem_alerta", "v12.3: evento societário sem alerta", "@"),\n]',
     '    ("capitalizacao_restrita", "v12.3: valor de mercado restrito", "@"), ("evento_societario_sem_alerta", "v12.3: evento societário sem alerta", "@"),\n'
     '    # v12.4: preço bruto da COTAHIST, pontas comprovadas pela B3 e meses do antecessor no beta\n'
     '    ("preco_bruto_abaixo_1", "v12.4: preço bruto abaixo de R$ 1", "@"), ("entry_traded_b3_3m", "v12.4: entrada comprovada pela B3", "@"),\n'
     '    ("exit_traded_b3_3m", "v12.4: saída comprovada pela B3", "@"), ("beta_months_predecessor", "v12.4: meses do antecessor no beta", "0"),\n]'),
    ('    "sinais_mercado_v12_2": "Sinais de mercado com as correções de eventos (momento, betas, retornos ajustados)",\n',
     '    "sinais_mercado_v12_2": "Sinais de mercado com as correções de eventos (momento, betas, retornos ajustados)",\n'
     '    "sinais_de_mercado_v13": "Sinais de mercado: barras mensais comprovadas pela B3 e betas das companhias com painel novo",\n'
     '    "limites_de_winsorizacao_por_data": "Cópias winsorizadas (limites de cada data com valores e conjuntos novos)",\n'
     '    "conjuntos_e_contagens": "Conjuntos (complete_*) e contagens por companhia", "painel_contabil_v13": "Mudança documentada no painel contábil v13",\n'
     '    "controles_v9": "Controles v9 (BrasilAgro, Fleury, Vittia: evidência documental e código vigente)", "waiver": "Operando reapresentado aceito (waiver)",\n'
     '    "controles_v9+controles_v9+waiver": "Controles v9 e waiver (BrasilAgro)", "metadados_v5": "Datas de janela corrigidas (Camil, Jalles)",\n'
     '    "invariancia_dfc": "Totais do DFC comparáveis entre métodos (Allpark, Auren)",\n'),
    ('    inside = main_grid(pd.read_csv(EST / "v12_3/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v12_3/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v12_3_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v12_3.json").read_text("utf8"))',
     '    inside = main_grid(pd.read_csv(EST / "v13/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v13/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v13_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v13.json").read_text("utf8"))\n'
     '    cells13 = pd.read_csv(AUD / "trava_v13_diferencas.csv").groupby("causa")["celulas"].sum().to_dict()'),
    ('    lock = {"linhas_v11_4": raw2["linhas"], "linhas_v12": raw2["linhas"], "companhias_v11_4": raw2["companhias"], "companhias_v12": raw2["companhias"],\n'
     '            "linhas_novas": {}, "linhas_que_saem": [], "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": raw2["outra"],\n'
     '            "celulas_alteradas_por_causa": {**raw2["celulas_por_causa"], "outra": len(raw2["outra"])}}',
     '    # v13: a trava v12.4 -> v13 no formato que o resto do gerador lê (linhas_v11_4 = versão anterior, aqui a v12.4)\n'
     '    lock = {"linhas_v11_4": raw2["linhas"]["v12_4"], "linhas_v12": raw2["linhas"]["v13"], "companhias_v11_4": raw2["companhias"]["v12_4"],\n'
     '            "companhias_v12": raw2["companhias"]["v13"], "linhas_novas": raw2["novas_por_causa"], "linhas_que_saem": [],\n'
     '            "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": raw2["colunas_fora_do_permitido"],\n'
     '            "celulas_alteradas_por_causa": {**cells13, "outra": int(cells13.get("outra", 0)) + raw2["linhas_sem_causa"]}}'),
    ('              f"Base didática v12.3 · {DELIVERY} · a v12.2 com a capitalização do FF3 corrigida (escala, direitos econômicos das ON, restrições "\n'
     '              "com evidência), o B/M nulo com patrimônio <= 0 e o setor por predominância; núcleo básico e ampliado idêntico ao da v12.2 · painel contábil v12 e formação v12.3")',
     '              f"Base didática v13 · {DELIVERY} · a v12.3 com as perdas evitáveis corrigidas: pontas e barras mensais comprovadas pela B3 (v12.4) e "\n'
     '              "FCO, lucro, ROA e crescimento recuperados por evidência documental no painel contábil v13 · painel contábil v13 e formação v13")'),
    ('        ("Linhas na v12.2 → v12.3", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v12.4 → v13", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v12.3), cenários com linhas adicionais e trava contra a v12.2"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v12.4), cenários com linhas adicionais e trava contra a v12.4"),'),
    ('    r = section(ws, r, "Mudança em relação à v12.2 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v12.2", lock["linhas_v11_4"]),',
     '    r = section(ws, r, "Mudança em relação à v12.4 (trava)")\n'
     '    chg = pd.DataFrame([("Linhas na v12.4", lock["linhas_v11_4"]),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v12.3", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12.2", lock["companhias_v11_4"]), ("Companhias na v12.3", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v13", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12.4", lock["companhias_v11_4"]), ("Companhias na v13", lock["companhias_v12"]),'),
    ('trava contra a v12.2")', 'trava contra a v12.4")'),
    ('    r = section(ws, r, "Trava contra a v12.2 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12.2: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12.3: {br(lock[\'linhas_v12\'])} linhas de "',
     '    r = section(ws, r, "Trava contra a v12.4 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12.4: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v13: {br(lock[\'linhas_v12\'])} linhas de "'),
    ('    r = para(ws, r, "Nenhuma linha entra ou sai. Os retornos, os fundamentos dos modelos básico e ampliado e suas cópias winsorizadas, os sinais de mercado "\n'
     '                    "e as marcas e cenários anteriores são idênticos aos da v12.2; só mudam o valor de mercado corrigido ou restrito, o B/M (nulo com "\n'
     '                    "patrimônio <= 0), o conjunto mercado e o setor das 6 companhias reclassificadas por predominância.", ncols=6, height=44)',
     '    r = para(ws, r, "Nenhuma linha sai. As linhas novas têm causa contábil provada no comparador do painel v13 × v12 ou entram por maturação "\n'
     '                    "(formações anteriores recuperadas completam o histórico mínimo); a disponibilidade de cada regressora recuperada é conferida "\n'
     '                    "(mudancas_de_conjunto_v13.csv). Nas linhas comuns, os retornos são idênticos e os fundamentos só mudam nas companhias documentadas.", ncols=6, height=44)'),
    ('        ("Robustez (v12.3)", ',
     '        ("Pontas e barras pela B3 (v12.4 e v13)", "O Yahoo divide os volumes antigos pelos grupamentos posteriores e arredonda a zero (PDG); "\n'
     '                                                "uma ponta do retorno (v12.4) e uma barra mensal do momento e do beta (v13) contam como negociadas "\n'
     '                                                "também com negócio do papel na B3 no pregão. O preço continua o ajustado do Yahoo."),\n'
     '        ("Painel contábil v13", "Totais do DFC comparáveis entre os métodos direto e indireto (salvo 13 escopos com totais divergentes); "\n'
     '                                "operando reapresentado aceito quando todos os operandos são posteriores (decisão do pesquisador; algumas células "\n'
     '                                "passam a NA por rotas divergentes, nenhuma regressora da base); datas e valores corrigidos por evidência "\n'
     '                                "documental (Camil, Jalles, BrasilAgro, PetroRecôncavo) e controles do balanço pelo código vigente (Fleury, Vittia)."),\n'
     '        ("Pendências (v13)", "Ficam fora, com a causa documentada: Sinqia 03/2022 (sem total do FCO no ITR), ROA tardios cuja primeira "\n'
     '                             "versão só existe nos metadados da CVM, casos com reapresentação sem ponte ou escopo misto e as janelas com saída "\n'
     '                             "depois do fim do NEFIN (LEIA_ME da base v13)."),\n'
     '        ("Robustez (v12.3)", '),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v12_3_20261018: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_3_20261018 (v12_3, com "\n                    "as dimensões winsorizacao e variante, e v12_3_mesma_amostra). Trava e análises: data/audits/didatico_v12_3_20261018 (trava_v12_3.json, "\n                    "capitalizacao, setor_predominancia). Esta planilha é gerada por data/audits/didatico_v12_3_20261018/gerar_excel_estudo_v12_3.py.", ncols=2, height=48)',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v13_20261018: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V13.md. Estimação: "\n                    "data/audits/estimacao_v13_20261018 (v13, com as dimensões winsorizacao e variante, e v13_mesma_amostra). Trava e análises: "\n                    "data/audits/didatico_v13_20261018 (trava_v13.json, mudancas_de_linhas_v13.csv, mudancas_de_conjunto_v13.csv). Painel contábil: "\n                    "data/audits/v13_20261018. Esta planilha é gerada por data/audits/didatico_v13_20261018/gerar_excel_estudo_v13.py.", ncols=2, height=60)'),
    ('        ("Robustez (v12.3)", "Tabelas de robustez em data/audits/estimacao_v12_3_20261018/v12_3: ',
     '        ("Robustez (v12.3 a v13)", "Tabelas de robustez em data/audits/estimacao_v13_20261018/v13: '),
]


def main():
    text = SRC.read_text("utf8")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"trecho encontrado {text.count(old)} vezes: {old[:90]}")
        text = text.replace(old, new, 1)
    DST.write_text(text, encoding="utf8")
    print(DST)


if __name__ == "__main__":
    main()
