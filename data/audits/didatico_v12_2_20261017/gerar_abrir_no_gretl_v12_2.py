"""Script do Gretl da v12.2: o da v12.1, com as contagens e os filtros das marcas novas e do histórico ex ante.

Executar da raiz: python data/audits/didatico_v12_2_20261017/gerar_abrir_no_gretl_v12_2.py
Saída: abrir_no_gretl_v12_2.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v12.2. Mudanças em relação ao da v12.1
(data/audits/didatico_v12_1_20261017/abrir_no_gretl_v12_1.inp):
- cabeçalho;
- depois das contagens da v12.1: linhas com sinal de mercado ajustado (signal_adjusted), com capitalização posterior ao documento
  (cap_after_doc) e com menos de 8 formações anteriores elegíveis na data (prior_eligible < 8);
- filtros de sensibilidade: sem sinal ajustado, sem capitalização posterior ao documento e o histórico ex ante de 8 formações (critério
  conhecido na formação; o smpl não refaz winsorização nem maturação).
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_1_20261017/abrir_no_gretl_v12_1.inp"
DST = ROOT / "data/audits/didatico_v12_2_20261017/abrir_no_gretl_v12_2.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/abrir_no_gretl.inp"


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError("trecho não encontrado uma vez: " + old[:70])
    return text.replace(old, new, 1)


def main():
    text = SRC.read_text("utf8")
    text = swap(text, "# Executar a partir da pasta desta entrega (base v12.1: a v12 com a Rumo pela identidade do emissor, as linhagens da Somos e da Sinqia, a Contax,\n"
                      "# a maturação pela antecessora do D1 e a marca da transição do IFRS 16); não estima regressão.",
                "# Executar a partir da pasta desta entrega (base v12.2: a v12.1 com as correções de eventos propagadas ao momento e aos betas, a\n"
                "# capitalização da Copel corrigida e a contagem ex ante de formações anteriores); não estima regressão.")
    anchor = 'printf "IFRS16_TRANSITION_ROWS=%.0f\\nMATURITY_VIA_PREDECESSOR_ROWS=%.0f\\n", ifrs16_rows, matur_pred_rows'
    block = [anchor,
             "# v12.2: sinal de mercado ajustado pelas correções de eventos, capitalização com evento posterior ao documento da CVM e histórico",
             "# ex ante curto (menos de 8 formações anteriores elegíveis na data).",
             "scalar signal_adj_rows = sum(signal_adjusted)", "scalar cap_after_doc_rows = sum(cap_after_doc)",
             "scalar short_ex_ante_rows = sum(prior_eligible < 8)",
             'printf "SIGNAL_ADJUSTED_ROWS=%.0f\\nCAP_AFTER_DOCUMENT_ROWS=%.0f\\nPRIOR_ELIGIBLE_BELOW_8_ROWS=%.0f\\n", signal_adj_rows, cap_after_doc_rows, short_ex_ante_rows']
    text = swap(text, anchor, "\n".join(block))
    anchor = "# v12.1: sem as linhas que só amadurecem pela antecessora do D1 (cenário sem_maturacao_antecessora)."
    filters = ["# v12.2: sem as linhas com sinal de mercado ajustado (cenário sem_sinal_mercado_ajustado).", "smpl signal_adjusted == 0 --restrict",
               "summary ret3m_w roa_w --simple", "smpl full",
               "# v12.2: sem as linhas com capitalização posterior ao documento da CVM (cenário sem_capitalizacao_pos_documento).",
               "smpl cap_after_doc == 0 --restrict", "summary ret3m_w roa_w --simple", "smpl full",
               "# v12.2: histórico ex ante de pelo menos 8 formações anteriores elegíveis (conhecido na formação).",
               "smpl prior_eligible >= 8 --restrict", "summary ret3m_w roa_w --simple", "smpl full", anchor]
    text = swap(text, anchor, "\n".join(filters))
    DST.write_text(text, encoding="utf8")
    OUT.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
