"""Gera gerar_excel_estudo_v12_1.py a partir do gerador da planilha da v12, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v12_1_20261017/montar_gerador_excel_v12_1.py
O desenho, as abas e a conferência final da aba Base são os da v12 (data/audits/didatico_v12_20261017/gerar_excel_estudo_v12.py). Muda:
- entradas: entrega v12.1, estimação v12.1, trava_v12_1.json (lida por um adaptador para o formato da trava da v12) e resumo_marcas_v12_1.json;
- textos da trava: v12 -> v12.1 (antes eram v11.4 -> v12), com as causas da v12.1;
- colunas novas na aba Base: transicao_ifrs16 e maturity_via_predecessor; cenário sem_maturacao_antecessora;
- Contax 31/12/2019 e Eletropaulo 30/06/2018 descritas pelo que está na base v12.1;
- identidade do emissor (Rumo pelo D1, maturação pela antecessora) e limitações da v12.1.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_20261017/gerar_excel_estudo_v12.py"
DST = ROOT / "data/audits/didatico_v12_1_20261017/gerar_excel_estudo_v12_1.py"

EDITS = [
    ('"""Planilha didática da base v12 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\nExecutar da raiz, depois da preparação v12, da estimação e da trava:\n    python data/audits/didatico_v12_20261017/gerar_excel_estudo_v12.py\nSó lê as saídas oficiais da v12 (data/exports/mestrado_didatico_v12_20261017, data/audits/estimacao_v12_20261017/v12*,\ntrava_v12.json e resumo_marcas_v12.json desta pasta); não muda nada.\nSaída: BASE_ESTUDO_MESTRADO_v12.xlsx na raiz do projeto.',
     '"""Planilha didática da base v12.1 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\nGerado por montar_gerador_excel_v12_1.py a partir do gerador da v12; não editar à mão. Executar da raiz, depois da preparação v12.1, da\nestimação e da trava:\n    python data/audits/didatico_v12_1_20261017/gerar_excel_estudo_v12_1.py\nSó lê as saídas oficiais da v12.1 (data/exports/mestrado_didatico_v12_1_20261017, data/audits/estimacao_v12_1_20261017/v12_1*,\ntrava_v12_1.json e resumo_marcas_v12_1.json desta pasta); não muda nada.\nSaída: BASE_ESTUDO_MESTRADO_v12_1.xlsx na raiz do projeto. Texto original do gerador da v12:'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v12_20261017"', 'BASE = ROOT / "data/exports/mestrado_didatico_v12_1_20261017"'),
    ('EST = ROOT / "data/audits/estimacao_v12_20261017"', 'EST = ROOT / "data/audits/estimacao_v12_1_20261017"'),
    ('AUD = ROOT / "data/audits/didatico_v12_20261017"', 'AUD = ROOT / "data/audits/didatico_v12_1_20261017"'),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12.xlsx"', 'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12_1.xlsx"'),
    ('EST / "v12/dentro_da_amostra.csv"', 'EST / "v12_1/dentro_da_amostra.csv"'),
    ('EST / "v12/fora_da_amostra.csv"', 'EST / "v12_1/fora_da_amostra.csv"'),
    ('EST / "v12_mesma_amostra/comparacao_mesma_amostra.csv"', 'EST / "v12_1_mesma_amostra/comparacao_mesma_amostra.csv"'),
    ('    ("direito_no_preco_minimo_ate_1pp", "Direito no preço mínimo (até 1 pp)", "@"),\n]',
     '    ("direito_no_preco_minimo_ate_1pp", "Direito no preço mínimo (até 1 pp)", "@"),\n'
     '    # v12.1: transição do IFRS 16 e maturação pela antecessora do D1 (não excluem; cada uma tem o seu cenário)\n'
     '    ("transicao_ifrs16", "v12.1: transição do IFRS 16", "@"), ("maturity_via_predecessor", "v12.1: maturação pela antecessora (D1)", "@"),\n]'),
    ('    "e10_limite_superior": "Acrescenta as mesmas subscrições com os direitos pelo preço observado ou a um tique (limite superior; v11.4)",\n}',
     '    "e10_limite_superior": "Acrescenta as mesmas subscrições com os direitos pelo preço observado ou a um tique (limite superior; v11.4)",\n'
     '    "sem_maturacao_antecessora": "Sem contar as formações da antecessora do D1 na maturação da sucessora (Ambev, IMC e AES Tietê; v12.1)",\n}'),
    ('LOCK_CAUSES = {\n    "companhia_nova": "Companhia nova da v12 (new_v12)", "correcao_v12": "Correção de retorno da v12",',
     'LOCK_CAUSES = {\n    "rumo_d1": "Rumo pela identidade do emissor (ALLL3 próprio; RAIL3 desde o próprio ISIN)",\n'
     '    "maturacao_antecessora": "Maturação com as formações da antecessora do D1", "linhagem_somos": "Somos: sucessão de liquidez ABRE11 > SEDU3",\n'
     '    "linhagem_sinqia": "Sinqia: sucessão de liquidez SNSL3M > SQIA3", "contax_tipo": "Contax 31/12/2019: correção de sucessão com direitos",\n'
     '    "insumo_v12_1": "Identificação do arquivo de séries B3 (retorno igual)", "curadoria_cur09": "Alerta de comparabilidade do CUR09 (OGPar 1T14)",\n'
     '    "companhia_nova": "Companhia nova da v12 (new_v12)", "correcao_v12": "Correção de retorno da v12",'),
    ('    lock = json.loads((AUD / "trava_v12.json").read_text("utf8"))\n    marks_summary = json.loads((AUD / "resumo_marcas_v12.json").read_text("utf8"))',
     '    raw = json.loads((AUD / "trava_v12_1.json").read_text("utf8"))\n'
     '    # adaptador: a trava da v12.1 no formato que o resto do gerador lê (linhas_v11_4 = linhas da versão anterior, aqui a v12)\n'
     '    lock = {"linhas_v11_4": raw["linhas"]["v12"], "linhas_v12": raw["linhas"]["v12_1"], "companhias_v11_4": raw["linhas"]["companhias_v12"],\n'
     '            "companhias_v12": raw["linhas"]["companhias_v12_1"], "linhas_novas": {x["cause"]: x["linhas"] for x in raw["linhas_novas"]},\n'
     '            "linhas_que_saem": [dict(x, causa=x["cause"]) for x in raw["linhas_que_saem_lista"]],\n'
     '            "linhas_novas_fora_das_companhias_novas": [dict(x, causa=x["cause"]) for x in raw["linhas_novas_lista"]],\n'
     '            "colunas_com_outra": [], "celulas_alteradas_por_causa": {**raw["celulas_por_causa"], "outra": raw["outra"]}}\n'
     '    marks_summary = json.loads((AUD / "resumo_marcas_v12_1.json").read_text("utf8"))'),
    ('    contax = state[(state.company_id == "BR_CVM_019100") & (state.formation_date == pd.Timestamp("2019-12-31"))]',
     '    contax = state.iloc[0:0]  # v12.1: a Contax 31/12/2019 está na base (contax_tipo), descrita na trava'),
    ('    elet = lock_in_other[lock_in_other.causa == "correcao_v12"]',
     '    elet = pd.DataFrame({"company_id": ["BR_CVM_014176"], "formation_date": ["2018-06-30"]})  # Eletropaulo 30/06/2018, na base desde a v12\n'
     '    elet = elet[[((b.company_id == c) & (pd.to_datetime(b.formation_date).dt.tz_localize(None) == pd.Timestamp(d))).any() for c, d in zip(elet.company_id, elet.formation_date)]]'),
    ('              f"Base didática v12 · {DELIVERY} · universo sem o requisito ex post de cinco anos, correções contábeis da v12, regressoras de mercado "\n              "e retornos ajustados por CAPM e FF3 · painel contábil e formação v12")',
     '              f"Base didática v12.1 · {DELIVERY} · a v12 (universo sem o requisito ex post de cinco anos, correções contábeis, regressoras de mercado "\n'
     '              "e retornos ajustados) com a Rumo pela identidade do emissor, as linhagens da Somos e da Sinqia, a Contax e a maturação pela antecessora "\n'
     '              "do D1 · painel contábil v12 e formação v12.1")'),
    ('        ("Linhas na v11.4 → v12", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v12 → v12.1", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 e v12), cenários com linhas adicionais e trava contra a v11.4"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4, v12 e v12.1), cenários com linhas adicionais e trava contra a v12"),'),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v12_20261017: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_20261017 (v12 e "\n'
     '                    "v12_mesma_amostra). Trava e marcas: data/audits/didatico_v12_20261017 (trava_v12.json, resumo_marcas_v12.json). Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v12_20261017/gerar_excel_estudo_v12.py.", ncols=2, height=48)',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v12_1_20261017: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_1_20261017 (v12_1 e "\n'
     '                    "v12_1_mesma_amostra). Trava e marcas: data/audits/didatico_v12_1_20261017 (trava_v12_1.json, resumo_marcas_v12_1.json). Esta planilha é gerada por "\n'
     '                    "data/audits/didatico_v12_1_20261017/gerar_excel_estudo_v12_1.py.", ncols=2, height=48)'),
    ('    r = section(ws, r, "Mudança em relação à v11.4 (trava)")\n    chg = pd.DataFrame([("Linhas na v11.4", lock["linhas_v11_4"]), ("Linhas que entram", sum(lock_new.values())),',
     '    r = section(ws, r, "Mudança em relação à v12 (trava)")\n    chg = pd.DataFrame([("Linhas na v12", lock["linhas_v11_4"]), ("Linhas que entram", sum(lock_new.values())),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v12", lock["linhas_v12"]),\n                        ("Companhias na v11.4", lock["companhias_v11_4"]), ("Companhias na v12", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v12.1", lock["linhas_v12"]),\n                        ("Companhias na v12", lock["companhias_v11_4"]), ("Companhias na v12.1", lock["companhias_v12"]),'),
    ('    d1_names = " e ".join(dict.fromkeys(names_of.get(c, c) for c in lock_out.loc[lock_out.causa == "d1", "company_id"]))',
     '    d1_names = "Ambev S.A. e IMC na v12, Rumo na v12.1"\n    via_rows = b[b.maturity_via_predecessor]'),
    ('"depois da extinção do emissor fica fora (Smiles S.A., 30/06/2017). Na v12, a decisão D1 ({d1_names}) tira o instrumento "\n'
     '                                  f"das formações anteriores e {br(int((lock_out.causa == \'d1\').sum()))} linhas saem pela maturação. "',
     '"depois da extinção do emissor fica fora (Smiles S.A., 30/06/2017). A decisão D1 ({d1_names}) liga cada período de ticker à sua "\n'
     '                                  f"emissora, pelo ISIN; na v12.1 a maturação da sucessora conta as formações da antecessora (Ambev antiga, IMC Holdings, AES "\n'
     '                                  f"Tietê SA): {br(len(via_rows))} linhas de {br(via_rows.company_id.nunique())} companhias entram só por isso (cenário "\n'
     '                                  f"sem_maturacao_antecessora). Na v12.1 a Rumo usa a ação própria ALLL3 até 2015 e o RAIL3 desde 13/03/2017; o RUMO3 de "\n'
     '                                  f"2015 a 2017 era da Rumo Logística. "'),
    ('    r = title(ws, "Qualidade dos dados", f"Portão de qualidade da entrega: {gate[\'situacao\']} · marcas por linha, sem exclusão da amostra principal · trava contra a v11.4")',
     '    r = title(ws, "Qualidade dos dados", f"Portão de qualidade da entrega: {gate[\'situacao\']} · marcas por linha, sem exclusão da amostra principal · trava contra a v12")'),
    ('    r = section(ws, r, "Cenários com linhas adicionais")',
     '    r = section(ws, r, "Marcas da v12.1")\n'
     '    v121 = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()), s, scen_n(s)) for f, s in\n'
     '                         [("transicao_ifrs16", "sem_transicao_ifrs16"), ("maturity_via_predecessor", "sem_maturacao_antecessora")]],\n'
     '                        columns=["Marca", "Coluna", "Linhas na base", "Empresas na base", "Cenário", "Observações no cenário"])\n'
     '    r = write_table(ws, v121, r, formats={c: "#,##0" for c in ["Linhas na base", "Empresas na base", "Observações no cenário"]}, set_widths=False)\n'
     '    ifrs = marks_summary["v12_1"]["transicao_ifrs16"]\n'
     '    r = para(ws, r, f"transicao_ifrs16: a demonstração da formação e a de 12 meses antes estão em regimes de arrendamento diferentes (adoção do CPC 06 (R2)/IFRS 16 "\n'
     '                    f"por todas as companhias), mesma regra para todas; na formação, {br(ifrs[\'linhas_da_formacao\'])} linhas de {br(ifrs[\'companhias\'])} companhias. "\n'
     '                    "maturity_via_predecessor: a linha só completa as quatro formações anteriores com as da antecessora do D1.", ncols=6, height=45)\n'
     '    r = section(ws, r, "Cenários com linhas adicionais")'),
    ('    r = section(ws, r, "Trava contra a v11.4 (chave empresa × data de formação)")\n    r = para(ws, r, f"v11.4: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12: {br(lock[\'linhas_v12\'])} linhas de "',
     '    r = section(ws, r, "Trava contra a v12 (chave empresa × data de formação)")\n    r = para(ws, r, f"v12: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12.1: {br(lock[\'linhas_v12\'])} linhas de "'),
    ('    r = para(ws, r, f"Entram também as {br(lock_new.get(\'companhia_nova\', 0))} linhas das companhias novas da v12. Linhas que entram fora delas e linhas que saem:", ncols=6)',
     '    r = para(ws, r, "Linhas que entram e linhas que saem:", ncols=6)'),
    ('        ("Eletropaulo 30/06/2018", "Entra na v12 pela correção de retorno documental (correcao_v12)." if len(elet) else\n                                   "Fora por quebra de ajuste sem retorno validado."),\n'
     '        ("Incorporações", "A identidade estrita do emissor é a convenção vigente (D1 na v12); a continuidade econômica aparece só como sensibilidade (Smiles)."),',
     '        ("Eletropaulo 30/06/2018", "Entra na v12 pela correção de retorno documental (correcao_v12)." if len(elet) else\n                                   "Fora por quebra de ajuste sem retorno validado."),\n'
     '        ("Incorporações", "A identidade do emissor é a convenção vigente (D1): cada período de ticker fica com a sua emissora (Ambev, IMC e, na v12.1, Rumo). "\n'
     '                          f"Na v12.1 a maturação conta as formações da antecessora ({br(len(via_rows))} linhas; cenário sem_maturacao_antecessora); a Rumo Logística "\n'
     '                          "(antecessora da Rumo S.A. de 2015 a 2017) não está no painel contábil e fica para uma rodada contábil nova. A continuidade econômica "\n'
     '                          "no retorno continua só como sensibilidade (Smiles)."),\n'
     '        ("Transição do IFRS 16", f"Em {br(int(b.transicao_ifrs16.sum()))} linhas o ativo médio e o ativo de 12 meses antes misturam o regime de arrendamento "\n'
     '                                 "anterior e o do IFRS 16 (todas as companhias, 2019 e alguns exercícios não civis em 2020); o efeito de data absorve o que é "\n'
     '                                 "comum; cenário sem_transicao_ifrs16."),\n'
     '        ("Contax 31/12/2019", "Entra na v12.1 pela correção de sucessão com direitos (LIQO3 > ATMP3 mais os direitos LIQO1 no preço mínimo); "\n'
     '                              "as duas pontas são de lote fora do padrão (BDI 07); marca direito_no_preco_minimo_ate_1pp."),'),
]


def main():
    text = SRC.read_text("utf8")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"trecho encontrado {text.count(old)} vezes: {old[:90]!r}")
        text = text.replace(old, new, 1)
    DST.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), len(EDITS), "substituições")


if __name__ == "__main__":
    main()
