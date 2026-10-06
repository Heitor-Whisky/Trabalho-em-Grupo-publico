"""Gera abrir_no_gretl_v11_3.inp a partir do da v11.2 (a janela da Smiles de 30/06/2017 sai da principal pela identidade do emissor).

Executar da raiz: python data/audits/didatico_v11_3_20261006/gerar_abrir_no_gretl_v11_3.py
Saída: data/audits/didatico_v11_3_20261006/abrir_no_gretl_v11_3.inp (a entrega recebe uma cópia como abrir_no_gretl.inp).
Mudanças: cabeçalho; o filtro janela_apos_cancel == 0 sai (a marca é sempre 0 nesta base) e entra a nota da sensibilidade de
continuidade econômica, que está em sensibilidade.csv (com_continuidade_economica_smiles) e cuja linha está na base v11.2.
"""
from pathlib import Path

ROOT = Path.cwd()
SRC = ROOT / "data/audits/didatico_v11_2_20261005/abrir_no_gretl_v11_2.inp"
DST = ROOT / "data/audits/didatico_v11_3_20261006/abrir_no_gretl_v11_3.inp"


def swap(text, old, new):
    if old not in text:
        raise ValueError("trecho não encontrado: " + old[:70])
    return text.replace(old, new, 1)


def main():
    t = SRC.read_text("utf8")
    t = swap(t, "(base didática v11.2)", "(base didática v11.3)")
    t = swap(t, "# e sem a janela da Smiles que começa depois do cancelamento do registro (30/06/2017).\n",
             "# v11.3: a janela da Smiles S.A. de 30/06/2017 começa depois da incorporação (01/07/2017) e não está nesta base (identidade do\n"
             "# emissor; AFTER_REGISTRY_CANCELLATION_ROWS = 0). A sensibilidade com continuidade econômica está em sensibilidade.csv\n"
             "# (com_continuidade_economica_smiles: 9.212 linhas) e a linha está na base v11.2.\n")
    t = swap(t, "smpl janela_apos_cancel == 0 --restrict\nsummary ret3m_w --simple\nsmpl full\n", "")
    DST.write_text(t, "utf8")
    print("ok", DST.relative_to(ROOT))


if __name__ == "__main__":
    main()
