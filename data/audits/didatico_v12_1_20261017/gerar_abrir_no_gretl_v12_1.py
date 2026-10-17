"""Script do Gretl da v12.1: o da v12, com as contagens e os filtros das duas marcas novas.

Executar da raiz: python data/audits/didatico_v12_1_20261017/gerar_abrir_no_gretl_v12_1.py
Saída: abrir_no_gretl_v12_1.inp nesta pasta e a cópia abrir_no_gretl.inp na entrega v12.1. Mudanças em relação ao da v12
(data/audits/didatico_v12_20261017/abrir_no_gretl_v12.inp):
- cabeçalho;
- depois das contagens da v12: linhas com transicao_ifrs16 (ifrs16_transition) e com maturity_via_predecessor (matur_pred);
- dois filtros de sensibilidade, sem a transição do IFRS 16 e sem as linhas que só amadurecem pela antecessora do D1 (o smpl não refaz a
  maturação; o cenário sem_maturacao_antecessora de sensibilidade.csv refaz).
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v12_20261017/abrir_no_gretl_v12.inp"
DST = ROOT / "data/audits/didatico_v12_1_20261017/abrir_no_gretl_v12_1.inp"
OUT = ROOT / "data/exports/mestrado_didatico_v12_1_20261017/abrir_no_gretl.inp"


def swap(text, old, new):
    if text.count(old) != 1:
        raise ValueError("trecho não encontrado uma vez: " + old[:70])
    return text.replace(old, new, 1)


def main():
    text = SRC.read_text("utf8")
    text = swap(text, "# Executar a partir da pasta desta entrega (base v12: universo sem o requisito de 5 anos, correções contábeis da v12, regressoras de mercado e\n"
                      "# retornos ajustados por fatores); não estima regressão.",
                "# Executar a partir da pasta desta entrega (base v12.1: a v12 com a Rumo pela identidade do emissor, as linhagens da Somos e da Sinqia, a Contax,\n"
                "# a maturação pela antecessora do D1 e a marca da transição do IFRS 16); não estima regressão.")
    anchor = "# Modelo básico e ampliado; a amostra comum aos dois é complete_expanded == 1."
    block = ["# v12.1: linhas na transição do IFRS 16 (regimes de arrendamento diferentes na demonstração e na de 12 meses antes) e linhas que só",
             "# completam a maturação com as formações da antecessora do D1 (Ambev antiga, IMC Holdings, AES Tietê SA).",
             "scalar ifrs16_rows = sum(ifrs16_transition)", "scalar matur_pred_rows = sum(matur_pred)",
             'printf "IFRS16_TRANSITION_ROWS=%.0f\\nMATURITY_VIA_PREDECESSOR_ROWS=%.0f\\n", ifrs16_rows, matur_pred_rows']
    text = swap(text, anchor, "\n".join(block) + "\n" + anchor)
    anchor = "# v12: a janela da Azul de 30/09/2025 (suspensa pelo E09)"
    filters = ["# v12.1: sem a transição do IFRS 16 (cenário sem_transicao_ifrs16).", "smpl ifrs16_transition == 0 --restrict",
               "summary ret3m_w roa_w --simple", "smpl full",
               "# v12.1: sem as linhas que só amadurecem pela antecessora do D1 (cenário sem_maturacao_antecessora).", "smpl matur_pred == 0 --restrict",
               "summary ret3m_w roa_w --simple", "smpl full"]
    text = swap(text, anchor, "\n".join(filters) + "\n" + anchor)
    DST.write_text(text, encoding="utf8")
    OUT.write_text(text, encoding="utf8")
    print("ok", DST.relative_to(ROOT), OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
