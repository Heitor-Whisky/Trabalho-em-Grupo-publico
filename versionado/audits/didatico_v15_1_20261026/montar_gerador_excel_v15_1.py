"""Gera gerar_excel_estudo_v15_1.py a partir do gerador da v15 (data/audits/didatico_v15_20261025/gerar_excel_estudo_v15.py), por
substituições conferidas: cada trecho tem de aparecer o número de vezes esperado, e ao fim nenhum caminho de entrega da v15 pode sobrar.
O desenho, as abas e a conferência final da aba Base são os da v15; mudam os insumos (base, estimação e trava v15.1, contra a v15) e os
textos da comparação. Executar da raiz: python data/audits/didatico_v15_1_20261026/montar_gerador_excel_v15_1.py
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v15_20261025/gerar_excel_estudo_v15.py"
DST = ROOT / "data/audits/didatico_v15_1_20261026/gerar_excel_estudo_v15_1.py"

PATHS = [  # (old, new, expected count)
    ("mestrado_didatico_v15_20261025", "mestrado_didatico_v15_1_20261026", None),
    ("estimacao_v15_20261025", "estimacao_v15_1_20261026", None),
    ("didatico_v15_20261025", "didatico_v15_1_20261026", None),
    ("data/audits/v15_20261024", "data/audits/v15_1_20261026", None),
    ("formacao_v15_20261024", "formacao_v15_1_20261026", None),
    ("BASE_ESTUDO_MESTRADO_v15.xlsx", "BASE_ESTUDO_MESTRADO_v15_1.xlsx", None),
    ('EST / "v15/', 'EST / "v15_1/', 2),
    ('EST / "v15_mesma_amostra/', 'EST / "v15_1_mesma_amostra/', 1),
    ("(v15 e v15_mesma_amostra)", "(v15_1 e v15_1_mesma_amostra)", 1),
    ('AUD / "trava_v15.json"', 'AUD / "trava_v15_1.json"', 1),
    ('AUD / "trava_v15_diferencas.csv"', 'AUD / "trava_v15_1_diferencas.csv"', 1),
    ("trava_v15.json, trava_v15_linhas.csv, historico_por_companhia_v15.csv", "trava_v15_1.json, trava_v15_1_linhas.csv, historico_por_companhia_v15_1.csv", 1),
    ("historico_por_companhia_v15.csv", "historico_por_companhia_v15_1.csv", None),
    ("gerar_excel_estudo_v15.py", "gerar_excel_estudo_v15_1.py", None),
    ("montar_gerador_excel_v15.py", "montar_gerador_excel_v15_1.py", None),
    ("(trava_v15_linhas.csv)", "(trava_v15_1_linhas.csv)", 1),
]
EDITS = [  # (old, new, expected count), after the paths
    ('DELIVERY = "25/10/2026"', 'DELIVERY = "26/10/2026"', 1),
    ('"""Planilha didática da base v15 para o leitor do estudo', '"""Planilha didática da base v15.1 para o leitor do estudo', 1),
    ("a partir do gerador da v14.1; não editar à mão.", "a partir do gerador da v15 (este, do da v14.1); não editar à mão.", 1),
    ('    "proveniencia_formacao_v15": "Identificação dos arquivos da formação v15",\n'
     '    "painel_contabil_v15": "Mudança no painel contábil v15, só nas companhias documentadas no release-panel",\n'
     '    "formacao_ou_painel_v15": "Formação v15 (regras B1-B11, séries B3 v15, capitalização) ou painel contábil v15",\n',
     '    "proveniencia_formacao_v15_1": "Identificação dos arquivos da formação v15.1",\n'
     '    "painel_contabil_v15_1": "Mudança no painel contábil v15.1 (versões do RAD que saem), só nas companhias documentadas no release-panel",\n'
     '    "formacao_ou_painel_v15_1": "Formação v15.1 (corte estrito dos sinais de mercado) ou painel contábil v15.1",\n', 1),
    ('raw2["linhas"]["v14_1"], "linhas_v12": raw2["linhas"]["v15"], "companhias_v11_4": raw2["companhias"]["v14_1"],',
     'raw2["linhas"]["v15"], "linhas_v12": raw2["linhas"]["v15_1"], "companhias_v11_4": raw2["companhias"]["v15"],', 1),
    ('"companhias_v12": raw2["companhias"]["v15"], "linhas_novas": {"fora da v14.1 por: " + step(k)',
     '"companhias_v12": raw2["companhias"]["v15_1"], "linhas_novas": {"fora da v15 por: " + step(k)', 1),
    ('f"Base didática v15 · {DELIVERY} · as regras da v14.1 sobre o painel contábil v15 (versões originais do RAD no PIT, curadoria "\n'
     '              "documental, regras B1-B11) e a formação v15 (séries B3 v15, capitalização da Azul) · amostra principal do estudo")',
     'f"Base didática v15.1 · {DELIVERY} · a v15 (painel com as versões originais do RAD, curadoria documental, regras B1-B11) sem as "\n'
     '              "versões do RAD que não podem ser a informação de uma formação e com o corte estrito dos sinais de mercado · amostra principal do estudo")', 1),
    ('("Linhas na v14.1 → v15",', '("Linhas na v15 → v15.1",', 1),
    ("cenários com linhas adicionais e trava contra a v14.1", "cenários com linhas adicionais e trava contra a v15", 1),
    ('("Linhas na v15", lock["linhas_v12"])', '("Linhas na v15.1", lock["linhas_v12"])', 1),
    ('("Companhias na v14.1", lock["companhias_v11_4"]), ("Companhias na v15", lock["companhias_v12"])',
     '("Companhias na v15", lock["companhias_v11_4"]), ("Companhias na v15.1", lock["companhias_v12"])', 1),
    ('"Trava contra a v14.1 (chave empresa × data de formação)"', '"Trava contra a v15 (chave empresa × data de formação)"', 1),
    ('"Mudança em relação à v14.1 (trava)"', '"Mudança em relação à v15 (trava)"', 1),
    ('("Linhas na v14.1", lock["linhas_v11_4"])', '("Linhas na v15", lock["linhas_v11_4"])', 1),
    ("marcas por linha, sem exclusão da amostra principal · trava contra a v14.1", "marcas por linha, sem exclusão da amostra principal · trava contra a v15", 1),
    ('f"v14.1: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15: {br(lock[\'linhas_v12\'])} linhas de "',
     'f"v15: {br(lock[\'linhas_v11_4\'])} linhas de {br(lock[\'companhias_v11_4\'])} companhias; v15.1: {br(lock[\'linhas_v12\'])} linhas de "', 1),
    ('"As regras de seleção da principal são as da v14.1; mudam os insumos: o painel contábil v15 (versões originais do RAD no "\n'
     '                    "PIT, curadoria documental, DFP 2026) e a formação v15 (regras B1-B11, séries B3 v15, capitalização da Azul). Por isso a "\n'
     '                    "trava da v15 é um relatório de mudanças e só falha por problema estrutural (chave duplicada ou nula, coluna ausente). A "\n'
     '                    "coluna nova é a marca da quantidade documental da Azul."',
     '"As regras de seleção da principal são as da v15; mudam os insumos: o painel contábil v15.1 (sem as versões do RAD "\n'
     '                    "substituídas antes da primeira formação e a de trimestre que não fecha com o próprio acumulado) e a formação v15.1 "\n'
     '                    "(corte estrito dos sinais de mercado). A trava é um relatório de mudanças e só falha por problema estrutural (chave "\n'
     '                    "duplicada ou nula, coluna ausente). Nenhuma coluna nova."', 1),
]


def main():
    s = SRC.read_text("utf8")
    for old, new, n in PATHS + EDITS:
        c = s.count(old)
        if (n is None and c == 0) or (n is not None and c != n):
            raise SystemExit(f"trecho com {c} ocorrências (esperado {n or '>= 1'}): {old[:90]}")
        s = s.replace(old, new)
    left = [t for t in ("mestrado_didatico_v15_20261025", "estimacao_v15_20261025", "didatico_v15_20261025", 'raw2["linhas"]["v14_1"]') if t in s]
    if left:
        raise SystemExit(f"referências da v15 que sobraram: {left}")
    DST.write_text(s, encoding="utf8")
    print("ok", DST.relative_to(ROOT))


if __name__ == "__main__":
    main()
