"""Gera gerar_excel_estudo_v12_2.py a partir do gerador da planilha da v12.1, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v12_2_20261017/montar_gerador_excel_v12_2.py
O desenho, as abas e a conferência final da aba Base são os da v12.1 (data/audits/didatico_v12_1_20261017/gerar_excel_estudo_v12_1.py). Muda:
- entradas: entrega v12.2, estimação v12.2 e trava_v12_2.json (mesmas linhas; lida por um adaptador); o resumo das marcas continua o da v12.1;
- textos da trava: v12.1 -> v12.2, com as causas da v12.2 e a frase de que nenhuma linha entra ou sai;
- colunas novas na aba Base: sinal_mercado_ajustado, capitalizacao_pos_documento e prior_eligible_formations;
- limitações: sinais de mercado, capitalização e históricos curtos da v12.2.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_1_20261017/gerar_excel_estudo_v12_1.py"
DST = ROOT / "data/audits/didatico_v12_2_20261017/gerar_excel_estudo_v12_2.py"

EDITS = [
    ('"""Planilha didática da base v12.1 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\nGerado por montar_gerador_excel_v12_1.py a partir do gerador da v12; não editar à mão.',
     '"""Planilha didática da base v12.2 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v12_2_20261017/montar_gerador_excel_v12_2.py a partir do gerador da v12.1; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v12_2_20261017, data/audits/estimacao_v12_2_20261017/v12_2*, trava_v12_2.json; saída BASE_ESTUDO_MESTRADO_v12_2.xlsx.\n'
     'Texto do gerador da v12.1:'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v12_1_20261017"', 'BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017"'),
    ('EST = ROOT / "data/audits/estimacao_v12_1_20261017"', 'EST = ROOT / "data/audits/estimacao_v12_2_20261017"'),
    ('AUD = ROOT / "data/audits/didatico_v12_1_20261017"', 'AUD = ROOT / "data/audits/didatico_v12_2_20261017"'),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12_1.xlsx"', 'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12_2.xlsx"'),
    ('EST / "v12_1/dentro_da_amostra.csv"', 'EST / "v12_2/dentro_da_amostra.csv"'),
    ('EST / "v12_1/fora_da_amostra.csv"', 'EST / "v12_2/fora_da_amostra.csv"'),
    ('EST / "v12_1_mesma_amostra/comparacao_mesma_amostra.csv"', 'EST / "v12_2_mesma_amostra/comparacao_mesma_amostra.csv"'),
    ('    ("transicao_ifrs16", "v12.1: transição do IFRS 16", "@"), ("maturity_via_predecessor", "v12.1: maturação pela antecessora (D1)", "@"),',
     '    ("transicao_ifrs16", "v12.1: transição do IFRS 16", "@"), ("maturity_via_predecessor", "v12.1: maturação pela antecessora (D1)", "@"),\n'
     '    # v12.2: sinais de mercado ajustados pelas correções de eventos, capitalização posterior ao documento e histórico ex ante\n'
     '    ("sinal_mercado_ajustado", "v12.2: sinal de mercado ajustado", "@"), ("capitalizacao_pos_documento", "v12.2: capitalização posterior ao documento", "@"),\n'
     '    ("prior_eligible_formations", "Formações anteriores elegíveis na data (ex ante)", "0"),'),
    ('    "insumo_v12_1": "Identificação do arquivo de séries B3 (retorno igual)",',
     '    "sinais_mercado_v12_2": "Sinais de mercado com as correções de eventos (momento, betas, retornos ajustados)",\n'
     '    "insumo_formacao_v12_2": "Identificação do arquivo da formação v12.2 (retorno igual)", "capitalizacao_copel": "Capitalização da Copel 31/03/2026 corrigida",\n'
     '    "insumo_v12_1": "Identificação do arquivo de séries B3 (retorno igual)",'),
    ('    raw = json.loads((AUD / "trava_v12_1.json").read_text("utf8"))\n',
     '    raw2 = json.loads((AUD / "trava_v12_2.json").read_text("utf8"))\n'
     '    raw = json.loads((ROOT / "data/audits/didatico_v12_1_20261017/trava_v12_1.json").read_text("utf8"))\n'),
    ('    lock = {"linhas_v11_4": raw["linhas"]["v12"], "linhas_v12": raw["linhas"]["v12_1"], "companhias_v11_4": raw["linhas"]["companhias_v12"],\n'
     '            "companhias_v12": raw["linhas"]["companhias_v12_1"], "linhas_novas": {x["cause"]: x["linhas"] for x in raw["linhas_novas"]},\n'
     '            "linhas_que_saem": [dict(x, causa=x["cause"]) for x in raw["linhas_que_saem_lista"]],\n'
     '            "linhas_novas_fora_das_companhias_novas": [dict(x, causa=x["cause"]) for x in raw["linhas_novas_lista"]],\n'
     '            "colunas_com_outra": [], "celulas_alteradas_por_causa": {**raw["celulas_por_causa"], "outra": raw["outra"]}}\n'
     '    marks_summary = json.loads((AUD / "resumo_marcas_v12_1.json").read_text("utf8"))',
     '    # adaptador: a trava v12.1 -> v12.2 (mesmas linhas) no formato que o resto do gerador lê (linhas_v11_4 = versão anterior, aqui a v12.1)\n'
     '    lock = {"linhas_v11_4": raw2["linhas"], "linhas_v12": raw2["linhas"], "companhias_v11_4": raw2["companhias"], "companhias_v12": raw2["companhias"],\n'
     '            "linhas_novas": {}, "linhas_que_saem": [], "linhas_novas_fora_das_companhias_novas": [], "colunas_com_outra": raw2["outra"],\n'
     '            "celulas_alteradas_por_causa": {**raw2["celulas_por_causa"], "outra": len(raw2["outra"])}}\n'
     '    marks_summary = json.loads((ROOT / "data/audits/didatico_v12_1_20261017/resumo_marcas_v12_1.json").read_text("utf8"))'),
    ('              f"Base didática v12.1 · {DELIVERY} · a v12 (universo sem o requisito ex post de cinco anos, correções contábeis, regressoras de mercado "\n'
     '              "e retornos ajustados) com a Rumo pela identidade do emissor, as linhagens da Somos e da Sinqia, a Contax e a maturação pela antecessora "\n'
     '              "do D1 · painel contábil v12 e formação v12.1")',
     '              f"Base didática v12.2 · {DELIVERY} · a v12.1 com as correções de eventos propagadas ao momento e aos betas, a capitalização "\n'
     '              "da Copel corrigida e a contagem ex ante do histórico; núcleo básico e ampliado idêntico ao da v12.1 · painel contábil v12 e formação v12.2")'),
    ('        ("Linhas na v12 → v12.1", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v12.1 → v12.2", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4, v12 e v12.1), cenários com linhas adicionais e trava contra a v12"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v12.2), cenários com linhas adicionais e trava contra a v12.1"),'),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v12_1_20261017: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_1_20261017 (v12_1 e "\n'
     '                    "v12_1_mesma_amostra). Trava e marcas: data/audits/didatico_v12_1_20261017 (trava_v12_1.json, resumo_marcas_v12_1.json). Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v12_1_20261017/gerar_excel_estudo_v12_1.py.", ncols=2, height=48)',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v12_2_20261017: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_2_20261017 (v12_2 e "\n'
     '                    "v12_2_mesma_amostra). Trava e análises: data/audits/didatico_v12_2_20261017 (trava_v12_2.json, ff3_capitalizacao, historico_curto). "\n'
     '                    "Esta planilha é gerada por data/audits/didatico_v12_2_20261017/gerar_excel_estudo_v12_2.py.", ncols=2, height=48)'),
    ('    r = section(ws, r, "Mudança em relação à v12 (trava)")\n    chg = pd.DataFrame([("Linhas na v12", lock["linhas_v11_4"]),',
     '    r = section(ws, r, "Mudança em relação à v12.1 (trava)")\n    chg = pd.DataFrame([("Linhas na v12.1", lock["linhas_v11_4"]),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v12.1", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12", lock["companhias_v11_4"]), ("Companhias na v12.1", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v12.2", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12.1", lock["companhias_v11_4"]), ("Companhias na v12.2", lock["companhias_v12"]),'),
    ('sem exclusão da amostra principal · trava contra a v12")', 'sem exclusão da amostra principal · trava contra a v12.1")'),
    ('    r = section(ws, r, "Trava contra a v12 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12.1: {br(lock[\'linhas_v12\'])} linhas de "',
     '    r = section(ws, r, "Trava contra a v12.1 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12.2: {br(lock[\'linhas_v12\'])} linhas de "'),
    ('    moves = pd.concat([\n        lock_in_other.assign(mov="entra"),\n        lock_out.assign(mov="sai"),\n    ], ignore_index=True)\n'
     '    moves = moves.assign(empresa=moves.company_id.map(names_of), data=pd.to_datetime(moves.formation_date), causa=moves.causa.map(LOCK_CAUSES).fillna(moves.causa),\n'
     '                         motivo=moves.get("primary_exclusion").map(FILTER_LABELS) if "primary_exclusion" in moves else None)\n'
     '    moves = moves[["mov", "empresa", "company_id", "data", "causa", "motivo"]]\n'
     '    moves.columns = ["Movimento", "Empresa", "Código interno", "Data de formação", "Causa", "Motivo da saída"]\n'
     '    r = para(ws, r, "Linhas que entram e linhas que saem:", ncols=6)\n'
     '    r = write_table(ws, moves, r, formats={"Data de formação": "dd/mm/yyyy"}, set_widths=False, wrap_cols=("Causa", "Motivo da saída"))',
     '    r = para(ws, r, "Nenhuma linha entra ou sai. Todas as colunas do núcleo (retornos, fundamentos e suas cópias winsorizadas, marcas e cenários "\n'
     '                    "anteriores) são idênticas às da v12.1; só mudam as colunas do conjunto de mercado e o valor de mercado da Copel em 31/03/2026.", ncols=6, height=32)'),
    ('                              "as duas pontas são de lote fora do padrão (BDI 07); marca direito_no_preco_minimo_ate_1pp."),',
     '                              "as duas pontas são de lote fora do padrão (BDI 07); marca direito_no_preco_minimo_ate_1pp."),\n'
     '        ("Sinais de mercado (v12.2)", f"Momento e betas usam a série mensal com as correções de eventos: meses da série B3 quando o Yahoo diverge "\n'
     '                                      f"mais de 5 pp e meses de janelas corrigidas sem reconstrução fora do beta. {br(int(b.sinal_mercado_ajustado.sum()))} linhas "\n'
     '                                      f"têm o sinal ajustado; {br(int((b.mom_adjustment == \'restrito\').sum()))} ficam sem momento. Meses anteriores a 2010 "\n'
     '                                      "não têm série B3 de referência. Cenário sem_sinal_mercado_ajustado."),\n'
     '        ("Capitalização (v12.2)", "As 7 diferenças entre o FF3 e os documentos da CVM foram conciliadas: 5 explicadas por eventos posteriores ao "\n'
     '                                  "documento, 1 sem efeito e 1 corrigida (Copel 31/03/2026, dupla contagem das PN convertidas). A sensibilidade "\n'
     '                                  "da regressão muda o t de ln_me e B/M só na terceira casa; cenário sem_capitalizacao_pos_documento."),\n'
     '        ("Históricos curtos", f"A regra exige 4 formações anteriores elegíveis (conhecidas na formação), não um número de observações finais: "\n'
     '                              f"{br(int((b.groupby(\'company_id\').size() < 20).sum()))} companhias têm menos de 20 linhas e "\n'
     '                              f"{br(int((b.groupby(\'company_id\').size() < 8).sum()))} menos de 8. O mínimo ex post é só sensibilidade descritiva; na previsão "\n'
     '                              "o mínimo é contado com o histórico conhecido em cada data (prior_eligible_formations e o treino conhecido)."),'),
]


def main():
    text = SRC.read_text("utf8")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"trecho encontrado {text.count(old)} vezes: {old[:100]!r}")
        text = text.replace(old, new, 1)
    DST.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), len(EDITS), "substituições")


if __name__ == "__main__":
    main()
