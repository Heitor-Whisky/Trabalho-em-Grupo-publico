"""Gera gerar_excel_estudo_v12_3.py a partir do gerador da planilha da v12.2, por substituições conferidas (cada trecho uma vez).

Executar da raiz: python data/audits/didatico_v12_3_20261018/montar_gerador_excel_v12_3.py
O desenho, as abas e a conferência final da aba Base são os da v12.2 (data/audits/didatico_v12_2_20261017/gerar_excel_estudo_v12_2.py). Muda:
- entradas: entrega v12.3, estimação v12.3 (só a grade principal: winsorização 1%/99% e variante base; as outras ficam nos CSV) e
  trava_v12_3.json (mesmas linhas, mesmo formato da v12.2);
- textos da trava: v12.2 -> v12.3, com as causas da v12.3;
- colunas novas na aba Base: capitalizacao_direitos_economicos e capitalizacao_corrigida;
- limitações: capitalização, B/M com patrimônio <= 0 e setor por predominância da v12.3, e onde estão as tabelas de robustez.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_2_20261017/gerar_excel_estudo_v12_2.py"
DST = ROOT / "data/audits/didatico_v12_3_20261018/gerar_excel_estudo_v12_3.py"

EDITS = [
    ('DELIVERY = "17/10/2026"', 'DELIVERY = "18/10/2026"'),  # achado R8 da auditoria independente da v12.3
    ('"""Planilha didática da base v12.2 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v12_2_20261017/montar_gerador_excel_v12_2.py a partir do gerador da v12.1; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v12_2_20261017, data/audits/estimacao_v12_2_20261017/v12_2*, trava_v12_2.json; saída BASE_ESTUDO_MESTRADO_v12_2.xlsx.\n',
     '"""Planilha didática da base v12.3 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).\n\n'
     'Gerado por data/audits/didatico_v12_3_20261018/montar_gerador_excel_v12_3.py a partir do gerador da v12.2; não editar à mão. Entradas:\n'
     'data/exports/mestrado_didatico_v12_3_20261018, data/audits/estimacao_v12_3_20261018/v12_3* (grade principal), trava_v12_3.json; saída\n'
     'BASE_ESTUDO_MESTRADO_v12_3.xlsx. Texto do gerador da v12.2: Gerado a partir do gerador da v12.1.\n'),
    ('BASE = ROOT / "data/exports/mestrado_didatico_v12_2_20261017"', 'BASE = ROOT / "data/exports/mestrado_didatico_v12_3_20261018"'),
    ('EST = ROOT / "data/audits/estimacao_v12_2_20261017"', 'EST = ROOT / "data/audits/estimacao_v12_3_20261018"'),
    ('AUD = ROOT / "data/audits/didatico_v12_2_20261017"', 'AUD = ROOT / "data/audits/didatico_v12_3_20261018"'),
    ('OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12_2.xlsx"', 'OUT = ROOT / "BASE_ESTUDO_MESTRADO_v12_3.xlsx"'),
    ('    ("prior_eligible_formations", "Formações anteriores elegíveis na data (ex ante)", "0"),\n]',
     '    ("prior_eligible_formations", "Formações anteriores elegíveis na data (ex ante)", "0"),\n'
     '    # v12.3: capitalização corrigida do FF3\n'
     '    ("capitalizacao_direitos_economicos", "v12.3: ON pela razão de direitos econômicos", "@"), ("capitalizacao_corrigida", "v12.3: capitalização corrigida", "@"),\n'
     '    ("capitalizacao_restrita", "v12.3: valor de mercado restrito", "@"), ("evento_societario_sem_alerta", "v12.3: evento societário sem alerta", "@"),\n]'),
    ('    "sem_maturacao_antecessora": "Sem contar as formações da antecessora do D1 na maturação da sucessora (Ambev, IMC e AES Tietê; v12.1)",',
     '    "sem_maturacao_antecessora": "Sem contar as formações da antecessora do D1 na maturação da sucessora (Ambev, IMC e AES Tietê; v12.1)",\n'
     '    "bm_com_pl_negativo": "B/M também com patrimônio <= 0, como na v12.2 (a principal da v12.3 deixa o B/M nulo; só o conjunto mercado muda)",'),
    ('    "sinais_mercado_v12_2": "Sinais de mercado com as correções de eventos (momento, betas, retornos ajustados)",',
     '    "capitalizacao_v12_3": "Valor de mercado corrigido ou restrito (capitalização da v12.3)", "bm_pl_nao_positivo_ou_capitalizacao": "B/M nulo com patrimônio <= 0 ou capitalização corrigida",\n'
     '    "limites_bm_por_data": "Cópias winsorizadas do B/M (limites de cada data com a população nova)", "conjunto_mercado": "Conjunto mercado (B/M nulo ou capitalização restrita)",\n'
     '    "setor_por_predominancia": "Setor por predominância de segmento (emissores sem setor principal)", "insumo_formacao_v12_3": "Identificação do arquivo da formação v12.3 (retorno igual)",\n'
     '    "sinais_mercado_v12_2": "Sinais de mercado com as correções de eventos (momento, betas, retornos ajustados)",'),
    ('    inside = pd.read_csv(EST / "v12_2/dentro_da_amostra.csv")\n'
     '    outside = pd.read_csv(EST / "v12_2/fora_da_amostra.csv")\n'
     '    same = pd.read_csv(EST / "v12_2_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v12_2.json").read_text("utf8"))',
     '    main_grid = lambda t: t[(t.winsorizacao == "1_99") & (t.variante == "base")].drop(columns=["winsorizacao", "variante"])  # v12.3: grade principal\n'
     '    inside = main_grid(pd.read_csv(EST / "v12_3/dentro_da_amostra.csv"))\n'
     '    outside = main_grid(pd.read_csv(EST / "v12_3/fora_da_amostra.csv"))\n'
     '    same = pd.read_csv(EST / "v12_3_mesma_amostra/comparacao_mesma_amostra.csv")\n'
     '    raw2 = json.loads((AUD / "trava_v12_3.json").read_text("utf8"))'),
    ('              f"Base didática v12.2 · {DELIVERY} · a v12.1 com as correções de eventos propagadas ao momento e aos betas, a capitalização "\n'
     '              "da Copel corrigida e a contagem ex ante do histórico; núcleo básico e ampliado idêntico ao da v12.1 · painel contábil v12 e formação v12.2")',
     '              f"Base didática v12.3 · {DELIVERY} · a v12.2 com a capitalização do FF3 corrigida (escala, direitos econômicos das ON, restrições "\n'
     '              "com evidência), o B/M nulo com patrimônio <= 0 e o setor por predominância; núcleo básico e ampliado idêntico ao da v12.2 · painel contábil v12 e formação v12.3")'),
    ('        ("Linhas na v12.1 → v12.2", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),',
     '        ("Linhas na v12.2 → v12.3", f"{br(lock[\'linhas_v11_4\'])} → {br(lock[\'linhas_v12\'])}"),'),
    ('        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v12.2), cenários com linhas adicionais e trava contra a v12.1"),',
     '        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v12.3), cenários com linhas adicionais e trava contra a v12.2"),'),
    ('    r = para(ws, r, "data/exports/mestrado_didatico_v12_2_20261017: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_2_20261017 (v12_2 e "\n'
     '                    "v12_2_mesma_amostra). Trava e análises: data/audits/didatico_v12_2_20261017 (trava_v12_2.json, ff3_capitalizacao, historico_curto). "\n'
     '                    "Esta planilha é gerada por data/audits/didatico_v12_2_20261017/gerar_excel_estudo_v12_2.py.", ncols=2, height=48)',
     '    r = para(ws, r, "data/exports/mestrado_didatico_v12_3_20261018: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "\n'
     '                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json. Estimação: data/audits/estimacao_v12_3_20261018 (v12_3, com "\n'
     '                    "as dimensões winsorizacao e variante, e v12_3_mesma_amostra). Trava e análises: data/audits/didatico_v12_3_20261018 (trava_v12_3.json, "\n'
     '                    "capitalizacao, setor_predominancia). Esta planilha é gerada por data/audits/didatico_v12_3_20261018/gerar_excel_estudo_v12_3.py.", ncols=2, height=48)'),
    ('    r = section(ws, r, "Mudança em relação à v12.1 (trava)")\n    chg = pd.DataFrame([("Linhas na v12.1", lock["linhas_v11_4"]),',
     '    r = section(ws, r, "Mudança em relação à v12.2 (trava)")\n    chg = pd.DataFrame([("Linhas na v12.2", lock["linhas_v11_4"]),'),
    ('                        ("Linhas que saem", len(lock_out)), ("Linhas na v12.2", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12.1", lock["companhias_v11_4"]), ("Companhias na v12.2", lock["companhias_v12"]),',
     '                        ("Linhas que saem", len(lock_out)), ("Linhas na v12.3", lock["linhas_v12"]),\n'
     '                        ("Companhias na v12.2", lock["companhias_v11_4"]), ("Companhias na v12.3", lock["companhias_v12"]),'),
    ('sem exclusão da amostra principal · trava contra a v12.1")', 'sem exclusão da amostra principal · trava contra a v12.2")'),
    ('    r = section(ws, r, "Trava contra a v12.1 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12.2: {br(lock[\'linhas_v12\'])} linhas de "',
     '    r = section(ws, r, "Trava contra a v12.2 (chave empresa × data de formação)")\n'
     '    r = para(ws, r, f"v12.2: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v12.3: {br(lock[\'linhas_v12\'])} linhas de "'),
    ('    r = para(ws, r, "Nenhuma linha entra ou sai. Todas as colunas do núcleo (retornos, fundamentos e suas cópias winsorizadas, marcas e cenários "\n'
     '                    "anteriores) são idênticas às da v12.1; só mudam as colunas do conjunto de mercado e o valor de mercado da Copel em 31/03/2026.", ncols=6, height=32)',
     '    r = para(ws, r, "Nenhuma linha entra ou sai. Os retornos, os fundamentos dos modelos básico e ampliado e suas cópias winsorizadas, os sinais de mercado "\n'
     '                    "e as marcas e cenários anteriores são idênticos aos da v12.2; só mudam o valor de mercado corrigido ou restrito, o B/M (nulo com "\n'
     '                    "patrimônio <= 0), o conjunto mercado e o setor das 6 companhias reclassificadas por predominância.", ncols=6, height=44)'),
    ('        ("Históricos curtos", f"A regra exige 4 formações anteriores elegíveis',
     '        ("Capitalização (v12.3)", f"O detector sistemático achou erros de quantidade de ações no FF3: {br(int(b.capitalizacao_corrigida.sum()))} linhas corrigidas "\n'
     '                                  "por potência de 10 ou pela unit da Iguatemi (CSN Mineração 03/2026, Iguatemi 2021-2022 e outras) e 14 com valor de mercado restrito (saltos que revertem "\n'
     '                                  "com quantidade sem evento ou preço repetido de classe ilíquida, e casos examinados). Escolha metodológica: as ON de Gol (1/35), "\n'
     '                                  f"Azul (1/75) e Track & Field (1/10) pela razão de direitos econômicos ({br(int(b.capitalizacao_direitos_economicos.sum()))} linhas); "\n'
     '                                  "a convenção do FF3 é a variante convencao_ff3 da estimação."),\n'
     '        ("B/M com patrimônio <= 0 (v12.3)", "Decisão do pesquisador: B/M nulo com patrimônio menor ou igual a zero (Fama-French); essas linhas saem só do "\n'
     '                                           "conjunto mercado. A variante bm_com_pl_negativo da estimação mantém o patrimônio negativo, como na v12.2."),\n'
     '        ("Setor por predominância (v12.3)", "Os emissores sem setor principal no cadastro passam ao setor do segmento com mais de 50% da receita líquida nas "\n'
     '                                            "demonstrações anuais: São Carlos e BR Properties (imobiliário), CSU (informática), Dexxos (química), Atom (educação) e "\n'
     '                                            "Embpar até 09/2023 (comércio). OSX, GPS e RJ Capital continuam sem setor principal."),\n'
     '        ("Robustez (v12.3)", "Tabelas de robustez em data/audits/estimacao_v12_3_20261018/v12_3: winsorização 2,5%/97,5%, sem papéis abaixo de R$ 1, "\n'
     '                             "mesmas linhas do conjunto mercado para o básico e o ampliado, B/M com patrimônio negativo, convenção do FF3 e limiares de 3 e 10 pp "\n'
     '                             "da reconstrução pela B3 (colunas winsorizacao e variante)."),\n'
     '        ("Históricos curtos", f"A regra exige 4 formações anteriores elegíveis'),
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
