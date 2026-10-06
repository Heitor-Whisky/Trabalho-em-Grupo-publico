"""Gera abrir_no_gretl_v11_2.inp a partir do da v11.1, com as mudanças da v11.2 e o texto corrigido dos filtros e do mínimo de 20.

Executar da raiz: python data/audits/didatico_v11_2_20261005/gerar_abrir_no_gretl_v11_2.py
Saída: data/audits/didatico_v11_2_20261005/abrir_no_gretl_v11_2.inp (a entrega recebe uma cópia como abrir_no_gretl.inp).
Mudanças: marcas continuidade_sem_ponte e janela_apos_cancel, companhia nova da v11.2, filtros diretos que não refazem a maturação
(esclarecido), mínimo de 20 e de 16 contado na amostra principal e dentro da amostra comum, e a nota de que o mínimo na avaliação
preditiva restringe só as companhias avaliadas.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v11_1_20261004/abrir_no_gretl_v11_1.inp"
NL = chr(92) + "n"  # the two characters backslash-n written inside the printf format
DST = ROOT / "data/audits/didatico_v11_2_20261005/abrir_no_gretl_v11_2.inp"


def swap(text, old, new):
    if old not in text:
        raise ValueError("trecho não encontrado: " + old[:70])
    return text.replace(old, new, 1)


def main():
    t = SRC.read_text("utf8")
    t = swap(t, "(base didática v11.1)", "(base didática v11.2)")
    t = swap(t, "scalar new_rows = sum(new_v11)\n", "scalar new_rows = sum(new_v11)\nscalar new_v11_2_rows = sum(new_v11_2)\n")
    t = swap(t, "scalar accepted_ttm_rows = sum(ttm_trimestres_aceitos)\n",
             "scalar accepted_ttm_rows = sum(ttm_trimestres_aceitos)\n"
             "# v11.2: continuidade contábil entre documentos sem ponte (hipótese de toda série TTM; só sensibilidade) e janela após o cancelamento do registro.\n"
             "scalar continuity_rows = sum(continuidade_sem_ponte)\nscalar after_cancel_rows = sum(janela_apos_cancel)\n")
    t = swap(t, "NEW_V11_ROWS=%.0f" + NL, "NEW_V11_ROWS=%.0f" + NL + "NEW_V11_2_ROWS=%.0f" + NL)
    t = swap(t, "ACCEPTED_QUARTERS_TTM_ROWS=%.0f" + NL, "ACCEPTED_QUARTERS_TTM_ROWS=%.0f" + NL + "UNBRIDGED_CONTINUITY_ROWS=%.0f" + NL + "AFTER_REGISTRY_CANCELLATION_ROWS=%.0f" + NL)
    t = swap(t, "recovered_rows, new_rows,", "recovered_rows, new_rows, new_v11_2_rows,")
    t = swap(t, "accepted_ttm_rows,", "accepted_ttm_rows, continuity_rows, after_cancel_rows,")
    t = swap(t, "# Sensibilidade: sem os indicadores com quebra de comparabilidade por evento societário (curadoria parcial; ver o LEIA_ME).\n"
                "# Restringir aqui não equivale a reprocessar a preparação (cenário sem_quebra_comparabilidade de sensibilidade.csv).\n",
             "# Sensibilidade: sem os indicadores com quebra de comparabilidade por evento societário (curadoria parcial; ver o LEIA_ME).\n"
             "# Os filtros smpl ... --restrict só retiram as linhas marcadas e NÃO refazem a maturação (quatro observações anteriores utilizáveis);\n"
             "# os cenários de sensibilidade.csv refazem a maturação e por isso têm menos linhas. Para reproduzir um cenário use sensibilidade.csv.\n")
    t = swap(t, "# Sensibilidade: sem as companhias novas da v11 (round15).\nsmpl new_v11 == 0 --restrict\nsummary ret3m_w --simple\nsmpl full\n",
             "# Sensibilidade: sem as companhias novas da v11 (round15) e sem a companhia nova da v11.2 (Smiles S.A., CVM 023140).\n"
             "smpl new_v11 == 0 --restrict\nsummary ret3m_w --simple\nsmpl full\n"
             "smpl new_v11_2 == 0 --restrict\nsummary ret3m_w --simple\nsmpl full\n")
    t = swap(t, "smpl ttm_trimestres_aceitos == 0 --restrict\nsummary ret3m_w roa_w --simple\nsmpl full\n",
             "smpl ttm_trimestres_aceitos == 0 --restrict\nsummary ret3m_w roa_w --simple\nsmpl full\n"
             "# v11.2: sem a hipótese de continuidade contábil entre documentos sem ponte (reduz muito a amostra e muda a composição; não a anula)\n"
             "# e sem a janela da Smiles que começa depois do cancelamento do registro (30/06/2017).\n"
             "smpl continuidade_sem_ponte == 0 --restrict\nsummary ret3m_w roa_w --simple\nsmpl full\n"
             "smpl janela_apos_cancel == 0 --restrict\nsummary ret3m_w --simple\nsmpl full\n")
    t = swap(t, "# Sensibilidade: mínimo de 20 e de 16 linhas por companhia (contagem ex post na amostra principal).\n",
             "# Sensibilidade: mínimo de 20 e de 16 linhas por companhia (contagem ex post). n_firm_main conta na amostra principal;\n"
             "# n_firm_common conta dentro da amostra comum (complete_expanded == 1). São duas contagens, com amostras diferentes:\n"
             "# na comum, 'principal' recorta a comum das companhias com o mínimo na principal e 'comum' exige o mínimo dentro da própria comum.\n")
    t = swap(t, "smpl n_firm_main >= 16 --restrict\nsummary ret3m_w --simple\nsmpl full\n",
             "smpl n_firm_main >= 16 --restrict\nsummary ret3m_w --simple\nsmpl full\n"
             "smpl complete_expanded == 1 && n_firm_main >= 20 --restrict\nsummary ret3m_w --simple\nsmpl full\n"
             "smpl complete_expanded == 1 && n_firm_common >= 20 --restrict\nsummary ret3m_w --simple\nsmpl full\n")
    t = t.rstrip("\n") + ("\n# Avaliação preditiva (estimar.py): o mínimo de observações histórico define quais companhias têm previsão avaliada (linhas de teste);\n"
                          "# o treino e os coeficientes usam todo o treino elegível, sem o mesmo corte. A versão que também restringe o treino está em\n"
                          "# comparacao_mesma_amostra.csv (minimo_historico = treino_e_teste).\n")
    DST.write_text(t, "utf8")
    print("ok", DST.relative_to(ROOT))


if __name__ == "__main__":
    main()
